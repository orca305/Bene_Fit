"""Expected database rows for reviewed notice rounds, and exact reconciliation.

A manifest under config/rounds pins one notice round: policy version, notice snapshot,
attachment, rule draft and any approval. The review scope of the database must equal
the union of those rows. Nothing here writes to the database.
"""
from datetime import date,datetime
import hashlib
import json
from pathlib import Path
import re
from migrate_postgres import uid,packed,digest
from pg_db import ROOT
from prepare_rule_pilot import FACT,QUESTION,DESCRIPTION,HELP
from review_notice_attachment import anchor_span

MANIFESTS=ROOT/'config/rounds'
ATTACHMENT_SOURCE='lh-attachment'
ATTACHMENT_NAME='LH 공고 첨부'
DOC_TYPE='notice_attachment'
REPR_TYPE='extracted_attachment'
SPLIT='attachment-page-v1'
PILOT_FACT=(FACT,'number','years',DESCRIPTION,True)
PILOT_QUESTION=(QUESTION,1,FACT,'applicant','모집공고일 기준 신청자 본인의 만 나이는?',HELP,[],True)

# table -> (columns, number of leading key columns)
TABLES={
    'data_src':('cd,nm',1),
    'ingest_run':('id,src_cd,ds_nm,stat_cd,fetch_cnt',1),
    'src_record':('id,src_cd,ext_id,type_cd,benefit_id,map_stat_cd,old_rec_id',1),
    'src_snapshot':('id,src_record_id,run_id,cont_hash,raw_json,repr_type_cd,src_url',1),
    'aply_round':('id,benefit_id,benefit_ver_id,src_record_id,src_snapshot_id,rnd_key,rev_no,ttl,pub_dttm,'
                  'aply_start_dttm,aply_end_dttm,period_type_cd,period_verify_yn,src_stts_txt',1),
    'doc':('id,benefit_ver_id,aply_round_id,src_snapshot_id,old_doc_id,doc_type_cd,parse_ver,cont_hash,fld_json,meta_json',1),
    'doc_chunk':('id,doc_id,fld_nm,start_pos,end_pos,chunk_cont,loc_json,split_ver,emb_input_hash',1),
    'fact_def':('cd,value_type_cd,unit_cd,descr,compare_yn',1),
    'question':('id,rev_no,fact_cd,subj_role_cd,qstn_txt,help_cont,opt_json,optional_yn',1),
    'rule_set':('id,benefit_ver_id,aply_round_id,var_key,rev_no,stat_cd,coverage_cd,eff_start_dt,eff_end_dt,'
                'ref_basis,rvwr_id,review_dttm,rvw_note',1),
    'rule_node':('id,rule_set_id,prnt_id,sort_seq,type_cd,fact_cd,subj_role_cd,op_cd,cmp_val_json,draft_json',1),
    'rule_question':('rule_node_id,rule_set_id,question_id,fact_cd,subj_role_cd',3),
    'rule_evidence':('rule_node_id,rule_set_id,chunk_id,start_pos,end_pos,quote_cont',4),
}
JSON_COLUMNS={'raw_json','fld_json','meta_json','loc_json','opt_json','cmp_val_json','draft_json'}
# Rows outside the SQLite mirror. Every one of them must come from a manifest.
MIRROR_DOC="d.doc_type_cd='api_fields' AND d.aply_round_id IS NULL"
REVIEW_FILTERS={
    'data_src':f"FROM bene_fit.data_src t WHERE t.cd='{ATTACHMENT_SOURCE}'",
    'ingest_run':f"FROM bene_fit.ingest_run t WHERE t.src_cd='{ATTACHMENT_SOURCE}'",
    'src_record':f"""FROM bene_fit.src_record t WHERE t.src_cd='{ATTACHMENT_SOURCE}'
        OR (t.type_cd='notice' AND (t.benefit_id IS NOT NULL OR t.map_stat_cd<>'unreviewed' OR t.old_rec_id IS NOT NULL))""",
    'src_snapshot':f"""FROM bene_fit.src_snapshot t JOIN bene_fit.src_record r ON r.id=t.src_record_id
        WHERE r.src_cd='{ATTACHMENT_SOURCE}' OR t.repr_type_cd='{REPR_TYPE}'""",
    'aply_round':'FROM bene_fit.aply_round t',
    'doc':f'FROM bene_fit.doc t WHERE NOT ({MIRROR_DOC.replace("d.","t.")})',
    'doc_chunk':f'FROM bene_fit.doc_chunk t JOIN bene_fit.doc d ON d.id=t.doc_id WHERE NOT ({MIRROR_DOC})',
    'fact_def':f"FROM bene_fit.fact_def t WHERE t.cd<>'{FACT}'",
    'question':f"FROM bene_fit.question t WHERE t.fact_cd IS NOT NULL AND t.id<>'{QUESTION}'",
    'rule_set':'FROM bene_fit.rule_set t WHERE t.aply_round_id IS NOT NULL',
    **{name:f'''FROM bene_fit.{name} t JOIN bene_fit.rule_set s ON s.id=t.rule_set_id
        WHERE s.aply_round_id IS NOT NULL''' for name in ('rule_node','rule_question','rule_evidence')},
}


