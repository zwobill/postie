const fs=require('fs'), assert=require('assert'),{chromium}=require('playwright-core');
const url=f=>require('url').pathToFileURL(require('path').resolve(f)).href;
(async()=>{
 const browser=await chromium.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true,args:['--enable-unsafe-swiftshader']});
 try{
 const p=await browser.newPage({viewport:{width:1140,height:850}});
 const errors=[];p.on('pageerror',e=>errors.push(e.message));
 const snap=async n=>p.screenshot({path:process.env.T+'/guide'+n+'.png'});
 for(const name of ['Start here.html','Wiring.html','Controls/Project.html']){
   await p.goto(url(name));
   assert(await p.evaluate(()=>Array.from(document.images).every(x=>x.complete&&x.naturalWidth)));
   for(const u of await p.locator('a').evaluateAll(a=>a.map(x=>x.href)))if(u.startsWith('file:'))assert(fs.existsSync(require('url').fileURLToPath(u)),u);
   for(const width of [390,1140]){
    await p.setViewportSize({width,height:850});
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+' '+width);
    if(name!=='Controls/Project.html')await snap(name[0]+width);
   }
   console.log(name, 'local links, images and page width checked at 390 and 1140 pixels')
 }
 await p.goto(url('Wiring.html'));
 const boxes=p.locator('input[data-port]');assert.equal(await boxes.count(),12);
 for(let i=0;i<12;i++)await boxes.nth(i).check();
 assert.equal(await p.locator('#tot').textContent(),'A 6/6 · B 6/6');
 await p.locator('#reset').click();assert.equal(await p.locator('#tot').textContent(),'A 0/6 · B 0/6');
 const gates=p.locator('.gate');assert.equal(await gates.count(),5);
 for(let i=0;i<5;i++)await gates.nth(i).check();
 assert.equal(await p.locator('#physical').textContent(),'5 of 5 observations recorded');
 await p.reload();assert.equal(await p.locator('#physical').textContent(),'0 of 5 observations recorded');
 for(const [i,sign,count,deg] of [[0,'1','700','180'],[1,'-1','-2800','360']]){
  await p.locator('#sign'+i).selectOption(sign);
  await p.locator('#raw'+i).fill(count);
  await p.locator('#deg'+i).fill(deg);
 }
 const cmd=await p.locator('#cmd').textContent();
 assert.equal(cmd,"python drive.py forward --lifted --motor-signs 1 -1 --encoder-signs 1 1 --cpr 1400 2800");
 await snap('cal');
 await p.locator('#deg1').fill('0');assert(!(await p.locator('#cmd').textContent()).includes('drive.py'));
 console.log('Signed calibration, incomplete measurements, reset, all 12 continuity checks passed');
 await p.goto(url('View assembly.html')+'#Bench');
 await p.waitForSelector('footer strong:text("Encoder test stand")');
 await p.goto(url('View assembly.html')+'#Wires');
 await p.waitForSelector('footer a[href="Wiring.html"]');
 await p.locator('footer a').click();
 await p.waitForSelector('#tot');
 console.log('Test stand, harness and pin map navigation passed');
 assert.deepEqual(errors,[])
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
