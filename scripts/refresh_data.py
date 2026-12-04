"""Refresh collected benefit programs and housing notices without erasing history.

collect  Fetch the program lists, details of new or changed welfare programs, a day's share of the
         details still missing and the housing notices, into a batch folder.
prepare  Merge them with the live collection and rebuild the catalog and knowledge files in that folder.
apply    Plan by default. --rehearse applies to a restored copy and rolls back. --confirm backs up
         PostgreSQL, appends versions, verifies everything and moves the rebuilt files into place.

Programs missing from a source are kept and marked, not deleted. Notices that leave their list are
kept; a notice list that cannot be collected is left as it was without stopping the programs.
"""
import argparse
import contextlib
import datetime as dt
import hashlib
import json
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import build_condition_drafts
import build_knowledge
import catalog
import collect_catalogs as collection
import collect_central_details as details
import migrate_postgres
import sync_postgres
from pg_db import ROOT, connect

REFRESH = ROOT / 'data/refresh'
BACKUPS = Path('D:/Bene_Fit/backups')
CONTAINER = 'bene-fit-pg'
KEYS = {'gov24-list':'서비스ID', 'gov24-detail':'서비스ID', 'gov24-conditions':'서비스ID',
        'welfare-central':'servId', 'welfare-local':'servId'}
# View counters change constantly and are not program content.
VOLATILE = {'gov24-list':('조회수',), 'welfare-central':('inqNum',), 'welfare-local':('inqNum',)}
# catalog.build reads each program's collection time from these list pages.
TIMED = ('gov24-list', 'welfare-central', 'welfare-local')
WELFARE = ('welfare-central', 'welfare-local')
# Row numbers and totals of one response are not notice content.
# Fields that change without the notice changing (row numbers, view counts) never count as an update.
NOTICE_VOLATILE = {'lh-notice':('RNUM', 'ALL_CNT'), 'bizinfo':('inqireCo',), 'youth-center':('inqCnt',), 'lh-complex':('RNUM', 'ALL_CNT')}
NOTICE_REQUESTS = 220
# Daily detail requests for programs that never had one. The published development limits are
# 100 (central) and 1,000 (local) requests a day; lists and changed programs use some of them.
BACKFILL = {'welfare-central':75, 'welfare-local':500}
MAX_MISSING = 0.05
BATCH = re.compile(r'\d{8}-\d{6}')
# Built files that replace the live ones, relative to the data root.
PROMOTED = ('data/collection', 'data/normalized', 'data/conditions', 'data/knowledge/knowledge.sqlite',
            'data/knowledge/embedding_jobs.jsonl', 'data/knowledge/summary.json')


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def folder(batch):
    if not BATCH.fullmatch(batch):
        raise ValueError('A batch is named YYYYMMDD-HHMMSS')
    return REFRESH / batch


def merge_rows(old, new, key, volatile=()):
    """Keep the stored row unless its content changed. Missing rows stay; added rows go last."""
    def content(row):
        return {name:value for name, value in row.items() if name not in volatile}
    previous = {row[key]:row for row in old}
    fresh = {row[key]:row for row in new}
    if len(previous) != len(old) or len(fresh) != len(new) or not all(previous) or not all(fresh):
        raise ValueError(f'Duplicate or missing {key}')
    changed = {i for i in fresh.keys() & previous.keys() if content(fresh[i]) != content(previous[i])}
    added = fresh.keys() - previous.keys()
    merged = [fresh[row[key]] if row[key] in changed else row for row in old]
    merged += [row for row in new if row[key] in added]
    return merged, {'added':set(added), 'changed':changed, 'missing':previous.keys() - fresh.keys()}


def merge_notices(provider, old, new):
    """merge_rows for notices, which can have several rows per identifier."""
    def content(group):
        skip = NOTICE_VOLATILE.get(provider, ())
        return sorted(migrate_postgres.packed({k:v for k, v in row.items() if k not in skip}) for row in group)
    previous = migrate_postgres.notice_groups(provider, old)
    fresh = migrate_postgres.notice_groups(provider, new)
    changed = {i for i in fresh.keys() & previous.keys() if content(fresh[i]) != content(previous[i])}
    added = fresh.keys() - previous.keys()
    merged = [row for i in previous for row in (fresh[i] if i in changed else previous[i])]
    merged += [row for i in fresh if i in added for row in fresh[i]]
    return merged, {'added':set(added), 'changed':changed, 'missing':previous.keys() - fresh.keys()}


