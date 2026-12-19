import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AlertCircle, ArrowLeft, Calendar, Gift, Globe2, ShieldCheck } from 'lucide-react';
import { AppShell, GlassCard } from '../components/BrandShell';
import { ContextualWinterBackdrop } from '../components/ContextualWinterBackdrop';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../lib/api';
import { CURRENCY_OPTIONS, ISO_COUNTRIES } from '../lib/countries';
import { parseMajorToMinorUnits } from '../lib/money';
import type { EventSummary } from '../types';

function defaultCloseDateLocal(): string {
  const d = new Date(Date.now() + 7 * 24 * 60 * 60 * 1000);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(
    d.getHours()
  )}:00`;
}

export function CreateEventPage() {
  const { session } = useAuth();
  const navigate = useNavigate();

  const [name, setName] = useState('');
  const [currency, setCurrency] = useState('INR');
  const [budgetMajor, setBudgetMajor] = useState('');
  const [registrationCloseLocal, setRegistrationCloseLocal] = useState(defaultCloseDateLocal);

  // Organizer auto-enrollment participant profile (Locked Decision D-010)
  const [displayName, setDisplayName] = useState(session?.user.display_name || '');
  const [city, setCity] = useState('');
  const [countryCode, setCountryCode] = useState('IN');
  const [prevRecipientEmail, setPrevRecipientEmail] = useState('');

  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!session?.access_token) return;
    setError(null);

    let amountMinor: number;
    try {
      amountMinor = parseMajorToMinorUnits(budgetMajor, currency);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Invalid gift budget.');
      return;
    }

    const parsedDate = new Date(registrationCloseLocal);
    if (Number.isNaN(parsedDate.getTime())) {
      setError('Please enter a valid registration close date and time.');
      return;
    }

    setSubmitting(true);
    try {
      const created = await apiRequest<EventSummary>('/events', {
        method: 'POST',
        token: session.access_token,
        body: {
          name: name.trim(),
          budget: {
            amount_minor: amountMinor,
            currency,
          },
          registration_close_at: parsedDate.toISOString(),
          display_name: displayName.trim() || session.user.display_name,
          city: city.trim(),
          country_code: countryCode,
          previous_year_recipient_email: prevRecipientEmail.trim() || null,
        },
      });
      navigate(`/events/${created.event_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create event.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AppShell backdrop={<ContextualWinterBackdrop variant="create" />}>
      <div className="max-w-2xl mx-auto space-y-6">
        <Link
          to="/"
          className="inline-flex items-center gap-2 text-base font-semibold text-[#2e5a44] hover:text-[#143324] transition-colors"
        >
          <ArrowLeft className="w-4 h-4" aria-hidden="true" />
          <span>Back to Dashboard</span>
        </Link>

        <GlassCard elevated>
          <div className="mb-8">
            <span className="inline-flex items-center gap-1.5 px-3.5 py-1 rounded-full text-sm font-medium bg-white/75 backdrop-blur-xs text-[#2e5a44] border border-[#d5dfe4] mb-3">
              <Gift className="w-3.5 h-3.5" aria-hidden="true" />
              New Secret Santa Event
            </span>
            <h1 className="text-3xl sm:text-4xl text-[#18221d] leading-tight">
              Create a Distributed Gift Exchange
            </h1>
            <p className="text-base text-[#4c5b54] mt-2 leading-relaxed">
              You are automatically enrolled as a participant. Organizer permissions never reveal
              the assignment graph, private wishlists, or previous-year pairings.
            </p>
          </div>

          {error && (
            <div
              role="alert"
              className="mb-6 p-4 rounded-xl bg-[#fae8e8]/90 backdrop-blur-sm border border-[#a4393c]/25 text-base text-[#5c171a] flex items-start gap-2.5"
            >
              <AlertCircle className="w-5 h-5 mt-0.5 shrink-0 text-[#a4393c]" aria-hidden="true" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-8">
            {/* Section 1: Event Configuration */}
            <div className="space-y-5">
              <div className="flex items-center gap-2.5 pb-2 border-b border-[#d5dfe4]/80">
                <Calendar className="w-5 h-5 text-[#2e5a44]" aria-hidden="true" />
                <h2 className="text-2xl text-[#18221d]">1. Event Details</h2>
              </div>

              <div>
                <label
                  htmlFor="event-name"
                  className="block text-base font-semibold text-[#18221d] mb-1.5"
                >
                  Event name
                </label>
                <input
                  id="event-name"
                  type="text"
                  required
                  maxLength={140}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Winter Solstice Friends Across Cities"
                  className="md-input"
                />
              </div>

              <div>
                <label
                  htmlFor="event-close-at"
                  className="block text-base font-semibold text-[#18221d] mb-1.5"
                >
                  Registration close date &amp; time
                </label>
                <input
                  id="event-close-at"
                  type="datetime-local"
                  required
                  value={registrationCloseLocal}
                  onChange={(e) => setRegistrationCloseLocal(e.target.value)}
                  className="md-input sm:max-w-xs!"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label
                    htmlFor="event-currency"
                    className="block text-base font-semibold text-[#18221d] mb-1.5"
                  >
                    Event currency
                  </label>
                  <select
                    id="event-currency"
                    value={currency}
                    onChange={(e) => setCurrency(e.target.value)}
                    className="md-input"
                  >
                    {CURRENCY_OPTIONS.map((c) => (
                      <option key={c.code} value={c.code}>
                        {c.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="event-budget"
                    className="block text-base font-semibold text-[#18221d] mb-1.5"
                  >
                    Gift budget ({currency})
                  </label>
                  <input
                    id="event-budget"
                    type="text"
                    inputMode="decimal"
                    required
                    value={budgetMajor}
                    onChange={(e) => setBudgetMajor(e.target.value)}
                    placeholder={currency === 'JPY' || currency === 'KRW' ? '5000' : '100.00'}
                    className="md-input"
                  />
                  <p className="text-sm text-[#5d6d66] mt-1.5">
                    One currency per event. Shipping is excluded from the budget.
                  </p>
                </div>
              </div>
            </div>

            {/* Section 2: Organizer's Auto-Enrolled Participant Profile */}
            <div className="space-y-5 pt-2">
              <div className="pb-2 border-b border-[#d5dfe4]/80">
                <h2 className="text-2xl text-[#18221d] flex items-center gap-2.5">
                  <Globe2 className="w-5 h-5 text-[#2e5a44]" aria-hidden="true" />
                  <span>2. Your Participant Profile</span>
                </h2>
                <p className="text-sm text-[#5d6d66] mt-1">
                  City and country are collected separately so participants in the same city and
                  country are never paired together. Location locks once the draw is published.
                </p>
              </div>

              <div>
                <label
                  htmlFor="org-display-name"
                  className="block text-base font-semibold text-[#18221d] mb-1.5"
                >
                  Display name in the event roster
                </label>
                <input
                  id="org-display-name"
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
                    htmlFor="org-city"
                    className="block text-base font-semibold text-[#18221d] mb-1.5"
                  >
                    City
                  </label>
                  <input
                    id="org-city"
                    type="text"
                    required
                    maxLength={120}
                    value={city}
                    onChange={(e) => setCity(e.target.value)}
                    placeholder="e.g. Hyderabad"
                    className="md-input"
                  />
                </div>

                <div>
                  <label
                    htmlFor="org-country"
                    className="block text-base font-semibold text-[#18221d] mb-1.5"
                  >
                    Country (ISO 3166-1 alpha-2)
                  </label>
                  <select
                    id="org-country"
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
                  htmlFor="org-prev-email"
                  className="block text-base font-semibold text-[#18221d] mb-1"
                >
                  Email of the person you gave a gift to last year{' '}
                  <span className="font-normal text-[#5d6d66]">(Optional)</span>
                </label>
                <p className="text-sm text-[#5d6d66] mb-2 leading-relaxed">
                  Enter the email address of the person you gifted to last year. Used solely to
                  avoid repeating the same giver-to-recipient pairing, verified against the
                  prior-year registry, and kept strictly private.
                </p>
                <input
                  id="org-prev-email"
                  type="email"
                  value={prevRecipientEmail}
                  onChange={(e) => setPrevRecipientEmail(e.target.value)}
                  placeholder="Optional — verified against prior-year participant registry"
                  className="md-input"
                />
              </div>
            </div>

            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pt-5 border-t border-[#d5dfe4]/80">
              <div className="flex items-center gap-2 text-sm text-[#5d6d66]">
                <ShieldCheck className="w-4 h-4 text-[#2e5a44] shrink-0" aria-hidden="true" />
                <span>Next: generate shareable invitation links valid until the draw runs.</span>
              </div>
              <button type="submit" disabled={submitting} className="md-btn-filled shrink-0">
                {submitting ? 'Creating Event…' : 'Create Event & Enroll'}
              </button>
            </div>
          </form>
        </GlassCard>
      </div>
    </AppShell>
  );
}
