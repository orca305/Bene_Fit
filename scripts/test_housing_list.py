"""Housing notice list: official-notice grouping, safe links, no invented dates."""
import datetime as dt

from housing_list import build, myhome_link

URL = 'https://apply.lh.or.kr/lhapply/apply/wt/wrtanc/selectWrtancInfo.do?panId=123&ccrCnntSysDsCd=03&uppAisTpCd=06&aisTpCd=10&mi=1026'
WHEN = dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc)


def main():
    lh = {'PAN_ID':'123', 'CCR_CNNT_SYS_DS_CD':'03', 'UPP_AIS_TP_CD':'06', 'AIS_TP_CD':'10', 'DTL_URL':URL, 'PAN_NM':'대전 행복주택 모집',
          'AIS_TP_CD_NM':'행복주택', 'CNP_CD_NM':'대전광역시', 'PAN_SS':'공고중', 'PAN_DT':'20261118', 'CLSG_DT':'2026.12.15'}
    home = {'url':URL, 'pblancId':'900', 'houseSn':1, 'pblancNm':'대전 행복주택 모집', 'suplyTyNm':'행복주택', 'brtcNm':'대전광역시',
            'signguNm':'유성구', 'suplyInsttNm':'LH', 'beginDe':'20261130', 'endDe':'20261215', 'rcritPblancDe':'20261118',
            'pcUrl':'https://www.myhome.go.kr/hws/portal/sch/selectRsdtRcritNtcDetailView.do?pblancId=900&houseSn=1',
            'hsmpNm':'가단지', 'fullAdres':'대전광역시 유성구 대학로 99 ', 'houseTyNm':'아파트', 'sumSuplyCo':5, 'rentGtn':'1000', 'mtRntchrg':120000,
            'przwnerPresnatnDe':'20261220'}
    other = {'url':'https://auchome.auc.or.kr', 'pblancId':'901', 'houseSn':1, 'pblancNm':'안양 청년임대', 'suplyTyNm':'국민임대',
             'brtcNm':'경기도', 'signguNm':'안양시 동안구', 'beginDe':'20261130', 'endDe':'20270331',
             'pcUrl':'https://www.myhome.go.kr/hws/portal/sch/selectRsdtRcritNtcDetailView.do?pblancId=901&houseSn=1'}
    result = build([('lh-notice', WHEN, lh), ('myhome', WHEN, home), ('myhome', WHEN, {**home, 'houseSn':2}), ('myhome', WHEN, other)])
    assert len(result) == 2
    same = next(n for n in result if n['id'].startswith('lh:'))
    assert same['units'] == 2 and same['sources'] == ['LH', '마이홈'] and same['regions'] == ['대전광역시'] and same['districts'] == ['유성구']
    assert same['starts'] == ['2026-11-30'] and same['ends'] == ['2026-12-15'] and same['published'] == '2026-11-18'
    assert same['url'] == URL.split('&mi=')[0] and not same['date_problem']
    first = same['complexes'][0]
    assert first == {'name':'가단지', 'address':'대전광역시 유성구 대학로 99', 'house_type':'아파트', 'supply':5, 'deposit':None,
                     'rent':120000, 'winners_on':'2026-12-20'} and len(same['complexes']) == 2
    assert [l['label'] for l in same['links']] == ['LH 공식 공고', '마이홈 공고'] and same['links'][0]['url'] == same['url']
    assert [l['label'] for l in next(n for n in result if n['id'] == 'myhome:901')['links']] == ['마이홈 공고']
    separate = next(n for n in result if n['id'] == 'myhome:901')
    assert separate['url'].startswith('https://www.myhome.go.kr/') and separate['kind'] == '국민임대'
    # An identifier that does not match the official URL is never merged or linked.
    forged = build([('lh-notice', WHEN, {**lh, 'PAN_ID':'999'})])[0]
    assert forged['id'] == 'lh-notice:999' and forged['url'] is None
    # Bad dates are reported, not guessed.
    bad = build([('lh-notice', WHEN, {**lh, 'CLSG_DT':'2026.13.40'})])[0]
    assert bad['ends'] == [] and bad['date_problem']
    for url in ['http://www.myhome.go.kr/x', 'https://www.myhome.go.kr.evil.test/x', 'javascript:alert(1)', None]:
        assert myhome_link(url) is None


if __name__ == '__main__':
    main()
    print('housing list ok')
