# UX and Design Direction

## 1. Product identity

Use the product name **Santastic Sync** in project materials
unless the product owner chooses a new brand name.

The product should feel: - Trustworthy and private. - Simple enough for
a non-technical participant. - Festive without making the interface
visually noisy. - Clear about event status and next actions. - Calm and
explicit when an assignment cannot be made.

## 2. Visual system

### Color palette (Material Design 3 Snowy-White & Subtle Winter Pine)

Use the updated Material Design 3 tonal palette consistently across every screen, anchored by a snowy-white background, subtle muted element colors, and WCAG AA/AAA text contrast:

| Role | Color | Hex | Primary use |
| --- | --- | --- | --- |
| Surface / Canvas | Snowy white | `#fafbfd` | App canvas and clean airy negative space |
| Surface lowest | Pure snow | `#ffffff` | Elevated cards, outlined text fields |
| Surface low / container | Frost mist | `#f4f7fa` / `#edf2f6` | Secondary tonal panels, roster chips, inactive containers |
| Outline variant | Winter mist border | `#d5dfe4` | Subtle 1px card strokes and hairline section dividers |
| Primary | English pine | `#2e5a44` | Primary calls to action, active tab indicators, focus rings |
| Primary container | Misty sage | `#dfece5` | Active navigation pills, tonal buttons, member-count focal blocks |
| Secondary | Winter eucalyptus | `#4c6258` | Subtle supporting icons and neutral accents |
| Error / Destructive | Muted cranberry | `#a4393c` | Destructive actions, urgent states, restrained festive accents |
| Error container | Blush snow | `#fae8e8` | Subtle alert surfaces paired with `#5c171a` high-contrast text |
| On-surface ink | Charcoal pine | `#18221d` | Primary headings and body copy |
| On-surface variant | Slate ink | `#4c5b54` / `#5d6d66` | Supporting metadata, helper copy, captions |

Use dark charcoal-pine ink (`#18221d`) on light/tonal surfaces and pure white text on filled primary (`#2e5a44`) or destructive (`#a4393c`) surfaces. Cranberry is not a success color. Do not use color alone to communicate status; pair color with clear labels and icons.

### Typography (Classic English Serif System)

-   Use **Bellefair** (with `"EB Garamond", "Baskerville", Georgia, serif` fallback, weight `400` without faux-bolding) for the **Santastic Sync** wordmark, page/section headings, focal member-count numerals, and assignment reveal recipient names.
-   Use **EB Garamond** (with `"Baskerville", Georgia, "Times New Roman", serif` fallback) for body copy, form inputs, navigation, buttons, and status labels.
-   Apply tabular numerals (`tabular-nums`) to member counts, dates, and currency amounts.

### Brand system

-   The wordmark is **Santastic Sync**. Keep the spelling and casing consistent.
-   In the top header, display only the brand mark icon and the wordmark text—do not add subtitle statements underneath the logo text.
-   Use a simple, original mark combining a paired holly detail with a subtle link/synchronization cue in English pine, soft sage, snowy white, and muted cranberry.
-   Keep the overall expression calm, timeless, and subtle; avoid saturated colors or visual clutter.

### Material Design 3 frosted glassmorphic surfaces, spacing, motion, and controls

-   Follow a 4dp/8dp spacing rhythm with generous card padding (`24px`–`32px`), clear section dividers, and large pill buttons (`52px` primary/tonal, `48px` outlined, `44px+` inline actions and tabs).
-   Apply consistent M3 border radii: `12px`–`14px` (`rounded-xl`) for inputs and nested panels, `16px` (`rounded-2xl`) for standard cards, `24px` (`rounded-3xl`) for the elevated auth card, and `full` (`rounded-full`) for Material pill buttons, chips, and segmented controls.
-   Use frosted snowy-white glassmorphic cards (`rgba(255, 255, 255, 0.74–0.78)` with `backdrop-filter: blur(16–20px)`, crisp inner white specular highlight, and subtle hairline borders) whenever cards or chrome sit over backgrounds or other elements, including the Sign In / Sign Up page.
-   Include glassmorphic shimmer loading skeletons (`SessionSkeleton`, `DashboardEventsSkeleton`, `EventWorkspaceSkeleton`, `InvitationPreviewSkeleton`) and subtle reduced-motion-safe page, tab, and backdrop transitions.
-   Use filled primary buttons for the single primary CTA per view, filled tonal buttons for secondary actions, outlined buttons for tertiary actions, and muted cranberry buttons for destructive actions.

### Seasonal backdrops (Auth & subtle post-sign-in contextual scenes)

-   **Sign In / Sign Up (`AuthWinterBackdrop`):** Render a custom SVG/CSS winter scene behind the frosted auth card featuring accumulated snowdrifts at the bottom, half-visible snow-dusted Christmas trees framing the left and right edges, and wrapped gifts settled into the snow beneath each tree.
-   **Post-sign-in pages (`ContextualWinterBackdrop`):** Render whisper-subtle, low-contrast contextual winter scenes tailored to the user's current page and state—never competing with content:
    -   *Dashboard:* Subtle winter skyline and faint northern-star cross-city arcs.
    -   *Create Event:* Delicate holly sprig and winter compass stationery accents.
    -   *Join Event:* Soft wax-sealed winter invitation envelope and pine silhouettes.
    -   *Event Workspace (pre-draw):* Graceful reindeer silhouettes in the snow with no gifts.
    -   *Event Workspace (Santa Reveal):* Subtle classic Santa silhouette with gift sack and starry sleigh arc.
    -   *Event Workspace (Wishlist):* Quiet winter candle lantern and scroll motif.
    -   *Event Workspace (post-draw roster / organizer):* Calm pine horizon and subtle starlight arc.
