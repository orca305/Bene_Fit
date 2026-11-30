"""Evaluate the production exact-search path on fixed synthetic source-anchor cases.

Read-only DB/model use. Checkpoints are local, fingerprinted, and resumable.
These incomplete relevance judgments do not measure eligibility or precision.
"""
import argparse
import hashlib
import json
from importlib.metadata import version
from pathlib import Path
import sys
import time
from pg_db import ROOT, connect
from pg_embeddings import CONFIG, SIGNATURE, registered, search, status

CASES = ROOT/'eval/embedding_gpu_queries.json'
OUTPUT = ROOT/'data/knowledge/evidence-bundle-evaluation.json'


def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,default=str).encode()).hexdigest()


def snapshot():
    checksum = hashlib.sha256()
    with connect() as db:
        model = registered(db)
        if not model or not model[1]:
            raise RuntimeError('Selected model must be active')
        db.execute("SET work_mem='32MB'")
        rows = db.execute('''SELECT c.id,c.emb_input_hash,c.fld_nm,d.benefit_ver_id,
            e.input_hash,e.gen_dttm FROM bene_fit.current_doc_chunk c
            JOIN bene_fit.doc d ON d.id=c.doc_id
            LEFT JOIN bene_fit.emb_vector e ON e.input_hash=c.emb_input_hash
                AND e.emb_model_id=%s AND NOT e.del_yn
            WHERE c.emb_input_hash IS NOT NULL ORDER BY c.id''',(model[0],))
        for row in rows:
            checksum.update((json.dumps(row,default=str)+'\n').encode())
    return checksum.hexdigest()


def annotate(cases, passages):
    result = []
    for number,raw in enumerate(cases,1):
        if isinstance(raw,dict):
            query,rid,field,anchor = (raw.get(k) for k in ('query','record_id','field','anchor'))
            expectation = raw.get('expectation','positive')
        else:
            query,rid,field,anchor = raw
            expectation = 'positive'
        if expectation not in ('positive','unrelated','clarification'):
            raise ValueError('Unknown case expectation')
        ids = sorted(str(cid) for cid,record,source_field,text in passages
                     if record==rid and source_field==field and anchor in text)
        if expectation=='positive' and not ids:
            raise ValueError(f'Missing source anchor: {rid}/{field}/{anchor}')
        if expectation!='positive' and (rid is not None or field is not None or anchor is not None):
            raise ValueError('Diagnostic cases must not designate a source')
        result.append({'id':f'g{number:02}','query':query,'record_id':rid,'expectation':expectation,
                       'field':field,'anchor':anchor,'gold_chunk_ids':ids})
    return result


def score(case, hits):
    def rank(predicate):
        return next((n for n,hit in enumerate(hits,1) if predicate(hit)),None)
    return {'program_rank':rank(lambda x:x['record_id']==case['record_id']),
            'evidence_rank':rank(lambda x:str(x['chunk_id']) in case['gold_chunk_ids']),
            'bundle_rank':rank(lambda x:x['record_id']==case['record_id'] and any(
                str(e['chunk_id']) in case['gold_chunk_ids'] for e in x.get('evidences',[x]))),
            'result_count':len(hits)}


def summarize(rows):
    metrics = {'completed_cases':len(rows)}
    positives = [x for x in rows if x.get('expectation','positive')=='positive']
    metrics['positive_cases'] = len(positives)
    for expectation in ('unrelated','clarification'):
        subset = [x for x in rows if x.get('expectation')==expectation]
        metrics[expectation+'_cases'] = len(subset)
        metrics[expectation+'_with_results'] = sum(x['result_count']>0 for x in subset)
    for kind in ('program','evidence','bundle'):
        ranks = [x[kind+'_rank'] for x in positives]
        for k in (1,5,20):
            metrics[f'{kind}_hit_at_{k}'] = sum(r is not None and r<=k for r in ranks)
        metrics[kind+'_mrr_at_20'] = sum(1/r for r in ranks if r is not None)/len(positives) if positives else None
    return metrics


def checkpoint(metadata, cases, path):
    if not path.exists():
        return {'metadata':metadata,'total_cases':len(cases),'complete':False,'per_query':[]}
    saved = json.loads(path.read_text(encoding='utf-8'))
    if saved['metadata']!=metadata:
        raise ValueError('Corpus/model/cases changed; choose another --output to preserve this run')
    ids = [x['id'] for x in saved['per_query']]
    if ids!=[x['id'] for x in cases[:len(ids)]]:
        raise ValueError('Checkpoint is not a valid case prefix')
    return saved


def save(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    temporary.replace(path)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=OUTPUT)
    parser.add_argument('--cases',type=Path,default=CASES)
    parser.add_argument('--limit',type=int,default=0,help='Cases this invocation; zero means all pending')
    args = parser.parse_args()
    if args.limit<0:
        parser.error('--limit must be nonnegative')
    coverage = status()
    if not coverage['active'] or not coverage['complete']:
        raise RuntimeError('Full active coverage is required')
    raw = json.loads(args.cases.read_text(encoding='utf-8'))
    targets = {x.get('record_id') if isinstance(x,dict) else x[1] for x in raw}-{None}
    with connect() as db:
        passages = db.execute('''SELECT c.id,v.meta_json->>'id',c.fld_nm,c.chunk_cont
            FROM bene_fit.current_doc_chunk c JOIN bene_fit.doc d ON d.id=c.doc_id
            JOIN bene_fit.benefit_ver v ON v.id=d.benefit_ver_id
            WHERE c.emb_input_hash IS NOT NULL AND v.meta_json->>'id'=ANY(%s)''',(sorted(targets),)).fetchall()
    cases = annotate(raw,passages)
    metadata = {'evaluation_version':2,'cases_sha256':digest(cases),'corpus_sha256':snapshot(),
                'search_code_sha256':hashlib.sha256((ROOT/'scripts/pg_embeddings.py').read_bytes()).hexdigest(),
                'runtime':{name:version(name) for name in ('torch','numpy','transformers','sentence-transformers')},
                'config_signature':SIGNATURE,'model_id':coverage['model_id'],
                'query_device':CONFIG['query_device'],'result_limit':20,
                'annotation':'Agent-authored synthetic queries; incomplete source-anchor judgments',
                'scope':'Production pg_embeddings.search; primary and additional field evidence; no UI reranking',
                'coverage':coverage}
    result = checkpoint(metadata,cases,args.output)
    print(f"Resume {len(result['per_query'])}/{len(cases)} cases; corpus {metadata['corpus_sha256'][:12]}",flush=True)
    pending = cases[len(result['per_query']):]
    for case in pending[:args.limit or None]:
        started = time.perf_counter()
        response = search(case['query'],20)
        hits = response['results']
        result['per_query'].append(case | score(case,hits) | {
            'seconds':time.perf_counter()-started,'results':hits})
        result['metrics'] = summarize(result['per_query'])
        save(args.output,result)
        item = result['per_query'][-1]
        print(f"{case['id']} program={item['program_rank']} evidence={item['evidence_rank']}",flush=True)
    if snapshot()!=metadata['corpus_sha256']:
        raise RuntimeError('Corpus changed during evaluation; do not interpret this run')
    result['complete'] = len(result['per_query'])==len(cases)
    result['metrics'] = summarize(result['per_query'])
    save(args.output,result)
    print(json.dumps({'complete':result['complete'],'total_cases':len(cases),'metrics':result['metrics']}))


if __name__=='__main__':
    main()
