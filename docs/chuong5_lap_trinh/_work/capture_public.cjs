const {chromium}=require('C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1119-907-0_26.1119.907.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules/playwright');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try {
  const page=await browser.newPage({viewport:{width:1440,height:900},deviceScaleFactor:1});
  for(const [route,file] of [['/','01_trang_chu.png'],['/login','02_dang_nhap.png'],['/register','03_dang_ky.png']]) {
   await page.goto('http://localhost:5173'+route,{waitUntil:'networkidle'});
   await page.evaluate(()=>document.fonts.ready);
   await page.screenshot({path:'docs/chuong5_lap_trinh/screenshots/'+file,fullPage:true});
   console.log(file,await page.title());
  }
 } finally {await browser.close();}
})();
