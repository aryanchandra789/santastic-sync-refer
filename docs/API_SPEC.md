# API Specification --- Draft

**Status:** Proposed resource design. API Gateway HTTP API is selected.
Exact paths, payload fields, status codes, and auth configuration must
be confirmed during implementation.

## 1. General rules

-   JSON over HTTPS.
-   Cognito-authenticated endpoints require a valid access token.
-   Backend derives `user_id` from the verified token; never trust a
    client-supplied user ID for authorization.
-   Event membership and role are checked on every event-scoped request.
-   State-changing operations use idempotency/version controls where
    appropriate.
-   Never return the full assignment graph.
-   Error responses must not leak private participant data or
    assignments.

## 2. Proposed resources

  ---------------------------------------------------------------------------------------------------
  Method                  Path                                                Purpose
  ----------------------- --------------------------------------------------- -----------------------
  GET                     `/auth/config`                                      Discover active auth
                                                                              mode (`cognito`/`local`)

  POST                    `/auth/session`                                     Bind verified token as
                                                                              sole active user session

  POST                    `/auth/logout`                                      Revoke caller's active
                                                                              session server-side

  GET                     `/auth/me`                                          Verify caller's single
                                                                              active session

  POST                    `/events`                                           Create event

  GET                     `/events`                                           List events current
                                                                              user belongs to

  GET                     `/events/{event_id}`                                Read permitted event
                                                                              details

  PATCH                   `/events/{event_id}`                                Update permitted event
                                                                              settings

  POST                    `/events/{event_id}/invitations`                    Create a single-use
                                                                              participant link

  POST                    `/invitations/{token}/join`                         Join event using an
                                                                              unused link

  GET                     `/events/{event_id}/participants`                   Member roster for
                                                                              display names only

  PATCH                   `/events/{event_id}/me/profile`                     Update own event
                                                                              profile; location
                                                                              locked after draw

  GET                     `/events/{event_id}/me/profile`                     Read own event profile

  GET                     `/events/{event_id}/me/wishlist`                    Read own wishlist

  PUT                     `/events/{event_id}/me/wishlist`                    Create/update own
                                                                              wishlist

  POST                    `/events/{event_id}/draw`                           Organizer requests
                                                                              initial draw

  GET                     `/events/{event_id}/me/assignment`                  Read only caller's
                                                                              current assignment

  POST                    `/events/{event_id}/withdraw`                       Participant withdraws
                                                                              self immediately

  GET                     `/events/{event_id}/recovery-status`                Read safe recovery
                                                                              status

  GET                     `/events/{event_id}/me/notifications`                List caller's
                                                                              dashboard notices

  ---------------------------------------------------------------------------------------------------

This is a suggested route map, not a final contract. Do not implement
all routes without checking the MVP acceptance criteria and open
questions.

The participant roster is available only to a current member of that
event and returns display names only. Wishlist items may include a
private, owner-uploaded image reference; image upload transport and
storage details remain implementation choices.

Generate a distinct invitation token for each participant. A token can
be used once and expires when the draw is performed. The event creator
is enrolled as a participant when the event is created.

## 3. Example: create event

Request (illustrative):

``` json
{
  "name": "Christmas Across Cities",
  "budget": {
    "amount_minor": 150000,
    "currency": "INR"
  },
  "registration_close_at": "2026-12-17T10:00:00Z"
}
```

The example currency and amount are illustrative only. Each event uses
one currency; shipping is excluded from the gift budget. The
registration close date is the only V1 event date.

Response should return event ID, event status, and permitted settings.
It must not return assignment data.

## 4. Example: participant profile

Illustrative request:

``` json
{
  "display_name": "Participant",
  "city": "Hyderabad",
  "country_code": "IN",
  "previous_year_recipient_email": "previous-recipient@example.com"
}
```

The field means the person the participant gave a gift to last year. It
is optional and directional. If provided, verify it against the stored
list of prior-year participant emails, then normalize and protect it
before persistence/comparison. `country_code` is an ISO 3166-1 alpha-2
code.
The sample values are not real user data.

## 5. Example: own assignment response

Illustrative response:

``` json
{
  "event_id": "event-id",
  "assignment_version": 2,
  "recipient": {
    "display_name": "Recipient"
  },
  "wishlist": {
    "items": []
  },
  "updated_at": "2026-12-17T10:00:00Z"
}
```

Only the authenticated participant's recipient is returned. Do not
return `giver_user_id` for other people, other assignments, the
assignment graph, or the participant's Santa.

## 6. Draw endpoint behavior

`POST /events/{event_id}/draw`: - Organizer-only event action. -
Requires event to be in a drawable state. - Uses a consistent
participant snapshot. - Returns a status and assignment version, not the
full mapping. - If infeasible, returns a safe error code and
recovery-case reference. - Must not partially publish assignments.

## 7. Recovery endpoint behavior

Withdrawal and recovery should be modeled as an explicit state
transition. A withdrawal must not trigger two concurrent recovery
commits. Use event version / assignment version checks.

The response to the organizer contains only recovery status and safe
diagnostics. Affected participants retrieve their own current assignment
through the own-assignment endpoint.

## 8. Error model

Proposed stable error codes: - `UNAUTHENTICATED` - `FORBIDDEN` -
`EVENT_NOT_FOUND` - `EVENT_NOT_OPEN` - `ALREADY_JOINED` -
`INVALID_PARTICIPANT_DATA` - `DRAW_NOT_FEASIBLE` -
`ASSIGNMENT_VERSION_CONFLICT` -
`RECOVERY_NOT_FEASIBLE` - `RECOVERY_IN_PROGRESS` -
`INVITATION_INVALID` - `INVITATION_EXPIRED` - `INTERNAL_ERROR`

Do not include private emails, wishlists, assignment edges, or internal
stack traces in client-facing error messages.

## 9. API decisions still open

-   Exact endpoint naming and request schemas.
-   Whether invitation join is public-before-auth or requires
    authentication first.
-   Notification read/acknowledge behavior and exact response schema.
-   Error status-code mapping.
-   Pagination and event-size limits.
