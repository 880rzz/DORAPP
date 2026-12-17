const monthFormat = new Intl.DateTimeFormat("hu-HU", {year:"numeric",month:"long",timeZone:"UTC"});
const dayFormat = new Intl.DateTimeFormat("hu-HU", {year:"numeric",month:"long",day:"numeric",weekday:"long",timeZone:"UTC"});
const monthDayFormat = new Intl.DateTimeFormat("hu-HU", {month:"long",day:"numeric",weekday:"long",timeZone:"UTC"});
const DAY = 864e5;
const pad = n => String(n).padStart(2,"0");
const monthKey = date => date.getUTCFullYear()+"-"+pad(date.getUTCMonth()+1);
const key = date => date.toISOString().slice(0,10);
const todayKey = () => {
  const d=new Date();
  return d.getFullYear()+"-"+pad(d.getMonth()+1)+"-"+pad(d.getDate());
};

export function localDay(value) {
  const date = /^(\d{4}-\d{2}-\d{2})(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?$/i.exec(value||"")?.[1];
  if (!date) return "";
  const time = Date.parse(date+"T00:00:00Z");
  return Number.isFinite(time) && key(new Date(time)) === date ? date : "";
}

export function moveMonth(month, offset) {
  const date=new Date(month+"-01T00:00:00Z");
  date.setUTCMonth(date.getUTCMonth()+offset);
  return monthKey(date);
}

export function monthDays(month, rows) {
  const start = new Date(month+"-01T00:00:00Z");
  const stop = new Date(moveMonth(month,1)+"-01T00:00:00Z");
  const days = new Map();
  for(let t=+start; t<+stop; t+=DAY) days.set(key(new Date(t)), []);
  for(const event of rows) {
    // ISO prefixes represent the calendar dates at the venue, not the visitor's time zone.
    const first = localDay(event.startDate || event.date);
    const last = localDay(event.endDate);
    if(!first) continue;
    const end = last>first ? last : first;
    const a=Date.parse(first+"T00:00:00Z"), b=Date.parse(end+"T00:00:00Z");
    for(let t=Math.max(+start,a);t<=Math.min(+stop-DAY,b);t+=DAY) days.get(key(new Date(t))).push(event);
  }
  return {offset:(start.getUTCDay()+6)%7,days};
}

export function preferredDay(days,today) {
  const available=[...days].filter(([,rows])=>rows.length).map(([date])=>date);
  return available.find(date=>date>=today) || available[0] || "";
}

function node(tag, name, text="") {
  const el=document.createElement(tag);
  if(name) el.className=name;
  if(text) el.textContent=text;
  return el;
}
function button(name,text,aria) {
  const el=node("button",name,text);
  el.type="button";
  if(aria) el.setAttribute("aria-label",aria);
  return el;
}

export function mountEventMonth(results,onChange) {
  if(!results) return null;
  if(!document.getElementById("eventMonthStyles")) {
    const css=node("link");
    css.id="eventMonthStyles";
    css.rel="stylesheet";
    css.href=new URL("./event-month.css?v=1",import.meta.url).href;
    document.head.append(css);
  }
  const wrap=node("div","event-month");
  const layout=node("div","event-month-switch");
  layout.setAttribute("role","group");
  layout.setAttribute("aria-label","Programnézet");
  const list=button("","Lista"), monthBtn=button("","Havi naptár");
  const panel=node("div","event-month-panel");
  panel.id=results.id+"Month";
  const nav=node("div","event-month-nav");
  const prev=button("","‹","Előző hónap"), next=button("","›","Következő hónap");
  const caption=node("p","event-month-caption");
  caption.setAttribute("aria-live","polite");
  const grid=node("div","event-month-grid");
  const weekdays=["Hétfő","Kedd","Szerda","Csütörtök","Péntek","Szombat","Vasárnap"];
  const short=["H","K","Sze","Cs","P","Szo","V"];
  const summary=node("p","event-month-summary");
  summary.setAttribute("aria-live","polite");
  const dayButtons=new Map();
  let active=false, month=null, selected="", shownMonth=null;
  function paintFocus(selectedDate) {
    for(const [date,control] of dayButtons) {
      control.setAttribute("aria-pressed",String(date===selectedDate));
    }
  }
  function showDay(date) {
    selected=date;
    paintFocus(date);
    onChange();
  }
  function paintGrid(dayMap,offset) {
    const focused=document.activeElement?.dataset.eventDay;
    const children=weekdays.map((day,i)=>{
      const h=node("span","event-month-weekday",short[i]);
      h.setAttribute("title",day);
      h.setAttribute("aria-hidden","true");
      return h;
    });
    for(let i=0;i<offset;i++) children.push(node("span","event-month-spacer"));
    dayButtons.clear();
    for(const [day,events] of dayMap) {
      const n=String(Number(day.slice(-2)));
      if(!events.length) {
        const empty=node("span","event-month-day",n);
        empty.setAttribute("aria-hidden","true");
        children.push(empty);
        continue;
      }
      const date=new Date(day+"T00:00:00Z");
      const control=button("event-month-day",n,dayFormat.format(date)+", "+events.length+" program");
      const dot=node("span","event-month-dot");
      dot.setAttribute("aria-hidden","true");
      control.append(dot);
      control.dataset.eventDay=day;
      control.addEventListener("click",()=>showDay(day));
      if(day===todayKey()) control.setAttribute("aria-current","date");
      dayButtons.set(day,control);
      children.push(control);
    }
    grid.replaceChildren(...children);
    if(focused) (dayButtons.get(focused)||monthBtn).focus({preventScroll:true});
  }
  function setMode(value) {
    active=value;
    list.setAttribute("aria-pressed",String(!active));
    monthBtn.setAttribute("aria-pressed",String(active));
    panel.hidden=!active;
    onChange();
  }
  function go(delta) {
    const control=delta<0?prev:next, focused=document.activeElement===control;
    month=moveMonth(month,delta);
    selected="";
    onChange();
    if(focused && control.disabled) (delta<0?next:prev).focus({preventScroll:true});
  }
  list.setAttribute("aria-controls",results.id);
  monthBtn.setAttribute("aria-controls",panel.id+" "+results.id);
  list.setAttribute("aria-pressed","true");
  monthBtn.setAttribute("aria-pressed","false");
  panel.hidden=true;
  wrap.hidden=true;
  list.addEventListener("click",()=>setMode(false));
  monthBtn.addEventListener("click",()=>setMode(true));
  prev.addEventListener("click",()=>go(-1));
  next.addEventListener("click",()=>go(1));
  layout.append(list,monthBtn);
  nav.append(prev,caption,next);
  panel.append(nav,grid,summary);
  wrap.append(layout,panel);
  results.before(wrap);
  let rowsRef, visibleDays;
  return {
    active:()=>active && !wrap.hidden,
    select(rows,{available=true}={}) {
      wrap.hidden=!available;
      if(!available||!active) return rows;
      const today=todayKey(), current=today.slice(0,7);
      month ||= current;
      if(month<current)month=current;
      if(rowsRef!==rows || shownMonth!==month) {
        const model=monthDays(month,rows);
        visibleDays=model.days;
        paintGrid(visibleDays,model.offset);
        shownMonth=month;
        rowsRef=rows;
      }
      if(!visibleDays.get(selected)?.length)selected=preferredDay(visibleDays,today);
      paintFocus(selected);
      caption.textContent=monthFormat.format(new Date(month+"-01T00:00:00Z"));
      prev.disabled=month<=current;
      const farthest=rows.reduce((range,row)=>[range,localDay(row.startDate||row.date),localDay(row.endDate)].sort().at(-1),moveMonth(current,12)).slice(0,7);
      next.disabled=month>=farthest;
      const latestRows=visibleDays.get(selected)||[];
      summary.textContent=selected
        ? monthDayFormat.format(new Date(selected+"T00:00:00Z"))+" · "+latestRows.length+" program. A ponttal jelölt napok választhatók."
        : "Ebben a hónapban nincs a szűrésnek megfelelő közzétett program.";
      return latestRows;
    }
  };
}
