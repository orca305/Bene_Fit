"""Refresh merge and file promotion guards; --native DATABASE rehearses on a restored copy.

The native check simulates a new collection from the live files, so it makes no API requests. It builds
staging folders under data/refresh, applies them inside rolled-back transactions and removes the folders.
"""
import contextlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

import refresh_data as refresh


def rows(*pairs):
    return [{'id':i, 'text':text, 'views':views} for i, text, views in pairs]


def unit():
    old = rows(('a','1',1), ('b','1',1), ('c','1',1))
    merged, change = refresh.merge_rows(old, rows(('d','1',1), ('b','2',5), ('a','1',9)), 'id', ('views',))
    assert merged == rows(('a','1',1), ('b','2',5), ('c','1',1), ('d','1',1))
    assert change == {'added':{'d'}, 'changed':{'b'}, 'missing':{'c'}}
    for bad in (rows(('a','1',1), ('a','2',1)), rows(('','1',1))):
        try: refresh.merge_rows(old, bad, 'id')
        except ValueError: pass
        else: raise AssertionError('Duplicate or empty IDs accepted')
    for name in ('..', '20990101', '../20990101-000000'):
        try: refresh.folder(name)
        except ValueError: pass
        else: raise AssertionError(name)
    # Notices have several rows per identifier; row numbers alone are not a change.
    def notice(pan, row, status='공고중'):
        return {'PAN_ID':pan, 'RNUM':row, 'ALL_CNT':'9', 'PAN_SS':status}
    stored = [notice('a', '1'), notice('b', '2'), notice('b', '3', '접수중'), notice('c', '4')]
    merged, change = refresh.merge_notices('lh-notice', stored,
        [notice('d', '1'), notice('a', '7'), notice('b', '8'), notice('b', '9', '접수마감')])
    assert change == {'added':{'d::::'}, 'changed':{'b::::'}, 'missing':{'c::::'}}, change
    assert merged == [notice('a', '1'), notice('b', '8'), notice('b', '9', '접수마감'), notice('c', '4'), notice('d', '1')]
    # Missing details are filled a share at a time; a limit stops only that source.
    with tempfile.TemporaryDirectory() as temp:
        live, fresh = Path(temp)/'live', Path(temp)/'fresh'
        for source in refresh.WELFARE:
            refresh.write(fresh/source/'catalog.json', [{'servId':source[8]+str(i)} for i in range(6)])
        refresh.write(live/'welfare-local-detail/l0.json', {})
        queue = refresh.backfill_queue(live, fresh, {('welfare-local', 'l1')})
        assert queue['welfare-local'] == ['l2', 'l3', 'l4', 'l5'] and len(queue['welfare-central']) == 6
        asked = []
        def fetch(source, service_id):
            asked.append(service_id)
            refresh.collection.calls += 1
            if service_id == 'c1':
                refresh.write(fresh/f'{source}-detail/{service_id}.json', {'result':{'http_status':429}})
                raise RuntimeError('HTTP_ERROR')
            return {'result':{'status':'OK', 'response':{'_xml_tree':{'servId':'other' if service_id == 'l2' else service_id,
                                                                  'servNm':'x'}}}}
        saved = refresh.collection.calls, refresh.collection.BUDGET
        with refresh.patched((refresh.details, 'fetch_detail', fetch)):
            report = refresh.backfill_details(fresh, queue, {'welfare-central':5, 'welfare-local':3}, set())
            skipped = refresh.backfill_details(fresh, queue, {'welfare-central':5}, {'welfare-central'})
        refresh.collection.calls, refresh.collection.BUDGET = saved
        assert asked == ['c0', 'c1', 'l2', 'l3', 'l4'], asked
        assert report['welfare-central'] == {'missing':6, 'fetched':1, 'failed':1, 'stop_reason':'HTTP 429'}
        assert report['welfare-local'] == {'missing':4, 'fetched':2, 'failed':1, 'stop_reason':None}
        assert skipped['welfare-central']['stop_reason'] and skipped['welfare-local']['fetched'] == 0
    try: refresh.apply('20990101-000000', rehearse='bene_fit')
    except ValueError as error: assert 'restorecheck' in str(error)
    else: raise AssertionError('Rehearsal accepted the production database')
    with tempfile.TemporaryDirectory() as temp:
        base, live = Path(temp)/'batch', Path(temp)/'live'
        def content(top, name):
            path = top/name
            return (path/'marker' if path.is_dir() else path).read_text()
        for top, value in ((base/'root', 'new'), (live, 'old')):
            for name in refresh.PROMOTED:
                path = top/name
                if not Path(name).suffix: path = path/'marker'
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(value)
        moved = []
        refresh.move_files(base, live, moved)
        assert all(content(live, name) == 'new' and content(base/'previous', name) == 'old' for name in refresh.PROMOTED)
        refresh.undo_moves(moved)
        assert all(content(live, name) == 'old' and content(base/'root', name) == 'new' for name in refresh.PROMOTED)
        shutil.rmtree(base/'root/data/conditions')
        try: refresh.move_files(base, live, moved)
        except RuntimeError: refresh.undo_moves(moved)
        else: raise AssertionError('A missing built file was ignored')
        assert all(content(live, name) == 'old' for name in refresh.PROMOTED)
    print('Refresh merge, batch names, rehearsal guard and file promotion rollback: PASS')


