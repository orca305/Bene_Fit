"""Youth Center (온통청년) youth policies, shaped like the benefit programs the search screen already shows.

The policies are collected and stored as notices (provider 'youth-center'); nothing here touches the
program tables or embeddings. A record's region comes from the district codes the source lists, its age
window only counts when the source says the age is limited, and marriage is kept as a plain answer.
"""
import re

# First two digits of a district code -> the province the screen knows it by.
PROVINCES = {'11':'서울특별시', '26':'부산광역시', '27':'대구광역시', '28':'인천광역시', '29':'전남광주통합특별시',
             '30':'대전광역시', '31':'울산광역시', '36':'세종특별자치시', '41':'경기도', '42':'강원특별자치도',
             '51':'강원특별자치도', '43':'충청북도', '44':'충청남도', '45':'전북특별자치도', '52':'전북특별자치도',
             '46':'전남광주통합특별시', '47':'경상북도', '48':'경상남도', '50':'제주특별자치도'}
# Province names as the source writes them in an organisation name.
NAMES = {**{name:name for name in PROVINCES.values()},
         '전라남도':'전남광주통합특별시', '광주광역시':'전남광주통합특별시', '서울시':'서울특별시', '강원도':'강원특별자치도',
         '전라북도':'전북특별자치도', '제주도':'제주특별자치도'}
MARRIAGE = {'0055001':'married', '0055002':'single'}
# Employment and schooling codes. Names below are from the code table of the 청년정책 API as transcribed in a public
# project's API notes (2026-12-04); the official definition file was not downloaded. 0013010 and 0049010 mean no limit.
# 0013 재직자 001, 자영업자 002, 미취업자 003, 프리랜서 004, 일용근로자 005, (예비)창업자 006, 단기근로자 007, 영농종사자 008, 기타 009.
# 0049 고졸 미만 001, 고교 재학 002, 고졸 예정 003, 고교 졸업 004, 대학 재학 005, 대학 예정 006, 대학 졸업 007, 석·박사 008, 기타 009.
# 석·박사 may be enrolled or graduated, so it counts for both. Used only to reorder results, never to hide a program.
WORK = {'0013001':'employed', '0013002':'self_employed', '0013003':'seeking', '0013004':'self_employed',
        '0013005':'employed', '0013006':'self_employed', '0013007':'employed', '0013008':'self_employed', '0013009':'other'}
SCHOOL = {'0049005':'enrolled', '0049006':'enrolled', '0049007':'graduated', '0049008':('enrolled', 'graduated'), '0049009':'other',
          '0049001':'secondary', '0049002':'secondary', '0049003':'secondary', '0049004':'secondary'}
CATEGORY_WORDS = {'일자리':'일자리', '주거':'주거', '교육':'교육', '건강':'신체건강'}
BLANK = re.compile(r'^\s*$')


def clean(value):
    return re.sub(r'\s+', ' ', str(value or '').replace('\r', '\n')).strip()


def province(row):
    """The one province a policy is for; None when it is nationwide or cannot be told."""
    zips = [code for code in str(row.get('zipCd') or '').split(',') if code.strip()]
    found = {PROVINCES.get(code.strip()[:2]) for code in zips}
    if zips:
        return found.pop() if len(found) == 1 and None not in found else None
    for key in ('operInstCdNm', 'sprvsnInstCdNm', 'rgtrInstCdNm', 'rgtrUpInstCdNm', 'rgtrHghrkInstCdNm'):
        first = clean(row.get(key)).split(' ')[0]
        if first in NAMES:
            return NAMES[first]
    return None


def district(row, region):
    if not region:
        return None
    for key in ('operInstCdNm', 'sprvsnInstCdNm', 'rgtrInstCdNm', 'rgtrUpInstCdNm'):
        words = clean(row.get(key)).split(' ')
        if words[0] in NAMES and len(words) > 1 and re.search(r'[시군구]$', words[1]):
            return words[1]
        if len(words) == 1 and re.search(r'[시군구]$', words[0]) and words[0] not in NAMES:
            return words[0]
    return None


def dotted(value):
    value = clean(value)
    return f'{value[:4]}.{value[4:6]}.{value[6:8]}' if re.fullmatch(r'\d{8}', value) else None


