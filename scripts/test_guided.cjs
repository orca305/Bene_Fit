"use strict";
const assert=require("node:assert/strict");
const {cleanAnswers,questions,targetProfile,guidedCandidates,semanticParams,semanticCandidates,cleanFamilies,updateAnswers,listResults,cardTags,conditions,saveFamily,familySummary,applyFamily}=require("../web/guided.js");
const match=require("../web/app.js");
const ids=list=>list.map(x=>x.row.id);
const vault=require("../web/profile_crypto.js");
async function main() {
 assert.equal(semanticParams({purpose:"housing",housingNeed:"repair",age:72,region:"대전",tenure:"own",role:"parent"}).toString(),"purpose=housing&intent=repair");
 assert.equal(semanticParams({purpose:"living",livingNeed:"energy",children:2}).toString(),"purpose=living&intent=energy");
 assert.equal(semanticParams({purpose:"housing",housingNeed:"other"}).toString(),"purpose=housing");
 assert.equal(semanticParams({purpose:"medical",medicalNeed:"cost",housingNeed:"rent"}).toString(),"purpose=medical");
 assert.equal(semanticParams({purpose:"living",housingNeed:"repair"},"요금").get("intent"),null);
 assert.deepEqual(cleanAnswers({age:"",months:null,children:0,order:0,income:999,region:"unknown"}),{children:0});
 const general=questions({});assert.ok(general.every(q=>!q.required));
 assert.ok(!general.some(q=>q.key==="age"));
 const expected={housing:["housingNeed","tenure"],living:["livingNeed"],work:["workNeed","workState"],medical:["medicalNeed"],education:["educationStage","educationNeed"]};
 for(const [purpose,keys] of Object.entries(expected)) {
  const qs=questions({role:"child",purpose});
  assert.ok(keys.every(key=>qs.some(q=>q.key===key)),purpose);
  assert.ok(qs.every(q=>!q.required));
  assert.ok(qs.find(q=>q.key==="age").title.includes("대상 자녀"));
  assert.ok(!qs.some(q=>["income","assets","diagnosis","birthdate"].includes(q.key)));
 }
 assert.ok(!questions({role:"household",purpose:"work"}).some(q=>["age","workState"].includes(q.key)));
 assert.ok(!questions({role:"household",purpose:"education"}).some(q=>["age","educationStage"].includes(q.key)));
 assert.ok(!questions({role:"household",purpose:"elder"}).some(q=>["age","cohabitation"].includes(q.key)));
 assert.deepEqual(cleanAnswers({role:"household",purpose:"work",age:40,workState:"employed",workNeed:"training",medicalNeed:"cost"}),{role:"household",purpose:"work",workNeed:"training"});
 assert.deepEqual(cleanAnswers({purpose:"housing",tenure:"own",housingNeed:"unknown",stage:"born",months:6}),{purpose:"housing",tenure:"own"});
 assert.ok(!Object.hasOwn(cleanAnswers({purpose:"birth",stage:"expecting",months:6,age:35}),"months"));
 assert.ok(!Object.hasOwn(cleanAnswers({purpose:"birth",care:"together",recognized:"yes"}),"recognized"));
 const child=questions({role:"child",purpose:"birth",stage:"born",care:"single"});
 assert.ok(child.some(q=>q.key==="months"));assert.ok(child.some(q=>q.key==="recognized"));
 assert.ok(!questions({purpose:"birth",care:"together"}).some(q=>q.key==="recognized"));
 assert.ok(!questions({purpose:"birth",stage:"expecting"}).some(q=>q.key==="months"));
 const parent=questions({role:"parent",purpose:"elder"});
 assert.ok(parent.some(q=>q.key==="cohabitation") && parent.some(q=>q.key==="need"));
 assert.ok(!parent.some(q=>["income","assets","debt","recognized"].includes(q.key)));
 assert.ok(!Object.hasOwn(targetProfile({role:"child",purpose:"birth",age:35,months:6}),"age"));
 assert.equal(targetProfile({role:"parent",purpose:"elder",age:72}).age,72);
 const rows=[
 {id:"birth",fields:{name:"출산 지원",category:"출산",summary:"안내"}},
 {id:"single",fields:{name:"한부모 육아 지원",category:"육아"}},
 {id:"care",fields:{name:"노인 생활 돌봄",category:"생활지원"}}
 ];
 assert.deepEqual(guidedCandidates(rows,{}),[]);
 const minimal=guidedCandidates(rows,{purpose:"birth"});
 assert.ok(minimal.length && minimal.every(x=>x.assessment==="확인 필요"));
 assert.ok(minimal.some(x=>x.row.id==="single"));
 assert.ok(guidedCandidates(rows,{purpose:"birth",care:"single"}).find(x=>x.row.id==="single").reasons.some(x=>x.includes("한부모")));
 assert.ok(guidedCandidates(rows,{},"출산").length);
 const housingRows=[{id:"deposit",fields:{name:"전세 보증금 지원",category:"주거"}},{id:"rent",fields:{name:"청년 월세 지원",category:"주거"}}];
 assert.equal(guidedCandidates(housingRows,{purpose:"housing",housingNeed:"rent"})[0].row.id,"rent");
 assert.equal(guidedCandidates(housingRows,{purpose:"housing",housingNeed:"deposit"})[0].row.id,"deposit");
 assert.ok(guidedCandidates(housingRows,{purpose:"housing",tenure:"own"}).every(x=>x.assessment==="확인 필요"));
 const semantic=semanticCandidates(rows,{role:"child",purpose:"birth",age:35,months:6},[
  {record_id:"birth",cosine:0.8,text:"출산 후 지원",field:"target"},{record_id:"missing",cosine:0.9}]);
 assert.equal(semantic.length,1);assert.equal(semantic[0].row.id,"birth");
 assert.equal(semantic[0].evidence.text,"출산 후 지원");assert.equal(semantic[0].assessment,"확인 필요");
 {
  const local=(id,region,extra={})=>({id,source:"welfare-local",fields:{name:id+" 지원",category:"주거",region,...extra}});
  const gov=(id,agency,extra={})=>({id,source:"gov24",fields:{name:id+" 지원",category:"주거",agency,...extra}});
  const rows=[local("home","대전광역시"),local("away","서울특별시"),local("move","충청남도",{summary:"귀농 귀촌 세대"}),
   local("plan","충청남도",{target:"전입 예정인 청년"}),local("resident","충청남도",{criteria:"전입일부터 1년 이상 거주한 세대, 결혼이주여성"}),
   gov("campus","대구광역시",{target:"전국 대학(원)생"}),gov("anyone","대구광역시",{target:"거주지 제한 없음"}),gov("neighbors","대구광역시",{target:"관내 주민 누구나"}),
   gov("govhome","대전광역시 유성구"),gov("govaway","부산광역시"),gov("corp","부산광역시시설공단"),gov("office","대구광역시교육청"),
   gov("short","서울올림픽기념국민체육진흥공단"),gov("nation","보건복지부"),gov("blank",""),
   {id:"central",source:"welfare-central",fields:{name:"중앙 지원",category:"주거",agency:"부산광역시"}}];
  const status=Object.fromEntries(rows.map(row=>[row.id,match.regionStatus(row,"대전광역시")]));
  assert.deepEqual(status,{home:"same",away:"other",move:"moving",plan:"moving",resident:"other",campus:"open",anyone:"open",neighbors:"other",
   govhome:"same",govaway:"other",corp:"unknown",office:"unknown",short:"unknown",nation:"unknown",blank:"unknown",central:"unknown"});
  assert.ok(rows.every(row=>match.regionStatus(row,undefined)==="unfiltered" && match.regionStatus(row,"unknown")==="unfiltered"));
  // Local bodies resolved by the server from their owning government.
  const owned=(id,agency,org_type,org_region,extra={},org_places=[])=>({...gov(id,agency,extra),org_type,org_region,org_places});
  const body=(id,extra,places)=>owned(id,"원주문화재단","지방출자_출연기관","강원특별자치도",{name:id,...extra},places);
  const local_bodies=[body("resident",{target:"관내 주소를 둔 학생"}),body("district",{target:"원주시 소재 단체"},["원주시"]),
   body("stem",{target:"원주 내 문화예술인"},["원주시"]),body("province",{target:"강원특별자치도 내 기업"}),
   body("plain",{target:"만성질환자"},["원주시"]),body("busline",{target:"시내버스 이용자"}),
   owned("ownname","원주시문화재단","지방출자_출연기관","강원특별자치도",{target:"원주시문화재단 회원"},["원주시"]),
   body("요금 감면",{name:"체육시설 이용요금 감면",target:"시민 및 장애인"}),
   owned("school","강원특별자치도교육청","교육청","강원특별자치도",{target:"다문화 학생"}),
   owned("nearby","대전문화재단","지방출자_출연기관","대전광역시",{target:"대전 시민"}),owned("bad","어떤재단","지방출자_출연기관","없는도")];
  assert.deepEqual(local_bodies.map(row=>match.regionStatus(row,"대전광역시")),
   ["other","other","other","other","agency","agency","agency","agency","other","same","unknown"]);
  assert.ok(match.regionNote(local_bodies[4],"대전광역시").includes("이용 조건 확인 필요"));
  assert.equal(match.splitByFit(local_bodies.map(row=>({row})),{region:"대전광역시"}).hidden.length,5);
  assert.equal(match.recordRegion({...local_bodies[0],source:"welfare-central"}),null);
  // Merged and renamed provinces, including answers saved before the change.
  for(const old of ["광주광역시","전라남도"]) {
   assert.equal(cleanAnswers({region:old}).region,"전남광주통합특별시");
   assert.equal(match.cleanProfile({region:old}).region,"전남광주통합특별시");
   assert.equal(match.regionStatus(local("m","전남광주통합특별시"),old),"same");
  }
  assert.equal(match.regionStatus(local("g","강원도"),"강원특별자치도"),"same");
  assert.equal(match.normalizeRegion("constructor"),"constructor");
  const split=match.splitByFit(rows.map(row=>({row})),{region:"대전광역시"});
  assert.deepEqual(split.hidden.map(x=>x.row.id),["away","resident","neighbors","govaway"]);assert.equal(split.shown.length+split.hidden.length,rows.length);
  assert.ok(match.regionNote(rows.find(row=>row.id==="away"),"대전광역시").includes("서울특별시"));
  assert.equal(match.regionNote(rows[0],"대전광역시"),null);
  // This region, central programs, programs to check and hidden ones are listed separately.
  const withCentral=[...rows,{id:"ministry",source:"welfare-central",review_group:"national_candidate",fields:{name:"주거 중앙",category:"주거"}}];
  const hits=["away","govaway","nation","home","corp","move","ministry"].map((record_id,i)=>({record_id,cosine:0.9-i*0.1}));
  const split3=listResults(withCentral,{purpose:"housing",region:"대전광역시"},hits);
  assert.deepEqual(ids(split3.hidden).sort(),["away","govaway"]);
  assert.deepEqual(ids(split3.national),["ministry"]);
  assert.ok(ids(split3.local).includes("home") && ["nation","corp","move"].every(id=>ids(split3.other).includes(id)));
  // A short local list is filled with this region's programs from the same field only.
  const extra=[...rows,local("homehousing","대전광역시",{name:"주거 임대 지원"}),local("homeother","대전광역시",{name:"문화 행사",category:"문화"}),local("homemention","대전광역시",{name:"장학금",summary:"주거 임대 가정 우대",category:"주거"})];
  const filled=listResults(extra,{purpose:"housing",region:"대전광역시"},[{record_id:"nation",cosine:0.5}]);
  assert.deepEqual(ids(filled.local),["homehousing"]);
  assert.equal(filled.local[0].reasons.some(x=>x.includes("검색 근거")),false);
  assert.equal(listResults(extra,{region:"대전광역시"},[]).local.length,0);
  // Without a region nothing is excluded for it, and the central list is still shown.
  const open=listResults(withCentral,{purpose:"housing"},hits);
  assert.deepEqual([open.local.length,open.hidden.length,ids(open.national)],[0,0,["ministry"]]);
  assert.equal(open.other.length,6);
  // Each list holds at most twenty; hidden ones are all counted.
  const many=Array.from({length:30},(_,i)=>({id:"n"+i,source:"welfare-central",review_group:"national_candidate",fields:{name:"주거 "+i}}));
  assert.equal(listResults(many,{purpose:"housing"},many.map((row,i)=>({record_id:row.id,cosine:0.9-i*0.001}))).national.length,20);
  const far=many.map(row=>({...row,source:"welfare-local",review_group:undefined,fields:{name:row.fields.name,region:"서울특별시"}}));
  assert.equal(listResults(far,{purpose:"housing",region:"대전광역시"},far.map(row=>({record_id:row.id,cosine:0.5}))).hidden.length,30);
  assert.deepEqual(cardTags(rows[0],"local",{region:"대전광역시"}),["대전 전체"]);
  assert.deepEqual(cardTags(withCentral.at(-1),"national",{region:"대전광역시"}),["전국"]);
  assert.deepEqual(cardTags(rows[1],"hidden",{region:"대전광역시"}),["다른 지역 안내 · 서울특별시"]);
  assert.deepEqual(cardTags(rows[1],"other",{}),["서울"]);
 }
 {
  // Stated limits: one window only.
  for(const [text,window] of [["만 65세 이상 어르신",[65,120]],["19~39세 청년",[19,39]],["만 19세부터 39세까지",[19,39]],
   ["19세 이상 39세 이하",[19,39]],["만 18세 이상 만 45세 미만",[18,44]],["40세 미만",[0,39]],["49세 초과",[50,120]],
   ["19~39세 청년(19세~39세)",[19,39]],["65세 이상, 장애인은 65세 미만",null],["18세 이후 보호 종료",null],["3세대 가구",null],
   ["2026년 지원",null],["연령 0~120세",null],["",null]]) assert.deepEqual(match.textAgeWindow(text),window,text);
  const gov=(id,target,low,high,extra={})=>({id,source:"gov24",fields:{name:id,target,...extra},source_condition_codes:{JA0110:low,JA0111:high}});
  const welfare=(id,target,life_stage)=>({id,source:"welfare-local",fields:{name:id,target,life_stage}});
  assert.deepEqual(match.ageWindow(gov("elder","만 65세 이상 어르신",65,120)),[65,120]);
  assert.deepEqual(match.ageWindow(gov("youth","19~39세 청년",19,39)),[19,39]);
  assert.deepEqual(match.ageWindow(welfare("old","65세 이상","노년")),[65,120]);
  assert.deepEqual(match.ageWindow(gov("steps","모두 충족 ○ 거주자 ○ 70세 이상",70,120)),[70,120]);
  for(const row of [gov("code differs","만 65세 이상",18,120),gov("no code","만 65세 이상",null,null),
   gov("family","5세 이하 아동의 부모",0,5),gov("alternative","65세 이상 또는 장애인",65,120),
   gov("military","19~39세 청년, 제대군인은 가산",19,39),gov("military benefit","19~39세 청년",19,39,{benefit:"군 복무 기간 인정"}),
   gov("groups","○ 장기요양 등급자 ○ 만성질환 어르신 (만 75세 이상)",75,120),
   gov("early onset","만 60세 이상인 자(초로기 치매환자도 선정가능)",60,120),gov("no limit","65세 이상, 중증장애인(나이 제한 없음)",65,120),
   gov("disabled too","65세 이상 어르신 및 장애인",65,120),gov("two benefits","거주자에게 생활비, 65세 이상인 자에게 수당",65,120),
   gov("체육시설 이용요금 감면","65세 이상",65,120),welfare("stage differs","65세 이상","청년,노년"),
   welfare("birth stage","19~39세","임신 · 출산"),welfare("no stage","65세 이상",undefined)])
   assert.equal(match.ageWindow(row),null,row.id);
  const elder=gov("elder","만 65세 이상 어르신",65,120),youth=gov("youth","19~39세 청년",19,39);
  assert.deepEqual([30,63,64,80,undefined].map(age=>match.ageOutside(elder,age)),[true,true,false,false,false]);
  assert.deepEqual([17,18,40,41].map(age=>match.ageOutside(youth,age)),[true,false,false,true]);
  assert.equal(match.ageNote(elder,30),"나이 조건이 다른 안내 · 만 65세 이상");
  assert.equal(match.ageNote(youth,70),"나이 조건이 다른 안내 · 만 19~39세");
  assert.equal(match.ageNote(youth,30),null);
  const home={id:"home",source:"welfare-local",fields:{name:"주거 임대 어르신",region:"대전광역시",target:"65세 이상",life_stage:"노년",category:"주거"}};
  const away={id:"away",source:"welfare-local",fields:{name:"주거",region:"서울특별시",target:"65세 이상",life_stage:"노년"}};
  const central={...gov("central elder","만 65세 이상 어르신",65,120),review_group:"national_candidate"};
  const rows=[elder,youth,home,away,central],hits=rows.map((row,i)=>({record_id:row.id,cosine:0.9-i*0.1}));
  // The nationwide list takes every condition except the region.
  const young=listResults(rows,{role:"self",purpose:"housing",region:"대전광역시",age:30},hits);
  assert.deepEqual(ids(young.hidden).sort(),["away","central elder","elder","home"]);
  assert.deepEqual([ids(young.other),young.national.length,young.local.length],[["youth"],0,0]);
  assert.deepEqual(ids(listResults(rows,{role:"self",purpose:"housing",region:"대전광역시",age:70},hits).national),["central elder"]);
  assert.deepEqual(cardTags(central,"hidden",{role:"self",purpose:"housing",age:30}),["나이 조건이 다른 안내 · 만 65세 이상"]);
  assert.equal(match.hiddenLabel({region:1,age:2}),"다른 지역 1건, 나이 조건 2건");
  // Age is ignored where it is not the beneficiary's own: households and birth searches.
  for(const input of [{role:"household",purpose:"housing",age:30},{role:"self",purpose:"birth",age:30}])
   assert.equal(listResults(rows,input,hits).hidden.length,0);
 }
 {
  // Districts narrow one province; anything uncertain stays visible.
  const local=(id,district,target="주민",extra={})=>({id,source:"welfare-local",fields:{name:id,region:"대전광역시",district,target,...extra}});
  const gov=(id,agency,target="주민",extra={})=>({id,source:"gov24",fields:{name:id,agency,target},...extra});
  const rows=[local("mine","유성구"),local("theirs","중구"),local("province",undefined),local("office","대전광역시교육청"),
   local("commute","중구","관내 사업장 소상공인"),local("student","중구","관내 고등학교 재학생"),local("both","중구","중구·유성구 주민"),
   local("moving","중구","전입 예정자"),local("fee","중구","주민",{name:"체육시설 이용요금 감면"}),
   gov("govtheirs","대전광역시 동구"),gov("govprovince","대전광역시"),
   gov("corp","대전서구시설관리공단","서구 거주자",{org_type:"지방공기업",org_region:"대전광역시",org_places:["서구"]}),
   gov("corpopen","대전서구문화원","누구든 신청",{org_type:"지방출자_출연기관",org_region:"대전광역시",org_places:["서구"]})];
  assert.deepEqual(rows.map(row=>match.regionStatus(row,"대전광역시","유성구")),
   ["same","other","same","same","nearby","nearby","same","moving","nearby","other","same","other","nearby"]);
  assert.ok(rows.every(row=>match.regionStatus(row,"대전광역시")==="same"));
  assert.ok(rows.every(row=>match.regionStatus(row,"대전광역시","강남구")==="same"));
  assert.equal(match.regionNote(rows[1],"대전광역시","유성구"),"다른 지역 안내 · 대전광역시 중구");
  assert.equal(match.regionNote(rows[4],"대전광역시","유성구"),"다른 시·군·구 · 이용 조건 확인 필요");
  // District programs that reach past the district stay, labelled.
  for(const [target,status] of [["대전시민","nearby"],["대전광역시민 대상","nearby"],["타 구민도 접종 가능","nearby"],["누구든지 구매 가능","nearby"],
   ["관내 주민 누구나","other"],["중구 구민 누구나","other"],["중구 주민","other"],["타 시에서 전입한 세대","other"]])
   assert.equal(match.regionStatus(local("w","중구",target),"대전광역시","유성구"),status,target);
  // A longer word that ends like the district name is not a mention.
  const near=(district,target)=>({id:"n",source:"welfare-local",fields:{name:"n",region:"경기도",district,target}});
  assert.equal(match.regionStatus(near("남양주시","남양주시 주민"),"경기도","양주시"),"other");
  assert.equal(match.regionStatus(near("남양주시","양주시·남양주시 주민"),"경기도","양주시"),"same");
  assert.equal(match.regionStatus(local("walk","중구","이동구간 지원"),"대전광역시","동구"),"other");
  // The same district name in another province is still another province.
  assert.equal(match.regionStatus(rows[1],"서울특별시","중구"),"other");
  // Merged districts in the data never exclude.
  assert.equal(match.regionStatus({id:"old",source:"welfare-local",fields:{name:"old",region:"인천광역시",district:"중구"}},"인천광역시","영종구"),"same");
  assert.equal(cleanAnswers({region:"대전광역시",district:"유성구"}).district,"유성구");
  for(const input of [{district:"유성구"},{region:"서울특별시",district:"유성구"},{region:"세종특별자치시",district:"중구"},{region:"대전광역시",district:"constructor"}])
   assert.ok(!Object.hasOwn(cleanAnswers(input),"district"));
  assert.equal(cleanAnswers({purpose:"housing",region:"대전광역시",district:"서구"}).district,"서구");
  assert.deepEqual(questions({region:"대전광역시"}).find(q=>q.key==="district").options.map(x=>x[0]),["대덕구","동구","서구","유성구","중구"]);
  assert.ok(!questions({region:"세종특별자치시"}).some(q=>q.key==="district"));
  assert.ok(!questions({}).some(q=>q.key==="district"));
  assert.ok(!semanticParams({purpose:"housing",region:"대전광역시",district:"서구"}).toString().includes("district"));
  const hits=rows.map((row,i)=>({record_id:row.id,cosine:0.9-i*0.01}));
  const result=listResults(rows,{purpose:"housing",region:"대전광역시",district:"유성구"},hits);
  assert.deepEqual(ids(result.hidden).sort(),["corp","govtheirs","theirs"]);
  assert.equal(result.local[0].row.id,"mine");
  assert.deepEqual(cardTags(rows[0],"local",{region:"대전광역시",district:"유성구"}),["유성구"]);
  assert.deepEqual(cardTags(rows[3],"local",{region:"대전광역시",district:"유성구"}),["대전 전체"]);
 }
 {
  // Editing one condition at a time keeps other people's facts from carrying over.
  const full={role:"self",purpose:"housing",region:"대전광역시",district:"서구",age:29,housingNeed:"rent",tenure:"monthly"};
  assert.deepEqual(updateAnswers(full,"role","parent"),{role:"parent",purpose:"housing",housingNeed:"rent"});
  assert.deepEqual(updateAnswers({purpose:"housing",age:29},"role","child"),{role:"child",purpose:"housing",age:29});
  assert.equal(updateAnswers(full,"role","").age,29);
  assert.deepEqual(updateAnswers(full,"region","서울특별시"),{role:"self",purpose:"housing",region:"서울특별시",age:29,housingNeed:"rent",tenure:"monthly"});
  assert.deepEqual(updateAnswers(full,"purpose","work"),{role:"self",purpose:"work",region:"대전광역시",district:"서구",age:29});
  assert.ok(!Object.hasOwn(updateAnswers(full,"purpose","birth"),"age"));
  assert.ok(!Object.hasOwn(updateAnswers(full,"age",""),"age"));
  assert.equal(updateAnswers(full,"age","41").age,41);
  assert.ok(!Object.hasOwn(updateAnswers(full,"age","999"),"age"));
  assert.deepEqual(updateAnswers({purpose:"birth",stage:"born",months:6},"stage","expecting"),{purpose:"birth",stage:"expecting"});
  const chips=conditions(full);
  assert.ok(chips.every(c=>c.label && c.key!=="purpose"));
  assert.deepEqual(chips.filter(c=>c.value!==undefined).map(c=>[c.label,c.text]),[["대상","나"],["지역","대전광역시"],["시·군·구","서구"],["나이","만 29세"],["필요한 도움","월세·주거비"],["거주 형태","월세"]]);
  assert.ok(conditions({purpose:"housing"}).filter(c=>!c.core).every(c=>c.key==="tenure"));
  for(const purpose of ["birth","elder","housing","living","work","medical","education"])
   assert.ok(conditions({role:"self",purpose,region:"대전광역시",stage:"born",care:"single"}).every(c=>c.label),purpose);
 }
 {
  // People are registered one at a time on the account screen.
  let people=saveFamily([],{id:"p1",name:"  첫째  ",role:"child",region:"대전광역시",district:"유성구",age:"7"});
  assert.deepEqual(people,[{id:"p1",name:"첫째",answers:{role:"child",region:"대전광역시",district:"유성구",age:7}}]);
  assert.equal(familySummary(people[0]),"자녀 · 대전 유성구 · 만 7세");
  people=saveFamily(people,{id:"p2",name:"",role:"parent",region:"",district:"",age:""});
  assert.deepEqual([people.length,people[1],familySummary(people[1])],[2,{id:"p2",answers:{role:"parent"}},"지역·나이 미입력"]);
  // Editing keeps other saved answers; a different person starts clean; emptied fields are removed.
  const saved=[{id:"p3",answers:{role:"self",purpose:"housing",tenure:"monthly",age:30,region:"대전광역시"}}];
  assert.deepEqual(saveFamily(saved,{id:"p3",name:"나",role:"self",region:"서울특별시",district:"",age:""})[0].answers,{role:"self",purpose:"housing",tenure:"monthly",region:"서울특별시"});
  assert.deepEqual(saveFamily(saved,{id:"p3",name:"",role:"child",region:"",district:"",age:"5"})[0].answers,{role:"child",age:5});
  assert.equal(saveFamily([],{id:"h",role:"household",age:"40",region:"",district:""})[0].answers.age,undefined);
  assert.equal(saveFamily([],{id:"n",name:"가".repeat(30),role:"self"})[0].name.length,20);
  assert.throws(()=>saveFamily(Array.from({length:50},(_,i)=>({id:"x"+i,answers:{}})),{id:"over",role:"self"}));
  assert.ok(!Object.hasOwn(cleanFamilies({version:1,families:[{id:"a",name:7,answers:{}}]})[0],"name"));
  // Picking a saved person replaces the person's facts and keeps only what is being searched.
  const current={role:"self",purpose:"housing",region:"서울특별시",age:40,housingNeed:"rent",tenure:"own"};
  assert.deepEqual(applyFamily(current,people[0].answers),{role:"child",purpose:"housing",region:"대전광역시",district:"유성구",age:7,housingNeed:"rent"});
  assert.deepEqual(applyFamily({},saved[0].answers),saved[0].answers);
  assert.equal(conditions(people[0].answers).find(c=>c.key==="age")?.text,"만 7세");
  assert.ok(!conditions({role:"child"}).some(c=>c.key==="age"));
 }
 const family={version:1,families:[{id:"child-1",answers:{role:"child",purpose:"birth",months:6}},{id:"parent-1",answers:{role:"parent",purpose:"elder",age:72}},
  {id:"self-1",answers:{role:"self",purpose:"housing",housingNeed:"rent",tenure:"monthly"}}]};
 const envelope=await vault.encrypt(family,"Synthetic-Family-Only-2026!");
 const loaded=cleanFamilies(await vault.decrypt(envelope,"Synthetic-Family-Only-2026!"));
 assert.equal(loaded[0].answers.months,6);assert.equal(loaded[1].answers.age,72);
 assert.equal(loaded[2].answers.housingNeed,"rent");assert.equal(loaded[2].answers.tenure,"monthly");
 assert.ok(!Object.hasOwn(loaded[0].answers,"age"));
 assert.throws(()=>cleanFamilies({version:1,families:[{id:"../bad"}]}));
 console.log("Guided questions, skipping, missing information, family separation and encrypted family storage: PASS");
}
main().catch(error=>{console.error(error);process.exitCode=1;});
