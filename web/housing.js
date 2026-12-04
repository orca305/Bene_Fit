"use strict";
// Collected housing notices. The region is chosen here and stays in the browser; the server sends every notice.
const HOUSING_STATES={open:"접수 중",soon:"접수 예정",ended:"마감",unknown:"일정 확인 필요"};
const kstToday=(now=new Date())=>new Date(now.getTime()+9*3600*1000).toISOString().slice(0,10);
// Only dates the sources gave decide anything. "Closed" needs every known end date to be past (or the source
// to say so with no later end date); a notice with no usable dates stays "unknown" instead of being guessed.
function noticeState(notice,today) {
 const ends=notice.ends||[],starts=notice.starts||[];
 const lastEnd=ends.length?ends[ends.length-1]:null;
 if(lastEnd && lastEnd>=today) {
  if(starts.length && starts[0]>today)return "soon";
  return "open";
 }
 if(lastEnd)return "ended";
 return /접수\s?마감/.test(notice.status||"")?"ended":"unknown";
}
function noticePeriod(notice) {
 const short=value=>value.slice(2).replace(/-/g,".");
 const s=(notice.starts||[]),e=(notice.ends||[]);
 if(s.length&&e.length)return short(s[0])+" ~ "+short(e[e.length-1]);
 if(e.length)return "~ "+short(e[e.length-1]);
 return "접수 기간 미확인";
}
const noticeRegions=notice=>[...new Set((notice.regions||[]).map(x=>typeof normalizeRegion==="function"?normalizeRegion(x):x))];
function visibleNotices(notices,{region="",kind="",showEnded=false},today) {
 const order={open:0,soon:1,unknown:2,ended:3};
 return notices.map(n=>({n,state:noticeState(n,today)}))
  .filter(({n,state})=>(!(Array.isArray(region)?region.length:region)||noticeRegions(n).some(name=>[].concat(region).includes(name)))&&(!kind||(n.kind||"").split(" · ").includes(kind))&&(showEnded||state!=="ended"))
  .sort((a,b)=>order[a.state]-order[b.state]||(a.state==="ended"?0:(a.n.ends.at(-1)||"9").localeCompare(b.n.ends.at(-1)||"9")));
}
// Naver's public search page for an address: no key, and only the complex address (public notice data) is sent.
const mapLink=address=>address&&String(address).trim()?"https://map.naver.com/p/search/"+encodeURIComponent(String(address).trim()):null;
const won=value=>Number.isInteger(value)?value.toLocaleString("ko-KR")+"원":"-";
const noticeLink=id=>"/housing/notice?"+new URLSearchParams({id});
function initializeHousingDetail() {
 const root=document.getElementById("housing-detail");if(!root)return;
 const make=(tag,text,cls)=>{const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(cls)node.className=cls;return node;};
 const external=(text,url,cls)=>{const a=make("a",text,cls);a.href=url;a.target="_blank";a.rel="noopener noreferrer";return a;};
 const id=new URLSearchParams(location.search).get("id")||"";
 fetch("/api/housing",{cache:"no-store",credentials:"omit"}).then(r=>{if(!r.ok)throw new Error("status");return r.json();}).then(data=>{
  const n=data.notices.find(x=>x.id===id);
  if(!n){root.replaceChildren(make("p","찾을 수 없는 공고예요. 공고 목록에서 다시 골라 주세요."));return;}
  const state=noticeState(n,kstToday());
  document.title=n.title+" · Bene_Fit";
  const tags=make("div",undefined,"card-tags");
  tags.append(make("span",HOUSING_STATES[state],"card-tag state-"+state),make("span",n.kind||"유형 미확인","card-tag national"));
  for(const r of noticeRegions(n))tags.append(make("span",r,"card-tag local"));
  const top=make("div",undefined,"detail-top");
  top.append(tags,make("h1",n.title),make("p",[n.agency,n.districts.join(", ")].filter(Boolean).join(" · ")||"기관 미확인","lead"));
  for(const link of n.links)top.append(external(link.label+" 보기",link.url,"link-button"));
  const nodes=[top];
  const facts=make("dl",undefined,"admin-dl");
  for(const [k,v] of [["접수 기간",noticePeriod(n)],["공고일",n.published||"미확인"],["원본 상태",n.status||"미확인"],["출처",n.sources.join("·")],["마지막 수집",n.checked_at?new Date(n.checked_at).toLocaleString("ko-KR"):"미확인"]])facts.append(make("dt",k),make("dd",v));
  const when=make("section",undefined,"panel");when.append(make("h2","일정"),facts);
  if(n.date_problem||n.ends.length>1||n.starts.length>1)when.append(make("p","출처마다 날짜가 다르거나 읽을 수 없는 날짜가 있어요. 공식 공고문의 접수 일정을 확인해 주세요.","note warning"));
  nodes.push(when);
  const complexes=make("section",undefined,"panel");
  complexes.append(make("h2","단지"+(n.complexes.length?" "+n.complexes.length+"곳":"")));
  if(!n.complexes.length)complexes.append(make("p","이 공고는 단지별 정보가 수집되지 않았어요. 공식 공고문에서 확인해 주세요.","meta"));
  else {
   const table=make("table",undefined,"admin-table complex-table"),head=make("tr");
   for(const h of ["단지","주소","유형","공급","보증금","월 임대료"])head.append(make("th",h));
   table.append(head);
   for(const c of n.complexes) {
    const row=make("tr"),place=make("td"),link=mapLink(c.address);
    place.append(document.createTextNode(c.address||"주소 미확인"));
    if(link)place.append(external("네이버 지도에서 보기",link,"detail-map-link"));
    for(const cell of [make("td",c.name||"-"),place,make("td",c.house_type||"-"),make("td",Number.isInteger(c.supply)?c.supply+"세대":"-"),make("td",won(c.deposit)),make("td",won(c.rent))])row.append(cell);
    table.append(row);
   }
   complexes.append(table,make("p","금액·세대수는 마이홈이 알려 준 값이에요. 지도 링크는 주소로 네이버 지도를 여는 것이고, 정확한 위치는 공식 공고문을 확인해 주세요.","meta"));
  }
  nodes.push(complexes,make("p","수집한 공고 정보예요. 신청 자격과 현재 접수 여부는 공식 공고문에서 확인해 주세요.","note"));
  root.replaceChildren(...nodes);
 }).catch(()=>{root.replaceChildren(make("p","공고를 읽지 못했어요. 잠시 뒤 다시 시도해 주세요."));});
}
// One notice card; the housing page and the housing tab of the search page show the same one.
function housingCard(n,state) {
 const make=(tag,text,cls)=>{const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(cls)node.className=cls;return node;};
 const card=make("article",undefined,"benefit-card housing-card"+(state==="ended"?" ended":""));
 const tags=make("div",undefined,"card-tags");
 tags.append(make("span",HOUSING_STATES[state],"card-tag state-"+state),make("span",n.kind||"유형 미확인","card-tag national"));
 const places=noticeRegions(n);
 if(places.length>=4)tags.append(make("span","전국·여러 지역","card-tag local"));
 else for(const r of places)tags.append(make("span",r,"card-tag local"));
 const title=make("h2"),page=make("a",n.title);
 page.href=noticeLink(n.id);title.append(page);
 const lines=[noticePeriod(n)];
 if(n.districts.length)lines.push(n.districts.join(", "));
 if(n.agency)lines.push(n.agency);
 if(n.units>1)lines.push("단지·유형 "+n.units+"개");
 card.append(tags,title,make("p",lines.join(" · "),"meta"));
 card.append(make("p",(n.status?"원본 상태: "+n.status+" · ":"")+"출처 "+n.sources.join("·")+(n.date_problem?" · 일부 날짜 형식 확인 필요":""),"meta"));
 return card;
}
function initializeHousing() {
 const root=document.getElementById("housing-list");if(!root)return;
 const el=id=>document.getElementById(id);
 const make=(tag,text,cls)=>{const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(cls)node.className=cls;return node;};
 let data=null;
 const saved=decodeURIComponent((/^#region=(.*)$/.exec(location.hash)||[])[1]||"");
 const regionSelect=el("housing-region"),kindSelect=el("housing-kind"),endedBox=el("housing-ended");
 for(const region of REGIONS){const o=make("option",region);o.value=region;regionSelect.append(o);}
 if(REGIONS.includes(saved))regionSelect.value=saved;
 function draw() {
  const today=kstToday(),out=el("housing-results");
  const shown=visibleNotices(data.notices,{region:regionSelect.value,kind:kindSelect.value,showEnded:endedBox.checked},today);
  history.replaceState(null,"",location.pathname+(regionSelect.value?"#region="+encodeURIComponent(regionSelect.value):""));
  el("housing-count").textContent=shown.length+"건"+(endedBox.checked?"":" (마감된 공고 제외)");
  if(!shown.length){out.replaceChildren(make("p","조건에 맞는 공고가 없어요. 지역을 바꾸거나 마감된 공고 보기를 켜 보세요.","meta"));return;}
  out.replaceChildren(...shown.map(({n,state})=>housingCard(n,state)));
 }
 fetch("/api/housing",{cache:"no-store",credentials:"omit"}).then(r=>{if(!r.ok)throw new Error("status");return r.json();}).then(value=>{
  data=value;
  for(const kind of [...new Set(data.notices.flatMap(n=>(n.kind||"").split(" · ").filter(Boolean)))].sort()){const o=make("option",kind);o.value=kind;kindSelect.append(o);}
  el("housing-note").textContent=data.notice+(data.checked_at?" 마지막 수집 "+new Date(data.checked_at).toLocaleString("ko-KR")+".":"");
  for(const input of [regionSelect,kindSelect,endedBox])input.addEventListener("change",draw);
  draw();
 }).catch(()=>{el("housing-results").replaceChildren(make("p","공고를 읽지 못했어요. 잠시 뒤 다시 시도해 주세요.","meta"));});
}
if(typeof module!=="undefined"&&module.exports)module.exports={housingCard,noticeState,noticePeriod,visibleNotices,kstToday,mapLink,noticeLink};
if(typeof document!=="undefined"){initializeHousing();initializeHousingDetail();}
