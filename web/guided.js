"use strict";
const BFMatch=typeof module!=="undefined"?require("./app.js"):{cleanProfile,rankCandidate,REGIONS,normalizeRegion,regionStatus,regionNote,namedForTopics,ageNote,situationFit,programTwins,TARGET_GROUPS,excludedBy,splitByFit,hiddenLabel,DISTRICTS,recordRegion,recordDistrict};
const FAMILY_KEY="bene_fit_families_v1";
const ROLES={self:"나",child:"자녀",parent:"부모님",household:"우리 가구"};
const PURPOSES={birth:"출산·육아",elder:"돌봄·생활",housing:"주거",living:"생활비",finance:"금융·대출",work:"일자리·창업",medical:"건강·의료",education:"교육·장학",youth:"청년",other:"기타"};
// The field names the server gives each program (scripts/categories.py) for each choice on this screen.
const PURPOSE_FIELD_NAME={birth:"birth",elder:"care",housing:"housing",living:"living",finance:"finance",work:"work",medical:"health",education:"education",youth:"youth",other:"other"};
const SEARCH_INTENT_FIELDS={housing:"housingNeed",living:"livingNeed"};
const DETAIL_OPTIONS={
 housingNeed:[["rent","월세·주거비"],["deposit","보증금·전세자금"],["public","공공임대·주택 공급"],["repair","집수리·주거 환경"],["other","기타"]],
 tenure:[["monthly","월세"],["jeonse","전세"],["own","자가 거주"],["temporary","임시 거처·시설"],["other","기타"]],
 livingNeed:[["daily","일상 생활비"],["energy","전기·가스 등 에너지 비용"],["emergency","갑작스러운 위기·긴급 지원"],["reduction","요금 감면"],["other","기타"]],
 workNeed:[["job","일자리 찾기"],["training","직업훈련·자격 준비"],["startup","창업 준비"],["business","운영 중인 사업 지원"],["other","기타"]],
 workState:[["employed","근무 중"],["seeking","일하지 않으며 구직 중"],["self_employed","자영업·사업 운영"],["student","재학 중"],["other","기타"]],
 medicalNeed:[["cost","의료비·치료비"],["checkup","건강검진·예방"],["rehab","재활·보조기기"],["care","간병·돌봄"],["other","기타"]],
 educationStage:[["preschool","취학 전"],["primary","초등학교"],["secondary","중학교·고등학교"],["university","대학교·대학원"],["adult","성인·평생교육"],["other","기타"]],
 marriage:[["single","미혼"],["married","결혼·신혼"],["other","기타"]],
 schooling:[["enrolled","대학·대학원 재학"],["graduated","졸업·수료"],["leave","휴학·중퇴"],["other","기타"]],
 educationNeed:[["tuition","학비·등록금"],["scholarship","장학금"],["supplies","교재·학습·교육비"],["training","평생교육·훈련"],["other","기타"]]
};
const PURPOSE_FIELDS={birth:["stage","months","order","children","care","recognized"],elder:["cohabitation","need"],
 housing:["housingNeed","tenure"],living:["livingNeed"],finance:[],work:["workNeed","workState"],medical:["medicalNeed"],education:["educationStage","educationNeed"],youth:[],other:[]};
