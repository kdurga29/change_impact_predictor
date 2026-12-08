// Real imported-repository acceptance. No model responses are mocked.
import {chromium,expect} from '@playwright/test';
import {readFile,writeFile} from 'node:fs/promises';
const base=process.env.CODEPULSE_BROWSER_URL||'http://127.0.0.1:3000';
const output=process.env.CODEPULSE_BROWSER_REPORT||'docs/benchmarks/workspace-browser-validation.json';
const coldOnly=process.env.CODEPULSE_COLD_ONLY==='1';
const browser=await chromium.launch({headless:true});
const context=await browser.newContext({viewport:{width:1440,height:1000},baseURL:base});
const page=await context.newPage();
const report={started_at:new Date().toISOString(),scope:'Actual imported Requests source and existing public tqdm archives; real Ollama and semantic retrieval, no mocked AI responses.',checks:[],page_errors:[],http_errors:[]};
page.on('pageerror',e=>report.page_errors.push(e.message));
page.on('response',r=>{if(r.status()>=500)report.http_errors.push({url:r.url(),status:r.status()});});
async function check(name,fn){if(coldOnly&&report.checks.length>=3)return;const started=Date.now();try{const result=await fn();report.checks.push({name,passed:true,elapsed_seconds:(Date.now()-started)/1000,result});console.log('PASS',name);}catch(error){report.checks.push({name,passed:false,elapsed_seconds:(Date.now()-started)/1000,error:error.stack});console.log('FAIL',name,error.message);await page.screenshot({path:`docs/benchmarks/workspace-failure-${report.checks.length}.png`,fullPage:true}).catch(()=>{});}await writeFile(output,JSON.stringify(report,null,2));}
const section=name=>page.getByRole('complementary',{name:'Project sections'}).getByRole('button',{name,exact:true});
let projectId,requestSnapshot,investigation,firstTask;
try{
 await check('Sign in and create a separate validation project',async()=>{
  await page.goto('/login');await page.getByLabel('Email address').fill(process.env.CODEPULSE_VALIDATION_EMAIL||'requests-assistant-validation@validation.test');await page.getByLabel('Password',{exact:true}).fill('requests reproduction password');await page.getByRole('button',{name:'Sign in',exact:false}).click();await expect(page.getByRole('heading',{name:'Projects',exact:true})).toBeVisible();
  await page.getByLabel('Project name',{exact:true}).fill('Requests release validation');await page.getByRole('button',{name:'Create project'}).click();await expect(page.getByRole('heading',{name:'Requests release validation',exact:true,level:1})).toBeVisible();await page.waitForURL('**/workspace/*');projectId=page.url().split('/').at(-1);return {projectId};
 });
 if(!projectId)throw Error('Cannot continue without validation project');
 await check('Import the actual Requests snapshot through ZIP upload',async()=>{
  await section('Import repository').click();await page.getByLabel('Snapshot label').fill('Requests actual imported source');await page.getByLabel('Repository archive').setInputFiles('.codepulse/requests-imported.zip');await page.getByRole('button',{name:'Import ZIP'}).click();await expect(page.getByLabel('Changed function').locator('option').nth(1)).toBeAttached({timeout:30000});requestSnapshot=await page.getByLabel('Working snapshot').inputValue();return {snapshot:requestSnapshot};
 });
 await check('Repository-wide actual AI answer, semantic retrieval, progress and checkbox alignment',async()=>{
  await section('AI Code Assistant').click();await expect(page.getByLabel('Function to investigate')).toHaveValue('');await page.getByLabel('Question',{exact:true}).fill('How does Session.request prepare and send an HTTP request? Cite the source.');
  const checkbox=page.getByLabel('Let the local model choose read-only investigation steps');await checkbox.check();
  const input=await checkbox.boundingBox(),text=await page.locator('.checkbox-row span').boundingBox();expect(Math.abs((input.y+input.height/2)-(text.y+text.height/2))).toBeLessThan(4);
  const started=page.waitForResponse(r=>r.url().endsWith('/investigations')&&r.request().method()==='POST');await page.getByRole('button',{name:'Investigate source'}).click();const response=await started;expect(response.status()).toBe(202);firstTask=await response.json();
  await expect(page.getByRole('progressbar',{name:'Investigation progress'})).toBeVisible();await expect(page.getByRole('button',{name:'Cancel investigation'})).toBeVisible();await page.screenshot({path:'docs/benchmarks/requests-assistant-progress.png',fullPage:true});
  await expect(page.getByRole('heading',{name:'AI-selected source evidence'})).toBeVisible({timeout:195000});
  investigation=await (await page.request.get(`/api/projects/${projectId}/investigations/${firstTask.id}`)).json();
  expect(investigation.state).toBe('completed');expect(investigation.result.generation.provider).toBe('ollama');expect(investigation.result.generation.generated_tokens).toBeGreaterThan(0);expect(investigation.result.citations.length).toBeGreaterThan(0);expect(investigation.result.retrieval.semantic_available).toBe(true);expect(investigation.result.retrieval.semantic_candidates).toBeLessThanOrEqual(24);expect(investigation.result.agent_status).toBe('completed');expect(investigation.events.some(e=>e.stage==='retrieval')).toBe(true);expect(investigation.events.some(e=>e.stage==='answer')).toBe(true);
  await page.screenshot({path:'docs/benchmarks/requests-assistant-after.png',fullPage:true});await writeFile('docs/benchmarks/requests-assistant-after.json',JSON.stringify(investigation,null,2));return investigation;
 });
 await check('Cancellation during real model generation reaches the backend',async()=>{
  await page.getByLabel('Let the local model choose read-only investigation steps').uncheck();const started=page.waitForResponse(r=>r.url().endsWith('/investigations')&&r.request().method()==='POST');await page.getByRole('button',{name:'Investigate source'}).click();const task=await (await started).json();
  await expect(page.locator('.investigation-progress strong')).toHaveText(/Generating an answer/,{timeout:90000});await page.waitForTimeout(1200);const tick=Date.now();await page.getByRole('button',{name:'Cancel investigation'}).click();await expect(page.getByText('Investigation cancelled. Your repository was not modified.',{exact:true})).toBeVisible();const cancelled=await (await page.request.get(`/api/projects/${projectId}/investigations/${task.id}`)).json();expect(cancelled.state).toBe('cancelled');expect(Date.now()-tick).toBeLessThan(5000);return cancelled;
 });
 await check('Real inference deadline produces a visible timeout error',async()=>{
  // Shorten only this request's real deadline; all responses still come from
  // the real backend/Ollama. No route fulfills or fabricated model output.
  await page.route('**/investigations',async route=>{const payload=route.request().postDataJSON();await route.continue({postData:JSON.stringify({...payload,timeout_seconds:5})});},{times:1});
  const started=page.waitForResponse(r=>r.url().endsWith('/investigations')&&r.request().method()==='POST');await page.getByRole('button',{name:'Investigate source'}).click();const task=await (await started).json();
  await expect(page.getByRole('alert').filter({hasText:'Investigation reached its time limit.'})).toBeVisible({timeout:30000});return await (await page.request.get(`/api/projects/${projectId}/investigations/${task.id}`)).json();
 });
 await check('Requests impact analysis explains sparse links, static ranking and call categories',async()=>{
  await section('Change analysis').click();await page.getByLabel('Changed function').selectOption('requests._check_cryptography');await page.getByRole('button',{name:'Analyze impact'}).click();await expect(page.getByRole('heading',{name:'Change Impact Analysis'})).toBeVisible({timeout:30000});await expect(page.getByText(/Trained ML\/GNN checkpoints are evaluation artifacts/)).toBeVisible();await expect(page.getByRole('heading',{name:'Call resolution coverage'})).toBeVisible();await expect(page.getByText(/No connected callers were resolved/)).toBeVisible();
  await page.getByText(/^Unlinked tests \(/).click();expect(await page.locator('.test-recommendations tbody tr').count()).toBeLessThanOrEqual(40);await page.getByRole('button',{name:'Next unlinked tests',exact:true}).click();await expect(page.getByRole('navigation',{name:'unlinked tests pagination'})).toContainText('Page 2');
  const download=page.waitForEvent('download');await page.getByRole('button',{name:'Export report'}).click();const output=await download;await output.saveAs('docs/benchmarks/requests-workspace-analysis.json');const analysis=JSON.parse(await readFile('docs/benchmarks/requests-workspace-analysis.json','utf8'));expect(analysis.call_coverage.external).toBeGreaterThan(0);expect(analysis.call_coverage.unknown).toBeGreaterThan(0);return {summary:analysis.summary,coverage:analysis.call_coverage,dependency_context:analysis.dependency_context};
 });
 await check('Dependency list, source viewing, saved history and regression lab',async()=>{
  await page.getByRole('button',{name:'Dependency list',exact:true}).click();await page.getByRole('button',{name:/requests\._check_cryptography.*requests\/__init__.py/}).click();await page.getByRole('button',{name:/Open (?:src\/)?requests\/__init__.py:/}).click();await expect(page.locator('.source-view')).toContainText('def _check_cryptography');await page.getByRole('button',{name:'Close source'}).click();
  await section('History').click();await page.getByRole('button',{name:/Analysis complete/}).first().click();await expect(page.getByRole('heading',{name:'Change Impact Analysis'})).toBeVisible();await section('Regression testing').click();await expect(page.getByText(/Recommended tests come from the selected analysis/)).toBeVisible();await page.getByText(/^Unlinked tests \(/).click();expect(await page.locator('.test-recommendations tbody tr').count()).toBeLessThanOrEqual(40);
 });
 await check('Actual GitHub branch/commit lookup and second-revision comparison',async()=>{
  await section('Import repository').click();await page.getByLabel('Repository URL').fill('https://github.com/psf/requests');await page.getByRole('button',{name:'Load branches & commits'}).click();await expect(page.locator('#repository-refs option').first()).toBeAttached({timeout:45000});await page.getByLabel('Branch or commit').fill('v2.32.3');await page.getByLabel('Snapshot label').fill('Requests v2.32.3');await page.getByRole('button',{name:'Import revision'}).click();await expect(page.getByLabel('Working snapshot')).not.toHaveValue(requestSnapshot,{timeout:60000});await expect(page.getByLabel('Changed function').locator('option').nth(1)).toBeAttached();await page.getByLabel('Compare with a previous snapshot').selectOption(requestSnapshot);await page.getByRole('button',{name:'Analyze impact'}).click();await expect(page.getByRole('heading',{name:'Change Impact Analysis'})).toBeVisible({timeout:30000});
 });
 await check('Preferences, responsive workspace, persistence and sign-out',async()=>{
  await section('Settings').click();await page.getByLabel('Appearance').selectOption('dark');await page.getByLabel('Reduce graph motion').check();await page.getByRole('button',{name:'Save preferences'}).click();await expect(page.locator('.workspace-status')).toHaveText('Done.');await expect(page.locator('html')).toHaveAttribute('data-theme','dark');await page.setViewportSize({width:390,height:844});expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);await page.screenshot({path:'docs/benchmarks/requests-workspace-mobile.png',fullPage:true});await page.setViewportSize({width:1440,height:1000});await page.reload();await section('Settings').click();await expect(page.getByLabel('Reduce graph motion')).toBeChecked();await page.getByRole('button',{name:'Sign out'}).click();await expect(page.getByRole('heading',{name:'Sign in to your workspace'})).toBeVisible();
 });
}catch(error){report.fatal=error.stack;}finally{report.finished_at=new Date().toISOString();await writeFile(output,JSON.stringify(report,null,2));await browser.close();}
if(report.fatal||report.checks.some(c=>!c.passed)||report.page_errors.length)process.exitCode=1;
