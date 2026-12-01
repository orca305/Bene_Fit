"""One unattended refresh: collect, prepare, apply, build vectors and tidy up. Stops at the first problem.

run                 Writes to the production database when the sources changed (after a backup).
                    --backfill-central/--backfill-local change the day's share of missing details.
run --plan-only     Collects and reports what would change. No database writes, no vectors, no tidying.
status              Shows the last run.
"""
import argparse
import contextlib
import datetime as dt
import json
import os
import re
import shutil
import sys
import traceback

import refresh_data as refresh
from check_apis import redact, settings
from notify import notify
from pg_db import connect, wait_for_database

DETAIL_REQUESTS = 80
KEEP_BATCHES = 7
KEEP_DAYS = 30
DUMP = re.compile(r'bene_fit-pre-refresh-(\d{8}-\d{6})\.dump')


def paths():
    root = refresh.REFRESH
    return root/'daily.lock', root/'last-run.json', root/'logs'


@contextlib.contextmanager
def single_run():
    """Refuse a second run. The operating system releases the lock even if the process is killed."""
    lock = paths()[0]
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open('a+b') as stream:
        stream.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise RuntimeError('Another refresh is running') from None
        yield


def check_database():
    # A run missed while the PC was off starts right after sign-in, before Docker is ready.
    wait_for_database(600)


def missing_now():
    with connect() as db:
        return {x[0] for x in db.execute("""SELECT old_rec_id FROM bene_fit.src_record
            WHERE type_cd='program' AND presence_stat_cd='missing'""")}


def build_vectors():
    import pg_embeddings
    result = pg_embeddings.build()
    if not result['complete']:
        raise RuntimeError(f"{result['pending_chunks']} text pieces still have no vector")
    return result


def tidy(now=None):
    """Delete only what refreshes create: old batch folders, old pre-refresh dumps and old logs."""
    now = now or dt.datetime.now()
    removed = {'batches':[], 'backups':[], 'logs':[]}
    def old(stamp):
        return now-dt.datetime.strptime(stamp, '%Y%m%d-%H%M%S') > dt.timedelta(days=KEEP_DAYS)
    batches = sorted(p for p in refresh.REFRESH.iterdir() if p.is_dir() and refresh.BATCH.fullmatch(p.name))
    applied = [p for p in batches if (p/'applied.json').exists()]
    keep = set(batches[-KEEP_BATCHES:]) | set(applied[-1:])
    for path in batches:
        if path not in keep:
            shutil.rmtree(path)
            removed['batches'].append(path.name)
    if refresh.BACKUPS.exists():
        dumps = sorted(p for p in refresh.BACKUPS.iterdir() if p.is_file() and DUMP.fullmatch(p.name))
        # The newest ones stay even when no refresh has changed anything for a long time.
        for path in dumps[:-KEEP_BATCHES]:
            if old(DUMP.fullmatch(path.name)[1]):
                path.unlink()
                removed['backups'].append(path.name)
    for path in sorted(paths()[2].glob('*.log')):
        if refresh.BATCH.fullmatch(path.stem) and old(path.stem):
            path.unlink()
            removed['logs'].append(path.name)
    return removed


