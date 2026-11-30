"""Group counts, topic matching and score separation without a server or database."""
from evaluate_negative_queries import metrics,separation


def row(group,score,statuses,ids=('a',),names=None):
    return {'id':group,'group':group,'result_count':len(ids),'cosines':[score],'record_ids':list(ids),'names':names or [],
            'summaries':[{'record_id':rid,'status':status,'quotes':[]} for rid,status in zip(ids,statuses)]}


def main():
    assert separation([2,3],[0,1])==1 and separation([1],[1])==0.5 and separation([0],[1])==0 and separation([],[1]) is None
    rows=[row('relevant',0.6,['insufficient_evidence','quoted_sources'],('a','b'),['치매']),
          row('unrelated',0.3,['error_503'])]
    result=metrics(rows,{'a':'다른 제도','b':'치매 지원'})
    relevant=result['groups']['relevant'];unrelated=result['groups']['unrelated']
    assert (relevant['top1_quoted'],relevant['any_of_top3_quoted'],relevant['topic_in_top5'],relevant['topic_result_quoted_in_top3'])==(0,1,1,1)
    assert (unrelated['any_of_top3_quoted'],unrelated['summary_errors'],unrelated['returned_candidates'])==(0,1,1)
    assert result['separation_from_relevant']['unrelated']==1 and result['separation_from_relevant']['vague'] is None
    assert result['cutoffs'][1]=={'cutoff':0.6,'relevant':0,'unrelated':1,'near':0,'vague':0}
    assert metrics([row('relevant',0.6,['quoted_sources'],('a',),['치매'])],{'a':'다른 제도'})['groups']['relevant']['topic_result_quoted_in_top3']==0
    print('Negative query grouping, topic match, errors and score separation: PASS')


if __name__=='__main__':main()
