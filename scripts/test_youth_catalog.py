"""Youth Center policies become catalog records: region, age window, marriage, dates."""
import youth_catalog as y

BASE = {'plcyNo':'P1', 'plcyNm':'청년 월세 지원', 'plcyExplnCn':'월세를 지원', 'plcySprtCn':'월 20만원', 'lclsfNm':'주거',
        'mclsfNm':'전월세 및 주거급여 지원', 'aplyPrdSeCd':'0057001', 'aplyYmd':'20260701 ~ 20261231',
        'sprtTrgtAgeLmtYn':'Y', 'sprtTrgtMinAge':'19', 'sprtTrgtMaxAge':'34', 'mrgSttsCd':'0055002',
        'earnCndSeCd':'0043002', 'earnMinAmt':'0', 'earnMaxAmt':'5000', 'zipCd':'30110,30140',
        'sprvsnInstCdNm':'대전광역시 동구', 'operInstCdNm':'대전광역시 동구 청년과', 'refUrlAddr1':'https://example.test/a'}


def test():
    record = y.record(BASE)
    assert record['id'] == 'youth-center:P1' and record['review_group'] == 'regional_source'
    fields = record['fields']
    assert fields['region'] == '대전광역시' and fields['agency'] == '대전광역시 동구'
    assert fields['deadline'] == '2026.07.01 ~ 2026.12.31' and fields['category'] == '주거'
    assert record['age_window'] == [19, 34] and record['marriage'] == 'single'
    assert '만 19세 ~ 34세' in fields['target'] and fields['criteria'] == '연소득 0만원 ~ 5000만원'
    # Age counts only when the source says it is limited.
    assert 'age_window' not in y.record({**BASE, 'sprtTrgtAgeLmtYn':'N'})
    assert 'age_window' not in y.record({**BASE, 'sprtTrgtMinAge':'0', 'sprtTrgtMaxAge':'0'})
    assert 'age_window' not in y.record({**BASE, 'sprtTrgtMinAge':'40', 'sprtTrgtMaxAge':'20'})
    # Several provinces or none: a nationwide policy.
    nationwide = y.record({**BASE, 'zipCd':'11110,26110', 'sprvsnInstCdNm':'고용노동부', 'operInstCdNm':'고용노동부'})
    assert nationwide['review_group'] == 'national_candidate' and 'region' not in nationwide['fields']
    assert nationwide['fields']['agency'] == '고용노동부'
    # No district codes: the organisation name decides. 전라남도 belongs to the merged province.
    named = y.record({**BASE, 'zipCd':'', 'sprvsnInstCdNm':'전라남도 광양시', 'operInstCdNm':'전라남도 광양시 미래산업국'})
    assert named['fields']['region'] == '전남광주통합특별시' and named['fields']['agency'] == '전남광주통합특별시 광양시'
    assert y.record({**BASE, 'aplyPrdSeCd':'0057002', 'aplyYmd':''})['fields']['deadline'] == '상시 신청'
    assert 'deadline' not in y.record({**BASE, 'aplyPrdSeCd':'0057003', 'aplyYmd':''})['fields']
    assert 'marriage' not in y.record({**BASE, 'mrgSttsCd':'0055003'})
    assert y.record({**BASE, 'jobCd':'0013001,0013003', 'schoolCd':'0049005'})['work_states'] == ['employed', 'seeking']
    assert y.record({**BASE, 'jobCd':'0013001,0013003', 'schoolCd':'0049005'})['school_states'] == ['enrolled']
    assert y.record({**BASE, 'schoolCd':'0049008'})['school_states'] == ['enrolled', 'graduated']
    # No limit, an unknown code, or nothing: no restriction is claimed.
    open_record = y.record({**BASE, 'jobCd':'0013010', 'schoolCd':'0049010,0049005'})
    assert 'work_states' not in open_record and 'school_states' not in open_record
    assert 'work_states' not in y.record({**BASE, 'jobCd':'0013003,9999999'})
    pieces = dict(y.embedding_inputs(y.record({**BASE, 'plcySprtCn':'월 20만원'})))
    assert set(pieces) == {'summary', 'benefit', 'target'} and pieces['summary'] == '청년 월세 지원' + chr(10) + '월세를 지원'
    assert len(dict(y.embedding_inputs(y.record({**BASE, 'plcyExplnCn':'가' * 5000})))['summary']) == 1200
    assert 'benefit' not in dict(y.embedding_inputs(y.record({**BASE, 'plcySprtCn':''})))
    assert y.record({**BASE, 'plcyNo':''}) is None
    print('youth catalog: PASS')


test()
