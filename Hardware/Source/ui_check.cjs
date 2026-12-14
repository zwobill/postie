const fs=require('fs'),assert=require('assert'),{chromium}=require('playwright-core');
(async()=>{
 const browser=await chromium.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true,args:['--enable-unsafe-swiftshader']});
 try{
 const page=await browser.newPage({viewport:{width:1080,height:780}});page.on('pageerror',e=>console.error(e));page.on('console',m=>{if(m.type()==='error')console.log(m.text().slice(0,260))});
 await page.goto(require('url').pathToFileURL(require('path').resolve('View assembly.html')).href);await page.waitForSelector('body[data-meshes="242"]',{timeout:10000});
 const shot=async name=>{await page.evaluate(()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok))));await page.screenshot({path:process.env.T+'/shot'+name+'.png'})}
 await shot('1');await page.locator('#dock').click();assert.equal(await page.locator('#dock').textContent(),'Travel');await shot('7');await page.locator('#dock').click();await page.locator('#back').click();await shot('2');
 await page.locator('#explode').fill('85');await shot('3');
 for(let i=0;i<11;i++){await page.locator('nav button').nth(i).click();const path=decodeURIComponent(await page.locator('footer a').getAttribute('href'));assert(fs.existsSync(path),path)}
 await shot('8');await page.locator('#hardware').click();
 await shot('5');for(let j=0;j<16;j++){await page.locator('#hardwareRows button').nth(j).click();assert(await page.locator('footer strong').textContent())}
 console.log('16 hardware groups tested');await page.locator('#hardware').click();
 await page.setViewportSize({width:390,height:844});await page.locator('#home').click();await shot('4');
 await page.goto(require('url').pathToFileURL(require('path').resolve('View assembly.html')).href+'#Projector');await page.waitForSelector('footer strong:text("TI projection module")');await shot('6');
 console.log('30 printed meshes and 212 hardware meshes, 11 plate links, slider and access view tested')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
