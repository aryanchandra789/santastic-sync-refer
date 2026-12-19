# Logical Data Model (v3.1 — Aligned with Assignment Engine)

**Important:** This document defines logical entities, privacy boundaries, and engine contracts. DynamoDB will use a multi-table design; exact table names and secondary indexes can be finalized per environment.

## 1. Core Entities

### User

Represents a Cognito-authenticated account.

Suggested attributes:
- `user_id`: internal stable ID, linked to Cognito `sub`.
- `email`: normalized account email (`strip().lower()`).
- `display_name`.
- `created_at`.
- `account_status`.

Do not use email as the primary database key. Email can change; Cognito subject/internal ID is the stable account identity.

### Event

Represents one independent Secret Santa exchange.

Suggested attributes:
- `event_id`.
- `organizer_user_id`.
- `name`.
- `budget_amount` (integer minor units or `Decimal`; never binary float).
- `budget_currency_code` (ISO 4217, one currency per event).
- `registration_close_at` (required; the only event date in V1).
- `status`.
- `created_at`, `updated_at`.
- `current_assignment_version` (when drawn).

### EventParticipant

Represents a user's membership in an event.

Suggested attributes:
- `event_id`.
- `user_id`.
- `display_name_snapshot` if needed.
- `email_normalized` or a safe reference to account email.
- `city` (separate input).
- `country_code` (ISO 3166-1 alpha-2, separate input).
- `normalized_city_country_key` (backend-computed comparison key: `"{city_lower}|{country_lower}"`; engine example: `"new delhi|in"`).
- `previous_year_recipient_email_normalized` (optional; validated against the prior-year participant registry).
- `participant_status`: `invited` | `joined` | `confirmed` | `withdrawn`. Only `joined` and `confirmed` participants are eligible for the assignment engine.
- `joined_at`, `updated_at`.

**Privacy & Matching Rules:**
- The `previous_year_recipient_email_normalized` is private. Never expose it to the organizer or another participant.
- **Directed (One-Way) Previous-Year Exclusion:** If `A` was assigned to `B` last year (`A -> B`), `A -> B` is blocked this year, but `B -> A` is allowed.

The engine also exposes optional custom-exclusion parameters for solver testing and isolated future use. They are not a V1 domain entity and must not be populated by the V1 application. MVP assignment eligibility is limited to the three locked baseline rules.

### PriorYearParticipantEmail

A backend-only registry of normalized email addresses for people who participated in the previous year's exchange. Use it only to validate an optional `previous_year_recipient_email_normalized` input. Retain the registry for one year; do not expose it to organizers or participants.

### Wishlist

An event-scoped participant wishlist.

