"""Public list of collected housing notices: each notice's newest stored rows, grouped by official notice.

Nothing here says a notice is open or that anyone qualifies; the browser marks past end dates and
filters by region, so the person's answers never reach the server.
"""
import datetime as dt
import re
from urllib.parse import urlencode, urlsplit

from housing_notices import KEYS, PATH, date_value, lh_identity

MYHOME_HOSTS = ('www.myhome.go.kr', 'myhome.go.kr')
APPLYHOME_HOSTS = ('www.applyhome.co.kr', 'applyhome.co.kr')
IH_HOSTS = ('www.ih.co.kr', 'ih.co.kr')
# Incheon's board mixes recruitment posts with results, contracts and procurement; only recruitment posts are listed.
# The board gives no application period, so a post is listed for IH_DAYS days after it was written.
IH_RECRUIT = re.compile(r'모집\s*(공고|안내)|입주자\s*모집|입점자\s*모집')
IH_OTHER = re.compile(r'결과|추첨|동호|평가위원|계약체결|당첨|선정')
IH_DAYS = 45
# Applyhome writes the supply region in two letters; the browser normalizes the older province names.
APPLYHOME_REGIONS = {'서울':'서울특별시', '부산':'부산광역시', '대구':'대구광역시', '인천':'인천광역시', '광주':'광주광역시',
                     '대전':'대전광역시', '울산':'울산광역시', '세종':'세종특별자치시', '경기':'경기도', '강원':'강원특별자치도',
                     '충북':'충청북도', '충남':'충청남도', '전북':'전북특별자치도', '전남':'전라남도', '경북':'경상북도',
                     '경남':'경상남도', '제주':'제주특별자치도'}
APPLYHOME_START_FIELDS = ('RCEPT_BGNDE', 'SPSPLY_RCEPT_BGNDE', 'SUBSCRPT_RCEPT_BGNDE', 'GNRL_RCEPT_BGNDE')
APPLYHOME_END_FIELDS = ('RCEPT_ENDDE', 'SPSPLY_RCEPT_ENDDE', 'SUBSCRPT_RCEPT_ENDDE', 'GNRL_RCEPT_ENDDE',
                        'GNRL_RNK1_CRSPAREA_ENDDE', 'GNRL_RNK1_ETC_AREA_ENDDE', 'GNRL_RNK1_ETC_GG_ENDDE',
                        'GNRL_RNK2_CRSPAREA_ENDDE', 'GNRL_RNK2_ETC_AREA_ENDDE', 'GNRL_RNK2_ETC_GG_ENDDE')
APPLYHOME_START_ALL = APPLYHOME_START_FIELDS + ('GNRL_RNK1_CRSPAREA_RCPTDE', 'GNRL_RNK1_ETC_AREA_RCPTDE', 'GNRL_RNK1_ETC_GG_RCPTDE',
                                               'GNRL_RNK2_CRSPAREA_RCPTDE', 'GNRL_RNK2_ETC_AREA_RCPTDE', 'GNRL_RNK2_ETC_GG_RCPTDE')


def myhome_link(url):
    try:
        parts = urlsplit(str(url or ''))
    except ValueError:
        return None
    return str(url) if parts.scheme == 'https' and parts.netloc.lower() in MYHOME_HOSTS else None


def applyhome_link(url):
    try:
        parts = urlsplit(str(url or ''))
    except ValueError:
        return None
    return str(url) if parts.scheme == 'https' and parts.netloc.lower() in APPLYHOME_HOSTS else None


def newest_rows(db):
    """(source, fetched time, row) for each notice record's latest snapshot."""
    rows = db.execute('''SELECT DISTINCT ON (r.id) r.src_cd,s.fetch_dttm,s.raw_json
        FROM bene_fit.src_snapshot s JOIN bene_fit.src_record r ON r.id=s.src_record_id
        WHERE r.type_cd='notice' AND r.src_cd IN ('lh-notice','myhome','applyhome','incheon-ih') AND NOT s.del_yn
        ORDER BY r.id,s.fetch_dttm DESC,s.id DESC''').fetchall()
    return [(source, fetched, row) for source, fetched, payload in rows for row in payload.get('rows', [])]


def text_of(value):
    return value.strip() if isinstance(value, str) and value.strip() else None


