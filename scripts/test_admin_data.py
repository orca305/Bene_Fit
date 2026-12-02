"""Operator overview pieces that need no database: alerts, batch summaries and log tail."""
import datetime as dt
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

import admin_data


def main():
    now = dt.datetime.now().astimezone()
    good = {'status':'success', 'last_success_at':now.isoformat(), 'backfill':{'welfare-local':{'failed':0, 'stop_reason':None}}}
    assert admin_data.alerts(good, {'C':50, 'D':100}, [{'name':'x', 'result':0}], []) == [{'level':'ok', 'text':'이상 없음'}]
    assert admin_data.alerts(None, {}, [], [])[0]['level'] == 'warn'
    bad = admin_data.alerts({'status':'failed', 'step':'apply', 'last_success_at':(now-dt.timedelta(days=3)).isoformat()}, {'C':3, 'D':None}, [], [])
    text = ' '.join(a['text'] for a in bad)
    assert 'apply' in text and '이틀 넘게' in text and 'C 드라이브' in text
    stopped = admin_data.alerts({**good, 'notice_problems':['lh'], 'backfill':{'welfare-local':{'failed':2, 'stop_reason':'HTTP 429'}}},
                                {}, [{'name':'t', 'result':1}], [0]*101)
    text = ' '.join(a['text'] for a in stopped)
    assert 'HTTP 429' in text and '2건' in text and "'t'" in text and '101건' in text and 'lh' in text
    # 267009/267011 mean "running" / "never ran yet" for a scheduled task and are not failures.
    assert admin_data.alerts(good, {}, [{'name':'t', 'result':267009}], [])[0]['level'] == 'ok'
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        folder = root/'20261202-040003'
        folder.mkdir()
        (folder/'report.json').write_text(json.dumps({'records':{'changed':5, 'added':1}, 'missing_records':['a', 'b'],
            'notices':{'myhome':{'added':1, 'changed':0}, 'lh-notice':{'added':0, 'changed':2}}, 'backfilled':{'welfare-local':497}}), encoding='utf-8')
        (folder/'applied.json').write_text(json.dumps({'applied':True, 'verified':'passed', 'backup':'D:\\x\\pre.dump'}), encoding='utf-8')
        (root/'20261201-000000').mkdir()
        (root/'logs').mkdir()
        (root/'logs'/'a.log').write_text('\n'.join(f'line {i}' for i in range(100)), encoding='utf-8')
        with patch.object(admin_data, 'REFRESH', root):
            found = admin_data.batches()
            tail = admin_data.log_tail(5)
    assert len(found) == 1 and found[0]['applied'] and found[0]['missing'] == 2 and found[0]['new_notices'] == 1
    assert found[0]['changed_notices'] == 2 and found[0]['backup'] == 'pre.dump' and found[0]['verified'] == 'passed'
    assert tail['lines'] == [f'line {i}' for i in range(95, 100)]


if __name__ == '__main__':
    main()
    print('admin data ok')
