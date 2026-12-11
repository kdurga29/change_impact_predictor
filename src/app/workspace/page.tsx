import {getKindeServerSession} from '@kinde-oss/kinde-auth-nextjs/server';
import {redirect} from 'next/navigation';
import {Workspace} from '@/components/workspace';

export default async function WorkspacePage(){
 const {isAuthenticated}=getKindeServerSession();
 if (!(await isAuthenticated())) redirect('/');
 return <Workspace kindeAuthenticated/>;
}
