import { useState, type FormEvent } from 'react';
import { Navigate, useNavigate, useSearchParams } from 'react-router-dom';
import { AlertCircle, Check, CheckCircle2, KeyRound, Lock, Mail, UserPlus } from 'lucide-react';
import { AuthWinterBackdrop } from '../components/AuthWinterBackdrop';
import { AppShell, GlassCard } from '../components/BrandShell';
import { REMEMBER_ME_DAYS, useAuth } from '../context/AuthContext';
import { CognitoAuthError } from '../lib/cognito';

type AuthView = 'login' | 'signup' | 'confirm' | 'forgot' | 'reset';

export function AuthPage() {
  const {
    session,
    authMode,
    login,
    signup,
    confirmSignup,
    resendConfirmationCode,
    requestPasswordReset,
    confirmPasswordReset,
  } = useAuth();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const returnTo = searchParams.get('returnTo') || '/';

  const [view, setView] = useState<AuthView>('login');
  const [email, setEmail] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(false);
  const [verificationCode, setVerificationCode] = useState('');
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Strict single-session enforcement: authenticated users cannot open another login session
  if (session) {
    return <Navigate to={returnTo} replace />;
  }

  function switchView(next: AuthView) {
    setView(next);
    setError(null);
    setNotice(null);
    setVerificationCode('');
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setSubmitting(true);

    try {
      if (view === 'login') {
        await login(email, password, rememberMe);
        navigate(returnTo, { replace: true });
      } else if (view === 'signup') {
        const outcome = await signup(email, password, displayName);
        if (outcome.status === 'authenticated') {
          navigate(returnTo, { replace: true });
        } else {
          setView('confirm');
          setNotice(
            outcome.deliveryDestination
              ? `A verification code was sent to ${outcome.deliveryDestination}. Enter it below to activate your account.`
              : 'Enter the verification code sent to your email address to activate your account.'
          );
        }
      } else if (view === 'confirm') {
        const established = await confirmSignup(
          email,
          verificationCode,
          password || undefined
        );
        if (established) {
          navigate(returnTo, { replace: true });
        } else {
          setView('login');
          setNotice('Your email is verified. Sign in with your password to continue.');
        }
      } else if (view === 'forgot') {
        await requestPasswordReset(email);
        setPassword('');
        setView('reset');
        setNotice('If an account exists for that email, a password reset code has been sent.');
      } else if (view === 'reset') {
        await confirmPasswordReset(email, verificationCode, password);
        setVerificationCode('');
        setView('login');
        setNotice('Password updated. Sign in with your new password.');
      }
    } catch (err) {
      if (err instanceof CognitoAuthError && err.code === 'UserNotConfirmedException') {
        setView('confirm');
        setNotice('Your account requires email verification. Enter your verification code below.');
      } else {
        setError(err instanceof Error ? err.message : 'Authentication failed.');
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function handleResendCode() {
    if (!email.trim()) return;
    setError(null);
    setNotice(null);
    setSubmitting(true);
    try {
      await resendConfirmationCode(email);
      setNotice('A new verification code has been sent to your email.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not resend verification code.');
    } finally {
      setSubmitting(false);
    }
  }

  const showPrimaryTabs = view === 'login' || view === 'signup';

  return (
    <AppShell simplified transparentChrome backdrop={<AuthWinterBackdrop />}>
      <div className="min-h-[calc(100vh-14.5rem)] flex items-center justify-center py-4 sm:py-8">
        <div className="w-full max-w-[476px]">
          {/* Frosted Glassmorphic Auth Card floating over the winter tree & snow scene */}
          <GlassCard elevated className="rounded-3xl! p-7! sm:p-10!">
            <div className="text-center mb-7">
              {/* <span className="inline-flex items-center gap-1.5 px-3.5 py-1 rounded-full text-sm font-medium bg-white/75 backdrop-blur-sm text-[#2e5a44] border border-[#d5dfe4] mb-4">
                <Lock className="w-3.5 h-3.5" aria-hidden="true" />
                Private &amp; Secure Account
              </span> */}
              <h1 className="text-3xl sm:text-[2.35rem] text-[#18221d] leading-tight">
                {view === 'signup'
                  ? 'Create your account'
                  : view === 'confirm'
                    ? 'Verify your email'
                    : view === 'forgot' || view === 'reset'
                      ? 'Reset your password'
                      : 'Welcome back'}
              </h1>
              <p className="text-base text-[#4c5b54] mt-2 leading-relaxed">
                Organize or join confidential Secret Santa exchanges across cities and countries.
              </p>
            </div>

            {/* Larger Material Design 3 Glassmorphic Segmented Button */}
            {showPrimaryTabs && (
              <div
                role="tablist"
                aria-label="Authentication mode"
                className="grid grid-cols-2 rounded-full border border-[#c3cfd5] overflow-hidden mb-7 bg-white/65 backdrop-blur-md"
              >
                <button
                  type="button"
                  role="tab"
                  aria-selected={view === 'login'}
                  onClick={() => switchView('login')}
                  className={`inline-flex items-center justify-center gap-2 min-h-[50px] px-5 text-base font-semibold border-r border-[#c3cfd5] transition-colors cursor-pointer ${
                    view === 'login'
                      ? 'bg-[#dfece5]/90 text-[#143324]'
                      : 'text-[#4c5b54] hover:bg-white/80 hover:text-[#18221d]'
                  }`}
                >
                  {view === 'login' ? (
                    <Check className="w-4 h-4" aria-hidden="true" />
                  ) : (
                    <KeyRound className="w-4 h-4" aria-hidden="true" />
                  )}
                  <span>Sign In</span>
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={view === 'signup'}
                  onClick={() => switchView('signup')}
                  className={`inline-flex items-center justify-center gap-2 min-h-[50px] px-5 text-base font-semibold transition-colors cursor-pointer ${
                    view === 'signup'
                      ? 'bg-[#dfece5]/90 text-[#143324]'
                      : 'text-[#4c5b54] hover:bg-white/80 hover:text-[#18221d]'
                  }`}
                >
                  {view === 'signup' ? (
                    <Check className="w-4 h-4" aria-hidden="true" />
                  ) : (
                    <UserPlus className="w-4 h-4" aria-hidden="true" />
                  )}
                  <span>Create Account</span>
                </button>
              </div>
            )}

            <div key={view} className="tab-panel-transition">
              {notice && (
                <div
                  role="status"
                  className="mb-6 p-4 rounded-xl bg-[#dfece5]/75 backdrop-blur-sm border border-[#2e5a44]/20 text-sm text-[#143324] flex items-start gap-2.5"
                >
                  <CheckCircle2 className="w-4 h-4 mt-1 shrink-0 text-[#2e5a44]" aria-hidden="true" />
                  <span>{notice}</span>
                </div>
              )}

              {error && (
                <div
                  role="alert"
                  className="mb-6 p-4 rounded-xl bg-[#fae8e8]/90 backdrop-blur-sm border border-[#a4393c]/25 text-sm text-[#5c171a] flex items-start gap-2.5"
                >
                  <AlertCircle className="w-4 h-4 mt-1 shrink-0 text-[#a4393c]" aria-hidden="true" />
                  <span>{error}</span>
                </div>
              )}

              <form onSubmit={handleSubmit} className="space-y-5">
                {view === 'signup' && (
                  <div>
                    <label
                      htmlFor="auth-display-name"
                      className="block text-base font-semibold text-[#18221d] mb-1.5"
                    >
                      Display name
                    </label>
                    <input
                      id="auth-display-name"
                      type="text"
                      required
                      maxLength={100}
                      autoComplete="name"
                      value={displayName}
                      onChange={(e) => setDisplayName(e.target.value)}
                      placeholder="Your full name or display name"
                      className="md-input"
                    />
                  </div>
                )}

                <div>
                  <label
                    htmlFor="auth-email"
                    className="block text-base font-semibold text-[#18221d] mb-1.5"
                  >
                    Email address
                  </label>
                  <div className="relative">
                    <Mail
                      className="w-4 h-4 text-[#5d6d66] absolute left-4 top-1/2 -translate-y-1/2 pointer-events-none"
                      aria-hidden="true"
                    />
                    <input
                      id="auth-email"
                      type="email"
                      required
                      autoComplete="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="name@domain.com"
                      className="md-input pl-11!"
                    />
                  </div>
                </div>

                {(view === 'confirm' || view === 'reset') && (
                  <div>
                    <label
                      htmlFor="auth-code"
                      className="block text-base font-semibold text-[#18221d] mb-1.5"
                    >
                      Verification code
                    </label>
                    <input
                      id="auth-code"
                      type="text"
                      inputMode="numeric"
                      autoComplete="one-time-code"
                      required
                      maxLength={12}
                      value={verificationCode}
                      onChange={(e) => setVerificationCode(e.target.value)}
                      placeholder="Enter code from email"
                      className="md-input tracking-widest font-mono!"
                    />
                  </div>
                )}

                {(view === 'login' || view === 'signup' || view === 'reset') && (
                  <div>
                    <div className="flex items-center justify-between mb-1.5">
                      <label
                        htmlFor="auth-password"
                        className="block text-base font-semibold text-[#18221d]"
                      >
                        {view === 'reset' ? 'New password' : 'Password'}
                      </label>
                      {view === 'login' && authMode === 'cognito' && (
                        <button
                          type="button"
                          onClick={() => switchView('forgot')}
                          className="text-sm font-semibold text-[#2e5a44] hover:underline cursor-pointer"
                        >
                          Forgot password?
                        </button>
                      )}
                    </div>
                    <input
                      id="auth-password"
                      type="password"
                      required
                      minLength={view === 'login' ? 1 : 8}
                      autoComplete={view === 'login' ? 'current-password' : 'new-password'}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••"
                      className="md-input"
                    />
                    {(view === 'signup' || view === 'reset') && (
                      <p className="text-sm text-[#5d6d66] mt-1.5">
                        {authMode === 'cognito'
                          ? 'Minimum 8 characters with uppercase, lowercase, and at least one number.'
                          : 'Minimum 8 characters.'}
                      </p>
                    )}
                  </div>
                )}

                {view === 'login' && (
                  <div className="flex items-start gap-3 pt-1">
                    <input
                      id="auth-remember-me"
                      type="checkbox"
                      checked={rememberMe}
                      onChange={(e) => setRememberMe(e.target.checked)}
                      className="mt-1 h-4 w-4 rounded border-[#c3cfd5] accent-[#2e5a44] cursor-pointer"
                    />
                    <label
                      htmlFor="auth-remember-me"
                      className="text-sm text-[#4c5b54] leading-snug cursor-pointer select-none"
                    >
                      <span className="font-semibold text-[#18221d]">
                        Remember me for {REMEMBER_ME_DAYS} days
                      </span>
                      <span className="block text-xs text-[#5d6d66] mt-0.5">
                        Keeps you signed in across visits on this device. Leave unchecked on shared
                        devices.
                      </span>
                    </label>
                  </div>
                )}

                <div className="pt-2">
                  <button type="submit" disabled={submitting} className="md-btn-filled w-full">
                    {submitting
                      ? 'Please wait…'
                      : view === 'signup'
                        ? 'Create Account'
                        : view === 'confirm'
                          ? 'Verify Email & Continue'
                          : view === 'forgot'
                            ? 'Send Password Reset Code'
                            : view === 'reset'
                              ? 'Save New Password'
                              : 'Sign In'}
                  </button>
                </div>

                {view === 'confirm' && (
                  <div className="flex items-center justify-between pt-2 text-sm">
                    <button
                      type="button"
                      disabled={submitting}
                      onClick={() => void handleResendCode()}
                      className="font-semibold text-[#2e5a44] hover:underline cursor-pointer"
                    >
                      Resend verification code
                    </button>
                    <button
                      type="button"
                      onClick={() => switchView('login')}
                      className="font-semibold text-[#4c5b54] hover:text-[#18221d] cursor-pointer"
                    >
                      Back to Sign In
                    </button>
                  </div>
                )}

                {(view === 'forgot' || view === 'reset') && (
                  <div className="pt-2 text-center">
                    <button
                      type="button"
                      onClick={() => switchView('login')}
                      className="text-sm font-semibold text-[#2e5a44] hover:underline cursor-pointer"
                    >
                      Back to Sign In
                    </button>
                  </div>
                )}
              </form>
            </div>
          </GlassCard>
        </div>
      </div>
    </AppShell>
  );
}
