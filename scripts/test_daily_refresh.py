"""Unattended refresh order, stop conditions, single run and cleanup. No network or database access."""
import datetime as dt
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import daily_refresh as daily
import refresh_data as refresh

BATCH = '20261202-040000'


class Steps:
    """Stand-ins that record what the run did, in order."""
    def __init__(self, versions=3, missing=('a',), already=('a',), fail=None):
        self.calls, self.versions, self.missing, self.already, self.fail = [], versions, list(missing), set(already), fail

    def note(self, name):
        self.calls.append(name)
        if self.fail == name:
            raise RuntimeError(name+' broke with key SYNTHETIC-SECRET-KEY')

    def check(self):
        self.note('check')

    def collect(self, batch, requests, backfill=None):
        self.note('collect')
        refresh.folder(batch).mkdir(parents=True)
        status = 'INCOMPLETE' if self.fail == 'incomplete' else 'COMPLETE'
        return {'sources':{name:{'status':status} for name in refresh.KEYS},
                'notices':{name:{'status':'INCOMPLETE'} for name in getattr(self, 'broken_notices', ())}}

    def prepare(self, batch):
        self.note('prepare')
        return {'records':{'added':self.versions}, 'missing_records':self.missing}

    def apply(self, batch, rehearse=None, confirm=False):
        self.note('apply' if confirm else 'plan')
        if confirm:
            (refresh.folder(batch)/'applied.json').write_text('{}', encoding='utf-8')
        return {'new_programs':0, 'new_versions':self.versions, 'missing_programs':len(self.missing),
                'changed_notices':getattr(self, 'notice_changes', 0),
                'applied':confirm and self.fail != 'not-applied', 'backup':'dump'}

    def vectors(self):
        self.note('vectors')
        return {'indexed_chunks':10}


def attempt(temp, steps, **options):
    notices = steps.notices = []
    with patch.object(refresh, 'REFRESH', temp/'refresh'), patch.object(refresh, 'BACKUPS', temp/'backups'), \
            patch.object(daily, 'check_database', steps.check), patch.object(daily, 'missing_now', lambda: steps.already), \
            patch.object(daily, 'build_vectors', steps.vectors), patch.object(refresh, 'collect', steps.collect), \
            patch.object(refresh, 'prepare', steps.prepare), patch.object(refresh, 'apply', steps.apply), \
            patch.object(daily, 'settings', return_value={'GOV24_SERVICE_KEY':'SYNTHETIC-SECRET-KEY'}), \
            patch.object(daily, 'notify', lambda title, text: notices.append(title+text) or True):
        result = daily.run(batch=BATCH, **options)
        saved = json.loads((temp/'refresh/last-run.json').read_text(encoding='utf-8'))
        log = (temp/f'refresh/logs/{BATCH}.log').read_text(encoding='utf-8')
    assert saved == json.loads(json.dumps(result)) and saved['finished_at']
    assert 'SYNTHETIC-SECRET-KEY' not in log+json.dumps(saved)
    return result, (temp/'refresh'/BATCH).exists()