def whole(value):
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def complex_of(row):
    """One housing complex of a MyHome notice. Money and counts only when they are plain numbers."""
    return {'name': text_of(row.get('hsmpNm')), 'address': text_of(row.get('fullAdres')), 'house_type': text_of(row.get('houseTyNm')),
            'supply': whole(row.get('sumSuplyCo')), 'deposit': whole(row.get('rentGtn')), 'rent': whole(row.get('mtRntchrg')),
            'winners_on': date_value(row.get('przwnerPresnatnDe'))}


def applyhome_item(groups, row, fetched):
    """One applyhome sale notice: its own identity (kind, house number, notice number), one complex, many dates."""
    key = f"applyhome:{row.get('SALE_KIND')}:{row.get('HOUSE_MANAGE_NO')}:{row.get('PBLANC_NO')}"
    item = groups.setdefault(key, {'id': key, 'titles': set(), 'kinds': set(), 'regions': set(), 'districts': set(),
        'agencies': set(), 'statuses': set(), 'starts': set(), 'ends': set(), 'published': set(), 'units': set(),
        'sources': set(), 'checked_at': None, 'url': None, 'myhome_url': None, 'complexes': {}, 'raw_dates': []})
    item['sources'].add('청약홈')
    item['url'] = item['url'] or applyhome_link(row.get('PBLANC_URL'))
    for name, field in (('titles', 'HOUSE_NM'), ('kinds', 'HOUSE_SECD_NM'), ('agencies', 'BSNS_MBY_NM')):
        value = text_of(row.get(field))
        if value:
            item[name].add(value)
    region = text_of(row.get('SUBSCRPT_AREA_CODE_NM'))
    if region:
        item['regions'].add(APPLYHOME_REGIONS.get(region, region))
    for name, fields in (('starts', APPLYHOME_START_ALL), ('ends', APPLYHOME_END_FIELDS), ('published', ('RCRIT_PBLANC_DE',))):
        for field in fields:
            raw = row.get(field)
            value = date_value(raw)
            if value:
                item[name].add(value)
            elif raw not in (None, ''):
                item['raw_dates'].append(str(raw))
    item['units'].add('1')
    item['complexes']['1'] = {'name': text_of(row.get('HOUSE_NM')), 'address': text_of(row.get('HSSPLY_ADRES')),
        'house_type': text_of(row.get('HOUSE_SECD_NM')), 'supply': whole(row.get('TOT_SUPLY_HSHLDCO')), 'deposit': None,
        'rent': None, 'winners_on': date_value(row.get('PRZWNER_PRESNATN_DE'))}
    stamp = fetched.isoformat() if hasattr(fetched, 'isoformat') else str(fetched)
    item['checked_at'] = max(filter(None, [item['checked_at'], stamp]))


def incheon_item(groups, row, fetched, today):
    """An Incheon board post that recruits residents or tenants and is recent; its dates are never guessed."""
    title = text_of(row.get('sj'))
    written = date_value(row.get('crtYmd'))
    try:
        parts = urlsplit(str(row.get('link') or ''))
    except ValueError:
        return
    link = str(row['link']) if parts.scheme == 'https' and parts.netloc.lower() in IH_HOSTS else None
    if not (title and written and link and IH_RECRUIT.search(title) and not IH_OTHER.search(title)):
        return
    if written < (today - dt.timedelta(days=IH_DAYS)).isoformat():
        return
    key = 'incheon-ih:' + link
    item = groups.setdefault(key, {'id': key, 'titles': {title}, 'kinds': {'인천도시공사 ' + (text_of(row.get('seNm')) or '공고')},
        'regions': {'인천광역시'}, 'districts': set(), 'agencies': {'인천도시공사'}, 'statuses': set(), 'starts': set(), 'ends': set(),
        'published': {written}, 'units': {'1'}, 'sources': {'인천도시공사'}, 'checked_at': None, 'url': link, 'myhome_url': None,
        'complexes': {}, 'raw_dates': []})
    stamp = fetched.isoformat() if hasattr(fetched, 'isoformat') else str(fetched)
    item['checked_at'] = max(filter(None, [item['checked_at'], stamp]))


