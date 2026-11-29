"""Compare one local CUDA embedding model on a frozen public-data pilot."""
import argparse
import hashlib
import json
import os
import time
from pathlib import Path
import benchmark_embedding as metrics
from prepare_gpu_embedding_eval import OUT

MODELS = {**metrics.MODELS, 'qwen3-4b':('Qwen/Qwen3-Embedding-4B', None)}
MODEL_ROOT = Path('D:/Bene_Fit/models/embedding-comparison')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', choices=MODELS)
    parser.add_argument('--batch-size', type=int, default=2)
    args = parser.parse_args()
    if args.batch_size<1:
        parser.error('batch size must be positive')
    os.environ['HF_HOME'] = 'D:/Bene_Fit/cache/huggingface'
    os.environ['TOKENIZERS_PARALLELISM'] = 'false'
    os.environ.setdefault('HF_HUB_DISABLE_XET', '1')
    import numpy as np
    import torch
    import transformers
    import sentence_transformers
    from huggingface_hub import HfApi, snapshot_download
    from sentence_transformers import SentenceTransformer

    if not torch.cuda.is_available():
        raise RuntimeError('CUDA unavailable; CPU fallback would invalidate this comparison')
    body = (OUT/'evaluation.json').read_bytes()
    checksum = hashlib.sha256(body).hexdigest()
    if checksum!=(OUT/'evaluation.sha256').read_text(encoding='ascii'):
        raise ValueError('Frozen evaluation checksum mismatch')
    data = json.loads(body)
    texts = [d['input'] for d in data['documents']]
    questions = [q['query'] for q in data['queries']]
    repo, revision = MODELS[args.model]
    revision_path = OUT/(args.model+'-revision.txt')
    if revision_path.exists():
        revision = revision_path.read_text(encoding='ascii').strip()
    elif revision is None:
        revision = HfApi(token=False).model_info(repo).sha
    revision_path.write_text(revision, encoding='ascii')
    print(f'Download {repo} @ {revision}', flush=True)
    start = time.perf_counter()
    folder = MODEL_ROOT/args.model
    snapshot_download(repo_id=repo, revision=revision, local_dir=folder, token=False,
                      allow_patterns=['*.json','*.safetensors','pytorch_model.bin','*.model','*.txt','merges.txt',
                                      'vocab.txt','1_Pooling/*','2_Normalize/*'], max_workers=2)
    download_seconds = time.perf_counter()-start
    free, total = torch.cuda.mem_get_info()
    minimum = 9 if args.model=='qwen3-4b' else 3
    if free<minimum*2**30:
        raise RuntimeError(f'Only {free/2**30:.2f} GiB CUDA memory free; need at least {minimum} before loading')
    torch.set_num_threads(4)
    start = time.perf_counter()
    model = SentenceTransformer(str(folder), device='cuda', trust_remote_code=False,
                                model_kwargs={'dtype':torch.float16, 'attn_implementation':'sdpa'})
    model[0].auto_model.config.use_cache = False
    model.max_seq_length = 8192
    if args.model=='kure-v3':
        query_prompt, document_prompt = 'query: ', 'passage: '
    elif args.model=='qwen3-4b':
        # Official model-card task wording, fixed before all runs.
        query_prompt = 'Instruct: Given a web search query, retrieve relevant passages that answer the query\nQuery:'
        document_prompt = ''
        model.tokenizer.padding_side = 'left'
    else:
        query_prompt = document_prompt = ''
    torch.cuda.synchronize()
    load_seconds = time.perf_counter()-start
    lengths = [len(ids) for ids in model.tokenizer(
        [document_prompt+t for t in texts]+[query_prompt+q for q in questions],
        truncation=False)['input_ids']]
    if max(lengths)>8192:
        raise ValueError('Pilot input exceeds 8192 tokens; truncation is disallowed')

    def encode(items, prompt, batch):
        result = model.encode(items, prompt=prompt, batch_size=batch, normalize_embeddings=True,
                              convert_to_numpy=True, show_progress_bar=False).astype(np.float32)
        if not np.isfinite(result).all() or not np.allclose(np.linalg.norm(result, axis=1), 1, atol=0.01):
            raise ValueError('Non-finite or invalid normalized embeddings')
        return result

    encode([questions[0]], query_prompt, 1)
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    chunks = []
    start = time.perf_counter()
    for i in range(0, len(texts), 32):
        chunks.append(encode(texts[i:i+32], document_prompt, args.batch_size))
        torch.cuda.synchronize()
        print(f'{args.model}: {min(i+32,len(texts))}/{len(texts)} documents; {time.perf_counter()-start:.1f}s', flush=True)
    document_seconds = time.perf_counter()-start
    vectors = np.concatenate(chunks)
    latencies, query_vectors = [], []
    for repeat in range(3):
        current = []
        for query in questions:
            torch.cuda.synchronize()
            start = time.perf_counter()
            value = encode([query], query_prompt, 1)
            torch.cuda.synchronize()
            latencies.append(time.perf_counter()-start)
            current.append(value)
        if repeat==0:
            query_vectors = np.concatenate(current)
        print(f'{args.model}: query timing pass {repeat+1}/3', flush=True)
    metrics.OUT = OUT
    results = [metrics.measure(vectors, query_vectors, data['documents'], np, None)]
    if args.model in ('kure-v3','qwen3-4b'):
        results.append(metrics.measure(vectors, query_vectors, data['documents'], np, 1024))
    np.savez_compressed(OUT/(args.model+'-vectors.npz'), documents=vectors, queries=query_vectors)
    report = {'model':repo, 'revision':revision, 'evaluation_sha256':checksum,
              'device':torch.cuda.get_device_name(), 'dtype':'float16', 'attention':'sdpa', 'use_cache':False,
              'batch_size':args.batch_size, 'document_count':len(texts), 'query_count':len(questions),
              'query_timing_repeats':3, 'document_timing_repeats':1,
              'max_input_tokens':max(lengths), 'truncated_inputs':0,
              'query_prompt':query_prompt, 'document_prompt':document_prompt,
              'download_seconds':download_seconds, 'model_load_seconds':load_seconds,
              'document_encoding_seconds':document_seconds, 'documents_per_second':len(texts)/document_seconds,
              'query_latency_median_ms':float(np.median(latencies)*1000),
              'query_latency_p95_ms':float(np.percentile(latencies,95)*1000),
              'cuda_peak_allocated_gib':torch.cuda.max_memory_allocated()/2**30,
              'cuda_peak_reserved_gib':torch.cuda.max_memory_reserved()/2**30,
              'cuda_free_before_model_gib':free/2**30,
              'packages':{'torch':torch.__version__, 'transformers':transformers.__version__,
                          'sentence_transformers':sentence_transformers.__version__, 'numpy':np.__version__},
              'results':results}
    (OUT/(args.model+'-result.json')).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='results'}, ensure_ascii=False, indent=2), flush=True)
    print(json.dumps([{k:v for k,v in r.items() if k!='per_query'} for r in results]), flush=True)


if __name__=='__main__':
    main()
