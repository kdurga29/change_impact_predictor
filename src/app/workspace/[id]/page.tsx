import {getAuthSession} from '@/auth';
import {redirect} from 'next/navigation';
import { Workspace } from '@/components/workspace';

export const dynamic = 'force-dynamic';

export default async function ProjectPage({params}:{params:Promise<{id:string}>}){const auth=await getAuthSession();if(!auth?.user)redirect('/login');const {id}=await params;return <Workspace projectId={id} authenticated/>;}