def build(observed, today=None):
    today = today or dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()
    groups = {}
    for source, fetched, row in observed:
        if source == 'incheon-ih':
            incheon_item(groups, row, fetched, today)
            continue
        if source == 'applyhome':
            applyhome_item(groups, row, fetched)
            continue
        lh = source == 'lh-notice'
        identity = lh_identity(row.get('DTL_URL' if lh else 'url', ''))
        if lh and identity != tuple(str(row.get(k, '')) for k in ('PAN_ID', 'CCR_CNNT_SYS_DS_CD', 'UPP_AIS_TP_CD', 'AIS_TP_CD')):
            identity = None
        key = 'lh:' + ':'.join(identity) if identity else f'{source}:{row.get("PAN_ID" if lh else "pblancId")}'
        item = groups.setdefault(key, {'id': key, 'titles': set(), 'kinds': set(), 'regions': set(), 'districts': set(),
            'agencies': set(), 'statuses': set(), 'starts': set(), 'ends': set(), 'published': set(), 'units': set(),
            'sources': set(), 'checked_at': None, 'url': None, 'myhome_url': None, 'complexes': {}, 'raw_dates': []})
        if identity:
            item['url'] = 'https://apply.lh.or.kr' + PATH + '?' + urlencode(dict(zip(KEYS, identity)))
        elif not item['url'] and not lh:
            item['url'] = myhome_link(row.get('pcUrl'))
        item['sources'].add('LH' if lh else '마이홈')
        pairs = (('titles', 'PAN_NM'), ('kinds', 'AIS_TP_CD_NM'), ('regions', 'CNP_CD_NM'), ('statuses', 'PAN_SS')) if lh else (
            ('titles', 'pblancNm'), ('kinds', 'suplyTyNm'), ('regions', 'brtcNm'), ('districts', 'signguNm'),
            ('agencies', 'suplyInsttNm'), ('statuses', 'sttusNm'))
        for name, field in pairs:
            value = row.get(field)
            if isinstance(value, str) and value.strip():
                item[name].add(value.strip())
        if not lh:
            item['units'].add(str(row.get('houseSn')))
            item['myhome_url'] = item['myhome_url'] or myhome_link(row.get('pcUrl'))
            item['complexes'][str(row.get('houseSn'))] = complex_of(row)
        for name, field in ((('published', 'PAN_DT'), ('ends', 'CLSG_DT')) if lh else
                            (('published', 'rcritPblancDe'), ('starts', 'beginDe'), ('ends', 'endDe'))):
            raw = row.get(field)
            value = date_value(raw)
            if value:
                item[name].add(value)
            elif raw not in (None, ''):
                item['raw_dates'].append(str(raw))
        stamp = fetched.isoformat() if hasattr(fetched, 'isoformat') else str(fetched)
        item['checked_at'] = max(filter(None, [item['checked_at'], stamp]))
    result = []
    for item in groups.values():
        titles = sorted(item['titles'])
        result.append({'id': item['id'], 'title': titles[0] if titles else '공고명 미확인',
            'kind': ' · '.join(sorted(item['kinds'])), 'regions': sorted(item['regions']), 'districts': sorted(item['districts']),
            'agency': ' · '.join(sorted(item['agencies'])), 'status': ' · '.join(sorted(item['statuses'])),
            'published': max(item['published'], default=None), 'starts': sorted(item['starts']), 'ends': sorted(item['ends']),
            'date_problem': bool(item['raw_dates']), 'units': len(item['units']), 'sources': sorted(item['sources']),
            'url': item['url'], 'checked_at': item['checked_at'],
            'links': [{'label': label, 'url': url} for label, url in (
                      ('LH 공식 공고', item['url'] if item['id'].startswith('lh:') else None),
                      ('청약홈 공고', item['url'] if item['id'].startswith('applyhome:') else None),
                      ('인천도시공사 공고', item['url'] if item['id'].startswith('incheon-ih:') else None),
                      ('마이홈 공고', item['myhome_url'] or (item['url'] if item['id'].startswith('myhome') else None))) if url],
            'complexes': [c for _, c in sorted(item['complexes'].items(), key=lambda x: (len(x[0]), x[0]))]})
    return sorted(result, key=lambda n: (n['published'] or '', n['id']), reverse=True)


def listing(db):
    notices = build(newest_rows(db))
    return {'notices': notices,
            'checked_at': max((n['checked_at'] for n in notices), default=None),
            'notice': '수집한 임대·분양 공고예요. 현재 접수 중인지, 내가 신청할 수 있는지는 공식 공고문에서 확인해 주세요.'}
