import { test } from "node:test";
import assert from "node:assert/strict";
import { discover, fold } from "../discovery.mjs";
const now=Date.parse("2030-01-02T12:00:00Z");
const base = {type:"organization", country:"at", countryLabel:"Ausztria", city:"Wien",
  label:"Diófa Kulturális Egyesület", category:"Kultúra", href:"countries/at/organizations/diofa.html"};
const organizations=[
  {...base, addresses:["Schwedenplatz 2, 1010 Wien"], serviceCities:["Baden"], search:"kézműves közösség"},
  {...base,country:"de",countryLabel:"Németország",city:"Berlin",href:"countries/de/organizations/diofa.html"},
  {...base,subtype:"education",category:"Oktatás",href:"countries/at/education/diofa.html"},
  {...base, label:"Hibás",href:"javascript:alert(1)"}
];
const event={country:"at",countryLabel:"Ausztria", id:"future", name:"A Diófa koncertje", city:"Wien",
  href:"countries/at/events/future.html",categoryIds:["zene"],categories:["Zene"],startDate:"2030-01-03T11:00:00+01:00",
  venue:"Próbaterem",address:"Árnyas utca 5"};
const events=[event,{...event,id:"expired",name:"Tegnap",startDate:"2030-01-01",href:"countries/at/events/old.html"}];
function match(filter){return discover(organizations,events,filter,now);}
test("Idle keeps both feeds hidden, city aliases and country work in both lanes",()=>{
  assert.deepEqual(match({q:"   "}),{organizations:[],events:[]});
  assert.equal(fold("  BÉCS, 1010 "), "becs 1010");
  assert.deepEqual(match({city:"Bécs",country:"at"}).organizations.map(o=>o.href),[base.href,organizations[2].href]);
  assert.deepEqual(match({city:"Vienna"}).events.map(o=>o.name),[event.name]);
  assert.equal(match({q:"Diófa Ausztria"}).organizations.length,2);
  assert.equal(match({q:"Bécs Diófa"}).events.length,1);
  assert.equal(match({city:"Berlin",country:"at"}).organizations.length,0);
  assert.equal(match({city:"Baden"}).organizations.length,1);
});
test("public addresses, explicit taxonomy and country scope; same-name profiles are distinct",()=>{
  assert.deepEqual(match({q:"1010 Schwedenplatz"}).organizations.map(o=>o.href),[base.href]);
  assert.equal(match({q:"Arnyas 5"}).events[0],event);
  assert.equal(match({category:"event:zene"}).events.length,1);
  assert.equal(match({category:"event:zene"}).organizations.length,0);
  assert.equal(match({category:"org:oktatas"}).organizations[0].subtype,"education");
  assert.equal(match({category:"org:oktatas"}).events.length,0);
  assert.equal(match({q:"Tegnap"}).events.length,0);
  assert.equal(match({q:"Hibás"}).organizations.length,0);
});

test("every territory keeps its ISO ID and searches in both Hungarian and English", async () => {
  const { readFile } = await import("node:fs/promises");
  const registry = JSON.parse(await readFile(new URL("../data/global.json", import.meta.url), "utf8"));
  assert.equal(registry.countries.length, 249);
  assert.equal(new Set(registry.countries.map(country => country.iso2)).size, 249);
  for (const country of registry.countries) {
    assert.match(country.iso2, /^[a-z]{2}$/);
    assert.ok(country.name.hu, "missing HU area label for " + country.iso2);
    assert.ok(country.name.en, "missing original EN area label for " + country.iso2);
  }
  const countries = new Map(registry.countries.map(country => [country.iso2, country]));
  assert.equal(countries.get("nl").name.hu, "Hollandia");
  assert.equal(countries.get("au").name.hu, "Ausztrália");
  assert.equal(countries.get("hu").name.hu, "Magyarország");
  const content = [{id:"example",name:"Forrásolt próbaszervezet",country:"au",countryLabel:"Ausztrália",href:"countries/au/organizations/example.html"}];
  for (const language of ["Ausztrália", "Australia"]) {
    assert.equal(discover(content, [], {q:language}, Date.now(), registry.countries).organizations[0]?.id, "example");
  }
});

// Country-directory regression tests run in the existing validation job.
import "./country-directory.test.mjs";

test("one search selects community, education and event results without changing the existing taxonomy",()=>{
  assert.equal(match({kind:"org",q:"Becs Diofa"}).organizations[0].href,base.href);
  assert.deepEqual(match({kind:"education",q:"Wien Diofa"}).organizations.map(row=>row.href),[organizations[2].href]);
  assert.deepEqual(match({kind:"event",q:"Diófa",days:"7"}),{organizations:[],events:[event]});
  assert.equal(match({kind:"event",q:"Diófa",days:"7",country:"nl"}).events.length,0);
  assert.equal(match({q:"Diofa",kind:"bogus",days:"36500"}).organizations.length,3);
  assert.equal(match({q:"Diofa",kind:"event",days:"7",category:"event:zene"}).events.length,1);
});
test("date preset limits upcoming starts without hiding an ongoing event",()=>{
  const later={...event,id:"later",href:"countries/at/events/later.html",startDate:"2030-01-20"};
  const current={...event,id:"current",href:"countries/at/events/current.html",startDate:"2030-01-01",endDate:"2030-01-05"};
  assert.deepEqual(discover([], [current,event,later], {kind:"event",days:"7"}, now).events,[current,event]);
  assert.deepEqual(discover([], [current,event,later], {kind:"event",days:"30"}, now).events,[current,event,later]);
});
