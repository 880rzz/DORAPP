import {test} from "node:test";
import assert from "node:assert/strict";
import {localDay,monthDays,moveMonth,preferredDay} from "../event-month.mjs";

test("dates stay on the day printed in the venue's time zone",()=>{
  assert.equal(localDay("2027-01-03T23:30:00-08:00"),"2027-01-03");
  assert.equal(localDay("2027-01-04T00:15:00+1100"),"2027-01-04");
  assert.equal(localDay("2027-02-29"),"");
  assert.equal(localDay("2028-02-29"),"2028-02-29");
  assert.equal(localDay("2027-01-200"),"");
});

test("December to January and leap months use civil days and a Monday start",()=>{
  assert.equal(moveMonth("2026-12",1),"2027-01");
  assert.equal(moveMonth("2027-01",-1),"2026-12");
  assert.equal(monthDays("2026-12",[]).offset,1);
  assert.equal(monthDays("2027-02",[]).offset,0);
  assert.equal(monthDays("2028-02",[]).days.size,29);
});

test("events span inclusive, visible local dates, not times in browser timezone",()=>{
  const exhibit={startDate:"2026-12-30T12:00:00+01:00",endDate:"2027-01-02T03:00:00+01:00"};
  const gala={startDate:"2027-01-02T23:30:00-08:00",endDate:"2027-01-01"};
  const invalid={startDate:"2027-02-31",endDate:"2027-03-03"};
  const december=monthDays("2026-12",[exhibit,gala,invalid]).days;
  const january=monthDays("2027-01",[exhibit,gala,invalid]).days;
  assert.deepEqual(december.get("2026-12-29"),[]);
  assert.deepEqual(december.get("2026-12-31"),[exhibit]);
  assert.deepEqual(january.get("2027-01-01"),[exhibit]);
  assert.deepEqual(january.get("2027-01-02"),[exhibit,gala]);
  assert.deepEqual(january.get("2027-01-03"),[]);
  assert.equal(preferredDay(january,"2027-01-02"),"2027-01-02");
  assert.equal(preferredDay(monthDays("2027-01",[]).days,"2027-01-02"),"");
});
