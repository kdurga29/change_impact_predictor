import {getKindeServerSession} from '@kinde-oss/kinde-auth-nextjs/server';
import {NextResponse} from 'next/server';

export async function GET(request: Request) {
  const {isAuthenticated, getAccessTokenRaw} = getKindeServerSession();
  if (!(await isAuthenticated())) {
    return NextResponse.redirect(new URL('/api/auth/login?post_login_redirect_url=%2Fprofile', request.url));
  }

  const issuer = process.env.KINDE_ISSUER_URL;
  const accessToken = await getAccessTokenRaw();
  if (!issuer || !accessToken) return NextResponse.json({error: 'Kinde account portal is unavailable.'}, {status: 503});

  const portalEndpoint = new URL('/account_api/v1/portal_link', issuer);
  portalEndpoint.searchParams.set('subnav', 'profile');
  portalEndpoint.searchParams.set('return_url', new URL('/profile', request.url).toString());
  const response = await fetch(portalEndpoint, {headers: {Authorization: `Bearer ${accessToken}`}, cache: 'no-store'});
  if (!response.ok) return NextResponse.json({error: 'Kinde account portal is unavailable.'}, {status: 502});

  const result: {url?: string} = await response.json();
  if (!result.url) return NextResponse.json({error: 'Kinde account portal is unavailable.'}, {status: 502});
  return NextResponse.redirect(result.url);
}
