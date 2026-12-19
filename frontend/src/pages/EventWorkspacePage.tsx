import { useCallback, useEffect, useState, type ChangeEvent, type FormEvent } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Calendar,
  Check,
  CheckCircle2,
  Copy,
  Crown,
  ExternalLink,
  Gift,
  ImagePlus,
  Lock,
  Plus,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Ticket,
  Trash2,
  UserMinus,
  Users,
} from 'lucide-react';
import {
  AppShell,
  EventStatusBadge,
  GlassCard,
  ParticipantStatusBadge,
} from '../components/BrandShell';
import {
  ContextualWinterBackdrop,
  type ContextualBackdropVariant,
} from '../components/ContextualWinterBackdrop';
import { LaughingSantaReveal } from '../components/LaughingSantaReveal';
import { EventWorkspaceSkeleton } from '../components/LoadingSkeletons';
import { PrivateWishlistImage } from '../components/PrivateWishlistImage';
import { useAuth } from '../context/AuthContext';
import { ApiClientError, apiRequest } from '../lib/api';
import { ISO_COUNTRIES } from '../lib/countries';
import {
  formatMinorUnits,
  minorUnitsToInputString,
  parseMajorToMinorUnits,
} from '../lib/money';
import type {
  DashboardNotification,
  EventDetails,
  InfeasibilityDiagnostics,
  InvitationCreated,
  InvitationRecord,
  OwnAssignmentResponse,
  OwnEventProfile,
  RecoveryStatusResponse,
  RosterMember,
  WishlistItem,
  WishlistResponse,
  WithdrawResponse,
} from '../types';

type WorkspaceTab = 'assignment' | 'wishlist' | 'roster' | 'organizer';

