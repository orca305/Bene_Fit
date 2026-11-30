"""Notice round reconciliation: synthetic comparisons, and rollback-only database checks.

The native checks need a restored copy: --native bene_fit_restorecheck_<name>.
They insert rows and one synthetic approval inside transactions that are rolled back.
"""
import copy
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from psycopg.types.json import Jsonb
import notice_rounds as module
from notice_rounds import TABLES,JSON_COLUMNS,compare,expected,reconcile,actual,text_hash
from pg_db import ROOT

CANDIDATE='lh:2015122300021149:03:06:10'


def rejects(action,text):
    try:action()
    except Exception as error:
        assert text in str(error),f'expected "{text}", got {type(error).__name__}: {error}'
        return
    raise AssertionError(f'accepted although "{text}" was expected')


def synthetic():
    empty={t:{} for t in TABLES}
    row=('r','v','round','initial_youth',1,'draft','partial',None,None,None,None,None,'note')
    wanted=copy.deepcopy(empty);wanted['rule_set'][('r',)]=row
    assert compare(wanted,copy.deepcopy(wanted))=={t:int(t=='rule_set') for t in TABLES}
    rejects(lambda:compare(wanted,empty),'manifest rows are missing')
    rejects(lambda:compare(empty,wanted),'rows are in no manifest')
    changed=copy.deepcopy(wanted);changed['rule_set'][('r',)]=row[:5]+('approved',)+row[6:]
    rejects(lambda:compare(wanted,changed),'differs in stat_cd')
    retired=copy.deepcopy(wanted);retired['rule_set'][('r',)]=row[:5]+('retired',)+row[6:]
    rejects(lambda:compare(wanted,retired),'differs in stat_cd')
    compare(changed,retired)
    rows={t:{} for t in TABLES};module.add(rows,'data_src',('a','b'));module.add(rows,'data_src',('a','b'))
    rejects(lambda:module.add(rows,'data_src',('a','c')),'disagree')
    rejects(lambda:module.moment('2026-11-30T10:00:00'),'UTC offset')
    with TemporaryDirectory() as directory:
        a=Path(directory)/'a';b=Path(directory)/'b';a.write_bytes(b'x\ny\n');b.write_bytes(b'x\r\ny\r\n')
        assert text_hash(a)==text_hash(b)
        assert module.load_manifests(Path(directory)/'absent')==[]
    print('Notice round comparisons, retirement, conflicts and stable hashes: PASS')


def build_manifest(db,root,remove_unresolved=False):
    """Pin the real draft and attachment into a temporary project root. Test fixture, not an approval."""
    draft=json.loads((ROOT/'config/youth_path_draft.json').read_text(encoding='utf-8'))
    if remove_unresolved:
        draft['nodes']=[n for n in draft['nodes'] if n['type']!='unresolved'];draft['open_items']=[]
    (root/'config').mkdir(parents=True,exist_ok=True)
    name='config/resolved.json' if remove_unresolved else 'config/draft.json'
    (root/name).write_text(json.dumps(draft,ensure_ascii=False),encoding='utf-8')
    pdf_hash=draft['source']['pdf_sha256'];folder=root/'data/review/attachments';folder.mkdir(parents=True,exist_ok=True)
    for suffix in ('.pdf','.pages.json'):
        shutil.copyfile(ROOT/'data/review/attachments'/(pdf_hash+suffix),folder/(pdf_hash+suffix))
    program=draft['program_id']
    version_hash,=db.execute("SELECT cont_hash FROM bene_fit.current_benefit_ver WHERE meta_json->>'id'=%s",(program,)).fetchone()
    ext,snapshot_hash=db.execute('''SELECT r.ext_id,s.cont_hash FROM bene_fit.src_record r JOIN bene_fit.active_src_snapshot s
        ON s.src_record_id=r.id WHERE r.src_cd='lh-notice' AND r.ext_id LIKE '2015122300021149:%%' ''').fetchone()
    pages_bytes=(folder/(pdf_hash+'.pages.json')).read_bytes()
    return {'manifest_version':1,'program_id':program,'benefit_ver_hash':version_hash,
        'notice':{'candidate_id':CANDIDATE,'src_cd':'lh-notice','ext_id':ext,'snapshot_hash':snapshot_hash},
        'attachment':{'file_id':'69617331','pdf_sha256':pdf_hash,'pages_sha256':module.hashlib.sha256(pages_bytes).hexdigest(),
            'page_count':25,'extractor':'pypdf 6.21.4 layout'},
        'round':{'rev_no':1,'title':'Rehearsal round','published_at':'2026-11-18T00:00:00+09:00',
            'apply_start':'2026-11-30T10:00:00+09:00','apply_end':'2026-12-02T16:00:00+09:00',
            'period_verified':False,'source_status':None},
        'rules':{'draft_path':name,'draft_sha256':text_hash(root/name),'variant':'initial_youth','rev_no':1},
        'approval':None}