def simulate(batch, source_root, mutate):
    """Write a fresh collection folder from existing files, as the network step would."""
    fresh = refresh.folder(batch)/'fresh'
    data = {name:refresh.load(source_root/'data/collection'/name/'catalog.json') for name in refresh.KEYS}
    mutate(data)
    summary = {'sources':{}}
    for name, values in data.items():
        refresh.write(fresh/name/'catalog.json', values)
        refresh.write(fresh/name/'page-0001.json', {'params':{}, 'records':values,
                      'result':{'status':'OK', 'checked_at':'2099-01-01T00:00:00+00:00'}})
        summary['sources'][name] = {'status':'COMPLETE', 'rows':len(values)}
    refresh.write(fresh/'summary.json', summary)


def native(database):
    import migrate_postgres
    import sync_postgres
    from pg_db import connect
    batches = ['20990101-000000', '20990101-000001', '20990101-000002', '20990101-000003', '20990101-000004']
    for batch in batches:
        if refresh.folder(batch).exists(): raise RuntimeError(f'Remove the old test folder {batch} first')
    live_before = refresh.live_state(refresh.ROOT)
    picked = {}

    def views(data):
        for name, fields in refresh.VOLATILE.items():
            for row in data[name][:200]:
                row[fields[0]] = str(int(row.get(fields[0]) or 0)+1)

    def content(data):
        views(data)
        local = data['welfare-local']
        picked.update(changed_local=local[0]['servId'], missing_local=local[1]['servId'])
        local[0] = local[0] | {'servDgst':local[0]['servDgst']+' (합성 변경)'}
        del local[1]
        local.append(local[2] | {'servId':'WLF99999999991', 'servNm':'합성 새 지자체 제도'})
        detail = data['gov24-detail']
        picked['changed_gov'] = detail[0]['서비스ID']
        detail[0] = detail[0] | {'지원내용':str(detail[0].get('지원내용'))+' (합성 변경)'}
        gone = data['gov24-list'][1]['서비스ID']
        picked['missing_gov'] = gone
        for name in ('gov24-list', 'gov24-detail', 'gov24-conditions'):
            added = next(x for x in data[name] if x['서비스ID'] == data['gov24-list'][2]['서비스ID'])
            data[name] = [x for x in data[name] if x['서비스ID'] != gone] + [added | {'서비스ID':'999999999999'}]

    try:
        simulate(batches[0], refresh.ROOT, views)
        same = refresh.prepare(batches[0])
        assert same['records']['added'] == same['records']['changed'] == same['records']['removed'] == 0, same['records']
        plan = refresh.apply(batches[0], rehearse=database)
        assert plan['new_versions'] == 0 and plan['verified'] == 'passed' and not plan['applied'], plan
        print('View counts only: no new versions', flush=True)

        simulate(batches[1], refresh.ROOT, content)
        report = refresh.prepare(batches[1])
        assert report['records'] == {'before':same['records']['before'], 'after':same['records']['before']+2,
                                     'added':2, 'changed':2, 'removed':0}, report['records']
        assert sorted(report['missing_records']) == sorted([
            'gov24:'+picked['missing_gov'], 'welfare-local:'+picked['missing_local']]), report['missing_records']
        assert refresh.apply(batches[1])['new_versions'] == 4
        with connect(database=database) as db:
            count = lambda: db.execute('SELECT (SELECT count(*) FROM bene_fit.benefit),(SELECT count(*) FROM bene_fit.benefit_ver)').fetchone()
            before = count()
        result = refresh.apply(batches[1], rehearse=database)
        assert (result['new_programs'], result['new_versions'], result['missing_programs'], result['verified']) == (2, 4, 2, 'passed'), result
        with connect(database=database) as db:
            assert count() == before
        print('Changed, added and missing programs verified and rolled back', flush=True)

        # The source returns to exactly its earlier record: the stored version becomes current again.
        # (A record that returns with a new view count is simply stored as another version.)
        original = next(x for x in refresh.load(refresh.ROOT/'data/collection/welfare-local/catalog.json')
                        if x['servId'] == picked['changed_local'])
        def revert(data):
            data['welfare-local'] = [original if x['servId'] == picked['changed_local'] else x
                                     for x in data['welfare-local']]
        staged = refresh.folder(batches[1])/'root'
        simulate(batches[2], staged, revert)
        assert refresh.prepare(batches[2], live_root=staged)['returned_versions'] == 1
        with connect(database=database) as db, db.transaction(force_rollback=True):
            record = 'welfare-local:'+picked['changed_local']
            current = lambda: db.execute("""SELECT fld_json->>'summary' FROM bene_fit.current_benefit_ver
                WHERE meta_json->>'id'=%s""", (record,)).fetchone()[0]
            first = current()
            for batch in batches[1:3]:
                paths = [refresh.folder(batch)/'root/data'/x for x in ('knowledge/knowledge.sqlite', 'normalized/catalog.sqlite')]
                changes = [(m, n, p) for m in (sync_postgres, migrate_postgres) for n, p in zip(('KNOWLEDGE', 'CATALOG'), paths)]
                with refresh.patched(*changes), contextlib.closing(migrate_postgres.source_db(paths[0])) as kb, \
                        contextlib.closing(migrate_postgres.source_db(paths[1])) as cat:
                    pending = sync_postgres.pending(db, kb)
                    assert sync_postgres.apply(db, kb, cat, pending, allow_new=True)['status'] == 'passed'
                if batch == batches[1]: assert current() != first
                else: assert pending == [] and current() == first, [p[1] for p in pending][:5]
        print('Reverted content reactivated its stored version', flush=True)

        # Notices: one changes and one appears, then the changed one returns to its earlier rows.
        first = refresh.load(refresh.ROOT/'data/collection/lh-notice/catalog.json')[0]
        added = first | {'PAN_ID':'9999999999999999'}
        def notice_batch(batch, source_root, change):
            simulate(batch, source_root, lambda data: None)
            fresh = refresh.folder(batch)/'fresh'
            summary = refresh.load(fresh/'summary.json') | {'notices':{}}
            for provider in migrate_postgres.NOTICE_PROVIDERS:
                values = refresh.load(source_root/'data/collection'/provider/'catalog.json')
                refresh.write(fresh/provider/'catalog.json', change(values) if provider == 'lh-notice' else values)
                summary['notices'][provider] = {'status':'COMPLETE'}
            refresh.write(fresh/'summary.json', summary)
            return refresh.prepare(batch, live_root=source_root)['notices']['lh-notice']
        change = notice_batch(batches[3], refresh.ROOT,
                              lambda rows: [first | {'PAN_SS':'합성 상태'}] + rows[1:] + [added])
        assert change == {'added':1, 'changed':1, 'missing':0}, change
        change = notice_batch(batches[4], refresh.folder(batches[3])/'root',
                              lambda rows: [first] + [row for row in rows[1:] if row != added])
        assert change == {'added':0, 'changed':1, 'missing':1}, change
        plan = refresh.apply(batches[3], rehearse=database)
        assert (plan['new_notices'], plan['changed_notices'], plan['verified']) == (1, 1, 'passed'), plan
        with connect(database=database) as db, db.transaction(force_rollback=True):
            count = lambda: db.execute("""SELECT count(*) FROM bene_fit.src_snapshot s JOIN bene_fit.src_record r
                ON r.id=s.src_record_id WHERE r.type_cd='notice'""").fetchone()[0]
            start = count()
            for step, batch in enumerate(batches[3:]):
                root = refresh.folder(batch)/'root/data'
                paths = [root/'knowledge/knowledge.sqlite', root/'normalized/catalog.sqlite']
                changes = [(m, n, p) for m in (sync_postgres, migrate_postgres) for n, p in zip(('KNOWLEDGE', 'CATALOG'), paths)]
                changes.append((migrate_postgres, 'HOUSING', root/'collection'))
                with refresh.patched(*changes), contextlib.closing(migrate_postgres.source_db(paths[0])) as kb, \
                        contextlib.closing(migrate_postgres.source_db(paths[1])) as cat:
                    rows, notices = sync_postgres.pending(db, kb), sync_postgres.notice_pending(db)
                    assert len(notices) == (2 if step == 0 else 1), len(notices)
                    assert sync_postgres.apply(db, kb, cat, rows, allow_new=True, notices=notices)['status'] == 'passed'
                    assert sync_postgres.notice_pending(db) == []
            assert count() == start+3
            # Going to the changed rows once more must store them again, not be skipped as already seen.
            for batch in batches[3:]:
                with refresh.patched((migrate_postgres, 'HOUSING', refresh.folder(batch)/'root/data/collection')):
                    sync_postgres.add_notices(db, sync_postgres.notice_pending(db), [])
                    assert sync_postgres.notice_pending(db) == []
            assert count() == start+5
        print('Notice history appended, returned content verified and rolled back', flush=True)
        assert refresh.live_state(refresh.ROOT) == live_before
    finally:
        for batch in batches:
            shutil.rmtree(refresh.folder(batch), ignore_errors=True)
    print('Native refresh rehearsal with live files unchanged: PASS')