def deadline(row):
    if row.get('aplyPrdSeCd') == '0057001':
        match = re.fullmatch(r'(\d{8})\s*~\s*(\d{8})', clean(row.get('aplyYmd')))
        if match:
            return f'{dotted(match[1])} ~ {dotted(match[2])}'
    if row.get('aplyPrdSeCd') == '0057002':
        return '상시 신청'
    return ''


def age_window(row):
    """The stated age limits; a source that says limited but gives 0 to 0 (or reversed numbers) has none."""
    low, high = clean(row.get('sprtTrgtMinAge')), clean(row.get('sprtTrgtMaxAge'))
    if row.get('sprtTrgtAgeLmtYn') != 'Y' or not (low.isdigit() and high.isdigit()):
        return None
    return [int(low), int(high)] if 0 <= int(low) <= int(high) and int(high) > 0 else None


def age_text(row):
    window = age_window(row)
    return f'만 {window[0]}세 ~ {window[1]}세' if window else ''


def income_text(row):
    if row.get('earnCndSeCd') == '0043002' and clean(row.get('earnMaxAmt')) not in ('', '0'):
        return f'연소득 {clean(row.get("earnMinAmt")) or 0}만원 ~ {clean(row.get("earnMaxAmt"))}만원'
    return clean(row.get('earnEtcCn')) if row.get('earnCndSeCd') == '0043003' else ''


def states(row, key, table):
    """The distinct answers a multi-valued code field names; empty when it says no limit."""
    codes = [code.strip() for code in str(row.get(key) or '').split(',') if code.strip()]
    if not codes or not all(code in table for code in codes):
        return []
    return sorted({answer for code in codes for answer in (table[code] if isinstance(table[code], tuple) else (table[code],))})


def record(row, checked_at=None):
    """One policy as a catalog record; None when it has no number or name."""
    number, name = clean(row.get('plcyNo')), clean(row.get('plcyNm'))
    if not number or not name:
        return None
    region = province(row)
    place = district(row, region)
    agency = ' '.join(filter(None, (region, place))) or clean(row.get('sprvsnInstCdNm') or row.get('operInstCdNm'))
    category = ', '.join(word for key, word in CATEGORY_WORDS.items() if key in clean(row.get('lclsfNm')) + clean(row.get('mclsfNm')))
    target = ' · '.join(filter(None, (age_text(row), clean(row.get('addAplyQlfcCndCn')))))
    fields = {'name':name, 'summary':clean(row.get('plcyExplnCn')), 'agency':agency, 'category':category,
              'benefit':clean(row.get('plcySprtCn')), 'target':target, 'criteria':income_text(row),
              'application':clean(row.get('plcyAplyMthdCn')), 'documents':clean(row.get('sbmsnDcmntCn')),
              'deadline':deadline(row), 'source_url':clean(row.get('aplyUrlAddr')) or clean(row.get('refUrlAddr1')),
              'source_modified_at':clean(row.get('lastMdfcnDt')), 'region':region or ''}
    out = {'id':'youth-center:' + number, 'source':'youth-center', 'source_id':number, 'checked_at':checked_at,
           'review_group':'regional_source' if region else 'national_candidate', 'detail_available':True,
           'fields':{key:value for key, value in fields.items() if value}, 'provenance':{}}
    window = age_window(row)
    if window:
        out['age_window'] = window
    if row.get('mrgSttsCd') in MARRIAGE:
        out['marriage'] = MARRIAGE[row['mrgSttsCd']]
    for name, key, table in (('work_states', 'jobCd', WORK), ('school_states', 'schoolCd', SCHOOL)):
        found = states(row, key, table)
        if found:
            out[name] = found
    return out


def embedding_inputs(record, limit=1200):
    """(field, text) pieces of a policy for semantic search; the name leads each so a piece stands alone."""
    fields = record['fields']
    pieces = {'summary':fields.get('summary'), 'benefit':fields.get('benefit'),
              'target':' '.join(filter(None, (fields.get('target'), fields.get('criteria'))))}
    return [(field, (fields['name'] + chr(10) + text)[:limit]) for field, text in pieces.items() if text]


def records(db):
    """Newest stored snapshot of every collected policy."""
    import migrate_postgres
    out = []
    for _, payload in migrate_postgres.latest_notices(db, 'youth-center'):
        for row in payload['rows'][:1]:
            made = record(row)
            if made:
                out.append(made)
    return out


def one(db, identifier):
    return next((item for item in records(db) if item['id'] == identifier), None)
