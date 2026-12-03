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
    # Applyhome sale notices: own identity, supply region spelled out, every date field read, only its own host linked.
    sale = {'SALE_KIND':'apt', 'HOUSE_MANAGE_NO':'2026000618', 'PBLANC_NO':'2026000618', 'HOUSE_NM':'가나 아파트',
            'HOUSE_SECD_NM':'APT', 'BSNS_MBY_NM':'다라건설', 'SUBSCRPT_AREA_CODE_NM':'경기', 'HSSPLY_ADRES':'경기도 의왕시 삼동 244-1 일원',
            'RCRIT_PBLANC_DE':'2026-12-02', 'SPSPLY_RCEPT_BGNDE':'2026-12-14', 'SPSPLY_RCEPT_ENDDE':'2026-12-15', 'RCEPT_BGNDE':'2026-12-16',
            'RCEPT_ENDDE':'2026-12-17', 'GNRL_RNK2_ETC_GG_ENDDE':'2026-12-19', 'PRZWNER_PRESNATN_DE':'2026-12-23', 'TOT_SUPLY_HSHLDCO':390,
            'PBLANC_URL':'https://www.applyhome.co.kr/ai/aia/selectAPTLttotPblancDetail.do?houseManageNo=2026000618&pblancNo=2026000618'}
    result = build([('applyhome', WHEN, sale), ('applyhome', WHEN, {**sale, 'SALE_KIND':'remndr', 'PBLANC_URL':'http://evil.test/x'})])
    first = next(n for n in result if n['id'] == 'applyhome:apt:2026000618:2026000618')
    assert first['regions'] == ['경기도'] and first['starts'][0] == '2026-12-14' and first['ends'][-1] == '2026-12-19' and first['published'] == '2026-12-02'
    assert first['links'] == [{'label':'청약홈 공고', 'url':sale['PBLANC_URL']}] and first['sources'] == ['청약홈']
    assert first['complexes'][0]['supply'] == 390 and first['complexes'][0]['winners_on'] == '2026-12-23' and len(result) == 2
    assert next(n for n in result if n['id'].startswith('applyhome:remndr'))['links'] == []
    # Incheon board posts: only recent recruitment posts with an Incheon address are kept; no dates are invented.
    import datetime as dt2
    day = dt2.date(2026, 12, 3)
    def post(title, written, link=None, se='임대'):
        link = link or 'https://www.ih.co.kr/main/bbs/bbsMsgDetail.do?msg_seq=' + str(abs(hash(title)))
        return ('incheon-ih', WHEN, {'sj':title, 'crtYmd':written, 'link':link, 'seNm':se, 'tyNm':'일반임대'})
    kept = build([post('2026년 천원주택 예비입주자 모집공고', '2026-11-20'), post('2026년 예비입주자 선정결과 안내', '2026-11-20'),
                  post('행복주택 예비자 동호수 추첨결과', '2026-11-25'), post('옛 입주자 모집 공고', '2026-09-01'),
                  post('외부 링크 모집공고', '2026-11-20', 'https://evil.test/x'), post('상가 입점자 모집 공고', '2026-12-01')], today=day)
    assert sorted(n['title'] for n in kept) == ['2026년 천원주택 예비입주자 모집공고', '상가 입점자 모집 공고'], kept
    one = next(n for n in kept if n['title'].startswith('2026년'))
    assert one['regions'] == ['인천광역시'] and one['starts'] == [] and one['ends'] == [] and one['published'] == '2026-11-20'
    assert one['links'][0]['label'] == '인천도시공사 공고' and one['sources'] == ['인천도시공사']
    for url in ['http://www.myhome.go.kr/x', 'https://www.myhome.go.kr.evil.test/x', 'javascript:alert(1)', None]:
        assert myhome_link(url) is None


if __name__ == '__main__':
    main()
    print('housing list ok')
