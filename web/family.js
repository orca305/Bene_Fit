"use strict";
// Family profiles on the account screen. They are stored only in this browser, encrypted with a
// password that stays in this page's memory until it is locked or left. Nothing is sent to a server.
function initializeFamilyManager() {
 const root=document.getElementById("family-manager");if(!root) return;
 const el=id=>document.getElementById(id),make=(tag,text,cls)=>{const node=document.createElement(tag);if(text!==undefined) node.textContent=text;if(cls) node.className=cls;return node;};
 const button=(text,cls,action)=>{const node=make("button",text,cls);node.type="button";node.addEventListener("click",action);return node;};
 let families=[],password=null,editing=null,confirming=null,busy=false;
 const say=text=>{el("manager-message").textContent=text;};
 const stored=()=>sessionStorage.getItem(FAMILY_KEY)||localStorage.getItem(FAMILY_KEY);
 const forget=()=>{sessionStorage.removeItem(FAMILY_KEY);localStorage.removeItem(FAMILY_KEY);};
 const show=(id,visible)=>el(id).classList.toggle("hidden",!visible);
 function lock() {families=[];password=null;editing=null;confirming=null;el("unlock-family").reset();el("family-form").reset();}
 function render() {
  let saved;
  try {saved=stored();} catch {say("브라우저 저장소를 사용할 수 없어 가족 정보를 저장할 수 없습니다.");return;}
  const locked=Boolean(saved) && password===null;
  show("unlock-family",locked);show("family-list",!locked && editing===null);show("family-form",!locked && editing!==null);
  if(locked) {drawDeleteAll(el("locked-actions"));return;}
  const cards=families.map(family=>{
   const card=make("article",undefined,"family-card"),actions=make("div",undefined,"form-actions");
   card.append(make("h3",family.name||ROLES[family.answers.role]||"이름 없음"),make("p",familySummary(family),"meta"));
   const search=make("a","이 정보로 찾기","link-button");search.href="/#family="+encodeURIComponent(family.id);
   const remove=button(confirming===family.id?"정말 삭제":"삭제","danger",()=>{
    if(confirming!==family.id) {confirming=family.id;render();return;}
    store(families.filter(x=>x.id!==family.id),"삭제했습니다.");
   });
   actions.append(search,button("수정","secondary",()=>openForm(family.id)),remove);card.append(actions);return card;
  });
  if(!cards.length)cards.push(make("p","아직 등록한 가족이 없어요.","meta"));
  el("family-cards").replaceChildren(...cards);
  show("lock-family",password!==null);
  drawDeleteAll(el("list-actions"),Boolean(saved));
 }
 // Two presses, so one stray click never erases every saved person.
 function drawDeleteAll(holder,visible=true) {
  holder.replaceChildren();if(!visible)return;
  holder.append(button(confirming==="all"?"모두 삭제 확인":"저장한 가족 정보 모두 삭제","danger",()=>{
   if(confirming!=="all") {confirming="all";render();return;}
   try {forget();lock();say("저장한 가족 정보를 모두 삭제했습니다.");} catch {say("삭제하지 못했습니다. 브라우저 사이트 데이터를 확인해 주세요.");}
   render();
  }));
 }
 function options(select,values,chosen) {
  const blank=make("option","선택 안 함");blank.value="";
  select.replaceChildren(blank,...values.map(([value,label])=>{const option=make("option",label);option.value=value;return option;}));
  select.value=chosen||"";
 }
 const PROFILE_SELECTS=[["member-marriage","marriage"],["member-work","workState"],["member-school","schooling"],["member-tenure","tenure"]];
 function drawGroups(chosen=[]) {
  el("member-groups").replaceChildren(...GROUP_OPTIONS.filter(([value])=>value!=="none").map(([value,label])=>{
   const row=make("label",undefined,"storage-option"),box=make("input");box.type="checkbox";box.value=value;box.checked=chosen.includes(value);
   row.append(box,document.createTextNode(label));return row;}));
 }
 function drawFields(answers) {
  options(el("member-district"),(BFMatch.DISTRICTS[el("member-region").value]||[]).map(x=>[x,x]),answers.district);
  el("member-district").disabled=el("member-district").options.length<2;
  const household=el("member-role").value==="household";el("member-age").disabled=household;if(household)el("member-age").value="";
  for(const [id] of PROFILE_SELECTS.slice(0,3)) {el(id).disabled=household;if(household)el(id).value="";}
 }
 function openForm(id) {
  editing=id;confirming=null;say("");
  const family=families.find(x=>x.id===id),answers=family?.answers||{};
  el("family-form").reset();
  el("family-form-title").textContent=family?"가족 정보 수정":"가족 추가";
  el("member-name").value=family?.name||"";
  options(el("member-role"),Object.entries(ROLES),answers.role);
  options(el("member-region"),BFMatch.REGIONS.map(x=>[x,x]),answers.region);
  el("member-age").value=answers.age===undefined?"":String(answers.age);
  for(const [id,key] of PROFILE_SELECTS)options(el(id),DETAIL_OPTIONS[key],answers[key]);
  drawGroups(answers.groups);
  drawFields(answers);
  // The first save chooses the password.
  const first=password===null;show("new-password-fields",first);
  for(const input of el("new-password-fields").querySelectorAll('input[type="password"]'))input.required=first;
  render();el("family-form-title").focus();
 }
 async function store(next,done,chosen) {
  if(busy)return false;busy=true;confirming=null;
  const secret=chosen?.password??password,remember=chosen?chosen.remember:Boolean(localStorage.getItem(FAMILY_KEY));
  try {
   if(!next.length) {forget();lock();say(done);return true;}
   const raw=JSON.stringify(await BFVault.encrypt({version:1,families:next},secret));
   if(remember) {localStorage.setItem(FAMILY_KEY,raw);sessionStorage.removeItem(FAMILY_KEY);}
   else {sessionStorage.setItem(FAMILY_KEY,raw);localStorage.removeItem(FAMILY_KEY);}
   families=next;password=secret;editing=null;say(done);return true;
  } catch {say("암호화 저장하지 못했습니다. 브라우저 저장 설정을 확인해 주세요.");return false;}
  finally {busy=false;render();}
 }
 el("unlock-family").addEventListener("submit",async event=>{
  event.preventDefault();const secret=el("unlock-family-password").value,submit=event.submitter;submit.disabled=true;
  try {
   families=cleanFamilies(await BFVault.decrypt(JSON.parse(stored()),secret));password=secret;confirming=null;el("unlock-family").reset();say("");render();
  } catch {say("암호가 다르거나 저장 정보가 손상되었습니다.");}
  finally {submit.disabled=false;}
 });
 el("family-form").addEventListener("submit",async event=>{
  event.preventDefault();
  let chosen;
  if(password===null) {
   if(el("new-password").value!==el("new-password-confirm").value) {say("보관 암호가 일치하지 않습니다.");return;}
   chosen={password:el("new-password").value,remember:el("member-remember").checked};
  }
  const entry={id:editing||crypto.randomUUID(),name:el("member-name").value,role:el("member-role").value,region:el("member-region").value,district:el("member-district").value,age:el("member-age").value,
   ...Object.fromEntries(PROFILE_SELECTS.map(([id,key])=>[key,el(id).value])),groups:[...el("member-groups").querySelectorAll("input:checked")].map(box=>box.value)};
  let next;
  try {next=saveFamily(families,entry);} catch {say("가족은 50명까지 저장할 수 있습니다.");return;}
  if(!Object.keys(next.find(x=>x.id===entry.id).answers).length) {say("한 가지 이상은 골라 주세요.");return;}
  const submit=event.submitter;submit.disabled=true;
  await store(next,"저장했습니다.",chosen);submit.disabled=false;
 });
 el("member-region").addEventListener("change",()=>drawFields({}));
 el("member-role").addEventListener("change",()=>drawFields({district:el("member-district").value}));
 el("add-family").addEventListener("click",()=>openForm(crypto.randomUUID()));
 el("cancel-family").addEventListener("click",()=>{editing=null;el("family-form").reset();say("");render();});
 el("lock-family").addEventListener("click",()=>{lock();say("잠갔습니다.");render();});
 el("family-controls").disabled=false;render();
}
if(typeof document!=="undefined") initializeFamilyManager();
