"""Export one notice/date review packet. Fetch only a validated official LH URL."""
import argparse
from datetime import date,datetime,timezone
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.request import urlopen
from pg_db import connect
from housing_notices import PILOT,for_program,lh_identity,review_path


class Text(HTMLParser):
    def __init__(self):super().__init__();self.parts=[];self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style'):self.skip+=1
    def handle_endtag(self,tag):
        if tag in ('script','style') and self.skip:self.skip-=1
    def handle_data(self,data):
        if not self.skip:self.parts.append(data)


def inspect(html):
    parser=Text();parser.feed(html);text=' '.join(' '.join(parser.parts).split())
    token=r'\d{4}\s*(?:[.\-]|년)\s*\d{1,2}\s*(?:[.\-]|월)\s*\d{1,2}(?:일)?'
    pattern=rf'(접수기간|접수시간은)\s*[:：]?\s*({token}).{{0,30}}?~\s*({token})'
    periods=[]
    for match in re.finditer(pattern,text):
        def iso(value):
            try:return date(*map(int,re.findall(r'\d+',value))).isoformat()
            except ValueError:return None
        periods.append({'label':match[1],'start':iso(match[2]),'end':iso(match[3]),'excerpt':match[0]})
    return periods


def review(candidate,body,url):
    if lh_identity(url)!=lh_identity(candidate['source_url']) or not lh_identity(url):
        raise ValueError('Official notice identity mismatch')
    periods=inspect(body.decode('utf-8'))
    windows={(p['start'],p['end']) for p in periods}
    invalid=any(not a or not b or a>b for a,b in windows)
    conflict=len(windows)>1 or invalid
    expected=(candidate['dates']['application_start'],candidate['dates']['application_end'])
    if all(expected) and any(w!=expected for w in windows):conflict=True
    return {'candidate':candidate,'official_page':{'url':url,'sha256':hashlib.sha256(body).hexdigest(),
            'bytes':len(body),'application_period_observations':periods},
            'page_date_conflict':conflict,'eligibility_reference_date':None,'approved':False,
            'blockers':candidate['blockers']+(['공식 페이지 내 접수 일정 충돌·첨부 확인 필요'] if conflict else [])+
            ([] if periods else ['공식 페이지에서 접수 일정 확인 불가']),
            'notice':'공고 검토 자료입니다. 공고일·접수일은 자격 판단 기준일로 자동 사용하지 않습니다.'}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('notice_id')
    parser.add_argument('--html',type=Path,help='Inspect an already fetched public HTML file instead of requesting it again')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    with connect() as db:
        item=next((x for x in for_program(db,PILOT)['candidates'] if x['id']==args.notice_id),None)
    if not item or not lh_identity(item['source_url']):parser.error('Validated current snapshot candidate not found')
    # A previous review is diagnostic output, never part of the immutable input.
    if item.pop('page_review',None) and '공식 페이지 내 접수 일정 충돌·첨부 확인 필요' in item['blockers']:
        item['blockers'].remove('공식 페이지 내 접수 일정 충돌·첨부 확인 필요')
    if args.output is None:args.output=review_path(item['id'])
    if args.html:body=args.html.read_bytes();url=item['source_url']
    else:
        with urlopen(item['source_url'],timeout=30) as response:
            url=response.url
            if lh_identity(url)!=lh_identity(item['source_url']):raise ValueError('Unexpected official redirect')
            body=response.read(3_000_001)
    if len(body)>3_000_000:raise ValueError('Notice page exceeds review size limit')
    report=review(item,body,url)
    report['exported_at']=datetime.now(timezone.utc).isoformat()
    args.output.parent.mkdir(parents=True,exist_ok=True)
    source_path=args.html or args.output.parent/'sources'/(report['official_page']['sha256']+'.html')
    if not args.html:
        source_path.parent.mkdir(parents=True,exist_ok=True)
        source_path.write_bytes(body)
    report['local_html']=str(source_path)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'id':item['id'],'page_date_conflict':report['page_date_conflict'],
                      'observed_periods':len(report['official_page']['application_period_observations']),
                      'approved':False}))
