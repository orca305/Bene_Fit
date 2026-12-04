"""Append refreshed versions for existing source records; never erase history.

Run catalog/build_knowledge first. Default is a read-only plan; --apply validates
the complete SQLite mirror before committing. New source IDs need explicit import.
The current validator is draft-only; reviewed rule revisions need reconciliation
before a future sync can accept them. It fails closed rather than rewriting rules.
"""
import argparse
from collections import Counter
from contextlib import closing
import datetime as dt
import json
import sys
from psycopg import sql
from psycopg.types.json import Jsonb
from check_apis import settings
from build_knowledge import chunks_for
import migrate_postgres
from migrate_postgres import CATALOG, KNOWLEDGE, source_db, uid, packed, digest, verify
from pg_db import connect


def insert(db, table, columns, values):
    names=columns.split(',')
    statement=sql.SQL('INSERT INTO bene_fit.{} ({}) VALUES ({}) ON CONFLICT DO NOTHING').format(
        sql.Identifier(table),sql.SQL(',').join(map(sql.Identifier,names)),
        sql.SQL(',').join(sql.Placeholder() for _ in names))
    db.execute(statement,tuple(Jsonb(x) if isinstance(x,(dict,list)) else x for x in values))


def pending(db, kb):
    known={x[0] for x in db.execute('SELECT old_doc_id FROM bene_fit.doc')}
    rows=kb.execute('SELECT id,record_id,version_hash,current,metadata,fields,snapshot FROM documents')
    result=[]
    for row in rows:
        if row[0] not in known:
            if not row[3]:
                raise ValueError('An unimported historical version needs explicit recovery')
            result.append(row)
    return result


def notice_pending(db):
    """Notices whose collected rows differ from the newest stored snapshot: (provider, id, rows, new)."""
    result=[]
    for provider in migrate_postgres.NOTICE_PROVIDERS:
        stored={ext:payload['rows'] for ext,payload in migrate_postgres.latest_notices(db,provider)}
        groups=migrate_postgres.notice_groups(provider,migrate_postgres.collected_notices(provider))
        for key,group in groups.items():
            if key not in stored or Counter(map(packed,group))!=Counter(map(packed,stored[key])):
                result.append((provider,key,group,key not in stored))
    return result


SOURCE_NAMES = {'applyhome':'청약홈 분양 공고', 'incheon-ih':'인천도시공사 공고', 'bizinfo':'기업마당 지원사업 공고',
                'myhome-wait':'마이홈 예비입주자 대기현황', 'lh-cutline':'LH 건설임대 당첨 합격점수', 'youth-center':'온통청년 청년정책', 'lh-complex':'LH 임대주택 단지'}


def add_notices(db, notices, secrets):
    """Append one snapshot per new or changed notice. Mapping to a program stays a manual review."""
    # A source added after the first import needs its code row before records can point at it.
    for provider in {notice[0] for notice in notices} & SOURCE_NAMES.keys():
        insert(db,'data_src','cd,nm',(provider,SOURCE_NAMES[provider]))
    counts=Counter(notice[0] for notice in notices)
    # The database clock orders snapshots; the host clock may differ from the container.
    now=db.execute('SELECT clock_timestamp()').fetchone()[0]
    # A notice may go back and forth, so each application gets its own run and snapshot identifiers.
    batch=digest(packed([now.isoformat(),sorted([provider,key,digest(packed(group))] for provider,key,group,_ in notices)]))
    for provider,key,group,_ in notices:
        payload={'rows':group,'source':provider,'mapping_status':'unreviewed'}
        if any(secret in packed(payload) for secret in secrets):
            raise ValueError('Credential found in public snapshot')
        run=uid('run','pg-notice:'+provider+':'+batch)
        insert(db,'ingest_run','id,src_cd,ds_nm,start_dttm,end_dttm,stat_cd,fetch_cnt,total_cnt',
               (run,provider,'incremental-notice-sync',now,now,'complete',counts[provider],counts[provider]))
        record=uid('notice',provider+':'+key)
        insert(db,'src_record','id,src_cd,ext_id,type_cd',(record,provider,key,'notice'))
        insert(db,'src_snapshot','id,src_record_id,run_id,cont_hash,raw_json,fetch_dttm',
               (uid('notice-snapshot',provider+':'+key+':'+batch),record,run,digest(packed(payload)),payload,now))


