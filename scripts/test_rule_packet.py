"""Native rollback-only pilot/packet/API checks; no real rule is approved."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import housing_notices
from threading import Thread
from http.server import ThreadingHTTPServer
from urllib.request import urlopen
from urllib.error import HTTPError
from pg_db import connect
from prepare_rule_pilot import prepare,FACT,QUESTION
from rule_packet import packet
from serve_catalog import Handler


def main():
    identifier='gov24:999000000026'
    with connect() as db:
        with TemporaryDirectory() as directory,patch.object(housing_notices,'REVIEW_DIR',Path(directory)):
            original=housing_notices.for_program(db,identifier)['candidates'][0]
            report={'candidate':original,'approved':False,'page_date_conflict':True,'exported_at':'synthetic',
                'official_page':{'url':original['source_url'],'sha256':'synthetic','application_period_observations':[]}}
            path=housing_notices.review_path(original['id'])
            path.write_text(json.dumps(report),encoding='utf-8')
            attached=housing_notices.for_program(db,identifier)['candidates'][0]
            assert attached['page_review']['conflict']
            report['candidate']['observations'][0]['raw']='stale synthetic snapshot'
            path.write_text(json.dumps(report),encoding='utf-8')
            assert 'page_review' not in housing_notices.for_program(db,identifier)['candidates'][0]
        before=db.execute('SELECT count(*) FROM bene_fit.rule_set WHERE stat_cd!=\'draft\'').fetchone()[0]
        with db.transaction(force_rollback=True):
            prepare(db,True);prepare(db,True)
            result=packet(db,identifier)
            notices=result['housing_notices']['candidates']
            assert notices and all(not n['verified'] and n['eligibility_reference_date'] is None for n in notices)
            assert all(o['snapshot_id'] for n in notices for o in n['observations'])
            linked=[n for r in result['rules'] for n in r['nodes'] if n['fact']==FACT]
            assert len(linked)==1 and linked[0]['questions'][0]['id']==QUESTION
            assert linked[0]['subject']=='applicant' and linked[0]['value']==39
            assert linked[0]['evidence'] and all(e['valid'] for e in linked[0]['evidence'])
            assert all(r['status']=='draft' and r['blockers'] for r in result['rules'])
            with db.transaction(force_rollback=True):
                db.execute("UPDATE bene_fit.question SET help_cont='conflicting synthetic help' WHERE id=%s",(QUESTION,))
                try:prepare(db,True)
                except ValueError as error:assert str(error)=='Question definition conflict'
                else:raise AssertionError('Question definition conflict accepted')
            with db.transaction(force_rollback=True):
                db.execute('UPDATE bene_fit.rule_question SET del_yn=true WHERE question_id=%s',(QUESTION,))
                try:prepare(db,True)
                except ValueError as error:assert str(error)=='A deleted question link needs explicit review'
                else:raise AssertionError('Deleted link silently restored')
            version=result['version_id']
            db.execute('UPDATE bene_fit.benefit_ver SET current_yn=false WHERE id=%s',(version,))
            assert packet(db,identifier) is None
        assert db.execute('SELECT count(*) FROM bene_fit.rule_set WHERE stat_cd!=\'draft\'').fetchone()[0]==before
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    def get(path):
        try:r=urlopen(f'http://127.0.0.1:{server.server_port}'+path,timeout=30)
        except HTTPError as error:r=error
        with r:return r.status,r.read().decode()
    try:
        code,body=get('/api/rules?id='+identifier);assert code==200
        assert json.loads(body)['record_id']==identifier
        assert json.loads(body)['housing_notices']['candidates']
        assert get('/api/rules?id=missing')[0]==404
        for path in ['/api/rules','/api/rules?id=a&id=b','/api/rules?id=a&age=20','/api/rules?id=']:
            assert get(path)[0]==400
        assert get('/rules.js')[0]==200
        code,body=get('/benefit?id='+identifier)
        assert code==200 and 'rule-check-output' in body and '/rules.js' in body
    finally:server.shutdown();server.server_close();thread.join()
    print('Pilot idempotence, current-source quotes, stale-version exclusion, public-only HTTP and rollback: PASS')


if __name__=='__main__':main()