def text_hash(path):
    """Hash Git-tracked text independently of checkout line endings."""
    return hashlib.sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest()


def normalize(column,value):
    return packed(value) if column in JSON_COLUMNS and value is not None else value


def add(rows,table,values):
    columns,keys=TABLES[table];names=columns.split(',')
    if len(values)!=len(names):raise ValueError(f'{table}: wrong column count')
    row=tuple(normalize(n,v) for n,v in zip(names,values))
    if rows[table].setdefault(row[:keys],row)!=row:raise ValueError(f'{table}: manifests disagree about one row')


def one(db,statement,args,label):
    found=db.execute(statement,args).fetchall()
    if len(found)!=1:raise ValueError(f'Manifest {label} not found exactly once')
    return found[0]


def moment(value):
    if value is None:return None
    result=datetime.fromisoformat(value)
    if result.utcoffset() is None:raise ValueError('Manifest times need a UTC offset')
    return result


def sources(manifest,root):
    """Load the pinned draft and attachment text; fail when anything changed."""
    rules=manifest['rules'];draft_path=(root/rules['draft_path']).resolve()
    if not draft_path.is_relative_to(root.resolve()):raise ValueError('Rule draft outside the project')
    if text_hash(draft_path)!=rules['draft_sha256']:raise ValueError('Rule draft changed')
    draft=json.loads(draft_path.read_text(encoding='utf-8'))
    attachment=manifest['attachment'];pdf_hash=attachment['pdf_sha256']
    if not re.fullmatch('[0-9a-f]{64}',pdf_hash):raise ValueError('Invalid attachment hash')
    base=root/'data/review/attachments'/pdf_hash
    pdf=base.with_suffix('.pdf').read_bytes();pages_bytes=base.with_suffix('.pages.json').read_bytes()
    if hashlib.sha256(pdf).hexdigest()!=pdf_hash:raise ValueError('Attachment content changed')
    if hashlib.sha256(pages_bytes).hexdigest()!=attachment['pages_sha256']:raise ValueError('Extracted text changed')
    pages=json.loads(pages_bytes)
    if len(pages)!=attachment['page_count'] or any('\x00' in p for p in pages):raise ValueError('Unusable extracted pages')
    source=draft['source']
    if (source['pdf_sha256'],source['file_id'],source['page_count'])!=(pdf_hash,attachment['file_id'],len(pages)):
        raise ValueError('Rule draft cites another attachment')
    if (draft['notice_id'],draft['program_id'])!=(manifest['notice']['candidate_id'],manifest['program_id']):
        raise ValueError('Rule draft covers another notice or program')
    return draft,pages


def span(pages,evidence):
    text=pages[evidence['page']-1];start=0;end=len(text)
    if evidence.get('section'):
        start=anchor_span(text,evidence['section'])['end']
        following=re.search(r'4-\d\.',text[start:])
        if following:end=start+following.start()
    return anchor_span(text,evidence['anchor'],start,end)


