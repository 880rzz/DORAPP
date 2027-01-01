const {chromium,devices}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const assert=require('node:assert/strict');
const calendar=require('../data/global-events.json');
// The calendar is regenerated for the release date. A hard-coded event may
// have expired despite a fixed browser clock, so select an actual current
// unique public title from the generated, already-validated dataset.
const calendarClock=new Date(calendar.generatedAt);
assert.ok(Number.isFinite(calendarClock.getTime()),'Calendar build timestamp must be valid');
const fold=v=>String(v||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
const choices=calendar.events.map(event=>({event,query:String(event.name||'').slice(0,16).trim()}));
const target=choices.find(({event,query})=>{
 const end=String(event.endDate||event.startDate||'');
 const cutoff=Date.parse(/^\d{4}-\d{2}-\d{2}$/.test(end)?end+'T23:59:59Z':end);
 return query.length>=5&&Number.isFinite(cutoff)&&cutoff>=calendarClock.getTime()&&
   calendar.events.filter(e=>fold(e.name).includes(fold(query))).length===1;
});
assert.ok(target,'Generated calendar must contain an active uniquely searchable public event');
(async()=>{
 const b=await chromium.launch({executablePath:process.env.DORAPP_CHROMIUM_EXECUTABLE||undefined,args:['--no-sandbox']});
 try{
 for(const options of [devices["iPhone 13"],{viewport:{width:1440,height:950}}]){
 const p=await b.newPage(options);
 await p.clock.setFixedTime(calendarClock);
 const errors=[],posts=[]; p.on('pageerror',e=>errors.push(String(e)));p.on('request',r=>{if(r.method()==='POST')posts.push(r.url())});
 await p.addInitScript(()=>localStorage.setItem('dorapp_analytics_consent','denied'));
 const root=process.env.DORAPP_TEST_BASE||'http://127.0.0.1:4173';
 function field(id){return p.locator('#'+id+'[data-dor-typeahead]')}
 const choice=(el,text)=>p.locator('[id="'+el+'"]').filter({hasText:text});
 async function opt(id,text){const key=await field(id).getAttribute('aria-controls');const match=choice(key,text).getByRole('option',{name:text,exact:true});await match.waitFor({timeout:8000});return match;}
 await p.goto(root+'/');
 await field('discoveryQuery').pressSequentially('Holl',{delay:40});
 const n=await opt('discoveryQuery','Hollandia');
 assert.equal(await field('discoveryQuery').getAttribute('aria-expanded'),'true');
 if(options.isMobile)await n.tap();else {await field('discoveryQuery').press('ArrowDown');await field('discoveryQuery').press('Enter');}
 assert.equal(await field('discoveryQuery').inputValue(),'Hollandia');
 await p.waitForFunction(()=>document.querySelector('#discoveryStatus').textContent.includes('adatlap'));
 assert.equal(await field('discoveryQuery').getAttribute('aria-expanded'),'false');
 for(const [path,id,text,expected] of [
  ['/?country=at','discoveryCity','Becs','Wien'],['/#directoryBrowse','organizationSearch','Becsi Magyar','Bécsi Magyar Iskola'],
  ['/#calendarBrowse','globalCalendarSearch',target.query,target.event.name],
  ['/countries/at/','countryQuery','Becsi Magyar','Bécsi Magyar Iskola'],
  ['/wikipedia/','wikiQuery','Anna P','Anna Porter']]){
  await p.goto(root+path);await field(id).fill(text);await opt(id,expected);
  await field(id).press('Escape');assert.equal(await field(id).getAttribute('aria-expanded'),'false');
 }
 await p.goto(root+'/countries/nl/?city=The%20Hague');
 const nlQuery=field('countryQuery'), nlAddress=field('countryAddress');
 const nlCards=p.locator('#countryOrgGrid article[data-org-id]');
 await nlQuery.waitFor();
 assert.equal(await p.locator('#countryCity').inputValue(),'Den Haag');
 assert.ok(await nlCards.count()>0);
 await p.locator('#countryReset').click();
 await nlQuery.fill('Den Haag');
 const hagueIds=await nlCards.evaluateAll(cards=>cards.map(card=>card.dataset.orgId));
 assert.ok(hagueIds.includes('70-attila-cserkeszcsapat'));
 assert.ok(!hagueIds.includes('amszterdami-magyar-reformatus-gyulekezet'));
 for(const alias of ['Hága','The Hague']){
  await nlQuery.fill(alias);
  const local=await opt('countryQuery','Den Haag');
  assert.deepEqual(await nlCards.evaluateAll(cards=>cards.map(card=>card.dataset.orgId)),hagueIds);
  if(options.isMobile)await local.tap();
  else{
   await nlQuery.press('ArrowDown');
   await nlQuery.press('Enter');
  }
  assert.equal(await nlQuery.inputValue(),'Den Haag');
  assert.equal(await nlQuery.getAttribute('aria-expanded'),'false');
 }
 await nlQuery.fill('HYA');
 await opt('countryQuery','Hungarian Youth Association – Netherlands');
 assert.deepEqual(await nlCards.evaluateAll(cards=>cards.map(card=>card.dataset.orgId)),['hya-netherlands']);
 await nlQuery.press('ArrowDown');await nlQuery.press('Enter');
 assert.equal(await nlQuery.inputValue(),'Hungarian Youth Association – Netherlands');
 await p.locator('#countryReset').click();
 await nlAddress.fill('Haga');
 await opt('countryAddress','Den Haag');
 assert.deepEqual(await nlCards.evaluateAll(cards=>cards.map(card=>card.dataset.orgId)),hagueIds);
 await p.goto(root+'/#directoryBrowse');
 await field('organizationSearch').fill('Becsi Magyar');
 await opt('organizationSearch','Bécsi Magyar Iskola');
 // A visible list must not block adjacent controls on touch or desktop.
 await p.locator('#organizationReset').click();
 assert.equal(await field('organizationSearch').inputValue(),'');
 await field('organizationSearch').waitFor();
 await p.goto(root+'/bekuldes/?kind=existing');
 await field('country-suggest').fill('ausz');
 await (await opt('country-suggest','Ausztria')).click();
 assert.equal(await p.locator('#country').inputValue(),'at');
 await field('orgCity-suggest').fill('becs');
 await (await opt('orgCity-suggest','Wien')).click();
 await field('organization-suggest').fill('becsi magyar isk');
 await (await opt('organization-suggest','Bécsi Magyar Iskola')).click();
 assert.match(await p.locator('#organization').inputValue(),/becsi-magyar-iskola/);
 await p.locator('#details').fill('Teszt. Ne küldd és ne tedd közzé.');
 await p.locator('#submitRequest').click();
 await p.getByRole('heading',{name:'A levél elkészült, még nincs elküldve'}).waitFor();
 assert.match(await p.locator('#dor-draft-body').inputValue(),/Bécsi Magyar Iskola/);
 await p.goto(root+'/bekuldes/?kind=new');
 await field('country-suggest').fill('holl');
 await (await opt('country-suggest','Hollandia')).click();
 await field('newCity').fill('ams');
 await (await opt('newCity','Amsterdam')).click();
 assert.equal(await field('newCity').inputValue(),'Amsterdam');
 await field('newCity').fill('Újváros ami nincs a listában');
 assert.equal(await field('newCity').inputValue(),'Újváros ami nincs a listában');
 assert.equal(await p.locator('#newName').getAttribute('data-dor-typeahead'),null);
 assert.deepEqual(posts,[]);assert.deepEqual(errors,[]);
 console.log('PASS',options.isMobile?'mobile-touch':'desktop-keyboard');await p.close();
 }
 }finally{await b.close()}
})().catch(err=>{console.error(err);process.exit(1)});
