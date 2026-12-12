import {getAuthSession} from '@/auth';
import {createBackendToken} from '@/lib/backend-auth';
import {NextResponse} from 'next/server';

export async function GET() {
  const auth = await getAuthSession();
  if (!auth?.user) return NextResponse.json({error: 'Unauthenticated'}, {status: 401, headers: {'Cache-Control': 'no-store'}});
  const token = await createBackendToken(auth);
  const backend = process.env.CODEPULSE_API_URL || 'http://127.0.0.1:8000';
  let profile: {profile_picture?: string | null; profile_picture_set?: boolean; email?: string; email_verified?: boolean; preferences?: Record<string, unknown>; providers?: string[]} = {};
  if (token) {
    try {
      const response = await fetch(`${backend}/api/auth/me`, {headers: {authorization: `Bearer ${token}`}, cache: 'no-store'});
      if (response.ok) profile = await response.json();
    } catch { /* OAuth identity remains authoritative if the profile API is unavailable. */ }
  }
  const name = auth.user.name?.trim() || null;
  const claimedEmail = auth.user.email?.trim();
  const email = auth.user.emailVerified && claimedEmail && !claimedEmail.endsWith('@accounts.codepulse.invalid')
    ? claimedEmail
    : profile.email_verified && profile.email ? profile.email : '';
  return NextResponse.json({
    email,
    username: name,
    name,
    picture: auth.user.image ? '/api/auth/avatar' : null,
    profile_picture: profile.profile_picture_set ? profile.profile_picture : null,
    profile_picture_set: Boolean(profile.profile_picture_set),
    preferences: profile.preferences || {},
    providers: profile.providers || [],
    password_sign_in_available: false,
  }, {headers: {'Cache-Control': 'private, no-store'}});
}
