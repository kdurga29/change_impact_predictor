import {getKindeServerSession} from '@kinde-oss/kinde-auth-nextjs/server';
import {NextResponse} from 'next/server';

export async function GET() {
  const {isAuthenticated, getUser, getClaim, getAccessTokenRaw} = getKindeServerSession();
  if (!(await isAuthenticated())) return NextResponse.json({error: 'Unauthenticated'}, {status: 401, headers: {'Cache-Control': 'no-store'}});

  const [user, emailClaim, verifiedEmailClaim] = await Promise.all([
    getUser(),
    getClaim('email', 'id_token'),
    getClaim('email_verified', 'id_token'),
  ]);
  const token = await getAccessTokenRaw();
  const backend = process.env.CODEPULSE_API_URL || 'http://127.0.0.1:8000';
  let profile: {profile_picture?: string | null; profile_picture_set?: boolean; email?: string; email_verified?: boolean; preferences?: Record<string, unknown>; providers?: string[]} = {};
  if (token) {
    try {
      const response = await fetch(`${backend}/api/auth/me`, {headers: {authorization: `Bearer ${token}`}, cache: 'no-store'});
      if (response.ok) profile = await response.json();
    } catch { /* Kinde identity remains authoritative if the profile API is unavailable. */ }
  }
  const name = [user?.given_name, user?.family_name].filter(Boolean).join(' ').trim() || null;
  const verified = verifiedEmailClaim?.value === 'true';
  const claimedEmail = emailClaim?.value?.trim() || user?.email?.trim();
  const email = verified && claimedEmail && !claimedEmail.endsWith('@accounts.codepulse.invalid')
    ? claimedEmail
    : profile.email_verified && profile.email ? profile.email : '';
  return NextResponse.json({
    email,
    username: name,
    name,
    picture: user?.picture ? '/api/auth/avatar' : null,
    profile_picture: profile.profile_picture_set ? profile.profile_picture : null,
    profile_picture_set: Boolean(profile.profile_picture_set),
    preferences: profile.preferences || {},
    providers: profile.providers || [],
    password_sign_in_available: false,
  }, {headers: {'Cache-Control': 'private, no-store'}});
}
