"use strict";
const assert=require("node:assert/strict");
const {cleanAnswers,questions,targetProfile,guidedCandidates,semanticParams,semanticCandidates,cleanFamilies,regionResults}=require("../web/guided.js");
const match=require("../web/app.js");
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
  assert.equal(match.splitByRegion(local_bodies.map(row=>({row})),"대전광역시").hidden.length,5);
  assert.equal(match.recordRegion({...local_bodies[0],source:"welfare-central"}),null);
  // Merged and renamed provinces, including answers saved before the change.
  for(const old of ["광주광역시","전라남도"]) {
   assert.equal(cleanAnswers({region:old}).region,"전남광주통합특별시");
   assert.equal(match.cleanProfile({region:old}).region,"전남광주통합특별시");
   assert.equal(match.regionStatus(local("m","전남광주통합특별시"),old),"same");
  }
  assert.equal(match.regionStatus(local("g","강원도"),"강원특별자치도"),"same");
  assert.equal(match.normalizeRegion("constructor"),"constructor");
  const split=match.splitByRegion(rows.map(row=>({row})),"대전광역시");
  assert.deepEqual(split.hidden.map(x=>x.row.id),["away","resident","neighbors","govaway"]);assert.equal(split.shown.length+split.hidden.length,rows.length);
  assert.ok(match.regionNote(rows.find(row=>row.id==="away"),"대전광역시").includes("서울특별시"));
  assert.equal(match.regionNote(rows[0],"대전광역시"),null);
  // Other regions leave the list; lower-ranked candidates fill it without jumping the relevance order.
  const hits=["away","govaway","nation","home","corp","move"].map((record_id,i)=>({record_id,cosine:0.9-i*0.1}));
  const filtered=regionResults(rows,{purpose:"housing",region:"대전광역시"},hits,3);
  assert.deepEqual(filtered.matches.map(x=>x.row.id).sort(),["corp","home","nation"]);
  assert.equal(filtered.hidden,2);
  assert.deepEqual(filtered.all.map(x=>x.row.id).sort(),["away","govaway","nation"]);
  // A short list is filled with this region's programs from the same field only.
  const extra=[...rows,local("homehousing","대전광역시",{name:"주거 임대 지원"}),local("homeother","대전광역시",{name:"문화 행사",category:"문화"}),local("homemention","대전광역시",{name:"장학금",summary:"주거 임대 가정 우대",category:"주거"})];
  const filled=regionResults(extra,{purpose:"housing",region:"대전광역시"},[{record_id:"nation",cosine:0.5}],5);
  assert.equal(filled.matches[0].row.id,"nation");
  assert.deepEqual(filled.matches.slice(1).map(x=>x.row.id),["homehousing"]);
  assert.ok(filled.matches.slice(1).every(x=>x.assessment==="확인 필요" && x.reasons[0]==="내 지역의 같은 분야 안내"));
  assert.equal(regionResults(extra,{region:"대전광역시"},[],5).matches.length,0);
  const open=regionResults(rows,{purpose:"housing"},hits,3);
  assert.equal(open.hidden,0);assert.deepEqual(open.matches.map(x=>x.row.id),open.all.map(x=>x.row.id));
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