def last_success():
    """When the sources were last brought up to date; a plan-only run does not count."""
    try:
        previous = json.loads(paths()[1].read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    if previous.get('last_success_at'):
        return previous['last_success_at']
    done = previous.get('status') == 'success' and not previous.get('plan_only')
    return previous.get('finished_at') if done else None


def save_status(value):
    target = paths()[1]
    temp = target.with_suffix('.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    temp.replace(target)


def steps(result, batch, plan_only, backfill=None):
    def at(name):
        result['step'] = name
        save_status(result)
        print(f'== {name}', flush=True)
    at('check')
    check_database()
    at('collect')
    summary = refresh.collect(batch, DETAIL_REQUESTS, backfill=backfill)
    incomplete = [name for name, source in summary['sources'].items() if source.get('status') != 'COMPLETE']
    if incomplete or len(summary['sources']) != len(refresh.KEYS):
        raise RuntimeError('Collection incomplete: ' + ', '.join(incomplete or ['sources missing']))
    result['details'] = summary.get('details')
    result['backfill'] = summary.get('backfill')
    result['notice_problems'] = sorted(name for name, source in summary.get('notices', {}).items()
                                       if source.get('status') != 'COMPLETE')
    at('prepare')
    report = refresh.prepare(batch)
    result['records'] = report['records']
    result['notice_problems'] = sorted(set(result['notice_problems']) |
        {name for name, change in report.get('notices', {}).items() if 'skipped' in change})
    at('plan')
    plan = refresh.apply(batch)
    result['plan'] = {k:plan.get(k, 0) for k in
                      ('new_programs', 'new_versions', 'missing_programs', 'new_notices', 'changed_notices')}
    if plan_only:
        result['outcome'] = 'planned'
        return
    changed = bool(plan['new_versions'] or result['plan']['new_notices'] or result['plan']['changed_notices']) \
        or set(report['missing_records']) != missing_now()
    if changed:
        at('apply')
        applied = refresh.apply(batch, confirm=True)
        if not applied['applied']:
            raise RuntimeError('The refresh was not applied')
        result['backup'] = applied['backup']
        result['outcome'] = 'applied'
    else:
        result['outcome'] = 'unchanged'
    # Also finishes vectors left over from an earlier run that stopped here.
    at('vectors')
    result['indexed_chunks'] = build_vectors()['indexed_chunks']
    at('tidy')
    if not changed:
        shutil.rmtree(refresh.folder(batch))
    result['removed'] = tidy()


def run(plan_only=False, batch=None, backfill=None):
    batch = batch or dt.datetime.now().strftime('%Y%m%d-%H%M%S')
    with single_run():
        logs = paths()[2]
        logs.mkdir(parents=True, exist_ok=True)
        result = {'batch':batch, 'plan_only':plan_only, 'status':'running',
                  'started_at':dt.datetime.now().astimezone().isoformat(timespec='seconds'),
                  'last_success_at':last_success()}
        # A scheduled run has no console, so everything libraries print also goes to the log.
        with (logs/f'{batch}.log').open('w', encoding='utf-8') as log, contextlib.redirect_stdout(log), \
                contextlib.redirect_stderr(log):
            try:
                steps(result, batch, plan_only, backfill)
                result['status'] = 'success'
            except Exception as error:
                # Messages can quote request addresses, so keys are removed before anything is written.
                config = settings()
                result.update(status='failed', error=redact(f'{type(error).__name__}: {error}', config)[:400])
                print(redact(traceback.format_exc(), config), flush=True)
            finally:
                result['finished_at'] = dt.datetime.now().astimezone().isoformat(timespec='seconds')
                if result['status'] == 'success' and not plan_only:
                    result['last_success_at'] = result['finished_at']
                # Someone running a plan by hand sees the result; an unattended failure needs a notice.
                if result['status'] == 'failed' and not plan_only:
                    result['notified'] = notify('Bene_Fit 자료 갱신 실패',
                        f"{result.get('step', 'start')} 단계에서 멈췄어요. data/refresh/logs/{batch}.log를 확인해 주세요.")
                elif result.get('notice_problems') and not plan_only:
                    result['notified'] = notify('Bene_Fit 주택 공고 갱신 실패',
                        f"제도 자료는 갱신했어요. 공고 목록을 확인해 주세요: {', '.join(result['notice_problems'])}")
                save_status(result)
    return result


def main():
    sys.stdout.reconfigure(encoding='utf-8') if sys.stdout else None
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=('run', 'status'))
    parser.add_argument('--plan-only', action='store_true')
    parser.add_argument('--backfill-central', type=int, default=refresh.BACKFILL['welfare-central'])
    parser.add_argument('--backfill-local', type=int, default=refresh.BACKFILL['welfare-local'])
    args = parser.parse_args()
    if args.command == 'status':
        target = paths()[1]
        print(target.read_text(encoding='utf-8') if target.exists() else 'No refresh has been run by this tool yet.')
        return
    if min(args.backfill_central, args.backfill_local) < 0:
        parser.error('Request limits must not be negative')
    result = run(args.plan_only, backfill={'welfare-central':args.backfill_central,
                                           'welfare-local':args.backfill_local})
    if sys.stdout:
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    sys.exit(int(result['status'] != 'success'))


if __name__ == '__main__':
    main()
