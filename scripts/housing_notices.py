"""Read-only notice review candidates; dates never activate eligibility rules."""
from datetime import datetime
import hashlib
import json
from urllib.parse import urlsplit,parse_qs,urlencode
from pg_db import ROOT

PILOT='gov24:999000000026'
KEYS=('panId','ccrCnntSysDsCd','uppAisTpCd','aisTpCd')
PATH='/lhapply/apply/wt/wrtanc/selectWrtancInfo.do'
REVIEW_DIR=ROOT/'data/review/housing-notices'


def review_path(identifier):
    return REVIEW_DIR/(hashlib.sha256(identifier.encode()).hexdigest()+'.json')


def lh_identity(url):
    try:
        p=urlsplit(url)
        if p.scheme!='https' or p.netloc.lower()!='apply.lh.or.kr' or p.path!=PATH or p.fragment:return None
        q=parse_qs(p.query,keep_blank_values=True)
        if any(len(q.get(k,[]))!=1 or not q[k][0].isascii() or not q[k][0].isdigit() for k in KEYS):return None
        return tuple(q[k][0] for k in KEYS)
    except (ValueError,TypeError):return None


def date_value(raw):
    if not isinstance(raw,str):return None
    for fmt in ('%Y%m%d','%Y.%m.%d','%Y-%m-%d'):
        try:
            value=datetime.strptime(raw,fmt)
            if value.strftime(fmt)==raw:return value.date().isoformat()
        except ValueError:pass
    return None


def candidates(snapshots):
    groups={}
    for source,snapshot,checked,rows in snapshots:
        for index,row in enumerate(rows):
            if row.get('AIS_TP_CD_NM' if source=='lh-notice' else 'suplyTyNm')!='행복주택':continue
            url=row.get('DTL_URL' if source=='lh-notice' else 'url','')
            identity=lh_identity(url)
            if source=='lh-notice':
                expected=tuple(str(row.get(k,'')) for k in ('PAN_ID','CCR_CNNT_SYS_DS_CD','UPP_AIS_TP_CD','AIS_TP_CD'))
                if identity!=expected:identity=None
            key='lh:'+':'.join(identity) if identity else f'{source}:{snapshot}:{index}'
            group=groups.setdefault(key,{'id':key,'source_url':'https://apply.lh.or.kr'+PATH+'?'+urlencode(dict(zip(KEYS,identity))) if identity else None,
                'titles':set(),'regions':set(),'units':set(),'observations':[], 'correction':False,'relaxed_conditions':False})
            title=row.get('PAN_NM' if source=='lh-notice' else 'pblancNm','')
            if not isinstance(title,str):title='공고명 미확인'
            group['titles'].add(title)
            region=row.get('CNP_CD_NM' if source=='lh-notice' else 'brtcNm')
            if region:group['regions'].add(region)
            if source=='myhome':group['units'].add((str(row.get('pblancId')),str(row.get('houseSn'))))
            group['correction']|='정정' in title or '정정' in str(row.get('sttusNm','')) or bool(row.get('beforePblancId'))
            group['relaxed_conditions']|=any(t in title.replace(' ','') for t in ('자격완화','선계약','후검증'))
            fields={'published_date':'PAN_DT','listed_date':'PAN_NT_ST_DT','application_end':'CLSG_DT'} if source=='lh-notice' else {
                'published_date':'rcritPblancDe','application_start':'beginDe','application_end':'endDe'}
            for role,field in fields.items():
                raw=row.get(field)
                group['observations'].append({'source':source,'snapshot_id':str(snapshot),'row_index':index,
                    'checked_at':str(checked),'role':role,'field':field,'raw':raw,'value':date_value(raw)})
    output=[]
    for group in groups.values():
        conflicts=[];dates={}
        for role in ('published_date','listed_date','application_start','application_end'):
            observations=[o for o in group['observations'] if o['role']==role]
            values={o['value'] for o in observations if o['value']}
            invalid=any(o['raw'] not in (None,'') and o['value'] is None for o in observations)
            dates[role]=next(iter(values)) if len(values)==1 and not invalid else None
            if len(values)>1 or invalid:conflicts.append(role)
        if dates['application_start'] and dates['application_end'] and dates['application_start']>dates['application_end']:
            conflicts.append('application_order')
        blockers=['공고문 원문·첨부와 자격 기준일 미검토','제도·공고 회차 연결 미승인']
        if group['correction']:blockers.append('정정 공고 이력과 변경 범위 확인 필요')
        if group['relaxed_conditions']:blockers.append('자격 완화·선계약 등 별도 조건 확인 필요')
        if conflicts:blockers.append('일정 필드 충돌 또는 형식 오류')
        if not group['source_url']:blockers.append('공식 공고 식별자·URL 일치 확인 필요')
        group.update({'title':sorted(group.pop('titles'))[0],'regions':sorted(group['regions']),
            'unit_count':len(group.pop('units')),'dates':dates,'date_conflicts':conflicts,
            'eligibility_reference_date':None,'verified':False,'blockers':blockers})
        output.append(group)
    return sorted(output,key=lambda g:(g['dates']['published_date'] or '',g['id']),reverse=True)


