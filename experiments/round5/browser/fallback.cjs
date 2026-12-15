const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert');
(async()=>{
const b=await chromium.launch({executablePath:process.env.CHROME_PATH||undefined,args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
try{
 const p=await b.newPage();p.setDefaultTimeout(50000);
 const types={'.html':'text/html','.js':'text/javascript','.css':'text/css','.json':'application/json','.svg':'image/svg+xml','.png':'image/png'};
 let count=0,hill=0,lab=0;
 p.on("console",m=>{if(m.type()==="error")console.log(m.text().slice(0,85))});p.on("pageerror",e=>console.log('error',e.message));
 await p.route('https://tiles.maps.eox.at/**',r=>{count++;return r.abort()});
 await p.route('https://jasper.test/**',r=>{
 const u=new URL(r.request().url());const f=path.join(process.argv[2],u.pathname==='/'?'index.html':u.pathname.slice(1));
 if(f.endsWith('hillshade.png'))hill++;if(f.endsWith('Slope-Lab.html'))lab++;
 if(!fs.existsSync(f))return r.fulfill({status:404,body:''});
 return r.fulfill({body:fs.readFileSync(f),contentType:types[path.extname(f)]||'application/octet-stream'})});
 await p.goto('https://jasper.test/#/map?notour');
 await p.waitForSelector("#tile-message:visible").catch(async e=>{console.log(count,hill,(await p.innerText("body")).slice(0,400));throw e});
 await p.waitForSelector('[data-basemap="terrain"][aria-pressed="true"]');
 await p.waitForTimeout(400);console.log('aborted tiles',count,'hillshade requests',hill,'lab requests before click',lab);
 assert(count>=2&&hill>=1&&lab===0);
 await p.goto('https://jasper.test/?test#/methods?tab=report&notour');await p.click('a[href="Slope-Lab.html"]');await p.waitForSelector('#ids');
 console.log(await p.innerText('#counts'));assert.equal(lab,1);
}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