def apply(db, kb, cat, rows, allow_new=False, notices=()):
    if not db.execute('SELECT pg_try_advisory_lock(661127,1)').fetchone()[0]:
        raise RuntimeError('Another embedding/snapshot writer is active')
    db.execute('LOCK TABLE bene_fit.benefit_ver IN SHARE ROW EXCLUSIVE MODE')
    secrets=[x for x in settings().values() if x]
    source_ids={x[0] for x in db.execute('SELECT old_rec_id FROM bene_fit.src_record WHERE old_rec_id IS NOT NULL')}
    unknown={row[1] for row in rows if row[1] not in source_ids}
    if unknown and not allow_new:
        raise ValueError('Unknown source IDs; this sync only appends existing programs')
    records={rid:json.loads(cat.execute('SELECT record FROM benefits WHERE id=?',(rid,)).fetchone()[0])
             for rid in {r[1] for r in rows}}
    for rid in sorted(unknown):
        insert(db,'benefit','id',(uid('program',rid),))
        insert(db,'src_record','id,src_cd,ext_id,type_cd,benefit_id,old_rec_id',
               (uid('record',rid),records[rid]['source'],records[rid]['source_id'],'program',uid('program',rid),rid))
    counts=Counter(records[row[1]]['source'] for row in rows)
    batch=digest(packed(sorted(x[0] for x in rows)))
    now=dt.datetime.now(dt.timezone.utc)
    for doc,rid,hashed,current,raw_meta,raw_fields,raw_snapshot in rows:
        record=records[rid];meta=json.loads(raw_meta);fields=json.loads(raw_fields);snapshot=json.loads(raw_snapshot)
        if digest(packed(snapshot))!=hashed:
            raise ValueError('Snapshot hash mismatch')
        if fields!=chunks_for(record,doc)[0]:
            raise ValueError('Current catalog fields differ from the prepared document')
        public=packed(snapshot)
        if any(secret in public for secret in secrets):
            raise ValueError('Credential found in public snapshot')
        run=uid('run','pg-sync:'+record['source']+':'+batch)
        insert(db,'ingest_run','id,src_cd,ds_nm,start_dttm,end_dttm,stat_cd,fetch_cnt,total_cnt',
               (run,record['source'],'incremental-snapshot-sync',now,now,'complete',counts[record['source']],counts[record['source']]))
        insert(db,'src_snapshot','id,src_record_id,run_id,cont_hash,raw_json,src_url,fetch_dttm',
               (uid('snapshot',doc),uid('record',rid),run,hashed,snapshot,meta.get('source_url'),
                meta.get('detail_checked_at') or meta.get('checked_at') or now))
        db.execute('UPDATE bene_fit.benefit_ver SET current_yn=false WHERE benefit_id=%s AND current_yn',
                   (uid('program',rid),))
        f=record['fields']
        insert(db,'benefit_ver','id,benefit_id,cont_hash,nm,org_nm,cat_cd,summary_cont,fld_json,meta_json,src_cond_json,current_yn,obs_dttm',
               (uid('version',doc),uid('program',rid),hashed,f.get('name') or rid,f.get('agency'),f.get('category'),
                f.get('summary'),f,{k:v for k,v in record.items() if k!='fields'},
                record.get('source_condition_codes',{}),bool(current),meta.get('checked_at') or now))
        insert(db,'benefit_ver_src','benefit_ver_id,src_snapshot_id,fld_map_json',
               (uid('version',doc),uid('snapshot',doc),record.get('provenance',{})))
        insert(db,'doc','id,benefit_ver_id,src_snapshot_id,old_doc_id,parse_ver,cont_hash,fld_json,meta_json',
               (uid('document',doc),uid('version',doc),uid('snapshot',doc),doc,meta.get('pipeline','knowledge-v1'),hashed,fields,meta))
        chunks={}
        for cid,field,start,end,text,retrieval,locator in kb.execute(
                'SELECT id,field,start,end,text,retrieval_text,locator FROM chunks WHERE document_id=?',(doc,)):
            inp=digest(retrieval) if field!='source_condition_codes' else None
            if inp:
                insert(db,'emb_input','input_hash,input_cont',(inp,retrieval))
            insert(db,'doc_chunk','id,doc_id,fld_nm,start_pos,end_pos,chunk_cont,loc_json,split_ver,emb_input_hash',
                   (cid,uid('document',doc),field,start,end,text,json.loads(locator),'knowledge-v1',inp))
            chunks[cid]=(text,start)
        for group,relations in kb.execute('SELECT id,relation_evidence FROM condition_groups WHERE document_id=?',(doc,)):
            insert(db,'rule_set','id,benefit_ver_id,rev_no,rvw_note',
                   (uid('rules',group),uid('version',doc),1,packed({'legacy_group_id':group,'relation_evidence':json.loads(relations)})))
            insert(db,'rule_node','id,rule_set_id,prnt_id,type_cd,subj_role_cd,draft_json',
                   (uid('rule-root',group),uid('rules',group),None,'unresolved',None,{'legacy_group_id':group}))
            for cid,raw in kb.execute('SELECT id,payload FROM condition_drafts WHERE group_id=?',(group,)):
                payload=json.loads(raw)
                insert(db,'rule_node','id,rule_set_id,prnt_id,type_cd,subj_role_cd,draft_json',
                       (uid('condition',cid),uid('rules',group),uid('rule-root',group),'condition','unresolved',payload))
                for chunk in set(payload.get('evidence_chunk_ids',[])):
                    text,start_offset=chunks[chunk]
                    location=payload.get('locator') or {};start=location.get('start');end=location.get('end')
                    if isinstance(start,int) and isinstance(end,int) and start_offset<=start<end<=start_offset+len(text):
                        start,end=start-start_offset,end-start_offset
                    else:
                        start,end=0,len(text)
                    insert(db,'rule_evidence','rule_node_id,rule_set_id,chunk_id,start_pos,end_pos,quote_cont',
                           (uid('condition',cid),uid('rules',group),chunk,start,end,text[start:end]))
    if kb is not None:
        reactivate(db,returned(db,kb))
    add_notices(db,notices,secrets)
    return verify(db)


