const dateParts = /^(\d{4}-\d{2}-\d{2})(?:T(\d{2}:\d{2})(?::\d{2}(?:\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?$/i;
const labelDate = new Intl.DateTimeFormat("hu-HU",{year:"numeric",month:"long",day:"numeric",timeZone:"UTC"});

function parse(value, dateOnlyAtEnd) {
  const match = dateParts.exec(value || "");
  if (!match) return NaN;
  const [,day,time,offset] = match;
  const midnight = Date.parse(day+"T00:00:00Z");
  if (!Number.isFinite(midnight) || new Date(midnight).toISOString().slice(0,10) !== day) return NaN;
  if (!time) return midnight + (dateOnlyAtEnd ? 86400000-1 : 0);
  // An unzoned date has no verified absolute time. UTC is a stable comparison
  // fallback, not an assertion about its venue or the time shown to visitors.
  return Date.parse(value.replace(/([+-]\d{2})(\d{2})$/, "$1:$2") + (offset ? "" : "Z"));
}
export function eventCutoff(event) {
  const end = parse(event.endDate, true);
  return Number.isFinite(end) ? end : parse(event.startDate || event.date, true);
}
export function upcomingEvent(event, now = Date.now()) {
  return eventCutoff(event) >= now;
}
export function compareEvents(a,b) {
  return parse(a.startDate || a.date, false) - parse(b.startDate || b.date,false);
}
export function localEventLabel(value) {
  const match = dateParts.exec(value || "");
  if (!match || !Number.isFinite(parse(value,false))) return "Időpont ellenőrzés alatt";
  const [,day,time,offset] = match;
  const label = labelDate.format(new Date(day+"T00:00:00Z"));
  if (!time) return label;
  const zone = offset ? "UTC"+(offset.toUpperCase()==="Z" ? "+00:00" : offset.replace(/^([+-]\d{2})(\d{2})$/, "$1:$2")) : "időzóna nincs megadva";
  return label+" "+time+" · megadott helyi idő ("+zone+")";
}

// The listed date/time is venue-local as provided. For a multi-day event,
// show both days so an ongoing exhibit doesn't look like a past event.
export function localEventRange(event) {
  const start=event?.startDate || event?.date;
  const end=event?.endDate;
  const lastDay=dateParts.exec(end || "")?.[1];
  const firstDay=dateParts.exec(start || "")?.[1];
  const first=localEventLabel(start);
  return firstDay && lastDay && lastDay>firstDay && Number.isFinite(parse(end,false))
    ? first+" – "+localEventLabel(end) : first;
}
