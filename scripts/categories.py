"""Assigns each program to the fields in docs/CATEGORIES.md.

A source's own category is the first clue, but one of them is unreliable: Bokjiro lists a large share of
ordinary cash and in-kind support under "서민금융", and many local programs have no category at all.
For those, the program name and summary decide. The first field is the main one; "youth" is added
beside it when the name says 청년.
"""
import re

FIELDS = {'birth':'출산·육아', 'care':'돌봄·생활', 'housing':'주거', 'living':'생활비', 'finance':'금융·대출',
          'work':'일자리·창업', 'health':'건강·의료', 'education':'교육·장학', 'youth':'청년', 'other':'기타'}

# Source category -> field. Missing entries (and 서민금융) fall back to the keyword rules.
TOKENS = {
    '임신·출산':'birth', '보육':'birth', '입양·위탁':'birth',
    '보호·돌봄':'care', '생활지원':'living', '안전·위기':'living', '생활안정':'living', '에너지':'living',
    '주거':'housing', '주거·자립':'housing',
    '일자리':'work', '고용·창업':'work',
    '신체건강':'health', '정신건강':'health', '보건·의료':'health',
    '교육':'education',
}
# 보육·교육 is two things; the words decide, and 육아 is the default.
SPLIT = {'보육·교육'}
# Programs the source puts outside any field a person searches by.
OTHER = {'농림축산어업', '문화·환경', '행정·안전', '문화·여가', '법률'}

# Ordered: the first rule that matches the name (then the summary) wins.
KEYWORDS = [
    ('finance', r'대출|융자|이차보전|이자 ?지원|보증료|신용보증|신용회복|햇살론|금융|채무'),
    ('housing', r'월세|전세|임대|주거|주택|보증금|집수리|빈집|이사비|주거급여'),
    ('birth', r'출산|임신|산모|영유아|육아|어린이집|보육|양육|입양|다자녀|난임|신생아|아동수당|아이돌봄'),
    ('health', r'의료|검진|예방접종|치료|건강|진료|수술|병원|간병|치매|재활|보장구|보조기기|틀니|임플란트|당뇨|암'),
    ('work', r'일자리|취업|창업|채용|고용|구직|직업|훈련|근로|인턴|일경험|자영업'),
    ('education', r'장학|학비|등록금|교육비|학자금|교복|급식|학습|교재|검정고시|방과후'),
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
        if token in TOKENS:
            field = TOKENS[token]
        elif token in SPLIT:
            field = keyword_field(name, summary)
            field = field if field in ('birth', 'education', 'care', 'health') else 'birth'
        else:
            continue
        if field not in found:
            found.append(field)
    if not found:
        if tokens and all(t in OTHER for t in tokens):
            found.append('other')
        else:
            # 서민금융 or no category: the words decide; ordinary cash support is the default for 서민금융.
            found.append(keyword_field(name, summary) or ('living' if '서민금융' in tokens else 'other'))
    # Loans and youth programs also show under their own fields.
    if 'finance' not in found and re.search(KEYWORDS[0][1], name):
        found.append('finance')
    if 'housing' not in found and re.search(KEYWORDS[1][1], name) and 'finance' in found:
        found.append('housing')
    if '청년' in name and 'youth' not in found:
        found.append('youth')
    return found
