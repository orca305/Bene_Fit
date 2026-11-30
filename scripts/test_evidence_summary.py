"""Grounding, private-field rejection, origin and request-size checks; no model call."""
import json
import threading
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request,urlopen
from evidence_summary import messages,validate_quotes,current_sources
from serve_catalog import Handler


def rejects(action):
    try:action()
    except ValueError:return
    raise AssertionError('Invalid model evidence accepted')


def main():
    source={'chunk_id':'a'*64,'field':'criteria','text':'이 문장은 검증된 원문 근거입니다.','locator':{'field':'criteria'}}
    prompt,snippets=messages('원문 근거를 찾아주세요',[source])
    assert len(json.dumps(prompt,ensure_ascii=False).encode('utf-8'))<=4500
    _,window=messages('예비신혼부부 조건',[source|{'text':'일반 안내 '*100+'(예비)신혼부부 혼인을 계획중인 사람 대상.'}])
    assert '혼인을 계획중' in window[0]['text']
    good={'quotes':[{'chunk_id':source['chunk_id'],'quote':'검증된 원문 근거입니다.'}]}
    assert validate_quotes(good,snippets,[source])[0]['locator']==source['locator']
    assert validate_quotes({'quotes':[]},snippets,[source])==[]
    for value in [{'quotes':[{'chunk_id':'b'*64,'quote':'검증된 원문 근거입니다.'}]},
                  {'quotes':[{'chunk_id':source['chunk_id'],'quote':'신청자의 자격이 확정되었습니다.'}]},
                  {'quotes':good['quotes']*2},{'quotes':[],'answer':'unsupported'}]:
        rejects(lambda:validate_quotes(value,snippets,[source]))
    rejects(lambda:current_sources('test',[{}]))
    rejects(lambda:current_sources('test',[source['chunk_id']]*2))
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    def post(value,content_type='application/json',origin=None):
        body=json.dumps(value).encode()
        headers={'Content-Type':content_type}
        if origin:headers['Origin']=origin
        request=Request(f'http://127.0.0.1:{server.server_port}/api/evidence-summary',data=body,headers=headers)
        try:response=urlopen(request,timeout=5)
        except HTTPError as error:response=error
        with response:return response.status,json.load(response)
    try:
        payload={'id':'gov24:test','chunk_ids':[source['chunk_id']],'purpose':'housing','intent':'repair'}
        with patch('evidence_summary.summarize',return_value={'quotes':[],'status':'insufficient_evidence'}) as model:
            assert post(payload)[0]==200
            assert model.call_args.args[-1]=='집수리 주택개량 주거환경 개선 지원'
            assert post(payload|{'q':'내일 날씨'})[0]==200
            assert model.call_args.args[-1]=='내일 날씨'
            count=model.call_count
            for extra in [{'age':30},{'region':'대전'},{'income':100},{'purpose':['housing']}]:
                assert post(payload|extra)[0]==400
            assert post(payload,origin='https://example.com')[0]==403
            assert post(payload,content_type='text/plain')[0]==415
            assert post(payload|{'q':'a'*5000})[0]==413
            assert model.call_count==count
        with patch('evidence_summary.summarize',side_effect=RuntimeError('not source text')):
            assert post(payload)[0]==503
    finally:
        server.shutdown();server.server_close();thread.join()
    print('Exact quote/citation guards, abstention, private fields, origin, size and model failure: PASS')


if __name__=='__main__':main()
