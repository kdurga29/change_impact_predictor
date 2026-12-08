'use client';
import dynamic from 'next/dynamic';
import { Component, useEffect, useRef, useState, type ReactNode } from 'react';
import {Maximize,Minus,Plus,RotateCcw} from 'lucide-react';
import { useReducedMotion } from 'motion/react';
import { usePreferences } from '@/lib/store';
import type { Analysis, ImpactNode } from '@/lib/api';
import { Button } from './ui/button';
const Scene=dynamic(()=>import('./graph-scene'),{ssr:false,loading:()=> <p className="empty">Loading graph…</p>});
class GraphBoundary extends Component<{children:ReactNode},{failed:boolean}>{state={failed:false};static getDerivedStateFromError(){return {failed:true};}render(){return this.state.failed?<p className="notice">3D is unavailable. Explore the dependency list below.</p>:this.props.children;}}
export function Explorer({analysis,onSource}:{analysis:Analysis;onSource?:(node:ImpactNode)=>void}){
 const [mode,setMode]=useState('list'),[supported,setSupported]=useState(false),[query,setQuery]=useState(''),[filter,setFilter]=useState('all'),[selected,setSelected]=useState<ImpactNode|null>(null);
 const [reset,setReset]=useState(0),[zoom,setZoom]=useState(0);const canvas=useRef<HTMLDivElement>(null);
 const reduced=useReducedMotion();const motion=usePreferences(s=>s.motion);
 useEffect(()=>setSelected(null),[analysis]);
 useEffect(()=>{try{const probe=document.createElement('canvas'),gl=probe.getContext('webgl2');const supported=!!gl;gl?.getExtension('WEBGL_lose_context')?.loseContext();setSupported(supported);if(supported&&!matchMedia('(max-width: 700px)').matches)setMode('3d');}catch{setSupported(false);}},[]);
 const all=analysis.affected.filter(n=>n.id.toLowerCase().includes(query.toLowerCase())&&(filter==='all'||(filter==='tests'?n.test:n.distance===0)));
 const nodes=all.slice(0,120);
 return <article className="panel explorer"><div className="panel-heading"><div><h2>Impact explorer</h2></div><div className="segmented" aria-label="Graph view"><Button size="sm" variant={mode==='3d'?'default':'ghost'} disabled={!supported} onClick={()=>setMode('3d')}>3D</Button><Button size="sm" variant={mode==='list'?'default':'ghost'} onClick={()=>setMode('list')}>Dependency list</Button></div></div>
 <div className="filter-row"><label>Search functions<input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Find a function…"/></label><label>Show<select value={filter} onChange={e=>setFilter(e.target.value)}><option value="all">All affected code</option><option value="changed">Changed functions</option><option value="tests">Connected tests</option></select></label></div>
 {!analysis.graph_edges.length&&<p className="notice">No internal call connections were resolved in this result. Review the source and dependency list; dynamic calls and external libraries may still affect behavior.</p>}
 {mode==='3d'&&<><div className="graph-toolbar"><Button size="sm" variant="outline" aria-label="Reset graph camera" onClick={()=>setReset(v=>v+1)}><RotateCcw size={14}/>Reset camera</Button><Button size="sm" variant="outline" aria-label="Zoom in" onClick={()=>setZoom(v=>v+1)}><Plus size={14}/></Button><Button size="sm" variant="outline" aria-label="Zoom out" onClick={()=>setZoom(v=>v-1)}><Minus size={14}/></Button><Button size="sm" variant="outline" aria-label="Explore graph fullscreen" onClick={()=>void canvas.current?.requestFullscreen().catch(()=>{})}><Maximize size={14}/></Button><span className="muted">Resolved repository calls · select a node to open its source</span></div><div className="graph-canvas" ref={canvas}>{nodes.length?<GraphBoundary><Scene analysis={analysis} nodes={nodes} onSelect={setSelected} moving={!reduced&&motion} reset={reset} zoom={zoom} selected={selected}/></GraphBoundary>:<div className="graph-empty" role="status"><h3>{analysis.affected.length?'No functions match these filters.':'No affected functions were discovered.'}</h3><p>{analysis.affected.length?'Try a different search or filter.':'Static analysis found no resolved impact for this selection. Dynamic calls and unresolved dependencies may still matter.'}</p></div>}</div><p className="muted">Drag to rotate · scroll to zoom · select a node. Showing {nodes.length} of {all.length} matching nodes.</p></>}
 {mode==='list'&&<div className="dependency-list">{all.length?all.map(node=><button className="dependency-row" aria-pressed={selected?.id===node.id} key={node.id} onClick={()=>setSelected(node)}><span className={`node-dot ${node.distance===0?'changed':node.test?'test':''}`}/><span><b>{node.id}</b><small>{node.file}:{node.line} · {node.distance} hops</small></span><span>↗</span></button>):<div className="empty"><h3>{analysis.affected.length?'No functions match these filters.':'No affected functions were discovered.'}</h3><p>{analysis.affected.length?'Try a different search or filter.':'Static analysis found no resolved impact for this selection. Dynamic calls and unresolved dependencies may still matter.'}</p></div>}</div>}
 <div className="legend"><span><i className="node-dot changed"/> Changed</span><span><i className="node-dot"/> Affected</span><span><i className="node-dot test"/> Test</span></div>
 {selected&&<div className="source-detail"><b>{selected.id}</b><p>{selected.path.join(' → ')}</p><Button variant="outline" size="sm" onClick={()=>onSource?.(selected)} disabled={!onSource}>Open {selected.file}:{selected.line}</Button></div>}
 </article>;
}
