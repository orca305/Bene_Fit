"""Check partial hits and rank metrics without loading any model or GPU."""
import json
import tempfile
from pathlib import Path
import numpy as np
import benchmark_embedding as metrics


def main():
    docs = [{'id':str(i), 'record_id':f'record-{i}'} for i in range(3)]
    cases = [{'id':'q1','query':'synthetic one','record_id':'record-0','relevant_chunk_ids':['0']},
             {'id':'q2','query':'synthetic two','record_id':'record-1','relevant_chunk_ids':['1']}]
    original = metrics.OUT
    try:
        with tempfile.TemporaryDirectory() as folder:
            metrics.OUT = Path(folder)
            (metrics.OUT/'evaluation.json').write_text(json.dumps({'queries':cases}), encoding='utf-8')
            result = metrics.measure(np.eye(3), np.array([[1.,0.,0.],[1.,.5,0.]]), docs, np, None)
            assert result['evidence_hit_at_1']==.5
            assert result['evidence_hit_at_5']==1
            assert result['mrr']==.75
            assert [x['first_evidence_rank'] for x in result['per_query']]==[1,2]
    finally:
        metrics.OUT = original
    print('GPU pilot retrieval metric checks: PASS (no CUDA/model loaded)')


if __name__=='__main__':
    main()
