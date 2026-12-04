import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from categories import classify, FIELDS


def c(name, category=None, **more):
    return classify({'name':name, 'category':category, **more})


assert c('첫만남이용권', '임신·출산') == ['birth']
assert c('주거급여', '주거·자립') == ['housing']
assert c('농기계 임대', '농림축산어업') == ['other'], 'agriculture stays outside the fields'
assert c('보육·교육 항목', '보육·교육', summary='어린이집 보육료') == ['birth']
assert c('고등학생 학비 지원', '보육·교육') == ['education']
# 서민금융 is a catch-all in the source: ordinary support goes by its words, loans go to 금융·대출.
assert c('참전명예수당 지급', '서민금융') == ['living']
assert c('한부모가족 전세자금 지원', '서민금융') == ['housing']
assert c('화성시 청년 전월세 보증금 대출이자 지원', '서민금융') == ['finance', 'housing', 'youth']
assert c('저소득 어르신 틀니 지원', '서민금융') == ['health']
# No category: the words decide; nothing recognisable is 기타.
assert c('시각장애인 소리신문 구독료 지원') == ['care']
assert c('청송군 민원처리') == ['other']
assert 'youth' in c('청년 면접수당', '일자리') and c('청년 면접수당', '일자리')[0] == 'work'
assert set(sum((c(n, k) for n, k in (('a', '일자리'), ('b', None), ('c', '주거'))), [])) <= set(FIELDS)
# Catch-all categories give way to words; companies' programs are not for job seekers.
assert c('마포 징검다리 주택사업', '생활지원') == ['housing']
assert c('어르신 무료급식', '안전·위기') == ['living']
assert c('중소기업 취업 연계 지원', '고용·창업', summary='기업 지원') == ['work'], 'personal words keep it a job program'
assert c('수출컨소시엄 중소기업 해외전시회', '고용·창업', summary='중소기업 해외 진출') == ['other']
assert c('관외전입자 상품권 지원', '주거·자립') == ['living']
assert c('교육급여', '보육·교육') == ['education']
# Business audience: names that address companies or owners, in the fields a business reads; never a person's own benefit.
from categories import audience
a = lambda name, topics: audience({'name': name}, topics)
assert a('소상공인 재기지원', ['work']) == 'business' and a('수산식품 기업 바우처', ['other']) == 'business'
assert a('소상공인 특례보증 이차보전', ['finance']) == 'business'
assert a('중소기업 취업연계 장학금', ['other']) is None and a('재창업기업 사업화 지원', ['work']) is None
assert a('대전 소상공인 출산 및 양육 지원사업', ['birth']) is None and a('청년 월세 지원', ['housing']) is None
print('categories: PASS')
