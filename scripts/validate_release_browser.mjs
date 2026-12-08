// Actual Requests UI plus strict CSP. Never substitutes a mock for unavailable AI.
import {chromium,expect} from '@playwright/test';
import {writeFile} from 'node:fs/promises';
const output=process.env.CODEPULSE_BROWSER_REPORT||'docs/benchmarks/release-repository-browser.json';
const browser=await chromium.launch({headless:true});
const page=await browser.newPage({baseURL:'http://127.0.0.1:3000',viewport:{width:1440,height:1000}});
const report={scope:'Actual imported Requests on the running local API. AI/Redis/Docker/database backend checks are separately reported, not mocked.',checks:[],page_errors:[]};
page.on('pageerror',error=>report.page_errors.push(error.message));
async function check(name,fn){const started=Date.now();try{const result=await fn();report.checks.push({name,passed:true,result,elapsed_seconds:(Date.now()-started)/1000});console.log('PASS',name);}catch(error){report.checks.push({name,passed:false,error:error.stack});console.log('FAIL',name,error.message);}await writeFile(output,JSON.stringify(report,null,2));}
const section=name=>page.getByRole('complementary',{name:'Project sections'}).getByRole('button',{name,exact:true});
let root,projectId;
try{
 await check('Strict script CSP, fresh nonces, hydrated frontend and blocked injected inline script',async()=>{
  const response=await page.goto('/');const csp=response.headers()['content-security-policy'];
  expect(csp).toContain("'strict-dynamic'");expect(csp).not.toContain("'unsafe-eval'");
  expect(csp.split(';').find(x=>x.includes('script-src'))).not.toContain("'unsafe-inline'");
  const second=await page.request.get('/');expect(second.headers()['content-security-policy']).not.toBe(csp);
  // Test parser-inserted attacker HTML. Browser automation's addScriptTag/eval
  // runs through privileged execution and is not an HTML-injection CSP test.
  await page.route('**/features',async route=>{const response=await route.fetch();const html=await response.text();
   await route.fulfill({response,body:html.replace('</head>','<script>window.__codepulse_csp_probe=true</script></head>')});});
  await page.goto('/features');
  expect(await page.evaluate(()=>window.__codepulse_csp_probe)).toBeUndefined();
  await page.unroute('**/features');
  return {csp,nonce_changes:true,inline_injection_blocked:true};
 });
 await check('Create isolated account/project and import actual Requests archive',async()=>{
  await page.goto('/register');await page.getByLabel('Email address').fill(`release-${Date.now()}@validation.test`);
  await page.getByLabel('Password',{exact:true}).fill('release browser validation password');
  await page.getByRole('button',{name:'Create account',exact:false}).click();await page.waitForURL('**/workspace');
  await page.getByLabel('Project name',{exact:true}).fill('Release Requests validation');await page.getByRole('button',{name:'Create project'}).click();
  await page.waitForURL(/\/workspace\/[a-f0-9]+$/);projectId=page.url().split('/').at(-1);root='/api/projects/'+projectId;
  await section('Import repository').click();await page.getByLabel('Snapshot label').fill('Actual Requests');
  await page.getByLabel('Repository archive').setInputFiles('.codepulse/requests-imported.zip');await page.getByRole('button',{name:'Import ZIP'}).click();
  await expect(page.getByRole('heading',{name:'Compare snapshots or investigate a function'})).toBeVisible();return {projectId};
 });
 await check('Actual repository-wide source retrieval arrives over event stream; no fake AI answer',async()=>{
  await section('AI Code Assistant').click();await page.getByLabel('Question',{exact:true}).fill('How are requests prepared and sent?');
  const stream=page.waitForResponse(r=>r.url().endsWith('/events')&&r.status()===200);
  await page.getByRole('button',{name:'Investigate source'}).click();await stream;
  await expect(page.getByRole('heading',{name:'Investigation trace'})).toBeVisible({timeout:30000});
  await expect(page.getByRole('heading',{name:'Source evidence',exact:true}).first()).toBeVisible();
  await expect(page.getByRole('heading',{name:'Source evidence',exact:true}).last()).toBeVisible();
  await expect(page.getByText('Local AI is not configured.',{exact:false})).toBeVisible();
  return {actual_source_retrieval:true,real_ai_verified:false,reason:'Ubuntu/Ollama unavailable; explicit retrieval-only state'};
 });
 await check('Actual Requests analysis, sparse explanations, grouped test pagination and export',async()=>{
  await section('Change impact').click();await page.getByRole('article').filter({has:page.getByRole('heading',{name:'Compare snapshots or investigate a function',exact:true})}).getByRole('combobox').last().selectOption('requests.sessions.Session.request');
  await page.getByRole('button',{name:'Analyze impact'}).click();await expect(page.getByRole('heading',{name:'Change Impact Analysis'})).toBeVisible({timeout:30000});
  await expect(page.getByText('Imported repositories use static call distance.',{exact:false})).toBeVisible();
  const unlinked=page.locator('details').filter({has:page.locator('summary', {hasText:'Unlinked tests'})}).first();await unlinked.locator('summary').click();
  await expect(unlinked.getByRole('button',{name:'Next unlinked tests',exact:true})).toBeEnabled();await unlinked.getByRole('button',{name:'Next unlinked tests',exact:true}).click();
  const download=page.waitForEvent('download');await page.getByRole('button',{name:/Export report/}).click();expect((await download).suggestedFilename()).toContain('.json');
 });
 await check('Preferences persist and mobile layout remains usable',async()=>{
  await section('Settings').click();await page.getByLabel('Appearance').selectOption('dark');await page.getByRole('button',{name:'Save preferences'}).click();
  await expect(page.locator('.workspace-status')).toHaveText('Done.');await page.reload();await expect(page.getByRole('heading',{name:'Release Requests validation',exact:true})).toBeVisible();
  await section('Settings').click();await expect(page.getByLabel('Appearance')).toHaveValue('dark');await page.setViewportSize({width:390,height:844});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await page.screenshot({path:'docs/screenshots/completion/requests-mobile.png',fullPage:true});
 });
}finally{
 if(root){const deleted=await page.request.delete(root);report.deleted_own_validation_project=deleted.ok();}
 report.finished_at=new Date().toISOString();await writeFile(output,JSON.stringify(report,null,2));await browser.close();
}
if(report.checks.some(check=>!check.passed)||report.page_errors.length)process.exitCode=1;