def newer_notices(snapshots):
    """Older candidate id -> latest candidate id (None if unclear), only from MyHome beforePblancId links."""
    keys={};links=[]
    for source,_,_,rows in snapshots:
        if source!='myhome':continue
        for row in rows:
            identity=lh_identity(row.get('url',''))
            if row.get('suplyTyNm')!='행복주택' or not identity:continue
            key='lh:'+':'.join(identity)
            keys.setdefault(str(row.get('pblancId')),set()).add(key)
            if row.get('beforePblancId'):links.append((str(row['beforePblancId']),key))
    direct={}
    for before,key in links:
        older=keys.get(before,set())
        if len(older)==1 and key not in older:direct.setdefault(next(iter(older)),set()).add(key)
    result={}
    for start in direct:
        current=start;seen=set()
        while current not in seen and len(direct.get(current,()))==1:
            seen.add(current);current=next(iter(direct[current]))
        # A branch or a cycle still has unresolved successors.
        result[start]=None if current in direct else current
    return result


def for_program(db,identifier):
    if identifier!=PILOT:return None
    snapshots=db.execute('''SELECT r.src_cd,s.id,s.fetch_dttm,s.raw_json
        FROM bene_fit.active_src_snapshot s JOIN bene_fit.src_record r ON r.id=s.src_record_id
        WHERE r.type_cd='notice' AND r.src_cd IN ('lh-notice','myhome') ORDER BY r.src_cd,r.id,s.id''').fetchall()
    observed=[(source,sid,checked,payload['rows']) for source,sid,checked,payload in snapshots]
    items=candidates(observed)
    for item in items:
        path=review_path(item['id'])
        if not path.exists():continue
        try:
            report=json.loads(path.read_text(encoding='utf-8'))
            if report['candidate']!=item or report['approved'] is not False:continue
            page=report['official_page']
            if lh_identity(page['url'])!=lh_identity(item['source_url']):continue
            item['page_review']={'sha256':page['sha256'],'exported_at':report['exported_at'],
                'periods':page['application_period_observations'],'conflict':report['page_date_conflict']}
            from review_notice_attachment import current_annotation
            annotation=current_annotation(report)
            if annotation:item['page_review']['attachment']=annotation
            if report['page_date_conflict']:item['blockers'].append('공식 페이지 내 접수 일정 충돌·첨부 확인 필요')
        except (KeyError,ValueError,TypeError):continue
    # Kept beside the candidates: a stored page review must still match its candidate exactly.
    return {'candidates':items,'newer':newer_notices(observed),
            'notice':'수집 시점의 행복주택 공고 후보입니다. 거주 지역 적용·현재 접수·자격 기준일은 확인 전입니다.'}
