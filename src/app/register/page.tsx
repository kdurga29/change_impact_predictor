import { AuthForm } from '@/components/auth-form';

export const dynamic = 'force-dynamic';

export default function Register(){
 const connectionIds={
  google:process.env.KINDE_GOOGLE_CONNECTION_ID,
  github:process.env.KINDE_GITHUB_CONNECTION_ID,
  microsoft:process.env.KINDE_MICROSOFT_CONNECTION_ID,
 };
 return <AuthForm register connectionIds={connectionIds}/>;
}
