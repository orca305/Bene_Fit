const assert=require("assert");
const {noticeState,noticePeriod,visibleNotices,kstToday,mapLink,noticeLink}=require("../web/housing.js");
const {listResults,applyPassed,timingTag}=require("../web/guided.js");
const {excludedBy,hiddenLabel}=require("../web/app.js");

const today="2026-12-02";
const base={status:"",starts:[],ends:[],regions:["대전광역시"],kind:"행복주택",districts:[],sources:["LH"],units:1};
assert.equal(noticeState({...base,starts:["2026-11-30"],ends:["2026-12-15"]},today),"open");
assert.equal(noticeState({...base,ends:["2026-12-02"]},today),"open","the end day itself is still open");
assert.equal(noticeState({...base,starts:["2026-12-10"],ends:["2026-12-15"]},today),"soon");
assert.equal(noticeState({...base,ends:["2026-12-01"]},today),"ended");
assert.equal(noticeState({...base,ends:["2026-12-01","2027-03-31"]},today),"open","a later source end date keeps it open");
assert.equal(noticeState({...base,status:"접수마감"},today),"ended");
assert.equal(noticeState({...base,status:"접수마감 · 정정공고",ends:["2026-12-20"]},today),"open","dates win over a stale status");
assert.equal(noticeState({...base,status:"공고중"},today),"unknown");
assert.equal(noticePeriod({...base,starts:["2026-11-30"],ends:["2026-12-15"]}),"26.11.30 ~ 26.12.15");
assert.equal(noticePeriod(base),"접수 기간 미확인");
assert.equal(kstToday(new Date("2026-12-01T15:30:00Z")),"2026-12-02","Korean date, not UTC");

const list=[
 {...base,title:"a",ends:["2026-12-01"]},
 {...base,title:"b",ends:["2026-12-20"]},
 {...base,title:"c",ends:["2026-12-05"]},
 {...base,title:"d",regions:["경기도"],ends:["2026-12-09"]},
 {...base,title:"e",kind:"국민임대",status:"공고중"}];
const titles=(options)=>visibleNotices(list,options,today).map(x=>x.n.title).join("");
assert.equal(titles({}),"cbde".replace("cbde","cdbe"),"open first by end date, then unknown; ended hidden");
assert.equal(titles({region:"대전광역시"}),"cbe");
assert.equal(titles({kind:"국민임대"}),"e");
assert.equal(titles({showEnded:true}),"cdbea");

assert.equal(mapLink("대전광역시 유성구 대학로 99 "),"https://map.naver.com/p/search/"+encodeURIComponent("대전광역시 유성구 대학로 99"));
assert.equal(mapLink(""),null);assert.equal(mapLink(null),null);
assert.ok(mapLink("a&b=c/../x").startsWith("https://map.naver.com/p/search/a%26b%3Dc"),"address text cannot change the host or path");
assert.equal(noticeLink("lh:1:03:06:10"),"/housing/notice?id=lh%3A1%3A03%3A06%3A10");

// Application timing tags.
assert.deepEqual(timingTag({apply_start:"2026-01-01",apply_end:"2026-12-18"},today),{text:"신청 기간 ~26.12.18까지",kind:"open"});
assert.deepEqual(timingTag({apply_start:"2026-12-10",apply_end:"2026-12-18"},today),{text:"신청 기간 26.12.10 ~ 26.12.18",kind:"soon"});
assert.deepEqual(timingTag({apply_start:"2026-01-01",apply_end:"2026-12-01"},today),{text:"신청 기간 지남 · 26.12.01 종료",kind:"passed"});
assert.deepEqual(timingTag({apply_kind:"always"},today),{text:"상시 신청",kind:"always"});
assert.deepEqual(timingTag({apply_kind:"none"},today),{text:"별도 신청 없음",kind:"always"});
assert.deepEqual(timingTag({apply_kind:"cycle",apply_text:"매년 1월"},today),{text:"신청 시기 매년 1월",kind:"cycle"});
assert.equal(timingTag({},today),null);assert.equal(timingTag({apply_kind:"cycle"},today),null);

// Programs: a single dated period that ended goes last, and a long-missing program is hidden.
const row=(id,extra={})=>({id,source:"gov24",review_group:"national_candidate",fields:{name:"주거 지원 "+id,agency:"국토교통부",summary:"주거"},...extra});
assert.equal(applyPassed({apply_end:"2026-12-01"},today),true);
assert.equal(applyPassed({apply_end:"2026-12-02"},today),false);
assert.equal(applyPassed({},today),false);
assert.equal(excludedBy(row("g",{source_gone:true}),{}),"gone");
assert.ok(hiddenLabel({gone:2}).includes("사라진 안내 2건"));
const rows=[row("1",{apply_end:"2000-01-01"}),row("2"),row("3",{source_gone:true})];
const lists=listResults(rows,{purpose:"housing"},null,"주거");
assert.deepEqual(lists.national.map(x=>x.row.id),["2"],"ended period moves out of the list");
assert.deepEqual(lists.passed.map(x=>x.row.id),["1"],"nothing dropped: kept in the passed list");
assert.deepEqual(lists.hidden.map(x=>x.row.id),["3"]);
const {TRAINING_URL}=require("../web/guided.js");
assert.ok(TRAINING_URL.startsWith("https://www.work24.go.kr/"));
const {REGIONS}=require("../web/app.js");
assert.ok(REGIONS.includes("대전광역시"),"guided region names match the housing filter");
console.log("housing ok");
