import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import {
  ApiClientError,
  apiRequest,
  SESSION_EXPIRED_EVENT,
  setTokenRefreshHandler,
} from '../lib/api';
import {
  CognitoAuthError,
  cognitoConfirmForgotPassword,
  cognitoConfirmSignUp,
  cognitoForgotPassword,
  cognitoGlobalSignOut,
  cognitoRefreshSession,
  cognitoResendConfirmationCode,
  cognitoSignIn,
  cognitoSignUp,
  type CognitoClientConfig,
} from '../lib/cognito';
import type { AuthConfigResponse, AuthSession, UserProfile } from '../types';

const SESSION_STORAGE_KEY = 'santastic_sync_session_v2';
const PERSISTENT_STORAGE_KEY = 'santastic_sync_persistent_session_v2';
const LEGACY_LOCAL_STORAGE_KEYS = [
  'santastic_sync_active_session_v1',
  'santastic_sync_saved_sessions_v1',
];

// Best-practice session lifetimes (OWASP ASVS / NIST SP 800-63B):
// - Standard session (Remember Me unchecked): 8 hours, tab-scoped (sessionStorage)
// - Persistent session (Remember Me checked): 14 days absolute cap (localStorage + silent refresh)
export const STANDARD_SESSION_HOURS = 8;
export const REMEMBER_ME_DAYS = 14;
const STANDARD_SESSION_MS = STANDARD_SESSION_HOURS * 60 * 60 * 1000;
const REMEMBER_ME_MS = REMEMBER_ME_DAYS * 24 * 60 * 60 * 1000;
const TOKEN_REFRESH_BUFFER_MS = 5 * 60 * 1000;

export type SignupOutcome =
  | { status: 'authenticated'; session: AuthSession }
  | { status: 'confirmation_required'; deliveryDestination?: string };

interface AuthContextValue {
  session: AuthSession | null;
  authMode: 'local' | 'cognito';
  loading: boolean;
  login: (email: string, password: string, rememberMe?: boolean) => Promise<AuthSession>;
  signup: (email: string, password: string, displayName: string) => Promise<SignupOutcome>;
  confirmSignup: (email: string, code: string, password?: string) => Promise<AuthSession | null>;
  resendConfirmationCode: (email: string) => Promise<void>;
  requestPasswordReset: (email: string) => Promise<void>;
  confirmPasswordReset: (email: string, code: string, newPassword: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

function parseJwtExpMs(token: string): number | null {
  try {
    const parts = token.split('.');
    if (parts.length < 2) return null;
    const base64 = parts[1].replace(/-/g, '+').replace(/_/g, '/');
    const padded = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), '=');
    const decoded = JSON.parse(window.atob(padded)) as { exp?: unknown };
    return typeof decoded.exp === 'number' ? decoded.exp * 1000 : null;
  } catch {
    return null;
  }
}

function isTokenExpiringSoon(token: string, bufferMs = TOKEN_REFRESH_BUFFER_MS): boolean {
  const expMs = parseJwtExpMs(token);
  if (expMs === null) return false;
  return expMs - Date.now() <= bufferMs;
}

function purgeLegacyMultiSessionStorage(): void {
  try {
    for (const key of LEGACY_LOCAL_STORAGE_KEYS) {
      window.localStorage.removeItem(key);
    }
  } catch {
    // ignore storage access errors
  }
}

function clearAllSessionStorage(): void {
  try {
    window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
  } catch {
    // ignore
  }
  try {
    window.localStorage.removeItem(PERSISTENT_STORAGE_KEY);
  } catch {
    // ignore
  }
}

function readSingleSession(): AuthSession | null {
  purgeLegacyMultiSessionStorage();
  try {
    const tabRaw = window.sessionStorage.getItem(SESSION_STORAGE_KEY);
    const persistentRaw = window.localStorage.getItem(PERSISTENT_STORAGE_KEY);
    const raw = tabRaw || persistentRaw;
    if (!raw) return null;
    const parsed = JSON.parse(raw) as AuthSession;
    if (!parsed?.access_token || !parsed?.user) {
      clearAllSessionStorage();
      return null;
    }
    if (parsed.session_expires_at && parsed.session_expires_at <= Date.now()) {
      clearAllSessionStorage();
      return null;
    }
    return parsed;
  } catch {
    clearAllSessionStorage();
    return null;
  }
}

