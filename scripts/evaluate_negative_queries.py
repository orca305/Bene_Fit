"""Measure what the running local site returns for unrelated, near-domain and vague questions.

Read-only: calls /api/semantic and the quotation summary of a loopback server. Synthetic
questions only. Raw results stay in the Git-excluded data/knowledge directory.
"""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
import time
from urllib.error import HTTPError,URLError
from urllib.parse import urlencode
from urllib.request import Request,urlopen

ROOT=Path(__file__).resolve().parents[1]
GROUPS=('relevant','unrelated','near','vague')
TOP=3


def call(base,path,payload=None):
    data=None if payload is None else json.dumps(payload).encode('utf-8')
    request=Request(base+path,data=data,headers={'Content-Type':'application/json'} if data else {})
    try:
        with urlopen(request,timeout=90) as response:return response.status,json.load(response)
    except HTTPError as error:return error.code,None


def run_case(base,case):
    started=time.time()
    status,body=call(base,'/api/semantic?'+urlencode({'q':case['query']}))
    if status!=200:raise RuntimeError(f"{case['id']}: search returned {status}")
    results=body['results'];summaries=[]
    for row in results[:TOP]:
        chunks=[e['chunk_id'] for e in row['evidences']][:4]
        code,summary=call(base,'/api/evidence-summary',{'id':row['record_id'],'chunk_ids':chunks,'q':case['query']})
        summaries.append({'record_id':row['record_id'],'status':summary['status'] if code==200 else f'error_{code}',
            'quotes':[q['quote'] for q in summary['quotes']] if code==200 else []})
    return {**case,'result_count':len(results),'cosines':[round(r['cosine'],4) for r in results],
            'record_ids':[r['record_id'] for r in results],'summaries':summaries,'seconds':round(time.time()-started,1)}


def separation(high,low):
    """Share of (high, low) pairs ranked correctly; 0.5 means the score carries no signal."""
    if not high or not low:return None
    return sum((a>b)+(a==b)/2 for a in high for b in low)/(len(high)*len(low))


def metrics(rows,names):
    report={'groups':{}}
    for group in GROUPS:
        items=[r for r in rows if r['group']==group]
        if not items:continue
        scores=[r['cosines'][0] for r in items if r['cosines']]
        entry={'cases':len(items),'returned_candidates':sum(r['result_count']>0 for r in items),
            'top1_cosine':{'min':min(scores),'median':round(median(scores),4),'max':max(scores)} if scores else None,
            'top1_quoted':sum(bool(r['summaries']) and r['summaries'][0]['status']=='quoted_sources' for r in items),
            'any_of_top3_quoted':sum(any(s['status']=='quoted_sources' for s in r['summaries']) for r in items),
            'summary_errors':sum(s['status'].startswith('error') for r in items for s in r['summaries']),
            'summaries':sum(len(r['summaries']) for r in items)}
        if group=='relevant':
            matched=lambda r,rid:any(word in names.get(rid,'') for word in r['names'])
            entry['topic_in_top5']=sum(any(matched(r,x) for x in r['record_ids'][:5]) for r in items)
            entry['topic_result_quoted_in_top3']=sum(any(s['status']=='quoted_sources' and matched(r,s['record_id'])
                for s in r['summaries']) for r in items)
        report['groups'][group]=entry
    top=lambda g:[r['cosines'][0] for r in rows if r['group']==g and r['cosines']]
    report['separation_from_relevant']={g:separation(top('relevant'),top(g)) for g in GROUPS[1:]}
    # Exploratory only: thresholds chosen on these cases are not validated.
    cuts=sorted({r['cosines'][0] for r in rows if r['cosines']})
    report['cutoffs']=[{'cutoff':c,**{g:sum(x<c for x in top(g)) for g in GROUPS}} for c in cuts]
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',default='http://127.0.0.1:8765')
    parser.add_argument('--cases',type=Path,default=ROOT/'eval/search_negative_cases.json')
    parser.add_argument('--output',type=Path,default=ROOT/'data/knowledge/negative-query-evaluation.json')
    args=parser.parse_args()
    if args.base.split('//')[-1].split(':')[0] not in ('127.0.0.1','localhost'):
        parser.error('Only a loopback server is measured')
    # Git may check the questions out with CRLF; hash the content, not the line endings.
    raw=args.cases.read_bytes().replace(b'\r\n',b'\n');cases=json.loads(raw);digest=hashlib.sha256(raw).hexdigest()
    report={'cases_sha256':digest,'rows':[]}
    if args.output.exists():
        report=json.loads(args.output.read_text(encoding='utf-8'))
        if report['cases_sha256']!=digest:parser.error('Questions changed; choose another --output')
    done={r['id'] for r in report['rows']}
    for case in cases:
        if case['id'] in done:continue
        report['rows'].append(run_case(args.base,case))
        args.output.parent.mkdir(parents=True,exist_ok=True)
        temporary=args.output.with_suffix('.tmp');temporary.write_text(json.dumps(report,ensure_ascii=False,indent=1),encoding='utf-8')
        temporary.replace(args.output)
        row=report['rows'][-1]
        print(case['id'],row['cosines'][0],[s['status'] for s in row['summaries']],row['seconds'],flush=True)
    from pg_db import connect
    with connect() as db:
        db.execute('SET default_transaction_read_only=on')
        names=dict(db.execute("SELECT meta_json->>'id',nm FROM bene_fit.current_benefit_ver").fetchall())
    report['metrics']=metrics(report['rows'],names)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=1),encoding='utf-8')
    print(json.dumps({k:v for k,v in report['metrics'].items() if k!='cutoffs'},ensure_ascii=False,indent=1))


if __name__=='__main__':main()
