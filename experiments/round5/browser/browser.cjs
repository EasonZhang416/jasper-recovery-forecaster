// Usage: node browser.cjs site path-to-html  (set PLAYWRIGHT_MODULE and CHROME_PATH if needed)
const pw=require(process.env.PLAYWRIGHT_MODULE||'playwright'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert');
const [root,html]=process.argv.slice(2);
const types={'.html':'text/html','.js':'text/javascript','.css':'text/css','.json':'application/json','.svg':'image/svg+xml'};
(async()=>{
for(const engine of ['chromium','webkit','firefox']){
 const browser=await pw[engine].launch(engine==='chromium'&&process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{});
 try{
 const page=await browser.newPage();page.setDefaultTimeout(9000);
 const errors=[];page.on('pageerror',e=>errors.push(e.message));let mode='',started,release;
 await page.route('https://jasper.test/**',async route=>{
   const u=new URL(route.request().url()),file=u.pathname==='/'?'index.html':decodeURIComponent(u.pathname.slice(1));
   const p=file==='lab.html'?html:path.join(root,file);
   if(!fs.existsSync(p))return route.fulfill({status:404,body:''});
   const body=fs.readFileSync(p);
   if(file.endsWith('reveal.json')){
     if(mode==='edit'){const j=JSON.parse(body);const x=Object.values(j.patches)[0];x.useful=!x.useful;return route.fulfill({json:j})}
     if(mode==='delay'){started();await new Promise(ok=>release=ok)}
   }
   return route.fulfill({body,contentType:types[path.extname(p)]||'application/octet-stream'})
 });
 const pick=async()=>{await page.locator('input[data-i]').first().check();await page.click('#v-lock');await page.click('#v-reveal')};
 if(root!=='-'){
 for(mode of ['edit','delay','valid']){
   await page.goto('https://jasper.test/?case='+mode+'#/visits?notour');
   let start=new Promise(ok=>started=ok);await pick();
   if(mode==='delay'){
     await start;await page.click('#v-reset');release();await page.waitForTimeout(650);
     console.log(engine,'after reset',await page.innerText('#v-status'),await page.locator('#v-dist').count());
     if(!process.env.OBSERVE){assert.match(await page.innerText('#v-status'),/0 of 8/);await pick();await page.waitForSelector('#v-dist')}
   }else if(mode==='edit'){
     await page.waitForFunction(()=>document.querySelector('#v-status').textContent.includes('could not')||document.querySelector('#v-dist'));
     const exposed=await page.locator('#v-dist').count(); console.log(engine,'same-seal mutation displayed',exposed);
     if(!process.env.OBSERVE)assert.equal(exposed,0)
   }else{
     await page.waitForSelector('#v-dist');const pending=page.waitForEvent('download');await page.click('#v-dl');
     const geo=JSON.parse(fs.readFileSync(await (await pending).path(),'utf8'));
     assert.equal(geo.features.length,195);assert.equal(geo.features.filter(f=>f.geometry.coordinates.length>1).length,4)
     console.log(engine,'valid reveal and 4 holes OK')
   }
 }}
 if(html)for(const width of [390,1200]){
   await page.setViewportSize({width,height:860});await page.goto('https://jasper.test/lab.html');
   await page.waitForSelector('#scene');await page.waitForTimeout(350);
   if(engine==='chromium'&&process.env.SHOTS)await page.screenshot({path:path.join(process.env.SHOTS,'lab'+width+'.png')});
   const code=await page.innerText('#ids');await page.click('#next');assert.notEqual(code,await page.innerText('#ids'));
   await page.selectOption('#layer','error');await page.focus('#turn');await page.keyboard.press('ArrowRight');
   await page.selectOption('#design','Landsat');await page.click('#counter');
   assert(await page.evaluate(()=>document.body.scrollWidth<=innerWidth+1));
   console.log(engine,width,'lab OK')
 }
 console.log(engine,'script errors',errors);if(!process.env.OBSERVE)assert.equal(errors.length,0);
 }finally{await browser.close()}
}
})().catch(e=>{console.error(e);process.exitCode=1})

