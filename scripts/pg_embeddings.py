"""PostgreSQL embedding build/resume and exact evidence search; no private profiles."""
import argparse
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import sys
import threading
import time
from psycopg.types.json import Jsonb
from pg_db import ROOT, connect

CONFIG = json.loads((ROOT/'config/embedding.json').read_text(encoding='utf-8-sig'))
PROGRESS = ROOT/'data/knowledge/pg-embedding-progress.json'
REPRESENTATION = {key:CONFIG[key] for key in ('model','revision','dimensions','normalize_embeddings',
                  'max_sequence_length','truncate_dim','query_prompt','document_prompt','dtype')}
SIGNATURE = hashlib.sha256(json.dumps(REPRESENTATION, sort_keys=True).encode()).hexdigest()
MODEL_LOCK = threading.Lock()
QUERY_READY = threading.Event()


def registered(db):
    return db.execute('SELECT id,act_yn FROM bene_fit.emb_model WHERE config_hash=%s AND NOT del_yn',
                      (SIGNATURE,)).fetchone()


def register(db):
    row = registered(db)
    if row:
        return row[0]
    return db.execute('''INSERT INTO bene_fit.emb_model
        (provider_cd,model_nm,model_rev,dim_cnt,norm_yn,qry_pfx,doc_pfx,max_tok_cnt,out_cfg_json,config_hash)
        VALUES ('local',%s,%s,%s,true,%s,%s,%s,%s,%s) RETURNING id''',
        (CONFIG['model'],CONFIG['revision'],CONFIG['dimensions'],CONFIG['query_prompt'],
         CONFIG['document_prompt'],CONFIG['max_sequence_length'],Jsonb(REPRESENTATION),SIGNATURE)).fetchone()[0]


def initialize():
    with connect() as db:
        if not db.execute("SELECT to_regclass('bene_fit.emb_vector')").fetchone()[0]:
            db.execute((ROOT/'database/002_vectors.sql').read_text(encoding='utf-8'))
        db.execute((ROOT/'database/007_search_cache.sql').read_text(encoding='utf-8'))
        db.execute((ROOT/'database/011_notice_embedding.sql').read_text(encoding='utf-8'))
        model_id = register(db)
    return str(model_id)


def coverage(db, model_id):
    # Keep the current 77k-input exact scans in memory; scoped to this connection.
    db.execute("SET work_mem='32MB'")
    total, ready, unique, unique_ready = db.execute('''SELECT count(*),count(e.input_hash),
        count(DISTINCT c.emb_input_hash),count(DISTINCT e.input_hash)
        FROM bene_fit.current_doc_chunk c
        LEFT JOIN bene_fit.emb_vector e ON e.input_hash=c.emb_input_hash
          AND e.emb_model_id=%s AND NOT e.del_yn
        WHERE c.emb_input_hash IS NOT NULL''',(model_id,)).fetchone()
    active = db.execute('SELECT act_yn FROM bene_fit.emb_model WHERE id=%s AND NOT del_yn',(model_id,)).fetchone()
    return {'model':CONFIG['model'],'model_id':str(model_id),'dimensions':CONFIG['dimensions'],
            'eligible_chunks':total,'indexed_chunks':ready,'pending_chunks':total-ready,
            'unique_inputs':unique,'indexed_inputs':unique_ready,'pending_inputs':unique-unique_ready,
            'complete':bool(total) and total==ready,'active':bool(active and active[0]),
            'backend':'postgresql','eligibility_verified':False}


def status():
    with connect() as db:
        row = registered(db)
        if row and db.execute("SELECT to_regclass('bene_fit.emb_vector')").fetchone()[0]:
            return coverage(db,row[0])
        total = db.execute('SELECT count(*) FROM bene_fit.current_doc_chunk WHERE emb_input_hash IS NOT NULL').fetchone()[0]
        return {'model':None,'eligible_chunks':total,'indexed_chunks':0,'pending_chunks':total,
                'complete':False,'active':False,'backend':'postgresql','eligibility_verified':False}


@lru_cache(maxsize=2)
def encoder(device):
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['TOKENIZERS_PARALLELISM'] = 'false'
    import torch
    from sentence_transformers import SentenceTransformer
    torch.set_num_threads(CONFIG['threads'])
    if device=='cuda' and not torch.cuda.is_available():
        raise RuntimeError('CUDA unavailable; no silent build fallback')
    dtype = torch.float16 if device=='cuda' else torch.float32
    result = SentenceTransformer(str(Path(CONFIG['local_directory'])),device=device,local_files_only=True,
        trust_remote_code=False,truncate_dim=CONFIG['truncate_dim'],
        model_kwargs={'dtype':dtype,'attn_implementation':'sdpa'})
    result[0].auto_model.config.use_cache = False
    result.max_seq_length = CONFIG['max_sequence_length']
    return result