def returned(db, kb):
    """Current documents whose stored version is no longer current: a source went back to earlier content."""
    current={x[0] for x in db.execute('SELECT id::text FROM bene_fit.benefit_ver WHERE current_yn')}
    return [(doc,rid) for doc,rid in kb.execute('SELECT id,record_id FROM documents WHERE current=1')
            if str(uid('version',doc)) not in current]


def reactivate(db, documents):
    for doc,rid in documents:
        db.execute('UPDATE bene_fit.benefit_ver SET current_yn=false WHERE benefit_id=%s AND current_yn',
                   (uid('program',rid),))
        # Stored versions are immutable: only the current flag moves. The verifier requires the catalog
        # record to equal the stored one, including when it was first observed.
        done=db.execute('UPDATE bene_fit.benefit_ver SET current_yn=true WHERE id=%s',(uid('version',doc),))
        if done.rowcount!=1:raise ValueError('A current document has no stored version')


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    with connect() as db, closing(source_db(KNOWLEDGE)) as kb, closing(source_db(CATALOG)) as cat:
        rows=pending(db,kb)
        notices=notice_pending(db)
        print(json.dumps({'pending_versions':len(rows),'pending_notices':len(notices),'apply':args.apply}),flush=True)
        if args.apply:
            with db.transaction():
                report=apply(db,kb,cat,rows,notices=notices) if rows or notices else verify(db)
            print(json.dumps(report,ensure_ascii=False,default=str))


if __name__=='__main__':
    main()