def collect_notices(fresh, summary):
    """One failed notice list is reported and skipped; programs do not depend on it."""
    saved = fresh/'notice-scope.json'
    if saved.exists():
        scope = load(saved)
    else:
        scope = collection.year_scope(dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date())
        write(saved, scope)
    collection.BUDGET = collection.calls + NOTICE_REQUESTS
    summary['notices'] = {}
    for spec in collection.notice_specs(scope):
        try:
            _, summary['notices'][spec[0]] = collection.collect(*spec)
        except RuntimeError as error:
            summary['notices'][spec[0]] = {'status':'INCOMPLETE', 'reason':str(error)}
        print(spec[0], summary['notices'][spec[0]].get('rows', 'incomplete'), flush=True)
    merge_lh_kinds(fresh, summary['notices'])
    merge_applyhome(fresh, summary['notices'])
    merge_provinces(fresh, summary['notices'], 'myhome-wait', collection.WAIT_PREFIX)
    merge_provinces(fresh, summary['notices'], 'lh-cutline', collection.CUTLINE_PREFIX)


def merge_provinces(fresh, notices, name, prefix):
    """One call per province becomes one list; a failed province makes the whole list incomplete so nothing is dropped."""
    parts = [key for key in notices if key.startswith(prefix)]
    if not parts or any(notices[key].get('status') != 'COMPLETE' for key in parts):
        notices[name] = {'status':'INCOMPLETE', 'reason':name + ' provinces incomplete'}
        return
    rows = [row for key in parts for row in load(fresh/key/'catalog.json')]
    write(fresh/name/'catalog.json', rows)
    notices[name] = {'status':'COMPLETE', 'rows':len(rows), 'provinces':len(parts)}


def merge_applyhome(fresh, notices):
    """The three applyhome calls become one list; each row says which kind it came from. One failure skips it."""
    names = [collection.APPLYHOME_PREFIX+name for name in collection.APPLYHOME_OPERATIONS]
    if any(notices.get(name, {}).get('status') != 'COMPLETE' for name in names):
        notices['applyhome'] = {'status':'INCOMPLETE', 'reason':'applyhome kinds incomplete'}
        return
    rows = [{**row, 'SALE_KIND':name[len(collection.APPLYHOME_PREFIX):]} for name in names for row in load(fresh/name/'catalog.json')]
    write(fresh/'applyhome'/'catalog.json', rows)
    notices['applyhome'] = {'status':'COMPLETE', 'rows':len(rows), 'kinds':list(collection.APPLYHOME_OPERATIONS)}


def merge_lh_kinds(fresh, notices):
    """The other LH notice kinds join the rental list; one failed kind makes the whole LH list incomplete."""
    extras = [name for name in notices if name.startswith(collection.LH_EXTRA_PREFIX)]
    if notices.get('lh-notice', {}).get('status') != 'COMPLETE':
        return
    bad = [name for name in extras if notices[name].get('status') != 'COMPLETE']
    if bad:
        notices['lh-notice'] = {'status':'INCOMPLETE', 'reason':'LH kinds incomplete: ' + ', '.join(bad)}
        return
    rows = load(fresh/'lh-notice'/'catalog.json')
    for name in extras:
        rows += load(fresh/name/'catalog.json')
    write(fresh/'lh-notice'/'catalog.json', rows)
    notices['lh-notice'] = {**notices['lh-notice'], 'rows':len(rows), 'kinds':['06', *collection.LH_EXTRA_KINDS]}


def differences(live, fresh):
    result = {}
    for source, key in KEYS.items():
        result[source] = merge_rows(load(live/source/'catalog.json'), load(fresh/source/'catalog.json'),
                                    key, VOLATILE.get(source, ()))
    return result


def detail_queue(live, diffs):
    """New welfare programs first, then changed ones that already had a detail."""
    queue = [(source, i) for source in WELFARE for i in sorted(diffs[source][1]['added'])]
    return queue + [(source, i) for source in WELFARE for i in sorted(diffs[source][1]['changed'])
                    if (live/(source+'-detail')/f'{i}.json').exists()]


def backfill_queue(live, fresh, skip=()):
    """Listed welfare programs without a stored detail, in list order, per source."""
    queue = {}
    for source in WELFARE:
        ids = [row[KEYS[source]] for row in load(fresh/source/'catalog.json')]
        queue[source] = [i for i in ids if (source, i) not in skip
                         and not (live/(source+'-detail')/f'{i}.json').exists()]
    return queue