def encode(texts, prompt, device):
    import numpy as np
    model = encoder(device)
    lengths = model.tokenizer([prompt+t for t in texts],truncation=False)['input_ids']
    if any(len(x)>CONFIG['max_sequence_length'] for x in lengths):
        raise ValueError('Input too long; refusing silent truncation')
    values = np.asarray(model.encode(texts,prompt=prompt,batch_size=CONFIG['batch_size'],
        normalize_embeddings=False,convert_to_numpy=True,show_progress_bar=False),dtype=np.float32)
    if values.shape!=(len(texts),CONFIG['dimensions']) or not np.isfinite(values).all():
        raise ValueError('Invalid embedding output')
    norms = np.linalg.norm(values,axis=1,keepdims=True)
    if (norms<=0).any():
        raise ValueError('Zero embedding output')
    if device==CONFIG.get('query_device','cpu'):
        QUERY_READY.set()
    return values/norms


def vector_text(vector):
    return '['+','.join(format(float(x),'.9g') for x in vector)+']'


def prewarm_vectors(db):
    if db.execute("SELECT 1 FROM pg_extension WHERE extname='pg_prewarm'").fetchone():
        db.execute("SELECT pg_prewarm('bene_fit.emb_vector')")


def save_progress(value):
    PROGRESS.parent.mkdir(parents=True,exist_ok=True)
    temp = PROGRESS.with_suffix('.tmp')
    temp.write_text(json.dumps(value),encoding='utf-8')
    temp.replace(PROGRESS)


# Refresh increments are built on the CPU so the graphics card stays with other local models. CPU float32
# and the stored GPU float16 vectors agreed to cosine 0.99999 on 40 samples (2026-12-01).
def index_notices(db):
    """Point every collected Youth Center policy's text fields at embedding inputs. Returns (records, inputs)."""
    import migrate_postgres
    import youth_catalog
    if not db.execute("SELECT to_regclass('bene_fit.notice_emb')").fetchone()[0]:
        db.execute((ROOT/'database/011_notice_embedding.sql').read_text(encoding='utf-8'))
    inputs, links, records = {}, [], 0
    for key, payload in migrate_postgres.latest_notices(db, 'youth-center'):
        made = youth_catalog.record(payload['rows'][0])
        if not made:
            continue
        records += 1
        record_id = migrate_postgres.uid('notice', 'youth-center:' + key)
        for field, text in youth_catalog.embedding_inputs(made):
            hashed = hashlib.sha256(text.encode('utf-8')).hexdigest()
            inputs[hashed] = text
            links.append((record_id, field, hashed))
    with db.transaction(), db.cursor() as cursor:
        cursor.executemany('INSERT INTO bene_fit.emb_input(input_hash,input_cont) VALUES (%s,%s) ON CONFLICT (input_hash) DO NOTHING',
                           list(inputs.items()))
        cursor.executemany('''INSERT INTO bene_fit.notice_emb(src_record_id,fld_nm,emb_input_hash) VALUES (%s,%s,%s)
            ON CONFLICT (src_record_id,fld_nm) DO UPDATE SET emb_input_hash=EXCLUDED.emb_input_hash
            WHERE bene_fit.notice_emb.emb_input_hash<>EXCLUDED.emb_input_hash''', links)
    return records, len(inputs)


