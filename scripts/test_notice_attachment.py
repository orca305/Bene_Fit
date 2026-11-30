"""Attachment identity, exact evidence, section boundaries and date checks."""
import copy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import review_notice_attachment as module
from review_notice_attachment import verify,anchor_span


def main():
    html=b'<a href="javascript:fileDownLoad(\'123\');">notice.pdf</a>'
    pdf=b'%PDF-synthetic fixture'
    report={'candidate':{'id':'test'},'official_page':{'sha256':hashlib.sha256(html).hexdigest()}}
    spec={'notice_id':'test','file_id':'123','sha256':hashlib.sha256(pdf).hexdigest(),'page_count':1,'reference_date':'2026-11-18',
          'findings':[{'id':'reference_date','page':1,'anchors':['2026.11.18.'],'label':'Synthetic date','scope':'this_notice'},
                      {'id':'income','page':1,'section':'4-2. 청년 계층','anchors':['소득요건 배제'],'label':'Synthetic scope','scope':'youth'}]}
    page='2026.11.18.\n4-1. 대학생 계층\n소득요건 배제\n4-2. 청년 계층\n소득요건   배제\n4-3. 다른 계층\n소득요건 배제'
    result=verify(spec,report,html,pdf,[page]);assert result['approved'] is False and result['coverage']=='partial'
    evidence=result['findings'][1]['evidence'][0]
    assert evidence['quote']=='소득요건   배제' and page[evidence['start']:evidence['end']]==evidence['quote']
    for change in ['pdf','html','notice','date','anchor','section','file']:
        s=copy.deepcopy(spec);r=copy.deepcopy(report);h=html;p=pdf
        if change=='pdf':p+=b'changed'
        if change=='html':h+=b'changed'
        if change=='notice':r['candidate']['id']='other'
        if change=='date':s['reference_date']='2027-11-18'
        if change=='anchor':s['findings'][1]['anchors']=['not in source']
        if change=='section':s['findings'][1]['section']='4-4. absent'
        if change=='file':s['file_id']='999'
        try:verify(s,r,h,p,[page])
        except ValueError:pass
        else:raise AssertionError('Changed scope/source accepted: '+change)
    try:anchor_span(page,'소득요건 배제')
    except ValueError:pass
    else:raise AssertionError('An ambiguous cross-section anchor was accepted')
    with TemporaryDirectory() as directory:
        root=Path(directory);folder=root/'data/review/attachments';folder.mkdir(parents=True)
        spec_path=root/'spec.json';spec_path.write_text(json.dumps(spec),encoding='utf-8')
        html_path=root/'data/review/source.html';html_path.write_bytes(html)
        pdf_path=folder/(spec['sha256']+'.pdf');pdf_path.write_bytes(pdf)
        pages_path=pdf_path.with_suffix('.pages.json');pages_path.write_text(json.dumps([page],ensure_ascii=False),encoding='utf-8')
        report['local_html']=str(html_path);report['attachment_review']=result
        with patch.object(module,'ROOT',root),patch.object(module,'SPEC',spec_path):
            assert module.current_annotation(report)
            pdf_path.write_bytes(pdf+b'changed');assert module.current_annotation(report) is None
            pdf_path.write_bytes(pdf)
            pages_path.write_text('[]',encoding='utf-8');assert module.current_annotation(report) is None
            pages_path.write_text(json.dumps([page],ensure_ascii=False),encoding='utf-8')
            report['attachment_review']['findings'][0]['evidence'][0]['quote']='fabricated'
            assert module.current_annotation(report) is None
    print('PDF hash, linked attachment, exact spans, section isolation and reference-date evidence: PASS')


if __name__=='__main__':main()
