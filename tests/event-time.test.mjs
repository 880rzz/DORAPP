import {test} from "node:test";
import assert from "node:assert/strict";
import {localEventLabel,upcomingEvent} from "../event-time.mjs";
test("venue time is stable across client timezones",()=>{
  assert.match(localEventLabel("2027-01-24T14:30:00+01:00"),/14:30.*UTC\+01:00/);
  assert.match(localEventLabel("2027-01-24T14:30"),/14:30.*időzóna nincs megadva/);
  assert.doesNotMatch(localEventLabel("2027-01-24"),/00:00/);
});
test("date-only lasts all day; dated programs without an end use their start",()=>{
  const now=Date.parse("2026-12-04T12:00Z");
  assert(upcomingEvent({startDate:"2026-12-04"},now));
  assert(!upcomingEvent({startDate:"2026-12-03"},now));
  assert(!upcomingEvent({startDate:"2026-12-04T12:30:00+01:00"},now));
  assert(upcomingEvent({startDate:"2026-12-04T12:30:00+01:00",endDate:"2026-12-04T13:30:00+01:00"},now));
  assert(!upcomingEvent({startDate:"2026-02-31"},now));
});
