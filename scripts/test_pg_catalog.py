"""Read-only checks of migrated PostgreSQL and its real HTTP catalog/detail routes."""
from contextlib import closing
import json
import sqlite3
import threading
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen
from pg_db import ROOT, connect
from pg_catalog import records, coverage
from serve_catalog import Handler


def main():
    with closing(sqlite3.connect((ROOT/'data/normalized/catalog.sqlite').as_uri()+'?mode=ro',uri=True)) as sqlite:
        original={rid:json.loads(raw) for rid,raw in sqlite.execute('SELECT id,record FROM benefits')}
    with connect() as db:
        migrated={row['id']:row for row in records(db)}
        assert migrated==original
    state=coverage()
    assert 0<=state['indexed_chunks']<=state['eligible_chunks']
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    base=f'http://127.0.0.1:{server.server_port}'
    def get(path):
        try: response=urlopen(base+path,timeout=60)
        except HTTPError as error: response=error
        with response:return response.status,response.read().decode('utf-8')
    try:
        assert get('/')[0]==200
        status,body=get('/api/catalog');assert status==200
        actual=json.loads(body)['records']
        fields=('name','agency','category','summary','target','criteria','benefit','region','district','life_stage')
        expected=[]
        for rid in sorted(original):
            row=original[rid]
            expected.append({k:row.get(k) for k in ('id','source','review_group','detail_available')} | {
                'fields':{k:v for k,v in row['fields'].items() if k in fields},
                'source_condition_codes':{k:v for k,v in row.get('source_condition_codes',{}).items() if k in ('JA0110','JA0111')}})
        assert actual==expected
        rid=sorted(original)[0]
        assert get('/benefit?'+urlencode({'id':rid}))[0]==200
        assert get('/benefit?id=missing')[0]==404
        assert get('/.env.postgres')[0]==404
        semantic_status,semantic_payload=get('/api/semantic?purpose=birth')
        assert semantic_status==(200 if state['active'] else 503),(semantic_status,semantic_payload[:250])
        if state['active']:
            semantic=json.loads(semantic_payload)
            assert semantic['results'] and semantic['coverage']['model']==state['model']
            assert all(x['assessment']=='확인 필요' and x['text'] and x['locator'] for x in semantic['results'])
            for hit in semantic['results']:
                pieces=hit['evidences']
                assert 1<=len(pieces)<=4 and pieces[0]['chunk_id']==hit['chunk_id']
                assert len({x['chunk_id'] for x in pieces})==len(pieces)
                assert all(x['text'] and x['locator'] for x in pieces)
        assert get('/api/semantic?purpose=birth&age=30')[0]==400
        status,payload=get('/api/embedding-status')
        assert status==200 and json.loads(payload)['coverage']['backend']=='postgresql'
        assert json.loads(payload)['coverage']['indexed_chunks']>=state['indexed_chunks']
    finally:
        server.shutdown();server.server_close();thread.join()
    print('PostgreSQL: original catalog, HTTP detail, privacy, model readiness and semantic route checks passed')


if __name__=='__main__':main()
