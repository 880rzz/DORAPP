import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

function harness(country, records) {
  const script=readFileSync(new URL("../country.js",import.meta.url),"utf8");
  const marker="  requestAnimationFrame(()=>requestAnimationFrame(init));";
  assert.ok(script.includes(marker));
  const context={document:{body:{dataset:{country}}}, records};
  vm.runInNewContext(script.replace(marker,`
    orgById=new Map(records.orgs.map(o=>[o.id,o]));
    eventById=new Map(records.events.map(e=>[e.id,e]));
    eventTime={upcomingEvent:e=>!e.archived};
    globalThis.check={matchingOrg,matchingEducation,matchingEvent,cityNames,matchesQuery};
  `),context);
  return context.check;
}

const orgs=[{id:"school",city:"Wien – Aspern",email:"schule@example.invalid",activities:["Magyar nyelv"]},
  {id:"other",city:"Wiener Neustadt",phone:"+43 1 555-1234"}];
const events=[{id:"festival",organizationId:"school",city:"Wien",categories:["Zene"]}];
const education={parentOrganizationId:"school",city:"Wien / Baden / online",activityCategories:["Magyar nyelv"]};
const check=harness("at",{orgs,events});

test("shared contact filter applies to all three result types through explicit IDs",()=>{
  for(const [match,row] of [[check.matchingOrg,orgs[0]],[check.matchingEducation,education],[check.matchingEvent,events[0]]]){
    assert.equal(match(row,{contact:"schule@example.invalid"}),true);
    assert.equal(match(row,{contact:"not-found@example.invalid"}),false);
  }
  assert.equal(check.matchingEducation({...education,parentOrganizationId:"other"},{contact:"schule@example.invalid"}),false);
  assert.equal(check.matchingOrg(orgs[1],{contact:"+4315551234"}),true);
});

test("program selection excludes unrelated education and applies activity per result",()=>{
  assert.equal(check.matchingEvent(events[0],{program:"festival",activity:"Zene"}),true);
  assert.equal(check.matchingEvent(events[0],{activity:"Magyar nyelv"}),false);
  assert.equal(check.matchingOrg(orgs[0],{program:"festival"}),true);
  assert.equal(check.matchingOrg(orgs[1],{program:"festival"}),false);
  assert.equal(check.matchingEducation(education,{program:"festival"}),false);
  assert.equal(check.matchingEducation(education,{activity:"Magyar nyelv"}),true);
  assert.equal(check.matchingEducation(education,{activity:"Zene"}),false);
});

test("Vienna aliases do not merge separate towns or leak to other countries",()=>{
  assert.deepEqual([...check.cityNames(education)],["Baden","Wien"]);
  assert.equal(check.matchingOrg(orgs[0],{city:"Bécs"}),true);
  assert.equal(check.matchingOrg(orgs[1],{city:"Bécs"}),false);
  assert.equal(check.matchesQuery("bécs",[orgs[0].city]),true);
  assert.equal(check.matchesQuery("wien",["Bécs"]),true);
  const de=harness("de",{orgs,events});
  assert.equal(de.matchesQuery("wien",["Bécs"]),false);
  assert.deepEqual([...de.cityNames({city:"Berlin / online"})],["Berlin"]);
  assert.equal(harness("aq",{orgs:[],events:[]}).matchingEvent(events[0],{contact:"schule@example.invalid"}),false);
});

test("Hague aliases match structured Dutch cities and service locations, not mentions",()=>{
  const rows=[
    {id:"local",city:"Den Haag"},
    {id:"scouts",city:"Zeist",serviceLocations:[{city:"Hága"}]},
    {id:"remote",city:"Amsterdam",intro:"A Hágai közösség kezdeményezése."}
  ];
  const nl=harness("nl",{orgs:rows,events:[]});
  for(const name of ["Hága","Haga","The Hague","THE  HAGUE","Den Haag"]){
    assert.deepEqual(rows.filter(row=>nl.matchingOrg(row,{city:name})).map(row=>row.id),["local","scouts"]);
    assert.deepEqual(rows.filter(row=>nl.matchingOrg(row,{query:name})).map(row=>row.id),["local","scouts"]);
    assert.deepEqual(rows.filter(row=>nl.matchingOrg(row,{address:name})).map(row=>row.id),["local","scouts"]);
  }
  assert.equal(nl.matchingOrg(rows[2],{query:"hágai közösség"}),true);
  assert.equal(nl.matchingEducation({city:"Den Haag"},{query:"the hague"}),true);
  assert.equal(nl.matchingEvent({city:"Amsterdam",venue:"Hága Klub"},{query:"hága"}),false);
  assert.equal(harness("at",{orgs:rows,events:[]}).matchingOrg(rows[2],{query:"haga"}),true);
});

test("Dutch HYA acronym names the association, not another record's street",()=>{
  const rows=[
    {id:"hya-netherlands",name:"Hungarian Youth Association – Netherlands"},
    {id:"other",name:"Közösség",address:"Hyacinthstraat 22"}
  ];
  const nl=harness("nl",{orgs:rows,events:[]});
  for(const query of ["hya","HYA","HYA Netherlands","HYA   Netherlands","hya association","Hungarian Youth Association"]){
    assert.deepEqual(rows.filter(row=>nl.matchingOrg(row,{query})).map(row=>row.id),["hya-netherlands"]);
  }
  assert.equal(nl.matchingOrg(rows[1],{address:"hyacinthstraat"}),true);
  assert.equal(harness("at",{orgs:rows,events:[]}).matchingOrg(rows[1],{query:"hya"}),true);
});
