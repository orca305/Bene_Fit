"""Bizinfo notices shaped for the business screen."""
import business_list as b

ROW = {'pblancId':'PBLN_1', 'pblancNm':'[경남] 청년창업 지원사업', 'jrsdInsttNm':'경상남도', 'excInsttNm':'기초자치단체',
       'bsnsSumryCn':'<p>청년 창업을&nbsp;지원합니다</p>', 'pldirSportRealmLclasCodeNm':'창업', 'trgetNm':'창업벤처',
       'reqstBeginEndDe':'2026-11-27 ~ 2026-12-22', 'creatPnttm':'2026-12-03 13:39:12', 'hashtags':'창업, 경영 ,경남',
       'pblancUrl':'https://www.bizinfo.go.kr/sii/siia/selectSIIA200Detail.do?pblancId=PBLN_1'}


def test():
    item = b.item(ROW)
    assert item['id'] == 'PBLN_1' and item['region'] == '경상남도' and item['field'] == '창업'
    assert item['kind'] == 'period' and item['start'] == '2026-11-27' and item['end'] == '2026-12-22'
    assert item['summary'] == '청년 창업을 지원합니다' and item['tags'] == ['창업', '경영', '경남']
    assert item['posted'] == '2026-12-03' and item['url'].startswith('https://www.bizinfo.go.kr/')
    # Only the portal's own https pages are linked.
    assert b.item({**ROW, 'pblancUrl':'https://evil.example/x'})['url'] is None
    assert b.item({**ROW, 'pblancUrl':'http://www.bizinfo.go.kr/x'})['url'] is None
    for text, kind in (('상시 접수', 'always'), ('예산 소진시까지', 'budget'), ('선착순 접수', 'budget'),
                       ('모집 완료', 'closed'), ('세부사업별 상이', 'varies'), ('', 'unknown'), ('언젠가', 'unknown')):
        assert b.item({**ROW, 'reqstBeginEndDe':text})['kind'] == kind, text
    # Provinces are named like the rest of the site; a ministry has no region.
    assert b.item({**ROW, 'jrsdInsttNm':'전라남도'})['region'] == '전남광주통합특별시'
    assert b.item({**ROW, 'jrsdInsttNm':'중소벤처기업부'})['region'] is None
    assert b.item({**ROW, 'pblancId':''}) is None and b.item({**ROW, 'pblancNm':' '}) is None
    print('business list: PASS')


test()
