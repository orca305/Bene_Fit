"use strict";
// Draft logic through the real browser evaluator. Approvals below are synthetic, in memory only.
const assert=require("node:assert/strict"),{evaluate}=require("../web/rules.js");
const draft=require("../config/youth_path_draft.json");
const facts=new Map(draft.facts.map(f=>[f.cd,f])),questions=new Map(draft.questions.map(q=>[q.id,q]));
const build=()=>({status:draft.status,coverage:draft.coverage,current:false,nodes:draft.nodes.map(n=>({...n,
 evidence:n.evidence.map(e=>({chunk_id:"draft-page-"+e.page,quote:e.anchor,valid:true})),
 questions:(n.question_ids||[]).map(id=>{const q=questions.get(id),f=facts.get(q.fact);return {id,type:f.type,unit:f.unit,comparable:true,options:q.options};})}))});
const approve=rule=>Object.assign(rule,{status:"approved",current:true,effective_start:"2026-11-18",effective_end:"2026-11-18",
 reference_basis:"Synthetic notice date",reviewer:"test-only",reviewed_at:"2026-11-30",review_note:"Synthetic fixture, no live rule approval"});
const run=(rule,answers)=>evaluate(rule,answers,"2026-11-18");

// The draft itself never calculates, and an open item blocks it even if someone flips the status.
assert.equal(run(build(),{}).reason,"unapproved");
assert.equal(run(approve(build()),{}).reason,"invalid_logic");

const resolved=()=>{const r=approve(build());r.nodes=r.nodes.filter(n=>n.type!=="unresolved");return r;};
const id={age:"applicant_age_at_notice_v1",active:"applicant_income_work_active_v1",resigned:"applicant_resigned_within_one_year_v1",
 benefit:"applicant_job_seeking_benefit_v1",artist:"applicant_artist_certified_v1",period:"applicant_income_work_within_seven_years_v1",
 married:"applicant_married_at_notice_v1",home:"applicant_home_owner_judged_v1",foreign:"applicant_foreign_national_v1",sublet:"household_sublet_violation_v1"};
const common={married:false,home:false,foreign:false,sublet:false};
const check=(values,expected,label)=>{
 const value=run(resolved(),Object.fromEntries(Object.entries(values).map(([k,v])=>[id[k],v])));
 assert.equal(value.rule_result,expected,label);
 // Partial coverage must never become an eligibility conclusion.
 assert.equal(value.result,"unknown",label);assert.equal(value.reason,"partial_coverage",label);
};
for(const [age,expected] of [[19,"met"],[39,"met"],[18,"unknown"],[40,"unknown"]])check({...common,age},expected,"age "+age);
const noCareer={active:false,resigned:false,artist:false};
for(const age of [18,40])check({...common,...noCareer,age},"not_met","neither path "+age);
check({...common,age:45,active:true,period:true},"met","working");
check({...common,age:18,active:true,period:true},"met","early career has no age bound");
check({...common,age:45,active:false,resigned:true,benefit:true,artist:false,period:true},"met","recently resigned");
check({...common,...noCareer,age:45,resigned:true,benefit:false,period:true},"not_met","no benefit recognition");
check({...common,...noCareer,age:45,benefit:true,period:true},"not_met","benefit without recent resignation");
check({...common,age:45,artist:true,period:true},"met","artist");
check({...common,age:45,artist:true,period:false},"not_met","artist over seven years");
check({...common,age:45,active:true},"unknown","period unanswered");
check({...common,age:30,active:true,period:false},"met","age path ignores career period");
for(const key of Object.keys(common)){
 check({...common,age:30,[key]:true},"not_met",key);
 const partial={...common,age:30};delete partial[key];check(partial,"unknown",key+" unanswered");
}
check({},"unknown","nothing answered");
assert.equal(run(resolved(),{}).missing_questions.length,draft.questions.length);
console.log("Youth path draft gates, two paths, boundaries and unanswered answers: PASS");
