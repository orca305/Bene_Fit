"""Plan or load one reviewed notice round as a draft. Default is a read-only plan.

--apply inserts only the missing rows of the manifest, never approves a rule, never
edits a differing row, and commits only when the full database verification passes.
The notice-to-program mapping must already be approved in the manifest by a person.
"""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys
from psycopg.types.json import Jsonb
from housing_notices import candidates,newer_notices
from migrate_postgres import verify,uid
from notice_rounds import (MANIFESTS,TABLES,JSON_COLUMNS,DOC_TYPE,REPR_TYPE,expected,actual,load_manifests,
    require_mapping,text_hash,sources)
from pg_db import ROOT,connect

ORDER=('data_src','ingest_run','src_record','src_snapshot','aply_round','doc','doc_chunk','fact_def','question',
       'rule_set','rule_node','rule_question','rule_evidence')
REHEARSAL='bene_fit_restorecheck_'


def migration_missing(db):
    found={tuple(row) for row in db.execute('''SELECT g.cd,c.cd FROM bene_fit.cmmn_cd g JOIN bene_fit.cmmn_cd c ON c.prnt_cd_id=g.id
        WHERE g.prnt_cd_id IS NULL AND c.use_yn AND NOT c.del_yn AND NOT g.del_yn''').fetchall()}
    return not {('DOC_TYPE',DOC_TYPE),('REPR_TYPE',REPR_TYPE)}<=found


def stale(db,manifest):
    """Reasons the pinned sources are no longer the latest collected ones."""
    reasons=[];notice=manifest['notice']
    if not db.execute('SELECT 1 FROM bene_fit.current_benefit_ver WHERE benefit_id=%s AND cont_hash=%s',
            (uid('program',manifest['program_id']),manifest['benefit_ver_hash'])).fetchone():
        reasons.append('정책 설명의 현재 버전이 아님')
    latest=db.execute('''SELECT s.cont_hash FROM bene_fit.active_src_snapshot s JOIN bene_fit.src_record r ON r.id=s.src_record_id
        WHERE r.src_cd=%s AND r.ext_id=%s ORDER BY s.fetch_dttm DESC,s.id DESC LIMIT 1''',(notice['src_cd'],notice['ext_id'])).fetchone()
    if not latest or latest[0]!=notice['snapshot_hash']:reasons.append('공고 원천의 최신 스냅샷이 아님')
    snapshots=db.execute('''SELECT r.src_cd,s.id,s.fetch_dttm,s.raw_json FROM bene_fit.active_src_snapshot s
        JOIN bene_fit.src_record r ON r.id=s.src_record_id
        WHERE r.type_cd='notice' AND r.src_cd IN ('lh-notice','myhome')''').fetchall()
    observed=[(source,sid,checked,payload['rows']) for source,sid,checked,payload in snapshots]
    if notice['candidate_id'] in newer_notices(observed):reasons.append('뒤에 수집된 정정 공고가 있음')
    if notice['candidate_id'] not in {c['id'] for c in candidates(observed)}:reasons.append('현재 수집 후보에 없는 공고')
    return reasons


def insert(db,table,values):
    if table=='src_record' and values['src_cd']=='lh-notice':
        changed=db.execute('''UPDATE bene_fit.src_record SET benefit_id=%s,map_stat_cd=%s
            WHERE id=%s AND benefit_id IS NULL AND map_stat_cd='unreviewed' ''',
            (values['benefit_id'],values['map_stat_cd'],values['id'])).rowcount
        if changed!=1:raise ValueError('The notice record is already mapped differently')
        return
    # Database time: the host and container clocks may differ.
    if table=='ingest_run':values=values|{'end_dttm':db.execute('SELECT now()').fetchone()[0]}
    if table=='rule_set' and values['stat_cd']!='draft':raise ValueError('The loader inserts drafts only')
    params=[Jsonb(json.loads(v)) if n in JSON_COLUMNS and v is not None else v for n,v in values.items()]
    db.execute(f"INSERT INTO bene_fit.{table}({','.join(values)}) VALUES ({','.join(['%s']*len(values))})",params)


def pending(db,wanted):
    """Split manifest rows into missing and identical; a differing stored row stops the load."""
    found=actual(db);missing={};present={}
    for table in ORDER:
        columns,_=TABLES[table];names=columns.split(',')
        missing[table]=[];present[table]=0
        for key,row in wanted[table].items():
            current=found[table].get(key)
            if current is not None and table=='rule_set':
                at=names.index('stat_cd')
                if row[at]=='approved' and current[at]=='retired':current=current[:at]+('approved',)+current[at+1:]
            if current is None:
                # An unmapped notice record exists but sits outside the review scope until mapped.
                missing[table].append(dict(zip(names,row)))
            elif current==row:present[table]+=1
            else:raise ValueError(f'{table}: a stored row differs from the manifest')
    return missing,present


