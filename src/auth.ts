import type {NextAuthOptions, Session} from 'next-auth';
import GoogleProvider from 'next-auth/providers/google';
import GitHubProvider from 'next-auth/providers/github';
import {getServerSession} from 'next-auth/next';

export const authOptions: NextAuthOptions = {
  providers: [
    GoogleProvider({
      clientId: process.env.AUTH_GOOGLE_ID || '',
      clientSecret: process.env.AUTH_GOOGLE_SECRET || '',
    }),
    GitHubProvider({
      clientId: process.env.AUTH_GITHUB_ID || '',
      clientSecret: process.env.AUTH_GITHUB_SECRET || '',
    }),
  ],
  secret: process.env.AUTH_SECRET,
  session: {strategy: 'jwt', maxAge: 60 * 60 * 24 * 7},
  pages: {signIn: '/login'},
  callbacks: {
    async jwt({token, account, profile}) {
      if (account) {
        token.authProvider = account.provider;
        token.authSubject = account.providerAccountId;
        token.emailVerified = account.provider === 'google'
          ? (profile as {email_verified?: boolean} | undefined)?.email_verified === true
          : true;
      }
      return token;
    },
    async session({session, token}) {
      if (session.user) {
        session.user.id = token.authSubject || token.sub || '';
        session.user.provider = token.authProvider;
        session.user.emailVerified = token.emailVerified === true;
      }
      return session;
    },
  },
};

export function getAuthSession(): Promise<Session | null> {
  return getServerSession(authOptions);
}