def main():
    full = ['check', 'collect', 'prepare', 'plan', 'apply', 'vectors']
    cases = [
        (Steps(), {}, 'applied', full, True),
        # Only a program newly gone from a source also counts as a change.
        (Steps(versions=0, missing=('a', 'b')), {}, 'applied', full, True),
        # Nothing changed: no backup or database write, the staging folder goes, leftover vectors still build.
        (Steps(versions=0), {}, 'unchanged', ['check', 'collect', 'prepare', 'plan', 'vectors'], False),
        (Steps(), {'plan_only':True}, 'planned', ['check', 'collect', 'prepare', 'plan'], True),
    ]
    for steps, options, outcome, calls, kept in cases:
        with tempfile.TemporaryDirectory() as temp:
            result, exists = attempt(Path(temp), steps, **options)
            assert (result['status'], result['outcome'], steps.calls, exists) == ('success', outcome, calls, kept), result
            assert not steps.notices and result['last_success_at'] == (None if options else result['finished_at'])
    stops = {'check':['check'], 'collect':full[:2], 'incomplete':full[:2], 'prepare':full[:3], 'plan':full[:4],
             'apply':full[:5], 'not-applied':full[:5], 'vectors':full}
    for fail, calls in stops.items():
        with tempfile.TemporaryDirectory() as temp:
            steps = Steps(fail=fail)
            result, _ = attempt(Path(temp), steps)
            assert result['status'] == 'failed' and steps.calls == calls and result['error'], (fail, result, steps.calls)
            assert len(steps.notices) == 1 and result['notified'] and 'SYNTHETIC' not in steps.notices[0]
    # Notice changes alone are applied; a notice list that fails is reported without stopping the run.
    with tempfile.TemporaryDirectory() as temp:
        steps = Steps(versions=0)
        steps.notice_changes = 2
        result, _ = attempt(Path(temp), steps)
        assert result['outcome'] == 'applied' and result['plan']['changed_notices'] == 2 and not steps.notices
    with tempfile.TemporaryDirectory() as temp:
        steps = Steps(versions=0)
        steps.broken_notices = ['lh-notice']
        result, _ = attempt(Path(temp), steps)
        assert (result['status'], result['notice_problems']) == ('success', ['lh-notice'])
        assert len(steps.notices) == 1 and 'lh-notice' in steps.notices[0]
    # A failure keeps the time of the last good run; a failed plan by hand sends nothing.
    with tempfile.TemporaryDirectory() as temp:
        good, _ = attempt(Path(temp), Steps(versions=0))
        steps = Steps(fail='collect')
        bad, _ = attempt(Path(temp), steps)
        assert bad['last_success_at'] == good['finished_at']
    with tempfile.TemporaryDirectory() as temp:
        steps = Steps(fail='collect')
        result, _ = attempt(Path(temp), steps, plan_only=True)
        assert result['status'] == 'failed' and not steps.notices
    with tempfile.TemporaryDirectory() as temp, patch.object(refresh, 'REFRESH', Path(temp)):
        with daily.single_run():
            try:
                with daily.single_run():
                    raise AssertionError('Two runs at once')
            except RuntimeError as error:
                assert 'Another refresh' in str(error)
        with daily.single_run():
            pass
    print('Run order, stop conditions, redacted errors and single run: PASS')

    now = dt.datetime(2026, 12, 31, 4, 0, 0)
    stamp = lambda days: (now-dt.timedelta(days=days)).strftime('%Y%m%d-%H%M%S')
    with tempfile.TemporaryDirectory() as temp:
        root, backups = Path(temp)/'refresh', Path(temp)/'backups'
        (root/'logs').mkdir(parents=True)
        backups.mkdir()
        batches = [stamp(days) for days in range(12, 0, -1)]
        for name in batches:
            (root/name/'previous').mkdir(parents=True)
        (root/batches[0]/'applied.json').write_text('{}')
        (root/'keep-me').mkdir()
        dumps = [f'bene_fit-pre-refresh-{stamp(days)}.dump' for days in (90, 60, 45, 29, 20, 10, 8, 6, 4, 2)]
        for name in dumps+['bene_fit-rule-pilot-20250101.dump', 'bene_fit-pre-refresh-notes.txt']:
            (backups/name).write_text('x')
        for days in (45, 5):
            (root/'logs'/f'{stamp(days)}.log').write_text('x')
        with patch.object(refresh, 'REFRESH', root), patch.object(refresh, 'BACKUPS', backups):
            removed = daily.tidy(now)
        # The newest seven batches and the last applied one stay; other folders are never touched.
        assert removed['batches'] == batches[1:5] and (root/batches[0]).exists() and (root/'keep-me').exists()
        # Only dumps older than 30 days that are not among the newest seven go.
        assert removed['backups'] == dumps[:3] and len(list(backups.iterdir())) == 9
        assert removed['logs'] == [stamp(45)+'.log']
        for name in dumps[:3]:
            (backups/name).write_text('x')
        with patch.object(refresh, 'REFRESH', root), patch.object(refresh, 'BACKUPS', backups):
            later = daily.tidy(now+dt.timedelta(days=400))
        assert len(list(backups.glob('bene_fit-pre-refresh-*.dump'))) == daily.KEEP_BATCHES and len(later['backups']) == 3
    print('Cleanup keeps recent files and everything it did not create: PASS')

    from serve_catalog import refresh_status
    now = dt.datetime.fromisoformat('2026-12-05T12:00:00+09:00')
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)/'last-run.json'
        assert refresh_status(path, now) == {'known':False}
        for success, stale in (('2026-12-04T04:00:00+09:00', False), ('2026-12-01T04:00:00+09:00', True), (None, True)):
            path.write_text(json.dumps({'status':'failed', 'step':'collect', 'error':'x', 'batch':'y',
                                        'last_success_at':success}), encoding='utf-8')
            value = refresh_status(path, now)
            assert (value['stale'], value['step']) == (stale, 'collect') and 'error' not in value and 'batch' not in value
    print('Public refresh status hides errors and marks stale data: PASS')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