def lh_kinds():
    """Other LH notice kinds join the rental list; one incomplete kind keeps the whole LH list out."""
    with tempfile.TemporaryDirectory() as folder:
        fresh = Path(folder)
        for name, items in (('lh-notice', [{'PAN_ID':'1'}]), ('lh-notice-05', [{'PAN_ID':'2'}]), ('lh-notice-13', []), ('lh-notice-39', [{'PAN_ID':'3'}])):
            refresh.write(fresh/name/'catalog.json', items)
        done = {'status':'COMPLETE', 'rows':1}
        notices = {'myhome':done, 'lh-notice':done, 'lh-notice-05':done, 'lh-notice-13':done, 'lh-notice-39':done}
        refresh.merge_lh_kinds(fresh, notices)
        assert [r['PAN_ID'] for r in refresh.load(fresh/'lh-notice'/'catalog.json')] == ['1', '2', '3'] and notices['lh-notice']['rows'] == 3
        refresh.write(fresh/'lh-notice'/'catalog.json', [{'PAN_ID':'1'}])
        notices = {'lh-notice':done, 'lh-notice-05':{'status':'INCOMPLETE'}, 'lh-notice-13':done, 'lh-notice-39':done}
        refresh.merge_lh_kinds(fresh, notices)
        assert notices['lh-notice']['status'] == 'INCOMPLETE' and len(refresh.load(fresh/'lh-notice'/'catalog.json')) == 1
    print('LH notice kinds merged only when every kind is complete: PASS')
    with tempfile.TemporaryDirectory() as folder:
        fresh = Path(folder)
        done = {'status':'COMPLETE', 'rows':1}
        for name, items in (('applyhome-apt', [{'HOUSE_MANAGE_NO':'1', 'PBLANC_NO':'1'}]), ('applyhome-urbty', []), ('applyhome-remndr', [{'HOUSE_MANAGE_NO':'2', 'PBLANC_NO':'2'}])):
            refresh.write(fresh/name/'catalog.json', items)
        notices = {'applyhome-apt':done, 'applyhome-urbty':done, 'applyhome-remndr':done}
        refresh.merge_applyhome(fresh, notices)
        rows = refresh.load(fresh/'applyhome'/'catalog.json')
        assert [(r['SALE_KIND'], r['HOUSE_MANAGE_NO']) for r in rows] == [('apt', '1'), ('remndr', '2')] and notices['applyhome']['status'] == 'COMPLETE'
        assert set(refresh.migrate_postgres.notice_groups('incheon-ih', [{'link':'https://www.ih.co.kr/a'}, {'link':'https://www.ih.co.kr/b'}])) == {'https://www.ih.co.kr/a', 'https://www.ih.co.kr/b'}
        complex_rows = [{'ARA_NM':'강원 강릉시', 'AIS_TP_CD_NM':'행복주택', 'SBD_LGO_NM':'강릉교동', 'DDO_AR':'36.97', 'HSH_CNT':'72', 'RNUM':'1'},
                        {'ARA_NM':'강원 강릉시', 'AIS_TP_CD_NM':'행복주택', 'SBD_LGO_NM':'강릉교동', 'DDO_AR':'36.97', 'HSH_CNT':'10', 'RNUM':'2'}]
        assert list(refresh.migrate_postgres.notice_groups('lh-complex', complex_rows).values()) == [complex_rows]
        assert refresh.merge_notices('lh-complex', complex_rows, [dict(x, RNUM='9', ALL_CNT='3') for x in complex_rows])[1]['changed'] == set(), 'row numbers do not count'
        assert set(refresh.migrate_postgres.notice_groups('youth-center', [{'plcyNo':'Y1', 'inqCnt':'1'}])) == {'Y1'}
        assert refresh.merge_notices('youth-center', [{'plcyNo':'Y1', 'inqCnt':'1', 'plcyNm':'a'}], [{'plcyNo':'Y1', 'inqCnt':'8', 'plcyNm':'a'}])[1]['changed'] == set()
        assert set(refresh.migrate_postgres.notice_groups('bizinfo', [{'pblancId':'P1', 'inqireCo':'1'}, {'pblancId':'P2'}])) == {'P1', 'P2'}
        for prefix, name in (('myhome-wait-', 'myhome-wait'), ('lh-cutline-', 'lh-cutline')):
            refresh.write(fresh/(prefix+'1')/'catalog.json', [{'hsmpSn':1, 'suplyTyNm':'a', 'PAN_ID':'P'}])
            refresh.write(fresh/(prefix+'2')/'catalog.json', [])
            region = {prefix+'1':done, prefix+'2':done}
            refresh.merge_provinces(fresh, region, name, prefix)
            assert region[name]['status'] == 'COMPLETE' and region[name]['rows'] == 1
            region[prefix+'2'] = {'status':'INCOMPLETE'}
            refresh.merge_provinces(fresh, region, name, prefix)
            assert region[name]['status'] == 'INCOMPLETE', 'one failed province makes the whole list incomplete'
        assert len(refresh.migrate_postgres.notice_groups('myhome-wait', [{'hsmpSn':1, 'suplyTyNm':'a', 'styleNm':'1', 'drwtUnit':'2'}, {'hsmpSn':2}])) == 2
        assert refresh.merge_notices('bizinfo', [{'pblancId':'P1', 'inqireCo':'1', 'pblancNm':'a'}], [{'pblancId':'P1', 'inqireCo':'9', 'pblancNm':'a'}])[1]['changed'] == set(), 'view counts do not count as a change'
        assert refresh.merge_notices('bizinfo', [{'pblancId':'P1', 'inqireCo':'1', 'pblancNm':'a'}], [{'pblancId':'P1', 'inqireCo':'9', 'pblancNm':'b'}])[1]['changed'] == {'P1'}
        key = refresh.migrate_postgres.notice_groups('applyhome', rows)
        assert set(key) == {'apt:1:1', 'remndr:2:2'}
        notices = {'applyhome-apt':done, 'applyhome-urbty':{'status':'INCOMPLETE'}, 'applyhome-remndr':done}
        refresh.merge_applyhome(fresh, notices)
        assert notices['applyhome']['status'] == 'INCOMPLETE'
    print('Applyhome kinds merged into one list, tagged by kind: PASS')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    unit()
    lh_kinds()
    if '--native' in sys.argv:
        native(sys.argv[sys.argv.index('--native')+1])
