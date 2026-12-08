'use client';
import Link from 'next/link';
import {useRouter} from 'next/navigation';
import {useEffect,useState} from 'react';
import {Eye,EyeOff,ArrowUpRight,ShieldCheck,Check,KeyRound} from 'lucide-react';
import {api} from '@/lib/api';
import {Button} from './ui/button';
import {OAuthProviderIcon,PulseMark} from './brand';
export function AuthForm({register=false}:{register?:boolean}){
 const router=useRouter();const [email,setEmail]=useState(''),[password,setPassword]=useState(''),[show,setShow]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const [mode,setMode]=useState<'sign-in'|'recover'>('sign-in'),[recoveryCode,setRecoveryCode]=useState(''),[providerStatus,setProviderStatus]=useState(''),[providerCheckFailed,setProviderCheckFailed]=useState(false);
 const [success,setSuccess]=useState('');
 const [providers,setProviders]=useState<{google:boolean;microsoft:boolean;github:boolean;public_base_url:string|null}|null>(null);
 useEffect(()=>{let active=true;api<{providers:{google:boolean;microsoft:boolean;github:boolean;public_base_url:string|null}}>('/auth/oauth/providers',undefined,undefined,{timeoutMs:8000}).then(result=>{if(active)setProviders(result.providers);}).catch(()=>{if(active){setProviders({google:false,microsoft:false,github:false,public_base_url:null});setProviderCheckFailed(true);}});
  const params=new URLSearchParams(window.location.search),outcome=params.get('oauth'),diagnostic=params.get('oauth_error');if(outcome==='failed'){const safeCode=diagnostic&&/^oauth_[a-z_]+$/.test(diagnostic)?diagnostic:null;setError(safeCode?`Social sign-in could not be completed (reference: ${safeCode}). Try again or use your email and password.`:'Social sign-in could not be completed. Try again or use your email and password.');}
  return()=>{active=false;};
 },[]);
 async function submit(e:React.FormEvent){e.preventDefault();setBusy(true);setError('');try{await api(`/auth/${register?'register':'login'}`,{email,password});router.push('/workspace');}catch(e){setError((e as Error).message);}finally{setBusy(false);}}
 async function recover(e:React.FormEvent){e.preventDefault();setBusy(true);setError('');setSuccess('');try{await api('/auth/recover',{email,recovery_code:recoveryCode,new_password:password});setSuccess('Password updated. Sign in with your new password.');setMode('sign-in');setPassword('');setRecoveryCode('');}catch(e){setError((e as Error).message);}finally{setBusy(false);}}
 function provider(name:'google'|'microsoft'|'github'){if(!providers?.[name])return;setProviderStatus('Redirecting to the provider…');const path=`/api/auth/oauth/${name}/start`;window.location.assign(`${providers.public_base_url||window.location.origin}${path}`);}
 return <div className="auth-shell container"><section className="auth-context"><p className="product-category">CodePulse workspace</p><h1>Review code changes<br/><em>with source evidence.</em></h1><p>Keep repositories, change analyses and review history together in one focused workspace.</p><div className="auth-diagram" aria-hidden="true"><span>Source</span><span>Impact</span><span>Evidence</span></div><p className="auth-security"><ShieldCheck size={17}/> Original repositories remain untouched.</p></section>
 <form className="auth-form" onSubmit={mode==='recover'?recover:submit} aria-busy={busy}>
  <div className="auth-form-heading"><div className="auth-form-mark"><PulseMark className="brand-mark"/></div><h2>{mode==='recover'?(register?'Account recovery':'Recover your account'):(register?'Create your account':'Sign in to CodePulse')}</h2><p>{mode==='recover'?'Use an existing recovery code to replace the password and revoke active sessions.':(register?'Create a workspace for your repositories and analyses.':'Continue to your projects and saved analyses.')}</p></div>
  {mode==='sign-in'&&<div className="social-auth" aria-label={register?'Social account creation options':'Social sign-in options'}>{(['google','microsoft','github'] as const).map(name=><button type="button" key={name} disabled={!providers?.[name]||busy} onClick={()=>provider(name)}><OAuthProviderIcon provider={name}/><span>Continue with {name==='google'?'Google':name==='microsoft'?'Microsoft':'GitHub'}</span><ArrowUpRight className="provider-arrow" size={15}/></button>)}</div>}
  {mode==='sign-in'&&<div className="auth-divider"><span>{register?'or create with email':'or continue with email'}</span></div>}
  <label htmlFor="auth-email">Email address</label><input id="auth-email" type="email" autoComplete="email" required disabled={busy} value={email} maxLength={254} onChange={e=>setEmail(e.target.value)} placeholder="you@company.com"/>
  {mode==='recover'&&<><label htmlFor="auth-recovery">Recovery code</label><div className="password-field"><input id="auth-recovery" type="text" minLength={20} maxLength={128} autoComplete="off" required disabled={busy} value={recoveryCode} onChange={e=>setRecoveryCode(e.target.value)} placeholder="Enter your recovery code"/></div></>}
  <label htmlFor="auth-password">{mode==='recover'? 'New password':'Password'}</label><div className="password-field"><input id="auth-password" type={show?'text':'password'} minLength={12} maxLength={128} aria-describedby="password-help" autoComplete={register||mode==='recover'?'new-password':'current-password'} required disabled={busy} value={password} onChange={e=>setPassword(e.target.value)} placeholder="12 characters minimum"/><button type="button" aria-label={show?'Hide password':'Show password'} aria-pressed={show} onClick={()=>setShow(!show)}>{show?<EyeOff size={18}/>:<Eye size={18}/>}</button></div>
  <div className="auth-password-meta"><p id="password-help" className="muted">{password.length===0?'Use at least 12 characters.':password.length>=12?'Password length meets the minimum.':'Add '+(12-password.length)+' more characters.'}</p>{mode==='sign-in'&&!register&&<button className="inline-link" type="button" onClick={()=>{setMode('recover');setError('');setProviderStatus('');}}>Forgot password?</button>}</div>
  {password.length>0&&password.length>=12&&<p className="validation-success"><Check size={15}/> Password requirement met</p>}
  {providerStatus&&<p className="auth-provider-status" role="status">{providerStatus}</p>}
  {mode==='sign-in'&&!providers&&<p className="auth-provider-status" role="status">Checking social sign-in availability…</p>}
  {mode==='sign-in'&&providers&&!Object.values(providers).some(Boolean)&&<p className="auth-provider-status" role="status">{providerCheckFailed?'Could not check social sign-in availability. Email sign-in is still available.':'Social sign-in is not configured. Continue with email and password.'}</p>}
  {error&&<p className="error-text" role="alert">{error}</p>}
  {success&&<p className="validation-success" role="status"><Check size={15}/> {success}</p>}
  <Button type="submit" disabled={busy}>{busy?<><span className="assistant-spinner"/> {mode==='recover'?'Updating password…':(register?'Creating account…':'Signing in…')}</>:<>{mode==='recover'?<><KeyRound size={17}/> Update password</>:<>{register?'Create account':'Sign in'} <ArrowUpRight size={17}/></>}</>}</Button>
  {mode==='recover'?<button className="auth-back" type="button" onClick={()=>{setMode('sign-in');setError('');setSuccess('');}}>Back to sign in</button>:<p className="auth-switch">{register?'Already have an account?':'New to CodePulse?'} <Link className="text-link" href={register?'/login':'/register'}>{register?'Sign in':'Create an account'}</Link></p>}
 </form></div>;
}
