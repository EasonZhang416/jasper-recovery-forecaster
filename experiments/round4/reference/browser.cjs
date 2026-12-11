const {firefox,webkit,chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const {pathToFileURL}=require('node:url');
const {resolve}=require('node:path');
(async()=>{for(const [name,engine] of Object.entries({chromium,firefox,webkit})){
let b;try {b=await engine.launch(name==='chromium'&&process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{});
for(const width of [390,1200]){const p=await b.newPage({viewport:{width,height:900}});const errors=[];p.on('pageerror',e=>errors.push(e.message));
await p.goto(pathToFileURL(resolve(__dirname,'Field-evidence.html')).href);
await p.selectOption('#pair',{index:1});await p.selectOption('#year','2026');if(!(await p.locator('#crop image').getAttribute('href')).startsWith('data:image/png'))throw Error('missing satellite raster');
const initial=await p.locator('#surface').evaluate(c=>c.toDataURL());await p.locator('#angle').focus();await p.keyboard.press('End');const rotated=await p.locator('#surface').evaluate(c=>c.toDataURL());
if(initial===rotated||!(await p.locator('#meshCaption').innerText()).includes('2026'))throw Error('terrain rotation/season failed');
await p.click('#fieldTab');await p.selectOption('#method','severity');const severity=await p.locator('#count').innerText();await p.selectOption('#method','published');const published=await p.locator('#count').innerText();if(severity===published)throw Error('unresponsive score');
const overflow=await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth);
console.log(JSON.stringify({name,width,prototype:true,severity,published,overflow,errors}));if(overflow||errors.length)process.exitCode=1;
await p.goto(process.env.JASPER_SITE || 'https://easonzhang416.github.io/jasper-recovery-forecaster/#/visits?notour');const picks=p.locator('input[data-i]');await picks.first().waitFor();const patches=await picks.count();await picks.first().check();await p.click('#v-lock');await p.click('#v-reveal');await p.locator('#v-dist svg').first().waitFor({timeout:15000});console.log(JSON.stringify({name,width,live:true,patches,errors}));if(patches!==195||errors.length)process.exitCode=1;await p.close()}
}catch(e){console.error(name,String(e));process.exitCode=1}finally{if(b)await b.close()}}})()
