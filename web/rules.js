"use strict";
// Personal answers stay in this browser; no network or storage in the evaluator.
const BFRules=(()=>{
 const unknown=reason=>({result:"unknown",reason,conditions:[],missing_questions:[]});
 const date=value=>typeof value==="string" && /^\d{4}-\d{2}-\d{2}$/.test(value) &&
  Number.isFinite(Date.parse(value)) && new Date(value).toISOString().slice(0,10)===value;
 function evaluate(rule,answers={},asOf) {
  if(!rule || rule.status!=="approved")return unknown("unapproved");
  if(rule.current!==true)return unknown("stale_version");
  if(!date(asOf) || !date(rule.effective_start) || !rule.reference_basis || !rule.reviewer || !rule.reviewed_at || !rule.review_note)return unknown("missing_review_or_date");
  if(rule.effective_end!==null && (!date(rule.effective_end) || rule.effective_end<rule.effective_start))return unknown("invalid_period");
  if(asOf<rule.effective_start || (rule.effective_end && asOf>rule.effective_end))return unknown("outside_period");
  if(!["partial","complete"].includes(rule.coverage))return unknown("invalid_coverage");
  const nodes=rule.nodes;
  if(!Array.isArray(nodes) || !nodes.length || nodes.length>1000 || nodes.some(n=>!n || typeof n!=="object" || typeof n.id!=="string" || !n.id))return unknown("invalid_tree");
  const byId=new Map(nodes.map(n=>[n.id,n])),children=new Map(nodes.map(n=>[n.id,[]]));
  if(byId.size!==nodes.length || nodes.some(n=>typeof n.id!=="string"))return unknown("invalid_tree");
  const roots=nodes.filter(n=>n.parent===null);
  if(roots.length!==1)return unknown("invalid_tree");
  for(const n of nodes)if(n.parent!==null){if(!children.has(n.parent))return unknown("invalid_tree");children.get(n.parent).push(n);}
  const seen=new Set(),conditions=[],missing=new Set();
  function visit(n,depth=0) {
   if(depth>100 || seen.has(n.id))throw Error("invalid_tree");seen.add(n.id);
   if(!Array.isArray(n.evidence) || !n.evidence.length || n.evidence.some(e=>e.valid!==true || !e.chunk_id || !e.quote))throw Error("invalid_evidence");
   const kids=children.get(n.id);
   if(n.type==="condition") {
    if(kids.length || !["applicant","beneficiary","guardian","household"].includes(n.subject) || !n.fact || !Array.isArray(n.questions) || !n.questions.length)throw Error("invalid_condition");
    const q=n.questions[0],op=n.operator,cmp=n.value;
    if(n.questions.some(x=>x.type!==q.type || x.unit!==q.unit || x.comparable!==true))throw Error("invalid_fact");
    if(q.type==="number" && !(typeof cmp==="number" && Number.isFinite(cmp) && ["eq","neq","gt","gte","lt","lte"].includes(op)) ||
       q.type==="boolean" && !(typeof cmp==="boolean" && ["eq","neq"].includes(op)) ||
       q.type==="enum" && !(["eq","neq"].includes(op)?typeof cmp==="string":["in","not_in"].includes(op) && Array.isArray(cmp) && cmp.length && cmp.every(x=>typeof x==="string")) ||
       !["number","boolean","enum"].includes(q.type))throw Error("invalid_comparison");
    if(q.type==="enum" && (!Array.isArray(q.options) || (Array.isArray(cmp)?cmp:[cmp]).some(value=>!q.options.some(x=>x[0]===value))))throw Error("invalid_comparison");
    const supplied=n.questions.filter(x=>Object.hasOwn(answers,x.id) && answers[x.id]!==null && answers[x.id]!==undefined);
    let result="unknown";
    if(supplied.length) {
     const val=answers[supplied[0].id];
     if(supplied.some(x=>answers[x.id]!==val))throw Error("conflicting_answers");
     const valid=q.type==="number"?typeof val==="number" && Number.isFinite(val) && (q.unit!=="years" || Number.isInteger(val) && val>=0 && val<=120):
      q.type==="boolean"?typeof val==="boolean":typeof val==="string" && q.options.some(x=>x[0]===val);
     if(valid)result=({eq:()=>val===cmp,neq:()=>val!==cmp,gt:()=>val>cmp,gte:()=>val>=cmp,lt:()=>val<cmp,lte:()=>val<=cmp,in:()=>cmp.includes(val),not_in:()=>!cmp.includes(val)})[op]()?"met":"not_met";
    }
    if(result==="unknown")missing.add(q.id);
    conditions.push({node_id:n.id,result,question_id:q.id,evidence:n.evidence});return result;
   }
   if(!["all","any","not"].includes(n.type) || !kids.length || n.type==="not" && kids.length!==1)throw Error("invalid_logic");
   const values=kids.map(k=>visit(k,depth+1));
   if(n.type==="not")return values[0]==="unknown"?"unknown":values[0]==="met"?"not_met":"met";
   if(n.type==="all")return values.includes("not_met")?"not_met":values.includes("unknown")?"unknown":"met";
   return values.includes("met")?"met":values.includes("unknown")?"unknown":"not_met";
  }
  try {
   const result=visit(roots[0]);if(seen.size!==nodes.length)return unknown("invalid_tree");
   return {result:rule.coverage==="complete"?result:"unknown",rule_result:result,
    reason:rule.coverage==="complete"?"reviewed_conditions":"partial_coverage",conditions,missing_questions:[...missing]};
  } catch(error) {return unknown(error.message);}
 }
 // Collected facts only: neither flag says that a notice is currently open.
 function noticeFlags(item,newer={},today) {
  const flags=[],end=item.dates && item.dates.application_end;
  if(Object.hasOwn(newer,item.id))flags.push({type:"newer",id:newer[item.id]});
  if(date(end) && date(today) && end<today)flags.push({type:"ended",end});
  return flags;
 }
 return {evaluate,noticeFlags};
})();
if(typeof module!=="undefined")module.exports=BFRules;
if(typeof document!=="undefined") {
 const mount=document.getElementById("rule-check"),button=document.getElementById("load-rule-check"),out=document.getElementById("rule-check-output");
 const make=(tag,text)=>{const node=document.createElement(tag);if(text!==undefined)node.textContent=text;return node;};
 if(mount && button && out)button.addEventListener("click",async()=>{
  button.disabled=true;out.replaceChildren(make("p","검토 상태를 읽고 있어요."));
  try {
   const response=await fetch("/api/rules?"+new URLSearchParams({id:mount.dataset.recordId}),{credentials:"omit",cache:"no-store"});
   if(!response.ok)throw Error("rules");
   const packet=await response.json();out.replaceChildren(make("p",packet.notice));
   if(packet.housing_notices) {
    const review=make("details"),items=packet.housing_notices.candidates;
    review.append(make("summary","공고별 일정·검토 항목 보기 ("+items.length+"건)"),make("p",packet.housing_notices.notice));
    if(!items.length)review.append(make("p","현재 수집 범위에 공고 후보가 없습니다. 해당 지역의 공고가 없다는 뜻은 아닙니다."));
    const labels={published_date:"원천 공고일",listed_date:"목록 게시일",application_start:"접수 시작일",application_end:"접수 종료일"};
    const today=new Date(Date.now()+9*60*60*1000).toISOString().slice(0,10);
    const officialLink=(value,text)=>{
     if(!value)return null;const url=new URL(value);if(url.protocol!=="https:" || url.hostname!=="apply.lh.or.kr")return null;
     const link=make("a",text);link.href=url.href;link.target="_blank";link.rel="noopener noreferrer";return link;
    };
    for(const item of items) {
     const section=make("section");section.append(make("h3",item.title),make("p",item.regions.join(" · ")||"지역 미확인"));
     for(const flag of BFRules.noticeFlags(item,packet.housing_notices.newer,today)) {
      const note=make("p",flag.type==="ended"?"수집된 접수 종료일("+flag.end+")이 지났어요. 연장·재공고는 공식 안내에서 확인해 주세요.":
       "이 공고 뒤에 수집된 정정 공고가 있어요. 최신 내용을 확인해 주세요.");
      note.className="notice-flag";
      if(flag.type==="newer"){const latest=items.find(x=>x.id===flag.id),link=latest && officialLink(latest.source_url,"수집된 최신 정정 공고 열기");
       if(link)note.append(" ",link);}
      section.append(note);
     }
     for(const [key,label] of Object.entries(labels))section.append(make("p",label+": "+(item.dates[key]||"미확인·충돌 여부 확인 필요")));
     section.append(make("p","규칙 적용 기준일: 연결 미승인 · 접수일을 기준일로 대입하지 않습니다."));
     if(item.page_review){
      section.append(make("p",item.page_review.conflict?"공식 페이지 일정 충돌 · 공고문 첨부와 기관 확인 필요":"공식 페이지 일정 검토 자료 · 자격 기준일은 미확정"));
      for(const period of item.page_review.periods)section.append(make("p",period.label+": "+(period.start||"날짜 미확인")+" ~ "+(period.end||"날짜 미확인")));
      const attachment=item.page_review.attachment;
      if(attachment){
       const details=make("details");details.append(make("summary","첨부 PDF에서 확인한 기준일·완화 항목"),
        make("p",attachment.notice),make("p","첨부 명시 기준일: "+attachment.observed_reference_date+" · 규칙 적용은 미승인"));
       for(const finding of attachment.findings){details.append(make("h4",finding.label));
        for(const evidence of finding.evidence)details.append(make("p","PDF "+evidence.page+"쪽"),make("blockquote",evidence.quote));}
       details.append(make("small","첨부 SHA256: "+attachment.pdf_sha256));section.append(details);
       if(/^\d+$/.test(attachment.file_id)){
        const link=make("a","공식 첨부 PDF 확인");link.href="https://apply.lh.or.kr/lhapply/lhFile.do?fileid="+attachment.file_id;
        link.target="_blank";link.rel="noopener noreferrer";details.append(link);
       }
      }
     }
     const list=make("ul");for(const reason of item.blockers)list.append(make("li",reason));section.append(list);
     const provenance=make("details");provenance.append(make("summary","일정 원천과 충돌 관측 보기"));
     for(const observation of item.observations)provenance.append(make("p",observation.source+" · "+observation.field+": "+
      (observation.value||"미확인")+" · 수집 "+observation.checked_at+" · 스냅샷 "+observation.snapshot_id+" · 행 "+observation.row_index));
     section.append(provenance);
     const source=officialLink(item.source_url,"공식 공고에서 원문·정정 내용 확인");if(source)section.append(source);
     review.append(section);
    }
    out.append(review);
   }
   if(!packet.rules.length)out.append(make("p","아직 검토할 조건이 준비되지 않았습니다. 공식 안내를 확인해 주세요."));
   for(const rule of packet.rules) {
    const section=make("section");out.append(section);
    const approved=rule.status==="approved";
    section.append(make("h3",approved?"검토된 조건 확인":"확인 필요 · 검토 중"));
    if(rule.blockers.length){const list=make("ul");for(const text of rule.blockers)list.append(make("li",text));section.append(list);}
    if(!approved){section.append(make("p","조건 검토가 끝나면 관련 질문을 제공할 예정입니다. 현재는 자격을 판단하지 않습니다."));continue;}
    section.append(make("p","답변은 이 페이지 안에서만 계산하며 저장하거나 서버로 전송하지 않습니다. "+rule.reference_basis));
    const form=make("form"),dateLabel=make("label","조건 확인 기준일 · 선택"),on=make("input");on.type="date";dateLabel.append(on);form.append(dateLabel);
    const inputs=new Map();
    for(const node of rule.nodes.filter(n=>n.type==="condition")) {
     const q=node.questions[0];if(!q || inputs.has(q.id))continue;
     const label=make("label",q.text),input=make(q.type==="number"?"input":"select");
     if(q.type==="number"){input.type="number";input.step=q.unit==="years"?"1":"any";if(q.unit==="years"){input.min="0";input.max="120";}}
     else {const blank=make("option","모름 · 건너뛰기");blank.value="";input.append(blank);
      for(const [value,text] of q.type==="boolean"?[["true","예"],["false","아니요"]]:q.options){const option=make("option",text);option.value=String(value);input.append(option);}}
     label.append(input);form.append(label,make("p",q.help));inputs.set(q.id,{input,type:q.type});
    }
    const submit=make("button","입력한 조건 확인"),result=make("div");submit.type="submit";form.append(submit);section.append(form,result);
    form.addEventListener("submit",event=>{
     event.preventDefault();const answers={};
     for(const [id,{input,type}] of inputs)if(input.value!=="")answers[id]=type==="number"?Number(input.value):type==="boolean"?input.value==="true":input.value;
     const value=BFRules.evaluate(rule,answers,on.value);
     result.replaceChildren(make("p",value.result==="met"?"검토된 조건에 부합합니다. 최종 신청 가능 여부는 기관 확인이 필요합니다.":value.result==="not_met"?"검토된 조건 중 맞지 않는 항목이 있습니다. 다른 경로와 예외는 기관에 확인해 주세요.":"확인 필요 · 미응답, 적용 시점 또는 검토 범위가 충분하지 않습니다."));
     for(const condition of value.conditions){result.append(make("p",{met:"해당 조건 부합",not_met:"해당 조건 불일치",unknown:"해당 조건 확인 필요"}[condition.result]));for(const e of condition.evidence)result.append(make("blockquote",e.quote));}
    });
   }
  } catch {out.replaceChildren(make("p","검토 상태를 불러오지 못했습니다. 원문과 공식 안내를 확인해 주세요."));}
  finally {button.disabled=false;}
 });
}
