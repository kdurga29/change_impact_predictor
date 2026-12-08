import {chromium} from '@playwright/test';
import {writeFile} from 'node:fs/promises';
const browser=await chromium.launch({headless:true});
const page=await browser.newPage({viewport:{width:1440,height:1000}});
const report={scope:'One local Chromium sample. Animation-frame cadence is not a GPU renderer benchmark or a latency guarantee.',pages:[]};
try{
 for(const route of ['/','/demo']){
  await page.goto('http://127.0.0.1:3000'+route);
  if(route==='/demo'){await page.getByRole('button',{name:'Analyze example',exact:true}).click();if(await page.getByRole('button',{name:'3D',exact:true}).isEnabled())await page.getByRole('button',{name:'3D',exact:true}).click();}
  const measured=await page.evaluate(async()=>{
   const nav=performance.getEntriesByType('navigation')[0];
   const intervals=[];let previous;
   await new Promise(resolve=>{const start=performance.now();function frame(now){if(previous!==undefined)intervals.push(now-previous);previous=now;if(now-start<2000)requestAnimationFrame(frame);else resolve();}requestAnimationFrame(frame);});
   intervals.sort((a,b)=>a-b);
   const canvas=document.querySelector('canvas');
   return {dom_content_loaded_ms:Math.round(nav.domContentLoadedEventEnd),load_ms:Math.round(nav.loadEventEnd),animation_frame_p95_ms:intervals[Math.floor(intervals.length*.95)],sample_frames:intervals.length,canvas:canvas?{width:canvas.width,height:canvas.height}:null,body_font:getComputedStyle(document.body).fontFamily,footer_font:getComputedStyle(document.querySelector('footer .brand')).fontFamily};
  });
  report.pages.push({route,...measured});
 }
 await page.goto('http://127.0.0.1:3000/login');await page.getByRole('button',{name:'Switch to dark mode'}).click();
 const theme=page.getByRole('button',{name:'Switch to light mode'});await theme.hover();
 report.dark_theme_hover=await theme.evaluate(el=>({color:getComputedStyle(el).color,icon_color:getComputedStyle(el.querySelector('svg')).color,background:getComputedStyle(el).backgroundColor}));
 await writeFile('docs/benchmarks/completion-frontend-performance.json',JSON.stringify(report,null,2));console.log(JSON.stringify(report,null,2));
}finally{await browser.close();}
