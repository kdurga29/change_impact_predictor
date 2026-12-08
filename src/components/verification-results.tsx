import type { PatchVerification } from '@/lib/api';

export function VerificationResults({verification}:{verification:PatchVerification}) {
 const runs=verification.runs;
 if(!runs)return <p>{verification.reason||'No test execution has been recorded.'}</p>;
 const stages=['baseline','changed','corrected'] as const;
 const tests=new Map(stages.flatMap(stage=>runs[stage].tests.map(t=>[`${t.class}:${t.name}`,t] as const)));
 return <section className="verification-results" aria-label="Verification results">
  <div className="panel-heading"><h3>Verification Results</h3><span className="badge">{verification.verified?'Selected tests verified':'Verification unsuccessful'}</span></div>
  <p>Recorded test durations: {stages.map(stage=>`${stage} ${runs[stage].tests.reduce((total,t)=>total+t.duration_seconds,0).toFixed(3)} s`).join(' · ')}. These totals exclude sandbox startup.</p>
  <div className="table-scroll"><table><thead><tr><th>Test</th>{stages.map(stage=><th key={stage}>{stage[0].toUpperCase()+stage.slice(1)}</th>)}</tr></thead><tbody>{Array.from(tests.entries()).map(([key,test])=><tr key={key}><th scope="row"><code>{test.class}.{test.name}</code></th>{stages.map(stage=>{const observation=runs[stage].tests.find(t=>t.class===test.class&&t.name===test.name);return <td key={stage} className={observation?.state==='passed'?'pass':'fail'}>{observation?.state||'not collected'}{observation&&<small>{observation.duration_seconds.toFixed(3)} s</small>}{observation?.traceback&&<details><summary>Failure details</summary><pre>{observation.traceback}</pre></details>}</td>;})}</tr>)}</tbody></table></div>
  {verification.reason&&<p className="notice">{verification.reason}</p>}
 </section>;
}
