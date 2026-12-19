import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  Bell,
  Calendar,
  Check,
  Crown,
  Gift,
  PlusCircle,
  ShieldCheck,
  Ticket,
  Users,
} from 'lucide-react';
import {
  AppShell,
  EventStatusBadge,
  GlassCard,
  ParticipantStatusBadge,
} from '../components/BrandShell';
import { ContextualWinterBackdrop } from '../components/ContextualWinterBackdrop';
import { DashboardEventsSkeleton } from '../components/LoadingSkeletons';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../lib/api';
import { formatMinorUnits } from '../lib/money';
import type { DashboardNotification, EventSummary } from '../types';

export function DashboardPage() {
  const { session } = useAuth();
  const navigate = useNavigate();
  const [events, setEvents] = useState<EventSummary[]>([]);
  const [notifications, setNotifications] = useState<DashboardNotification[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [inviteInput, setInviteInput] = useState('');

  const loadDashboard = useCallback(async () => {
    if (!session?.access_token) return;
    setLoading(true);
    setError(null);
    try {
      const [evRes, notifRes] = await Promise.all([
        apiRequest<{ events: EventSummary[] }>('/events', {
          token: session.access_token,
        }),
        apiRequest<{ notifications: DashboardNotification[] }>('/me/notifications', {
          token: session.access_token,
        }),
      ]);
      setEvents(evRes.events);
      setNotifications(notifRes.notifications);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load dashboard.');
    } finally {
      setLoading(false);
    }
  }, [session?.access_token]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  async function markRead(notice: DashboardNotification) {
    if (!session?.access_token) return;
    try {
      await apiRequest(
        `/events/${notice.event_id}/me/notifications/${notice.notification_id}/read`,
        {
          method: 'POST',
          token: session.access_token,
        }
      );
      setNotifications((prev) =>
        prev.map((n) =>
          n.notification_id === notice.notification_id
            ? { ...n, read_at: new Date().toISOString() }
            : n
        )
      );
    } catch {
      // ignore transient error
    }
  }

  function handleQuickJoin() {
    const raw = inviteInput.trim();
    if (!raw) return;
    const match = raw.match(/\/join\/([^/?#]+)/);
    const token = match ? match[1] : raw;
    navigate(`/join/${encodeURIComponent(token)}`);
  }

  const unreadNotices = notifications.filter((n) => !n.read_at);

  return (
    <AppShell backdrop={<ContextualWinterBackdrop variant="dashboard" />}>
      <div className="space-y-8">
        {/* Clean Editorial Header Region — Calm Whitespace & Generous M3 Buttons */}
        <section className="flex flex-col lg:flex-row lg:items-end justify-between gap-6 pb-6 border-b border-[#d5dfe4]/75">
          <div className="max-w-2xl">
            <p className="inline-flex items-center gap-1.5 text-sm font-medium uppercase tracking-[0.12em] text-[#2e5a44] mb-2">
              <ShieldCheck className="w-4 h-4" aria-hidden="true" />
              <span>Confidential Distributed Exchanges</span>
            </p>
            <h1 className="text-4xl sm:text-5xl text-[#18221d] leading-tight">
              Welcome, {session?.user.display_name}
            </h1>
            <p className="text-lg text-[#4c5b54] mt-2 leading-relaxed">
              Manage your Secret Santa circles, maintain private wishlists, and keep every match
              strictly confidential.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3.5 shrink-0">
            <Link to="/events/new" className="md-btn-filled">
              <PlusCircle className="w-5 h-5" aria-hidden="true" />
              <span>Create Event</span>
            </Link>
            <Link to="/join" className="md-btn-tonal">
              <Ticket className="w-5 h-5" aria-hidden="true" />
              <span>Join with Invite</span>
            </Link>
          </div>
        </section>

        {/* Participant Dashboard Notifications (Locked Decision D-024 — Zero Secrets) */}
        {notifications.length > 0 && (
          <GlassCard aria-live="polite" className="p-6! sm:p-7!">
            <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
              <div className="flex items-center gap-3.5">
                <div className="w-11 h-11 rounded-xl bg-[#dfece5]/85 text-[#2e5a44] flex items-center justify-center shrink-0">
                  <Bell className="w-5 h-5" aria-hidden="true" />
                </div>
                <div>
                  <h2 className="text-2xl text-[#18221d]">Assignment Notices</h2>
                  <p className="text-sm text-[#5d6d66] mt-0.5">
                    Recipient identities are never shown here. Open the event to reveal your match
                    privately.
                  </p>
                </div>
              </div>
              {unreadNotices.length > 0 && (
                <span className="px-3.5 py-1 rounded-full text-sm font-semibold bg-[#fae8e8] text-[#5c171a] border border-[#a4393c]/25">
                  {unreadNotices.length} unread
                </span>
              )}
            </div>

            <div className="space-y-3">
              {notifications.slice(0, 6).map((notice) => {
                const isChanged = notice.type === 'assignment_changed';
                const evName =
                  events.find((e) => e.event_id === notice.event_id)?.name || 'Secret Santa Event';
                return (
                  <div
                    key={notice.notification_id}
                    className={`p-4 sm:p-5 rounded-xl border backdrop-blur-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4 ${
                      !notice.read_at
                        ? isChanged
                          ? 'bg-[#fae8e8]/70 border-[#a4393c]/25'
                          : 'bg-[#dfece5]/60 border-[#2e5a44]/20'
                        : 'bg-white/60 border-[#d5dfe4]/80 opacity-85'
                    }`}
                  >
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold uppercase tracking-wider text-[#2e5a44]">
                          {evName}
                        </span>
                        {isChanged && (
                          <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#a4393c] text-white">
                            Assignment Updated
                          </span>
                        )}
                      </div>
                      <p className="text-base text-[#18221d] font-medium mt-1">
                        {notice.message}
                      </p>
                    </div>

                    <div className="flex flex-wrap items-center gap-2.5 shrink-0">
                      <Link
                        to={`/events/${notice.event_id}`}
                        onClick={() => {
                          if (!notice.read_at) void markRead(notice);
                        }}
                        className="md-btn-filled min-h-[46px]! px-5! py-2! text-sm!"
                      >
                        <span>Open Assignment</span>
                        <ArrowRight className="w-4 h-4" aria-hidden="true" />
                      </Link>
                      {!notice.read_at && (
                        <button
                          type="button"
                          onClick={() => void markRead(notice)}
                          className="md-btn-outlined min-h-[46px]! px-4! py-2! text-sm!"
                        >
                          <Check className="w-4 h-4" aria-hidden="true" />
                          <span>Dismiss</span>
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </GlassCard>
        )}

        {/* Primary Content: Events List (Member Count Prioritized Over Budget) */}
        <section>
          <div className="flex items-baseline justify-between mb-5">
            <h2 className="text-3xl sm:text-[2.1rem] text-[#18221d]">
              Your Secret Santa Events
            </h2>
            <span className="text-base text-[#5d6d66] tabular-nums">
              {events.length} {events.length === 1 ? 'event' : 'events'}
            </span>
          </div>

          {error && (
            <GlassCard className="border-[#a4393c]/30! bg-[#fae8e8]/75! text-base text-[#5c171a] mb-6">
              {error}
            </GlassCard>
          )}

          {loading ? (
            <DashboardEventsSkeleton />
          ) : events.length === 0 ? (
            <GlassCard className="text-center py-14!">
              <div className="w-16 h-16 rounded-2xl bg-[#dfece5]/85 text-[#2e5a44] flex items-center justify-center mx-auto mb-5">
                <Gift className="w-7 h-7" aria-hidden="true" />
              </div>
              <h3 className="text-3xl text-[#18221d]">No events joined yet</h3>
              <p className="text-base text-[#4c5b54] max-w-md mx-auto mt-2 mb-7 leading-relaxed">
                Start a new Secret Santa event for your group (you will be automatically enrolled
                as a participant) or join an existing circle with a single-use invitation link.
              </p>
              <Link to="/events/new" className="md-btn-filled">
                <PlusCircle className="w-5 h-5" aria-hidden="true" />
                <span>Create Your First Event</span>
              </Link>
            </GlassCard>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {events.map((ev) => (
                <GlassCard
                  key={ev.event_id}
                  as="article"
                  className="md-card-interactive flex flex-col justify-between gap-6 p-6! sm:p-7!"
                >
                  <div className="space-y-5">
                    {/* Top Chips Row */}
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <EventStatusBadge status={ev.status} />
                      <div className="flex items-center gap-1.5">
                        {ev.is_organizer && (
                          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-sm font-medium bg-white/75 backdrop-blur-xs text-[#2d4138] border border-[#d5dfe4]">
                            <Crown className="w-3.5 h-3.5 text-[#2e5a44]" aria-hidden="true" />
                            <span>Organizer</span>
                          </span>
                        )}
                        {ev.my_participant_status === 'withdrawn' && (
                          <ParticipantStatusBadge status={ev.my_participant_status} />
                        )}
                      </div>
                    </div>

                    {/* Event Title */}
                    <h3 className="text-[1.75rem] text-[#18221d] leading-snug">{ev.name}</h3>

                    {/* Primary Focal Stat: Member Count (Prioritized over Budget) */}
                    <div className="rounded-xl md-tonal-primary px-4 py-4 flex items-center justify-between gap-4">
                      <div className="flex items-center gap-3.5">
                        <div className="w-12 h-12 rounded-xl bg-white/75 text-[#2e5a44] flex items-center justify-center shrink-0 border border-[#2e5a44]/15">
                          <Users className="w-5 h-5" aria-hidden="true" />
                        </div>
                        <div>
                          <div className="flex items-baseline gap-2.5">
                            <span className="font-heading text-4xl text-[#143324] tabular-nums leading-none">
                              {ev.active_participant_count}
                            </span>
                            <span className="text-base font-medium text-[#2d4138]">
                              {ev.active_participant_count === 1 ? 'Active Member' : 'Active Members'}
                            </span>
                          </div>
                          <p className="text-sm text-[#4c5b54] mt-0.5">
                            {ev.current_assignment_version > 0
                              ? `Published Draw v${ev.current_assignment_version}`
                              : 'Awaiting draw publication'}
                          </p>
                        </div>
                      </div>
                    </div>

                    {/* Secondary Supporting Details: Registration Close & Budget */}
                    <dl className="grid grid-cols-2 gap-4 pt-1 border-t border-[#d5dfe4]/70">
                      <div className="pt-3">
                        <dt className="text-sm text-[#5d6d66] flex items-center gap-1.5">
                          <Calendar className="w-3.5 h-3.5 text-[#4c6258]" aria-hidden="true" />
                          <span>Registration Closes</span>
                        </dt>
                        <dd className="text-base font-semibold text-[#18221d] mt-0.5 tabular-nums">
                          {new Date(ev.registration_close_at).toLocaleDateString()}
                        </dd>
                      </div>
                      <div className="pt-3">
                        <dt className="text-sm text-[#5d6d66] flex items-center gap-1.5">
                          <Gift className="w-3.5 h-3.5 text-[#4c6258]" aria-hidden="true" />
                          <span>Gift Budget</span>
                        </dt>
                        <dd className="text-base font-semibold text-[#18221d] mt-0.5 tabular-nums">
                          {formatMinorUnits(ev.budget.amount_minor, ev.budget.currency)}{' '}
                          <span className="text-sm font-normal text-[#5d6d66]">
                            (excl. shipping)
                          </span>
                        </dd>
                      </div>
                    </dl>
                  </div>

                  {/* Card Footer with Bigger Action Button */}
                  <div className="flex items-center justify-between gap-3 pt-4 border-t border-[#d5dfe4]/70">
                    {ev.unread_notification_count > 0 ? (
                      <span className="text-sm font-semibold text-[#a4393c]">
                        {ev.unread_notification_count} new assignment notice
                      </span>
                    ) : (
                      <span className="text-sm text-[#5d6d66]">
                        {ev.status === 'drawn' && ev.my_participant_status !== 'withdrawn'
                          ? 'Assignment ready to view'
                          : ev.is_organizer
                            ? 'Manage invites & readiness'
                            : 'Edit wishlist & profile'}
                      </span>
                    )}

                    <Link
                      to={`/events/${ev.event_id}`}
                      className="md-btn-tonal min-h-[46px]! px-5! py-2! text-sm!"
                    >
                      <span>Open Event</span>
                      <ArrowRight className="w-4 h-4" aria-hidden="true" />
                    </Link>
                  </div>
                </GlassCard>
              ))}
            </div>
          )}
        </section>

        {/* Secondary Utility Strip: Quick Invitation Redemption */}
        <GlassCard className="p-6! sm:p-7!">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div>
              <h2 className="text-2xl text-[#18221d]">Redeem a single-use invitation</h2>
              <p className="text-sm text-[#5d6d66] mt-0.5">
                Paste the invitation URL or token shared by an event organizer to join immediately.
              </p>
            </div>
            <div className="flex items-center gap-3 w-full md:w-auto md:min-w-[420px]">
              <label htmlFor="quick-invite-input" className="sr-only">
                Invitation link or token
              </label>
              <input
                id="quick-invite-input"
                type="text"
                value={inviteInput}
                onChange={(e) => setInviteInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') handleQuickJoin();
                }}
                placeholder="Paste https://.../join/... or token"
                className="md-input"
              />
              <button
                type="button"
                onClick={handleQuickJoin}
                className="md-btn-filled shrink-0"
              >
                Continue
              </button>
            </div>
          </div>
        </GlassCard>
      </div>
    </AppShell>
  );
}
