"""Export a read-only current-version rule review packet. Does not approve rules."""
import argparse
import json
from pathlib import Path
import sys
from pg_db import ROOT,connect
from pg_catalog import records
from rule_packet import packet


def export(identifier):
    with connect() as db:
        record=next(records(db,identifier),None)
        if not record:
            raise ValueError('Current public record not found')
        rules=db.execute('''SELECT r.id,r.stat_cd,r.coverage_cd,r.eff_start_dt,r.eff_end_dt,
            r.rvwr_id,r.review_dttm FROM bene_fit.rule_set r
            JOIN bene_fit.current_benefit_ver v ON v.id=r.benefit_ver_id
            WHERE v.meta_json->>'id'=%s AND NOT r.del_yn ORDER BY r.id''',(identifier,)).fetchall()
        packets=[]
        for rid,status,coverage,start,end,reviewer,reviewed in rules:
            nodes=db.execute('''SELECT n.id,n.type_cd,n.subj_role_cd,n.fact_cd,n.op_cd,
                n.cmp_val_json,n.draft_json,
                (SELECT count(*) FROM bene_fit.rule_evidence e JOIN bene_fit.current_doc_chunk c ON c.id=e.chunk_id
                 WHERE e.rule_node_id=n.id AND NOT e.del_yn) FROM bene_fit.rule_node n
                WHERE n.rule_set_id=%s AND NOT n.del_yn ORDER BY n.sort_seq,n.id''',(rid,)).fetchall()
            blockers=[]
            if status!='approved':blockers.append('미승인: 근거 검토 후 승인이 필요함')
            if coverage!='complete':blockers.append('전체 조건·예외를 포괄하지 않는 부분 규칙')
            if not start:blockers.append('적용 시작일 미확정')
            if not reviewer or not reviewed:blockers.append('검토자·검토시각 미기록')
            if any(n[1]=='unresolved' for n in nodes):blockers.append('AND/OR/예외 관계 미확정')
            if any(n[1]=='condition' and (not n[2] or n[2]=='unresolved' or not n[3] or not n[4]) for n in nodes):
                blockers.append('조건의 대상·사실 코드·비교 연산 미확정')
            if any(n[7]==0 for n in nodes):blockers.append('조건/논리 노드의 근거 연결 검토 필요')
            packets.append({'rule_set_id':str(rid),'status':status,'coverage':coverage,
                'effective_start':start,'effective_end':end,'blockers':blockers,
                'node_count':len(nodes),'draft_examples':[
                    {'node_id':str(n[0]),'type':n[1],'subject':n[2],'fact':n[3],'operator':n[4],
                     'candidate':n[6],'current_evidence_count':n[7]} for n in nodes[:12]]})
        return {'record':record,'rules':packets,'typed_rules':packet(db,identifier),'eligibility_verified':False,
                'notice':'검토 자료이며 자격 판정·규칙 승인 결과가 아닙니다.'}


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('record_id')
    parser.add_argument('--output',type=Path,default=ROOT/'data/review/rule-review.json')
    args=parser.parse_args()
    packet=export(args.record_id)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(packet,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
    print(json.dumps({'record_id':args.record_id,'rule_sets':len(packet['rules']),
                      'blockers':[p['blockers'] for p in packet['rules']]},ensure_ascii=False))


if __name__=='__main__':
    main()
