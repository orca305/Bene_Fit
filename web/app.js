"use strict";
const BF_KEY = "bene_fit_profile_v1";
const NUMBER_LIMITS = {age:[0,120],household:[1,30],children:[0,20],income:[0,100000000],assets:[0,100000000],debt:[0,100000000]};
const REGIONS = ["서울특별시","부산광역시","대구광역시","인천광역시","전남광주통합특별시","대전광역시","울산광역시","세종특별자치시","경기도","강원특별자치도","충청북도","충청남도","전북특별자치도","경상북도","경상남도","제주특별자치도"];
// Earlier province names, including saved answers, map to the names used by the collected data.
const REGION_ALIASES = {"광주광역시":"전남광주통합특별시","전라남도":"전남광주통합특별시","강원도":"강원특별자치도","전라북도":"전북특별자치도"};
// Current districts as the collected data names them. Names absent here (merged districts, education
// offices, placeholders) are never used to exclude anything.
const DISTRICTS = Object.fromEntries(Object.entries({
 "서울특별시":"강남구 강동구 강북구 강서구 관악구 광진구 구로구 금천구 노원구 도봉구 동대문구 동작구 마포구 서대문구 서초구 성동구 성북구 송파구 양천구 영등포구 용산구 은평구 종로구 중구 중랑구",
 "부산광역시":"강서구 금정구 기장군 남구 동구 동래구 부산진구 북구 사상구 사하구 서구 수영구 연제구 영도구 중구 해운대구",
 "대구광역시":"군위군 남구 달서구 달성군 동구 북구 서구 수성구 중구",
 "인천광역시":"강화군 검단구 계양구 남동구 미추홀구 부평구 서해구 연수구 영종구 옹진군 제물포구",
 "전남광주통합특별시":"강진군 고흥군 곡성군 광산구 광양시 구례군 나주시 남구 담양군 동구 목포시 무안군 보성군 북구 서구 순천시 신안군 여수시 영광군 영암군 완도군 장성군 장흥군 진도군 함평군 해남군 화순군",
 "대전광역시":"대덕구 동구 서구 유성구 중구",
 "울산광역시":"남구 동구 북구 울주군 중구",
 "세종특별자치시":"",
 "경기도":"가평군 고양시 과천시 광명시 광주시 구리시 군포시 김포시 남양주시 동두천시 부천시 성남시 수원시 시흥시 안산시 안성시 안양시 양주시 양평군 여주시 연천군 오산시 용인시 의왕시 의정부시 이천시 파주시 평택시 포천시 하남시 화성시",
 "강원특별자치도":"강릉시 고성군 동해시 삼척시 속초시 양구군 양양군 영월군 원주시 인제군 정선군 철원군 춘천시 태백시 평창군 홍천군 화천군 횡성군",
 "충청북도":"괴산군 단양군 보은군 영동군 옥천군 음성군 제천시 증평군 진천군 청주시 충주시",
 "충청남도":"계룡시 공주시 금산군 논산시 당진시 보령시 부여군 서산시 서천군 아산시 예산군 천안시 청양군 태안군 홍성군",
 "전북특별자치도":"고창군 군산시 김제시 남원시 무주군 부안군 순창군 완주군 익산시 임실군 장수군 전주시 정읍시 진안군",
 "경상북도":"경산시 경주시 고령군 구미시 김천시 문경시 봉화군 상주시 성주군 안동시 영덕군 영양군 영주시 영천시 예천군 울릉군 울진군 의성군 청도군 청송군 칠곡군 포항시",
 "경상남도":"거제시 거창군 고성군 김해시 남해군 밀양시 사천시 산청군 양산시 의령군 진주시 창녕군 창원시 통영시 하동군 함안군 함양군 합천군",
 "제주특별자치도":"서귀포시 제주시"
}).map(([region,names])=>[region,names.split(" ").filter(Boolean)]));
// Within one province people also use neighbouring offices through work, school or business.
const COMMUTE_PATTERN = /재직|재학|직장|근무|사업장|소재\s?(?:기업|업체|학교|대학|고등|중학|초등)/;
// How a district program names residents of its whole province, e.g. 서울시민 or 경기도민.
const PROVINCE_PEOPLE = Object.fromEntries(Object.entries({
 "서울특별시":"서울","부산광역시":"부산","대구광역시":"대구","인천광역시":"인천","전남광주통합특별시":"전남|광주|전남광주통합특별",
 "대전광역시":"대전","울산광역시":"울산","세종특별자치시":"세종","경기도":"경기","강원특별자치도":"강원|강원특별자치","충청북도":"충북|충청북",
 "충청남도":"충남|충청남","전북특별자치도":"전북|전북특별자치","경상북도":"경북|경상북","경상남도":"경남|경상남","제주특별자치도":"제주|제주특별자치"
}).map(([region,names])=>[region,new RegExp("(?:"+names+")(?:(?:특별시|광역시|시|도)?\\s?(?:시민|도민)|(?:특별|광역)시민)")]));
// Wording that can open a program to people living elsewhere. A bare "전입" usually states a residence
// requirement, so only plans to move count.
const MOVING_PATTERN = /귀농|귀촌|귀어|(?:전입|이주)\s?(?:을\s?)?(?:예정|희망|계획|준비|하려|장려)/;
const NATIONWIDE_PATTERN = /전국\s?(?:의\s?)?(?:대학|청년|누구|어디|모든)|전\s?국민|(?:거주지|지역)\s?(?:제한\s?(?:없|무)|무관|(?:에\s?)?상관\s?없)/;
// Affiliated bodies may serve any visitor, so they are hidden only when the text states a locality.
// Their facility fee discounts mix visitor and resident categories and are never hidden.
const AGENCY_TYPES = ["지방출자_출연기관","지방공기업"];
const FEE_PATTERN = /요금|이용료|사용료|수강료|입장료|관람료|대관|주차|감면|할인|감액/;
const RESIDENCE_PATTERN = /거주|주소|주민\s?등록|관내|도내|시내(?!\s?버스)|[시구군도]민|소재/;
function normalizeRegion(value) { return Object.hasOwn(REGION_ALIASES,value)?REGION_ALIASES[value]:value; }
const ENUMS = {
 region:REGIONS,
 marriage:["미혼","기혼","기타"],employment:["재직 중","구직 중","자영업","학생","은퇴","기타"],
 housing:["자가","전세","월세","공공임대","가족과 거주","기타"],disability:["해당","해당 없음"]
};
const TOPICS = {
 "주거·부동산":["주거","임대","주택","전세","월세","청약"],
 "복지·생활":["생활지원","생활안정","생계","긴급복지","돌봄"],
 "금융·자산형성":["금융","저축","자산형성","대출","융자"],
 "취업·창업":["취업","창업","일자리","직업훈련","고용"],
 "교육·장학":["교육","장학","학자금","학습"],
 "세금·공과금":["세금","공과금","세액","전기요금","가스요금"],
 "결혼·출산·육아":["결혼","출산","육아","보육","신혼","임신"],
 "건강·의료":["건강","의료","검진","치료"],
 "교통·자동차":["교통","자동차","대중교통"],
 "문화·여가":["문화","여가","체육","여행"],
 "보험·연금":["보험","연금","노후"],
 "민간·재단 혜택":["재단","민간"]
};
function cleanProfile(input) {
 const profile = {version:1,interests:[]};
 if (!input || typeof input !== "object" || Array.isArray(input)) return profile;
 for (const [key,[min,max]] of Object.entries(NUMBER_LIMITS)) {
  const value = input[key];
  if (value !== "" && value !== null && value !== undefined && typeof value !== "boolean" && ["number","string"].includes(typeof value)) {
   const number = Number(value);
   if (Number.isInteger(number) && number >= min && number <= max) profile[key] = number;
  }
 }
 for (const [key,values] of Object.entries(ENUMS)) {
  const value = key==="region"?normalizeRegion(input[key]):input[key];
  if (values.includes(value)) profile[key] = value;
 }
 if (Array.isArray(input.interests)) profile.interests = [...new Set(input.interests.filter(x=>Object.hasOwn(TOPICS,x)))];
 return profile;
}
function hasProfile(profile) { return Object.keys(profile).some(k=>!["version","interests"].includes(k)) || profile.interests.length > 0; }
// A region is known from an explicit field, a local government named as the agency, or the
// server-resolved owner of a local body (organisation code, education office name).
// Names alone are never guessed from.
function recordRegion(row) {
 const f=row.fields || {}, explicit=normalizeRegion(f.region);
 if(REGIONS.includes(explicit)) return explicit;
 const first=normalizeRegion(String(f.agency||"").trim().split(/\s+/)[0]);
 if(row.source!=="gov24") return null;
 if(REGIONS.includes(first)) return first;
 const owner=normalizeRegion(row.org_region);
 return REGIONS.includes(owner)?owner:null;
}
function recordDistrict(row) {
 const region=recordRegion(row), f=row.fields || {};
 if(!region) return null;
 const words=String(f.agency||"").trim().split(/\s+/);
 const found=row.source==="welfare-local"?f.district:
  normalizeRegion(words[0])===region?words[1]:(row.org_places||[]).length===1?row.org_places[0]:null;
 return DISTRICTS[region].includes(found)?found:null;
}
// A district name that is not merely the tail of a longer word, as in 남양주시 or 이동구간.
function namesDistrict(text, district) { return new RegExp("(?:^|[^가-힣]|시|도)"+district).test(text); }
// A district program that reaches past its district: province residents, other districts, or anyone
// where no residence word sits next to it.
function openBeyondDistrict(text, region) {
 if(PROVINCE_PEOPLE[region].test(text) || /타\s?(?:구|시|군|지역)\s?(?:민|주민|거주자)?도/.test(text)) return true;
 return [...text.matchAll(/누구(?:나|든지)/g)].some(found=>
  !/구민|군민|시민|주민|거주|관내|주소/.test(text.slice(Math.max(0,found.index-15),found.index+12)));
}
// Whether an affiliated body's own wording limits the program to its area. Its name is ignored.
function statesLocality(row) {
 const f=row.fields || {}, region=recordRegion(row);
 let body=[f.name,f.summary,f.target,f.criteria].filter(Boolean).join(" ");
 if(f.agency) body=body.split(f.agency).join(" ");
 if(RESIDENCE_PATTERN.test(body) || (region && body.includes(region))) return true;
 return (row.org_places||[]).some(place=>body.includes(place) ||
  (place.length>2 && ["내","지역","관내"].some(word=>body.includes(place.slice(0,-1)+" "+word))));
}
function regionStatus(row, region, district) {
 const selected=normalizeRegion(region);
 if(!REGIONS.includes(selected)) return "unfiltered";
 const found=recordRegion(row);
 if(!found) return "unknown";
 const own=DISTRICTS[selected].includes(district)?district:null, theirs=recordDistrict(row);
 if(found===selected && (!own || !theirs || theirs===own)) return "same";
 const f=row.fields || {}, body=[f.name,f.category,f.summary,f.target,f.criteria,f.benefit].filter(Boolean).join(" ");
 if(MOVING_PATTERN.test(body)) return "moving";
 if(NATIONWIDE_PATTERN.test(body)) return "open";
 const visitors=AGENCY_TYPES.includes(row.org_type) && (FEE_PATTERN.test(f.name||"") || !statesLocality(row));
 if(found!==selected) return visitors?"agency":"other";
 // Another district of the same province: fee discounts, commuters and wording naming this district stay.
 if(namesDistrict(body,own)) return "same";
 return visitors || FEE_PATTERN.test(f.name||"") || COMMUTE_PATTERN.test(body) || openBeyondDistrict(body,selected)?"nearby":"other";
}
function regionNote(row, region, district) {
 const status=regionStatus(row,region,district);
 const place=[recordRegion(row),recordDistrict(row)].filter(Boolean).join(" ");
 return {unknown:"지역 조건 확인 필요",moving:"다른 지역 · 이주·귀농 관련 안내",open:"다른 지역 · 거주지 조건 확인 필요",agency:"다른 지역 기관 · 이용 조건 확인 필요",nearby:"다른 시·군·구 · 이용 조건 확인 필요",other:"다른 지역 안내 · "+place}[status]||null;
}
// Age exclusion needs two agreeing signals: one unambiguous limit in the wording and the source's own
// age code (gov24) or life stage (welfare). Anything about families, alternatives or extensions stays.
const AGE_RANGE = /(?<![\d.])(\d{1,3})\s*(?:세\s*)?(?:이상|부터)?\s*(?:~|∼|～|〜|-|–|,)?\s*(?:만\s*)?(?<![\d.])(\d{1,3})\s*세(?!대)\s*(이하|미만|까지)?/g;
const AGE_BOUND = /(?<![\d.])(\d{1,3})\s*세(?!대)\s*(이상|부터|초과|이하|미만|까지)?/g;
const AGE_FAMILY_PATTERN = /자녀|아동|영유아|부모|보호자|가족|가정|가구|세대|손자녀|출생|출산|임산|임신|양육|배우자|유족|부양/;
const AGE_OPEN_PATTERN = /또는|이거나|혹은|누구나|(?:연령|나이)\s?(?:제한\s?(?:없|무)|무관|(?:에\s?)?상관)|예외|다만|단,|가산|연장|초로기|(?:자|사람)도\s?(?:선정|지원|신청|이용|참여)\s?가능|(?:및|또)\s?장애인|장애인\s?및/;
const MILITARY_PATTERN = /군\s?복무|제대\s?군인|병역/;
const LIST_ITEM = /[○❍●■□▶▸◦]|[①-⑨]|\((?:일반|신진)\)/g;
const STAGE_AGES = {"영유아":[0,7],"아동":[6,12],"청소년":[9,24],"청년":[15,45],"중장년":[35,69],"노년":[55,120]};
// The single [lowest, highest] age a text states, or null when it states none or more than one.
function textAgeWindow(text) {
 const found=new Set();let loose=false;
 const rest=String(text).replace(AGE_RANGE,(all,low,high,tail)=>{
  if(!/이상|부터|~|∼|～|〜|-|–/.test(all)) return all;
  found.add(Number(low)+":"+(Number(high)-(tail==="미만"?1:0)));return " ";
 });
 for(const [,value,word] of rest.matchAll(AGE_BOUND)) {
  const age=Number(value);
  if(!word) loose=true;
  else if(word==="이상"||word==="부터") found.add(age+":120");
  else if(word==="초과") found.add((age+1)+":120");
  else found.add("0:"+(word==="미만"?age-1:age));
 }
 if(loose || found.size!==1) return null;
 const [low,high]=[...found][0].split(":").map(Number);
 return low<=high && low<=120 && !(low===0 && high>=120)?[low,Math.min(high,120)]:null;
}
// When listed items open without any age wording, a limit may belong to only one of them.
function separateGroups(part) {
 const items=String(part||"").split(LIST_ITEM).map(x=>x.trim()).filter(x=>x.length>1);
 return items.length>=2 && !/\d\s*세(?!대)|노인|어르신|청년|청소년|성인/.test(items[0]);
}
function ageWindow(row) {
 const f=row.fields || {}, text=[f.name,f.summary,f.target,f.criteria].filter(Boolean).join(" ");
 if(FEE_PATTERN.test(f.name||"") || AGE_FAMILY_PATTERN.test(text) || AGE_OPEN_PATTERN.test(text) ||
    MILITARY_PATTERN.test(text+" "+(f.benefit||""))) return null;
 const window=textAgeWindow(text);
 if(!window) return null;
 const rules=[f.target,f.criteria].filter(Boolean);
 // Two recipient clauses usually mean separate benefits with separate limits.
 if(rules.some(part=>/에게[\s\S]*에게/.test(part))) return null;
 if(!/모두\s?(?:충족|해당|만족)/.test(rules.join(" ")) && rules.some(separateGroups)) return null;
 const [low,high]=window;
 if(row.source==="gov24") {
  const codes=row.source_condition_codes || {};
  const agrees=(code,value)=>code!==null && code!==undefined && code!=="" && Math.abs(Number(code)-value)<=1;
  return (low===0 || agrees(codes.JA0110,low)) && (high===120 || agrees(codes.JA0111,high))?window:null;
 }
 const stages=String(f.life_stage||"").split(",").map(x=>x.trim()).filter(Boolean);
 return stages.length && stages.every(x=>Object.hasOwn(STAGE_AGES,x) && STAGE_AGES[x][0]<=high && STAGE_AGES[x][1]>=low)?window:null;
}
// One year of slack covers the different ways programs count age.
function ageOutside(row, age) {
 if(!Number.isInteger(age)) return false;
 const window=ageWindow(row);
 return !!window && (age<window[0]-1 || age>window[1]+1);
}
function ageNote(row, age) {
 if(!ageOutside(row,age)) return null;
 const [low,high]=ageWindow(row);
 return "나이 조건이 다른 안내 · 만 "+(low===0?high+"세 이하":high===120?low+"세 이상":low+"~"+high+"세");
}
// Why a candidate leaves the default list: "region", "age" or null. Only the person's own answers are used.
function excludedBy(row, input={}) {
 if(regionStatus(row,input.region,input.district)==="other") return "region";
 return ageOutside(row,input.age)?"age":null;
}
function splitByFit(matches, input) {
 const shown=[],hidden=[],counts={region:0,age:0};
 for(const item of matches) {
  const reason=excludedBy(item.row,input);
  if(reason) {counts[reason]++;hidden.push(item);} else shown.push(item);
 }
 return {shown,hidden,counts};
}
function hiddenLabel(counts) {
 return [counts.region&&"다른 지역 "+counts.region+"건",counts.age&&"나이 조건 "+counts.age+"건"].filter(Boolean).join(", ");
}
// Stricter than ranking: the field must appear in the program name itself.
function namedForTopics(row, interests) {
 const name=String((row.fields||{}).name||"");
 return interests.some(topic=>Object.hasOwn(TOPICS,topic) && TOPICS[topic].some(word=>name.includes(word)));
}
function rankCandidate(row, input) {
 const profile=cleanProfile(input), f=row.fields || {};
 const haystack=[f.name,f.category,f.summary,f.target,f.life_stage].filter(Boolean).join(" ");
 const reasons=[]; let score=0;
 const add=(points,reason)=>{score+=points;reasons.push(reason);};
 for (const topic of profile.interests) if(TOPICS[topic].some(word=>haystack.includes(word))) add(4,topic+" 관심 분야");
 if (profile.region && recordRegion(row)===profile.region) add(5,"거주 시도와 같은 지역 안내");
 if (profile.age !== undefined) {
  const codes=row.source_condition_codes || {};
  const low=codes.JA0110, high=codes.JA0111;
  if (low!==null && low!==undefined && low!=="" && high!==null && high!==undefined && high!=="" &&
      Number.isFinite(Number(low)) && Number.isFinite(Number(high)) &&
      Number(low)>=0 && Number(high)<=120 && Number(low)<=Number(high) &&
      !(Number(low)===0 && Number(high)===120) && profile.age>=Number(low) && profile.age<=Number(high)) {
    add(2,"원천 안내 연령 범위와 관련");
  } else if (f.life_stage) {
   const stage=profile.age<6?"영유아":profile.age<13?"아동":profile.age<19?"청소년":profile.age<35?"청년":profile.age<65?"중장년":"노년";
   if(f.life_stage.includes(stage)) add(1,"원천 생애주기 안내와 관련");
  }
 }
 if(profile.children>0 && ["자녀","아동","육아","보육","출산"].some(w=>haystack.includes(w))) add(2,"자녀·양육 관련 안내");
 if(profile.disability==="해당" && haystack.includes("장애인")) add(2,"장애인 지원 관련 안내");
 const employment={"재직 중":["근로자","직장인"],"구직 중":["구직","취업","실업"],"자영업":["소상공인","자영업","사업자"],"학생":["학생","학자금","장학"],"은퇴":["노후","연금"]};
 if((employment[profile.employment]||[]).some(w=>haystack.includes(w))) add(2,"경제활동 관련 안내");
 const housing={"전세":["전세"],"월세":["월세","임차"],"공공임대":["공공임대","임대주택"]};
 if((housing[profile.housing]||[]).some(w=>haystack.includes(w))) add(2,"현재 주거 형태 관련 안내");
 return {row,score,reasons};
}
function recommend(rows, profile) {
 return rows.map(row=>rankCandidate(row,profile)).filter(item=>item.score>0)
   .sort((a,b)=>b.score-a.score || a.row.id.localeCompare(b.row.id));
}
function searchCandidates(rows, input, query, options={}) {
 const profile=cleanProfile(input);
 const key=String(query||"").toLowerCase().replace(/[^가-힣a-z0-9]/g,"");
 if(!key || !hasProfile(profile)) return [];
 const matched=rows.filter(row=>{
  if(options.scope==="national" && row.review_group!=="national_candidate") return false;
  if(options.source && row.source!==options.source) return false;
  return Object.values(row.fields||{}).join(" ").toLowerCase().replace(/[^가-힣a-z0-9]/g,"").includes(key);
 });
 return recommend(matched,profile);
}
const VAULT_KEY = "bene_fit_profile_v2";
function e(tag,text,className) {
 const el=document.createElement(tag);
 if(text!==undefined) el.textContent=text;
 if(className) el.className=className;
 return el;
}
function storedVault() {
 try {
  const temporary=sessionStorage.getItem(VAULT_KEY),permanent=localStorage.getItem(VAULT_KEY);
  const raw=temporary||permanent;
  return raw?{envelope:JSON.parse(raw),remember:!temporary&&Boolean(permanent)}:null;
 } catch { return {invalid:true}; }
}
function eraseStored() {
 sessionStorage.removeItem(VAULT_KEY);localStorage.removeItem(VAULT_KEY);
 sessionStorage.removeItem(BF_KEY);localStorage.removeItem(BF_KEY);
}
function askUnlock(callback) {
 const saved=storedVault();
 if(!saved) {callback(cleanProfile({}),false);return;}
 const panel=document.getElementById("vault-unlock"),editor=document.getElementById("profile-editor");
 if(editor) editor.classList.add("hidden");
 panel.classList.remove("hidden");
 const form=document.getElementById("unlock-form"),message=document.getElementById("unlock-message");
 if(saved.invalid) message.textContent="저장 정보를 읽지 못했습니다. 저장 정보를 삭제한 뒤 다시 입력해 주세요.";
 form.addEventListener("submit",async event=>{
  event.preventDefault();const button=form.querySelector('[type="submit"]');button.disabled=true;
  try {
   const profile=cleanProfile(await BFVault.decrypt(saved.envelope,document.getElementById("unlock-password").value));
   form.reset();panel.classList.add("hidden");if(editor) editor.classList.remove("hidden");
   callback(profile,saved.remember);
  } catch {message.textContent="암호가 다르거나 저장 정보가 손상되었습니다. 암호를 다시 확인해 주세요.";}
  finally {button.disabled=false;}
 });
 document.getElementById("erase-locked").addEventListener("click",()=>{
  try {eraseStored();location.reload();}
  catch {message.textContent="삭제하지 못했습니다. 브라우저 사이트 데이터 설정에서 삭제해 주세요.";}
 });
}
function initializeProfile() {
 const form=document.getElementById("profile-form");
 if(!form) return;
 const message=document.getElementById("profile-message");
 askUnlock((profile,remember)=>{
  for(const key of [...Object.keys(NUMBER_LIMITS),...Object.keys(ENUMS)]) if(profile[key]!==undefined) form.elements[key].value=String(profile[key]);
  for(const box of form.querySelectorAll('[name="interests"]')) box.checked=profile.interests.includes(box.value);
  document.getElementById("remember").checked=remember;
 });
 form.addEventListener("submit",async event=>{
  event.preventDefault();
  if(!form.reportValidity()) return;
  const password=document.getElementById("vault-password"),confirmation=document.getElementById("vault-confirm");
  if(password.value!==confirmation.value) {message.textContent="보관 암호가 일치하지 않습니다.";confirmation.focus();return;}
  const values=Object.fromEntries(new FormData(form));
  values.interests=[...form.querySelectorAll('[name="interests"]:checked')].map(x=>x.value);
  const profile=cleanProfile(values);
  if(!hasProfile(profile)) {message.textContent="한 가지 이상 입력하거나 관심 분야를 선택해 주세요.";return;}
  const button=form.querySelector('[type="submit"]');button.disabled=true;
  try {
   const envelope=await BFVault.encrypt(profile,password.value),raw=JSON.stringify(envelope);
   if(document.getElementById("remember").checked) {
    localStorage.setItem(VAULT_KEY,raw);sessionStorage.removeItem(VAULT_KEY);
   } else {
    sessionStorage.setItem(VAULT_KEY,raw);localStorage.removeItem(VAULT_KEY);
   }
   sessionStorage.removeItem(BF_KEY);localStorage.removeItem(BF_KEY);
   password.value="";confirmation.value="";
   message.replaceChildren(e("span","프로필을 암호화해 저장했습니다. "));
   const link=e("a","나의 맞춤 혜택 보기");link.href="/recommended";message.append(link);message.className="success";
  } catch {
   message.textContent="암호화 저장에 실패했습니다. 브라우저 저장·암호화 기능을 허용한 뒤 다시 시도해 주세요. 입력 내용은 전송되지 않았습니다.";
  } finally {button.disabled=false;}
 });
 document.getElementById("clear-profile").addEventListener("click",()=>{
  try {eraseStored();form.reset();message.className="success";message.textContent="이 브라우저의 암호화된 프로필을 모두 삭제했습니다.";}
  catch {message.textContent="삭제하지 못했습니다. 브라우저의 사이트 데이터 설정에서 직접 삭제해 주세요.";}
 });
 document.getElementById("profile-controls").disabled=false;
}
function initializeRecommendations() {
 const container=document.getElementById("recommend-results");
 if(!container) return;
 askUnlock(async profile=>{
  if(!hasProfile(profile)) {document.getElementById("recommend-empty").classList.remove("hidden");return;}
  document.getElementById("recommend-content").classList.remove("hidden");
  const summary=[];
  if(profile.age!==undefined) summary.push("만 "+profile.age+"세");
  if(profile.region) summary.push(profile.region);
  if(profile.children!==undefined) summary.push("자녀 "+profile.children+"명");
  if(profile.interests.length) summary.push(profile.interests.join(", "));
  document.getElementById("profile-summary").textContent=summary.join(" · ") || "프로필이 저장되어 있어요.";
  const status=document.getElementById("recommend-status"),more=document.getElementById("more-results");
  try {
   // Only public benefit data is fetched. No profile or password is transmitted.
   const response=await fetch("/api/catalog",{credentials:"omit",cache:"no-store"});
   if(!response.ok) throw new Error("catalog");
   const payload=await response.json(),search=document.getElementById("personal-search");
   const all=search?searchCandidates(payload.records,profile,search.dataset.query,{scope:search.dataset.scope,source:search.dataset.source}):recommend(payload.records,profile);
   const split=splitByFit(all,profile);let ranked=split.shown;
   const count=()=>{document.getElementById("recommend-count").textContent=ranked.length.toLocaleString()+"건의 관련 후보"+(ranked!==all && split.hidden.length?" · 숨김: "+hiddenLabel(split.counts):"");};
   count();
   status.textContent=ranked.length?"추천 이유를 확인한 뒤 공식 안내에서 세부 조건을 살펴보세요.":"현재 비교 가능한 정보와 관련된 후보를 찾지 못했어요. 관심 분야나 생활 정보를 추가하거나 직접 검색해 주세요.";
   let shown=0;
   function renderMore() {
    for(const {row,reasons} of ranked.slice(shown,shown+12)) {
     const f=row.fields,card=e("article",undefined,"benefit-card"),top=e("div",undefined,"card-top");
     top.append(e("span",({"gov24":"정부24","welfare-central":"복지로 중앙부처","welfare-local":"복지로 지자체"})[row.source],"badge"),
       e("span",row.detail_available?"상세 정보 있음":"상세 수집 대기","card-status"));
     const heading=e("h2"),link=e("a",f.name||"이름 미확인");
     link.href="/benefit?"+new URLSearchParams({id:row.id});heading.append(link);
     const tags=e("div",undefined,"reasons"),notes=[regionNote(row,profile.region),ageNote(row,profile.age)];for(const reason of [...notes,...reasons].filter(Boolean).slice(0,3)) tags.append(e("span",reason,"reason"));
     card.append(top,heading,e("div",f.agency||"기관 미확인","meta"),e("p",f.summary||"설명 미확인"),tags,
       e("div","세부 소득·자산 기준 및 신청 가능 여부 확인 필요","recommend-info"));
     container.append(card);
    }
    shown=Math.min(shown+12,ranked.length);more.classList.toggle("hidden",shown>=ranked.length);
   }
   more.addEventListener("click",renderMore);renderMore();
   if(split.hidden.length) {
    const toggle=e("button","","secondary");toggle.type="button";
    const label=()=>{toggle.textContent=ranked===all?"내 조건 기준으로 보기":"숨긴 안내 "+split.hidden.length.toLocaleString()+"건도 보기";};
    toggle.addEventListener("click",()=>{ranked=ranked===all?split.shown:all;shown=0;container.replaceChildren();label();count();renderMore();});
    label();status.after(toggle);
   }
  } catch {status.textContent="혜택 목록을 불러오지 못했어요. 새로고침해 주세요. 프로필은 서버로 전송되지 않았습니다.";}
 });
}
if(typeof module!=="undefined" && module.exports) module.exports={cleanProfile,rankCandidate,recommend,hasProfile,searchCandidates,
 REGIONS,normalizeRegion,recordRegion,regionStatus,regionNote,namedForTopics,
 textAgeWindow,ageWindow,ageOutside,ageNote,excludedBy,splitByFit,hiddenLabel,DISTRICTS,recordDistrict};
if(typeof document!=="undefined") {initializeProfile();initializeRecommendations();}
