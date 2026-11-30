"""Current public rules and evidence. Never reads or accepts personal answers."""
from pg_catalog import records


def packet(db, identifier):
    record=next(records(db,identifier),None)
    if not record:
        return None
    version=db.execute("SELECT id FROM bene_fit.current_benefit_ver WHERE meta_json->>'id'=%s",(identifier,)).fetchone()[0]
    rules=[]
    for rid,status,coverage,start,end,basis,reviewer,reviewed,note,active in db.execute('''
        SELECT r.id,r.stat_cd,r.coverage_cd,r.eff_start_dt,r.eff_end_dt,r.ref_basis,r.rvwr_id,r.review_dttm,r.rvw_note,
            EXISTS(SELECT 1 FROM bene_fit.active_rule_set a WHERE a.id=r.id)
        FROM bene_fit.rule_set r WHERE r.benefit_ver_id=%s AND NOT r.del_yn ORDER BY r.var_key,r.rev_no''',(version,)).fetchall():
        evidence_by_node={};questions_by_node={}
        for nid,chunk,quote,lo,hi,text,owner in db.execute('''
            SELECT e.rule_node_id,e.chunk_id,e.quote_cont,e.start_pos,e.end_pos,c.chunk_cont,d.benefit_ver_id
            FROM bene_fit.rule_evidence e JOIN bene_fit.current_doc_chunk c ON c.id=e.chunk_id
            JOIN bene_fit.doc d ON d.id=c.doc_id
            WHERE e.rule_set_id=%s AND NOT e.del_yn ORDER BY e.chunk_id,e.start_pos''',(rid,)).fetchall():
            evidence_by_node.setdefault(nid,[]).append({'chunk_id':chunk,'quote':quote,'valid':owner==version and
                0<=lo<hi<=len(text) and text[lo:hi]==quote})
        for nid,qid,text,help_text,options,typ,unit,comparable in db.execute('''
            SELECT l.rule_node_id,q.id,q.qstn_txt,q.help_cont,q.opt_json,f.value_type_cd,f.unit_cd,f.compare_yn
            FROM bene_fit.rule_question l JOIN bene_fit.question q ON q.id=l.question_id
            JOIN bene_fit.fact_def f ON f.cd=l.fact_cd JOIN bene_fit.rule_node n ON n.id=l.rule_node_id
            WHERE l.rule_set_id=%s AND NOT l.del_yn AND NOT q.del_yn AND NOT f.del_yn
            AND l.fact_cd=n.fact_cd AND l.subj_role_cd=n.subj_role_cd ORDER BY q.id''',(rid,)).fetchall():
            questions_by_node.setdefault(nid,[]).append({'id':qid,'text':text,'help':help_text,'options':options,
                                                       'type':typ,'unit':unit,'comparable':comparable})
        nodes=[]
        for nid,parent,kind,fact,subject,operator,value in db.execute('''
            SELECT id,prnt_id,type_cd,fact_cd,subj_role_cd,op_cd,cmp_val_json
            FROM bene_fit.rule_node WHERE rule_set_id=%s AND NOT del_yn ORDER BY sort_seq,id''',(rid,)).fetchall():
            nodes.append({'id':str(nid),'parent':str(parent) if parent else None,'type':kind,
                          'fact':fact,'subject':subject,'operator':operator,'value':value,
                          'evidence':evidence_by_node.get(nid,[]),'questions':questions_by_node.get(nid,[])})
        blockers=[]
        if status!='approved':blockers.append('규칙 미승인')
        if status=='approved' and not active:blockers.append('현재 사용 가능한 버전·질문·근거가 아님')
        if coverage!='complete':blockers.append('일부 조건만 포함')
        if not start or not basis:blockers.append('적용일·판정 기준일 미확정')
        if not reviewer or not reviewed:blockers.append('검토 이력 미기록')
        if any(n['type']=='unresolved' for n in nodes):blockers.append('조건 분기·예외 미확정')
        if any(n['type']=='condition' and not n['questions'] for n in nodes):blockers.append('사실·질문 미연결')
        if any(not n['evidence'] or not all(e['valid'] for e in n['evidence']) for n in nodes):blockers.append('현재 원문의 근거 부족')
        rules.append({'id':str(rid),'status':status,'coverage':coverage,'current':active,
            'effective_start':str(start) if start else None,'effective_end':str(end) if end else None,
            'reference_basis':basis,'reviewer':reviewer,'reviewed_at':str(reviewed) if reviewed else None,
            'review_note':note,'nodes':nodes,'blockers':blockers})
    from housing_notices import for_program
    return {'record_id':identifier,'version_id':str(version),'rules':rules,'housing_notices':for_program(db,identifier),
            'notice':'검토된 범위의 조건만 확인합니다. 부분 조건 결과는 전체 신청 자격이 아닙니다.'}
