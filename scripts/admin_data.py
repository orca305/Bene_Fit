"""Operator view of the overnight refresh: what ran, what changed, what needs a look.

Read-only and local. It holds no personal answers; program names and run reports only.
"""
import datetime as dt
import json
import os
from pathlib import Path
import shutil
import subprocess

from pg_catalog import GONE_AFTER_DAYS, records as pg_records
from pg_db import ROOT

REFRESH = ROOT/'data/refresh'
BACKUPS = Path(os.environ.get('BENE_FIT_BACKUPS', 'D:/Bene_Fit/backups'))
TASKS = ('Bene_Fit daily refresh', 'Bene_Fit web server')
SOURCE_NAMES = {'gov24':'정부24', 'welfare-central':'복지로 중앙', 'welfare-local':'복지로 지자체', 'myhome':'마이홈', 'lh-notice':'LH 공고', 'applyhome':'청약홈 분양', 'incheon-ih':'인천도시공사', 'bizinfo':'기업마당 지원사업', 'myhome-wait':'예비입주자 대기현황', 'lh-cutline':'건설임대 합격점수', 'youth-center':'온통청년 청년정책', 'lh-complex':'LH 임대주택 단지'}
CHANGE_NAMES_SHOWN = 60
STALE_AFTER = dt.timedelta(hours=48)
LOW_DISK_GB = 10


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def batches(limit=7):
    """Newest first. A batch folder exists only for the last few runs."""
    result = []
    for folder in sorted((p for p in REFRESH.glob('2*') if p.is_dir()), reverse=True)[:limit]:
        report, applied = read_json(folder/'report.json'), read_json(folder/'applied.json')
        if not report:
            continue
        notices = report.get('notices') or {}
        result.append({'batch':folder.name, 'applied':bool(applied and applied.get('applied')),
            'changed':(report.get('records') or {}).get('changed'), 'added':(report.get('records') or {}).get('added'),
            'missing':len(report.get('missing_records') or []), 'backfilled':report.get('backfilled') or {},
            'new_notices':sum(v.get('added', 0) for v in notices.values()), 'changed_notices':sum(v.get('changed', 0) for v in notices.values()),
            'verified':(applied or {}).get('verified'), 'backup':Path((applied or {}).get('backup') or '').name or None})
    return result


def log_tail(lines=40):
    logs = sorted((REFRESH/'logs').glob('*.log'))
    if not logs:
        return {'name':None, 'lines':[]}
    try:
        text = logs[-1].read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return {'name':logs[-1].name, 'lines':[]}
    return {'name':logs[-1].name, 'lines':text[-lines:]}


def backups():
    files = sorted(BACKUPS.glob('*.dump'), key=lambda p: p.stat().st_mtime, reverse=True) if BACKUPS.is_dir() else []
    return {'count':len(files), 'total_gb':round(sum(p.stat().st_size for p in files)/2**30, 1),
            'newest':[{'name':p.name, 'mb':round(p.stat().st_size/2**20), 'at':dt.datetime.fromtimestamp(p.stat().st_mtime).astimezone().isoformat()} for p in files[:5]]}


def disks():
    result = {}
    for name, path in (('C', 'C:/'), ('D', 'D:/')):
        try:
            result[name] = round(shutil.disk_usage(path).free/2**30, 1)
        except OSError:
            result[name] = None
    return result


def scheduled_tasks():
    script = ("$r=@();foreach($n in @('%s')){$t=Get-ScheduledTask -TaskName $n -ErrorAction SilentlyContinue;"
              "if($t){$i=Get-ScheduledTaskInfo -TaskName $n;$r+=[pscustomobject]@{name=$n;state=[string]$t.State;"
              "last=if($i.LastRunTime){$i.LastRunTime.ToString('o')}else{$null};result=$i.LastTaskResult;"
              "next=if($i.NextRunTime){$i.NextRunTime.ToString('o')}else{$null}}}};ConvertTo-Json -InputObject @($r) -Compress") % "','".join(TASKS)
    try:
        out = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', script],
                             capture_output=True, text=True, timeout=20, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        value = json.loads(out.stdout or '[]')
        return value if isinstance(value, list) else [value]
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def program_counts(db, names):
    """Per source: programs, how many have their detail, and the names used for the change list."""
    counts = {}
    for row in names.values():
        entry = counts.setdefault(row['source'], {'programs':0, 'detail':0})
        entry['programs'] += 1
        entry['detail'] += bool(row['detail_available'])
    return counts


