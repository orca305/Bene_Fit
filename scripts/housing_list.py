"""Public list of collected housing notices: each notice's newest stored rows, grouped by official notice.

Nothing here says a notice is open or that anyone qualifies; the browser marks past end dates and
filters by region, so the person's answers never reach the server.
"""
from urllib.parse import urlencode, urlsplit

from housing_notices import KEYS, PATH, date_value, lh_identity

MYHOME_HOSTS = ('www.myhome.go.kr', 'myhome.go.kr')


def myhome_link(url):
    try:
        parts = urlsplit(str(url or ''))
    except ValueError:
        return None
    return str(url) if parts.scheme == 'https' and parts.netloc.lower() in MYHOME_HOSTS else None


def newest_rows(db):
    """(source, fetched time, row) for each notice record's latest snapshot."""
    rows = db.execute('''SELECT DISTINCT ON (r.id) r.src_cd,s.fetch_dttm,s.raw_json
        FROM bene_fit.src_snapshot s JOIN bene_fit.src_record r ON r.id=s.src_record_id
        WHERE r.type_cd='notice' AND r.src_cd IN ('lh-notice','myhome') AND NOT s.del_yn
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


def build(observed):
    groups = {}
    for source, fetched, row in observed:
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
            'links': [{'label': label, 'url': url} for label, url in (('LH 공식 공고', item['url'] if item['id'].startswith('lh:') else None),
                      ('마이홈 공고', item['myhome_url'] or (item['url'] if not item['id'].startswith('lh:') else None))) if url],
            'complexes': [c for _, c in sorted(item['complexes'].items(), key=lambda x: (len(x[0]), x[0]))]})
    return sorted(result, key=lambda n: (n['published'] or '', n['id']), reverse=True)


def listing(db):
    notices = build(newest_rows(db))
    return {'notices': notices,
            'checked_at': max((n['checked_at'] for n in notices), default=None),
            'notice': '수집한 임대 공고예요. 현재 접수 중인지, 내가 신청할 수 있는지는 공식 공고문에서 확인해 주세요.'}
