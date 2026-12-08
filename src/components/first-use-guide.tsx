'use client';
import {useEffect,useState} from 'react';
import {X,HelpCircle} from 'lucide-react';
const steps=['Create a project.','Import a repository.','Select a snapshot or function.','Analyze impact.','Investigate source.','Review corrections and verify tests.'];
export function FirstUseGuide(){
 const [open,setOpen]=useState(false);
 useEffect(()=>{setOpen(localStorage.getItem('codepulse-guide-dismissed')!=='1');},[]);
 if(!open)return <button className="guide-reopen" type="button" onClick={()=>setOpen(true)}><HelpCircle size={15}/> How to use</button>;
 return <aside className="first-use-guide panel" aria-label="How to use CodePulse"><button className="guide-close" type="button" aria-label="Dismiss guide" onClick={()=>{localStorage.setItem('codepulse-guide-dismissed','1');setOpen(false)}}><X size={16}/></button><h2>How to use CodePulse</h2><ol>{steps.map(step=><li key={step}>{step}</li>)}</ol><button className="text-link" type="button" onClick={()=>{localStorage.setItem('codepulse-guide-dismissed','1');setOpen(false)}}>Got it</button></aside>;
}