def build(limit=0, device='cpu'):
    if limit<0:
        raise ValueError('limit must be nonnegative')
    if device not in ('cpu','cuda'):
        raise ValueError('device must be cpu or cuda')
    with connect() as db:
        if not db.execute('SELECT pg_try_advisory_lock(661127,1)').fetchone()[0]:
            raise RuntimeError('Another PostgreSQL embedding build is running')
        model_id = register(db)
        print('Youth Center policies: %d records, %d inputs' % index_notices(db), flush=True)
        # Input hashes deduplicate identical text across versions and chunks.
        pending = db.execute('''SELECT i.input_hash,i.input_cont FROM bene_fit.emb_input i
            WHERE NOT i.del_yn AND (EXISTS (SELECT 1 FROM bene_fit.current_doc_chunk c WHERE c.emb_input_hash=i.input_hash)
                OR EXISTS (SELECT 1 FROM bene_fit.notice_emb n WHERE n.emb_input_hash=i.input_hash AND NOT n.del_yn))
            AND NOT EXISTS (SELECT 1 FROM bene_fit.emb_vector e WHERE e.emb_model_id=%s AND e.input_hash=i.input_hash)
            ORDER BY i.input_hash LIMIT %s''',(model_id,limit or None)).fetchall()
        before = coverage(db,model_id)
        if not pending:
            print('No new inputs; existing vectors retained',flush=True)
            return before
        progress = {'pid':os.getpid(),'running':True,'phase':'encoding','started_at':time.time(),
                    'run_total':len(pending),'run_completed':0,'model_id':str(model_id),'config_hash':SIGNATURE,
                    'initial_indexed_inputs':before['indexed_inputs'],'device':device}
        try:
            for offset in range(0,len(pending),32):
                batch = pending[offset:offset+32]
                for hashed,text in batch:
                    if hashlib.sha256(text.encode('utf-8')).hexdigest()!=hashed:
                        raise ValueError('Embedding input hash mismatch')
                progress['updated_at'] = time.time()
                save_progress(progress)
                values = encode([text for _,text in batch],CONFIG['document_prompt'],device)
                with db.transaction():
                    with db.cursor() as cursor:
                        cursor.executemany('''INSERT INTO bene_fit.emb_vector(emb_model_id,input_hash,dim_cnt,vec_val)
                            VALUES (%s,%s,%s,%s::vector) ON CONFLICT (emb_model_id,input_hash) DO NOTHING''',
                            [(model_id,hashed,CONFIG['dimensions'],vector_text(vector))
                             for (hashed,_),vector in zip(batch,values)])
                progress.update(run_completed=offset+len(batch),updated_at=time.time(),
                                elapsed_seconds=time.time()-progress['started_at'])
                save_progress(progress)
                if progress['run_completed']%512==0 or progress['run_completed']==len(pending):
                    print(f"Committed {progress['run_completed']}/{len(pending)} inputs",flush=True)
            progress['phase'] = 'finished'
        except BaseException as error:
            progress.update(phase='stopped',error_type=type(error).__name__)
            raise
        finally:
            progress.update(running=False,updated_at=time.time())
            save_progress(progress)
        return coverage(db,model_id)


def activate():
    with connect() as db, db.transaction():
        db.execute('LOCK TABLE bene_fit.emb_model IN EXCLUSIVE MODE')
        row = registered(db)
        if not row or not coverage(db,row[0])['complete']:
            raise RuntimeError('Full current input coverage is required before activation')
        db.execute('UPDATE bene_fit.emb_model SET act_yn=false WHERE act_yn AND id<>%s',(row[0],))
        db.execute('UPDATE bene_fit.emb_model SET act_yn=true WHERE id=%s',(row[0],))