def add_manifest(db,rows,manifest,root):
    if manifest.get('manifest_version')!=1:raise ValueError('Unknown manifest version')
    draft,pages=sources(manifest,root)
    program=manifest['program_id'];benefit=uid('program',program)
    version,=one(db,'SELECT id FROM bene_fit.benefit_ver WHERE benefit_id=%s AND cont_hash=%s',
                 (benefit,manifest['benefit_ver_hash']),'policy version')
    notice=manifest['notice']
    if notice['src_cd']!='lh-notice':raise ValueError('A round cites one LH notice record')
    record,=one(db,"SELECT id FROM bene_fit.src_record WHERE src_cd=%s AND ext_id=%s AND type_cd='notice'",
                (notice['src_cd'],notice['ext_id']),'notice record')
    snapshot,=one(db,'SELECT id FROM bene_fit.src_snapshot WHERE src_record_id=%s AND cont_hash=%s',
                  (record,notice['snapshot_hash']),'notice snapshot')
    identity=notice['candidate_id'].split(':')
    parts=notice['ext_id'].split(':')
    # LH ext_id is PAN:UPPER:TYPE:SUPPLY:SYSTEM; the candidate is lh:PAN:SYSTEM:UPPER:TYPE.
    if len(identity)!=5 or len(parts)!=5 or identity!=['lh',parts[0],parts[4],parts[1],parts[2]]:
        raise ValueError('Notice record and candidate identity differ')
    add(rows,'src_record',(record,notice['src_cd'],notice['ext_id'],'notice',benefit,'confirmed',None))

    attachment=manifest['attachment'];external=f"{identity[1]}:{attachment['file_id']}"
    url='https://apply.lh.or.kr/lhapply/lhFile.do?fileid='+attachment['file_id']
    raw={k:attachment[k] for k in ('file_id','pdf_sha256','pages_sha256','page_count','extractor')}|{'url':url}
    file_record=uid('attachment-record',program+':'+external)
    run=uid('attachment-run',program+':'+external+':'+attachment['pdf_sha256'])
    file_snapshot=uid('attachment-snapshot',program+':'+external+':'+digest(packed(raw)))
    add(rows,'data_src',(ATTACHMENT_SOURCE,ATTACHMENT_NAME))
    add(rows,'ingest_run',(run,ATTACHMENT_SOURCE,'notice-attachment-v1','complete',1))
    add(rows,'src_record',(file_record,ATTACHMENT_SOURCE,external,'notice',benefit,'confirmed',None))
    add(rows,'src_snapshot',(file_snapshot,file_record,run,digest(packed(raw)),raw,REPR_TYPE,url))

    info=manifest['round'];key=':'.join(identity)
    revision=info['rev_no']
    round_id=uid('round',f'{record}:{key}:{revision}')
    add(rows,'aply_round',(round_id,benefit,version,record,snapshot,key,revision,info['title'],moment(info['published_at']),
        moment(info['apply_start']),moment(info['apply_end']),'window',info['period_verified'],info['source_status']))
    document=uid('attachment-doc',f"{round_id}:{attachment['pdf_sha256']}")
    add(rows,'doc',(document,version,round_id,file_snapshot,None,DOC_TYPE,attachment['extractor'],attachment['pages_sha256'],
        {'file_id':attachment['file_id'],'page_count':len(pages)},{'pdf_sha256':attachment['pdf_sha256']}))
    chunks={}
    for number,text in enumerate(pages,1):
        if not text.strip():continue
        # The document is part of the ID: corrected notices may carry the same file.
        chunks[number]=digest(f'{document}:{number}')
        add(rows,'doc_chunk',(chunks[number],document,f'page_{number:03}',0,len(text),text,{'page':number},SPLIT,None))

    facts={f['cd']:f for f in draft['facts']};questions={q['id']:q for q in draft['questions']}
    for fact in facts.values():
        row=(fact['cd'],fact['type'],fact['unit'],fact['descr'],True)
        if fact['cd']==FACT:
            if row!=PILOT_FACT:raise ValueError('Draft changes the existing age fact')
        else:add(rows,'fact_def',row)
    for q in questions.values():
        row=(q['id'],1,q['fact'],q['subject'],q['text'],q['help'],q['options'],True)
        if q['id']==QUESTION:
            if row!=PILOT_QUESTION:raise ValueError('Draft changes the existing age question')
        else:add(rows,'question',row)

    rules=manifest['rules'];approval=manifest.get('approval')
    rule_set=uid('round-rules',f"{round_id}:{rules['variant']}:{rules['rev_no']}")
    if approval:
        required=('eff_start','ref_basis','reviewer','reviewed_at','note','coverage')
        if any(not approval.get(k) for k in required):raise ValueError('Approval needs reviewer, time, note and period')
        if any(n['type']=='unresolved' for n in draft['nodes']):raise ValueError('An unresolved draft cannot be approved')
        end=approval.get('eff_end')
        add(rows,'rule_set',(rule_set,version,round_id,rules['variant'],rules['rev_no'],'approved',approval['coverage'],
            date.fromisoformat(approval['eff_start']),date.fromisoformat(end) if end else None,approval['ref_basis'],
            approval['reviewer'],moment(approval['reviewed_at']),approval['note']))
    else:
        add(rows,'rule_set',(rule_set,version,round_id,rules['variant'],rules['rev_no'],'draft','partial',None,None,None,
            None,None,packed({'draft_id':draft['draft_id'],'draft_sha256':rules['draft_sha256']})))
    node_id=lambda name:uid('round-node',f'{rule_set}:{name}')
    for order,node in enumerate(draft['nodes']):
        nid=node_id(node['id']);condition=node['type']=='condition'
        add(rows,'rule_node',(nid,rule_set,node_id(node['parent']) if node['parent'] else None,order,node['type'],
            node.get('fact'),node.get('subject'),node.get('operator'),node['value'] if condition else None,
            {'draft_node':node['id']}))
        for qid in node.get('question_ids',[]):
            add(rows,'rule_question',(nid,rule_set,qid,node['fact'],node['subject']))
        for evidence in node['evidence']:
            found=span(pages,evidence)
            add(rows,'rule_evidence',(nid,rule_set,chunks[evidence['page']],found['start'],found['end'],found['quote']))


