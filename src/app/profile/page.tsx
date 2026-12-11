import {getKindeServerSession} from '@kinde-oss/kinde-auth-nextjs/server';
import {redirect} from 'next/navigation';
import {ProfilePhotoEditor} from '@/components/profile-photo-editor';

export default async function ProfilePage() {
  const {isAuthenticated, getUser, getClaim} = getKindeServerSession();
  if (!(await isAuthenticated())) redirect('/');

  const [user, emailClaim, verifiedEmailClaim] = await Promise.all([
    getUser(),
    getClaim('email', 'id_token'),
    getClaim('email_verified', 'id_token'),
  ]);
  const name = [user?.given_name, user?.family_name].filter(Boolean).join(' ').trim() || 'User';
  const claimEmail = emailClaim?.value?.trim();
  const email = claimEmail || user?.email;
  const verified = verifiedEmailClaim?.value === 'true' && Boolean(email) && !email?.endsWith('@accounts.codepulse.invalid');

  return <section className="container section profile-page">
    <div className="profile-page-card">
      <h1>My Profile</h1>
      <div className="profile-page-identity">
        <ProfilePhotoEditor initialPicture={user?.picture ? '/api/auth/avatar' : null}/>
        <div><strong>{name}</strong><a href="/api/auth/portal">Edit name</a></div>
      </div>
      <div className="profile-page-email"><div><span>Email address</span><strong>{verified ? email : 'No verified email available'}</strong></div><span className="profile-page-managed">Managed by Kinde</span></div>
    </div>
  </section>;
}