def detail_status(fresh, source, service_id):
    path = fresh/(source+'-detail')/f'{service_id}.json'
    return load(path)['result'].get('http_status') if path.exists() else None


def backfill_details(fresh, queue, limits, stopped):
    """A limit or authorization error stops that source; the rest is picked up by a later run."""
    report = {}
    for source, ids in queue.items():
        done = {'missing':len(ids), 'fetched':0, 'failed':0, 'stop_reason':None}
        report[source] = done
        if source in stopped:
            done['stop_reason'] = 'stopped earlier in this run'
            continue
        collection.BUDGET = collection.calls + limits.get(source, 0)
        errors = 0
        for service_id in ids:
            if collection.calls >= collection.BUDGET:
                break
            try:
                details.validate(details.fetch_detail(source, service_id), service_id)
                done['fetched'] += 1
                errors = 0
            except ValueError:
                # An unusable answer for one program says nothing about the next.
                done['failed'] += 1
            except RuntimeError:
                if collection.calls >= collection.BUDGET:
                    break
                done['failed'] += 1
                errors += 1
                status = detail_status(fresh, source, service_id)
                if status in (401, 403, 429) or errors >= 3:
                    done['stop_reason'] = f'HTTP {status}' if status else 'three consecutive errors'
                    break
    return report


def collect(batch, detail_requests, live=ROOT/'data/collection', backfill=None):
    """Network step. Read-only public API requests; rerunning a batch resumes from saved pages."""
    fresh = folder(batch) / 'fresh'
    collection.OUT = fresh
    summary = {'sources':{}, 'started_at':dt.datetime.now(dt.timezone.utc).isoformat()}
    for spec in collection.program_specs():
        try:
            _, summary['sources'][spec[0]] = collection.collect(*spec)
        except RuntimeError as error:
            summary['sources'][spec[0]] = {'status':'INCOMPLETE', 'reason':str(error)}
            write(fresh/'summary.json', summary)
            return summary
        print(spec[0], summary['sources'][spec[0]]['rows'], flush=True)
    queue = detail_queue(live, differences(live, fresh))
    report = {'wanted':len(queue), 'fetched':0, 'failed':0, 'stop_reason':None}
    collection.BUDGET = collection.calls + detail_requests
    stopped, errors = set(), 0
    for source, service_id in queue:
        if source in stopped:
            continue
        if collection.calls >= collection.BUDGET:
            report['stop_reason'] = 'detail request budget reached'
            break
        try:
            details.validate(details.fetch_detail(source, service_id), service_id)
            report['fetched'] += 1
            errors = 0
        except (RuntimeError, ValueError):
            report['failed'] += 1
            errors += 1
            path = fresh/(source+'-detail')/f'{service_id}.json'
            status = load(path)['result'].get('http_status') if path.exists() else None
            if status in (401, 403, 429):
                stopped.add(source)
                report['stop_reason'] = f'{source}: HTTP {status}'
            elif errors >= 3:
                report['stop_reason'] = 'three consecutive errors'
                break
    summary['details'] = report
    summary['backfill'] = backfill_details(fresh, backfill_queue(live, fresh, set(queue)),
                                           BACKFILL if backfill is None else backfill, stopped)
    collect_notices(fresh, summary)
    summary['requests'] = collection.calls
    write(fresh/'summary.json', summary)
    return summary


def file_hash(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def live_state(live_root):
    return {name:file_hash(live_root/name) for name in
            ('data/normalized/catalog.sqlite', 'data/knowledge/knowledge.sqlite')}


@contextlib.contextmanager
def patched(*changes):
    """Point the existing build and verification modules at another folder, then restore them."""
    saved = [(module, name, getattr(module, name)) for module, name, _ in changes]
    try:
        for module, name, value in changes:
            setattr(module, name, value)
        yield
    finally:
        for module, name, value in saved:
            setattr(module, name, value)


def build(root, log_path):
    staged = root/'data/collection'
    with log_path.open('a', encoding='utf-8') as log, contextlib.redirect_stdout(log), patched(
            (catalog, 'COLLECTION', staged), (catalog, 'OUTPUT', root/'data/normalized'),
            (build_condition_drafts, 'ROOT', root), (build_knowledge, 'ROOT', root),
            (build_knowledge, 'OUT', root/'data/knowledge')):
        catalog.build()
        build_condition_drafts.main()
        build_knowledge.build()


def returned_documents(live_db, staged_db):
    """Stored versions that became current again, with the metadata they were first stored with."""
    def rows(path, current):
        with contextlib.closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)) as db:
            return dict(db.execute('SELECT id,metadata FROM documents WHERE current=?', (current,)))
    old, now = rows(live_db, 0), rows(staged_db, 1)
    return [json.loads(old[doc]) for doc in sorted(old.keys() & now.keys())]


