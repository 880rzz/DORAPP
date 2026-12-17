const assert=require("node:assert/strict");
const {chromium,devices}=require(process.env.PLAYWRIGHT_MODULE||"playwright");
const root=process.env.DORAPP_TEST_BASE||"http://127.0.0.1:4173";
const events=[
  {id:"winter-exhibit",name:"Téli tárlat",country:"nl",countryLabel:"Hollandia",city:"Den Haag",startDate:"2026-12-16",endDate:"2027-01-02",href:"countries/nl/events/eva-besnyo-de-bevrijde-camera-den-haag-2026-09-05.html"},
  {id:"winter-concert",name:"Téli koncert",country:"nl",countryLabel:"Hollandia",city:"Den Haag",startDate:"2027-01-02T23:00:00+01:00",href:"countries/nl/events/eva-besnyo-de-bevrijde-camera-den-haag-2026-09-05.html"},
  {id:"other",name:"Másik program",country:"us",countryLabel:"USA",city:"New York",startDate:"2027-01-02",href:"countries/us/"}
];
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.DORAPP_CHROMIUM_EXECUTABLE||undefined,args:["--no-sandbox"]});
  try {
    for(const settings of [{...devices["iPhone 13"],viewport:{width:320,height:790}},{viewport:{width:1440,height:950}}]) {
      const p=await browser.newPage({...settings,timezoneId:"America/Los_Angeles"});
      const errors=[];p.on("pageerror",error=>errors.push(String(error)));
      await p.clock.setFixedTime(new Date("2026-12-17T17:00:00Z"));
      await p.route("**/*",route=>new URL(route.request().url()).origin===new URL(root).origin ? route.continue():route.abort());
      await p.route("**/data/global-events.json",route=>route.fulfill({json:{events}}));
      await p.addInitScript(()=>localStorage.setItem("dorapp_analytics_consent","denied"));
      const visible=async (q,text)=>{
        await p.waitForFunction(([selector,value])=>[...document.querySelectorAll(selector)].some(n=>n.getClientRects().length&&n.textContent.includes(value)),[q,text]);
      };
      const target=selector=>p.locator(selector).locator("xpath=preceding-sibling::*[1]");
      async function expectFinish(loc, art) {
        const image=await loc.evaluate(node => getComputedStyle(node).backgroundImage);
        assert.match(image,art);
        assert.match(image,/linear-gradient/);
      }
      async function month(targetResult) {
        const scope=target(targetResult);
        const mode=scope.getByRole("button",{name:"Havi naptár",exact:true});
        await mode.waitFor();
        assert.equal(await mode.getAttribute("aria-pressed"),"false");
        await mode.click();
        assert.equal(await mode.getAttribute("aria-pressed"),"true");
        await expectFinish(scope.locator(".event-month-panel"),/atlas-contours\.svg/);
        await expectFinish(scope.locator(".event-month-switch"),/atlas-contours\.svg/);
        await expectFinish(mode,/data:image\/svg/);
        return scope;
      }
      await p.goto(root+"/?q=&type=event&country=nl&city=Den%20Haag#kereses");
      await visible("#discoveryEventsList li","Téli koncert");
      const discovery=await month("#discoveryEventsList");
      await visible("#discoveryEventsList li","Téli tárlat");
      assert.equal(await p.locator("#discoveryEventsList li").count(),1);
      await discovery.getByRole("button",{name:"Következő hónap"}).click();
      const january2=discovery.locator('[data-event-day="2027-01-02"]');
      await january2.press("Enter");
      await expectFinish(january2,/data:image\/svg/);
      assert.equal(await january2.getAttribute("aria-pressed"),"true");
      assert.equal(await january2.evaluate(n=>n===document.activeElement),true);
      assert.equal(await p.locator("#discoveryEventsList li").count(),2);
      assert.equal(await p.locator("#discoveryCountry").inputValue(),"nl");
      assert.equal(await p.locator("#discoveryCity").inputValue(),"Den Haag");
      await discovery.getByRole("button",{name:"Következő hónap"}).click();
      await visible("#discoveryEventsListMonth .event-month-summary","nincs");
      assert.equal(await p.locator("#discoveryEventsList li").count(),0);
      await discovery.getByRole("button",{name:"Lista",exact:true}).click();
      assert.equal(await p.locator("#discoveryEventsList li").count(),2);
      await p.goto(root+"/#calendarBrowse");
      await p.locator("#globalCalendarSearch").fill("Den Haag");
      await visible("#globalCalendarGrid article","Téli koncert");
      await p.locator("#globalCalendarCountry").selectOption("nl");
      const global=await month("#globalCalendarGrid");
      await global.getByRole("button",{name:"Következő hónap"}).click();
      const jan2=global.locator('[data-event-day="2027-01-02"]');
      if(settings.isMobile)await jan2.tap();else await jan2.press("Space");
      assert.equal(await p.locator("#globalCalendarGrid article").count(),2);
      assert.equal(await p.locator("#globalCalendarCountry").inputValue(),"nl");
      assert.equal(await p.locator("#globalCalendarSearch").inputValue(),"Den Haag");
      assert.equal(await p.locator("#globalCalendarGridMonth").evaluate(n=>n.scrollWidth>n.clientWidth),false);
      await p.goto(root+"/countries/at/#programok");
      await visible("#countryEventGrid article","Lola");
      await p.locator("#countryCity").selectOption({label:"Wien"});
      const country=await month("#countryEventGrid");
      await country.getByRole("button",{name:"Következő hónap"}).click();
      await country.locator('[data-event-day="2027-01-24"]').click();
      await visible("#countryEventGrid article","Lola");
      assert.equal(await p.locator("#countryCity").inputValue(),"Wien");
      assert.equal(await p.locator("#countryEventGridMonth").evaluate(n=>n.scrollWidth>n.clientWidth),false);
      assert.deepEqual(errors,[]);
      console.log(settings.viewport.width+"px: search, global and Austria month views; local date, focus, filters, empty and list checks passed");
      await p.close();
    }
  }finally {await browser.close();}
})().catch(err=>{console.error(err);process.exit(1);});
