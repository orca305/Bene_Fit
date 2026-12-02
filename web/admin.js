"use strict";
// Operator screen for the nightly refresh. Served only to this PC; every value is written with textContent.
function adminFormatTime(value) {
 if(!value)return "기록 없음";
 const date=new Date(value);
 return Number.isNaN(date.getTime())?String(value):date.toLocaleString("ko-KR",{month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit"});
}
function adminDuration(start,end) {
 const ms=new Date(end)-new Date(start);
 if(!Number.isFinite(ms)||ms<0)return "";
 const minutes=Math.round(ms/60000);
 return minutes>=60?Math.floor(minutes/60)+"시간 "+(minutes%60)+"분":minutes+"분";
}
const ADMIN_OUTCOME={applied:"바뀐 자료를 반영했어요",unchanged:"바뀐 자료가 없었어요",planned:"반영 없이 확인만 했어요"};
const ADMIN_STATUS={success:"성공",failed:"실패",running:"진행 중"};
function renderAdmin(data,root) {
 const make=(tag,text,cls)=>{const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(cls)node.className=cls;return node;};
 const table=(head,rows)=>{
  const t=make("table",undefined,"admin-table"),h=make("tr");
  for(const x of head)h.append(make("th",x));
  t.append(h);
  for(const row of rows){const r=make("tr");for(const x of row)r.append(make("td",x===null||x===undefined?"-":String(x)));t.append(r);}
  return t;
 };
 const section=(title,...nodes)=>{const s=make("section","", "panel");s.append(make("h2",title),...nodes);return s;};
 const out=[];
 const alerts=make("ul",undefined,"admin-alerts");
 for(const a of data.alerts)alerts.append(make("li",a.text,"admin-"+a.level));
 out.push(section("지금 상태",alerts,make("p","확인한 시각 "+adminFormatTime(data.generated_at),"meta")));

 const s=data.status;
 if(s) {
  const box=make("div");
  const lines=[
   ["시작",adminFormatTime(s.started_at)+(s.finished_at?" → 끝 "+adminFormatTime(s.finished_at)+" ("+adminDuration(s.started_at,s.finished_at)+")":"")],
   ["결과",(ADMIN_STATUS[s.status]||s.status)+(s.outcome?" · "+(ADMIN_OUTCOME[s.outcome]||s.outcome):"")+(s.plan_only?" · 확인만":"")],
   ["마지막 성공",adminFormatTime(s.last_success_at)],
   ["제도 변경",s.records?"새 제도 "+s.records.added+" · 바뀐 제도 "+s.records.changed+" · 사라진 제도 "+(s.plan?.missing_programs??0):"-"],
   ["공고",s.plan?"새 공고 "+s.plan.new_notices+" · 바뀐 공고 "+s.plan.changed_notices:"-"],
   ["색인",s.indexed_chunks!=null?s.indexed_chunks.toLocaleString()+"개":"-"],
   ["백업",s.backup?s.backup.split(/[\\/]/).pop():"-"]];
  const dl=make("dl",undefined,"admin-dl");
  for(const [k,v] of lines)dl.append(make("dt",k),make("dd",v));
  box.append(dl);
  const fill=Object.entries(s.backup_fill||s.backfill||{});
  if(fill.length)box.append(make("h3","상세 채우기"),table(["출처","남은 건수(실행 전)","오늘 받음","실패","멈춤 이유"],
   fill.map(([k,v])=>[({"welfare-central":"복지로 중앙","welfare-local":"복지로 지자체"})[k]||k,v.missing,v.fetched,v.failed,v.stop_reason||"-"])));
  out.push(section("마지막 실행",box));
 }

 const changes=data.changes,change=make("div");
 change.append(make("p","최근 "+changes.hours+"시간 안에 저장된 자료예요. 상세 채우기로 내용이 늘어난 제도도 '바뀜'에 들어가요.","meta"));
 if(changes.summary.length)change.append(table(["출처","종류","새로 생김","바뀜"],changes.summary.map(x=>[x.source,x.type==="program"?"제도":x.type==="notice"?"공고":x.type,x.new,x.changed])));
 else change.append(make("p","저장된 변경이 없어요."));
 if(changes.programs.length) {
  const details=make("details"),summary=make("summary","제도 이름 보기 ("+changes.programs.length+"건까지)");
  details.append(summary,table(["상태","출처","제도"],changes.programs.map(x=>[x.kind==="new"?"새로 생김":"바뀜",x.source,x.name])));
  change.append(details);
 }
 out.push(section("밤사이 바뀐 자료",change));

 out.push(section("자료 현황",table(["출처","제도 수","상세 있음","상세 없음"],
  Object.entries(data.programs).map(([k,v])=>[({gov24:"정부24","welfare-central":"복지로 중앙","welfare-local":"복지로 지자체"})[k]||k,v.programs.toLocaleString(),v.detail.toLocaleString(),(v.programs-v.detail).toLocaleString()])),
  data.embedding?make("p","검색 색인 "+data.embedding.indexed_chunks.toLocaleString()+" / "+data.embedding.eligible_chunks.toLocaleString()+"개","meta"):make("p","색인 정보를 읽지 못했어요.","meta")));

 const missing=make("div");
 missing.append(make("p","원본 목록에서 보이지 않는 제도예요. "+data.gone_after_days+"일 넘게 보이지 않으면 검색 결과에서 '숨긴 안내'로 옮겨요. 다시 보이면 자동으로 돌아와요.","meta"));
 if(data.missing.length)missing.append(table(["제도","마지막으로 본 날","숨기기 시작"],data.missing.map(x=>[x.name,adminFormatTime(x.last_seen),adminFormatTime(x.hidden_from)])));
 else missing.append(make("p","없어요."));
 out.push(section("원본에서 사라진 제도 "+data.missing.length+"건",missing));

 out.push(section("최근 실행 기록",data.batches.length?table(["묶음","반영","바뀐 제도","새 제도","사라짐","상세 받음","새·바뀐 공고","검증"],
  data.batches.map(b=>[b.batch,b.applied?"반영":"확인만",b.changed,b.added,b.missing,Object.values(b.backfilled).reduce((a,x)=>a+x,0),b.new_notices+"·"+b.changed_notices,b.verified||"-"])):make("p","남아 있는 기록이 없어요. 묶음은 7개까지만 보관해요.")));

 const sys=make("div");
 sys.append(table(["예약 작업","상태","마지막 실행","결과 코드","다음 실행"],(data.tasks||[]).map(t=>[t.name,t.state,adminFormatTime(t.last),t.result,adminFormatTime(t.next)])));
 if(!data.tasks)sys.append(make("p","예약 작업 정보를 읽지 못했어요."));
 sys.append(make("p","여유 공간 C "+data.disk_gb_free.C+"GB · D "+data.disk_gb_free.D+"GB · 백업 "+data.backups.count+"개 "+data.backups.total_gb+"GB","meta"));
 sys.append(table(["최근 백업","크기(MB)","시각"],data.backups.newest.map(b=>[b.name,b.mb,adminFormatTime(b.at)])));
 out.push(section("시스템",sys));

 const log=make("details");
 log.append(make("summary","마지막 실행 로그 ("+(data.log.name||"없음")+")"),make("pre",data.log.lines.join("\n"),"admin-log"));
 out.push(log);
 root.replaceChildren(...out);
}
async function initializeAdmin() {
 const root=document.getElementById("admin-root");if(!root)return;
 try {
  const response=await fetch("/api/admin",{cache:"no-store",credentials:"omit"});
  if(!response.ok)throw new Error("status");
  renderAdmin(await response.json(),root);
 } catch {root.textContent="관리자 정보를 읽지 못했어요. 이 PC에서 직접 열었는지 확인해 주세요.";}
}
if(typeof module!=="undefined"&&module.exports)module.exports={adminFormatTime,adminDuration};
if(typeof document!=="undefined")initializeAdmin();
