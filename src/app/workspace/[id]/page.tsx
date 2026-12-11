import {getKindeServerSession} from '@kinde-oss/kinde-auth-nextjs/server';
import {redirect} from 'next/navigation';
import { Workspace } from '@/components/workspace';
export default async function ProjectPage({params}:{params:Promise<{id:string}>}){const {isAuthenticated}=getKindeServerSession();if(!(await isAuthenticated()))redirect('/');const {id}=await params;return <Workspace projectId={id}/>;}
