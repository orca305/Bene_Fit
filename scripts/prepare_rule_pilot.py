"""Connect one existing youth age draft to a typed question; never approve it."""
import argparse
import json
from pg_db import connect

FACT='age_at_notice_years'
QUESTION='applicant_age_at_notice_v1'
DESCRIPTION='신청자가 입주자 모집공고일에 도달한 만 나이. 현재 나이·가족 나이와 구분한다.'
HELP='해당 모집공고일 기준 신청자 본인의 만 나이를 입력합니다. 공고일을 모르거나 계산하지 못하면 건너뜁니다.'


def prepare(db, apply=False):
    rows=db.execute('''SELECT n.id,n.rule_set_id,n.fact_cd,n.subj_role_cd,n.op_cd,n.cmp_val_json
        FROM bene_fit.rule_node n JOIN bene_fit.rule_set r ON r.id=n.rule_set_id
        JOIN bene_fit.current_benefit_ver v ON v.id=r.benefit_ver_id
        WHERE v.meta_json->>'id'='gov24:999000000026' AND r.stat_cd='draft'
        AND NOT r.del_yn AND NOT n.del_yn AND n.draft_json->>'kind'='numeric_text_candidate'
        AND n.draft_json->>'excerpt'='39세 이하'
        AND substring(v.fld_json->>'criteria'
            FROM (n.draft_json#>>'{locator,start}')::integer+1
            FOR (n.draft_json#>>'{locator,end}')::integer-(n.draft_json#>>'{locator,start}')::integer)='39세 이하'
        AND v.fld_json->>'criteria' LIKE '%%청년%%19~39세 이하%%' ''').fetchall()
    if len(rows)!=1:raise ValueError('Expected exactly one unchanged current youth age draft')
    node,rule,fact,subject,op,value=rows[0]
    if (fact,subject,op,value) not in [(None,'unresolved',None,None),(FACT,'applicant','lte',39)]:
        raise ValueError('Existing typed interpretation differs; preserve it for review')
    if apply:
        db.execute('''INSERT INTO bene_fit.fact_def(cd,value_type_cd,unit_cd,descr,compare_yn)
            VALUES (%s,'number','years',%s,true) ON CONFLICT DO NOTHING''',(FACT,DESCRIPTION))
        actual=db.execute('SELECT value_type_cd,unit_cd,descr,compare_yn,del_yn FROM bene_fit.fact_def WHERE cd=%s',(FACT,)).fetchone()
        if actual!=('number','years',DESCRIPTION,True,False):raise ValueError('Fact definition conflict')
        db.execute('''INSERT INTO bene_fit.question(id,rev_no,fact_cd,subj_role_cd,qstn_txt,help_cont)
            VALUES (%s,1,%s,'applicant','모집공고일 기준 신청자 본인의 만 나이는?',%s)
            ON CONFLICT DO NOTHING''',(QUESTION,FACT,HELP))
        actual=db.execute('SELECT fact_cd,subj_role_cd,help_cont,del_yn,rev_no,qstn_txt,opt_json,optional_yn FROM bene_fit.question WHERE id=%s',(QUESTION,)).fetchone()
        if actual!=(FACT,'applicant',HELP,False,1,'모집공고일 기준 신청자 본인의 만 나이는?',[],True):raise ValueError('Question definition conflict')
        db.execute("UPDATE bene_fit.rule_node SET fact_cd=%s,subj_role_cd='applicant',op_cd='lte',cmp_val_json='39' WHERE id=%s",(FACT,node))
        db.execute('''INSERT INTO bene_fit.rule_question(rule_node_id,rule_set_id,question_id,fact_cd,subj_role_cd)
            VALUES (%s,%s,%s,%s,'applicant') ON CONFLICT DO NOTHING''',(node,rule,QUESTION,FACT))
        if db.execute('SELECT del_yn FROM bene_fit.rule_question WHERE rule_node_id=%s AND question_id=%s',(node,QUESTION)).fetchone()!=(False,):
            raise ValueError('A deleted question link needs explicit review')
    return {'node_id':str(node),'fact':FACT,'question':QUESTION,'apply':apply,
            'status':'draft','notice':'나이 상한 한 조건의 연결이며 하한·분기·기준일·자격 판정은 미확정입니다.'}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    with connect() as db,db.transaction():
        db.execute('SELECT pg_advisory_xact_lock(661127,1)')
        db.execute('LOCK TABLE bene_fit.rule_set IN SHARE ROW EXCLUSIVE MODE')
        report=prepare(db,args.apply)
        if args.apply:
            from migrate_postgres import verify
            report['verification']=verify(db)['status']
        print(json.dumps(report,ensure_ascii=True))