def expected(db,manifests,root=ROOT):
    rows={table:{} for table in TABLES}
    for manifest in manifests:add_manifest(db,rows,manifest,root)
    return rows


def load_manifests(directory=MANIFESTS):
    directory=Path(directory)
    return [json.loads(p.read_text(encoding='utf-8')) for p in sorted(directory.glob('*.json'))] if directory.is_dir() else []


def actual(db):
    rows={}
    for table,(columns,keys) in TABLES.items():
        names=columns.split(',')
        selected=','.join('t.'+n for n in names)
        found=db.execute(f'SELECT {selected} {REVIEW_FILTERS[table]}').fetchall()
        rows[table]={}
        for values in found:
            row=tuple(normalize(n,v) for n,v in zip(names,values))
            rows[table][row[:keys]]=row
        if len(rows[table])!=len(found):raise ValueError(f'{table}: duplicate review row key')
    return rows


def compare(wanted,found):
    """Missing, unlisted and changed rows all fail. Approved rules may later be retired."""
    for table,(columns,_) in TABLES.items():
        names=columns.split(',')
        missing=wanted[table].keys()-found[table].keys();extra=found[table].keys()-wanted[table].keys()
        if missing:raise ValueError(f'{table}: {len(missing)} manifest rows are missing')
        if extra:raise ValueError(f'{table}: {len(extra)} rows are in no manifest')
        for key,row in wanted[table].items():
            current=found[table][key]
            if table=='rule_set':
                at=names.index('stat_cd')
                if row[at]=='approved' and current[at]=='retired':current=current[:at]+('approved',)+current[at+1:]
            changed=[n for n,a,b in zip(names,row,current) if a!=b]
            if changed:raise ValueError(f'{table}: review row differs in {",".join(changed)}')
    return {table:len(rows) for table,rows in wanted.items()}


def require_mapping(manifest):
    """A person must record who linked this notice to this program; code never decides it."""
    approval=manifest.get('mapping_approval')
    if not isinstance(approval,dict) or any(not isinstance(approval.get(k),str) or not approval[k].strip()
            for k in ('reviewer','reviewed_at','note')):
        raise ValueError('Notice-to-program mapping approval is missing')
    moment(approval['reviewed_at'])


def reconcile(db,manifests=None,root=ROOT):
    manifests=load_manifests() if manifests is None else manifests
    for manifest in manifests:require_mapping(manifest)
    counts=compare(expected(db,manifests,root),actual(db))
    pilot=db.execute('SELECT cd,value_type_cd,unit_cd,descr,compare_yn FROM bene_fit.fact_def WHERE cd=%s',(FACT,)).fetchall()
    if pilot and pilot!=[PILOT_FACT]:raise ValueError('The pilot age fact changed')
    question=db.execute('''SELECT id,rev_no,fact_cd,subj_role_cd,qstn_txt,help_cont,opt_json,optional_yn
        FROM bene_fit.question WHERE id=%s''',(QUESTION,)).fetchall()
    if question and question!=[PILOT_QUESTION]:raise ValueError('The pilot age question changed')
    # The only question link allowed on a mirror draft is the typed age pilot.
    stray=db.execute('''SELECT count(*) FROM bene_fit.rule_question q JOIN bene_fit.rule_set s ON s.id=q.rule_set_id
        WHERE s.aply_round_id IS NULL AND (q.question_id<>%s OR q.fact_cd<>%s)''',(QUESTION,FACT)).fetchone()[0]
    if stray:raise ValueError('A mirror draft has an unlisted question link')
    return {'manifests':len(manifests),'review_rows':sum(counts.values()),'tables':{k:v for k,v in counts.items() if v}}