export function EventWorkspacePage() {
  const { eventId } = useParams<{ eventId: string }>();
  const { session } = useAuth();
  const token = session?.access_token || '';

  const [activeTab, setActiveTab] = useState<WorkspaceTab>('assignment');
  const [event, setEvent] = useState<EventDetails | null>(null);
  const [roster, setRoster] = useState<RosterMember[]>([]);
  const [profile, setProfile] = useState<OwnEventProfile | null>(null);
  const [wishlist, setWishlist] = useState<WishlistItem[]>([]);
  const [assignment, setAssignment] = useState<OwnAssignmentResponse | null>(null);
  const [notifications, setNotifications] = useState<DashboardNotification[]>([]);
  const [invitations, setInvitations] = useState<InvitationRecord[]>([]);
  const [recoveryStatus, setRecoveryStatus] = useState<RecoveryStatusResponse | null>(null);

  const [loading, setLoading] = useState(true);
  const [pageError, setPageError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{
    kind: 'success' | 'error';
    text: string;
    diagnostics?: InfeasibilityDiagnostics;
  } | null>(null);

  // Organizer controls state
  const [latestCreatedInvite, setLatestCreatedInvite] = useState<InvitationCreated | null>(
    null
  );
  const [copiedInvite, setCopiedInvite] = useState(false);
  const [confirmingDraw, setConfirmingDraw] = useState(false);
  const [runningDraw, setRunningDraw] = useState(false);
  const [postponeDateLocal, setPostponeDateLocal] = useState('');

  // Wishlist add-item form state
  const [newTitle, setNewTitle] = useState('');
  const [newPriceMajor, setNewPriceMajor] = useState('');
  const [newPriority, setNewPriority] = useState('1');
  const [newLink, setNewLink] = useState('');
  const [newImageRef, setNewImageRef] = useState<string | null>(null);
  const [newImageUrl, setNewImageUrl] = useState<string | null>(null);
  const [uploadingImage, setUploadingImage] = useState(false);
  const [savingWishlist, setSavingWishlist] = useState(false);

  // Profile form state
  const [profName, setProfName] = useState('');
  const [profCity, setProfCity] = useState('');
  const [profCountry, setProfCountry] = useState('IN');
  const [profPrevEmail, setProfPrevEmail] = useState('');
  const [savingProfile, setSavingProfile] = useState(false);
  const [withdrawing, setWithdrawing] = useState(false);

  const loadWorkspace = useCallback(async () => {
    if (!token || !eventId) return;
    setLoading(true);
    setPageError(null);
    try {
      const evDetails = await apiRequest<EventDetails>(`/events/${eventId}`, { token });
      setEvent(evDetails);

      const [rosterRes, profRes, wlRes, notifRes, recRes] = await Promise.all([
        apiRequest<{ participants: RosterMember[] }>(`/events/${eventId}/participants`, {
          token,
        }),
        apiRequest<OwnEventProfile>(`/events/${eventId}/me/profile`, { token }),
        apiRequest<WishlistResponse>(`/events/${eventId}/me/wishlist`, { token }),
        apiRequest<{ notifications: DashboardNotification[] }>(
          `/events/${eventId}/me/notifications`,
          { token }
        ),
        apiRequest<RecoveryStatusResponse>(`/events/${eventId}/recovery-status`, { token }),
      ]);

      setRoster(rosterRes.participants);
      setProfile(profRes);
      setProfName(profRes.display_name);
      setProfCity(profRes.city);
      setProfCountry(profRes.country_code);
      setProfPrevEmail(profRes.previous_year_recipient_email || '');
      setWishlist(wlRes.items);
      setNotifications(notifRes.notifications);
      setRecoveryStatus(recRes);

      if (evDetails.is_organizer) {
        const invRes = await apiRequest<{ invitations: InvitationRecord[] }>(
          `/events/${eventId}/invitations`,
          { token }
        );
        setInvitations(invRes.invitations);
      }

      if (
        evDetails.status === 'drawn' &&
        evDetails.current_assignment_version > 0 &&
        evDetails.my_participant_status !== 'withdrawn'
      ) {
        try {
          const myMatch = await apiRequest<OwnAssignmentResponse>(
            `/events/${eventId}/me/assignment`,
            { token }
          );
          setAssignment(myMatch);
        } catch {
          setAssignment(null);
        }
      } else {
        setAssignment(null);
      }
    } catch (err) {
      setPageError(err instanceof Error ? err.message : 'Unable to load event workspace.');
    } finally {
      setLoading(false);
    }
  }, [eventId, token]);

  useEffect(() => {
    void loadWorkspace();
  }, [loadWorkspace]);

  // Default to wishlist or organizer tab before draw is published
  useEffect(() => {
    if (!event) return;
    if (event.status !== 'drawn' && activeTab === 'assignment') {
      setActiveTab(event.is_organizer ? 'organizer' : 'wishlist');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [event?.event_id, event?.status]);

  // Contextual background selection:
  // - Santa Reveal (when draw is released and viewing assignment) -> subtle Santa in background
  // - Pre-draw event workspace -> graceful reindeers in the snow (NO gifts)
  // - Wishlist tab -> gentle candle lantern & scroll
  // - Post-draw roster / organizer -> quiet snowy pine horizon & starlight arc
  const backdropVariant: ContextualBackdropVariant =
    activeTab === 'assignment' && assignment
      ? 'event-reveal'
      : activeTab === 'wishlist'
        ? 'event-wishlist'
        : event?.status === 'drawn'
          ? 'event-post-draw'
          : 'event-pre-draw';

  // --- Organizer Actions ---

  async function handleGenerateInvite() {
    if (!eventId || !token) return;
    setFeedback(null);
    try {
      const created = await apiRequest<InvitationCreated>(
        `/events/${eventId}/invitations`,
        {
          method: 'POST',
          token,
        }
      );
      setLatestCreatedInvite(created);
      setCopiedInvite(false);
      await loadWorkspace();
    } catch (err) {
      setFeedback({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Failed to generate invitation link.',
      });
    }
  }

  async function handleCopyInvite(fullUrl: string) {
    try {
      await navigator.clipboard.writeText(fullUrl);
      setCopiedInvite(true);
    } catch {
      setCopiedInvite(false);
    }
  }

  async function handleExecuteDraw() {
    if (!eventId || !token) return;
    setRunningDraw(true);
    setFeedback(null);
    try {
      const res = await apiRequest<{ assignment_version: number; participant_count: number }>(
        `/events/${eventId}/draw`,
        {
          method: 'POST',
          token,
        }
      );
      setConfirmingDraw(false);
      setFeedback({
        kind: 'success',
        text: `Draw version ${res.assignment_version} validated and published for ${res.participant_count} active participants. Active invitation links have expired.`,
      });
      await loadWorkspace();
      setActiveTab('assignment');
    } catch (err) {
      setConfirmingDraw(false);
      if (err instanceof ApiClientError) {
        setFeedback({
          kind: 'error',
          text: err.message,
          diagnostics: err.diagnostics,
        });
      } else {
        setFeedback({
          kind: 'error',
          text: err instanceof Error ? err.message : 'Draw could not be published.',
        });
      }
    } finally {
      setRunningDraw(false);
    }
  }

  async function handleResolutionAction(action: 'postpone' | 'cancel' | 'reopen') {
    if (!eventId || !token) return;
    setFeedback(null);
    const body: Record<string, unknown> = { resolution_action: action };
    if (action === 'postpone' && postponeDateLocal) {
      const dt = new Date(postponeDateLocal);
      if (!Number.isNaN(dt.getTime())) {
        body.registration_close_at = dt.toISOString();
      }
    }
    try {
      await apiRequest(`/events/${eventId}`, {
        method: 'PATCH',
        token,
        body,
      });
      setFeedback({
        kind: 'success',
        text:
          action === 'postpone'
            ? 'Event postponed.'
            : action === 'cancel'
              ? 'Event cancelled.'
              : 'Event reopened.',
      });
      await loadWorkspace();
    } catch (err) {
      setFeedback({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Could not update event status.',
      });
    }
  }

  // --- Wishlist Actions ---

  async function handleImageUpload(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file || !eventId || !token) return;
    setUploadingImage(true);
    setFeedback(null);
    try {
      const formData = new FormData();
      formData.append('file', file);
      const uploaded = await apiRequest<{ image_ref: string; image_url: string }>(
        `/events/${eventId}/me/wishlist/images`,
        {
          method: 'POST',
          token,
          formData,
        }
      );
      setNewImageRef(uploaded.image_ref);
      setNewImageUrl(uploaded.image_url);
    } catch (err) {
      setFeedback({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Image upload failed.',
      });
    } finally {
      setUploadingImage(false);
      e.target.value = '';
    }
  }

  async function persistWishlist(nextItems: WishlistItem[]) {
    if (!eventId || !token) return;
    setSavingWishlist(true);
    setFeedback(null);
    try {
      const res = await apiRequest<WishlistResponse>(`/events/${eventId}/me/wishlist`, {
        method: 'PUT',
        token,
        body: {
          items: nextItems.map((item, index) => ({
            item_id: item.item_id,
            title: item.title,
            price_minor: item.price_minor,
            priority: item.priority || index + 1,
            link: item.link || null,
            image_ref: item.image_ref || null,
          })),
        },
      });
      setWishlist(res.items);
      setFeedback({ kind: 'success', text: 'Your private wishlist has been saved.' });
    } catch (err) {
      setFeedback({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Unable to save wishlist.',
      });
    } finally {
      setSavingWishlist(false);
    }
  }

  async function handleAddWishlistItem(e: FormEvent) {
    e.preventDefault();
    if (!event) return;
    let priceMinor = 0;
    try {
      priceMinor = parseMajorToMinorUnits(
        newPriceMajor.trim() || '0',
        event.budget.currency
      );
    } catch (err) {
      setFeedback({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Invalid item price.',
      });
      return;
    }

    const prio = Math.max(1, Number.parseInt(newPriority || '1', 10) || 1);
    const nextItem: WishlistItem = {
      title: newTitle.trim(),
      price_minor: priceMinor,
      priority: prio,
      link: newLink.trim() || null,
      image_ref: newImageRef,
      image_url: newImageUrl,
    };

    await persistWishlist([...wishlist, nextItem]);
    setNewTitle('');
    setNewPriceMajor('');
    setNewPriority(String(wishlist.length + 2));
    setNewLink('');
    setNewImageRef(null);
    setNewImageUrl(null);
  }

  // --- Profile & Immediate Self-Withdrawal (D-031) ---

  async function handleSaveProfile(e: FormEvent) {
    e.preventDefault();
    if (!eventId || !token || !profile) return;
    setSavingProfile(true);
    setFeedback(null);
    try {
      const body: Record<string, unknown> = {
        display_name: profName.trim(),
      };
      if (!profile.location_locked) {
        body.city = profCity.trim();
        body.country_code = profCountry;
        body.previous_year_recipient_email = profPrevEmail.trim() || null;
      }
      const updated = await apiRequest<OwnEventProfile>(`/events/${eventId}/me/profile`, {
        method: 'PATCH',
        token,
        body,
      });
      setProfile(updated);
      setFeedback({ kind: 'success', text: 'Your event profile has been updated.' });
      await loadWorkspace();
    } catch (err) {
      setFeedback({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Unable to update profile.',
      });
    } finally {
      setSavingProfile(false);
    }
  }

  /**
   * Locked Decision D-031 & DESIGN.md Section 5:
   * "Only a participant can withdraw themselves; clicking Withdraw/Drop Out
   *  takes effect immediately" — NO separate confirmation dialog!
   */
  async function handleImmediateWithdraw() {
    if (!eventId || !token) return;
    setWithdrawing(true);
    setFeedback(null);
    try {
      const res = await apiRequest<WithdrawResponse>(`/events/${eventId}/withdraw`, {
        method: 'POST',
        token,
      });
      const detail =
        res.recovery_status === 'succeeded'
          ? 'You have withdrawn immediately, and remaining participants were privately reassigned with minimal disruption.'
          : res.recovery_status === 'infeasible'
            ? 'You have withdrawn immediately. No valid automatic reassignment existed, so the event entered Recovery Needed for organizer action.'
            : 'You have withdrawn from this event immediately.';
      setFeedback({ kind: 'success', text: detail });
      await loadWorkspace();
    } catch (err) {
      setFeedback({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Could not complete withdrawal.',
      });
    } finally {
      setWithdrawing(false);
    }
  }

  async function handleAckNotice(notificationId: string) {
    if (!eventId || !token) return;
    try {
      await apiRequest(`/events/${eventId}/me/notifications/${notificationId}/read`, {
        method: 'POST',
        token,
      });
      setNotifications((prev) =>
        prev.map((n) =>
          n.notification_id === notificationId
            ? { ...n, read_at: new Date().toISOString() }
            : n
        )
      );
    } catch {
      // ignore
    }
  }

  if (loading) {
    return (
      <AppShell backdrop={<ContextualWinterBackdrop variant="event-pre-draw" />}>
        <EventWorkspaceSkeleton />
      </AppShell>
    );
  }

  if (pageError || !event) {
    return (
      <AppShell backdrop={<ContextualWinterBackdrop variant="event-pre-draw" />}>
        <GlassCard className="border-[#a4393c]/30! bg-[#fae8e8]/70!">
          <div className="flex items-start gap-3.5">
            <AlertCircle className="w-6 h-6 text-[#a4393c] mt-0.5 shrink-0" />
            <div>
              <h1 className="text-2xl text-[#5c171a]">Event Unavailable</h1>
              <p className="text-base text-[#18221d] mt-1.5">
                {pageError || 'You do not have access to this event.'}
              </p>
              <Link to="/" className="md-btn-filled mt-6">
                Return to Dashboard
              </Link>
            </div>
          </div>
        </GlassCard>
      </AppShell>
    );
  }

  const hasChangedNotice = notifications.some((n) => n.type === 'assignment_changed');
  const unreadEventNotices = notifications.filter((n) => !n.read_at);
  const fullInviteUrl = latestCreatedInvite
    ? `${window.location.origin}${latestCreatedInvite.join_path}`
    : '';
  const activeDiagnostics: InfeasibilityDiagnostics | null =
    feedback?.diagnostics ||
    event.organizer_operations?.feasibility.diagnostics ||
    recoveryStatus?.current_feasibility?.diagnostics ||
    null;

  return (
    <AppShell backdrop={<ContextualWinterBackdrop variant={backdropVariant} />}>
      <div className="space-y-7">
        <Link
          to="/"
          className="inline-flex items-center gap-2 text-base font-semibold text-[#2e5a44] hover:text-[#143324] transition-colors"
        >
          <ArrowLeft className="w-4 h-4" aria-hidden="true" />
          <span>Back to All Events</span>
        </Link>

        {/* Top Event Header Card — Member Count as Focal Metric, Budget as Secondary Metadata */}
        <GlassCard elevated className="pb-0!">
          <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-6">
            <div className="space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                <EventStatusBadge status={event.status} />
                <ParticipantStatusBadge status={event.my_participant_status} />
                {event.is_organizer && (
                  <span className="inline-flex items-center gap-1.5 px-3.5 py-1 rounded-full text-sm font-medium bg-white/75 backdrop-blur-xs text-[#2d4138] border border-[#d5dfe4]">
                    <Crown className="w-3.5 h-3.5 text-[#2e5a44]" aria-hidden="true" />
                    <span>Organizer &amp; Participant</span>
                  </span>
                )}
              </div>

              <h1 className="text-4xl sm:text-5xl text-[#18221d] leading-tight">
                {event.name}
              </h1>

              {/* Understated Secondary Event Metadata: Close Date, Budget, Version */}
              <div className="flex flex-wrap items-center gap-x-6 gap-y-2 pt-1 text-base text-[#4c5b54]">
                <span className="inline-flex items-center gap-1.5">
                  <Calendar className="w-4 h-4 text-[#4c6258]" aria-hidden="true" />
                  <span>
                    Closes{' '}
                    <strong className="font-semibold text-[#18221d]">
                      {new Date(event.registration_close_at).toLocaleString()}
                    </strong>
                  </span>
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Gift className="w-4 h-4 text-[#4c6258]" aria-hidden="true" />
                  <span>
                    Budget:{' '}
                    <strong className="font-semibold text-[#18221d] tabular-nums">
                      {formatMinorUnits(event.budget.amount_minor, event.budget.currency)}
                    </strong>{' '}
                    <span className="text-sm text-[#5d6d66]">(excl. shipping)</span>
                  </span>
                </span>
                {event.current_assignment_version > 0 && (
                  <span className="inline-flex items-center gap-1.5">
                    <Sparkles className="w-4 h-4 text-[#2e5a44]" aria-hidden="true" />
                    <span className="font-medium text-[#18221d]">
                      Draw v{event.current_assignment_version}
                    </span>
                  </span>
                )}
              </div>
            </div>

            {/* Primary Focal KPI: Active Members */}
            <div className="rounded-2xl md-tonal-primary px-6 py-4 shrink-0 min-w-[235px] flex flex-col justify-between gap-2">
              <div className="flex items-center justify-between gap-3">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-[0.12em] text-[#2e5a44]">
                  <Users className="w-4 h-4" aria-hidden="true" />
                  <span>Event Members</span>
                </span>
                {event.withdrawn_participant_count > 0 && (
                  <span className="text-sm text-[#5d6d66]">
                    {event.withdrawn_participant_count} withdrawn
                  </span>
                )}
              </div>

              <div className="flex items-baseline gap-2.5 mt-0.5">
                <span className="font-heading text-5xl text-[#143324] tabular-nums leading-none">
                  {event.active_participant_count}
                </span>
                <span className="text-base font-medium text-[#2d4138]">
                  {event.active_participant_count === 1 ? 'Active Member' : 'Active Members'}
                </span>
              </div>

              <button
                type="button"
                onClick={() => setActiveTab('roster')}
                className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#2e5a44] hover:text-[#143324] hover:underline self-start mt-1 cursor-pointer"
              >
                <span>View member roster</span>
                <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>

          {/* Unread Event Assignment Notices (Zero-Secret) */}
          {unreadEventNotices.length > 0 && (
            <div
              role="status"
              aria-live="polite"
              className="mt-6 pt-5 border-t border-[#d5dfe4]/80 space-y-3"
            >
              {unreadEventNotices.map((n) => (
                <div
                  key={n.notification_id}
                  className="p-4 sm:p-5 rounded-xl bg-[#dfece5]/65 backdrop-blur-sm border border-[#2e5a44]/20 flex flex-wrap items-center justify-between gap-3 text-base"
                >
                  <span className="font-medium text-[#143324]">{n.message}</span>
                  <div className="flex flex-wrap items-center gap-2.5">
                    <button
                      type="button"
                      onClick={() => {
                        setActiveTab('assignment');
                        void handleAckNotice(n.notification_id);
                      }}
                      className="md-btn-filled min-h-[44px]! px-5! py-2! text-sm!"
                    >
                      View Match
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleAckNotice(n.notification_id)}
                      className="md-btn-outlined min-h-[44px]! px-4! py-2! text-sm!"
                    >
                      Mark Read
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Larger Material Design 3 Primary Tab Bar */}
          <div
            role="tablist"
            aria-label="Event sections"
            className="mt-7 -mx-6 sm:-mx-8 px-6 sm:px-8 border-t border-[#d5dfe4]/80 flex overflow-x-auto gap-1 sm:gap-2"
          >
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'assignment'}
              onClick={() => setActiveTab('assignment')}
              className={`inline-flex items-center gap-2 min-h-[52px] px-5 py-3.5 text-base font-semibold whitespace-nowrap border-b-2 transition-colors cursor-pointer ${
                activeTab === 'assignment'
                  ? 'border-[#2e5a44] text-[#2e5a44]'
                  : 'border-transparent text-[#4c5b54] hover:text-[#18221d] hover:bg-white/50'
              }`}
            >
              <Sparkles className="w-4 h-4" aria-hidden="true" />
              <span>My Assignment</span>
            </button>

            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'wishlist'}
              onClick={() => setActiveTab('wishlist')}
              className={`inline-flex items-center gap-2 min-h-[52px] px-5 py-3.5 text-base font-semibold whitespace-nowrap border-b-2 transition-colors cursor-pointer ${
                activeTab === 'wishlist'
                  ? 'border-[#2e5a44] text-[#2e5a44]'
                  : 'border-transparent text-[#4c5b54] hover:text-[#18221d] hover:bg-white/50'
              }`}
            >
              <Gift className="w-4 h-4" aria-hidden="true" />
              <span>Private Wishlist ({wishlist.length})</span>
            </button>

            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'roster'}
              onClick={() => setActiveTab('roster')}
              className={`inline-flex items-center gap-2 min-h-[52px] px-5 py-3.5 text-base font-semibold whitespace-nowrap border-b-2 transition-colors cursor-pointer ${
                activeTab === 'roster'
                  ? 'border-[#2e5a44] text-[#2e5a44]'
                  : 'border-transparent text-[#4c5b54] hover:text-[#18221d] hover:bg-white/50'
              }`}
            >
              <Users className="w-4 h-4" aria-hidden="true" />
              <span>Members ({event.active_participant_count}) &amp; Profile</span>
            </button>

            {event.is_organizer && (
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === 'organizer'}
                onClick={() => setActiveTab('organizer')}
                className={`inline-flex items-center gap-2 min-h-[52px] px-5 py-3.5 text-base font-semibold whitespace-nowrap border-b-2 transition-colors cursor-pointer ${
                  activeTab === 'organizer'
                    ? 'border-[#2e5a44] text-[#2e5a44]'
                    : 'border-transparent text-[#4c5b54] hover:text-[#18221d] hover:bg-white/50'
                }`}
              >
                <Crown className="w-4 h-4" aria-hidden="true" />
                <span>Organizer Operations</span>
              </button>
            )}
          </div>
        </GlassCard>

        {/* Feedback Banner */}
        {feedback && (
          <div
            role={feedback.kind === 'error' ? 'alert' : 'status'}
            className={`tab-panel-transition p-4 sm:p-5 rounded-2xl border backdrop-blur-md flex items-start gap-3 text-base ${
              feedback.kind === 'error'
                ? 'bg-[#fae8e8]/90 border-[#a4393c]/25 text-[#5c171a]'
                : 'bg-[#dfece5]/80 border-[#2e5a44]/20 text-[#143324]'
            }`}
          >
            {feedback.kind === 'error' ? (
              <AlertCircle className="w-5 h-5 text-[#a4393c] shrink-0 mt-0.5" aria-hidden="true" />
            ) : (
              <CheckCircle2 className="w-5 h-5 text-[#2e5a44] shrink-0 mt-0.5" aria-hidden="true" />
            )}
            <p className="font-medium leading-relaxed">{feedback.text}</p>
          </div>
        )}

        {/* Animated Tab Panel Container */}
        <div key={activeTab} className="tab-panel-transition">
          {/* TAB 1: PARTICIPANT OWN ASSIGNMENT REVEAL */}
          {activeTab === 'assignment' && (
            <div className="space-y-6">
              {event.my_participant_status === 'withdrawn' ? (
                <GlassCard>
                  <h2 className="text-3xl text-[#18221d]">
                    You have withdrawn from this event
                  </h2>
                  <p className="text-base text-[#4c5b54] mt-2 leading-relaxed">
                    Withdrawn participants are removed from both giver and recipient pools and no
                    longer have an active Secret Santa assignment.
                  </p>
                </GlassCard>
              ) : event.status === 'recovery_needed' ? (
                <GlassCard className="border-[#a4393c]/30! bg-[#fae8e8]/70!">
                  <div className="flex items-start gap-3.5">
                    <AlertTriangle className="w-6 h-6 text-[#a4393c] shrink-0 mt-0.5" />
                    <div>
                      <h2 className="text-2xl text-[#5c171a]">
                        Event Awaiting Organizer Recovery Action
                      </h2>
                      <p className="text-base text-[#18221d] mt-1.5 leading-relaxed">
                        A post-draw withdrawal left no valid assignment under the three baseline
                        rules. Rather than relaxing any rule automatically or revealing the graph,
                        assignments are paused until the organizer adds a participant, postpones, or
                        cancels.
                      </p>
                    </div>
                  </div>
                </GlassCard>
              ) : !assignment ? (
                <GlassCard className="text-center py-12!">
                  <div className="w-16 h-16 rounded-2xl bg-[#dfece5]/85 text-[#2e5a44] flex items-center justify-center mx-auto mb-5">
                    <Gift className="w-7 h-7" aria-hidden="true" />
                  </div>
                  <h2 className="text-3xl text-[#18221d]">Assignments Not Drawn Yet</h2>
                  <p className="text-base text-[#4c5b54] max-w-lg mx-auto mt-2 mb-7 leading-relaxed">
                    Prepare your private wishlist while participants finish joining. Once the
                    organizer runs the validated draw, your recipient will appear right here.
                  </p>
                  <button
                    type="button"
                    onClick={() => setActiveTab('wishlist')}
                    className="md-btn-filled"
                  >
                    Edit My Private Wishlist
                  </button>
                </GlassCard>
              ) : (
                <>
                  <GlassCard elevated>
                    {hasChangedNotice && (
                      <div
                        role="status"
                        aria-live="polite"
                        className="mb-6 p-4 rounded-xl bg-[#fae8e8]/85 backdrop-blur-sm border border-[#a4393c]/25 flex items-center gap-2.5 text-base font-medium text-[#5c171a]"
                      >
                        <RefreshCw className="w-4 h-4 shrink-0 text-[#a4393c]" aria-hidden="true" />
                        <span>
                          Your assignment has changed because the event needed a valid redraw (Draw
                          Version {assignment.assignment_version}).
                        </span>
                      </div>
                    )}

                    {/* Locked Decision D-023: Laughing Santa reveal animation */}
                    <LaughingSantaReveal recipientName={assignment.recipient.display_name} />

                    <div className="mt-5 p-4 rounded-xl md-tonal-surface flex items-center justify-center gap-2.5 text-sm text-[#4c5b54]">
                      <ShieldCheck className="w-4 h-4 text-[#2e5a44] shrink-0" aria-hidden="true" />
                      <span>
                        You can see only the person you are gifting to. The identity of your Secret
                        Santa remains private.
                      </span>
                    </div>
                  </GlassCard>

                  {/* Recipient's Private Wishlist Partitioned by Event Budget */}
                  <GlassCard>
                    <div className="flex flex-wrap items-baseline justify-between gap-2 mb-6 pb-4 border-b border-[#d5dfe4]/80">
                      <div>
                        <h2 className="text-3xl text-[#18221d]">
                          {assignment.recipient.display_name}&apos;s Private Wishlist
                        </h2>
                        <p className="text-sm text-[#5d6d66] mt-1">
                          Visible exclusively to you as their currently assigned Secret Santa ·
                          Event budget:{' '}
                          <strong className="text-[#18221d]">
                            {formatMinorUnits(
                              assignment.budget.amount_minor,
                              assignment.budget.currency
                            )}
                          </strong>{' '}
                          (shipping excluded)
                        </p>
                      </div>
                    </div>

                    {assignment.wishlist.items.length === 0 ? (
                      <p className="text-base text-[#5d6d66] p-6 rounded-xl md-tonal-surface text-center">
                        {assignment.recipient.display_name} has not added wishlist items yet. Check
                        back soon!
                      </p>
                    ) : (
                      <div className="space-y-8">
                        {assignment.wishlist.within_budget.length > 0 && (
                          <div>
                            <h3 className="text-base uppercase tracking-[0.1em] text-[#2e5a44] mb-4">
                              Within Gift Budget ({assignment.wishlist.within_budget.length})
                            </h3>
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                              {assignment.wishlist.within_budget.map((item) => (
                                <div
                                  key={item.item_id || item.title}
                                  className="p-4 rounded-xl bg-white/70 backdrop-blur-sm border border-[#d5dfe4] flex items-start gap-4"
                                >
                                  <PrivateWishlistImage
                                    title={item.title}
                                    imageUrl={item.image_url}
                                    token={token}
                                  />
                                  <div className="min-w-0 flex-1">
                                    <div className="flex items-center justify-between gap-2">
                                      <span className="text-xs font-semibold text-[#143324] bg-[#dfece5] px-2.5 py-0.5 rounded-full">
                                        Priority #{item.priority}
                                      </span>
                                      <span className="text-base font-semibold text-[#18221d] tabular-nums">
                                        {formatMinorUnits(
                                          item.price_minor,
                                          assignment.budget.currency
                                        )}
                                      </span>
                                    </div>
                                    <p className="text-lg font-semibold text-[#18221d] mt-1.5 break-words">
                                      {item.title}
                                    </p>
                                    {item.link && (
                                      <a
                                        href={item.link}
                                        target="_blank"
                                        rel="noreferrer"
                                        className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#2e5a44] hover:underline mt-1.5"
                                      >
                                        <span>Open Gift Link</span>
                                        <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
                                      </a>
                                    )}
                                  </div>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}

                        {assignment.wishlist.over_budget.length > 0 && (
                          <div>
                            <h3 className="text-base uppercase tracking-[0.1em] text-[#5c171a] mb-4">
                              Above Event Gift Budget ({assignment.wishlist.over_budget.length})
                            </h3>
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                              {assignment.wishlist.over_budget.map((item) => (
                                <div
                                  key={item.item_id || item.title}
                                  className="p-4 rounded-xl bg-white/70 backdrop-blur-sm border border-[#a4393c]/25 flex items-start gap-4"
                                >
                                  <PrivateWishlistImage
                                    title={item.title}
                                    imageUrl={item.image_url}
                                    token={token}
                                  />
                                  <div className="min-w-0 flex-1">
                                    <div className="flex items-center justify-between gap-2">
                                      <span className="text-xs font-semibold text-[#4c5b54] bg-[#edf2f6] px-2.5 py-0.5 rounded-full">
                                        Priority #{item.priority}
                                      </span>
                                      <span className="text-base font-semibold text-[#5c171a] tabular-nums">
                                        {formatMinorUnits(
                                          item.price_minor,
                                          assignment.budget.currency
                                        )}
                                      </span>
                                    </div>
                                    <p className="text-lg font-semibold text-[#18221d] mt-1.5 break-words">
                                      {item.title}
                                    </p>
                                    {item.link && (
                                      <a
                                        href={item.link}
                                        target="_blank"
                                        rel="noreferrer"
                                        className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#2e5a44] hover:underline mt-1.5"
                                      >
                                        <span>Open Gift Link</span>
                                        <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
                                      </a>
                                    )}
                                  </div>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    )}
                  </GlassCard>
                </>
              )}
            </div>
          )}

          {/* TAB 2: PRIVATE WISHLIST EDITOR */}
          {activeTab === 'wishlist' && (
            <div className="space-y-6">
              <GlassCard>
                <div className="flex flex-wrap items-start justify-between gap-4 mb-6 pb-5 border-b border-[#d5dfe4]/80">
                  <div>
                    <h2 className="text-3xl text-[#18221d]">Your Private Event Wishlist</h2>
                    <p className="text-sm text-[#5d6d66] mt-1.5 flex items-center gap-1.5">
                      <Lock className="w-3.5 h-3.5 text-[#2e5a44]" aria-hidden="true" />
                      <span>
                        Your wishlist is private. After the draw, only the person assigned to gift
                        you can view it.
                      </span>
                    </p>
                  </div>
                  <span className="px-4 py-1.5 rounded-full text-sm font-medium bg-white/75 backdrop-blur-xs text-[#4c5b54] border border-[#d5dfe4] tabular-nums">
                    Event budget:{' '}
                    <strong className="text-[#18221d]">
                      {formatMinorUnits(event.budget.amount_minor, event.budget.currency)}
                    </strong>
                  </span>
                </div>

                {event.my_participant_status !== 'withdrawn' && (
                  <form
                    onSubmit={handleAddWishlistItem}
                    className="p-5 sm:p-6 rounded-2xl md-tonal-surface space-y-5 mb-8"
                  >
                    <h3 className="text-xl text-[#18221d]">Add a Wishlist Item</h3>
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                      <div className="sm:col-span-2">
                        <label
                          htmlFor="wl-title"
                          className="block text-sm font-semibold text-[#18221d] mb-1.5"
                        >
                          Item title (if no image is uploaded, its first letter becomes the icon)
                        </label>
                        <input
                          id="wl-title"
                          type="text"
                          required
                          maxLength={200}
                          value={newTitle}
                          onChange={(e) => setNewTitle(e.target.value)}
                          placeholder="e.g. Artisanal Pour-Over Coffee Kettle"
                          className="md-input"
                        />
                      </div>
                      <div>
                        <label
                          htmlFor="wl-price"
                          className="block text-sm font-semibold text-[#18221d] mb-1.5"
                        >
                          Estimated price ({event.budget.currency})
                        </label>
                        <input
                          id="wl-price"
                          type="text"
                          inputMode="decimal"
                          required
                          value={newPriceMajor}
                          onChange={(e) => setNewPriceMajor(e.target.value)}
                          placeholder={minorUnitsToInputString(
                            Math.floor(event.budget.amount_minor / 2),
                            event.budget.currency
                          )}
                          className="md-input"
                        />
                      </div>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                      <div>
                        <label
                          htmlFor="wl-priority"
                          className="block text-sm font-semibold text-[#18221d] mb-1.5"
                        >
                          Priority rank (1 = top wish)
                        </label>
                        <input
                          id="wl-priority"
                          type="number"
                          min={1}
                          max={999}
                          value={newPriority}
                          onChange={(e) => setNewPriority(e.target.value)}
                          className="md-input"
                        />
                      </div>
                      <div className="sm:col-span-2">
                        <label
                          htmlFor="wl-link"
                          className="block text-sm font-semibold text-[#18221d] mb-1.5"
                        >
                          Reference link (Optional)
                        </label>
                        <input
                          id="wl-link"
                          type="url"
                          value={newLink}
                          onChange={(e) => setNewLink(e.target.value)}
                          placeholder="https://example.com/item"
                          className="md-input"
                        />
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-3.5 pt-2">
                      <div className="flex items-center gap-3">
                        <label className="md-btn-outlined">
                          <ImagePlus className="w-4 h-4 text-[#2e5a44]" aria-hidden="true" />
                          <span>
                            {uploadingImage
                              ? 'Uploading…'
                              : newImageRef
                                ? 'Change Uploaded Image'
                                : 'Upload Private Item Image'}
                          </span>
                          <input
                            type="file"
                            accept="image/png,image/jpeg,image/webp,image/gif"
                            onChange={handleImageUpload}
                            disabled={uploadingImage}
                            className="sr-only"
                          />
                        </label>
                        {newImageUrl && (
                          <div className="flex items-center gap-2 text-sm text-[#2e5a44] font-semibold">
                            <PrivateWishlistImage
                              title={newTitle || 'Preview'}
                              imageUrl={newImageUrl}
                              token={token}
                              className="w-10 h-10"
                            />
                            <span>Private image attached</span>
                          </div>
                        )}
                      </div>

                      <button
                        type="submit"
                        disabled={savingWishlist || uploadingImage}
                        className="md-btn-filled"
                      >
                        <Plus className="w-5 h-5" aria-hidden="true" />
                        <span>{savingWishlist ? 'Saving…' : 'Add to Wishlist'}</span>
                      </button>
                    </div>
                  </form>
                )}

                {/* Current Wishlist Items */}
                {wishlist.length === 0 ? (
                  <p className="text-base text-[#5d6d66] text-center py-10">
                    Your wishlist is currently empty. Add ideas above to help your future Secret
                    Santa.
                  </p>
                ) : (
                  <div className="space-y-3.5">
                    {wishlist
                      .slice()
                      .sort((a, b) => a.priority - b.priority)
                      .map((item) => (
                        <div
                          key={item.item_id || item.title}
                          className="p-4 sm:p-5 rounded-xl bg-white/70 backdrop-blur-sm border border-[#d5dfe4] flex items-center justify-between gap-4"
                        >
                          <div className="flex items-center gap-4 min-w-0">
                            <PrivateWishlistImage
                              title={item.title}
                              imageUrl={item.image_url}
                              token={token}
                            />
                            <div className="min-w-0">
                              <div className="flex flex-wrap items-center gap-2">
                                <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#dfece5] text-[#143324]">
                                  Priority #{item.priority}
                                </span>
                                <span className="text-base font-semibold text-[#18221d] tabular-nums">
                                  {formatMinorUnits(item.price_minor, event.budget.currency)}
                                </span>
                                {item.price_minor > event.budget.amount_minor && (
                                  <span className="text-sm font-medium text-[#5c171a]">
                                    (Above event budget)
                                  </span>
                                )}
                              </div>
                              <p className="text-lg font-semibold text-[#18221d] mt-1 truncate">
                                {item.title}
                              </p>
                              {item.link && (
                                <a
                                  href={item.link}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="inline-flex items-center gap-1 text-sm font-semibold text-[#2e5a44] hover:underline mt-0.5 max-w-full truncate"
                                >
                                  <span className="truncate">{item.link}</span>
                                  <ExternalLink className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                                </a>
                              )}
                            </div>
                          </div>

                          {event.my_participant_status !== 'withdrawn' && (
                            <button
                              type="button"
                              onClick={() =>
                                void persistWishlist(
                                  wishlist.filter((w) => w.item_id !== item.item_id)
                                )
                              }
                              aria-label={`Remove ${item.title}`}
                              className="w-11 h-11 rounded-full flex items-center justify-center text-[#5c171a] hover:bg-[#fae8e8] transition-colors cursor-pointer shrink-0"
                            >
                              <Trash2 className="w-5 h-5" aria-hidden="true" />
                            </button>
                          )}
                        </div>
                      ))}
                  </div>
                )}
              </GlassCard>
            </div>
          )}

          {/* TAB 3: DISPLAY-NAME ROSTER, OWN PROFILE & IMMEDIATE SELF-WITHDRAWAL */}
          {activeTab === 'roster' && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
              {/* Event Member Roster (Display names ONLY — Locked Decision D-021) */}
              <GlassCard>
                <div className="flex items-start justify-between gap-3 mb-6 pb-4 border-b border-[#d5dfe4]/80">
                  <div>
                    <h2 className="text-3xl text-[#18221d]">Event Member Roster</h2>
                    <p className="text-sm text-[#5d6d66] mt-1 leading-relaxed">
                      Visible only to joined members. Displays names only—never emails, wishlists,
                      or pairings.
                    </p>
                  </div>
                  <span className="px-3.5 py-1 rounded-full text-sm font-semibold bg-[#dfece5] text-[#143324] shrink-0 tabular-nums">
                    {roster.length} active
                  </span>
                </div>

                <ul className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {roster.map((member, idx) => (
                    <li
                      key={`${member.display_name}-${idx}`}
                      className="p-3.5 rounded-xl md-tonal-surface flex items-center gap-3"
                    >
                      <span className="w-10 h-10 rounded-full bg-[#dfece5] text-[#143324] font-heading text-lg flex items-center justify-center shrink-0">
                        {member.display_name.trim().charAt(0).toUpperCase() || '?'}
                      </span>
                      <span className="text-base font-semibold text-[#18221d] truncate">
                        {member.display_name}
                      </span>
                    </li>
                  ))}
                </ul>
              </GlassCard>

              {/* Own Profile & Immediate Self-Withdrawal */}
              <div className="space-y-6">
                {profile && (
                  <GlassCard>
                    <div className="mb-5 pb-4 border-b border-[#d5dfe4]/80">
                      <h2 className="text-3xl text-[#18221d]">My Event Profile</h2>
                      <p className="text-sm text-[#5d6d66] mt-1">
                        Account email:{' '}
                        <strong className="text-[#18221d]">{profile.email}</strong> (private)
                      </p>
                    </div>

                    {profile.location_locked && (
                      <div className="mb-5 p-4 rounded-xl md-tonal-surface text-sm text-[#2d4138] flex items-center gap-2.5">
                        <Lock className="w-4 h-4 shrink-0 text-[#2e5a44]" aria-hidden="true" />
                        <span>
                          City, country, and prior-year pairing constraints lock after draw
                          publication in V1.
                        </span>
                      </div>
                    )}

                    <form onSubmit={handleSaveProfile} className="space-y-4">
                      <div>
                        <label
                          htmlFor="prof-name"
                          className="block text-sm font-semibold text-[#18221d] mb-1.5"
                        >
                          Display name
                        </label>
                        <input
                          id="prof-name"
                          type="text"
                          required
                          disabled={profile.participant_status === 'withdrawn'}
                          value={profName}
                          onChange={(e) => setProfName(e.target.value)}
                          className="md-input"
                        />
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                        <div>
                          <label
                            htmlFor="prof-city"
                            className="block text-sm font-semibold text-[#18221d] mb-1.5"
                          >
                            City
                          </label>
                          <input
                            id="prof-city"
                            type="text"
                            required
                            disabled={
                              profile.location_locked ||
                              profile.participant_status === 'withdrawn'
                            }
                            value={profCity}
                            onChange={(e) => setProfCity(e.target.value)}
                            className="md-input"
                          />
                        </div>
                        <div>
                          <label
                            htmlFor="prof-country"
                            className="block text-sm font-semibold text-[#18221d] mb-1.5"
                          >
                            Country
                          </label>
                          <select
                            id="prof-country"
                            disabled={
                              profile.location_locked ||
                              profile.participant_status === 'withdrawn'
                            }
                            value={profCountry}
                            onChange={(e) => setProfCountry(e.target.value)}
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
                          htmlFor="prof-prev-email"
                          className="block text-sm font-semibold text-[#18221d] mb-1.5"
                        >
                          Email of the person you gave a gift to last year (Optional, private)
                        </label>
                        <input
                          id="prof-prev-email"
                          type="email"
                          disabled={
                            profile.location_locked ||
                            profile.participant_status === 'withdrawn'
                          }
                          value={profPrevEmail}
                          onChange={(e) => setProfPrevEmail(e.target.value)}
                          placeholder="None recorded"
                          className="md-input"
                        />
                      </div>

                      {profile.participant_status !== 'withdrawn' && (
                        <div className="pt-2">
                          <button
                            type="submit"
                            disabled={savingProfile}
                            className="md-btn-filled"
                          >
                            {savingProfile ? 'Saving…' : 'Save Profile Changes'}
                          </button>
                        </div>
                      )}
                    </form>
                  </GlassCard>
                )}

                {/* Locked Decision D-031: Immediate Self-Withdrawal */}
                {event.my_participant_status !== 'withdrawn' && (
                  <GlassCard className="border-[#a4393c]/25! bg-[#fae8e8]/55!">
                    <h3 className="text-2xl text-[#5c171a] flex items-center gap-2">
                      <UserMinus className="w-5 h-5 text-[#a4393c]" aria-hidden="true" />
                      <span>Withdraw from Event</span>
                    </h3>
                    <p className="text-sm text-[#4c5b54] mt-2 mb-5 leading-relaxed">
                      Only you can withdraw yourself. Clicking{' '}
                      <strong className="text-[#18221d]">Withdraw / Drop Out</strong> takes effect
                      immediately: it removes you from both giver and recipient pools and triggers
                      automatic minimal-disruption reassignment if the draw is already published.
                    </p>
                    <button
                      type="button"
                      disabled={withdrawing}
                      onClick={handleImmediateWithdraw}
                      className="md-btn-danger"
                    >
                      {withdrawing ? 'Withdrawing…' : 'Withdraw / Drop Out'}
                    </button>
                  </GlassCard>
                )}
              </div>
            </div>
          )}

          {/* TAB 4: ORGANIZER OPERATIONAL DASHBOARD (ZERO SECRET DATA) */}
          {activeTab === 'organizer' && event.is_organizer && (
            <div className="space-y-6">
              {/* Strict Privacy Guardrail Notice */}
              <div className="p-4 sm:p-5 rounded-2xl md-tonal-primary flex items-start gap-3 text-sm text-[#143324] leading-relaxed">
                <ShieldCheck className="w-5 h-5 text-[#2e5a44] shrink-0 mt-0.5" aria-hidden="true" />
                <span>
                  <strong>Organizer Privacy Boundary:</strong> You are also a participant in this
                  event. Operational controls show readiness and deterministic diagnostics only—the
                  assignment graph, private wishlists, and previous-year recipient emails are never
                  accessible.
                </span>
              </div>

              {/* Operational Readiness Metrics & Draw Execution */}
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <GlassCard className="lg:col-span-2 space-y-6">
                  <h2 className="text-3xl text-[#18221d]">Readiness &amp; Validated Draw</h2>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3.5 text-center">
                    <div className="p-4 rounded-xl md-tonal-primary">
                      <p className="font-heading text-4xl text-[#143324] tabular-nums">
                        {event.organizer_operations?.active_participant_count ?? 0}
                      </p>
                      <p className="text-sm text-[#2d4138] font-semibold mt-1">Active Members</p>
                    </div>
                    <div className="p-4 rounded-xl md-tonal-surface">
                      <p className="font-heading text-4xl text-[#18221d] tabular-nums">
                        {event.organizer_operations?.invitation_counts.active ?? 0}
                      </p>
                      <p className="text-sm text-[#5d6d66] font-medium mt-1">Active Invites</p>
                    </div>
                    <div className="p-4 rounded-xl md-tonal-surface">
                      <p className="font-heading text-4xl text-[#18221d] tabular-nums">
                        {event.organizer_operations?.withdrawn_participant_count ?? 0}
                      </p>
                      <p className="text-sm text-[#5d6d66] font-medium mt-1">Withdrawn</p>
                    </div>
                    <div className="p-4 rounded-xl md-tonal-surface flex flex-col justify-center">
                      <p
                        className={`text-base font-semibold ${
                          event.organizer_operations?.feasibility.feasible
                            ? 'text-[#2e5a44]'
                            : 'text-[#a4393c]'
                        }`}
                      >
                        {event.organizer_operations?.feasibility.feasible
                          ? 'Feasible'
                          : 'Not Yet Feasible'}
                      </p>
                      <p className="text-sm text-[#5d6d66] font-medium mt-1">3-Rule Precheck</p>
                    </div>
                  </div>

                  {/* Draw Button with Explicit Confirmation (DESIGN.md Section 5) */}
                  {(event.status === 'open' || event.status === 'recovery_needed') && (
                    <div className="pt-2">
                      {!confirmingDraw ? (
                        <button
                          type="button"
                          onClick={() => setConfirmingDraw(true)}
                          className="md-btn-filled"
                        >
                          <Sparkles className="w-5 h-5" aria-hidden="true" />
                          <span>
                            {event.status === 'recovery_needed'
                              ? 'Run Validated Recovery Redraw'
                              : 'Run Secret Santa Draw'}
                          </span>
                        </button>
                      ) : (
                        <div className="p-5 rounded-xl md-tonal-surface border-[#2e5a44]/30! space-y-4">
                          <p className="text-base text-[#18221d] leading-relaxed">
                            <strong className="font-semibold">Confirm draw publication:</strong>{' '}
                            All active invitation links will expire immediately,
                            participant city and country fields will lock, and each active
                            participant will privately receive only their own match.
                          </p>
                          <div className="flex flex-wrap items-center gap-3">
                            <button
                              type="button"
                              disabled={runningDraw}
                              onClick={handleExecuteDraw}
                              className="md-btn-filled"
                            >
                              {runningDraw
                                ? 'Validating & Publishing…'
                                : 'Confirm & Publish Draw'}
                            </button>
                            <button
                              type="button"
                              disabled={runningDraw}
                              onClick={() => setConfirmingDraw(false)}
                              className="md-btn-outlined"
                            >
                              Cancel
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </GlassCard>

                {/* Reusable Manual Invitation Link Generator (D-017 & D-028) */}
                <GlassCard className="space-y-4">
                  <h2 className="text-2xl text-[#18221d] flex items-center gap-2">
                    <Ticket className="w-5 h-5 text-[#2e5a44]" aria-hidden="true" />
                    <span>Invitation Links</span>
                  </h2>
                  <p className="text-sm text-[#5d6d66] leading-relaxed">
                    Generate a shareable link and send it to your group. Multiple participants can
                    join using the same link until the draw runs, when all active links expire
                    immediately.
                  </p>

                  {event.status === 'open' || event.status === 'recovery_needed' ? (
                    <button
                      type="button"
                      onClick={handleGenerateInvite}
                      className="md-btn-tonal w-full"
                    >
                      + Generate Invite Link
                    </button>
                  ) : (
                    <p className="text-sm font-medium text-[#5d6d66] p-3.5 rounded-xl md-tonal-surface">
                      Invitations are closed while the event status is &ldquo;{event.status}
                      &rdquo;.
                    </p>
                  )}

                  {latestCreatedInvite && (
                    <div className="p-4 rounded-xl bg-white/75 backdrop-blur-sm border border-[#2e5a44]/25 space-y-3">
                      <p className="text-xs font-semibold text-[#2e5a44] uppercase tracking-wider">
                        Share this invite link (valid until the draw runs; token shown once):
                      </p>
                      <input
                        type="text"
                        readOnly
                        aria-label="Generated invitation link"
                        value={fullInviteUrl}
                        className="md-input min-h-[42px]! py-2! px-3! text-sm! font-mono!"
                      />
                      <button
                        type="button"
                        onClick={() => void handleCopyInvite(fullInviteUrl)}
                        className="md-btn-filled min-h-[44px]! px-5! py-2! text-sm!"
                      >
                        {copiedInvite ? (
                          <>
                            <Check className="w-4 h-4" aria-hidden="true" />
                            <span>Copied!</span>
                          </>
                        ) : (
                          <>
                            <Copy className="w-4 h-4" aria-hidden="true" />
                            <span>Copy Link</span>
                          </>
                        )}
                      </button>
                    </div>
                  )}
                </GlassCard>
              </div>

              {/* Deterministic Infeasibility Diagnostics & Human Resolution Actions (D-036) */}
              {activeDiagnostics && (
                <GlassCard className="border-[#a4393c]/30!">
                  <div className="flex items-start gap-3.5 mb-5">
                    <ShieldAlert className="w-6 h-6 text-[#a4393c] shrink-0 mt-0.5" />
                    <div>
                      <h2 className="text-2xl text-[#5c171a]">
                        Deterministic Feasibility Diagnostics
                      </h2>
                      <p className="text-base text-[#18221d] mt-1 leading-relaxed">
                        {activeDiagnostics.summary}
                      </p>
                      <p className="text-sm text-[#5d6d66] mt-1.5">
                        {activeDiagnostics.prohibited_resolution_note}
                      </p>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3.5 mb-6 text-sm">
                    <div className="p-3.5 rounded-xl md-tonal-surface">
                      <span className="text-[#5d6d66]">Active / Min Required</span>
                      <p className="text-lg font-semibold text-[#18221d] mt-1 tabular-nums">
                        {activeDiagnostics.active_participant_count} /{' '}
                        {activeDiagnostics.minimum_required_participants}
                      </p>
                    </div>
                    <div className="p-3.5 rounded-xl md-tonal-surface">
                      <span className="text-[#5d6d66]">Distinct Cities</span>
                      <p className="text-lg font-semibold text-[#18221d] mt-1 tabular-nums">
                        {activeDiagnostics.distinct_location_count}
                      </p>
                    </div>
                    <div className="p-3.5 rounded-xl md-tonal-surface">
                      <span className="text-[#5d6d66]">Largest City Share</span>
                      <p className="text-lg font-semibold text-[#18221d] mt-1 tabular-nums">
                        {activeDiagnostics.largest_location_group_size} (max{' '}
                        {activeDiagnostics.max_allowed_per_location})
                      </p>
                    </div>
                    <div className="p-3.5 rounded-xl md-tonal-surface">
                      <span className="text-[#5d6d66]">Zero-Candidate Members</span>
                      <p className="text-lg font-semibold text-[#18221d] mt-1 tabular-nums">
                        {activeDiagnostics.zero_eligible_recipient_count} out /{' '}
                        {activeDiagnostics.zero_eligible_giver_count} in
                      </p>
                    </div>
                  </div>

                  <h3 className="text-lg text-[#18221d] mb-3">
                    Approved Human Operational Actions
                  </h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="p-5 rounded-xl bg-white/70 backdrop-blur-sm border border-[#d5dfe4] flex flex-col justify-between gap-4">
                      <div>
                        <p className="text-base font-semibold text-[#18221d]">
                          1. Add a participant
                        </p>
                        <p className="text-sm text-[#5d6d66] mt-1 leading-relaxed">
                          Share an active invitation link (or generate a new one) for someone in
                          another city or country, then run the draw once they join.
                        </p>
                      </div>
                      {(event.status === 'open' || event.status === 'recovery_needed') && (
                        <button
                          type="button"
                          onClick={handleGenerateInvite}
                          className="md-btn-filled self-start min-h-[44px]! px-5! py-2! text-sm!"
                        >
                          Generate Invite Link
                        </button>
                      )}
                    </div>

                    <div className="p-5 rounded-xl bg-white/70 backdrop-blur-sm border border-[#d5dfe4] flex flex-col justify-between gap-4">
                      <div>
                        <p className="text-base font-semibold text-[#18221d]">2. Postpone event</p>
                        <p className="text-sm text-[#5d6d66] mt-1 leading-relaxed">
                          Extend the registration close date while coordinating additional
                          participants.
                        </p>
                      </div>
                      <div className="flex flex-wrap items-center gap-2.5">
                        <input
                          type="datetime-local"
                          aria-label="New registration close date"
                          value={postponeDateLocal}
                          onChange={(e) => setPostponeDateLocal(e.target.value)}
                          className="md-input w-auto! min-h-[44px]! py-1.5! px-3! text-sm!"
                        />
                        <button
                          type="button"
                          onClick={() => void handleResolutionAction('postpone')}
                          className="md-btn-tonal min-h-[44px]! px-5! py-2! text-sm!"
                        >
                          Postpone
                        </button>
                        {event.status === 'postponed' && (
                          <button
                            type="button"
                            onClick={() => void handleResolutionAction('reopen')}
                            className="md-btn-filled min-h-[44px]! px-5! py-2! text-sm!"
                          >
                            Reopen
                          </button>
                        )}
                      </div>
                    </div>

                    <div className="p-5 rounded-xl bg-white/70 backdrop-blur-sm border border-[#a4393c]/25 flex flex-col justify-between gap-4">
                      <div>
                        <p className="text-base font-semibold text-[#5c171a]">3. Cancel event</p>
                        <p className="text-sm text-[#5d6d66] mt-1 leading-relaxed">
                          Cancel this exchange cleanly rather than publishing a partial or invalid
                          matching.
                        </p>
                      </div>
                      {event.status !== 'cancelled' && (
                        <button
                          type="button"
                          onClick={() => void handleResolutionAction('cancel')}
                          className="md-btn-danger self-start min-h-[44px]! px-5! py-2! text-sm!"
                        >
                          Cancel Event
                        </button>
                      )}
                    </div>

                    <div className="p-5 rounded-xl md-tonal-surface opacity-85">
                      <p className="text-base font-semibold text-[#4c5b54]">
                        4. Propose formal rule waiver (Disabled in V1)
                      </p>
                      <p className="text-sm text-[#5d6d66] mt-1 leading-relaxed">
                        Rules are never waived automatically. Formal waiver support remains disabled
                        until participant consent &amp; approval mechanics are finalized (OQ-025).
                      </p>
                    </div>
                  </div>
                </GlassCard>
              )}

              {/* Safe Dropout Recovery History & Invitation Status */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <GlassCard>
                  <h3 className="text-2xl text-[#18221d] mb-1">Safe Dropout Recovery Log</h3>
                  <p className="text-sm text-[#5d6d66] mb-5">
                    Shows repair tier and count of changed assignments—never affected identities or
                    pairings.
                  </p>
                  {!recoveryStatus?.recovery_cases?.length ? (
                    <p className="text-sm text-[#5d6d66]">
                      No post-draw withdrawals have occurred in this event.
                    </p>
                  ) : (
                    <div className="space-y-3">
                      {recoveryStatus.recovery_cases.map((rc) => (
                        <div
                          key={rc.recovery_case_id}
                          className="p-4 rounded-xl md-tonal-surface text-sm space-y-1.5"
                        >
                          <div className="flex items-center justify-between font-semibold">
                            <span className="text-[#18221d]">
                              Version v{rc.source_assignment_version} →{' '}
                              {rc.target_assignment_version
                                ? `v${rc.target_assignment_version}`
                                : 'Paused'}
                            </span>
                            <span
                              className={
                                rc.status === 'succeeded' ? 'text-[#2e5a44]' : 'text-[#5c171a]'
                              }
                            >
                              {rc.status.toUpperCase()}
                            </span>
                          </div>
                          {typeof rc.diagnostic_summary.strategy === 'string' && (
                            <p className="text-[#4c5b54]">
                              Strategy: <strong>{rc.diagnostic_summary.strategy}</strong> · Changed
                              edges:{' '}
                              <strong>
                                {String(rc.diagnostic_summary.affected_giver_count ?? 0)}
                              </strong>{' '}
                              · Untouched givers:{' '}
                              <strong>
                                {String(rc.diagnostic_summary.untouched_giver_count ?? 0)}
                              </strong>
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </GlassCard>

                <GlassCard>
                  <h3 className="text-2xl text-[#18221d] mb-1">Invitation Link Statuses</h3>
                  <p className="text-sm text-[#5d6d66] mb-5">
                    Raw secret tokens are never stored in the database (SHA-256 hashes only).
                  </p>
                  {invitations.length === 0 ? (
                    <p className="text-sm text-[#5d6d66]">No invitation links generated yet.</p>
                  ) : (
                    <div className="space-y-2.5 max-h-64 overflow-y-auto pr-1">
                      {invitations.map((inv) => (
                        <div
                          key={inv.invitation_id}
                          className="p-3.5 rounded-xl md-tonal-surface flex items-center justify-between text-sm"
                        >
                          <span className="font-mono text-[#4c5b54]">
                            #{inv.invitation_id.slice(0, 8)}
                          </span>
                          <span className="text-[#5d6d66] tabular-nums">
                            {new Date(inv.created_at).toLocaleDateString()}
                          </span>
                          <span
                            className={`px-3 py-0.5 rounded-full text-xs font-semibold ${
                              inv.status === 'active'
                                ? 'bg-[#dfece5] text-[#143324]'
                                : inv.status === 'used'
                                  ? 'bg-[#edf2f6] text-[#2d4138]'
                                  : 'bg-[#fae8e8] text-[#5c171a]'
                            }`}
                          >
                            {inv.status}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </GlassCard>
              </div>
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
