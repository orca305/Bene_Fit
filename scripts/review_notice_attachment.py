"""Verify a specific LH attachment and export non-executable page-linked findings."""
import argparse
from datetime import datetime,timezone
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import urlsplit,parse_qs
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parents[1]
SPEC=ROOT/'config/notice_attachment_pilot.json'


class Attachments(HTMLParser):
    def __init__(self):super().__init__();self.current=None;self.names={}
    def handle_starttag(self,tag,attrs):
        if tag=='a':
            match=re.fullmatch(r"javascript:fileDownLoad\('(\d+)'\);?",dict(attrs).get('href',''))
            self.current=match[1] if match else None
    def handle_endtag(self,tag):
        if tag=='a':self.current=None
    def handle_data(self,data):
        if self.current:self.names[self.current]=self.names.get(self.current,'')+data


def anchor_span(text,anchor,start=0,end=None):
    pattern=r'\s+'.join(re.escape(s) for s in anchor.split())
    matches=list(re.finditer(pattern,text[start:end]))
    if len(matches)!=1:raise ValueError('Evidence anchor is missing or ambiguous')
    match=matches[0];lo=start+match.start();hi=start+match.end()
    return {'start':lo,'end':hi,'quote':text[lo:hi]}


def verify(spec,report,html,pdf,pages):
    if report['candidate']['id']!=spec['notice_id']:raise ValueError('Notice identity changed')
    if hashlib.sha256(html).hexdigest()!=report['official_page']['sha256']:raise ValueError('Source HTML changed')
    parser=Attachments();parser.feed(html.decode('utf-8'))
    filename=parser.names.get(spec['file_id'],'').strip()
    if not filename.lower().endswith('.pdf'):raise ValueError('Selected PDF is not linked from this notice')
    if not pdf.startswith(b'%PDF-') or hashlib.sha256(pdf).hexdigest()!=spec['sha256']:
        raise ValueError('Attachment content changed; review a new version')
    if not isinstance(pages,list) or len(pages)!=spec['page_count'] or not all(isinstance(p,str) for p in pages):raise ValueError('Extracted page count changed')
    findings=[]
    for finding in spec['findings']:
        text=pages[finding['page']-1];start=0;end=len(text)
        if finding.get('section'):
            heading=anchor_span(text,finding['section']);start=heading['end']
            next_heading=re.search(r'4-\d\.',text[start:])
            if next_heading:end=start+next_heading.start()
        evidence=[{'page':finding['page'],**anchor_span(text,a,start,end)} for a in finding['anchors']]
        findings.append({'id':finding['id'],'label':finding['label'],'scope':finding['scope'],'evidence':evidence})
    reference=datetime.strptime(spec['reference_date'],'%Y-%m-%d').strftime('%Y.%m.%d')
    reference_quotes=' '.join(e['quote'] for f in findings if f['id']=='reference_date' for e in f['evidence'])
    if reference not in reference_quotes:raise ValueError('Reference date is not supported by its evidence')
    return {'notice_id':spec['notice_id'],'file_id':spec['file_id'],'filename':filename,'pdf_sha256':spec['sha256'],
            'html_sha256':report['official_page']['sha256'],'page_count':len(pages),
            'extracted_text_sha256':hashlib.sha256(json.dumps(pages,ensure_ascii=False).encode()).hexdigest(),
            'observed_reference_date':spec['reference_date'],'findings':findings,
            'approved':False,'coverage':'partial','exported_at':datetime.now(timezone.utc).isoformat(),
            'notice':'첨부 원문의 일부 항목을 확인한 검토 자료입니다. 규칙 승인·신청 자격 판정이 아닙니다.'}


def current_annotation(report):
    annotation=report.get('attachment_review')
    if not isinstance(annotation,dict) or annotation.get('approved') is not False:return None
    try:
        spec=json.loads(SPEC.read_text(encoding='utf-8'))
        html_path=Path(report['local_html']).resolve()
        if not html_path.is_relative_to((ROOT/'data/review').resolve()):return None
        pdf_path=ROOT/'data/review/attachments'/(spec['sha256']+'.pdf')
        pages_bytes=pdf_path.with_suffix('.pages.json').read_bytes()
        if hashlib.sha256(pages_bytes).hexdigest()!=annotation['extracted_text_sha256']:return None
        checked=verify(spec,report,html_path.read_bytes(),pdf_path.read_bytes(),json.loads(pages_bytes))
        if any(annotation.get(k)!=checked[k] for k in ('notice_id','file_id','filename','pdf_sha256','html_sha256','page_count','observed_reference_date','findings','coverage','approved','extracted_text_sha256')):return None
        return {k:annotation[k] for k in ('filename','file_id','pdf_sha256','page_count','observed_reference_date','findings','coverage','approved','notice')}
    except (OSError,ValueError,KeyError,TypeError,IndexError):return None


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    spec=json.loads(SPEC.read_text(encoding='utf-8'));report=json.loads(args.report.read_text(encoding='utf-8'))
    html=Path(report['local_html']).read_bytes()
    links=Attachments();links.feed(html.decode('utf-8'))
    if not links.names.get(spec['file_id'],'').lower().endswith('.pdf'):raise ValueError('PDF not linked in source page')
    pdf_path=ROOT/'data/review/attachments'/(spec['sha256']+'.pdf')
    if not pdf_path.exists():
        url='https://apply.lh.or.kr/lhapply/lhFile.do?fileid='+spec['file_id']
        with urlopen(url,timeout=45) as response:
            final=urlsplit(response.url)
            if final.scheme!='https' or final.netloc!='apply.lh.or.kr' or final.path!='/lhapply/lhFile.do' or parse_qs(final.query).get('fileid')!=[spec['file_id']]:
                raise ValueError('Unexpected attachment redirect')
            body=response.read(20_000_001)
        if len(body)>20_000_000 or hashlib.sha256(body).hexdigest()!=spec['sha256']:raise ValueError('Attachment hash/size mismatch')
        pdf_path.parent.mkdir(parents=True,exist_ok=True);pdf_path.write_bytes(body)
    from pypdf import PdfReader
    import pypdf
    pdf=pdf_path.read_bytes()
    if hashlib.sha256(pdf).hexdigest()!=spec['sha256']:raise ValueError('Cached PDF changed')
    pages=[p.extract_text(extraction_mode='layout') for p in PdfReader(pdf_path).pages]
    annotation=verify(spec,report,html,pdf,pages)
    annotation['extractor']='pypdf '+pypdf.__version__+' layout'
    pdf_path.with_suffix('.pages.json').write_text(json.dumps(pages,ensure_ascii=False),encoding='utf-8')
    report['attachment_review']=annotation
    temporary=args.report.with_suffix('.tmp');temporary.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');temporary.replace(args.report)
    print(json.dumps({'reference_date':annotation['observed_reference_date'],'findings':len(annotation['findings']),'approved':False}))