-   Keep all backdrops non-interactive (`aria-hidden`, `pointer-events-none`), responsive on narrow viewports, and respectful of `prefers-reduced-motion`.

## 3. Reference adaptation and page consistency

Use the supplied sample UI as the visual reference for its rounded
modular cards, spacious dashboard composition, strong brand/header
region, clear typographic hierarchy, and prominent primary action.
Translate those patterns to event management and private gift exchange;
do not carry over travel-specific content or widgets.

Every page uses the same application shell: a consistent brand/header
bar, navigation and account controls, page-width grid, card treatment,
spacing scale, typography, form controls, buttons, and status styles.
Authentication and invitation-join screens may simplify the navigation,
but must retain the same palette, glass surfaces, type, and control
language. Pages may rearrange the shared grid to suit their content; they
must not introduce a separate visual theme.

All pages and workflows are card-based. Group related information and
controls into the same shared card patterns; do not create isolated
one-off visual treatments for forms, settings, or participant tools.

Adapt the dashboard and workspace composition to clear UI/UX content hierarchy:

-   Prioritize **active member count** as the focal metric on event cards and event headers ahead of secondary event settings such as gift budget and registration close date.
-   Surface the user's events immediately above the fold, keeping secondary utilities (such as quick invitation-token redemption) unobtrusive below the primary event grid.
-   Use supporting cards for event readiness, member roster, and safe draw/recovery status.
-   Keep event switching and create/join actions easy to find.
-   Show a participant only their own current recipient in the
    assignment view; never use a graph or layout that reveals other
    pairings.
-   On narrow screens, stack cards in a clear reading order and keep the
    primary action visible without horizontal scrolling.

## 4. Main application areas

### Authentication

-   Sign in / sign up through Cognito.
-   Clear return path to invitation/event.

### Events dashboard

-   List events the user belongs to.
-   Distinguish organizer and participant capabilities.
-   Show event status and next action.
-   Let event members open the display-name roster for events they have
    joined.

### Event creation

-   Event name.
-   Gift budget and one currency for the event; shipping is excluded.
-   Registration close date; no other event date fields in V1.
-   Create one single-use invitation link per invitee; each expires when
    the draw is performed.
-   Automatically include the organizer as a participant.

### Join event

-   Display event name and budget.
-   Collect participant profile with separate city and country inputs;
    country uses an ISO 3166-1 alpha-2 code.
-   Optionally collect the previous-year recipient email and explain
    that it means the person they gifted to last year. If supplied, it
    must match the prior-year participant registry.
-   Provide a privacy explanation.

### Wishlist

-   Private, event-specific wishlist.
-   Support text, links, and optional images uploaded by the wishlist
    owner.
-   When an item has no uploaded image, show the first letter of its
    title as its icon.
-   Explain that only the assigned Santa can view it after the draw.

### Organizer dashboard

-   Participant count and readiness.
-   Draw status.
-   Safe deterministic infeasibility and recovery status.
-   Show the participant roster only to members of that event. Keep the
    roster to participant display names; do not show private fields.
-   Never show assignment graph or secret participant fields.

### Participant assignment view

-   Reveal only the participant's current recipient.
-   Show recipient's permitted profile details and wishlist.
-   If reassigned, clearly indicate that the assignment has been
    updated, without revealing other people's changes.
-   At the top of the reveal, show a brief animation featuring a
    laughing Santa icon. Respect reduced-motion preferences and do not
    make the animation block access to the assignment.

### Participant dashboard notifications

-   Present assignment-available and assignment-changed notifications
    in the participant dashboard.
-   Keep notification text free of recipient names and other assignment
    details; link to the participant's own assignment view instead.

## 5. Interaction principles

-   Mobile-responsive first.
-   One clear primary action per screen.
-   Explain why city/country and previous-year recipient email are
    requested.
-   Distinguish event configuration from participant-private data.
-   Use explicit confirmation for the draw and other consequential
    actions, but not withdrawal: clicking **Withdraw/Drop Out** takes
    effect immediately.
-   Do not imply a draw succeeded until the backend confirms a published
    assignment version.
-   Make infeasibility actionable and understandable.
-   Never show internal assignment graph visualizations in the
    production organizer UI.

## 6. Privacy-oriented copy

Suggested explanation for previous-year input:

> Enter the email address of the person you gave a gift to last year. We
> use this only to avoid repeating the same giver-to-recipient pairing.

Suggested wishlist privacy copy:

> Your wishlist is private. After the draw, only the person assigned to
> gift you can view it.

Suggested assignment privacy copy:

> You can see only the person you are gifting to. The identity of your
> Secret Santa remains private.

Suggested recovery copy:

> Your assignment has changed because the event needed a valid redraw.
> Open your current assignment to see the updated recipient.

## 7. Accessibility

-   Keyboard-operable forms and dialogs.
-   Visible focus indicators.
-   Labels associated with inputs.
-   Accessible error text.
-   Sufficient contrast, including over glass surfaces and gradients.
-   Do not use color alone to communicate status.
-   Support screen-reader announcement when an assignment changes.

