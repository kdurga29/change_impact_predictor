'use client';
import dynamic from 'next/dynamic';
import {useEffect,useRef,useState} from 'react';
import {gsap} from 'gsap';
import {ScrollTrigger} from 'gsap/ScrollTrigger';
import {motion,useReducedMotion} from 'motion/react';
import Link from 'next/link';
import {ArrowUpRight,Pause,Play} from 'lucide-react';
import {Button} from './ui/button';
import {usePreferences} from '@/lib/store';
import {useAuthSession} from './auth-session';
const Observatory=dynamic(()=>import('./code-observatory'),{ssr:false,loading:()=> <div className="scene-fallback">Preparing the dependency visualization…</div>});
export function Hero(){
 const ref=useRef<HTMLElement>(null),scroll=useRef({value:0});
 const [supported,setSupported]=useState(false),[visible,setVisible]=useState(false),[paused,setPaused]=useState(false);
 const reduced=useReducedMotion(),motionEnabled=usePreferences(s=>s.motion);
 const {user:account,pending}=useAuthSession();
 const workspaceHref=Boolean(account)&&!pending?'/workspace':'/api/auth/login?post_login_redirect_url=%2Fworkspace&prompt=login';
 useEffect(()=>{
  try{const c=document.createElement('canvas'),gl=c.getContext('webgl2');setSupported(!!gl);gl?.getExtension('WEBGL_lose_context')?.loseContext();}catch{setSupported(false);}
  const observer=new IntersectionObserver(entries=>setVisible(entries[0].isIntersecting),{rootMargin:'80px'});
  const visibility=()=>setVisible(!document.hidden&&!!ref.current&&ref.current.getBoundingClientRect().bottom>0);
  if(ref.current)observer.observe(ref.current);document.addEventListener('visibilitychange',visibility);
  return()=>{observer.disconnect();document.removeEventListener('visibilitychange',visibility);};
 },[]);
 useEffect(()=>{if(reduced||!motionEnabled)return;gsap.registerPlugin(ScrollTrigger);const ctx=gsap.context(()=>{
  gsap.to(scroll.current,{value:1,ease:'none',scrollTrigger:{trigger:ref.current,start:'top top',end:'bottom top',scrub:1}});
 },ref);return()=>ctx.revert();},[reduced,motionEnabled]);
 const moving=visible&&!reduced&&motionEnabled&&!paused;
 return <section ref={ref} className="hero">
  <div className="hero-intro container"><motion.div className="hero-copy" initial={false} animate={{opacity:1}}>
   <p className="product-category"><span className="live-dot"/> Repository impact analysis</p>
    <h1>Understand every<br/><span>code change.</span></h1>
   <p className="hero-description">Follow resolved dependencies, find connected tests and inspect the source behind each result before you decide what to ship.</p>
   <Button asChild><Link href={workspaceHref}>Open workspace <ArrowUpRight size={17}/></Link></Button>
   <Link className="hero-demo-link" href="/demo">Explore the demo <ArrowUpRight size={15}/></Link>
   <p className="hero-footnote">Your original repository is never modified.</p>
  </motion.div><figure className="hero-visual" aria-label="Interactive dependency globe">
   {supported&&visible?<Observatory moving={moving} progress={scroll}/>:<div className="scene-fallback"><span className="fallback-node">subtotal()</span><span aria-hidden="true">↓</span><span>checkout() → invoice()</span><span>Connected regression tests</span><small>Accessible 2D alternative · illustrative example</small></div>}
   <figcaption><span>Dependency globe · move your cursor to explore</span><button type="button" className="scene-toggle" aria-label={paused?'Play visualization':'Pause visualization'} aria-pressed={paused} onClick={()=>setPaused(!paused)}>{paused?<Play size={14}/>:<Pause size={14}/>}</button></figcaption>
  </figure></div>
 </section>;
}
