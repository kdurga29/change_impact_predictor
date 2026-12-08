// Screenshots and browser measurements of the real local application.
import {chromium,expect} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import {mkdir,writeFile} from 'node:fs/promises';
const directory='docs/benchmarks/redesign-visuals';
await mkdir(directory,{recursive:true});
const browser=await chromium.launch({headless:true});
const context=await browser.newContext({baseURL:'http://127.0.0.1:3000',viewport:{width:1440,height:1000}});
const page=await context.newPage();
const report={started_at:new Date().toISOString(),pages:[],errors:[],webgl:{},scope:'Actual Chromium screenshots and layout/accessibility measurements. Illustrative hero; repository graphs use API results.'};
page.on('pageerror',e=>report.errors.push(e.message));
async function capture(name,width){
 await page.setViewportSize({width,height:width<768?844:1000});
 await page.screenshot({path:`${directory}/${name}-${width}.png`,fullPage:true,animations:'disabled'});
 const layout=await page.evaluate(()=>({width:innerWidth,documentWidth:document.documentElement.scrollWidth,headings:[...document.querySelectorAll('h1,h2')].filter(e=>e.getBoundingClientRect().width&&e.getBoundingClientRect().height).map(e=>e.textContent)}));
 report.pages.push({name,width,...layout,overflow:layout.documentWidth>width});
 expect(layout.documentWidth,`${name} must fit ${width}px`).toBeLessThanOrEqual(width);
}
try{
 for(const route of ['/','/features','/demo','/login','/register','/workspace']){
  const name=route==='/'?'home':route.slice(1);
  await page.goto(route);await page.locator('main').waitFor();
  if(route==='/'){
   await page.locator('canvas').waitFor({timeout:20000});
   report.webgl.canvas=await page.locator('canvas').evaluate(c=>({width:c.width,height:c.height,label:c.getAttribute('aria-label')}));
   const frames=await page.evaluate(()=>new Promise(resolve=>{const times=[];let last=performance.now();function frame(now){times.push(now-last);last=now;if(times.length<90)requestAnimationFrame(frame);else resolve(times);}requestAnimationFrame(frame);}));
   const ordered=frames.slice().sort((a,b)=>a-b);report.webgl.frame_intervals_ms={median:ordered[45],p95:ordered[85],samples:frames.length,scope:'Browser animation frames with visible WebGL, not GPU execution time'};
   await page.getByRole('button',{name:'Pause visualization',exact:true}).click();await expect(page.getByRole('button',{name:'Play visualization',exact:true})).toBeVisible();
  }
  for(const width of [1920,1440,1280,1024,768,390,360])await capture(name,width);
  await page.setViewportSize({width:1440,height:1000});
  const axe=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa']).analyze();
  report.pages.push({name,theme:'light',accessibility_violations:axe.violations});
  await page.getByRole('button',{name:'Switch to dark mode'}).click();
  await capture(`${name}-dark`,1440);await capture(`${name}-dark`,390);
  const dark=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa']).analyze();report.pages.push({name,theme:'dark',accessibility_violations:dark.violations});
  await page.getByRole('button',{name:'Switch to light mode'}).click();
 }
 await page.setViewportSize({width:390,height:844});await page.goto('/');
 await page.getByRole('button',{name:'Open navigation'}).click();await expect(page.getByRole('navigation',{name:'Main navigation'})).toBeVisible();
 await page.getByRole('navigation',{name:'Main navigation'}).getByRole('link',{name:'Features'}).click();await expect(page).toHaveURL(/features/);
 await page.emulateMedia({reducedMotion:'reduce'});await page.goto('/');await capture('home-reduced-motion',390);
 await page.emulateMedia({reducedMotion:'no-preference'});
 await page.goto('/login');await page.getByLabel('Email address').fill(process.env.CODEPULSE_VALIDATION_EMAIL||'requests-assistant-validation@validation.test');await page.getByLabel('Password',{exact:true}).fill('requests reproduction password');await page.getByRole('button',{name:'Sign in',exact:false}).click();await expect(page.getByRole('heading',{name:'Projects',exact:true})).toBeVisible();
 for(const width of [1920,1440,1280,1024,768,390,360])await capture('projects',width);
 const project=page.locator('.project-card').first();await expect(project).toBeVisible();await project.click();await page.getByRole('complementary',{name:'Project sections'}).waitFor();
 const section=name=>page.getByRole('complementary',{name:'Project sections'}).getByRole('button',{name,exact:true});
 await section('Change analysis').click();const options=await page.getByLabel('Working snapshot').locator('option').all();
 if(options.length>1){await page.getByLabel('Working snapshot').selectOption({index:1});await expect(page.getByLabel('Changed function').locator('option').nth(1)).toBeAttached();await page.getByRole('button',{name:'Analyze impact'}).click();await expect(page.getByRole('heading',{name:'Change Impact Analysis',exact:true})).toBeVisible({timeout:30000});}
 for(const tab of ['Overview','Import repository','Change analysis','AI Code Assistant','Regression testing','Fix Studio','History','Settings']){
  await section(tab).click();const name='workspace-'+tab.toLowerCase().replaceAll(' ','-');
  for(const width of [1920,1440,1280,1024,768,390,360])await capture(name,width);
  const axe=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa']).analyze();report.pages.push({name,accessibility_violations:axe.violations});
 }
 report.passed=report.errors.length===0&&report.pages.every(p=>!p.overflow&&(!p.accessibility_violations||!p.accessibility_violations.length));
}catch(error){report.fatal=error.stack;report.passed=false;}finally{
 report.finished_at=new Date().toISOString();await writeFile('docs/benchmarks/redesign-visuals.json',JSON.stringify(report,null,2));await browser.close();
}
console.log(JSON.stringify({passed:report.passed,captures:report.pages.filter(p=>p.width).length,errors:report.errors,fatal:report.fatal,accessibility:report.pages.filter(p=>p.accessibility_violations?.length).map(p=>({name:p.name,violations:p.accessibility_violations.map(v=>v.id)}))},null,2));
if(!report.passed)process.exitCode=1;
