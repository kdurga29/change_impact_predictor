import {getAuthSession} from '@/auth';
import {NextResponse} from 'next/server';

export async function GET() {
  const picture = (await getAuthSession())?.user?.image;
  if (!picture) return new NextResponse(null, {status: 404});
  let url: URL;
  try { url = new URL(picture); } catch { return new NextResponse(null, {status: 404}); }
  if (url.protocol !== 'https:') return new NextResponse(null, {status: 404});
  const response = await fetch(url, {cache: 'no-store'});
  if (!response.ok || !response.body) return new NextResponse(null, {status: 404});
  return new NextResponse(response.body, {headers: {'Content-Type': response.headers.get('content-type') || 'image/jpeg', 'Cache-Control': 'private, no-store'}});
}
