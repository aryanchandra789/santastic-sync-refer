export interface UserProfile {
  user_id: string;
  email: string;
  display_name: string;
  created_at: string;
}

export interface AuthSession {
  access_token: string;
  cognito_access_token?: string;
  refresh_token?: string;
  remember_me?: boolean;
  session_expires_at?: number;
  user: UserProfile;
}

export interface AuthConfigResponse {
  auth_mode: 'local' | 'cognito';
  cognito: {
    region: string;
    user_pool_id: string;
    app_client_id: string;
  } | null;
}

export interface EventBudget {
  amount_minor: number;
  currency: string;
}

export type EventStatus =
  | 'open'
  | 'drawn'
  | 'recovery_needed'
  | 'postponed'
  | 'cancelled';

export interface EventSummary {
  event_id: string;
  name: string;
  budget: EventBudget;
  registration_close_at: string;
  status: EventStatus;
  current_assignment_version: number;
  is_organizer: boolean;
  my_participant_status: 'invited' | 'joined' | 'confirmed' | 'withdrawn';
  active_participant_count: number;
  unread_notification_count: number;
  created_at: string;
  updated_at: string;
}

export interface HumanResolutionOption {
  action: string;
  label: string;
  enabled: boolean;
  description: string;
}

export interface InfeasibilityDiagnostics {
  active_participant_count: number;
  minimum_required_participants: number;
  distinct_location_count: number;
  largest_location_group_size: number;
  max_allowed_per_location: number;
  zero_eligible_recipient_count: number;
  zero_eligible_giver_count: number;
  min_candidate_recipients: number;
  max_candidate_recipients: number;
  reason_codes: string[];
  summary: string;
  prohibited_resolution_note: string;
  approved_human_resolutions: HumanResolutionOption[];
}

export interface FeasibilityCheck {
  feasible: boolean;
  active_participant_count: number;
  diagnostics: InfeasibilityDiagnostics | null;
}

export interface RecoveryCaseSummary {
  recovery_case_id: string;
  event_id: string;
  source_assignment_version: number;
  target_assignment_version: number | null;
  status: string;
  created_at: string;
  resolved_at: string | null;
  diagnostic_summary: Record<string, unknown>;
}

export interface OrganizerOperations {
  active_participant_count: number;
  withdrawn_participant_count: number;
  invitation_counts: {
    active: number;
    used: number;
    expired: number;
  };
  draw_eligible: boolean;
  feasibility: FeasibilityCheck;
  latest_recovery_case: RecoveryCaseSummary | null;
}

export interface EventDetails extends EventSummary {
  active_participant_count: number;
  withdrawn_participant_count: number;
  organizer_operations?: OrganizerOperations;
}

export interface InvitationCreated {
  invitation_id: string;
  event_id: string;
  token: string;
  join_path: string;
  status: string;
  expires_at: string;
  created_at: string;
}

export interface InvitationRecord {
  invitation_id: string;
  event_id: string;
  created_at: string;
  expires_at: string;
  used_at: string | null;
  status: 'active' | 'used' | 'expired';
}

export interface InvitationPreview {
  event_id: string;
  event_name: string;
  budget: EventBudget;
  registration_close_at: string;
  status: string;
}

export interface RosterMember {
  display_name: string;
}

export interface OwnEventProfile {
  event_id: string;
  display_name: string;
  email: string;
  city: string;
  country_code: string;
  previous_year_recipient_email: string | null;
  participant_status: string;
  location_locked: boolean;
  joined_at: string;
  updated_at: string;
}

export interface WishlistItem {
  item_id?: string;
  title: string;
  price_minor: number;
  priority: number;
  link?: string | null;
  image_ref?: string | null;
  image_url?: string | null;
}

export interface WishlistResponse {
  event_id: string;
  currency: string;
  budget_amount_minor: number;
  items: WishlistItem[];
  updated_at: string | null;
}

export interface OwnAssignmentResponse {
  event_id: string;
  assignment_version: number;
  budget: EventBudget;
  recipient: {
    display_name: string;
    city?: string;
    country_code?: string;
  };
  wishlist: {
    items: WishlistItem[];
    within_budget: WishlistItem[];
    over_budget: WishlistItem[];
    updated_at: string | null;
  };
  updated_at: string;
}

export interface WithdrawResponse {
  event_id: string;
  participant_status: string;
  event_status?: EventStatus;
  recovery_status: 'succeeded' | 'infeasible' | 'not_required' | 'already_withdrawn';
  recovery_case_id?: string;
  assignment_version?: number;
}

export interface RecoveryStatusResponse {
  event_id: string;
  event_status: EventStatus;
  current_assignment_version: number;
  recovery_needed: boolean;
  current_feasibility?: FeasibilityCheck;
  recovery_cases?: RecoveryCaseSummary[];
}

export interface DashboardNotification {
  notification_id: string;
  event_id: string;
  recipient_user_id: string;
  type: 'assignment_available' | 'assignment_changed';
  message: string;
  created_at: string;
  read_at: string | null;
}
