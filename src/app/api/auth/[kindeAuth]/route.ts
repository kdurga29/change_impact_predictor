import {handleAuth} from '@kinde-oss/kinde-auth-nextjs/server';

export const dynamic = 'force-dynamic';

// Kinde's SDK persists token cookies for 29 days by default. CodePulse keeps
// authentication alive while the browser is open, but must not carry an
// application session into a later browser session.
const sessionCookie = (name: string) =>
  ['access_token', 'id_token', 'refresh_token', 'kinde_api_access_token', 'state', 'pkce-verifier']
    .some(prefix => name === prefix || name.startsWith(`${prefix}`));

function makeSessionCookiesTransient(response: Response) {
  const cookies = response.headers.getSetCookie?.();
  if (!cookies?.length) return response;

  response.headers.delete('set-cookie');
  for (const cookie of cookies) {
    const name = cookie.slice(0, cookie.indexOf('='));
    response.headers.append(
      'set-cookie',
      sessionCookie(name)
        ? cookie.replace(/;\s*(?:Max-Age|Expires)=[^;]*/gi, '')
        : cookie,
    );
  }
  return response;
}

export async function GET(request: Request, context: {params: Promise<{kindeAuth: string}>}) {
  // Initialize Kinde per request so credentials and issuer are read from the
  // Render runtime environment, never from Docker/Next build-time settings.
  return makeSessionCookiesTransient(await handleAuth()(request, context));
}
