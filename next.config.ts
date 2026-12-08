import type { NextConfig } from 'next';
const config: NextConfig = {
  output: 'standalone',
  turbopack: { root: process.cwd() },
  poweredByHeader: false,
  experimental: { proxyTimeout: 240000, cpus: 1, webpackMemoryOptimizations: true },
  async rewrites() {
    return [{ source: '/api/:path*', destination: `${process.env.CODEPULSE_API_URL || 'http://127.0.0.1:8000'}/api/:path*` }];
  },
  async headers() {
    return [{source: '/:path*', headers: [
      {key:'X-Content-Type-Options', value:'nosniff'},
      {key:'Referrer-Policy', value:'same-origin'},
      {key:'X-Frame-Options', value:'DENY'},
      {key:'Permissions-Policy', value:'camera=(), microphone=(), geolocation=()'}
    ]}];
  }
};
export default config;
