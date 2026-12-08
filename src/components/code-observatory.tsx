'use client';
import {Canvas,useFrame} from '@react-three/fiber';
import {Line} from '@react-three/drei';
import {Component,useMemo,useRef,type ReactNode,type RefObject} from 'react';
import {Group,Mesh,Vector3} from 'three';
type Point=[number,number,number];
const globeRadius=2.15;
const positions:Point[]=[
 [0,0,0],
 ...Array.from({length:24},(_,index)=>{
  const y=1-(index+.5)/24*2;
  const radius=Math.sqrt(1-y*y);
  const angle=index*Math.PI*(3-Math.sqrt(5));
  return [Math.cos(angle)*radius*globeRadius,y*globeRadius,Math.sin(angle)*radius*globeRadius] as Point;
 }),
];
const edges=[...Array.from({length:positions.length-1},(_,index)=>{
 const start=positions[index+1];
 const nearest=positions.slice(1).map((point,target)=>({target:target+1,distance:Math.hypot(point[0]-start[0],point[1]-start[1],point[2]-start[2])})).sort((a,b)=>a.distance-b.distance).slice(0,3);
 return nearest.map(({target})=>[index+1,target] as [number,number]);
}).flat().filter(([a,b],index,all)=>a!==b&&index===all.findIndex(edge=>(edge[0]===a&&edge[1]===b)||(edge[0]===b&&edge[1]===a))),
 ...[1,5,9,13,17,21].map(index=>[0,index] as [number,number])];
class Boundary extends Component<{children:ReactNode},{failed:boolean}>{state={failed:false};static getDerivedStateFromError(){return{failed:true};}render(){return this.state.failed?<div className="scene-fallback">3D is unavailable. Explore real dependencies in the demo’s list view.</div>:this.props.children;}}
function Model({moving,progress}:{moving:boolean;progress:RefObject<{value:number}>}){
 const group=useRef<Group>(null);const time=useRef(0);
 const target=useMemo(()=>new Vector3(),[]);const pointerTarget=useMemo(()=>new Vector3(),[]);
 useFrame(({camera,pointer},delta)=>{if(!moving)return;time.current+=Math.min(delta,.05);if(group.current){group.current.rotation.y=-.4+progress.current.value*.85+time.current*.08;group.current.rotation.x=Math.sin(time.current*.22)*.06;}
  pointerTarget.set(pointer.x*.35,4.15+pointer.y*.18,7.1);target.lerp(pointerTarget,.08);camera.position.lerp(target,.025);camera.lookAt(0,0,0);
 });
 return <group ref={group} rotation={[0,-.35,0]}>
  <mesh position={[0,0,0]}>
   <sphereGeometry args={[.34,32,32]}/><meshPhysicalMaterial color="#a78bfa" metalness={.12} roughness={.2} clearcoat={1} emissive="#6d28d9" emissiveIntensity={.42}/>
   <mesh position={[0,-.47,0]} rotation={[-Math.PI/2,0,0]}><ringGeometry args={[.43,.47,48]}/><meshBasicMaterial color="#c4b5fd" transparent opacity={.82}/></mesh>
  </mesh>
  {edges.map(([a,b],i)=><Signal key={i} start={positions[a]} end={positions[b]} offset={i*.07} moving={moving}/>)}
  {positions.map((p,i)=><group key={i} position={p}>
   {i>0&&<mesh>
    <sphereGeometry args={[i%5===0?.16:.105,20,20]}/>
    <meshPhysicalMaterial
      color={i%5===0?'#ddd6fe':'#f5f3ff'}
      metalness={.28}
      roughness={.19}
      clearcoat={1}
      clearcoatRoughness={.12}
      emissive="#4c1d95"
      emissiveIntensity={i%5===0?.22:.1}
    />
   </mesh>}
  </group>)}
 </group>;
}
function Signal({start,end,offset,moving}:{start:Point;end:Point;offset:number;moving:boolean}){
 const particle=useRef<Mesh>(null);const phase=useRef(offset);
 const points=useMemo(()=>[new Vector3(...start),new Vector3(...end)],[start,end]);
 useFrame((_,delta)=>{if(!particle.current||!moving)return;phase.current=(phase.current+Math.min(delta,.05)*.3)%1;const t=phase.current;
  particle.current.position.lerpVectors(points[0],points[1],t);
 });
 return <><Line points={points} color="#c4b5fd" lineWidth={1.2} transparent opacity={.72}/><mesh ref={particle} position={points[0]}><sphereGeometry args={[.04,10,10]}/><meshBasicMaterial color="#ede9fe"/></mesh></>;
}
export default function Observatory(props:{moving:boolean;progress:RefObject<{value:number}>}){
 return <Boundary><Canvas role="img" onCreated={({camera})=>camera.lookAt(0,0,0)} camera={{position:[0,4.4,6.8],fov:39}} dpr={[1,1.35]} frameloop={props.moving?'always':'demand'} gl={{antialias:true,powerPreference:'low-power'}} aria-label="WebGL illustration of a change propagating through a checkout dependency structure">
  <ambientLight intensity={1.1}/><directionalLight position={[3,6,3]} intensity={3.5} color="#fff3df"/><pointLight position={[-4,1,-2]} intensity={16} color="#98bea6"/>
  <Model {...props}/>
 </Canvas></Boundary>;
}
