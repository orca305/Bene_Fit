"use strict";
const assert=require("node:assert/strict"),{evaluate,noticeFlags}=require("../web/rules.js");
{
 const item={id:"old",dates:{application_end:"2026-11-30"}};
 assert.deepEqual(noticeFlags(item,{},"2026-11-30"),[],"the end date itself is not past");
 assert.deepEqual(noticeFlags(item,{},"2026-12-01"),[{type:"ended",end:"2026-11-30"}]);
 assert.deepEqual(noticeFlags(item,{old:"new"},"2026-11-01"),[{type:"newer",id:"new"}]);
 assert.deepEqual(noticeFlags(item,{old:null},"2026-11-01"),[{type:"newer",id:null}]);
 for(const end of [null,undefined,"2026-02-30"])assert.deepEqual(noticeFlags({id:"x",dates:{application_end:end}},{},"2026-12-01"),[]);
}
const evidence=[{chunk_id:"synthetic",quote:"Synthetic age condition only",valid:true}];
const leaf=(id="age",parent=null)=>({id,parent,type:"condition",fact:"age_at_notice_years",subject:"applicant",operator:"gte",value:19,evidence,
 questions:[{id:"applicant-age",type:"number",unit:"years",comparable:true,options:[]}]});
const fixture=()=>({status:"approved",coverage:"complete",current:true,effective_start:"2026-01-01",effective_end:"2026-12-31",reference_basis:"Synthetic notice date",reviewer:"test-only",reviewed_at:"2026-01-01",review_note:"Synthetic fixture, no live rule approval",nodes:[leaf()]});
const run=(r,a={},d="2026-11-30")=>evaluate(r,a,d);
assert.equal(run(fixture(),{"applicant-age":19}).result,"met");
assert.equal(run(fixture(),{"applicant-age":18}).result,"not_met");
assert.equal(run(fixture(),{"applicant-age":39}).result,"met");
assert.equal(run(fixture()).result,"unknown");
assert.deepEqual(run(fixture()).missing_questions,["applicant-age"]);
for(const value of ["19",true,NaN,Infinity,-1,121,19.5,null])assert.equal(run(fixture(),{"applicant-age":value}).result,"unknown");
assert.equal(run(fixture(),{"beneficiary-age":30}).result,"unknown");
for(const [key,value] of [["status","draft"],["status","retired"],["current",false],["effective_start",null],["effective_start","2026-02-30"],["reviewer",null],["review_note",null],["reference_basis",null],["coverage","bad"]]) {
 const r=fixture();r[key]=value;assert.equal(run(r,{"applicant-age":30}).result,"unknown");
}
for(const date of [undefined,"","2025-12-31","2027-01-01","2026-02-30"])assert.equal(run(fixture(),{"applicant-age":30},date||"").result,"unknown");
for(const age of [18,19]){const r=fixture();r.coverage="partial";const v=run(r,{"applicant-age":age});assert.equal(v.result,"unknown");assert.equal(v.rule_result,age===18?"not_met":"met");}
for(const op of ["eq","neq","gt","gte","lt","lte"]){const r=fixture();r.nodes[0].operator=op;assert.notEqual(run(r,{"applicant-age":19}).result,"unknown");}
for(const type of ["all","any"]) {
 const r=fixture();r.nodes=[{id:"root",parent:null,type,evidence},leaf("age","root"),{...leaf("other","root"),value:39,operator:"lte",questions:[{...leaf().questions[0],id:"other-age"}]}];
 assert.equal(run(r,{"applicant-age":19,"other-age":40}).result,type==="all"?"not_met":"met");
 assert.equal(run(r,{"applicant-age":18}).result,type==="all"?"not_met":"unknown");
 assert.equal(run(r,{"applicant-age":19}).result,type==="all"?"unknown":"met");
}
{
 const r=fixture();r.nodes=[{id:"root",parent:null,type:"not",evidence},leaf("age","root")];
 assert.equal(run(r,{"applicant-age":18}).result,"met");assert.equal(run(r).result,"unknown");
}
for(const change of [r=>r.nodes.push(leaf()),r=>r.nodes.push({...leaf("detached","missing")}),r=>r.nodes[0].type="unresolved",r=>r.nodes[0].subject="unresolved",r=>r.nodes[0].operator="unsupported",r=>r.nodes[0].value="19",r=>r.nodes[0].evidence=[],r=>r.nodes[0].questions=[],r=>r.nodes[0].questions[0].comparable=false,r=>r.nodes[0].evidence=[{...evidence[0],valid:false}]]){
 const r=fixture();change(r);assert.equal(run(r,{"applicant-age":30}).result,"unknown");
}
{const r=fixture();r.nodes=[null];assert.equal(run(r).result,"unknown");}
{
 const r=fixture(),n=r.nodes[0];n.value=false;n.operator="eq";n.questions=[{id:"boolean",type:"boolean",comparable:true,options:[]}];
 assert.equal(run(r,{boolean:false}).result,"met");assert.equal(run(r,{boolean:"false"}).result,"unknown");
 n.value=["yes"];n.operator="in";n.questions=[{id:"enum",type:"enum",comparable:true,options:[["yes","예"],["no","아니요"]]}];
 assert.equal(run(r,{enum:"yes"}).result,"met");assert.equal(run(r,{enum:"no"}).result,"not_met");assert.equal(run(r,{enum:"other"}).result,"unknown");
 n.operator="not_in";assert.equal(run(r,{enum:"no"}).result,"met");
}
console.log("Typed conditions, boundaries, subject isolation, three-state logic, dates, evidence and draft/partial gates: PASS");
