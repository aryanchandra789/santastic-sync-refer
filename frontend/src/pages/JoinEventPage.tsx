import { useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  AlertCircle,
  Calendar,
  Gift,
  Globe2,
  Lock,
  ShieldCheck,
  Ticket,
} from 'lucide-react';
import { AppShell, GlassCard } from '../components/BrandShell';
import { ContextualWinterBackdrop } from '../components/ContextualWinterBackdrop';
import { InvitationPreviewSkeleton } from '../components/LoadingSkeletons';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../lib/api';
import { ISO_COUNTRIES } from '../lib/countries';
import { formatMinorUnits } from '../lib/money';
import type { EventSummary, InvitationPreview } from '../types';

export function JoinEventPage() {
  const { token: paramToken } = useParams<{ token?: string }>();
  const { session } = useAuth();
  const navigate = useNavigate();

  const [tokenInput, setTokenInput] = useState(paramToken || '');
  const activeToken = paramToken || '';

  const [preview, setPreview] = useState<InvitationPreview | null>(null);
  const [previewLoading, setPreviewLoading] = useState(Boolean(activeToken));
  const [previewError, setPreviewError] = useState<string | null>(null);

  const [displayName, setDisplayName] = useState(session?.user.display_name || '');
  const [city, setCity] = useState('');
  const [countryCode, setCountryCode] = useState('IN');
  const [prevRecipientEmail, setPrevRecipientEmail] = useState('');

  const [joinError, setJoinError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (session?.user.display_name && !displayName) {
      setDisplayName(session.user.display_name);
    }
  }, [displayName, session?.user.display_name]);

  useEffect(() => {
    let cancelled = false;
    async function loadPreview() {
      if (!activeToken) {
        setPreview(null);
        setPreviewLoading(false);
        return;
      }
      setPreviewLoading(true);
      setPreviewError(null);
      try {
        const res = await apiRequest<InvitationPreview>(
          `/invitations/${encodeURIComponent(activeToken)}`
        );
        if (!cancelled) {
          setPreview(res);
        }
      } catch (err) {
        if (!cancelled) {
          setPreview(null);
          setPreviewError(
            err instanceof Error
              ? err.message
              : 'This invitation link is invalid, already used, or expired.'
          );
        }
      } finally {
        if (!cancelled) {
          setPreviewLoading(false);
        }
      }
    }
    void loadPreview();
    return () => {
      cancelled = true;
    };
  }, [activeToken]);

  function handleLookupToken(e: FormEvent) {
    e.preventDefault();
    const raw = tokenInput.trim();
    if (!raw) return;
    const match = raw.match(/\/join\/([^/?#]+)/);
    const extracted = match ? match[1] : raw;
    navigate(`/join/${encodeURIComponent(extracted)}`);
  }

  async function handleJoinSubmit(e: FormEvent) {
    e.preventDefault();
    if (!session?.access_token || !activeToken) return;
    setJoinError(null);
    setSubmitting(true);
    try {
      const joined = await apiRequest<EventSummary>(
        `/invitations/${encodeURIComponent(activeToken)}/join`,
        {
          method: 'POST',
          token: session.access_token,
          body: {
            display_name: displayName.trim(),
            city: city.trim(),
            country_code: countryCode,
            previous_year_recipient_email: prevRecipientEmail.trim() || null,
          },
        }
      );
      navigate(`/events/${joined.event_id}`);
    } catch (err) {
      setJoinError(err instanceof Error ? err.message : 'Unable to join event.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AppShell backdrop={<ContextualWinterBackdrop variant="join" />}>
      <div className="max-w-2xl mx-auto space-y-6">
        {!activeToken ? (
          <GlassCard elevated>
            <div className="flex items-start gap-4 mb-6">
              <div className="w-12 h-12 rounded-xl bg-[#dfece5]/85 text-[#2e5a44] flex items-center justify-center shrink-0">
                <Ticket className="w-6 h-6" aria-hidden="true" />
              </div>
              <div>
                <h1 className="text-3xl sm:text-4xl text-[#18221d]">
                  Join a Secret Santa Event
                </h1>
                <p className="text-base text-[#4c5b54] mt-1">
                  Each invitation link is single-use and expires automatically when the draw runs.
                </p>
              </div>
            </div>

            <form onSubmit={handleLookupToken} className="space-y-5">
              <div>
                <label
                  htmlFor="invite-token-lookup"
                  className="block text-base font-semibold text-[#18221d] mb-1.5"
                >
                  Invitation link or token
                </label>
                <input
                  id="invite-token-lookup"
                  type="text"
                  required
                  value={tokenInput}
                  onChange={(e) => setTokenInput(e.target.value)}
                  placeholder="Paste full invitation URL or token"
                  className="md-input"
                />
              </div>
              <button type="submit" className="md-btn-filled">
                Verify Invitation
              </button>
            </form>
          </GlassCard>
        ) : previewLoading ? (
          <InvitationPreviewSkeleton />
        ) : previewError || !preview ? (
          <GlassCard className="border-[#a4393c]/30! bg-[#fae8e8]/70!">
            <div className="flex items-start gap-3.5">
              <AlertCircle className="w-6 h-6 text-[#a4393c] shrink-0 mt-0.5" aria-hidden="true" />
              <div>
                <h1 className="text-2xl text-[#5c171a]">Invitation Unavailable</h1>
                <p className="text-base text-[#18221d] mt-1.5 leading-relaxed">
                  {previewError ||
                    'This invitation link is invalid, has already been redeemed, or expired when the draw ran.'}
                </p>
                <div className="mt-6 flex flex-wrap gap-3">
                  <Link to="/join" className="md-btn-filled">
                    Try Another Link
                  </Link>
                  <Link to="/" className="md-btn-outlined">
                    Go to Dashboard
                  </Link>
                </div>
              </div>
            </div>
          </GlassCard>
        ) : (
          <div className="space-y-6 tab-panel-transition">
            {/* Event Invitation Summary Header Card */}
            <GlassCard>
              <span className="inline-flex items-center gap-1.5 px-3.5 py-1 rounded-full text-sm font-medium bg-[#dfece5]/85 text-[#143324] mb-3">
                <Ticket className="w-3.5 h-3.5" aria-hidden="true" />
                Valid Single-Use Invitation
              </span>
              <h1 className="text-3xl sm:text-4xl text-[#18221d] leading-snug">
                {preview.event_name}
              </h1>

              <dl className="grid grid-cols-1 sm:grid-cols-2 gap-4 mt-5 pt-5 border-t border-[#d5dfe4]/80">
                <div className="flex items-start gap-3">
                  <Calendar className="w-4 h-4 text-[#2e5a44] shrink-0 mt-1" aria-hidden="true" />
                  <div>
                    <dt className="text-sm text-[#5d6d66]">Registration Closes</dt>
                    <dd className="text-base font-semibold text-[#18221d] mt-0.5">
                      {new Date(preview.registration_close_at).toLocaleString()}
                    </dd>
                  </div>
                </div>
                <div className="flex items-start gap-3">
                  <Gift className="w-4 h-4 text-[#4c6258] shrink-0 mt-1" aria-hidden="true" />
                  <div>
                    <dt className="text-sm text-[#5d6d66]">Event Gift Budget</dt>
                    <dd className="text-base font-semibold text-[#18221d] mt-0.5 tabular-nums">
                      {formatMinorUnits(preview.budget.amount_minor, preview.budget.currency)}{' '}
                      <span className="text-sm font-normal text-[#5d6d66]">(excl. shipping)</span>
                    </dd>
                  </div>
                </div>
              </dl>
            </GlassCard>

            {/* Sign-in Gate or Join Profile Form */}
            {!session ? (
              <GlassCard elevated className="text-center py-10!">
                <div className="w-14 h-14 rounded-2xl bg-[#dfece5]/85 text-[#2e5a44] flex items-center justify-center mx-auto mb-4">
                  <Lock className="w-6 h-6" aria-hidden="true" />
                </div>
                <h2 className="text-3xl text-[#18221d]">
                  Sign in or create an account to join
                </h2>
                <p className="text-base text-[#4c5b54] max-w-md mx-auto mt-2 mb-7 leading-relaxed">
                  Your account keeps your wishlist, previous-year pairing rule, and Secret Santa
                  assignment private. You will return straight back to this invitation.
                </p>
                <Link
                  to={`/login?returnTo=${encodeURIComponent(`/join/${activeToken}`)}`}
                  className="md-btn-filled"
                >
                  Continue to Sign In / Sign Up
                </Link>
              </GlassCard>
            ) : (
              <GlassCard elevated>
                <h2 className="text-2xl text-[#18221d] flex items-center gap-2.5 mb-1">
                  <Globe2 className="w-5 h-5 text-[#2e5a44]" aria-hidden="true" />
                  <span>Complete Your Participant Profile</span>
                </h2>
                <p className="text-sm text-[#5d6d66] mb-6 leading-relaxed">
                  Joining as <strong className="text-[#18221d]">{session.user.email}</strong>.
                  City and country prevent same-city pairings and lock once the draw is published.
                </p>

                {joinError && (
                  <div
                    role="alert"
                    className="mb-5 p-4 rounded-xl bg-[#fae8e8]/90 backdrop-blur-sm border border-[#a4393c]/25 text-base text-[#5c171a] flex items-start gap-2.5"
                  >
                    <AlertCircle className="w-5 h-5 mt-0.5 shrink-0 text-[#a4393c]" aria-hidden="true" />
                    <span>{joinError}</span>
                  </div>
                )}

                <form onSubmit={handleJoinSubmit} className="space-y-5">
                  <div>
                    <label
                      htmlFor="join-display-name"
                      className="block text-base font-semibold text-[#18221d] mb-1.5"
                    >
                      Display name (shown in the member roster)
                    </label>
                    <input
                      id="join-display-name"
                      type="text"
                      required
                      maxLength={100}
                      value={displayName}
                      onChange={(e) => setDisplayName(e.target.value)}
                      className="md-input"
                    />
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label
                        htmlFor="join-city"
                        className="block text-base font-semibold text-[#18221d] mb-1.5"
                      >
                        City
                      </label>
                      <input
                        id="join-city"
                        type="text"
                        required
                        maxLength={120}
                        value={city}
                        onChange={(e) => setCity(e.target.value)}
                        placeholder="e.g. London"
                        className="md-input"
                      />
                    </div>

                    <div>
                      <label
                        htmlFor="join-country"
                        className="block text-base font-semibold text-[#18221d] mb-1.5"
                      >
                        Country (ISO 3166-1 alpha-2)
                      </label>
                      <select
                        id="join-country"
                        value={countryCode}
                        onChange={(e) => setCountryCode(e.target.value)}
                        className="md-input"
                      >
                        {ISO_COUNTRIES.map((c) => (
                          <option key={c.code} value={c.code}>
                            {c.name}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>

                  <div>
                    <label
                      htmlFor="join-prev-email"
                      className="block text-base font-semibold text-[#18221d] mb-1"
                    >
                      Email of the person you gave a gift to last year{' '}
                      <span className="font-normal text-[#5d6d66]">(Optional)</span>
                    </label>
                    <p className="text-sm text-[#5d6d66] mb-2 leading-relaxed">
                      Used only to avoid repeating the same giver-to-recipient pairing. It is never
                      visible to the organizer or other participants.
                    </p>
                    <input
                      id="join-prev-email"
                      type="email"
                      value={prevRecipientEmail}
                      onChange={(e) => setPrevRecipientEmail(e.target.value)}
                      placeholder="Optional — verified against prior-year participant registry"
                      className="md-input"
                    />
                  </div>

                  <div className="p-4 rounded-xl md-tonal-surface flex items-start gap-2.5 text-sm text-[#4c5b54] leading-relaxed">
                    <ShieldCheck className="w-4 h-4 text-[#2e5a44] shrink-0 mt-1" aria-hidden="true" />
                    <span>
                      Privacy guarantee: After joining, you can create a private wishlist visible
                      only to you and—after the draw—your currently assigned Secret Santa.
                    </span>
                  </div>

                  <button type="submit" disabled={submitting} className="md-btn-filled w-full">
                    {submitting ? 'Redeeming Invitation & Joining…' : 'Confirm & Join Event'}
                  </button>
                </form>
              </GlassCard>
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
}
