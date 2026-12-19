import type { ReactNode } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  Gift,
  LayoutDashboard,
  LogOut,
  PlusCircle,
  Sparkles,
  Ticket,
  XCircle,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import type { EventStatus } from '../types';

export function BrandMark({ className = 'w-10 h-10' }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 44 44"
      fill="none"
      aria-hidden="true"
      className={className}
    >
      <rect width="44" height="44" rx="13" fill="#2E5A44" />
      {/* Subtle synchronization link loops */}
      <path
        d="M14.5 24.5C12 22 12 17.8 14.5 15.3L17.2 12.6C19.7 10.1 23.9 10.1 26.4 12.6"
        stroke="#FAFBFD"
        strokeWidth="2.3"
        strokeLinecap="round"
      />
      <path
        d="M29.5 19.5C32 22 32 26.2 29.5 28.7L26.8 31.4C24.3 33.9 20.1 33.9 17.6 31.4"
        stroke="#A7C4B5"
        strokeWidth="2.3"
        strokeLinecap="round"
      />
      {/* Paired winter holly leaves & subtle cranberry center */}
      <path
        d="M22 22C18.5 18.8 14.5 19.8 14.8 23.4C18.4 23.7 19.4 21.8 22 22Z"
        fill="#A7C4B5"
      />
      <path
        d="M22 22C25.5 25.2 29.5 24.2 29.2 20.6C25.6 20.3 24.6 22.2 22 22Z"
        fill="#7EA391"
      />
      <circle cx="22" cy="22" r="3.2" fill="#A4393C" stroke="#FAFBFD" strokeWidth="1.2" />
    </svg>
  );
}

export function GlassCard({
  children,
  className = '',
  as: Tag = 'section',
  elevated = false,
}: {
  children: ReactNode;
  className?: string;
  as?: 'section' | 'div' | 'article';
  elevated?: boolean;
}) {
  return (
    <Tag
      className={`${elevated ? 'md-card-elevated' : 'md-card'} rounded-2xl p-6 sm:p-8 ${className}`}
    >
      {children}
    </Tag>
  );
}

