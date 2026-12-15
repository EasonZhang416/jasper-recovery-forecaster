// Run with PATCHED_ROOT set to the regenerated site directory.
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
(async()=>{const b=await chromium.launch(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{});
try{const p=await b.newPage();const fs=require('node:fs'), path=require('node:path');
const root=process.env.PATCHED_ROOT;const types={'.html':'text/html','.js':'text/javascript','.css':'text/css','.json':'application/json','.svg':'image/svg+xml'};
await p.route('https://jasper.test/**',async r=>{const url=new URL(r.request().url());const name=url.pathname==='/'?'index.html':decodeURIComponent(url.pathname.slice(1));const f=path.join(root,name);
if(!fs.existsSync(f))return r.fulfill({status:404,body:''});await r.fulfill({body:fs.readFileSync(f),contentType:types[path.extname(f)]||'application/octet-stream'})});
await p.goto('https://jasper.test/#/visits?notour');
await p.locator('input[data-i]').first().check();await p.click('#v-lock');
await p.route('**/data/eight_visits_reveal.json',async r=>{const doc=JSON.parse(fs.readFileSync(path.join(root,'data/eight_visits_reveal.json'),'utf8'));doc.seal='fixture-wrong-release';await r.fulfill({json:doc})});
await p.click('#v-reveal');await p.waitForFunction(()=>document.querySelector('#v-status').textContent.includes('could not be loaded'));
if(await p.locator('#v-dist').count())throw Error('mixed releases shown');console.log('different-release reveal refused');
const download=p.waitForEvent('download');await p.click('#v-dl');const f=await download;
const g=JSON.parse(fs.readFileSync(await f.path(),'utf8'));const holes=g.features.filter(x=>x.geometry.type==='Polygon'&&x.geometry.coordinates.length>1).length;
if(holes!==4||g.features.some(x=>!('road_distance_is_upper_bound' in x.properties)))throw Error('incomplete exported evidence');console.log('download preserved four holes and coverage metadata')}
finally{await b.close()}})().catch(e=>{console.error(e);process.exitCode=1})
