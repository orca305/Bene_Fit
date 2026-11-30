"""Dates, grouping, corrections and official HTML conflicts without live requests."""
from housing_notices import candidates,date_value,lh_identity,newer_notices
from review_notice_page import review

URL='https://apply.lh.or.kr/lhapply/apply/wt/wrtanc/selectWrtancInfo.do?panId=123&ccrCnntSysDsCd=03&uppAisTpCd=06&aisTpCd=10'


def main():
    lh={'AIS_TP_CD_NM':'행복주택','PAN_ID':'123','CCR_CNNT_SYS_DS_CD':'03','UPP_AIS_TP_CD':'06','AIS_TP_CD':'10',
        'DTL_URL':URL,'PAN_NM':'[정정] 행복주택 자격완화','PAN_DT':'20261118','PAN_NT_ST_DT':'2026.11.26','CLSG_DT':'2026.12.02'}
    home={'suplyTyNm':'행복주택','url':URL,'pblancNm':'행복주택','pblancId':'x','houseSn':1,
          'rcritPblancDe':'20261118','beginDe':'20261130','endDe':'20261202','brtcNm':'경기도'}
    fixtures=[('lh-notice','snapshot1','checked',[lh]),('myhome','snapshot2','checked',[home,{**home,'houseSn':2}])]
    result=candidates(fixtures);assert len(result)==1
    item=result[0];assert item['unit_count']==2 and item['correction'] and item['relaxed_conditions']
    assert item['dates']['published_date']=='2026-11-18' and item['dates']['listed_date']=='2026-11-26'
    assert item['dates']['application_start']=='2026-11-30' and item['eligibility_reference_date'] is None
    assert not item['verified'] and not item['date_conflicts']
    assert all(o['snapshot_id'] and o['field'] for o in item['observations'])
    for raw in ['20260230','2026.2.3','2026111',None,20261130]:assert date_value(raw) is None
    for url in [URL.replace('apply.lh.or.kr','apply.lh.or.kr.evil.test'),URL+'&panId=456',URL.replace('https:','http:'),'javascript:bad']:
        assert lh_identity(url) is None
    changed=candidates(fixtures+[('myhome','s3','checked',[{**home,'endDe':'20261203'}])])[0]
    assert changed['dates']['application_end'] is None and 'application_end' in changed['date_conflicts']
    same_title=candidates([('lh-notice','s1','checked',[lh,{**lh,'PAN_ID':'456','DTL_URL':URL.replace('panId=123','panId=456')}])])
    assert len(same_title)==2
    wrong=candidates([('lh-notice','s1','checked',[{**lh,'PAN_ID':'456'}]),('myhome','s2','checked',[home])])
    assert len(wrong)==2 and any(x['source_url'] is None for x in wrong)
    def linked(pid,pan,before=None):
        return {**home,'pblancId':pid,'beforePblancId':before,'url':URL.replace('panId=123',f'panId={pan}')}
    def newer(*rows):return newer_notices([('myhome','s','checked',list(rows))])
    def key(pan):return f'lh:{pan}:03:06:10'
    chain=[linked('1','101'),linked('2','102','1'),linked('3','103','2')]
    assert newer(*chain)=={key(101):key(103),key(102):key(103)}
    assert newer(linked('2','102','1'))=={}, 'an uncollected predecessor is not invented'
    assert newer(linked('1','101'),linked('2','101','1'))=={}, 'same official notice is not superseded'
    assert newer(linked('1','101'),linked('2','102','1'),linked('3','103','1'))=={key(101):None}
    assert newer(linked('1','101','2'),linked('2','102','1'))=={key(101):None,key(102):None}
    assert newer(linked('1','101'),linked('1','109'),linked('2','102','1'))=={}, 'ambiguous predecessor'
    assert newer_notices([('lh-notice','s','checked',[lh])])=={}
    html='<script>접수기간 : 2000.01.01 ~ 2000.01.02</script><p>접수기간 : 2026.11.30 ~ 2026.12.02</p><p>접수시간은 2026년 08월 18일 10:00 ~ 2026년 08월 19일 17:00</p>'
    packet=review(item,html.encode(),URL)
    assert packet['page_date_conflict'] and len(packet['official_page']['application_period_observations'])==2
    assert not packet['approved'] and packet['eligibility_reference_date'] is None
    assert review(item,b'<p>No dates</p>',URL)['blockers'][-1]=='공식 페이지에서 접수 일정 확인 불가'
    print('Notice identities, exact dates, unit grouping, corrections, provenance and page conflicts: PASS')


if __name__=='__main__':main()
