"""Youth path draft: structure, definition consistency and exact attachment evidence. Read-only."""
import hashlib
import json
from review_notice_attachment import ROOT,anchor_span
from prepare_rule_pilot import FACT,QUESTION,DESCRIPTION,HELP
import re

DRAFT=ROOT/'config/youth_path_draft.json'


def structure(draft):
    assert draft['status']=='draft' and draft['coverage']=='partial' and draft['approved'] is False
    facts={f['cd']:f for f in draft['facts']};questions={q['id']:q for q in draft['questions']}
    nodes={n['id']:n for n in draft['nodes']}
    assert (len(facts),len(questions),len(nodes))==(len(draft['facts']),len(draft['questions']),len(draft['nodes']))
    assert [n['id'] for n in draft['nodes'] if n['parent'] is None]==['root']
    for node in nodes.values():
        seen=set();current=node
        while current['parent'] is not None:
            assert current['id'] not in seen,'cycle';seen.add(current['id']);current=nodes[current['parent']]
        children=[n for n in nodes.values() if n['parent']==node['id']]
        assert bool(children)==(node['type'] in ('all','any','not')),node['id']
        assert node['evidence'],node['id']
        if node['type']!='condition':
            assert not any(k in node for k in ('fact','subject','operator','value','question_ids')),node['id'];continue
        fact=facts[node['fact']]
        assert type(node['value']) is {'number':int,'boolean':bool}[fact['type']]
        assert node['question_ids']
        for qid in node['question_ids']:
            assert (questions[qid]['fact'],questions[qid]['subject'])==(node['fact'],node['subject']),qid
    used={n['fact'] for n in nodes.values() if n['type']=='condition'}
    assert used==set(facts)=={q['fact'] for q in questions.values()}
    unresolved={n['id'] for n in nodes.values() if n['type']=='unresolved'}
    assert unresolved=={item['node_id'] for item in draft['open_items']}
    existing=facts[FACT]
    assert (existing['state'],existing['type'],existing['unit'],existing['descr'])==('existing','number','years',DESCRIPTION)
    assert (questions[QUESTION]['state'],questions[QUESTION]['help'])==('existing',HELP)
    assert [f for f,v in facts.items() if v['state']=='existing']==[FACT]


def evidence(draft,pdf,pages):
    source=draft['source']
    if hashlib.sha256(pdf).hexdigest()!=source['pdf_sha256']:raise ValueError('Attachment content changed')
    if len(pages)!=source['page_count']:raise ValueError('Extracted page count changed')
    count=0
    for item in draft['nodes']+draft['outside_tree']:
        for e in item['evidence']:
            text=pages[e['page']-1];start=0;end=len(text)
            if e.get('section'):
                start=anchor_span(text,e['section'])['end']
                following=re.search(r'4-\d\.',text[start:])
                if following:end=start+following.start()
            try:anchor_span(text,e['anchor'],start,end)
            except ValueError as error:raise ValueError(f"{item['id']} p{e['page']} {e['anchor']}: {error}")
            count+=1
    return count


def main():
    draft=json.loads(DRAFT.read_text(encoding='utf-8'));structure(draft)
    base=ROOT/'data/review/attachments'/draft['source']['pdf_sha256']
    pdf_path=base.with_suffix('.pdf');pages_path=base.with_suffix('.pages.json')
    if not (pdf_path.exists() and pages_path.exists()):
        raise SystemExit('Structure passed. Evidence NOT checked: copy the Git-excluded data/review attachment files.')
    pdf=pdf_path.read_bytes();pages=json.loads(pages_path.read_text(encoding='utf-8'))
    count=evidence(draft,pdf,pages)
    for changed_pdf,changed_pages in [(pdf+b'x',pages),(pdf,pages[:-1]),(pdf,['']*len(pages))]:
        try:evidence(draft,changed_pdf,changed_pages)
        except ValueError:pass
        else:raise AssertionError('Changed source was accepted')
    print(f'Youth path draft structure and {count} exact evidence anchors: PASS')


if __name__=='__main__':
    main()
