import {getAuthSession} from '@/auth';
import {redirect} from 'next/navigation';
import {Workspace} from '@/components/workspace';

export const dynamic = 'force-dynamic';

export default async function WorkspacePage(){
 const auth=await getAuthSession();
 if (!auth?.user) redirect('/login');
 return <Workspace authenticated/>;
}
