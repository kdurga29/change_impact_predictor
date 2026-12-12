'use client';

import {createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode} from 'react';

export type AuthUser = {
  email: string;
  username?: string | null;
  name?: string | null;
  picture?: string | null;
  profile_picture?: string | null;
  profile_picture_set?: boolean;
  preferences: {theme?: string; reduced_motion?: boolean};
  providers?: string[];
  password_sign_in_available?: boolean;
};

type AuthSession = {
  user: AuthUser | null;
  pending: boolean;
  error: Error | null;
  refresh: () => Promise<void>;
  clear: () => void;
};

const AuthSessionContext = createContext<AuthSession | null>(null);
let authRequest: Promise<AuthUser> | null = null;

function loadAuth(): Promise<AuthUser> {
  if (!authRequest) {
    authRequest = fetch('/api/auth/session-info', {credentials: 'same-origin', cache: 'no-store'}).then(async response => {
      if (!response.ok) throw new Error('Unauthenticated');
      return response.json() as Promise<AuthUser>;
    }).catch(error => {
      authRequest = null;
      throw error;
    });
  }
  return authRequest;
}

export function AuthSessionProvider({children}: {children: ReactNode}) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [pending, setPending] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const refreshInFlight = useRef<Promise<void> | null>(null);

  const refresh = useCallback(() => {
    if (refreshInFlight.current) return refreshInFlight.current;
    authRequest = null;
    setPending(true);
    setError(null);
    const request = (async () => {
      try {
        setUser(await loadAuth());
      } catch (reason) {
        setUser(null);
        setError(reason instanceof Error ? reason : new Error('Authentication check failed.'));
      } finally {
        setPending(false);
      }
    })();
    refreshInFlight.current = request;
    return request.finally(() => {
      if (refreshInFlight.current === request) refreshInFlight.current = null;
    });
  }, []);

  const clear = useCallback(() => {
    authRequest = null;
    setUser(null);
    setError(null);
    setPending(false);
  }, []);

  useEffect(() => {
    let active = true;
    loadAuth().then(value => {
      if (active) setUser(value);
    }).catch(reason => {
      if (active) {
        setUser(null);
        setError(reason instanceof Error ? reason : new Error('Authentication check failed.'));
      }
    }).finally(() => {
      if (active) setPending(false);
    });
    return () => { active = false; };
  }, []);

  const value = useMemo(() => ({user, pending, error, refresh, clear}), [user, pending, error, refresh, clear]);
  return <AuthSessionContext.Provider value={value}>{children}</AuthSessionContext.Provider>;
}

export function useAuthSession() {
  const value = useContext(AuthSessionContext);
  if (!value) throw new Error('useAuthSession must be used within AuthSessionProvider.');
  return value;
}
