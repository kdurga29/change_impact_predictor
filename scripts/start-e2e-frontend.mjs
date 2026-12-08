// Next rewrites are compiled into the production output. Build with the same
// isolated API URL that the browser harness uses before starting standalone.
import { spawnSync } from 'node:child_process';
import { resolve } from 'node:path';

const result=spawnSync(process.execPath,[resolve('scripts/build-frontend.mjs')],{
  stdio:'inherit',env:process.env,windowsHide:true,
});
if(result.error) throw result.error;
if(result.status!==0) process.exit(result.status||1);
process.argv.push('--port','3010');
await import('./start-frontend.mjs');