def restore_observations(staged, batch, documents, rows):
    """Give returning content its first observation times, so the rebuilt record equals the stored one."""
    for number, meta in enumerate(documents, 1):
        source, service_id = meta['source'], meta['source_id']
        listed = 'gov24-list' if source == 'gov24' else source
        write(staged/listed/f'page-zz-{batch}-r{number:05}.json',
              {'params':{}, 'result':{'status':'OK', 'checked_at':meta['checked_at']},
               'records':[rows[listed][service_id]]})
        path = staged/(source+'-detail')/f'{service_id}.json'
        if meta.get('detail_checked_at') and path.exists():
            item = load(path)
            item['result']['checked_at'] = meta['detail_checked_at']
            write(path, item)


def records_in(path):
    with contextlib.closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)) as db:
        return {rid:json.loads(raw) for rid, raw in db.execute('SELECT id,record FROM benefits')}


def prepare(batch, allow_shrink=False, live_root=ROOT):
    base = folder(batch)
    fresh, root = base/'fresh', base/'root'
    summary = load(fresh/'summary.json')
    if any(summary['sources'].get(source, {}).get('status') != 'COMPLETE' for source in KEYS):
        raise ValueError('The fresh collection is incomplete')
    if (base/'previous').exists():
        raise ValueError('This batch was already applied')
    live = live_root/'data/collection'
    diffs = differences(live, fresh)
    for source, (_, change) in diffs.items():
        total = len(load(live/source/'catalog.json'))
        if len(change['missing']) > total*MAX_MISSING and not allow_shrink:
            raise ValueError(f"{source}: {len(change['missing'])} of {total} programs are missing; check the source "
                             'before using --allow-shrink')
    state = live_state(live_root)
    if root.exists():
        shutil.rmtree(root)
    staged = root/'data/collection'
    shutil.copytree(live, staged)
    collected = load(staged/'summary.json')
    for source, (merged, _) in diffs.items():
        write(staged/source/'catalog.json', merged)
        collected['sources'][source]['rows'] = len(merged)
    notices = {}
    for provider in migrate_postgres.NOTICE_PROVIDERS:
        status = summary.get('notices', {}).get(provider, {}).get('status')
        old = load(live/provider/'catalog.json') if (live/provider/'catalog.json').exists() else []
        new = load(fresh/provider/'catalog.json') if status == 'COMPLETE' else []
        # An empty answer for a list that had notices is treated as a source problem.
        if status != 'COMPLETE' or (old and not new):
            notices[provider] = {'skipped':'not collected' if status != 'COMPLETE' else 'empty list'}
            continue
        merged, change = merge_notices(provider, old, new)
        write(staged/provider/'catalog.json', merged)
        collected['sources'].setdefault(provider, {})['rows'] = len(merged)
        notices[provider] = {kind:len(ids) for kind, ids in change.items()}
    write(staged/'summary.json', collected)
    # A gov24 program is observed anew when any of its three records changed.
    touched = {source:change['added'] | change['changed'] for source, (_, change) in diffs.items()}
    touched['gov24-list'] |= touched['gov24-detail'] | touched['gov24-conditions']
    # A first detail changes a program's record even when its list row did not change.
    backfilled = {}
    for source in WELFARE:
        listed = {row[KEYS[source]] for row in load(fresh/source/'catalog.json')}
        backfilled[source] = set()
        for path in (fresh/(source+'-detail')).glob('*.json'):
            if path.stem in listed and not (live/(source+'-detail')/path.name).exists():
                with contextlib.suppress(ValueError):
                    details.validate(load(path), path.stem)
                    backfilled[source].add(path.stem)
        backfilled[source] -= touched[source]
        touched[source] |= backfilled[source]
    for source in TIMED:
        key = KEYS[source]
        rows = {row[key]:row for row in diffs[source][0]}
        for number, path in enumerate(sorted((fresh/source).glob('page-*.json')), 1):
            page = load(path)
            wanted = [rows[row[key]] for row in page['records'] if row[key] in touched[source]]
            if wanted:
                write(staged/source/f'page-zz-{batch}-{number:04}.json',
                      {'params':page['params'], 'result':{'status':'OK', 'checked_at':page['result']['checked_at']},
                       'records':wanted})
    stale = []
    for source in WELFARE:
        for service_id in sorted(touched[source]):
            path = fresh/(source+'-detail')/f'{service_id}.json'
            usable = False
            if path.exists():
                with contextlib.suppress(ValueError):
                    details.validate(load(path), service_id)
                    usable = True
            if usable:
                (staged/(source+'-detail')).mkdir(exist_ok=True)
                shutil.copy2(path, staged/(source+'-detail')/path.name)
            elif (staged/(source+'-detail')/path.name).exists():
                stale.append(f'{source}:{service_id}')
    knowledge, previous = root/'data/knowledge/knowledge.sqlite', live_root/'data/knowledge/knowledge.sqlite'
    knowledge.parent.mkdir(parents=True, exist_ok=True)
    (base/'build.log').write_text('', encoding='utf-8')
    shutil.copy2(previous, knowledge)
    build(root, base/'build.log')
    returned = returned_documents(previous, knowledge)
    if returned:
        rows = {source:{row[KEYS[source]]:row for row in diffs[source][0]} for source in TIMED}
        restore_observations(staged, batch, returned, rows)
        shutil.copy2(previous, knowledge)
        build(root, base/'build.log')
    before = records_in(live_root/'data/normalized/catalog.sqlite')
    after = records_in(root/'data/normalized/catalog.sqlite')
    missing = sorted(f'{source.removesuffix("-list")}:{i}' for source in TIMED for i in diffs[source][1]['missing'])
    report = {'batch':batch, 'live_state':state,
              'sources':{source:{kind:len(ids) for kind, ids in change.items()} for source, (_, change) in diffs.items()},
              'records':{'before':len(before), 'after':len(after), 'added':len(after.keys()-before.keys()),
                         'changed':sum(after[i] != before[i] for i in before.keys() & after.keys()),
                         'removed':len(before.keys()-after.keys())},
              'missing_records':missing, 'stale_details':stale, 'returned_versions':len(returned),
              'notices':notices, 'backfilled':{source:len(ids) for source, ids in backfilled.items()}}
    write(base/'report.json', report)
    return report


