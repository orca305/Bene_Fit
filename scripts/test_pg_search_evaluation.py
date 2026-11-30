"""Metric and resume guards without a DB connection or model load."""
import json
from pathlib import Path
import tempfile
from evaluate_pg_search import annotate, checkpoint, score, summarize


def main():
    cases = annotate([['question','r1','target','anchor']],
                     [('c1','r1','target','source anchor'),('c2','r1','summary','source anchor')])
    assert cases[0]['gold_chunk_ids']==['c1']
    hits = [{'record_id':'r1','chunk_id':'c2'},{'record_id':'r1','chunk_id':'c1'}]
    measured = score(cases[0],hits)
    assert measured=={'program_rank':1,'evidence_rank':2,'bundle_rank':2,'result_count':2}
    metrics = summarize([measured,{'program_rank':None,'evidence_rank':None,'bundle_rank':None}])
    assert metrics['program_hit_at_1']==1 and metrics['evidence_hit_at_1']==0
    assert metrics['evidence_hit_at_5']==1 and metrics['evidence_mrr_at_20']==.25
    assert summarize([])['evidence_mrr_at_20'] is None
    bundled=score(cases[0],[{'record_id':'r1','chunk_id':'c2','evidences':[{'chunk_id':'c1'}]}])
    assert bundled['evidence_rank'] is None and bundled['bundle_rank']==1
    diagnostic=annotate([{'query':'unrelated','expectation':'unrelated'}],[])[0]
    diagnostic.update(score(diagnostic,hits))
    summary=summarize([diagnostic])
    assert summary['positive_cases']==0 and summary['unrelated_with_results']==1
    assert summary['program_mrr_at_20'] is None
    try:
        annotate([['question','r1','target','absent']],[])
    except ValueError:
        pass
    else:
        raise AssertionError('Missing source anchor accepted')
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)/'run.json'
        run = checkpoint({'corpus':'a'},cases,path)
        assert not run['complete'] and not run['per_query']
        run['per_query']=[{'id':'g01'}]
        path.write_text(json.dumps(run),encoding='utf-8')
        assert len(checkpoint({'corpus':'a'},cases,path)['per_query'])==1
        for metadata,rows in [({'corpus':'b'},[{'id':'g01'}]),({'corpus':'a'},[{'id':'wrong'}])]:
            run['per_query']=rows;path.write_text(json.dumps(run),encoding='utf-8')
            try:
                checkpoint(metadata,cases,path)
            except ValueError:
                pass
            else:
                raise AssertionError('Changed or corrupt checkpoint accepted')
    print('Evaluation gold anchors, separate ranks, missing hits, empty denominator and resume guards: PASS')


if __name__=='__main__':
    main()