def recent_changes(db, names, hours=36):
    since = dt.datetime.now(dt.timezone.utc)-dt.timedelta(hours=hours)
    rows = db.execute('''SELECT r.src_cd,r.type_cd,r.old_rec_id,s.fetch_dttm,
        (SELECT count(*) FROM bene_fit.src_snapshot p WHERE p.src_record_id=r.id AND p.fetch_dttm<s.fetch_dttm AND NOT p.del_yn)
        FROM bene_fit.src_snapshot s JOIN bene_fit.src_record r ON r.id=s.src_record_id
        WHERE s.fetch_dttm>%s AND NOT s.del_yn ORDER BY s.fetch_dttm DESC''', (since,)).fetchall()
    summary, listed = {}, []
    for source, kind, old_id, fetched, earlier in rows:
        key = f'{source}:{kind}'
        entry = summary.setdefault(key, {'source':SOURCE_NAMES.get(source, source), 'type':kind, 'new':0, 'changed':0})
        entry['new' if not earlier else 'changed'] += 1
        if kind == 'program' and len(listed) < CHANGE_NAMES_SHOWN and old_id in names:
            listed.append({'id':old_id, 'name':names[old_id]['name'], 'source':SOURCE_NAMES.get(source, source),
                           'kind':'new' if not earlier else 'changed', 'at':fetched.isoformat()})
    return {'hours':hours, 'summary':list(summary.values()), 'programs':listed}


def missing_programs(db, names):
    rows = db.execute("""SELECT old_rec_id,last_seen_dttm FROM bene_fit.src_record
        WHERE type_cd='program' AND presence_stat_cd='missing' ORDER BY last_seen_dttm""").fetchall()
    return [{'id':i, 'name':names.get(i, {}).get('name') or i, 'last_seen':seen.isoformat(),
             'hidden_from':(seen+dt.timedelta(days=GONE_AFTER_DAYS)).isoformat()} for i, seen in rows]


def alerts(status, disk, tasks, missing):
    found = []
    if not status:
        return [{'level':'warn', 'text':'자동 갱신 기록이 아직 없어요.'}]
    if status.get('status') == 'failed':
        found.append({'level':'bad', 'text':f"마지막 갱신이 {status.get('step')} 단계에서 실패했어요."})
    if status.get('status') == 'running':
        found.append({'level':'info', 'text':'갱신이 진행 중이에요.'})
    success = status.get('last_success_at')
    try:
        if not success or dt.datetime.now().astimezone()-dt.datetime.fromisoformat(success) > STALE_AFTER:
            found.append({'level':'bad', 'text':'이틀 넘게 갱신에 성공하지 못했어요.'})
    except ValueError:
        found.append({'level':'warn', 'text':'마지막 성공 시각을 읽지 못했어요.'})
    if status.get('notice_problems'):
        found.append({'level':'warn', 'text':'공고 수집에 문제가 있었어요: '+', '.join(map(str, status['notice_problems']))})
    for source, part in (status.get('backfill') or {}).items():
        if part.get('stop_reason'):
            found.append({'level':'warn', 'text':f"{SOURCE_NAMES.get(source, source)} 상세 채우기가 멈췄어요: {part['stop_reason']}"})
        if part.get('failed'):
            found.append({'level':'warn', 'text':f"{SOURCE_NAMES.get(source, source)} 상세 {part['failed']}건을 받지 못했어요."})
    for task in tasks or []:
        if task.get('result') not in (0, None, 267009, 267011):
            found.append({'level':'warn', 'text':f"예약 작업 '{task['name']}' 마지막 결과 코드가 {task['result']}이에요."})
    for name, free in disk.items():
        if free is not None and free < LOW_DISK_GB:
            found.append({'level':'warn', 'text':f'{name} 드라이브 여유 공간이 {free}GB예요.'})
    if len(missing) > 100:
        found.append({'level':'warn', 'text':f'원본에서 사라진 제도가 {len(missing)}건이에요. 원본 목록 이상일 수 있어요.'})
    return found or [{'level':'ok', 'text':'이상 없음'}]


def overview(db, coverage=None):
    status = read_json(REFRESH/'last-run.json')
    names = {row['id']:{'name':row['fields'].get('name'), 'source':row['source'], 'detail_available':row['detail_available']}
             for row in pg_records(db)}
    missing = missing_programs(db, names)
    tasks, disk = scheduled_tasks(), disks()
    return {'generated_at':dt.datetime.now().astimezone().isoformat(), 'alerts':alerts(status, disk, tasks, missing),
            'status':status, 'batches':batches(), 'programs':program_counts(db, names), 'changes':recent_changes(db, names),
            'missing':missing, 'gone_after_days':GONE_AFTER_DAYS, 'embedding':coverage, 'tasks':tasks, 'disk_gb_free':disk,
            'backups':backups(), 'log':log_tail()}
