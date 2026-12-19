import { GlassCard } from './BrandShell';

export function SessionSkeleton() {
  return (
    <div
      role="status"
      aria-label="Verifying session"
      className="max-w-lg mx-auto py-8"
    >
      <GlassCard elevated className="space-y-5">
        <div className="flex items-center gap-3">
          <div className="md-skeleton w-10 h-10 rounded-full shrink-0" />
          <div className="space-y-2 flex-1">
            <div className="md-skeleton h-5 w-44" />
            <div className="md-skeleton h-3.5 w-64" />
          </div>
        </div>
        <div className="md-skeleton h-12 w-full rounded-xl" />
        <div className="md-skeleton h-12 w-3/4 rounded-full" />
      </GlassCard>
    </div>
  );
}

export function DashboardEventsSkeleton() {
  return (
    <div
      role="status"
      aria-label="Loading your events"
      className="grid grid-cols-1 md:grid-cols-2 gap-6"
    >
      {[0, 1].map((idx) => (
        <GlassCard key={idx} className="space-y-5 p-6! sm:p-7!">
          <div className="flex items-center justify-between gap-3">
            <div className="md-skeleton h-7 w-36 rounded-full" />
            <div className="md-skeleton h-7 w-24 rounded-full" />
          </div>
          <div className="md-skeleton h-8 w-3/4" />
          <div className="rounded-xl md-tonal-surface px-4 py-4 flex items-center gap-3.5">
            <div className="md-skeleton w-11 h-11 rounded-xl shrink-0" />
            <div className="space-y-2 flex-1">
              <div className="md-skeleton h-7 w-40" />
              <div className="md-skeleton h-3.5 w-32" />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-4 pt-3 border-t border-[#e4ebf0]/80">
            <div className="space-y-2">
              <div className="md-skeleton h-3.5 w-24" />
              <div className="md-skeleton h-5 w-28" />
            </div>
            <div className="space-y-2">
              <div className="md-skeleton h-3.5 w-20" />
              <div className="md-skeleton h-5 w-32" />
            </div>
          </div>
          <div className="flex items-center justify-between pt-4 border-t border-[#e4ebf0]">
            <div className="md-skeleton h-4 w-36" />
            <div className="md-skeleton h-11 w-32 rounded-full" />
          </div>
        </GlassCard>
      ))}
    </div>
  );
}

export function EventWorkspaceSkeleton() {
  return (
    <div
      role="status"
      aria-label="Loading event workspace"
      className="space-y-7"
    >
      <div className="md-skeleton h-5 w-36" />

      {/* Header Skeleton */}
      <GlassCard elevated className="pb-0!">
        <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-6">
          <div className="space-y-4 flex-1">
            <div className="flex gap-2">
              <div className="md-skeleton h-7 w-36 rounded-full" />
              <div className="md-skeleton h-7 w-24 rounded-full" />
            </div>
            <div className="md-skeleton h-10 w-2/3" />
            <div className="flex flex-wrap gap-5 pt-1">
              <div className="md-skeleton h-4 w-44" />
              <div className="md-skeleton h-4 w-40" />
            </div>
          </div>

          <div className="rounded-2xl md-tonal-surface px-5 py-4 min-w-[220px] space-y-3">
            <div className="md-skeleton h-3.5 w-28" />
            <div className="md-skeleton h-9 w-36" />
            <div className="md-skeleton h-3.5 w-24" />
          </div>
        </div>

        <div className="mt-7 -mx-6 sm:-mx-8 px-6 sm:px-8 py-3.5 border-t border-[#e4ebf0] flex gap-4">
          <div className="md-skeleton h-6 w-32" />
          <div className="md-skeleton h-6 w-36" />
          <div className="md-skeleton h-6 w-36" />
        </div>
      </GlassCard>

      {/* Main Content Card Skeleton */}
      <GlassCard className="space-y-5">
        <div className="md-skeleton h-8 w-56" />
        <div className="md-skeleton h-4 w-80" />
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
          <div className="md-skeleton h-28 rounded-xl" />
          <div className="md-skeleton h-28 rounded-xl" />
        </div>
      </GlassCard>
    </div>
  );
}

export function InvitationPreviewSkeleton() {
  return (
    <div
      role="status"
      aria-label="Verifying invitation link"
      className="space-y-6"
    >
      <GlassCard className="space-y-4">
        <div className="md-skeleton h-7 w-44 rounded-full" />
        <div className="md-skeleton h-9 w-2/3" />
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-4 border-t border-[#e4ebf0]">
          <div className="space-y-2">
            <div className="md-skeleton h-3.5 w-28" />
            <div className="md-skeleton h-5 w-44" />
          </div>
          <div className="space-y-2">
            <div className="md-skeleton h-3.5 w-28" />
            <div className="md-skeleton h-5 w-36" />
          </div>
        </div>
      </GlassCard>

      <GlassCard elevated className="space-y-5">
        <div className="md-skeleton h-7 w-60" />
        <div className="md-skeleton h-12 w-full rounded-xl" />
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="md-skeleton h-12 rounded-xl" />
          <div className="md-skeleton h-12 rounded-xl" />
        </div>
        <div className="md-skeleton h-13 w-full rounded-full" />
      </GlassCard>
    </div>
  );
}