def insert_rows(db,wanted):
    """Write expected rows in dependency order. The production loader is a later step."""
    order=('data_src','ingest_run','src_record','src_snapshot','aply_round','doc','doc_chunk','fact_def','question',
           'rule_set','rule_node','rule_question','rule_evidence')
    for table in order:
        columns,_=TABLES[table];names=columns.split(',')
        for row in wanted[table].values():
            values=dict(zip(names,row))
            if table=='src_record' and values['src_cd']=='lh-notice':
                db.execute('UPDATE bene_fit.src_record SET benefit_id=%s,map_stat_cd=%s WHERE id=%s',
                           (values['benefit_id'],values['map_stat_cd'],values['id']));continue
            if table=='ingest_run':values['end_dttm']=db.execute('SELECT now()').fetchone()[0]
            if table=='rule_set' and values['stat_cd']!='draft':raise ValueError('Fixtures insert drafts only')
            params=[Jsonb(json.loads(v)) if n in JSON_COLUMNS and v is not None else v for n,v in values.items()]
            db.execute(f"INSERT INTO bene_fit.{table}({','.join(values)}) VALUES ({','.join(['%s']*len(values))})",params)


def native(database):
    from pg_db import connect
    from migrate_postgres import verify
    if not database.startswith('bene_fit_restorecheck_'):
        raise ValueError('Native checks run only on a bene_fit_restorecheck_ copy')
    with connect(database=database) as db,TemporaryDirectory() as directory:
        assert db.info.dbname==database
        root=Path(directory)
        class Undo(Exception):pass
        def trial(action):
            with db.transaction(force_rollback=True):action()
        before=db.execute('SELECT count(*) FROM bene_fit.cmmn_cd').fetchone()[0]
        with db.transaction(force_rollback=True):
            migration=(ROOT/'database/008_notice_attachment.sql').read_text(encoding='utf-8')
            db.execute(migration);db.execute(migration)
            assert db.execute('SELECT count(*) FROM bene_fit.cmmn_cd').fetchone()[0] in (before,before+2)
            manifest=build_manifest(db,root)
            baseline=verify(db,[],root);assert baseline['review_scope']['review_rows']==0
            print('baseline without rounds: passed',flush=True)
            rejects(lambda:reconcile(db,[manifest],root),'manifest rows are missing')
            def loaded():
                insert_rows(db,expected(db,[manifest],root))
                report=verify(db,[manifest],root)
                assert report['counts']==baseline['counts'],'mirror counts must not include round rows'
                print('one draft round loaded:',report['review_scope'],flush=True)
                rejects(lambda:reconcile(db,[],root),'rows are in no manifest')
                other=copy.deepcopy(manifest);other['round']['title']='Different title'
                rejects(lambda:reconcile(db,[other],root),'aply_round: review row differs in ttl')
                for key,value,message in [('benefit_ver_hash','0'*64,'policy version'),('approval',{'reviewer':'x'},'Approval needs')]:
                    bad=copy.deepcopy(manifest);bad[key]=value
                    rejects(lambda:reconcile(db,[bad],root),message)
                bad=copy.deepcopy(manifest);bad['rules']['draft_sha256']='0'*64
                rejects(lambda:reconcile(db,[bad],root),'Rule draft changed')
                pages=root/'data/review/attachments'/(manifest['attachment']['pdf_sha256']+'.pages.json')
                original=pages.read_bytes();pages.write_bytes(original+b' ')
                rejects(lambda:reconcile(db,[manifest],root),'Extracted text changed');pages.write_bytes(original)
                def extra_chunk():
                    db.execute('''INSERT INTO bene_fit.doc_chunk(id,doc_id,fld_nm,start_pos,end_pos,chunk_cont,loc_json,split_ver)
                        SELECT repeat('a',64),doc_id,'page_099',0,1,'x','{}',split_ver FROM bene_fit.doc_chunk
                        WHERE split_ver=%s LIMIT 1''',(module.SPLIT,))
                    rejects(lambda:reconcile(db,[manifest],root),'doc_chunk: 1 rows are in no manifest')
                trial(extra_chunk)
                def extra_mapping():
                    db.execute('''UPDATE bene_fit.src_record SET benefit_id=(SELECT benefit_id FROM bene_fit.aply_round LIMIT 1),
                        map_stat_cd='confirmed' WHERE id=(SELECT id FROM bene_fit.src_record WHERE src_cd='myhome' LIMIT 1)''')
                    rejects(lambda:reconcile(db,[manifest],root),'src_record: 1 rows are in no manifest')
                trial(extra_mapping)
                def unlisted_fact():
                    db.execute("INSERT INTO bene_fit.fact_def(cd,value_type_cd,descr,compare_yn) VALUES ('unlisted','boolean','x',true)")
                    rejects(lambda:reconcile(db,[manifest],root),'fact_def: 1 rows are in no manifest')
                trial(unlisted_fact)
                def soft_deleted():
                    db.execute('UPDATE bene_fit.aply_round SET del_yn=true')
                    assert db.execute('SELECT bool_and(del_yn) FROM bene_fit.rule_set WHERE aply_round_id IS NOT NULL').fetchone()[0]
                    reconcile(db,[manifest],root)
                trial(soft_deleted)
            trial(loaded)
            def approved():
                resolved=build_manifest(db,root,remove_unresolved=True)
                insert_rows(db,expected(db,[resolved],root))
                approval={'eff_start':'2026-11-18','eff_end':'2026-11-18','ref_basis':'Synthetic rehearsal','coverage':'partial',
                    'reviewer':'test-only','reviewed_at':'2026-12-01T00:00:00+09:00','note':'Rolled back; not a real approval'}
                db.execute('''UPDATE bene_fit.rule_set SET stat_cd='approved',eff_start_dt=%s,eff_end_dt=%s,ref_basis=%s,
                    rvwr_id=%s,review_dttm=%s,rvw_note=%s WHERE aply_round_id IS NOT NULL''',
                    [approval[k] for k in ('eff_start','eff_end','ref_basis','reviewer','reviewed_at','note')])
                rejects(lambda:reconcile(db,[resolved],root),'rule_set: review row differs')
                listed=resolved|{'approval':approval}
                report=verify(db,[listed],root);assert report['approved_rules']==1
                print('approval listed in manifest: passed',flush=True)
                other=resolved|{'approval':approval|{'reviewer':'someone-else'}}
                rejects(lambda:reconcile(db,[other],root),'differs in rvwr_id')
                db.execute("UPDATE bene_fit.rule_set SET stat_cd='retired' WHERE aply_round_id IS NOT NULL")
                reconcile(db,[listed],root)
            trial(approved)
            def mirror_approval():
                # The approval trigger blocks unresolved drafts; disable it only inside this rolled-back copy.
                db.execute('ALTER TABLE bene_fit.rule_set DISABLE TRIGGER review_rules')
                db.execute('''UPDATE bene_fit.rule_set SET stat_cd='approved',eff_start_dt='2026-01-01',ref_basis='x',rvwr_id='x',
                    review_dttm=now(),rvw_note='x' WHERE id=(SELECT id FROM bene_fit.rule_set WHERE aply_round_id IS NULL LIMIT 1)''')
                rejects(lambda:verify(db,[],root),'unexpectedly approved')
            trial(mirror_approval)
        assert db.execute('SELECT count(*) FROM bene_fit.cmmn_cd').fetchone()[0]==before
        assert db.execute('SELECT count(*) FROM bene_fit.aply_round').fetchone()[0]==0
    print('Native round reconciliation, tamper rejection, approval gate and rollback: PASS')


if __name__=='__main__':
    synthetic()
    if '--native' in sys.argv:native(sys.argv[sys.argv.index('--native')+1])
