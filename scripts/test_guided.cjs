"use strict";
const assert=require("node:assert/strict");
const {regionLabel,cleanAnswers,questions,targetProfile,guidedCandidates,semanticParams,semanticCandidates,cleanFamilies,updateAnswers,listResults,cardTags,conditions,saveFamily,familySummary,applyFamily}=require("../web/guided.js");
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
 {// Several provinces: a list in screen order; districts only with exactly one province.
  const two=cleanAnswers({region:["세종특별자치시","대전광역시","대전광역시","없는곳"],district:"서구",purpose:"housing"});
  assert.deepEqual(two.region,["대전광역시","세종특별자치시"]);assert.ok(!("district" in two));
  assert.equal(cleanAnswers({region:["대전광역시","없는곳"],district:"서구"}).region,"대전광역시");
  assert.equal(cleanAnswers({region:["대전광역시"],district:"서구"}).district,"서구");
  assert.ok(!("region" in cleanAnswers({region:["없는곳"]})));
  assert.ok(questions({region:["대전광역시","세종특별자치시"]}).find(q=>q.key==="region").multi);
  assert.ok(!questions({region:["대전광역시","세종특별자치시"]}).some(q=>q.key==="district"));
  assert.deepEqual(updateAnswers({region:"대전광역시",district:"서구"},"region",["대전광역시","세종특별자치시"]).region,["대전광역시","세종특별자치시"]);
  assert.ok(!("district" in updateAnswers({region:"대전광역시",district:"서구"},"region",["대전광역시","세종특별자치시"])));
  const sejong={id:"s",source:"welfare-local",review_group:"regional_source",fields:{name:"세종 지원",region:"세종특별자치시",district:""}};
  assert.equal(match.regionStatus(sejong,["대전광역시","세종특별자치시"]),"same");
  assert.equal(match.regionStatus(sejong,["대전광역시","부산광역시"]),"other");
  assert.equal(match.regionStatus(sejong,"세종특별자치시"),"same");
  assert.equal(match.excludedBy(sejong,{region:["대전광역시","부산광역시"]}),"region");assert.equal(match.excludedBy(sejong,{region:["대전광역시","세종특별자치시"]}),null);
  const lists=listResults([sejong,{...sejong,id:"d",fields:{name:"대전 지원",region:"대전광역시"}},{...sejong,id:"b",fields:{name:"부산 지원",region:"부산광역시"}}],{purpose:"housing",region:["대전광역시","세종특별자치시"]},null,"지원");
  assert.deepEqual(lists.local.map(x=>x.row.id).sort(),["d","s"]);assert.deepEqual(lists.hidden.map(x=>x.row.id),["b"]);
  assert.equal(regionLabel(["대전광역시","세종특별자치시"]),"대전·세종");assert.equal(regionLabel("대전광역시"),"대전");
 }
 {const young={id:"y",source:"youth-center",fields:{name:"청년 지원",agency:"고용노동부"},age_window:[19,34],marriage:"single"};
  const shop={id:"s",fields:{name:"소상공인 재기지원"},audience:"business"};
  assert.equal(match.excludedBy(shop,{}),"business");assert.equal(match.excludedBy(shop,{workState:"employed"}),"business");
  assert.equal(match.excludedBy(shop,{workState:"self_employed"}),null);assert.equal(match.excludedBy(shop,{workState:["employed","self_employed"]}),null);
  assert.equal(match.excludedBy(shop,{workNeed:"business"}),null);assert.equal(match.excludedBy(shop,{workNeed:["startup"]}),null);assert.equal(match.excludedBy(shop,{workNeed:"job"}),"business");
  assert.match(match.hiddenLabel({business:3}),/사업자 대상 3건/);
  assert.equal(match.excludedBy(young,{age:50,role:"self"}),"age");assert.equal(match.excludedBy(young,{age:27,role:"self"}),null);
  assert.equal(match.situationFit(young,{marriage:"single"}).score,1.5);assert.equal(match.situationFit(young,{marriage:"married"}).score,-1.5);assert.equal(match.situationFit(young,{}).score,0);
  const job={...young,marriage:undefined,work_states:["employed"],school_states:["enrolled","other"]};
  assert.equal(match.situationFit(job,{workState:"employed"}).score,1.5);assert.equal(match.situationFit(job,{workState:"seeking"}).score,-1.5);
  assert.equal(match.situationFit(job,{workState:"other",schooling:"graduated"}).score,0,"a list that includes other penalises no one");}
 {const yq=questions({purpose:"youth",role:"self"}).map(q=>q.key);assert.ok(["marriage","workState","schooling"].every(k=>yq.includes(k)));
  assert.deepEqual(cleanAnswers({purpose:"youth",marriage:"single",schooling:"enrolled",income:1}),{purpose:"youth",marriage:"single",schooling:"enrolled"});
  assert.ok(!questions({purpose:"youth",role:"household"}).some(q=>q.key==="marriage"));}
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
  assert.deepEqual(updateAnswers(full,"purpose","work"),{role:"self",purpose:"work",region:"대전광역시",district:"서구",age:29,tenure:"monthly"});
  assert.ok(!Object.hasOwn(updateAnswers(full,"purpose","birth"),"age"));
  assert.ok(!Object.hasOwn(updateAnswers(full,"age",""),"age"));
  assert.equal(updateAnswers(full,"age","41").age,41);
  assert.ok(!Object.hasOwn(updateAnswers(full,"age","999"),"age"));
  assert.deepEqual(updateAnswers({purpose:"birth",stage:"born",months:6},"stage","expecting"),{purpose:"birth",stage:"expecting"});
  const chips=conditions(full);
  assert.ok(chips.every(c=>c.label && c.key!=="purpose"));
  assert.deepEqual(chips.filter(c=>c.value!==undefined).map(c=>[c.label,c.text]),[["대상","나"],["지역","대전광역시"],["시·군·구","서구"],["나이","만 29세"],["필요한 도움","월세·주거비"],["거주 형태","월세"]]);
  assert.ok(conditions({purpose:"housing"}).filter(c=>!c.core).every(c=>["tenure","marriage","workState","schooling"].includes(c.key)));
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
 {
  // A title naming one age group, agreeing with the source, excludes people far outside it.
  const gov=(name,codes,target="")=>({id:name,source:"gov24",fields:{name,target},source_condition_codes:codes?{JA0110:codes[0],JA0111:codes[1]}:{}});
  const welfare=(name,life_stage,target="")=>({id:name,source:"welfare-local",fields:{name,life_stage,target}});
  const youth=gov("청년 주택임차보증금 이자지원",[19,39],"무주택 세대주");
  assert.deepEqual(match.titleWindow(youth),[19,39]);
  assert.deepEqual([18,40,41,58].map(age=>match.ageOutside(youth,age)),[false,false,true,true]);
  assert.equal(match.ageNote(youth,58),"나이 조건이 다른 안내 · 만 19~39세");
  assert.deepEqual(match.titleWindow(gov("청년창업사관학교",null,"39세 이하인 자")),[0,39]);
  assert.deepEqual(match.titleWindow(gov("청년 창업",[19,39],"제대군인은 병역 기간 인정")),[19,45]);
  // A narrow source value never shuts out the group's usual ages.
  assert.deepEqual(match.titleWindow(gov("자립준비청년 정착금",[18,18])),[18,34]);
  assert.deepEqual(match.titleWindow(gov("입양아동 수당",[18,18])),[0,18]);
  assert.deepEqual(match.titleWindow(welfare("초등학생 구강건강 진료지원","아동")),[6,24]);
  assert.deepEqual(match.titleWindow(gov("우수고등학생 해외유학 장학금",[0,120],"고교 2, 3학년 재학생")),[6,24]);
  assert.equal(match.ageOutside(welfare("노인 목욕비 지원","노년"),30),true);
  // Childcare money stays for an adult searching for themselves, not for a search about their parent.
  const care=welfare("영유아 보육료 지원","영유아"),school=welfare("초등학생 구강건강 진료지원","아동");
  assert.deepEqual(["self",undefined,"parent","child"].map(role=>match.ageOutside(care,35,role)),[false,false,true,true]);
  assert.equal(match.ageOutside(care,72,"self"),true);
  assert.equal(match.ageOutside(school,35,"self"),true);
  assert.equal(match.excludedBy(care,{role:"parent",age:72}),"age");
  assert.equal(match.excludedBy(care,{role:"self",age:35}),null);
  // Far from the named group no stated limit is needed, unless someone else is named too.
  const walker=welfare("노인 보행기 지원",""),entry=welfare("초등학생 입학 지원","","초등학생 자녀 가정");
  assert.deepEqual([29,49,50,72].map(age=>match.ageOutside(walker,age,"self")),[true,true,false,false]);
  assert.equal(match.ageNote(walker,29,"self"),"나이 조건이 다른 안내 · 노년 대상");
  assert.deepEqual([35,59,60,72].map(age=>match.ageOutside(entry,age,"parent")),[false,false,true,true]);
  assert.equal(match.ageNote(entry,72,"parent"),"나이 조건이 다른 안내 · 아동·학생 대상");
  assert.deepEqual([8,14,59,72].map(age=>match.ageOutside(welfare("청년 월세 지원",""),age,"self")),[true,false,false,true]);
  const grant=target=>welfare("인재육성 장학금","",target);
  assert.deepEqual([59,60].map(age=>match.ageOutside(grant("관내 고등학교 2, 3학년 학생"),age,"parent")),[false,true]);
  for(const target of ["초·중·고 및 대학생","관내 시민 또는 시민의 자녀 중 고등학생","고등학교 졸업자","성적 우수 학생"])
   assert.equal(match.ageOutside(grant(target),72,"parent"),false,target);
  assert.equal(match.ageOutside(grant("주민등록을 둔 고등학생"),72,"parent"),true);
  for(const row of [welfare("초등학생 입학 지원","","조손가정 포함"),welfare("노인 부양 가족 지원",""),welfare("어르신봉양수당","","어르신을 모시는 세대주"),
    welfare("아동·노인 급식",""),welfare("노인 돌봄 지원","","65세 이상 또는 장애인"),welfare("청년·어르신 일자리","")])
   assert.deepEqual([29,72].map(age=>match.ageOutside(row,age,"self")),[false,false],row.fields.name+row.fields.target);
  for(const row of [gov("노인복지 민간단체 지원",[65,120]),gov("노인 장기요양 급여",[65,120]),gov("청년 일자리 장려금",[19,34]),gov("청년·신혼부부 주거",[19,39]),gov("청년 지원",[18,120]),gov("청년 지원",null),
   gov("청년 지원",[19,39],"중장년도 참여 가능"),gov("청년 정착",[19,39],"참여기업 모집"),welfare("어르신봉양수당","노년","어르신을 모시는 세대주"),
   welfare("초등학생 입학 축하금","아동","학부모 신청"),welfare("아동 급식","아동","저소득 가정"),welfare("노인 지원","노년,중장년"),
   gov("체육시설 청년 이용요금 감면",[19,39]),gov("아동·청소년 노인 지원",[0,18])])
   assert.equal(match.titleWindow(row),null,row.fields.name+row.fields.target);
 }
 {
  // Situation answers reorder results; only a clearly different school stage hides.
  const row=name=>({id:name,source:"welfare-local",fields:{name,target:"주민"}});
  const stage=(name,value)=>match.stageOutside(row(name),value);
  assert.deepEqual(["primary","secondary","university"].map(value=>stage("초등학생 학습 지원",value)),[false,true,true]);
  assert.deepEqual(["primary","secondary","university","preschool","adult"].map(value=>stage("초·중·고 교육비 지원",value)),[false,false,true,true,true]);
  assert.deepEqual(["university","secondary","adult"].map(value=>stage("대학생 등록금 지원",value)),[false,true,false]);
  for(const name of ["중학교 입학 준비금","고등학생 대학 진학 장학금","노인대학 운영","학교 밖 청소년 지원","장학금 지원"])
   assert.equal(stage(name,"primary"),false,name);
  assert.deepEqual(["secondary","university","primary"].map(value=>stage("고등·대학생 장학금",value)),[false,false,true]);
  assert.deepEqual(["primary","secondary","university"].map(value=>stage("중,고,대학생 장학금",value)),[true,false,false]);
  assert.equal(stage("대학 신입생 장학금","secondary"),false);
  assert.equal(stage("중·대형 면허 교육","primary"),false);
  assert.equal(stage("임산부 영유아 영양제 지원","secondary"),false);
  assert.deepEqual(match.situationFit(row("고·대학생 장학금"),{educationStage:"secondary"}),{score:1.5,label:"중·고등학생 관련"});
  assert.equal(stage("초등학생 학습 지원",undefined),false);
  assert.equal(stage("초등학생 학습 지원","other"),false);
  const answers={role:"self",purpose:"education",educationStage:"university"};
  assert.equal(match.excludedBy(row("초등학생 학습 지원"),answers),"stage");
  assert.deepEqual(cardTags(row("초등학생 학습 지원"),"hidden",answers),["다른 교육 단계 안내"]);
  assert.equal(match.hiddenLabel({region:0,age:0,stage:2}),"교육 단계 2건");
  assert.deepEqual(match.situationFit(row("청년 월세 지원"),{tenure:"monthly"}),{score:1.5,label:"월세 관련"});
  assert.equal(match.situationFit(row("전세 보증금 이자"),{tenure:"monthly"}).score,-1.5);
  assert.equal(match.situationFit(row("전월세 보증금 이자"),{tenure:"monthly"}).score,1.5);
  assert.deepEqual(match.situationFit(row("독거노인 안부 확인"),{cohabitation:"alone"}),{score:1.5,label:"혼자 사는 분 관련"});
  assert.equal(match.situationFit(row("독거노인 안부 확인"),{cohabitation:"children"}).score,-1.5);
  assert.equal(match.excludedBy(row("독거노인 안부 확인"),{cohabitation:"children"}),null);
  assert.deepEqual(match.situationFit(row("재직자 훈련"),{}),{score:0,label:null});
  const jobs=[row("재직자 취업 훈련"),row("미취업 청년 취업 훈련")];
  const order=value=>listResults(jobs,{role:"self",purpose:"work",workState:value},[{record_id:jobs[0].id,cosine:0.6},{record_id:jobs[1].id,cosine:0.6}]).other.map(x=>x.row.id);
  assert.equal(order("seeking")[0],"미취업 청년 취업 훈련");
  assert.equal(order("employed")[0],"재직자 취업 훈련");
 }
 {
  // The same program from two sources is one card; look-alikes stay apart.
  const gov=(id,name,agency)=>({id,source:"gov24",review_group:"unverified",fields:{name,agency,target:"주민"}});
  const local=(id,name,district,source="welfare-local")=>({id,source,fields:{name,region:"대전광역시",district,target:"주민"}});
  const rows=[gov("g1","대전 서구 청년 이사비 지원","대전광역시 서구"),local("w1","청년 이사비 지원사업","서구"),
   local("w2","청년 이사비 지원","중구"),gov("g2","희망저축Ⅰ","대전광역시"),local("w3","희망저축Ⅱ"),
   gov("g3","치매 검진","대전광역시"),gov("g4","치매 검진","대전광역시"),local("w4","치매 검진")];
  const twins=match.programTwins(rows);
  assert.deepEqual([...twins.keys()].sort(),["g1","w1"]);
  const hits=rows.map((row,i)=>({record_id:row.id,cosine:0.9-i*0.01}));
  const lists=listResults(rows,{purpose:"housing",region:"대전광역시",district:"서구"},hits);
  assert.deepEqual([ids(lists.local).includes("g1"),ids(lists.local).includes("w1")],[true,false]);
  assert.deepEqual(lists.local.find(x=>x.row.id==="g1").also.map(x=>x.id),["w1"]);
  assert.ok(![...lists.hidden,...lists.other].some(x=>x.row.id==="w1"));
  // A copy that left its source list gives way to the one still listed.
  const gone=[{...rows[0],source_missing:true},rows[1]];
  assert.deepEqual(ids(listResults(gone,{purpose:"housing",region:"대전광역시",district:"서구"},hits.slice(0,2)).local),["w1"]);
 }
 {
  // Programs reserved for one group hide only after the person says which groups apply.
  const row=(name,target="대상자")=>({id:name,source:"welfare-local",fields:{name,target}});
  for(const [name,group] of [["장애인 휠체어 수리","disabled"],["저소득 장애인 의료비","disabled"],["한부모가족 난방비","single_parent"],
    ["다문화가족 모국방문","multicultural"],["참전유공자 명예수당","veteran"],["북한이탈주민 정착 지원","defector"],["농업인 건강검진","farmer"]])
   assert.equal(match.reservedGroup(row(name)),group,name);
  for(const name of ["노인·장애인 급식","장애인 및 임산부 이동 지원","장애인가족 휴식 지원","장애인 활동지원사 처우개선","장애인 고용 장려금",
    "장애 발생 예방교육","장애인 자녀 교육비","장애인 지원인력 수당","신규 농업인 현장실습","다문화 및 외국인 운전교실","다문화·북한이탈주민 바우처","농어촌 버스 지원","청년 월세 지원","장애인 체육시설 이용료 감면"])
   assert.equal(match.reservedGroup(row(name)),null,name);
  assert.equal(match.reservedGroup(row("장애인 목욕비","65세 이상 노인 또는 장애인")),null);
  const wheel=row("장애인 휠체어 수리");
  assert.deepEqual([undefined,[],["disabled"],["veteran"],["none"],["veteran","disabled"]].map(groups=>match.excludedBy(wheel,{groups})),
   [null,null,null,"group","group",null]);
  assert.deepEqual(cardTags(wheel,"hidden",{purpose:"living",groups:["none"]}),["다른 대상 안내"]);
  assert.equal(match.hiddenLabel({region:0,age:0,group:3}),"다른 대상 3건");
  assert.deepEqual(match.situationFit(wheel,{groups:["disabled"]}),{score:1.5,label:"장애인 관련"});
  assert.deepEqual(cleanAnswers({groups:["veteran","bad","disabled"]}).groups,["disabled","veteran"]);
  assert.deepEqual(cleanAnswers({groups:["disabled","none"]}).groups,["none"]);
  assert.ok(!Object.hasOwn(cleanAnswers({groups:[]}),"groups") && !Object.hasOwn(cleanAnswers({groups:"disabled"}),"groups"));
  // Never saved with a family, never sent, and not carried to another person.
  assert.deepEqual(cleanFamilies({version:1,families:[{id:"g",answers:{role:"self",groups:["disabled"],marriage:"single",workState:"seeking",income:5}}]})[0].answers,{role:"self",groups:["disabled"],marriage:"single",workState:"seeking"});
  assert.ok(!semanticParams({purpose:"living",groups:["disabled"]}).toString().includes("disabled"));
  assert.ok(!Object.hasOwn(updateAnswers({role:"self",groups:["disabled"]},"role","parent"),"groups"));
  assert.deepEqual(updateAnswers({purpose:"living",groups:["disabled"]},"purpose","work").groups,["disabled"]);
  assert.ok(!Object.hasOwn(updateAnswers({groups:["disabled"]},"groups",""),"groups"));
  const chip=conditions({purpose:"living",groups:["disabled","veteran"]}).find(c=>c.key==="groups");
  assert.deepEqual([chip.label,chip.text,chip.multi,chip.core],["해당 상황","장애인, 국가보훈·유족",true,true]);
 }
 const family={version:1,families:[{id:"child-1",answers:{role:"child",purpose:"birth",months:6}},{id:"parent-1",answers:{role:"parent",purpose:"elder",age:72}},
  {id:"self-1",answers:{role:"self",purpose:"housing",housingNeed:"rent",tenure:"monthly"}}]};
 const envelope=await vault.encrypt(family,"Synthetic-Family-Only-2026!");
 const loaded=cleanFamilies(await vault.decrypt(envelope,"Synthetic-Family-Only-2026!"));
 assert.equal(loaded[0].answers.months,6);assert.equal(loaded[1].answers.age,72);
 assert.equal(loaded[2].answers.housingNeed,"rent");assert.equal(loaded[2].answers.tenure,"monthly");
 assert.ok(!Object.hasOwn(loaded[0].answers,"age"));
 assert.throws(()=>cleanFamilies({version:1,families:[{id:"../bad"}]}));
 {
  // The ten fields: a program the server tagged with the chosen field ranks even when its words do not match.
  const rows=[{id:"a",source:"gov24",fields:{name:"서민 대출 이자 지원"},topics:["finance","housing"]},{id:"b",source:"gov24",fields:{name:"농기계 임대"},topics:["other"]}];
  assert.deepEqual(ids(guidedCandidates(rows,{role:"self",purpose:"finance"})),["a"]);
  assert.deepEqual(ids(guidedCandidates(rows,{role:"self",purpose:"other"})),["b"]);
  for(const purpose of ["finance","youth","other"]) assert.ok(Array.isArray(questions({role:"self",purpose})), purpose);
  assert.equal(cleanAnswers({role:"self",purpose:"youth"}).purpose,"youth");
 }
 {
  // Several kinds of help can be chosen at once: one stays text, more become a list; unknown values drop out.
  assert.equal(cleanAnswers({purpose:"housing",housingNeed:["rent"]}).housingNeed,"rent");
  assert.deepEqual(cleanAnswers({purpose:"housing",housingNeed:["rent","deposit","rent","bad"]}).housingNeed,["rent","deposit"]);
  assert.equal(cleanAnswers({purpose:"housing",housingNeed:["bad"]}).housingNeed,undefined);
  assert.equal(semanticParams({purpose:"housing",housingNeed:["rent","deposit"]}).toString(),"purpose=housing");
  const rows=[{id:"rent",fields:{name:"월세 지원"}},{id:"deposit",fields:{name:"전세 보증금 지원"}},{id:"repair",fields:{name:"집수리 지원"}}];
  assert.deepEqual(ids(guidedCandidates(rows,{purpose:"housing",housingNeed:["rent","deposit"]})).sort(),["deposit","rent"]);
  const item=conditions({purpose:"housing",housingNeed:["rent","deposit"]}).find(c=>c.key==="housingNeed");
  assert.equal(item.text,"월세·주거비, 보증금·전세자금");
  assert.deepEqual(updateAnswers({purpose:"housing"},"housingNeed",["rent","public"]).housingNeed,["rent","public"]);
 }
 {
  // Several districts of the chosen province can be picked; names from another province are dropped.
  assert.equal(cleanAnswers({region:"대전광역시",district:["서구"]}).district,"서구");
  assert.deepEqual(cleanAnswers({region:"대전광역시",district:["서구","유성구","강남구"]}).district,["서구","유성구"]);
  assert.equal(cleanAnswers({district:["서구"]}).district,undefined);
  assert.equal(conditions({role:"self",purpose:"housing",region:"대전광역시",district:["서구","동구"]}).find(c=>c.key==="district").text,"동구, 서구");
 }
 {
  // A program whose single dated period is over is set apart, not dropped and not mixed in with open ones.
  const mk=(id,end)=>({id,source:"gov24",review_group:"national_candidate",fields:{name:"생활비 지원 "+id,summary:"생활비 지원",category:"생활안정"},...(end?{apply_end:end}:{})});
  const lists=listResults([mk("open","2999-01-01"),mk("old","2020-01-01"),mk("none")],{role:"self",purpose:"living"},null,"");
  assert.deepEqual(ids(lists.national).sort(),["none","open"]);
  assert.deepEqual(ids(lists.passed),["old"]);
  assert.equal(lists.passed[0].origin,"national");
 }
 console.log("Guided questions, skipping, missing information, family separation and encrypted family storage: PASS");
}
main().catch(error=>{console.error(error);process.exitCode=1;});