def search(query, limit=5, allow_inactive=False, national=0):
    if not isinstance(query,str) or not query.strip() or len(query)>500 or not 1<=limit<=100 or not 0<=national<=100:
        raise ValueError('Query needs 1-500 characters; limit must be 1-100')
    # Serialize exact scans with encoding on this local server to avoid disk contention.
    with MODEL_LOCK:
        with connect() as db:
            row = registered(db)
            if not row or (not row[1] and not allow_inactive):
                raise RuntimeError('Selected embedding model is not active')
            info = coverage(db,row[0])
            if not info['indexed_inputs']:
                raise RuntimeError('No embeddings available')
            if not QUERY_READY.is_set():
                prewarm_vectors(db)
            device = CONFIG.get('query_device','cpu')
            value = vector_text(encode([query.strip()],CONFIG['query_prompt'],device)[0])
            # Exact cosine search first: no ANN recall loss or stale-candidate overfetch.
            db.execute("SET statement_timeout='20s'")
            rows = db.execute('''WITH distances AS MATERIALIZED (
                SELECT input_hash,(vec_val <=> %s::vector) AS distance
                FROM bene_fit.emb_vector WHERE emb_model_id=%s AND NOT del_yn
            ), eligible AS MATERIALIZED (
                SELECT c.id,c.emb_input_hash,d.benefit_ver_id,c.fld_nm
                FROM bene_fit.current_doc_chunk c JOIN bene_fit.doc d ON d.id=c.doc_id
                WHERE c.emb_input_hash IS NOT NULL
            ), best AS (
                SELECT DISTINCT ON (c.benefit_ver_id) c.benefit_ver_id,c.id,e.distance
                FROM eligible c JOIN distances e ON e.input_hash=c.emb_input_hash
                ORDER BY c.benefit_ver_id,e.distance,c.id
            ), selected AS MATERIALIZED (
                (SELECT * FROM best ORDER BY distance,id LIMIT %s)
                UNION
                -- Central-ministry programs get their own places so local ones cannot crowd them out.
                (SELECT b.* FROM best b JOIN bene_fit.benefit_ver n ON n.id=b.benefit_ver_id
                    WHERE n.meta_json->>'review_group'='national_candidate' ORDER BY b.distance,b.id LIMIT %s)
            ),
            youth_top AS MATERIALIZED (
                SELECT * FROM (SELECT DISTINCT ON (n.src_record_id) n.src_record_id,r.ext_id,n.fld_nm,i.input_cont,e.distance
                    FROM bene_fit.notice_emb n JOIN bene_fit.src_record r ON r.id=n.src_record_id
                    JOIN bene_fit.emb_input i ON i.input_hash=n.emb_input_hash
                    JOIN distances e ON e.input_hash=n.emb_input_hash WHERE NOT n.del_yn
                    ORDER BY n.src_record_id,e.distance,n.fld_nm) best_field
                ORDER BY distance,ext_id LIMIT %s
            ),
            support AS MATERIALIZED (
                SELECT DISTINCT ON (c.benefit_ver_id,c.fld_nm)
                    c.benefit_ver_id,c.id,c.fld_nm,e.distance
                FROM eligible c JOIN distances e ON e.input_hash=c.emb_input_hash
                WHERE c.benefit_ver_id IN (SELECT benefit_ver_id FROM selected)
                    AND c.fld_nm IN ('target','criteria','benefit')
                ORDER BY c.benefit_ver_id,c.fld_nm,e.distance,c.id
            )
            SELECT * FROM (SELECT v.meta_json->>'id' AS rid,c.id AS cid,c.fld_nm AS field,c.chunk_cont AS body,c.loc_json AS locator,v.meta_json AS meta,s.distance::float8 AS distance,
                COALESCE((SELECT jsonb_agg(jsonb_build_object(
                    'chunk_id',x.id,'field',x.fld_nm,'text',x.chunk_cont,'locator',x.loc_json,
                    'cosine',1-h.distance) ORDER BY
                    CASE x.fld_nm WHEN 'target' THEN 0 WHEN 'criteria' THEN 1 ELSE 2 END)
                    FROM support h JOIN bene_fit.doc_chunk x ON x.id=h.id
                    WHERE h.benefit_ver_id=s.benefit_ver_id AND h.id<>s.id),'[]'::jsonb)
            FROM selected s JOIN bene_fit.doc_chunk c ON c.id=s.id
            JOIN bene_fit.benefit_ver v ON v.id=s.benefit_ver_id
            UNION ALL
            SELECT 'youth-center:'||y.ext_id,y.src_record_id::text,y.fld_nm,y.input_cont,jsonb_build_object('policy_field',y.fld_nm),
                jsonb_build_object('source','youth-center'),y.distance::float8,'[]'::jsonb FROM youth_top y) merged
            ORDER BY distance,rid ''',(value,row[0],limit,national,limit)).fetchall()
            results = []
            for rid,cid,field,text,locator,meta,distance,extra in rows:
                primary = {'chunk_id':cid,'field':field,'text':text,'locator':locator,'cosine':1-float(distance)}
                results.append(primary | {'record_id':rid,'source':meta,'assessment':'확인 필요',
                    'evidences':[primary]+extra})
            return {'coverage':info,'query_device':device,'results':results}


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command',required=True)
    sub.add_parser('init'); sub.add_parser('status'); sub.add_parser('activate')
    build_args = sub.add_parser('build'); build_args.add_argument('--limit',type=int,default=0)
    build_args.add_argument('--device',choices=('cpu','cuda'),default='cpu',help='cuda for a full rebuild')
    search_args = sub.add_parser('search'); search_args.add_argument('query')
    search_args.add_argument('--allow-inactive',action='store_true')
    args = parser.parse_args()
    if args.command=='init':
        print(initialize())
    elif args.command=='build':
        print(json.dumps(build(args.limit,args.device)))
    elif args.command=='activate':
        activate(); print('Selected model activated')
    elif args.command=='search':
        print(json.dumps(search(args.query,allow_inactive=args.allow_inactive),ensure_ascii=False))
    else:
        with connect() as db:
            row = registered(db)
            print(json.dumps(coverage(db,row[0]) if row else {'model':None}))


if __name__=='__main__':
    main()