Suggested attributes:
- `event_id`.
- `owner_user_id`.
- `items`: list of entries, each containing:
  - `title` (text, required).
  - `price` (non-negative `Decimal` or integer minor units in the event's `budget_currency_code`; used by the engine to split items into `within_budget` and `over_budget`).
  - `priority` (positive integer rank, ascending — `1` is highest priority; defaults to `999` if omitted).
  - `link` (optional URL).
  - `image_ref` (optional reference to owner-uploaded image).
- `updated_at`.

If an item has no uploaded image, the UI uses the first letter of its title as the icon. Image references are private wishlist data and inherit the wishlist's access rules. V1 does not include a product catalog or purchase state.

### AssignmentVersion

An immutable snapshot of a published draw or dropout recovery result.

Suggested attributes:
- `event_id`.
- `version` (monotonically increasing integer).
- `status`: `candidate` | `published` | `superseded` | `failed`.
- `created_at`, `published_at`.
- `participant_count`.
- `algorithm_metadata` (safe metadata only: for initial draws, `strategy`, `participant_count`, and `has_two_cycles`; for recovery, `strategy`, source/remaining counts, affected/untouched counts, and `has_two_cycles`; never exposes pairings).
- `created_from_version` (set when created by a dropout recovery).

### Assignment

A directed edge within one assignment version.

Suggested attributes:
- `event_id`.
- `assignment_version`.
- `giver_user_id`.
- `recipient_user_id`.

Assignment records are highly sensitive. Only privileged backend services may read the full set. Participant API access must be scoped strictly to `giver_user_id == authenticated_user_id`.

### RecoveryCase

Tracks a post-draw withdrawal and its minimal-disruption resolution.

Suggested attributes:
- `recovery_case_id`.
- `event_id`.
- `withdrawn_user_id`.
- `source_assignment_version`.
- `target_assignment_version` (populated when `status == succeeded`).
- `status`: `pending` | `running` | `succeeded` | `infeasible` | `failed`.
- `created_at`, `resolved_at`.
- `diagnostic_summary`: safe operational summary (repair tier used, `affected_count`, `unaffected_touched_count`).

**Engine Integration Note:** The assignment engine's 3-tier dropout repair (`direct_splice` -> `two_edge_swap` -> `bfs_minimal_repair` with exact `O(V + E)` BFS fallback) guarantees either a valid minimal-disruption solution (`succeeded`) or a provable impossibility (`infeasible`), preventing indeterminate states. Do not store raw assignment graphs in ordinary logs or user-visible diagnostics.

### Invitation

Optional logical entity for event invitation links.

Suggested attributes:
- `invitation_id`.
- `event_id`.
- `token_hash` (SHA-256 hex digest of the raw CSPRNG token; never store the raw secret).
- `created_by`.
- `expires_at` (set to the event draw time).
- `used_at`.
- `status`: `active` | `used` | `expired`.

Each invitation is single-use and expires when the draw is performed.

### Notification

An in-app assignment status notice displayed in the participant dashboard.

Suggested attributes:
- `notification_id`.
- `event_id`.
- `recipient_user_id`.
- `type`: `assignment_available` | `assignment_changed`.
- `created_at`, `read_at`.
- `message`: minimal non-sensitive text. The engine does not return recipient details.

When a `RecoveryCase` succeeds, the backend creates an `assignment_changed` notification for each `giver_user_id` in the engine's `affected_givers` list. Do not put the assigned recipient's name or secret assignment details in the notification.

## 2. Relationships

- One `User` can belong to many `Events`.
- One `Event` has one organizer identity and many `EventParticipants`.
- A participant may own one event-specific `Wishlist` per event.
- A published `AssignmentVersion` contains one `Assignment` per active (`joined`/`confirmed`) participant.
- A `RecoveryCase` references the event, `source_assignment_version`, and (on success) `target_assignment_version`.
- An `Event` has one current published assignment version at a time.

## 3. Privacy Classification

| Data | Classification | Access |
|---|---|---|
| Event name, budget, currency | Event data | Event members; organizer administration |
| Participant roster | Event data | Current event members; display names only |
| Email | Personal data | Owner and necessary backend services |
| City and country (`normalized_city_country_key`) | Personal/profile data | Owner and assignment service; UI visibility TBD |
| Previous-year recipient email | Secret/private | Owner and assignment service only |
| Wishlist (items, prices, priorities, links, images) | Private | Owner and currently assigned Santa |
| Full assignment graph | Highly secret | Backend assignment/recovery services only |
| Participant's own assignment | Secret to that participant | That participant only |
| Recovery status & safe diagnostics | Operational data | Organizer and affected participants at appropriate granularity |

## 4. DynamoDB Physical Design

Selected direction: multi-table. Evaluate and enforce:
- Event-scoped partitioning.
- Query patterns for event membership and own assignment (no full-table `Scan`).
- **Two-phase atomic publication:** Write `AssignmentVersion` (`candidate`) and batch-write `Assignment` rows first, then atomically flip `AssignmentVersion` to `published` and update `Event.current_assignment_version` via `TransactWriteItems` (avoiding DynamoDB's 100-item transaction limit on large events).
- Strict IAM separation of the `Assignments` table from ordinary event tables.
- Backup/export and migration needs.

## 5. Money Representation

Do not use binary floating-point for budgets or wishlist item prices. Use integer minor units or a `Decimal` representation plus an explicit ISO 4217 currency code. Each event uses a single currency; the currency may differ between events.

## 6. Retention and Deletion

Retain `previous_year_recipient_email_normalized`, `PriorYearParticipantEmail`, and `Assignment` data for one year for next-year reference (enforceable via DynamoDB TTL). Assignment data remains backend-only during retention. Retention and deletion periods for user profiles, event data, and wishlists remain open; define them before production use.