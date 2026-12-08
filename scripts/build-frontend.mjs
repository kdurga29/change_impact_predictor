// Bound compiler parallelism on the project's 6 GiB development machine.
import {spawn} from 'node:child_process';
import {resolve,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
const args=process.argv.slice(2);
const child=spawn(process.execPath,['--max-old-space-size=1024',resolve(root,'node_modules/next/dist/bin/next'),'build','--webpack',...args.filter(arg=>arg!=='--webpack')],{
 cwd:root,stdio:'inherit',windowsHide:true,
 env:{...process.env,NODE_OPTIONS:process.env.NODE_OPTIONS||'--max-old-space-size=1024',RAYON_NUM_THREADS:'1',NEXT_TELEMETRY_DISABLED:'1'},
});
child.on('error',error=>{console.error(error.message);process.exitCode=1;});
child.on('exit',code=>{process.exitCode=code??1;});