function readEnvCognitoConfig(): {
  mode: 'local' | 'cognito' | null;
  cognito: CognitoClientConfig | null;
} {
  const envMode = (import.meta.env.VITE_AUTH_MODE as string | undefined)?.trim().toLowerCase();
  const region = (import.meta.env.VITE_COGNITO_REGION as string | undefined)?.trim();
  const userPoolId = (import.meta.env.VITE_COGNITO_USER_POOL_ID as string | undefined)?.trim();
  const appClientId = (import.meta.env.VITE_COGNITO_APP_CLIENT_ID as string | undefined)?.trim();

  const cognito =
    region && userPoolId && appClientId ? { region, userPoolId, appClientId } : null;

  if (envMode === 'cognito' || cognito) {
    return { mode: 'cognito', cognito };
  }
  if (envMode === 'local') {
    return { mode: 'local', cognito: null };
  }
  return { mode: null, cognito: null };
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const envCfg = useMemo(() => readEnvCognitoConfig(), []);
  const [session, setSession] = useState<AuthSession | null>(() => readSingleSession());
  const [authMode, setAuthMode] = useState<'local' | 'cognito'>(envCfg.mode || 'local');
  const [cognitoConfig, setCognitoConfig] = useState<CognitoClientConfig | null>(envCfg.cognito);
  const [loading, setLoading] = useState<boolean>(true);

  const sessionRef = useRef<AuthSession | null>(session);
  const authModeRef = useRef<'local' | 'cognito'>(authMode);
  const cognitoConfigRef = useRef<CognitoClientConfig | null>(cognitoConfig);
  const refreshInFlightRef = useRef<Promise<AuthSession | null> | null>(null);

  sessionRef.current = session;
  authModeRef.current = authMode;
  cognitoConfigRef.current = cognitoConfig;

  const persistSingleSession = useCallback((next: AuthSession | null) => {
    purgeLegacyMultiSessionStorage();
    sessionRef.current = next;
    setSession(next);
    if (!next) {
      clearAllSessionStorage();
      return;
    }
    try {
      if (next.remember_me) {
        window.localStorage.setItem(PERSISTENT_STORAGE_KEY, JSON.stringify(next));
        window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
      } else {
        const sanitized: AuthSession = {
          access_token: next.access_token,
          cognito_access_token: next.cognito_access_token,
          remember_me: false,
          session_expires_at: next.session_expires_at,
          user: next.user,
        };
        window.sessionStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(sanitized));
        window.localStorage.removeItem(PERSISTENT_STORAGE_KEY);
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  const refreshActiveSession = useCallback(
    async (
      explicitSession?: AuthSession | null,
      explicitConfig?: CognitoClientConfig | null,
      explicitMode?: 'local' | 'cognito'
    ): Promise<AuthSession | null> => {
      if (refreshInFlightRef.current) {
        return refreshInFlightRef.current;
      }

      const current = explicitSession !== undefined ? explicitSession : sessionRef.current;
      const mode = explicitMode || authModeRef.current;
      const cfg = explicitConfig !== undefined ? explicitConfig : cognitoConfigRef.current;

      if (!current?.remember_me || !current.refresh_token || mode !== 'cognito' || !cfg) {
        return null;
      }
      if (current.session_expires_at && current.session_expires_at <= Date.now()) {
        persistSingleSession(null);
        return null;
      }

      const promise = (async (): Promise<AuthSession | null> => {
        try {
          const refreshed = await cognitoRefreshSession({
            config: cfg,
            refreshToken: current.refresh_token!,
          });
          const bound = await apiRequest<{ user: UserProfile }>('/auth/session', {
            method: 'POST',
            token: refreshed.idToken,
            suppressSessionExpiredEvent: true,
          });
          const next: AuthSession = {
            access_token: refreshed.idToken,
            cognito_access_token: refreshed.accessToken,
            refresh_token: current.refresh_token,
            remember_me: true,
            session_expires_at: current.session_expires_at || Date.now() + REMEMBER_ME_MS,
            user: bound.user,
          };
          persistSingleSession(next);
          return next;
        } catch (err) {
          // Clear session only if refresh token or session was explicitly rejected
          if (
            err instanceof CognitoAuthError ||
            (err instanceof ApiClientError && err.status === 401)
          ) {
            persistSingleSession(null);
          }
          return null;
        } finally {
          refreshInFlightRef.current = null;
        }
      })();

      refreshInFlightRef.current = promise;
      return promise;
    },
    [persistSingleSession]
  );

  useEffect(() => {
    setTokenRefreshHandler(async () => {
      const updated = await refreshActiveSession();
      return updated?.access_token || null;
    });
    return () => setTokenRefreshHandler(null);
  }, [refreshActiveSession]);

  useEffect(() => {
    function handleExpired() {
      persistSingleSession(null);
    }
    window.addEventListener(SESSION_EXPIRED_EVENT, handleExpired);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, handleExpired);
  }, [persistSingleSession]);

  // Keep multiple open tabs synced when a persistent Remember Me session refreshes or signs out
  useEffect(() => {
    function handleStorage(e: StorageEvent) {
      if (e.key !== PERSISTENT_STORAGE_KEY) return;
      if (!e.newValue) {
        if (sessionRef.current?.remember_me) {
          sessionRef.current = null;
          setSession(null);
        }
        return;
      }
      try {
        const parsed = JSON.parse(e.newValue) as AuthSession;
        if (parsed?.access_token && parsed?.user) {
          sessionRef.current = parsed;
          setSession(parsed);
        }
      } catch {
        // ignore malformed storage event
      }
    }
    window.addEventListener('storage', handleStorage);
    return () => window.removeEventListener('storage', handleStorage);
  }, []);

  // Proactively refresh persistent sessions when user returns to an idle tab/mobile app
  useEffect(() => {
    function handleVisibilityChange() {
      if (document.visibilityState !== 'visible') return;
      const current = sessionRef.current;
      if (!current?.access_token) return;
      if (current.session_expires_at && current.session_expires_at <= Date.now()) {
        persistSingleSession(null);
        return;
      }
      if (current.remember_me && current.refresh_token && isTokenExpiringSoon(current.access_token)) {
        void refreshActiveSession();
      }
    }
    document.addEventListener('visibilitychange', handleVisibilityChange);
    return () => document.removeEventListener('visibilitychange', handleVisibilityChange);
  }, [persistSingleSession, refreshActiveSession]);

  useEffect(() => {
    let cancelled = false;
    async function bootstrapAuth() {
      purgeLegacyMultiSessionStorage();
      let effectiveMode: 'local' | 'cognito' = authModeRef.current;
      let effectiveCognito: CognitoClientConfig | null = cognitoConfigRef.current;

      try {
        const cfg = await apiRequest<AuthConfigResponse>('/auth/config', {
          suppressSessionExpiredEvent: true,
        });
        if (!cancelled) {
          effectiveMode = cfg.auth_mode;
          setAuthMode(cfg.auth_mode);
          authModeRef.current = cfg.auth_mode;
          if (
            cfg.auth_mode === 'cognito' &&
            cfg.cognito?.region &&
            cfg.cognito?.user_pool_id &&
            cfg.cognito?.app_client_id
          ) {
            effectiveCognito = {
              region: cfg.cognito.region,
              userPoolId: cfg.cognito.user_pool_id,
              appClientId: cfg.cognito.app_client_id,
            };
            setCognitoConfig(effectiveCognito);
            cognitoConfigRef.current = effectiveCognito;
          }
        }
      } catch {
        // Retain build-time environment fallback if /auth/config is temporarily unreachable
      }

      let current = sessionRef.current;
      if (!current?.access_token) {
        if (!cancelled) {
          setLoading(false);
        }
        return;
      }

      if (current.session_expires_at && current.session_expires_at <= Date.now()) {
        if (!cancelled) {
          persistSingleSession(null);
          setLoading(false);
        }
        return;
      }

      // If Remember Me token is expired or expiring soon, refresh silently first
      let didRefresh = false;
      if (
        current.remember_me &&
        current.refresh_token &&
        effectiveMode === 'cognito' &&
        effectiveCognito &&
        isTokenExpiringSoon(current.access_token)
      ) {
        const refreshed = await refreshActiveSession(current, effectiveCognito, effectiveMode);
        didRefresh = true;
        if (refreshed) {
          current = refreshed;
        } else if (!sessionRef.current) {
          if (!cancelled) setLoading(false);
          return;
        }
      }

      try {
        const res = await apiRequest<{ user: UserProfile }>('/auth/me', {
          token: current.access_token,
          suppressSessionExpiredEvent: true,
        });
        if (!cancelled) {
          persistSingleSession({
            ...current,
            user: res.user,
          });
        }
      } catch (err) {
        if (cancelled) return;
        if (err instanceof ApiClientError && err.status === 401) {
          if (
            !didRefresh &&
            current.remember_me &&
            current.refresh_token &&
            effectiveMode === 'cognito' &&
            effectiveCognito
          ) {
            const refreshed = await refreshActiveSession(current, effectiveCognito, effectiveMode);
            if (!refreshed && !cancelled) {
              persistSingleSession(null);
            }
          } else {
            persistSingleSession(null);
          }
        }
        // On transient network/5xx errors, keep the cached session instead of logging the user out
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }
    void bootstrapAuth();
    return () => {
      cancelled = true;
    };
    // Bootstrap once on application load
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const requireCognitoConfig = useCallback((): CognitoClientConfig => {
    const cfg = cognitoConfigRef.current;
    if (!cfg) {
      throw new Error('Authentication service configuration is not available.');
    }
    return cfg;
  }, []);

  const login = useCallback(
    async (email: string, password: string, rememberMe = false): Promise<AuthSession> => {
      // Clear any prior client state before establishing a new single session
      persistSingleSession(null);
      const mode = authModeRef.current;
      const now = Date.now();
      const expiresAt = now + (rememberMe ? REMEMBER_ME_MS : STANDARD_SESSION_MS);

      if (mode === 'cognito') {
        const cfg = requireCognitoConfig();
        const tokens = await cognitoSignIn({
          config: cfg,
          email,
          password,
        });
        const bound = await apiRequest<{ user: UserProfile }>('/auth/session', {
          method: 'POST',
          token: tokens.idToken,
          suppressSessionExpiredEvent: true,
        });
        const next: AuthSession = {
          access_token: tokens.idToken,
          cognito_access_token: tokens.accessToken,
          refresh_token: rememberMe ? tokens.refreshToken : undefined,
          remember_me: Boolean(rememberMe),
          session_expires_at: expiresAt,
          user: bound.user,
        };
        persistSingleSession(next);
        return next;
      }

      const res = await apiRequest<{ access_token: string; user: UserProfile }>(
        '/auth/login',
        {
          method: 'POST',
          body: { email, password, remember_me: Boolean(rememberMe) },
          suppressSessionExpiredEvent: true,
        }
      );
      const next: AuthSession = {
        access_token: res.access_token,
        remember_me: Boolean(rememberMe),
        session_expires_at: expiresAt,
        user: res.user,
      };
      persistSingleSession(next);
      return next;
    },
    [persistSingleSession, requireCognitoConfig]
  );

  const signup = useCallback(
    async (email: string, password: string, displayName: string): Promise<SignupOutcome> => {
      persistSingleSession(null);

      if (authModeRef.current === 'cognito') {
        const cfg = requireCognitoConfig();
        const result = await cognitoSignUp({
          config: cfg,
          email,
          password,
          displayName,
        });
        if (result.userConfirmed) {
          const established = await login(email, password, false);
          return { status: 'authenticated', session: established };
        }
        return {
          status: 'confirmation_required',
          deliveryDestination: result.deliveryDestination,
        };
      }

      const res = await apiRequest<{ access_token: string; user: UserProfile }>(
        '/auth/signup',
        {
          method: 'POST',
          body: {
            email,
            password,
            display_name: displayName,
          },
          suppressSessionExpiredEvent: true,
        }
      );
      const next: AuthSession = {
        access_token: res.access_token,
        remember_me: false,
        session_expires_at: Date.now() + STANDARD_SESSION_MS,
        user: res.user,
      };
      persistSingleSession(next);
      return { status: 'authenticated', session: next };
    },
    [login, persistSingleSession, requireCognitoConfig]
  );

  const confirmSignup = useCallback(
    async (email: string, code: string, password?: string): Promise<AuthSession | null> => {
      const cfg = requireCognitoConfig();
      await cognitoConfirmSignUp({ config: cfg, email, code });
      if (password) {
        return await login(email, password, false);
      }
      return null;
    },
    [login, requireCognitoConfig]
  );

  const resendConfirmationCode = useCallback(
    async (email: string): Promise<void> => {
      const cfg = requireCognitoConfig();
      await cognitoResendConfirmationCode({ config: cfg, email });
    },
    [requireCognitoConfig]
  );

  const requestPasswordReset = useCallback(
    async (email: string): Promise<void> => {
      const cfg = requireCognitoConfig();
      await cognitoForgotPassword({ config: cfg, email });
    },
    [requireCognitoConfig]
  );

  const confirmPasswordReset = useCallback(
    async (email: string, code: string, newPassword: string): Promise<void> => {
      const cfg = requireCognitoConfig();
      await cognitoConfirmForgotPassword({ config: cfg, email, code, newPassword });
    },
    [requireCognitoConfig]
  );

  const logout = useCallback(async () => {
    const current = sessionRef.current;
    const activeToken = current?.access_token;
    const cognitoAccessToken = current?.cognito_access_token;
    const region = cognitoConfigRef.current?.region;

    // Wipe local & persistent session immediately so no UI data remains accessible
    persistSingleSession(null);

    const revocations: Promise<unknown>[] = [];
    if (activeToken) {
      revocations.push(
        apiRequest('/auth/logout', {
          method: 'POST',
          token: activeToken,
          suppressSessionExpiredEvent: true,
        })
      );
    }
    if (authModeRef.current === 'cognito' && cognitoAccessToken && region) {
      revocations.push(
        cognitoGlobalSignOut({
          region,
          accessToken: cognitoAccessToken,
        })
      );
    }
    if (revocations.length > 0) {
      await Promise.allSettled(revocations);
    }
  }, [persistSingleSession]);

  const value = useMemo<AuthContextValue>(
    () => ({
      session,
      authMode,
      loading,
      login,
      signup,
      confirmSignup,
      resendConfirmationCode,
      requestPasswordReset,
      confirmPasswordReset,
      logout,
    }),
    [
      authMode,
      confirmPasswordReset,
      confirmSignup,
      loading,
      login,
      logout,
      requestPasswordReset,
      resendConfirmationCode,
      session,
      signup,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider');
  }
  return ctx;
}