export function EventStatusBadge({ status }: { status: EventStatus }) {
  const configs: Record<
    EventStatus,
    { label: string; bg: string; icon: ReactNode }
  > = {
    open: {
      label: 'Registration Open',
      bg: 'bg-[#dfece5]/85 text-[#143324] border-[#2e5a44]/20',
      icon: <CalendarClock className="w-3.5 h-3.5" aria-hidden="true" />,
    },
    drawn: {
      label: 'Draw Released',
      bg: 'bg-[#e6eee9]/90 text-[#143324] border-[#2e5a44]/25',
      icon: <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />,
    },
    recovery_needed: {
      label: 'Recovery Needed',
      bg: 'bg-[#fae8e8]/90 text-[#5c171a] border-[#a4393c]/25',
      icon: <AlertTriangle className="w-3.5 h-3.5" aria-hidden="true" />,
    },
    postponed: {
      label: 'Postponed',
      bg: 'bg-[#f4efe3]/90 text-[#4c3b1a] border-[#9e8247]/25',
      icon: <CalendarClock className="w-3.5 h-3.5" aria-hidden="true" />,
    },
    cancelled: {
      label: 'Cancelled',
      bg: 'bg-[#f5ebeb]/90 text-[#5c171a] border-[#a4393c]/20',
      icon: <XCircle className="w-3.5 h-3.5" aria-hidden="true" />,
    },
  };
  const cfg = configs[status] || configs.open;
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-3.5 py-1 rounded-full text-sm font-medium tracking-wide border backdrop-blur-xs ${cfg.bg}`}
    >
      {cfg.icon}
      <span>{cfg.label}</span>
    </span>
  );
}

export function ParticipantStatusBadge({ status }: { status: string }) {
  if (status === 'withdrawn') {
    return (
      <span className="inline-flex items-center gap-1.5 px-3.5 py-1 rounded-full text-sm font-medium tracking-wide bg-[#fae8e8]/90 text-[#5c171a] border border-[#a4393c]/25 backdrop-blur-xs">
        <XCircle className="w-3.5 h-3.5" aria-hidden="true" />
        <span>Withdrawn</span>
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 px-3.5 py-1 rounded-full text-sm font-medium tracking-wide bg-[#edf2f6]/85 text-[#2d4138] border border-[#d5dfe4] backdrop-blur-xs">
      <CheckCircle2 className="w-3.5 h-3.5 text-[#2e5a44]" aria-hidden="true" />
      <span>Active</span>
    </span>
  );
}

export function AppShell({
  children,
  simplified = false,
  backdrop,
  transparentChrome = false,
}: {
  children: ReactNode;
  simplified?: boolean;
  backdrop?: ReactNode;
  transparentChrome?: boolean;
}) {
  const { session, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const navItems = [
    { to: '/', label: 'Dashboard', icon: <LayoutDashboard className="w-4 h-4" /> },
    { to: '/events/new', label: 'Create Event', icon: <PlusCircle className="w-4 h-4" /> },
    { to: '/join', label: 'Join via Link', icon: <Ticket className="w-4 h-4" /> },
  ];

  async function handleSignOut() {
    await logout();
    navigate('/login', { replace: true });
  }

  return (
    <div className="relative min-h-screen flex flex-col">
      {backdrop}

      {/* Frosted glassmorphic Top App Bar */}
      <header
        className={`sticky top-0 z-30 border-b backdrop-blur-xl transition-colors ${
          transparentChrome
            ? 'border-white/75 bg-white/58 shadow-[0_1px_0_rgba(213,223,228,0.45)]'
            : 'border-white/80 bg-white/68 shadow-[0_1px_0_rgba(213,223,228,0.65)]'
        }`}
      >
        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-3.5 flex flex-wrap items-center justify-between gap-4">
          {/* Logo icon + wordmark ONLY (no subtitle statements underneath) */}
          <Link
            to={session ? '/' : '/login'}
            className="inline-flex items-center gap-3 group rounded-xl py-0.5"
          >
            <BrandMark className="w-10 h-10 shrink-0 transition-transform duration-200 group-hover:scale-[1.04]" />
            <span className="font-wordmark text-[1.75rem] sm:text-[2rem] tracking-wide text-[#18221d] leading-none">
              Santastic Sync
            </span>
          </Link>

          {!simplified && session && (
            <nav aria-label="Main navigation" className="flex items-center gap-2">
              {navItems.map((item) => {
                const active = location.pathname === item.to;
                return (
                  <Link
                    key={item.to}
                    to={item.to}
                    className={`inline-flex items-center gap-2 min-h-[44px] px-5 py-2.5 rounded-full text-base font-medium transition-all duration-150 ${
                      active
                        ? 'bg-[#dfece5]/90 text-[#143324] shadow-xs'
                        : 'text-[#4c5b54] hover:bg-white/75 hover:text-[#18221d]'
                    }`}
                  >
                    {item.icon}
                    <span className="hidden sm:inline">{item.label}</span>
                  </Link>
                );
              })}
            </nav>
          )}

          {session ? (
            <div className="flex items-center gap-3">
              <div className="hidden md:flex items-center gap-2 px-4 py-2 rounded-full bg-white/70 backdrop-blur-md border border-[#d5dfe4]/90 text-sm">
                <Gift className="w-4 h-4 text-[#2e5a44]" aria-hidden="true" />
                <span className="font-semibold text-[#18221d]">
                  {session.user.display_name}
                </span>
                <span className="text-[#5d6d66]">({session.user.email})</span>
              </div>

              <button
                type="button"
                onClick={() => void handleSignOut()}
                className="md-btn-danger-tonal min-h-[44px]! px-5! py-2! text-sm!"
              >
                <LogOut className="w-4 h-4" aria-hidden="true" />
                <span>Sign out</span>
              </button>
            </div>
          ) : (
            !simplified && (
              <Link
                to="/login"
                className="md-btn-filled min-h-[46px]! px-6! py-2.5! text-base!"
              >
                Sign in
              </Link>
            )
          )}
        </div>
      </header>

      <main className="relative z-10 flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-10">
        <div key={location.pathname} className="page-transition">
          {children}
        </div>
      </main>

      <footer
        className={`relative z-10 py-6 px-4 sm:px-6 text-sm text-[#5d6d66] ${
          transparentChrome
            ? 'border-t border-white/60 bg-white/35 backdrop-blur-md'
            : 'border-t border-[#d5dfe4]/70 bg-white/50 backdrop-blur-md'
        }`}
      >
        <div className="max-w-6xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-2.5">
          <p className="text-center sm:text-left">
            <strong className="font-semibold text-[#18221d]">Santastic Sync</strong>
            <span> · &copy; {new Date().getFullYear()} Confidential Secret Santa Exchanges.</span>
          </p>
          <p className="text-center sm:text-right">
            Built for friends, families &amp; global teams · Private matches &amp; wishlists
          </p>
        </div>
      </footer>
    </div>
  );
}