def backup(db, batch):
    """pg_dump inside the database container, copied out and listed to make sure it is readable."""
    name = f'bene_fit-pre-refresh-{batch}.dump'
    inside, target = f'/tmp/{name}', BACKUPS/name
    if target.exists():
        raise RuntimeError(f'Backup already exists: {target}')
    base = ['docker', 'exec', '--env', 'PGHOST=/run/postgresql', CONTAINER]
    subprocess.run(base+['pg_dump', '--username', db.info.user, '--dbname', db.info.dbname, '--format', 'custom',
                         '--no-owner', '--no-acl', '--file', inside], check=True)
    subprocess.run(base+['pg_restore', '--list', inside], check=True, stdout=subprocess.DEVNULL)
    BACKUPS.mkdir(parents=True, exist_ok=True)
    subprocess.run(['docker', 'cp', f'{CONTAINER}:{inside}', str(target)], check=True)
    subprocess.run(['docker', 'exec', CONTAINER, 'rm', inside], check=True)
    if not target.stat().st_size:
        raise RuntimeError('Backup file is empty')
    return str(target)


def move_files(base, live_root, moved):
    """Swap built files into place, remembering each rename so it can be undone."""
    for name in PROMOTED:
        new, old, kept = base/'root'/name, live_root/name, base/'previous'/name
        if not new.exists():
            raise RuntimeError(f'Built file is missing: {name}')
        for source, target in ((old, kept), (new, old)):
            if source.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                source.rename(target)
                moved.append((source, target))


def undo_moves(moved):
    while moved:
        source, target = moved.pop()
        target.rename(source)


def mark_presence(db, missing):
    db.execute("""UPDATE bene_fit.src_record SET presence_stat_cd='missing'
        WHERE type_cd='program' AND old_rec_id=ANY(%s::text[])""", (missing,))
    db.execute("""UPDATE bene_fit.src_record SET presence_stat_cd='seen',last_seen_dttm=now()
        WHERE type_cd='program' AND old_rec_id IS NOT NULL AND NOT old_rec_id=ANY(%s::text[])""", (missing,))


