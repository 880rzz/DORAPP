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
