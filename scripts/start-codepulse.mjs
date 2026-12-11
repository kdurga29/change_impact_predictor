// One local supervisor. Never terminate servers that this invocation did not start.
import {spawn, spawnSync} from 'node:child_process';
import {existsSync, mkdirSync, openSync, closeSync, unlinkSync, writeFileSync} from 'node:fs';
import {resolve, dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createServer} from 'node:net';

const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
process.chdir(root);
const args=new Set(process.argv.slice(2));
for(const arg of args) if(!['--dev','--integrations','--light-ai','--postgres','--check'].includes(arg)) throw Error(`Unknown option: ${arg}`);
if(args.has('--light-ai')&&args.has('--integrations'))throw Error('Choose either --light-ai or --integrations, not both.');
if(args.has('--light-ai')&&args.has('--postgres'))throw Error('--light-ai uses the lightweight SQLite profile; choose --integrations --postgres for full AI.');
const python=resolve(root,process.platform==='win32'?'.venv/Scripts/python.exe':'.venv/bin/python');
const children=[];
const directory=resolve(root,'.codepulse');
mkdirSync(directory,{recursive:true});
const lock=resolve(directory,'startup.lock');
let locked=false,stopping=false;
async function request(url){try{const response=await fetch(url,{signal:AbortSignal.timeout(2500)});return {status:response.status,body:await response.json()};}catch{return null;}}
function apiHealthy(value){return value?.status===200&&value.body.status==='ok'&&value.body.ranker==='static distance baseline';}
async function portFree(port){return new Promise(done=>{const socket=createServer();socket.once('error',()=>done(false));socket.listen(port,'127.0.0.1',()=>socket.close(()=>done(true)));});}
function start(command,arguments_,env=process.env){const child=spawn(command,arguments_,{cwd:root,env,stdio:'inherit',windowsHide:true});children.push(child);child.on('error',error=>{console.error(error.message);stop(1);});child.on('exit',code=>{if(!stopping){console.error(`Application component exited (${code}).`);stop(code||1);}});return child;}
function stop(code=0){if(stopping)return;stopping=true;for(const child of children){if(child.exitCode===null){if(process.platform==='win32')spawnSync('taskkill',['/pid',String(child.pid),'/t','/f'],{windowsHide:true,stdio:'ignore'});else child.kill('SIGTERM');}}if(locked){try{unlinkSync(lock);}catch{}}process.exitCode=code;}
async function waitFor(url,predicate){const deadline=Date.now()+90000;while(Date.now()<deadline){if(stopping)throw Error('Startup failed.');const value=await request(url);if(predicate(value))return;await new Promise(done=>setTimeout(done,1000));}throw Error(`Timed out waiting for ${url}. Inspect the server output above.`);}
process.once('SIGINT',()=>stop());process.once('SIGTERM',()=>stop());process.once('exit',()=>{if(locked)try{unlinkSync(lock);}catch{}});
try{
 if(!existsSync(python))throw Error('Project virtual environment is missing. Create .venv and install requirements.txt first.');
 const dependencies=spawnSync(python,['-c',"import importlib.util; names=['uvicorn','fastapi','sqlalchemy','pydantic','networkx']; missing=[n for n in names if importlib.util.find_spec(n) is None]; print('Missing dependencies: '+', '.join(missing) if missing else 'Python environment: required startup dependencies found.'); raise SystemExit(bool(missing))"],{cwd:root,encoding:'utf8',windowsHide:true,timeout:15000});
 console.log(dependencies.stdout?.trim());if(dependencies.status!==0)throw Error('Install the required packages with .venv/Scripts/python.exe -m pip install -r requirements.txt.');
 const current=await request('http://127.0.0.1:8000/api/health');
 if(args.has('--check')){const ready=await request('http://127.0.0.1:8000/api/ready'),frontendProxy=apiHealthy(await request('http://127.0.0.1:3000/api/backend/health'));console.log(JSON.stringify({backend:apiHealthy(current),ready,frontendProxy},null,2));process.exitCode=apiHealthy(current)&&ready?.status===200&&frontendProxy?0:1;}
 else{
  try{closeSync(openSync(lock,'wx'));locked=true;writeFileSync(lock,String(process.pid));}catch{throw Error('Another CodePulse supervisor owns .codepulse/startup.lock. Stop that supervisor first; if it crashed, verify its recorded PID is gone before removing the lock.');}
  if(args.has('--integrations')&&process.platform==='win32'){const budget=spawnSync(python,['-c','from scripts.validate_sequential import memory; import json; print(json.dumps(memory()))'],{cwd:root,encoding:'utf8',windowsHide:true,timeout:15000});if(budget.status!==0)throw Error('Cannot verify memory headroom for local AI.');const memory=JSON.parse(budget.stdout);console.log('Memory budget:',memory);if(memory.free_commit_mib<3072||memory.free_physical_mib<1024)throw Error('Local AI startup needs at least 1024 MiB free RAM and 3072 MiB commit headroom. Close memory-heavy applications, or start without --integrations.');}
  if(args.has('--light-ai')&&process.platform==='win32'){const budget=spawnSync(python,['-c','from scripts.validate_sequential import memory; import json; print(json.dumps(memory()))'],{cwd:root,encoding:'utf8',windowsHide:true,timeout:15000});if(budget.status!==0)throw Error('Cannot verify memory headroom for lightweight AI.');const memory=JSON.parse(budget.stdout);console.log('Light AI memory budget:',memory);if(memory.free_commit_mib<2048||memory.free_physical_mib<768)throw Error('Light AI startup needs at least 768 MiB free RAM and 2048 MiB commit headroom. Model loads have higher on-demand thresholds.');}
  if(args.has('--postgres')&&!apiHealthy(current)){const database=spawnSync(python,['-m','scripts.start_local_postgres'],{cwd:root,encoding:'utf8',windowsHide:true,timeout:35000});if(database.status!==0)throw Error('Could not start the prepared PostgreSQL cluster. Inspect .codepulse/production-postgres/control.log.');console.log(database.stdout.trim());}
  if(apiHealthy(current)){if(args.has('--integrations')||args.has('--postgres'))throw Error('An API is already running. Stop its owning terminal before changing its service profile.');console.log('Reusing the healthy CodePulse API on port 8000.');}
  else{if(!await portFree(8000))throw Error('Port 8000 belongs to another service. Stop its owning terminal or correct its configuration. No process was stopped.');start(python,['run.py',...(args.has('--integrations')?['--local-integrations']:[]),...(args.has('--light-ai')?['--profile','light-ai']:[]),...(args.has('--postgres')?['--postgres']:[])]);await waitFor('http://127.0.0.1:8000/api/health',apiHealthy);}
  if(!await portFree(3000)){if(!apiHealthy(await request('http://127.0.0.1:3000/api/backend/health')))throw Error('Port 3000 is occupied but its API proxy does not reach CodePulse. Correct CODEPULSE_API_URL and restart the owning frontend.');console.log('Reusing the CodePulse frontend on port 3000.');}
  else{const env={...process.env,CODEPULSE_API_URL:'http://127.0.0.1:8000',NEXT_TELEMETRY_DISABLED:'1',NODE_OPTIONS:process.env.NODE_OPTIONS||(args.has('--light-ai')?'--max-old-space-size=768':'--max-old-space-size=1536')};if(args.has('--dev'))start(process.execPath,[resolve(root,'node_modules/next/dist/bin/next'),'dev','--hostname','127.0.0.1','--port','3000'],env);else{if(!existsSync(resolve(root,'.next/standalone/server.js')))throw Error('Run npm run build once, or use npm run app:dev.');start(process.execPath,[resolve(root,'scripts/start-frontend.mjs')],env);}await waitFor('http://127.0.0.1:3000/api/backend/health',apiHealthy);}
  const ready=await request('http://127.0.0.1:8000/api/ready');if(ready?.status!==200)throw Error('The API started but readiness failed. Inspect configured database/worker services.');
  console.log('\nCodePulse is ready: http://127.0.0.1:3000\nPress Ctrl+C to stop only components started by this supervisor.');
  if(!children.length)stop();
 }
}catch(error){console.error(`CodePulse startup: ${error.message}`);stop(1);}