def apply(batch, rehearse=None, confirm=False, live_root=ROOT):
    if rehearse and confirm:
        raise ValueError('Choose --rehearse or --confirm')
    if rehearse and not rehearse.startswith('bene_fit_restorecheck_'):
        raise ValueError('Rehearsal runs only on a bene_fit_restorecheck_ database')
    base = folder(batch)
    report = load(base/'report.json')
    if (base/'previous').exists():
        raise ValueError('This batch was already applied')
    if report['live_state'] != live_state(live_root):
        raise ValueError('The live files changed after this batch was prepared; run prepare again')
    paths = (base/'root/data/knowledge/knowledge.sqlite', base/'root/data/normalized/catalog.sqlite')
    changes = [(module, name, path) for module in (sync_postgres, migrate_postgres)
               for name, path in zip(('KNOWLEDGE', 'CATALOG'), paths)]
    changes.append((migrate_postgres, 'HOUSING', base/'root/data/collection'))
    moved = []
    with patched(*changes), connect(database=rehearse) as db, \
            contextlib.closing(migrate_postgres.source_db(paths[0])) as kb, \
            contextlib.closing(migrate_postgres.source_db(paths[1])) as cat:
        rows = sync_postgres.pending(db, kb)
        known = {x[0] for x in db.execute('SELECT old_rec_id FROM bene_fit.src_record WHERE old_rec_id IS NOT NULL')}
        notices = sync_postgres.notice_pending(db)
        result = {'database':db.info.dbname, 'new_programs':len({r[1] for r in rows} - known),
                  'new_versions':len(rows), 'missing_programs':len(report['missing_records']),
                  'new_notices':sum(n[3] for n in notices), 'changed_notices':sum(not n[3] for n in notices),
                  'applied':False}
        if not (rehearse or confirm):
            return result
        if confirm:
            result['backup'] = backup(db, batch)
            # Both handles are closed before the files are renamed.
        try:
            with db.transaction(force_rollback=bool(rehearse)):
                checked = sync_postgres.apply(db, kb, cat, rows, allow_new=True, notices=notices)
                mark_presence(db, report['missing_records'])
                result['verified'] = checked['status']
                result['counts'] = checked['counts']
                if confirm:
                    kb.close()
                    cat.close()
                    move_files(base, live_root, moved)
        except BaseException:
            undo_moves(moved)
            raise
        result['applied'] = bool(confirm)
    if confirm:
        write(base/'applied.json', result)
    return result


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    first = sub.add_parser('collect')
    first.add_argument('--batch', default=dt.datetime.now().strftime('%Y%m%d-%H%M%S'))
    first.add_argument('--detail-requests', type=int, default=80)
    first.add_argument('--backfill-central', type=int, default=BACKFILL['welfare-central'])
    first.add_argument('--backfill-local', type=int, default=BACKFILL['welfare-local'])
    second = sub.add_parser('prepare')
    second.add_argument('batch')
    second.add_argument('--allow-shrink', action='store_true')
    third = sub.add_parser('apply')
    third.add_argument('batch')
    third.add_argument('--rehearse', metavar='DATABASE')
    third.add_argument('--confirm', action='store_true')
    args = parser.parse_args()
    if args.command == 'collect':
        if min(args.detail_requests, args.backfill_central, args.backfill_local) < 0:
            parser.error('Request limits must not be negative')
        result = {'batch':args.batch} | collect(args.batch, args.detail_requests, backfill={
            'welfare-central':args.backfill_central, 'welfare-local':args.backfill_local})
        failed = any(x['status'] != 'COMPLETE' for x in result['sources'].values())
    elif args.command == 'prepare':
        result, failed = prepare(args.batch, args.allow_shrink), False
        result = {k:v for k, v in result.items() if k not in ('live_state', 'missing_records', 'stale_details')} | {
            'stale_details':len(result['stale_details'])}
    else:
        result, failed = apply(args.batch, args.rehearse, args.confirm), False
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    if args.command == 'apply' and result['applied']:
        print('Next: scripts/pg_embeddings.py build  (new text is not in semantic search until then)')
    sys.exit(int(failed))


if __name__ == '__main__':
    main()
