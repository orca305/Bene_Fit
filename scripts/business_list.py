"""Public list of collected Bizinfo (기업마당) business support notices.

Business owners and start-ups are the readers; nothing here says a notice is open or that anyone qualifies.
The browser marks past end dates and filters by region and field, so no answers reach the server.
"""
import html
import re
from urllib.parse import urlsplit

from youth_catalog import NAMES

HOSTS = ('www.bizinfo.go.kr', 'bizinfo.go.kr')
PERIOD = re.compile(r'(\d{4})[-.](\d{2})[-.](\d{2})\s*~\s*(\d{4})[-.](\d{2})[-.](\d{2})')
# The source writes the period as free text when there is no date range.
KINDS = (('always', re.compile(r'상시')), ('budget', re.compile(r'예산|소진|선착순')),
         ('closed', re.compile(r'모집\s*완료|마감')), ('varies', re.compile(r'상이|별도|공고\s*참조')))
TAGS = re.compile(r'<[^>]+>')


def clean(value, limit=None):
    text = re.sub(r'\s+', ' ', html.unescape(TAGS.sub(' ', str(value or '')))).strip()
    return text[:limit] if limit else text


def link(url):
    try:
        parts = urlsplit(str(url or ''))
    except ValueError:
        return None
    return str(url) if parts.scheme == 'https' and parts.netloc.lower() in HOSTS else None


def period(text):
    """(start, end, kind): dates when the source gave a range, otherwise what the words say."""
    found = PERIOD.search(text or '')
    if found:
        g = found.groups()
        return f'{g[0]}-{g[1]}-{g[2]}', f'{g[3]}-{g[4]}-{g[5]}', 'period'
    return None, None, next((kind for kind, pattern in KINDS if pattern.search(text or '')), 'unknown')


def item(row):
    """One notice, or None when it has no id or title."""
    number, title = clean(row.get('pblancId')), clean(row.get('pblancNm'))
    if not number or not title:
        return None
    start, end, kind = period(clean(row.get('reqstBeginEndDe')))
    agency = clean(row.get('jrsdInsttNm'))
    first = agency.split(' ')[0]
    return {'id': number, 'title': title, 'agency': agency, 'executor': clean(row.get('excInsttNm')),
            'region': NAMES.get(first), 'field': clean(row.get('pldirSportRealmLclasCodeNm')) or '기타',
            'target': clean(row.get('trgetNm')), 'summary': clean(row.get('bsnsSumryCn'), 300),
            'period_text': clean(row.get('reqstBeginEndDe')), 'start': start, 'end': end, 'kind': kind,
            'method': clean(row.get('reqstMthPapersCn'), 200), 'contact': clean(row.get('refrncNm'), 120),
            'url': link(row.get('pblancUrl')), 'posted': clean(row.get('creatPnttm'))[:10],
            'tags': [t for t in (x.strip() for x in str(row.get('hashtags') or '').split(',')) if t][:8]}


def listing(db):
    rows = db.execute('''SELECT DISTINCT ON (r.id) r.ext_id,s.raw_json
        FROM bene_fit.src_snapshot s JOIN bene_fit.src_record r ON r.id=s.src_record_id
        WHERE r.type_cd='notice' AND r.src_cd='bizinfo' AND NOT s.del_yn
        ORDER BY r.id,s.fetch_dttm DESC,s.id DESC''').fetchall()
    notices = [made for _, payload in rows for row in payload.get('rows', [])[:1] if (made := item(row))]
    return {'notices': sorted(notices, key=lambda n: n['id'])}
