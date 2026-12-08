'use client';
import {useState} from 'react';
import type {ImpactNode} from '@/lib/api';
import {Button} from './ui/button';

const size=20;
function Pager({page,count,onChange,label}:{page:number;count:number;onChange:(page:number)=>void;label:string}){
 const pages=Math.max(1,Math.ceil(count/size));
 return count>size?<nav className="pagination" aria-label={`${label} pagination`}><Button size="sm" variant="outline" disabled={page===0} onClick={()=>onChange(page-1)}>Previous {label}</Button><span>Page {page+1} of {pages} · {count} tests</span><Button size="sm" variant="outline" disabled={page>=pages-1} onClick={()=>onChange(page+1)}>Next {label}</Button></nav>:null;
}
function Table({tests,unlinked=false}:{tests:ImpactNode[];unlinked?:boolean}){
 return <div className="table-scroll"><table><caption className="sr-only">{unlinked?'Unlinked tests with no resolved static path':'Connected regression tests in priority order'}</caption><thead><tr><th>Test</th><th>Priority</th><th>Evidence</th>{!unlinked&&<th>Score</th>}</tr></thead><tbody>{tests.map(t=><tr key={t.id}><td><code>{t.id}</code></td><td><span className="badge">{unlinked?'Unlinked':t.priority||'Review'}</span></td><td>{t.reason||'No resolved static call path; dynamic dependencies may still exist.'}</td>{!unlinked&&<td>{t.score.toFixed(3)}</td>}</tr>)}</tbody></table></div>;
}
export function TestRecommendations({tests}:{tests:ImpactNode[]}){
 const [page,setPage]=useState(0),[unlinkedPage,setUnlinkedPage]=useState(0);
 const connected=tests.filter(t=>t.distance!==null),unlinked=tests.filter(t=>t.distance===null);
 const current=Math.min(page,Math.max(0,Math.ceil(connected.length/size)-1)),other=Math.min(unlinkedPage,Math.max(0,Math.ceil(unlinked.length/size)-1));
 const groups=new Map<string,ImpactNode[]>();
 for(const test of unlinked.slice(other*size,(other+1)*size)){const group=groups.get(test.file)||[];group.push(test);groups.set(test.file,group);}
 return <div className="test-recommendations"><h3>Connected tests ({connected.length})</h3>{connected.length?<><Table tests={connected.slice(current*size,(current+1)*size)}/><Pager page={current} count={connected.length} onChange={setPage} label="connected tests"/></>:<p className="notice">No tests have a resolved call path to this selection. This does not establish that tests are unaffected. Review source evidence, fixtures and the unlinked test groups.</p>}
 {!!unlinked.length&&<details className="test-group"><summary>Unlinked tests ({unlinked.length})</summary><p>Grouped by source file. No static path was resolved; these tests are not ranked at zero risk and have not been executed.</p>{Array.from(groups,([file,items])=><section key={file}><h4>{file}</h4><Table tests={items} unlinked/></section>)}<Pager page={other} count={unlinked.length} onChange={setUnlinkedPage} label="unlinked tests"/></details>}
 {!tests.length&&<p>No supported test functions were discovered. Check the imported source/test layout.</p>}
 </div>;
}
