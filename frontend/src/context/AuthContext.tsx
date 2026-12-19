import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { apiRequest, SESSION_EXPIRED_EVENT } from '../lib/api';
import {
  cognitoConfirmForgotPassword,
  cognitoConfirmSignUp,
  cognitoForgotPassword,
  cognitoGlobalSignOut,
  cognitoResendConfirmationCode,
  cognitoSignIn,
  cognitoSignUp,
  type CognitoClientConfig,
} from '../lib/cognito';
import type { AuthConfigResponse, AuthSession, UserProfile } from '../types';

const SINGLE_SESSION_STORAGE_KEY = 'santastic_sync_session_v2';
const LEGACY_LOCAL_STORAGE_KEYS = [
  'santastic_sync_active_session_v1',
  'santastic_sync_saved_sessions_v1',
];

export type SignupOutcome =
  | { status: 'authenticated'; session: AuthSession }
  | { status: 'confirmation_required'; deliveryDestination?: string };

interface AuthContextValue {
  session: AuthSession | null;
  authMode: 'local' | 'cognito';
  loading: boolean;
  login: (email: string, password: string) => Promise<AuthSession>;
  signup: (email: string, password: string, displayName: string) => Promise<SignupOutcome>;
  confirmSignup: (email: string, code: string, password?: string) => Promise<AuthSession | null>;
  resendConfirmationCode: (email: string) => Promise<void>;
  requestPasswordReset: (email: string) => Promise<void>;
  confirmPasswordReset: (email: string, code: string, newPassword: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

function purgeLegacyMultiSessionStorage(): void {
  try {
    for (const key of LEGACY_LOCAL_STORAGE_KEYS) {
      window.localStorage.removeItem(key);
    }
  } catch {
    // ignore storage access errors
  }
}

function readSingleSession(): AuthSession | null {
  purgeLegacyMultiSessionStorage();
  try {
    const raw = window.sessionStorage.getItem(SINGLE_SESSION_STORAGE_KEY);
    return raw ? (JSON.parse(raw) as AuthSession) : null;
  } catch {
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

  const persistSingleSession = useCallback((next: AuthSession | null) => {
    purgeLegacyMultiSessionStorage();
    setSession(next);
    try {
      if (next) {
        window.sessionStorage.setItem(SINGLE_SESSION_STORAGE_KEY, JSON.stringify(next));
      } else {
        window.sessionStorage.removeItem(SINGLE_SESSION_STORAGE_KEY);
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  useEffect(() => {
    function handleExpired() {
      persistSingleSession(null);
    }
    window.addEventListener(SESSION_EXPIRED_EVENT, handleExpired);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, handleExpired);
  }, [persistSingleSession]);

  useEffect(() => {
    let cancelled = false;
    async function bootstrapAuth() {
      purgeLegacyMultiSessionStorage();
      try {
        const cfg = await apiRequest<AuthConfigResponse>('/auth/config', {
          suppressSessionExpiredEvent: true,
        });
        if (!cancelled) {
          setAuthMode(cfg.auth_mode);
          if (
            cfg.auth_mode === 'cognito' &&
            cfg.cognito?.region &&
            cfg.cognito?.user_pool_id &&
            cfg.cognito?.app_client_id
          ) {
            setCognitoConfig({
              region: cfg.cognito.region,
              userPoolId: cfg.cognito.user_pool_id,
              appClientId: cfg.cognito.app_client_id,
            });
          }
        }
      } catch {
        // Retain build-time environment fallback if /auth/config is temporarily unreachable
      }

      if (!session?.access_token) {
        if (!cancelled) {
          setLoading(false);
        }
        return;
      }

      try {
        const res = await apiRequest<{ user: UserProfile }>('/auth/me', {
          token: session.access_token,
          suppressSessionExpiredEvent: true,
        });
        if (!cancelled) {
          persistSingleSession({
            access_token: session.access_token,
            cognito_access_token: session.cognito_access_token,
            user: res.user,
          });
        }
      } catch {
        if (!cancelled) {
          persistSingleSession(null);
        }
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
    if (!cognitoConfig) {
      throw new Error('Amazon Cognito configuration is not available.');
    }
    return cognitoConfig;
  }, [cognitoConfig]);

  const login = useCallback(
    async (email: string, password: string): Promise<AuthSession> => {
      // Clear any prior client state before establishing a new single session
      persistSingleSession(null);

      if (authMode === 'cognito') {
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
          user: bound.user,
        };
        persistSingleSession(next);
        return next;
      }

      const res = await apiRequest<{ access_token: string; user: UserProfile }>(
        '/auth/login',
        {
          method: 'POST',
          body: { email, password },
          suppressSessionExpiredEvent: true,
        }
      );
      const next: AuthSession = {
        access_token: res.access_token,
        user: res.user,
      };
      persistSingleSession(next);
      return next;
    },
    [authMode, persistSingleSession, requireCognitoConfig]
  );

  const signup = useCallback(
    async (email: string, password: string, displayName: string): Promise<SignupOutcome> => {
      persistSingleSession(null);

      if (authMode === 'cognito') {
        const cfg = requireCognitoConfig();
        const result = await cognitoSignUp({
          config: cfg,
          email,
          password,
          displayName,
        });
        if (result.userConfirmed) {
          const established = await login(email, password);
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
        user: res.user,
      };
      persistSingleSession(next);
      return { status: 'authenticated', session: next };
    },
    [authMode, login, persistSingleSession, requireCognitoConfig]
  );

  const confirmSignup = useCallback(
    async (email: string, code: string, password?: string): Promise<AuthSession | null> => {
      const cfg = requireCognitoConfig();
      await cognitoConfirmSignUp({ config: cfg, email, code });
      if (password) {
        return await login(email, password);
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
    const activeToken = session?.access_token;
    const cognitoAccessToken = session?.cognito_access_token;
    const region = cognitoConfig?.region;

    // Wipe local session immediately so no UI data remains accessible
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
    if (authMode === 'cognito' && cognitoAccessToken && region) {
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
  }, [authMode, cognitoConfig?.region, persistSingleSession, session]);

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