const INTENT_TERMS={
 housingNeed:{rent:["월세","주거급여"],deposit:["보증금","전세"],public:["공공임대","국민임대","행복주택"],repair:["집수리","주택개량","주거환경"]},
 livingNeed:{daily:["생활비","생계"],energy:["에너지","전기","가스","난방"],emergency:["긴급","위기"],reduction:["감면","요금"]},
 workNeed:{job:["취업","일자리","구직"],training:["직업훈련","자격","내일배움"],startup:["창업"],business:["소상공인","경영","사업자"]},
 medicalNeed:{cost:["의료비","치료비"],checkup:["검진","예방"],rehab:["재활","보조기기"],care:["간병","돌봄","요양"]},
 educationNeed:{tuition:["학비","등록금","학자금"],scholarship:["장학"],supplies:["교재","학습","교육비"],training:["평생교육","훈련"]}
};
const GUIDED_REGIONS=BFMatch.REGIONS;
// Asked only on the search screen; these answers are never saved with a family or sent anywhere.
const GROUP_OPTIONS=[...Object.entries(BFMatch.TARGET_GROUPS).map(([value,group])=>[value,group.label]),["none","해당 없음"]];
function cleanGroups(value) {
 const known=GROUP_OPTIONS.map(([key])=>key).filter(key=>Array.isArray(value) && value.includes(key));
 return known.includes("none")?["none"]:known;
}
// The "what help do you need" answers allow several choices: one choice is stored as text, more than one as a list.
// With several districts chosen, a program counts for the one that matches it (or the first when none does).
function pickDistrict(row,a) {
 const names=needList(a.district);
 return names.length<2?names[0]:names.find(name=>BFMatch.regionStatus(row,a.region,name)==="same")||names[0];
}
// Facts about the person that the account page can save; they apply to every search topic.
const PROFILE_FIELDS=["marriage","workState","schooling","tenure"];
const NEED_KEYS=["housingNeed","livingNeed","workNeed","medicalNeed","educationNeed","need"];
const NEED_OPTIONS={...Object.fromEntries(Object.entries(DETAIL_OPTIONS).filter(([key])=>NEED_KEYS.includes(key)).map(([key,options])=>[key,options.map(([value])=>value)])),need:["daily","medical","living","housing"]};
const needList=value=>value===undefined||value===null||value===""?[]:Array.isArray(value)?value:[value];
function cleanAnswers(input={}) {
 const out={};
 if(!input || typeof input!=="object") return out;
 input={...input,region:Array.isArray(input.region)?input.region.map(BFMatch.normalizeRegion):BFMatch.normalizeRegion(input.region)};
 for(const [key,values] of Object.entries({role:Object.keys(ROLES),purpose:Object.keys(PURPOSES),
 stage:["expecting","born"],care:["together","single","grandparent","other"],recognized:["yes","pending","no"],
 cohabitation:["alone","spouse","children","other"],
 ...Object.fromEntries(Object.entries(DETAIL_OPTIONS).filter(([key])=>!NEED_KEYS.includes(key)).map(([key,options])=>[key,options.map(([value])=>value)]))})) {
  if(values.includes(input[key])) out[key]=input[key];
 }
 for(const key of NEED_KEYS) {
  const picked=[...new Set(needList(input[key]))].filter(value=>NEED_OPTIONS[key].includes(value));
  if(picked.length===1)out[key]=picked[0];else if(picked.length>1)out[key]=picked;
 }
 for(const [key,min,max] of [["age",0,120],["months",0,240],["order",1,20],["children",0,20]]) {
  const value=input[key];
  if(value!=="" && value!==null && value!==undefined && ["string","number"].includes(typeof value) &&
   Number.isInteger(Number(value)) && Number(value)>=min && Number(value)<=max) out[key]=Number(value);
 }
 // Provinces: one stays text, several become a list (in the order of the list on screen).
 {
  const picked=GUIDED_REGIONS.filter(name=>needList(input.region).includes(name));
  if(picked.length===1)out.region=picked[0];else if(picked.length>1)out.region=picked;
 }
 if(typeof out.region==="string") {
  // Districts of the chosen province: one stays text, several become a list.
  const picked=[...new Set(needList(input.district))].filter(name=>BFMatch.DISTRICTS[out.region].includes(name));
  if(picked.length===1)out.district=picked[0];else if(picked.length>1)out.district=picked;
 }
 if(cleanGroups(input.groups).length)out.groups=cleanGroups(input.groups);
 if(out.purpose) {
  const allowed=new Set(["role","purpose","region","district","age","groups",...PROFILE_FIELDS,...PURPOSE_FIELDS[out.purpose]]);
  for(const key of Object.keys(out))if(!allowed.has(key))delete out[key];
 }
 if(out.role==="household" || out.purpose==="birth")delete out.age;
 if(out.purpose==="birth") {
  if(out.stage==="expecting")delete out.months;
  if(out.care!=="single")delete out.recognized;
 }
 if(out.role==="household") {delete out.workState;delete out.educationStage;delete out.marriage;delete out.schooling;delete out.cohabitation;}
 return out;
}
function questions(input={}) {
 const a=cleanAnswers(input);
 const person={self:"본인",child:"대상 자녀",parent:"대상 부모님",household:"지원받을 가구"}[a.role]||"지원받을 분";
 const list=[
 {key:"role",title:"누구를 위한 혜택인가요?",why:"지원받을 사람을 구분합니다. 신청하는 본인의 정보를 가족에게 적용하지 않아요.",options:Object.entries(ROLES)},
 {key:"purpose",title:"어떤 도움이 필요한가요?",why:"찾는 지원 분야만 선택해도 후보를 볼 수 있어요. 가족관계나 경제 정보를 입력할 필요는 없습니다.",options:Object.entries(PURPOSES)},
 {key:"region",title:person+"의 거주 시도는 어디인가요?",why:"혜택을 찾는 대상의 거주 지역입니다. 부모님 혜택에 신청하는 자녀의 주소를 대신 넣지 않아요. 상세 주소는 받지 않습니다.",subject:a.role==="household"?"household":"beneficiary",options:GUIDED_REGIONS.map(x=>[x,x])}];
 if(typeof a.region==="string" && BFMatch.DISTRICTS[a.region].length)list.push({key:"district",title:person+"의 시·군·구는 어디인가요?",why:"같은 시·도 안의 다른 시·군·구 안내를 거르는 데만 사용해요. 상세 주소는 받지 않습니다.",subject:a.role==="household"?"household":"beneficiary",options:BFMatch.DISTRICTS[a.region].map(x=>[x,x])});
 if(a.purpose==="birth") {
  list.push({key:"stage",title:"출산 전인가요, 출산 후인가요?",why:"출산 전·후 관련 안내를 구분하는 데 사용해요. 정확한 출생일은 받지 않습니다.",options:[["expecting","임신 중·출산 예정"],["born","출산 후"]]});
  if(a.stage==="born") list.push({key:"months",title:"대상 아이는 생후 몇 개월인가요?",why:"아이의 월령을 바탕으로 관련 안내를 찾습니다. 보호자의 나이를 아이에게 적용하지 않아요.",max:240});
  list.push({key:"order",title:"대상 아이는 몇 번째 자녀인가요?",why:"출생 순서 관련 안내를 확인하기 위한 선택 정보입니다. 지급 대상 여부를 확정하지는 않아요.",min:1,max:20},
   {key:"children",title:"자녀는 모두 몇 명인가요?",why:"자녀 수와 출생 순서는 따로 보관합니다. 모르면 건너뛰어도 돼요.",max:20},
   {key:"care",title:"현재 양육 상황을 알려주실 수 있나요?",why:"양육 상황과 혼인 상태를 동일하게 판단하지 않아요. 한부모·조손 관련 안내를 찾는 데만 사용합니다.",options:[["together","부모가 함께 양육"],["single","한부모가 양육"],["grandparent","조부모가 양육"],["other","기타"]]});
  if(a.care==="single") list.push({key:"recognized",title:"한부모가족 지원대상 인정을 받았나요?",why:"혼자 양육한다는 사실과 기관의 지원대상 인정은 다릅니다. 현재 이 답변만으로 자격을 판정하지 않아요.",options:[["yes","인정받음"],["pending","신청 중"],["no","인정받지 않음"]]});
 } else if(a.purpose) {
  if(a.role!=="household")list.push({key:"age",title:person+"의 만 나이는 얼마인가요?",why:"혜택을 받을 한 사람의 나이입니다. 다른 가족의 나이를 대신 적용하지 않아요. 모르면 건너뛸 수 있습니다.",subject:"beneficiary",max:120});
  if(a.purpose==="elder") {
   if(a.role!=="household")list.push({key:"cohabitation",title:person+"의 거주 형태는 어떤가요?",why:"실제 생활 상황을 구분합니다. 함께 산다는 이유로 같은 소득 산정 가구라고 확정하지 않아요.",subject:"beneficiary",options:[["alone","혼자"],["spouse","배우자"],["children","자녀"],["other","기타"]]});
   list.push({key:"need",title:"어떤 도움이 가장 필요한가요?",why:"진단명이나 의료기록 없이 필요한 지원 종류만 선택할 수 있어요.",subject:"search_intent",options:[["daily","식사·이동 등 일상 돌봄"],["medical","의료비·건강 관리"],["living","생활비"],["housing","주거"]]});
  }
 }
 const detail=(key,title,why,subject="beneficiary")=>({key,title,why,subject,options:DETAIL_OPTIONS[key]});
 if(a.purpose==="housing")list.push(
  detail("housingNeed","주거와 관련해 어떤 도움이 필요한가요?","필요한 지원 종류를 구분합니다. 주택 소유나 소득을 입력하지 않아도 후보를 볼 수 있어요.","search_intent"),
  detail("tenure",person+"의 현재 거주 형태는 어떤가요?","현재 거주 형태만 묻습니다. 전세·월세 거주를 무주택 증명으로 판단하지 않으며, 다른 가족의 주택 소유 여부도 추정하지 않아요.",a.role==="household"?"household":"beneficiary"));
 if(a.purpose==="living")list.push(detail("livingNeed","어떤 생활비 지원이 필요한가요?","원하는 지원 종류만 선택합니다. 위기 사유나 소득·자산 금액은 지금 묻지 않아요.","search_intent"));
 if(a.purpose==="work") {
  list.push(detail("workNeed","취업·창업과 관련해 어떤 도움이 필요한가요?","지원 종류에 맞는 안내를 먼저 찾습니다. 실업급여 등 개별 제도의 수급 조건을 판정하지는 않아요.","search_intent"));
  if(a.role!=="household")list.push(detail("workState",person+"의 현재 활동 상황은 어떤가요?","선택한 한 사람의 상황입니다. 재학과 근무가 겹치는 등 맞는 항목이 없으면 건너뛰어도 됩니다. 고용보험 가입 여부를 대신 판단하지 않아요."));
 }
 // About the person, whatever the topic: the account page saves these, and they only reorder results.
 if(a.role!=="household") {
  const extra=[
   detail("marriage",person+"의 혼인 상태는 어떤가요?","신혼·미혼으로 나뉘는 안내를 구분하는 데 써요. 선택 정보이며 건너뛰어도 됩니다."),
   detail("workState",person+"의 현재 활동 상황은 어떤가요?","취업 준비·재직 등으로 나뉘는 안내를 구분하는 데 써요. 고용보험 가입 여부를 대신 판단하지 않아요."),
   detail("schooling",person+"의 학업 상태는 어떤가요?","재학·졸업 여부로 나뉘는 안내를 구분하는 데만 써요. 학교명과 성적은 묻지 않아요.")];
  for(const q of extra)if(!list.some(x=>x.key===q.key))list.push(q);
 }
 if(a.purpose==="medical")list.push(detail("medicalNeed","건강·의료 분야에서 어떤 도움이 필요한가요?","진단명·장애 등록·의료기록을 받지 않고 필요한 도움만 구분합니다.","search_intent"));
 if(a.purpose==="education") {
  if(a.role!=="household")list.push(detail("educationStage",person+"의 교육 단계는 어떻게 되나요?","혜택을 받을 학습자의 단계입니다. 부모의 학력이나 나이를 자녀에게 적용하지 않아요."));
  list.push(detail("educationNeed","어떤 교육 지원을 찾으시나요?","학비·장학금·학습비 등 필요한 지원 종류만 선택합니다. 학교명과 성적은 지금 묻지 않아요.","search_intent"));
 }
 return list.map(q=>NEED_KEYS.includes(q.key)||q.key==="district"||q.key==="region"?{...q,multi:true}:q);
}
function targetProfile(input) {
 const a=cleanAnswers(input),topics={birth:["결혼·출산·육아"],elder:["복지·생활","보험·연금"],housing:["주거·부동산"],living:["복지·생활"],work:["취업·창업"],medical:["건강·의료"],education:["교육·장학"]};
 const out={interests:topics[a.purpose]||[]};
 if(typeof a.region==="string") out.region=a.region;
 if(a.purpose!=="birth" && a.age!==undefined) out.age=a.age;
 if(a.role==="self" && a.children!==undefined) out.children=a.children;
 return BFMatch.cleanProfile(out);
}
function guidedCandidates(rows,input,query="") {
 const a=cleanAnswers(input),key=String(query).toLowerCase().replace(/[^가-힣a-z0-9]/g,"");
 if(!a.purpose && !key) return [];
 const profile=targetProfile(a);
 return rows.flatMap(row=>{
  const fields=row.fields||{},text=Object.values(fields).join(" "),keyed=text.toLowerCase().replace(/[^가-힣a-z0-9]/g,"");
  if(key && !keyed.includes(key)) return [];
  const match=BFMatch.rankCandidate(row,profile);
  if(key) {match.score+=1;match.reasons.push("검색어 관련 안내");}
  const add=(terms,reason)=>{if(terms.some(word=>text.includes(word))) {match.score+=2;match.reasons.push(reason);}};
  if(a.purpose && Array.isArray(row.topics) && row.topics.includes(PURPOSE_FIELD_NAME[a.purpose])) {match.score+=4;match.reasons.push(PURPOSES[a.purpose]+" 분야");}
  if(a.stage==="expecting") add(["임신","임산부","출산"],"출산 전 관련 안내");
  if(a.stage==="born") add(["출산","양육","아동","육아"],"출산 후 관련 안내");
  if(a.care==="single") add(["한부모"],"한부모 양육 관련 안내 · 자격 확인 필요");
  if(a.care==="grandparent") add(["조손"],"조손 양육 관련 안내 · 자격 확인 필요");
  if(a.purpose==="elder" && needList(a.need).includes("daily")) add(["돌봄","요양"],"일상 돌봄 관련 안내");
  if(a.purpose==="elder" && needList(a.need).includes("medical")) add(["의료","건강"],"의료·건강 관련 안내");
  for(const [field,values] of Object.entries(INTENT_TERMS)) {
   for(const picked of needList(a[field])) {
    const terms=values[picked];
    if(terms) add(terms,DETAIL_OPTIONS[field].find(([value])=>value===picked)[1]+" 관련 안내 · 자격 확인 필요");
   }
  }
  // Answers about the person's situation reorder candidates; they are kept apart from the relevance score.
  return match.score>0?[{...match,fit:BFMatch.situationFit(row,a).score,assessment:"확인 필요"}]:[];
 }).sort((a,b)=>b.score+b.fit-a.score-a.fit||a.row.id.localeCompare(b.row.id));
}
function cleanFamilies(value) {
 if(!value || value.version!==1 || !Array.isArray(value.families)) throw new Error("INVALID_FAMILIES");
 return value.families.slice(0,50).map(item=>{
  if(!item || typeof item.id!=="string" || !/^[a-zA-Z0-9-]{1,80}$/.test(item.id)) throw new Error("INVALID_FAMILY_ID");
  const name=cleanName(item.name);
  const answers=cleanAnswers(item.answers);
  return {id:item.id,...(name?{name}:{}),answers};
 });
}
function cleanName(value) { return typeof value==="string"?value.trim().slice(0,20):""; }
function semanticParams(input,query="") {
 const a=cleanAnswers(input),params=new URLSearchParams();
 if(query)params.set("q",query);
 if(a.purpose)params.set("purpose",a.purpose);
 // Only explicitly supported search intents leave the browser, never profile answers.
 const field=SEARCH_INTENT_FIELDS[a.purpose];
 if(field && !Array.isArray(a[field]) && INTENT_TERMS[field][a[field]])params.set("intent",a[field]);
 return params;
}
function semanticCandidates(rows,input,hits) {
 const records=new Map(rows.map(row=>[row.id,row]));
 const local=new Map(guidedCandidates(rows,input).map(match=>[match.row.id,match]));
 return hits.flatMap(hit=>{
  const row=records.get(hit.record_id);if(!row)return [];
  const match=local.get(row.id)||BFMatch.rankCandidate(row,targetProfile(input));
  const fit=BFMatch.situationFit(row,cleanAnswers(input)).score;
  return [{...match,fit,score:hit.cosine*10+Math.min(match.score,5)+fit,evidence:hit,
   reasons:["설명 문장 의미 검색",...match.reasons],assessment:"확인 필요"}];
 }).sort((a,b)=>b.score-a.score||a.row.id.localeCompare(b.row.id));
}
const LIST_STEP=6,LIST_LIMIT=20;
// "대전" for one province, "대전·세종" for several.
const regionLabel=value=>needList(value).map(name=>SHORT_REGIONS[name]||name).join("·");
const SHORT_REGIONS={"서울특별시":"서울","부산광역시":"부산","대구광역시":"대구","인천광역시":"인천","전남광주통합특별시":"전남광주","대전광역시":"대전","울산광역시":"울산","세종특별자치시":"세종","경기도":"경기","강원특별자치도":"강원","충청북도":"충북","충청남도":"충남","전북특별자치도":"전북","경상북도":"경북","경상남도":"경남","제주특별자치도":"제주"};
// Facts about one person never carry over to another person.
const PERSON_FIELDS=["groups","age","region","district","tenure","workState","educationStage","marriage","schooling","cohabitation","care","recognized","stage","months","order","children"];
const NUMBER_FIELDS=["age","months","order","children"];
// One condition changed on the screen. An empty value means "not entered".
function updateAnswers(answers,key,value) {
 const before=cleanAnswers(answers),next={...before},empty=value===""||value===undefined||value===null;
 if(empty)delete next[key];else next[key]=NUMBER_FIELDS.includes(key)?Number(value):value;
 if(key==="role" && before.role && !empty && before.role!==value)for(const field of PERSON_FIELDS)delete next[field];
 if(key==="region" && JSON.stringify(before.region)!==JSON.stringify(next.region))delete next.district;
 if(key==="purpose" && before.purpose!==next.purpose)for(const field of Object.keys(next))if(!["role","purpose","region","district","age","groups",...PROFILE_FIELDS].includes(field))delete next[field];
 return cleanAnswers(next);
}
// Split candidates into this region's programs, central ones, ones whose region needs checking and hidden ones.
// Everything runs in the browser; the person's answers apply to every list, the region only to the first.
// Work24 training search; the person picks region and course there (no answers are sent).
const TRAINING_URL="https://www.work24.go.kr/hr/a/a/1100/trnnCrsInf.do";
function listResults(rows,input,hits,query="") {
 const answers=cleanAnswers(input),region=answers.region;
 const found=hits?semanticCandidates(rows,input,hits):guidedCandidates(rows,input,query);
 const lists={local:[],national:[],other:[],hidden:[]};
 for(const item of found) {
  if(BFMatch.excludedBy(item.row,answers))lists.hidden.push(item);
  else if(region && BFMatch.regionStatus(item.row,region,pickDistrict(item.row,answers))==="same")lists.local.push(item);
  else if(item.row.review_group==="national_candidate")lists.national.push(item);
  else lists.other.push(item);
 }
 // One card per program: another source's copy is linked from it. A shown copy outranks a hidden one,
 // and a copy still listed by its source outranks one that is gone.
 const twins=BFMatch.programTwins(rows),taken=new Set();
 const claim=item=>{
  if(taken.has(item.row.id))return false;
  item.also=twins.get(item.row.id)||[];
  for(const row of [item.row,...item.also])taken.add(row.id);
  return true;
 };
 for(const name of ["local","national","other","hidden"]) {
  const kept=new Set([...lists[name]].sort((a,b)=>Boolean(a.row.source_missing)-Boolean(b.row.source_missing)).filter(claim));
  lists[name]=lists[name].filter(item=>kept.has(item));
 }
 // Too few local ones: add this region's own programs in the same field, after the search results.
 if(hits && region && answers.purpose && lists.local.length<LIST_LIMIT) {
  const topics=targetProfile(input).interests;
  for(const item of guidedCandidates(rows,input)) {
   if(lists.local.length>=LIST_LIMIT)break;
   if(BFMatch.regionStatus(item.row,region,pickDistrict(item.row,answers))!=="same" ||
      !BFMatch.namedForTopics(item.row,topics) || BFMatch.excludedBy(item.row,answers) || !claim(item))continue;
   lists.local.push(item);
  }
 }
 // The selected district's own programs come first; relevance order is kept otherwise.
 if(answers.district)lists.local.sort((a,b)=>needList(answers.district).includes(BFMatch.recordDistrict(b.row))-needList(answers.district).includes(BFMatch.recordDistrict(a.row)));
 // Programs whose single dated application period is over are set apart, not dropped: a date read from the
 // text can be last year's round of a program that comes back, so the person can still open them.
 lists.passed=[];
 const today=todayKst();
 for(const name of ["local","national","other"]) {
  lists.passed.push(...lists[name].filter(item=>applyPassed(item.row,today)).map(item=>({...item,origin:name})));
  lists[name]=lists[name].filter(item=>!applyPassed(item.row,today));
 }
 // Hidden ones keep their real number so the button does not understate them.
 for(const name of ["local","national","other"])lists[name]=lists[name].slice(0,LIST_LIMIT);
 return lists;
}
// A single dated application period that ended. Free-text deadlines are not read, so this is only a hint.
const todayKst=()=>new Date(Date.now()+9*3600*1000).toISOString().slice(0,10);
const applyPassed=(row,today=todayKst())=>Boolean(row.apply_end) && row.apply_end<today;
// When to apply, from fields the server read out of the free-text deadline. A date range is this year's
// period as written by the source, so it is worded as a period, not as "open now".
function timingTag(row,today=todayKst()) {
 const short=value=>value.slice(2).replace(/-/g,".");
 if(row.apply_end) {
  if(row.apply_end<today)return {text:"신청 기간 지남 · "+short(row.apply_end)+" 종료",kind:"passed"};
  if(row.apply_start>today)return {text:"신청 기간 "+short(row.apply_start)+" ~ "+short(row.apply_end),kind:"soon"};
  return {text:"신청 기간 ~"+short(row.apply_end)+"까지",kind:"open"};
 }
 if(row.apply_kind==="always")return {text:"상시 신청",kind:"always"};
 if(row.apply_kind==="none")return {text:"별도 신청 없음",kind:"always"};
 if(row.apply_kind==="cycle" && row.apply_text)return {text:"신청 시기 "+row.apply_text,kind:"cycle"};
 return null;
}
// The label on a card: where it applies, or why it needs a second look.
function cardTags(row,list,input) {
 const answers=cleanAnswers(input);
 if(list==="local") {
  const written=String((row.fields||{}).district||"");
  const district=BFMatch.recordDistrict(row)||(written && !/교육청$|^-$/.test(written)?written:"");
  return [district||regionLabel(answers.region)+" 전체"];
 }
 if(list==="national")return ["전국"];
 const age=BFMatch.ageNote(row,answers.age,answers.role);
 if(list==="hidden") {
  const reason=BFMatch.excludedBy(row,answers);
  const notes={gone:"원본 목록에서 오래 확인되지 않은 안내",region:BFMatch.regionNote(row,answers.region,pickDistrict(row,answers)),age,stage:"다른 교육 단계 안내",group:"다른 대상 안내",business:"사업자·기업 대상 안내"};
  return [notes[reason]].filter(Boolean);
 }
 const known=BFMatch.recordRegion(row);
 return [BFMatch.regionNote(row,answers.region,pickDistrict(row,answers))||(!answers.region && known?SHORT_REGIONS[known]:"지역 조건 확인 필요")];
}
const TILE_LABELS={housing:"주거",living:"생활비",finance:"금융·대출",birth:"출산·육아",work:"일자리·창업",medical:"건강·의료",education:"교육·장학",elder:"돌봄·생활",youth:"청년",other:"기타"};
const CHIP_LABELS={groups:"해당 상황",role:"대상",region:"지역",district:"시·군·구",age:"나이",housingNeed:"필요한 도움",tenure:"거주 형태",livingNeed:"필요한 도움",workNeed:"필요한 도움",workState:"활동 상황",marriage:"혼인 상태",schooling:"학업 상태",medicalNeed:"필요한 도움",educationStage:"교육 단계",educationNeed:"필요한 도움",need:"필요한 도움",cohabitation:"함께 사는 형태",stage:"출산 전·후",months:"생후 개월 수",order:"몇째 자녀",children:"자녀 수",care:"양육 상황",recognized:"한부모 인정"};
// Shown as empty chips when missing; the rest appear under "add a condition".
const CORE_FIELDS=["groups","role","region","district","age","housingNeed","livingNeed","workNeed","medicalNeed","educationNeed","need","stage"];
// Add or replace one person from the account form. Answers saved earlier stay unless the person changes.
function saveFamily(families,entry) {
 const old=families.find(x=>x.id===entry.id),before=old?.answers||{};
 const changedPerson=before.role && entry.role && before.role!==entry.role;
 const answers=changedPerson?{}:{...before};
 for(const key of ["role","region","district","age",...PROFILE_FIELDS]) {
  if(!Object.hasOwn(entry,key))continue;
  if(entry[key]===""||entry[key]===undefined)delete answers[key];else answers[key]=key==="age"?Number(entry[key]):entry[key];
 }
 if(Object.hasOwn(entry,"groups")) {if(Array.isArray(entry.groups)&&entry.groups.length)answers.groups=entry.groups;else delete answers.groups;}
 const saved=cleanFamilies({version:1,families:[{id:entry.id,name:entry.name,answers}]})[0];
 const next=old?families.map(x=>x.id===entry.id?saved:x):[...families,saved];
 if(next.length>50)throw new Error("LIMIT");
 return next;
}
function familySummary(family) {
 const a=family.answers;
 const place=a.region?regionLabel(a.region)+(a.district?" "+a.district:""):"";
 // Without a nickname the role is the title, so the summary does not repeat it.
 return [family.name&&ROLES[a.role],place,a.age===undefined?"":"만 "+a.age+"세"].filter(Boolean).join(" · ")||"지역·나이 미입력";
}
// Search for a saved person: their facts replace the current ones. Only the search topic carries over.
function applyFamily(current,family) {
 const now=cleanAnswers(current);
 if(!now.purpose)return cleanAnswers(family);
 const topic=Object.fromEntries(Object.entries(now).filter(([key])=>key==="purpose"||key==="need"||key.endsWith("Need")));
 return cleanAnswers({...family,...topic});
}
function conditions(input) {
 const answers=cleanAnswers(input),asked=questions(answers);
 // A saved person can bring an age before a topic is chosen; show it so it can be seen and removed.
 if(answers.age!==undefined && !asked.some(q=>q.key==="age"))asked.push({key:"age",title:"지원받을 분의 만 나이는 얼마인가요?",why:"혜택을 받을 한 사람의 나이입니다. 다른 가족의 나이를 대신 적용하지 않아요.",max:120});
 asked.push({key:"groups",title:"해당하는 상황이 있나요?",multi:true,options:GROUP_OPTIONS,
  why:"지원받을 분이나 그 가구에 해당하는 것을 모두 골라 주세요. 고르지 않은 대상만을 위한 안내는 숨겨요. 이 답은 서버로 보내지 않아요. 계속 쓰려면 마이페이지에 저장하세요."});
 return asked.filter(q=>q.key!=="purpose").map(q=>{
  const value=answers[q.key],option=q.options?.find(([key])=>key===value);
  const text=value===undefined?"":q.multi?q.options.filter(([key])=>needList(value).includes(key)).map(([,label])=>label).join(", "):option?option[1]:q.key==="age"?"만 "+value+"세":q.key==="months"?"생후 "+value+"개월":q.key==="order"?value+"번째":value+"명";
  return {...q,label:CHIP_LABELS[q.key],value,text,core:CORE_FIELDS.includes(q.key)};
 });
}
function initializeGuided() {
 const root=document.getElementById("guided-search");if(!root) return;
 const el=id=>document.getElementById(id),make=(tag,text,cls)=>{const node=document.createElement(tag);if(text!==undefined) node.textContent=text;if(cls) node.className=cls;return node;};
 const button=(text,cls,action)=>{const node=make("button",text,cls);node.type="button";node.addEventListener("click",action);return node;};
 let answers={},query=root.dataset.query||"",records=null,loadVersion=0,renderVersion=0;
 let lists=null,shown={},showHidden=false,showPassed=false,note="",housingTab="programs",housingData=null,showEnded=false;
 const cache=new Map();

 function apply(key,value) {
  answers=updateAnswers(answers,key,value);
  drawConditions();search();
 }
 const NO_CHOICE={region:"전국 전체",district:"시·군·구 전체"};
 function focusField(key) {
  const panel=el("sidebar-panel");panel.open=true;
  const node=document.querySelector('#condition-form [data-key="'+key+'"]');
  if(node){node.scrollIntoView({block:"nearest"});node.focus();}
 }
 // The side panel holds every condition as a form control; a change applies at once.
 // Several choices: the chosen ones pile up as removable labels; the list opens under them.
 const openLists=new Set();
 function tagField(item) {
  const box=make("div",undefined,"side-field tag-field"),picked=needList(item.value),names=new Map(item.options);
  const title=make("span",item.label,"side-label");box.append(title);
  const tags=make("div",undefined,"tag-row");
  for(const value of picked) {
   const tag=make("span",undefined,"tag"),remove=button("×","tag-remove",()=>apply(item.key,picked.filter(x=>x!==value)));
   remove.setAttribute("aria-label",names.get(value)+" 선택 해제");tag.append(make("span",names.get(value)),remove);tags.append(tag);
  }
  const opener=button(picked.length?"+ 추가":"선택하기","tag-add",()=>{if(openLists.has(item.key))openLists.delete(item.key);else openLists.add(item.key);drawConditions();});
  opener.dataset.key=item.key;opener.setAttribute("aria-expanded",String(openLists.has(item.key)));tags.append(opener);
  box.append(tags);
  if(openLists.has(item.key)) {
   const list=make("div",undefined,"tag-list");
   const all=item.options.filter(([value])=>value!=="none").map(([value])=>value);
   if(item.key==="district")list.append(button("전체 선택","tag-all",()=>apply(item.key,all)),button("모두 해제","tag-all",()=>apply(item.key,[])));
   for(const [value,text] of item.options) {
    const line=make("label",undefined,"side-check"),input=make("input");
    input.type="checkbox";input.checked=picked.includes(value);
    input.addEventListener("change",()=>{
     const now=new Set(picked);if(input.checked)now.add(value);else now.delete(value);
     if(item.key==="groups"){if(value==="none"&&input.checked){now.clear();now.add("none");}else now.delete("none");}
     apply(item.key,[...now]);
    });
    line.append(input,make("span",text));list.append(line);
   }
   box.append(list);
  }
  if(item.key==="groups")box.append(make("p",item.why,"field-help"));
  return box;
 }
 function sideField(item) {
  const box=make("div",undefined,"side-field"),id="side-"+item.key;
  if(item.multi)return tagField(item);
  const label=make("label",item.label);label.htmlFor=id;box.append(label);
  if(item.options) {
   const select=make("select");select.id=id;select.dataset.key=item.key;
   const none=make("option",NO_CHOICE[item.key]||"선택 안 함");none.value="";select.append(none);
   for(const [value,text] of item.options){const option=make("option",text);option.value=value;select.append(option);}
   select.value=item.value===undefined?"":item.value;
   select.addEventListener("change",()=>apply(item.key,select.value));box.append(select);
  } else {
   const input=make("input");input.id=id;input.dataset.key=item.key;input.type="number";input.min=String(item.min||0);input.max=String(item.max);
   input.step="1";input.inputMode="numeric";if(item.value!==undefined)input.value=String(item.value);
   input.addEventListener("change",()=>apply(item.key,input.value));box.append(input);
  }
  return box;
 }
 function drawSidebar(list) {
  const focused=document.activeElement?.dataset?.key,form=el("condition-form");
  form.replaceChildren(...list.map(sideField));
  if(focused){const node=form.querySelector('[data-key="'+focused+'"]');if(node)node.focus();}
 }
 function drawConditions() {
  const list=conditions(answers);
  el("headline").textContent=query?"‘"+query+"’ 검색 결과":
   (()=>{const need=list.find(c=>c.label==="필요한 도움" && c.text && !needList(c.value).every(v=>v==="other"));return need?(needList(need.value).length>2?"선택한 도움":need.text)+" 지원을 찾아요":answers.purpose?TILE_LABELS[answers.purpose]+" 지원을 찾아요":"어떤 지원을 찾아볼까요?";})();
  el("purpose-tiles").replaceChildren(...Object.entries(TILE_LABELS).map(([value,label])=>{
   const tile=button(label,"tile",()=>apply("purpose",answers.purpose===value?"":value));
   tile.dataset.field=PURPOSE_FIELD_NAME[value];
   tile.setAttribute("aria-pressed",String(answers.purpose===value));return tile;
  }));
  // The chips only summarise what is set; the side panel is where conditions are changed.
  const chips=[];
  for(const item of list.filter(c=>c.value!==undefined)) {
   const chip=make("span",undefined,"chip");
   const edit=button(undefined,"chip-edit",()=>focusField(item.key));edit.append(make("span",item.label+" "),make("strong",item.text));
   const clear=button("×","chip-clear",()=>apply(item.key,""));clear.setAttribute("aria-label",item.label+" 조건 지우기");
   chip.append(edit,clear);chips.push(chip);
  }
  el("condition-chips").replaceChildren(...chips);
  drawSidebar(list);
 }
 async function search() {
  const version=++renderVersion,status=el("guided-results-status");
  lists=null;showHidden=false;showPassed=false;shown={local:LIST_STEP,national:LIST_STEP,other:LIST_STEP,hidden:LIST_STEP,passed:LIST_STEP};
  el("result-lists").replaceChildren();
  if(!answers.purpose && !query) {status.textContent="지원 분야를 고르거나 검색해 보세요. 조건은 입력하지 않아도 돼요.";return;}
  if(answers.purpose==="housing" && housingTab==="notices") {drawNoticesOnly();return;}
  if(answers.purpose==="housing")el("result-lists").replaceChildren(housingTabs());
  status.textContent="관련 안내를 찾고 있어요.";
  try {
   if(!records) {const response=await fetch("/api/catalog",{credentials:"omit",cache:"no-cache"});if(!response.ok) throw new Error("catalog");records=(await response.json()).records;}
   if(version!==renderVersion) return;
   let hits=null;note="";
   try {
    // Only public search terms and a broad purpose leave the browser; family answers stay here.
    const key=String(semanticParams(answers,query));
    let semantic=cache.get(key);
    if(!semantic) {
     const response=await fetch("/api/semantic?"+key,{credentials:"omit",cache:"no-store"});
     if(!response.ok)throw new Error("semantic");
     semantic=await response.json();cache.set(key,semantic);
    }
    hits=semantic.results;
    if(!semantic.coverage.complete)note="새로 바뀐 일부 제도는 아직 검색에 반영되지 않았어요.";
   } catch {note="지금은 단어가 일치하는 방식으로 찾았어요.";}
   if(version!==renderVersion)return;
   lists=listResults(records,answers,hits,query);drawResults();
  } catch {if(version===renderVersion) status.textContent="목록을 불러오지 못했습니다. 입력한 조건은 남아 있어요. 다시 시도해 주세요.";}
 }
 function card(item,list) {
  const {row,evidence}=item,f=row.fields,node=make("article",undefined,"benefit-card");
  if(Array.isArray(row.topics)&&row.topics.length)node.dataset.field=row.topics[0];
  const tags=make("div",undefined,"card-tags");
  for(const tag of cardTags(row,list==="passed"?item.origin:list,answers))tags.append(make("span",tag,"card-tag "+list+(list==="local" && !tag.endsWith(" 전체")?" district":"")));
  const fit=list==="hidden"?null:BFMatch.situationFit(row,answers).label;
  if(fit)tags.append(make("span",fit,"card-tag fit"));
  if(row.source_missing)tags.append(make("span","원본에서 확인 안 됨","card-tag missing"));
  const timing=timingTag(row);
  if(timing)tags.append(make("span",timing.text,"card-tag timing "+timing.kind));
  const head=make("h3"),link=make("a",f.name||"제도 안내");link.href="/benefit?"+new URLSearchParams({id:row.id});head.append(link);
  node.append(tags,head,make("p",f.summary||f.benefit||"설명 미확인","card-summary"),make("div",f.agency||"기관 미확인","meta"));
  for(const other of item.also||[]) {
   const twin=make("a",(other.source==="gov24"?"정부24":"복지로")+" 안내도 보기","card-twin");
   twin.href="/benefit?"+new URLSearchParams({id:other.id});node.append(twin);
  }
  if(evidence)node.append(proof(row,evidence));
  return node;
 }
 function proof(row,evidence) {
  const pieces=evidence.evidences||[evidence],box=make("details",undefined,"card-proof");
  box.append(make("summary","검색 근거"));
  const labels={target:"지원 대상",criteria:"선정 기준",benefit:"지원 내용",summary:"제도 소개"};
  for(const piece of pieces)box.append(make("h4",labels[piece.field]||"원문 항목: "+piece.field),make("p",piece.text));
  const output=make("div");output.setAttribute("role","status");
  const summarize=button("근거 요약 보기 · 로컬 AI","secondary",async()=>{
   summarize.disabled=true;output.replaceChildren(make("p","원문에서 관련 문구를 고르고 있어요."));
   try {
    const payload={...Object.fromEntries(semanticParams(answers,query)),id:row.id,chunk_ids:pieces.map(x=>x.chunk_id)};
    const response=await fetch("/api/evidence-summary",{method:"POST",headers:{"Content-Type":"application/json"},credentials:"omit",body:JSON.stringify(payload)});
    const value=await response.json();
    if(!response.ok)throw new Error("summary");
    output.replaceChildren(make("p",value.notice));
    if(!value.quotes.length)output.append(make("p","질문에 답할 근거가 부족합니다. 지원 종류나 질문을 구체화하고 원문을 확인해 주세요."));
    for(const quote of value.quotes)output.append(make("h4",labels[quote.field]||"원문 근거"),make("blockquote",quote.quote));
   } catch {output.replaceChildren(make("p","요약을 사용할 수 없습니다. 위의 원문 근거를 확인해 주세요."));}
   finally {summarize.disabled=false;}
  });
  box.append(summarize,output);return box;
 }
 function section(name,title,moreText) {
  const items=lists[name],node=make("section",undefined,"result-section");node.id="list-"+name;
  node.append(make("h2",title));
  const grid=make("div",undefined,"grid");for(const item of items.slice(0,shown[name]))grid.append(card(item,name));
  node.append(grid);
  if(!items.length)node.append(make("p","지금 조건에서 찾은 안내가 없어요. 자격 미충족 판정은 아니에요.","meta"));
  const left=items.length-Math.min(shown[name],items.length);
  if(left)node.append(button(moreText+" · 남은 "+left+"건","more-button",()=>{shown[name]+=LIST_STEP;drawResults();}));
  return node;
 }
 // Housing: support programs and recruiting notices share one place. The notices come from /api/housing.
 function housingTabs() {
  const bar=make("div",undefined,"tabs");bar.setAttribute("role","group");bar.setAttribute("aria-label","주거 안내 종류");
  for(const [id,label] of [["programs","지원 제도"],["notices","모집 공고"]]) {
   const tab=button(label,"tab",()=>{housingTab=id;if(id==="notices")drawNoticesOnly();else if(lists)drawResults();else search();});
   tab.setAttribute("aria-pressed",String(housingTab===id));bar.append(tab);
  }
  return bar;
 }
 function noticePanel() {
  const box=make("div",undefined,"notice-panel");
  const draw=()=>{
   const shown=visibleNotices(housingData.notices,{region:answers.region||"",showEnded},kstToday());
   const head=make("div",undefined,"notice-head"),line=make("label",undefined,"side-check"),check=make("input");
   check.type="checkbox";check.checked=showEnded;check.addEventListener("change",()=>{showEnded=check.checked;draw();});
   line.append(check,make("span","마감된 공고도 보기"));
   head.append(make("strong",shown.length+"건 · "+(answers.region?regionLabel(answers.region):"전국")+(showEnded?"":" · 마감 제외")),line);
   const grid=make("div",undefined,"grid");
   if(!shown.length)grid.append(make("p","조건에 맞는 공고가 없어요. 지역을 바꾸거나 마감된 공고 보기를 켜 보세요.","meta"));
   grid.append(...shown.map(({n,state})=>housingCard(n,state)));
   box.replaceChildren(head,grid,make("p",housingData.notice,"meta"));
  };
  if(housingData)draw();
  else {
   box.append(make("p","공고를 불러오는 중이에요.","meta"));
   fetch("/api/housing",{credentials:"omit",cache:"no-store"}).then(r=>{if(!r.ok)throw new Error("housing");return r.json();})
    .then(value=>{housingData=value;if(box.isConnected)draw();})
    .catch(()=>box.replaceChildren(make("p","공고를 읽지 못했어요. 잠시 뒤 다시 시도해 주세요.","meta")));
  }
  return box;
 }
 function drawNoticesOnly() {el("guided-results-status").textContent="";el("result-lists").replaceChildren(housingTabs(),noticePanel());}
 function drawResults() {
  const parts=[],region=answers.region;
  el("guided-results-status").textContent=note;
  if(answers.purpose==="housing")parts.push(housingTabs());
  if(answers.purpose==="work") {
   const link=make("a","국민내일배움카드 훈련과정 찾기 (고용24)","link-button secondary");
   link.href=TRAINING_URL;link.target="_blank";link.rel="noopener noreferrer";parts.push(link);
  }
  if(region)parts.push(section("local",regionLabel(region)+(answers.district?" "+needList(answers.district).join("·"):"")+"에서 받는 안내","우리 지역 안내 더 보기"));
  else {
   const hint=make("div",undefined,"region-hint");
   hint.append(make("p","지역을 입력하면 내가 사는 곳의 안내를 먼저 보여 드려요. 입력하지 않아도 전국 안내는 보여요."),button("지역 입력","",()=>focusField("region")));
   parts.push(hint);
  }
  parts.push(section("national","전국 안내","전국 안내 더 보기"));
  if(lists.other.length)parts.push(section("other",region?"지역 확인이 필요한 안내":"지역별 안내","안내 더 보기"));
  if(lists.passed.length) {
   const toggle=button(showPassed?"신청 기간이 지난 안내 닫기":"신청 기간이 지난 안내 "+lists.passed.length+"건 보기","hidden-button",()=>{showPassed=!showPassed;drawResults();el("passed-toggle").focus();});
   toggle.id="passed-toggle";toggle.setAttribute("aria-expanded",String(showPassed));parts.push(toggle);
   if(showPassed)parts.push(section("passed","신청 기간이 지난 안내","지난 안내 더 보기"));
  }
  if(lists.hidden.length) {
   const toggle=button(showHidden?"숨긴 안내 닫기":"숨긴 안내 "+lists.hidden.length+"건 보기","hidden-button",()=>{showHidden=!showHidden;drawResults();el("hidden-toggle").focus();});
   toggle.id="hidden-toggle";toggle.setAttribute("aria-expanded",String(showHidden));parts.push(toggle);
   if(showHidden)parts.push(section("hidden","숨긴 안내","숨긴 안내 더 보기"));
  }
  parts.push(make("p","관련 있는 안내를 모은 것이며 자격 충족을 뜻하지 않아요. 신청 전에 공식 안내를 확인하세요.","meta"));
  el("result-lists").replaceChildren(...parts);
 }
 // Saved people are managed on the account screen; here they can only be picked to search for.
 function closeFamily() {loadVersion++;el("family-unlock-form").reset();el("family-options").replaceChildren();el("family-quick").classList.add("hidden");}
 const familyMessage=text=>{el("family-quick-message").textContent=text;};
 const stored=()=>sessionStorage.getItem(FAMILY_KEY)||localStorage.getItem(FAMILY_KEY);
 let wanted=null;
 function openFamily() {
  closeFamily();el("family-quick").classList.remove("hidden");
  let saved=null;
  try {saved=stored();} catch {familyMessage("브라우저 저장소를 사용할 수 없습니다.");}
  el("family-unlock-form").classList.toggle("hidden",!saved);
  familyMessage(saved?"":"저장한 가족이 없어요. 계정 화면에서 먼저 등록해 주세요.");
  if(saved)el("family-unlock-password").focus();
 }
 function pick(family) {answers=applyFamily(answers,family.answers);closeFamily();drawConditions();search();}
 el("use-family").addEventListener("click",openFamily);
 el("close-family").addEventListener("click",closeFamily);
 el("family-unlock-form").addEventListener("submit",async event=>{
  event.preventDefault();const version=++loadVersion,submit=event.submitter;submit.disabled=true;
  try {
   const families=cleanFamilies(await BFVault.decrypt(JSON.parse(stored()),el("family-unlock-password").value));
   if(version!==loadVersion)return;
   el("family-unlock-form").reset();el("family-unlock-form").classList.add("hidden");familyMessage("");
   const asked=families.find(x=>x.id===wanted);wanted=null;
   if(asked)return pick(asked);
   el("family-options").replaceChildren(...families.map(family=>button((family.name||ROLES[family.answers.role]||"이름 없음")+" · "+familySummary(family),"option",()=>pick(family))));
  } catch {if(version===loadVersion)familyMessage("암호가 다르거나 저장 정보가 손상되었습니다.");}
  finally {submit.disabled=false;}
 });
 function reset() {
  answers={};query="";wanted=null;
  el("search-input").value="";closeFamily();drawConditions();search();
 }
 el("search-form").addEventListener("submit",event=>{event.preventDefault();query=el("search-input").value.trim().slice(0,200);drawConditions();search();});
 el("reset-conditions").addEventListener("click",reset);
 el("open-sidebar").addEventListener("click",()=>{const first=document.querySelector("#condition-form [data-key]");el("sidebar-panel").open=true;(first||el("sidebar-panel")).scrollIntoView({block:"nearest"});first?.focus();});
 if(window.matchMedia("(max-width:900px)").matches)el("sidebar-panel").open=false;
 el("search-input").value=query;
 el("guided-controls").disabled=false;drawConditions();search();
 // The account screen links here with a random profile ID, never with the person's details.
 const linked=/^#family=([a-zA-Z0-9-]{1,80})$/.exec(location.hash);
 if(linked) {wanted=linked[1];history.replaceState(null,"",location.pathname+location.search);openFamily();}
}
if(typeof module!=="undefined"&&module.exports) module.exports={TRAINING_URL,regionLabel,cleanAnswers,questions,targetProfile,guidedCandidates,semanticParams,semanticCandidates,cleanFamilies,updateAnswers,listResults,cardTags,applyPassed,timingTag,conditions,saveFamily,familySummary,applyFamily};
if(typeof document!=="undefined") initializeGuided();
