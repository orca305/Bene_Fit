"use strict";
// Business support notices (Bizinfo). For business owners and start-ups; the filters stay in this browser.
const BUSINESS_STATES={open:"접수 중",soon:"접수 예정",unknown:"일정 확인 필요",ended:"마감"};
const BUSINESS_KINDS={always:"상시 접수",budget:"예산 소진 시까지",varies:"사업별로 다름",closed:"모집 완료"};
const businessToday=(now=new Date())=>new Date(now.getTime()+9*3600*1000).toISOString().slice(0,10);
// Only a date range or the source's own words decide; a notice with neither stays "unknown".
function businessState(n,today) {
 if(n.kind==="period" && n.start && n.end)return n.end<today?"ended":n.start>today?"soon":"open";
 if(n.kind==="closed")return "ended";
 return n.kind==="always" || n.kind==="budget"?"open":"unknown";
}
function visibleBusiness(notices,{query="",field="",region="",showEnded=false},today) {
 const order={open:0,soon:1,unknown:2,ended:3},key=query.toLowerCase().replace(/\s+/g,"");
 const text=n=>[n.title,n.agency,n.executor,n.target,n.summary,n.tags.join(" ")].join(" ").toLowerCase().replace(/\s+/g,"");
 return notices.map(n=>({n,state:businessState(n,today)}))
  .filter(({n,state})=>(!field||n.field===field)&&(!region||n.region===region)&&(!key||text(n).includes(key))&&(showEnded||state!=="ended"))
  .sort((a,b)=>order[a.state]-order[b.state]||
   (a.state==="open"||a.state==="soon"?(a.n.end||"9999").localeCompare(b.n.end||"9999"):0)||b.n.posted.localeCompare(a.n.posted)||a.n.id.localeCompare(b.n.id));
}
const businessPeriod=n=>n.kind==="period"?n.start.slice(2).replace(/-/g,".")+" ~ "+n.end.slice(2).replace(/-/g,"."):BUSINESS_KINDS[n.kind]||n.period_text||"접수 기간 미확인";
function initializeBusiness() {
 const root=document.getElementById("business-results");if(!root)return;
 const el=id=>document.getElementById(id),make=(tag,text,cls)=>{const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(cls)node.className=cls;return node;};
 let notices=[];const shownStep=30;let shown=shownStep;
 const choose=(select,values)=>select.replaceChildren(...[["","전체"],...values.map(v=>[v,v])].map(([v,t])=>{const o=make("option",t);o.value=v;return o;}));
 function draw() {
  const list=visibleBusiness(notices,{query:el("business-query").value,field:el("business-field").value,region:el("business-region").value,showEnded:el("business-ended").checked},businessToday());
  el("business-count").textContent="공고 "+list.length+"건";
  const cards=list.slice(0,shown).map(({n,state})=>{
   const card=make("article",undefined,"card"),tags=make("div",undefined,"card-tags");
   tags.append(make("span",BUSINESS_STATES[state],"card-tag state-"+state),make("span",n.field,"card-tag national"));
   if(n.region)tags.append(make("span",n.region,"card-tag local"));
   const head=make("h3");
   if(n.url){const a=make("a",n.title);a.href=n.url;a.target="_blank";a.rel="noopener noreferrer";head.append(a);}else head.textContent=n.title;
   card.append(tags,head,make("p",n.summary||"요약이 없어요. 공식 공고문을 확인해 주세요.","summary"),
    make("p",[businessPeriod(n),n.agency,n.target&&"대상 "+n.target].filter(Boolean).join(" · "),"meta"));
   return card;
  });
  root.replaceChildren(...cards);
  el("business-more").classList.toggle("hidden",list.length<=shown);
 }
 fetch("/api/business",{cache:"no-store",credentials:"omit"}).then(r=>{if(!r.ok)throw new Error("status");return r.json();}).then(data=>{
  notices=data.notices;
  choose(el("business-field"),[...new Set(notices.map(n=>n.field))].sort());
  choose(el("business-region"),[...new Set(notices.map(n=>n.region).filter(Boolean))].sort());
  el("business-note").textContent="공고가 있다고 해서 지원 대상이라는 뜻은 아니에요. 자격과 접수 일정은 공식 공고문에서 확인해 주세요.";
  draw();
 }).catch(()=>{el("business-note").textContent="공고를 불러오지 못했어요. 잠시 뒤 다시 시도해 주세요.";});
 for(const id of ["business-query","business-field","business-region","business-ended"])el(id).addEventListener(id==="business-query"?"input":"change",()=>{shown=shownStep;draw();});
 el("business-more").addEventListener("click",()=>{shown+=shownStep;draw();});
 el("business-form").addEventListener("submit",event=>event.preventDefault());
}
if(typeof module!=="undefined")module.exports={businessState,visibleBusiness,businessPeriod};
if(typeof document!=="undefined")initializeBusiness();