def load(db,manifest,others=(),apply=False,root=ROOT,verifier=verify):
    # A plan is always rolled back, so its read-only setting never reaches an outer transaction.
    with db.transaction(force_rollback=not apply):
        if not apply:db.execute('SET LOCAL transaction_read_only=on')
        elif not db.execute('SELECT pg_try_advisory_xact_lock(661127,1)').fetchone()[0]:
            raise RuntimeError('Another embedding or snapshot writer is active')
        manifests=[m for m in others if m!=manifest]+[manifest]
        wanted=expected(db,manifests,root);missing,present=pending(db,wanted)
        blockers=[]
        if migration_missing(db):blockers.append('database/008_notice_attachment.sql 미적용')
        try:require_mapping(manifest)
        except ValueError:blockers.append('제도-공고 연결 승인 기록 없음')
        if manifest.get('approval'):blockers.append('적재기는 규칙 승인을 처리하지 않음')
        count=sum(map(len,missing.values()))
        # A fully loaded round stays loaded even after its sources move on.
        if count:blockers+=stale(db,manifest)
        inactive=db.execute('SELECT count(*) FROM bene_fit.aply_round WHERE id=ANY(%s) AND (del_yn OR NOT current_yn)',
            ([key[0] for key in wanted['aply_round']],)).fetchone()[0]
        report={'inactive_rounds':inactive,'apply':apply,'candidate':manifest['notice']['candidate_id'],'to_insert':{t:len(v) for t,v in missing.items() if v},
                'already_present':sum(present.values()),'blockers':blockers,'approved':False}
        if not apply:return report
        if blockers:raise ValueError('Load blocked: '+' / '.join(blockers))
        for table in ORDER:
            for values in missing[table]:insert(db,table,values)
        report['inserted']=count
        report['verification']=verifier(db,manifests,root)['status']
        return report


def template(db,draft_path,root=ROOT):
    """Fill every hash from current sources. A person still records times and mapping approval."""
    draft_file=(root/draft_path).resolve();draft=json.loads(draft_file.read_text(encoding='utf-8'))
    program=draft['program_id'];pdf_hash=draft['source']['pdf_sha256']
    version,=db.execute("SELECT cont_hash FROM bene_fit.current_benefit_ver WHERE meta_json->>'id'=%s",(program,)).fetchone()
    parts=draft['notice_id'].split(':')
    external=f'{parts[1]}:{parts[3]}:{parts[4]}:%:{parts[2]}'
    rows=db.execute('''SELECT r.ext_id,s.cont_hash,s.raw_json FROM bene_fit.active_src_snapshot s
        JOIN bene_fit.src_record r ON r.id=s.src_record_id WHERE r.src_cd='lh-notice' AND r.ext_id LIKE %s
        ORDER BY s.fetch_dttm DESC,s.id DESC''',(external,)).fetchall()
    if len({r[0] for r in rows})!=1:raise ValueError('Expected exactly one LH notice record')
    ext,snapshot,raw=rows[0];notice=raw['rows'][0]
    published=datetime.strptime(notice['PAN_DT'],'%Y%m%d').strftime('%Y-%m-%dT00:00:00+09:00')
    pages=root/'data/review/attachments'/(pdf_hash+'.pages.json')
    manifest={'manifest_version':1,'program_id':program,'benefit_ver_hash':version,
        'notice':{'candidate_id':draft['notice_id'],'src_cd':'lh-notice','ext_id':ext,'snapshot_hash':snapshot},
        'attachment':{'file_id':draft['source']['file_id'],'pdf_sha256':pdf_hash,
            'pages_sha256':hashlib.sha256(pages.read_bytes()).hexdigest(),'page_count':draft['source']['page_count'],
            'extractor':'pypdf 6.21.4 layout'},
        'round':{'rev_no':1,'title':notice['PAN_NM'],'published_at':published,'apply_start':None,'apply_end':None,
            'period_verified':False,'source_status':notice.get('PAN_SS')},
        'rules':{'draft_path':Path(draft_path).as_posix(),'draft_sha256':text_hash(draft_file),
            'variant':draft['scope'],'rev_no':1},
        'mapping_approval':None,'approval':None}
    sources(manifest,root)
    return manifest


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest',type=Path,nargs='?')
    parser.add_argument('--template',metavar='DRAFT',help='Print a manifest for a rule draft path; nothing is written')
    parser.add_argument('--database',help='Use another database, for example a restored rehearsal copy')
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    if bool(args.template)==bool(args.manifest):parser.error('Give either a manifest or --template')
    with connect(database=args.database) as db:
        if args.template:
            with db.transaction(force_rollback=True):
                db.execute('SET LOCAL transaction_read_only=on')
                print(json.dumps(template(db,args.template),ensure_ascii=False,indent=2))
            return
        path=args.manifest.resolve();manifest=json.loads(path.read_text(encoding='utf-8'))
        listed=path.parent==MANIFESTS.resolve()
        if args.apply and not listed and not db.info.dbname.startswith(REHEARSAL):
            parser.error('Outside a rehearsal copy the manifest must be committed under config/rounds')
        report=load(db,manifest,load_manifests(),args.apply)
        print(json.dumps({'database':db.info.dbname}|report,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
