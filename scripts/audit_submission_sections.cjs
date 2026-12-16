const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const origin='https://www.diaszporaterkep.hu';
const backend='https://script.google.com/macros/s/test-fixture-only/exec';
const root=process.cwd();
const SITE_FILES=['/ui.js','/bekuldes/index.html','/bekuldes/form.js','/bekuldes/form.css','/bekuldes/release.json'];
const CASES={
 existing:{shown:['countryFields','existingFields','detailsFields'], hidden:['newFields','eventFields','linkFields'], field:'organization',subject:/javítása/},
 new:{shown:['countryFields','newFields','detailsFields'], hidden:['existingFields','eventFields','linkFields'],field:'newName',subject:/Új szervezet/},
 event:{shown:['countryFields','eventFields','linkFields','detailsFields'],hidden:['existingFields','newFields'],field:'eventName',subject:/Esemény beküldése/},
 'event-url':{shown:['linkFields'],hidden:['countryFields','existingFields','newFields','eventFields','detailsFields'],field:'eventUrl',subject:/eseménylink/},
};
const index={items:Array.from({length:104},(_,n)=>{let code=String.fromCharCode(97+Math.floor(n/26))+String.fromCharCode(97+n%26); return {type:'country',country:code,label:'Ország '+code,href:'countries/'+code+'/'};})};
index.items.push({type:'organization',country:'at',city:'Wien',label:'Teszt szervezet',href:'countries/at/organizations/example.html'});
const styles={'html':'text/html; charset=utf-8','js':'text/javascript; charset=utf-8','css':'text/css','json':'application/json','svg':'image/svg+xml'};
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM||undefined,args:['--disable-dev-shm-usage']});
 let sent=0,pairs=0;
 try{
 for (const width of [320,390,1440]){
  const page=await browser.newPage({viewport:{width,height:800}});
  const errors=[];page.on('pageerror',err=>errors.push(err.message));
  let active=false, directory=0, challenge=0;
  await page.addInitScript(()=>localStorage.setItem('dorapp_analytics_consent','denied'));
  await page.route('**/*',async r=>{
    const url=new URL(r.request().url()), pathname=url.pathname;
    if(url.href===backend&&r.request().method()==='POST'){
      assert.ok(active); sent++;
      const p=new URLSearchParams(r.request().postData());
      assert.equal(p.get('dorAction'),'submit');assert.equal(p.get('submissionKind'),'event-url');
      assert.equal(p.get('eventUrl'),'https://example.invalid/e');assert.equal(p.get('email'),'tester@example.invalid');
      return r.fulfill({contentType:'text/html',body:'Offline POST fixture'});
    }
    if(url.hostname==='challenges.cloudflare.com'){
      assert.ok(active); challenge++;
      return r.fulfill({contentType:'text/javascript',body:'window.turnstile={render:(selector,cfg)=>{const b=document.createElement("button");b.type="button";b.textContent="Mock check";b.addEventListener("click",cfg.callback);document.querySelector(selector).append(b)}};'});
    }
    if(url.origin!==origin)return r.abort();
    if(pathname==='/bekuldes/release.json')return r.fulfill({json:active?{enabled:true,endpoint:backend,sitekey:'test_fixture_key_123'}:{enabled:false}});
    if(pathname==='/data/global-search-index.json'){assert.ok(active);directory++;return r.fulfill({json:index});}
    if(pathname==='/intake-menu-fixture.html')return r.fulfill({contentType:styles.html,body:'<!doctype html><html lang="hu"><head><meta name="viewport" content="width=device-width, initial-scale=1"><link rel="stylesheet" href="/styles.css"><link rel="stylesheet" href="/design-editorial.css"><script src="/ui.js" defer></script></head><body><main><h1>Térkép</h1><p style="height:125vh">DÖR</p></main><footer><p>Teszt</p></footer></body></html>'});
    const rel=pathname==='/bekuldes/'?'/bekuldes/index.html':pathname;
    const source=SITE_FILES.includes(rel)?root:process.env.DOR_STYLES_ROOT||root;
    if(rel.includes('..')||!fs.existsSync(source+rel)||!fs.statSync(source+rel).isFile())return r.fulfill({status:404});
    return r.fulfill({contentType:styles[rel.split('.').at(-1)],body:fs.readFileSync(source+rel)});
  });
  const $=id=>page.locator('#'+id);
  for(const [kind,c] of Object.entries(CASES)){
    await page.goto(origin+'/intake-menu-fixture.html');
    await page.locator('.submission-trigger').press('Enter');
    const link=page.locator('.submission-options a[href="/bekuldes/?kind='+kind+'"]');
    assert.equal(await link.count(),1);
    await link.click();
    assert.equal(page.url(),origin+'/bekuldes/?kind='+kind);
    await $('dor-mail-checklist').waitFor();
    assert.equal(await $('dor-submit-form').isHidden(),true);
    assert.match(await $('dor-mail-address').innerText(),/marketing@kozpontiszovetseg\.at/);
    assert.match(await $('dor-form-status').innerText(),/nem fogad adatot/);
    assert.equal(await $('dor-fields').getAttribute('disabled'),'');
    assert.equal(await $('dor-submit-form').getAttribute('action'),null);
    assert.equal(await $('submissionKind').inputValue(),kind);
    assert.equal(await $(c.field).isDisabled(),true);
    for(const id of c.shown)assert.equal(await $(id).isHidden(),true,kind+' '+id);
    for(const id of c.hidden)assert.equal(await $(id).isHidden(),true,kind+' '+id);
    assert.equal(await $('submitRequest').isHidden(),true);
    const mail=new URL(await $('dor-direct').getAttribute('href'));
    assert.equal(mail.pathname,'marketing@kozpontiszovetseg.at');
    assert.match(mail.searchParams.get('subject'),c.subject);
    assert.ok(mail.searchParams.get('body').includes(':'));
    assert.equal(await page.locator('[aria-current=page]').count(),1);
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    assert.equal(sent,(pairs/4)|0);
    pairs++;
  }
  assert.equal(directory,0); assert.equal(challenge,0);
  active=true; await page.reload();
  await $('submitRequest').waitFor();
  assert.equal(await $('dor-fields').getAttribute('disabled'),null);
  assert.equal(await $('submissionKind').inputValue(),'event-url');
  assert.equal(await $('countryFields').isHidden(),true);
  await $('eventUrl').fill('https://example.invalid/e');
  await $('email').fill('tester@example.invalid');await page.locator('[name=accept]').check();
  await $('submitRequest').click();
  assert.match(await $('dor-protection-status').innerText(),/Várd meg/);
  await page.getByRole('button',{name:'Mock check'}).click();
  await $('submitRequest').click();
  await page.getByText('Offline POST fixture').waitFor();
  assert.equal(directory,1); assert.equal(challenge,1);
  assert.deepEqual(errors,[]);
  await page.close();
 }
 assert.equal(pairs,12);assert.equal(sent,3);
 }finally {await browser.close();}
 console.log('PASS: 12 real menu-to-mode checks, three viewports; 3 offline Turnstile/post checks, zero network submissions in disabled mode.');
})().catch(err=>{console.error(err);process.exitCode=1;});
