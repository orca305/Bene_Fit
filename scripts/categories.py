"""Assigns each program to the fields in docs/CATEGORIES.md.

A source's own category is the first clue, but one of them is unreliable: Bokjiro lists a large share of
ordinary cash and in-kind support under "서민금융", and many local programs have no category at all.
For those, the program name and summary decide. The first field is the main one; "youth" is added
beside it when the name says 청년.
"""
import re

FIELDS = {'birth':'출산·육아', 'care':'돌봄·생활', 'housing':'주거', 'living':'생활비', 'finance':'금융·대출',
          'work':'일자리·창업', 'health':'건강·의료', 'education':'교육·장학', 'youth':'청년', 'other':'기타'}

# Source category -> field for categories that mean what they say.
TOKENS = {
    '임신·출산':'birth', '보육':'birth', '입양·위탁':'birth',
    '일자리':'work', '고용·창업':'work',
    '신체건강':'health', '정신건강':'health', '보건·의료':'health',
    '교육':'education', '주거':'housing', '에너지':'living',
}
# Catch-all categories: the program's words decide, and this is the field when no word fits.
WEAK = {'생활안정':'living', '생활지원':'living', '안전·위기':'living', '서민금융':'living',
        '보호·돌봄':'care', '주거·자립':'living', '보육·교육':'education'}
# Programs the source puts outside any field a person searches by.
# Programs for companies and business owners; a person looking for work is not their reader.
BUSINESS = r'기업|소상공인|사업자|업체|사업장'
PERSONAL = r'취업|구직|근로자|청년|일자리|창업|채용|훈련|재직|구직자|인력양성'
# Programs whose name addresses a company or its owner. Only these fields are set apart: a birth, health or housing
# program for a business owner is still read by that person as a person.
BUSINESS_NAME = r'기업|소상공인|사업자|업체|사업장|소기업|소공인|협동조합'
BUSINESS_FIELDS = {'other', 'work', 'finance', 'education', 'living'}
OTHER = {'농림축산어업', '문화·환경', '행정·안전', '문화·여가', '법률'}

# Ordered: the first rule that matches the name (then the summary) wins.
KEYWORDS = [
    ('finance', r'대출|융자|이차보전|이자 ?지원|보증료|신용보증|신용회복|햇살론|금융|채무'),
    ('other', r'농가|농산물|농기계|축산|사육|재배|영농|과수|양식|어선|어업인|법률상담|법무사|상권|소상공인|중소기업|사업장|민원'),
    ('housing', r'월세|전세|임대|주거|주택|하우징|보증금|집수리|빈집|이사비|주거급여'),
    ('birth', r'출산|임신|산모|영유아|육아|어린이집|보육|양육|입양|다자녀|난임|신생아|아동수당|아이돌봄'),
    ('health', r'의료|검진|예방접종|치료|건강|진료|수술|병원|간병|치매|재활|보장구|보조기기|보청기|틀니|임플란트|당뇨|암'),
    ('work', r'일자리|취업|창업|채용|고용|구직|직업|훈련|근로|인턴|일경험|자영업'),
    ('education', r'장학|학비|등록금|교육비|학자금|교복|학습|교재|검정고시|방과후|평생교육|학교.{0,6}급식|무상급식'),
    ('living', r'급식|식사|도시락|밑반찬'),
    ('living', r'요금|감면|세금|수수료'),
    ('care', r'돌봄|요양|활동지원|장애인|노인|어르신|경로|독거|장기요양|복지관|도우미'),
    ('living', r'생계|긴급|위기|수당|위로금|바우처|급여|지원금|기초생활|차상위|연금|상품권|교통비|무상교통|난방|연료|전기|가스'),
]


def keyword_field(name, summary=''):
    for text in (name or '', summary or ''):
        for field, pattern in KEYWORDS:
            if re.search(pattern, text):
                return field
    return None


def classify(fields, source=None):
    """Fields (the first is the main one) for a catalog record's `fields` dict."""
    name = fields.get('name') or ''
    summary = ' '.join(filter(None, (fields.get('summary'), fields.get('benefit'))))[:300]
    tokens = [t for t in re.split(r'\s*[,，]\s*', fields.get('category') or '') if t]
    found = []
    for token in tokens:
        field = TOKENS.get(token)
        if field is None and token in WEAK:
            hit = keyword_field(name, summary)
            field = hit if hit and not (token == '보육·교육' and hit == 'living') else WEAK[token]
        if field and field not in found:
            found.append(field)
    if found and found[0] == 'work' and re.search(BUSINESS, name + ' ' + summary[:120]) and not re.search(PERSONAL, name + ' ' + summary[:120]):
        found[0] = 'other'
    if not found:
        if tokens and all(t in OTHER for t in tokens):
            found.append('other')
        else:
            found.append(keyword_field(name, summary) or 'other')
    # Loans and youth programs also show under their own fields.
    if 'finance' not in found and re.search(KEYWORDS[0][1], name):
        found.append('finance')
    if 'housing' not in found and 'finance' in found and re.search(r'월세|전세|임대|주거|주택|보증금', name):
        found.append('housing')
    if '청년' in name and 'youth' not in found:
        found.append('youth')
    return found


def audience(fields, topics):
    """'business' for a program written for companies or business owners; None for everyone else."""
    name = fields.get('name') or ''
    if topics and topics[0] in BUSINESS_FIELDS and re.search(BUSINESS_NAME, name) and not re.search(PERSONAL, name):
        return 'business'
    return None
