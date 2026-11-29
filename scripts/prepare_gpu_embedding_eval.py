"""Freeze a PostgreSQL-backed pilot before seeing any GPU model results."""
import hashlib
import json
import random
from pathlib import Path
from pg_db import ROOT, connect

OUT = ROOT / 'data/model-comparison-gpu'


def prepare():
    cases = json.loads((ROOT/'eval/embedding_gpu_queries.json').read_text(encoding='utf-8'))
    with connect() as db:
        corpus = [{'id':cid, 'record_id':meta['id'], 'field':field, 'text':text, 'input':inp}
                  for cid, meta, field, text, inp in db.execute('''
                    SELECT c.id,v.meta_json,c.fld_nm,c.chunk_cont,i.input_cont
                    FROM bene_fit.current_doc_chunk c
                    JOIN bene_fit.doc d ON d.id=c.doc_id
                    JOIN bene_fit.current_benefit_ver v ON v.id=d.benefit_ver_id
                    JOIN bene_fit.emb_input i ON i.input_hash=c.emb_input_hash
                    WHERE c.fld_nm IN ('target','criteria','benefit','summary','application')
                    ORDER BY c.id''')]
    queries, gold = [], set()
    target_records = {rid for _, rid, _, _ in cases}
    for index, (query, rid, field, anchor) in enumerate(cases, 1):
        ids = [x['id'] for x in corpus if x['record_id']==rid and x['field']==field and anchor in x['text']]
        if not ids:
            raise ValueError(f'Missing source anchor: {rid} / {field} / {anchor}')
        gold.update(ids)
        queries.append({'id':f'g{index:02}', 'query':query, 'record_id':rid,
                        'field':field, 'anchor':anchor, 'relevant_chunk_ids':ids})
    # Keep all same-record passages as hard negatives, not just the chosen gold.
    selected = [x for x in corpus if x['record_id'] in target_records]
    other = [x for x in corpus if x['record_id'] not in target_records]
    random.Random(20261127).shuffle(other)
    selected += other[:max(0, 1024-len(selected))]
    selected.sort(key=lambda x:x['id'])
    payload = {'scope':'GPU pilot on current public PostgreSQL snapshots; not production-wide validation',
               'seed':20261127, 'annotation':'Agent-authored synthetic queries with source anchors; incomplete relevance judgments',
               'documents':selected, 'queries':queries}
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT/'evaluation.json'
    body = json.dumps(payload, ensure_ascii=False, indent=2).encode('utf-8')
    if path.exists() and path.read_bytes()!=body:
        raise ValueError('Frozen evaluation differs; preserve old runs before preparing another evaluation')
    path.write_bytes(body)
    (OUT/'evaluation.sha256').write_text(hashlib.sha256(body).hexdigest(), encoding='ascii')
    print(json.dumps({'documents':len(selected), 'queries':len(queries), 'gold_chunks':len(gold),
                      'source_pool':len(corpus), 'sha256':hashlib.sha256(body).hexdigest()}))


if __name__=='__main__':
    prepare()
