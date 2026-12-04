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
from pg_catalog import records, coverage, org_regions, missing_ids, AFFILIATED_TYPES
from profile_ui import REGIONS
from serve_catalog import Handler


def check_org_regions():
    rows=[('gu','서울특별시 영등포구','시군구','318'),('do','경기도','광역시도','641'),
          ('twice-a','부산광역시 중구','시군구','999'),('twice-b','대구광역시 중구','시군구','999'),
          ('found','재단법인영등포구미래교육재단','지방출자_출연기관','318'),('corp','경기평택항만공사','지방공기업','641'),
          ('school','대구광역시교육청','교육청','701'),('unknown-office','어느교육청','교육청','702'),
          ('two','어느재단','지방출자_출연기관','999'),('none','어느재단','지방출자_출연기관','000'),
          ('conflict','부산광역시시설공단','지방공기업','318'),('nation','한국장학재단','공공기관','318')]
    result=org_regions(rows,REGIONS)
    assert sorted(result)==['corp','found','school']
    assert result['found']=={'org_type':'지방출자_출연기관','org_region':'서울특별시','org_places':['영등포구']}
    assert result['corp']['org_region']=='경기도' and result['corp']['org_places']==[]
    assert result['school']=={'org_type':'교육청','org_region':'대구광역시','org_places':[]}


def main():
    check_org_regions()
    with closing(sqlite3.connect((ROOT/'data/normalized/catalog.sqlite').as_uri()+'?mode=ro',uri=True)) as sqlite:
        original={rid:json.loads(raw) for rid,raw in sqlite.execute('SELECT id,record FROM benefits')}
    with connect() as db:
        migrated={row['id']:row for row in records(db)}
        assert migrated==original
        gone=missing_ids(db)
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
        actual=[row for row in json.loads(body)['records'] if row['source']!='youth-center']  # youth policies are checked in test_youth_catalog
        fields=('name','agency','category','summary','target','criteria','benefit','region','district','life_stage')
        expected=[]
        for rid in sorted(original):
            row=original[rid]
            expected.append({k:row.get(k) for k in ('id','source','review_group','detail_available')} | {
                'fields':{k:v for k,v in row['fields'].items() if k in fields},
                'source_condition_codes':{k:v for k,v in row.get('source_condition_codes',{}).items() if k in ('JA0110','JA0111')}})
        owners={row['id']:{k:row.pop(k) for k in ('org_type','org_region','org_places')} for row in actual if 'org_type' in row}
        assert {row['id'] for row in actual if row.pop('source_missing',False)}==gone
        from deadlines import catalog_fields
        # Derived fields: the single dated period, and programs unseen for weeks (none right after a refresh).
        for row in actual:
            assert isinstance(row.pop('topics'),list); row.pop('audience',None)  # fields derived by the server
            derived=catalog_fields(original[row['id']]['fields'].get('deadline'))
            assert {k:row.pop(k) for k in ('apply_start','apply_end','apply_kind','apply_text') if k in row}==derived
            assert not row.pop('source_gone',False) or row['id'] in gone
        assert actual==expected
        assert owners
        for rid,owner in owners.items():
            assert owner['org_type']==original[rid]['fields']['agency_type'] and owner['org_type'] in (*AFFILIATED_TYPES,'교육청')
            assert owner['org_region'] in REGIONS
        rid=sorted(original)[0]
        assert get('/benefit?'+urlencode({'id':rid}))[0]==200
        assert get('/benefit?id=missing')[0]==404
        if gone:
            assert '원본 목록에서 확인되지 않은' in get('/benefit?'+urlencode({'id':sorted(gone)[0]}))[1]
        status,payload=get('/api/refresh-status');assert status==200
        assert not set(json.loads(payload))&{'error','backup','batch'}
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
