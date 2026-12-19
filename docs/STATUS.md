# Project Status

**Last updated:** 2026-12-19\
**Overall status:** Production-ready full-stack application with Material Design 3 snowy-white glassmorphic UI, **Bellefair** + **EB Garamond** classic serif typography, custom winter auth scene and subtle contextual post-sign-in backdrops (reindeers pre-draw, Santa on reveal), loading skeletons, transition animations, larger pill controls, member-first UX hierarchy, single-session Amazon Cognito & local auth, 11-table DynamoDB/SQLite adapters (with zero demo data), AWS SAM stack (`infra/template.yaml`), AWS Amplify config (`amplify.yml`), and portable Docker artifacts implemented and verified (`11/11` Pytest suites + clean Vite production bundle); ready for execution of `scripts/deploy-aws.ps1` in the target AWS account.

## 1. Current state

  ------------------------------------------------------------------------
  Area                    State                   Notes
  ----------------------- ----------------------- ------------------------
  Product problem and     Defined                 Distributed Secret Santa
  differentiator                                  with valid draw and
                                                  dropout recovery

  Product scope           Mostly locked           See `PRODUCT_SPEC.md`

  Visual design           Implemented             Material Design 3 snowy-white
                                                  glassmorphism, Bellefair + EB
                                                  Garamond typography, contextual
                                                  winter backdrops, skeletons,
                                                  transitions, and large buttons
                                                  implemented in `frontend/`

  Participant experience  Implemented             Member roster, private
                                                  wishlist images, reveal
                                                  animation, and zero-secret
                                                  dashboard notices

  Assignment rules        Locked & enforced       Three baseline rules;
                                                  independent validator;
                                                  no automatic waivers

  Multi-event support     Implemented & tested    Multiple independent
                                                  events with strict scoping

  International city      Implemented             Normalized `city|cc` key
  handling                                        using ISO 3166-1 alpha-2;
                                                  alias canonicalization open

  Frontend code           Implemented & built     React + TypeScript +
                                                  Tailwind SPA in `frontend/`
                                                  (`tsc -b && vite build` clean)

  Backend code            Implemented & tested    FastAPI REST API, domain
                                                  services, independent
                                                  validator, single-session
                                                  revocation, Cognito RS256
                                                  JWKS, chunked DynamoDB
                                                  images, Mangum Lambda
                                                  handler (11/11 Pytest
                                                  suites passed; zero demo
                                                  data)

  AWS infrastructure      Deploy-ready            `infra/template.yaml` SAM
                                                  template (Asia region rule,
                                                  API Gateway Cognito JWT
                                                  Authorizer, 11 PITR+SSE
                                                  DynamoDB tables),
                                                  `amplify.yml`, and
                                                  `scripts/deploy-aws.ps1`
                                                  prepared

  GitHub repository       Workspace present       Public delivery status
                                                  remains unconfirmed

  Assignment engine       Implemented & integrated Pure-Python module:
                                                  `assignment_and_repair_engine.py`
                                                  behind `engine_adapter.py`

  Independent validator   Implemented & tested    `backend/app/domain/validator.py`
                                                  runs before every commit

  In-app notifications    Implemented & tested    Zero-secret dashboard
                                                  notices with read
                                                  acknowledgement

  V1/V2 boundaries        Locked                  Messaging and gift
                                                  commitment protection
                                                  deferred

  Documentation           Updated                 Aligned with local stack
  ------------------------------------------------------------------------

## 2. Accomplished

-   Reviewed the Santastic Sync problem brief.
-   Confirmed Santastic Sync as the product name.
-   Established the app-wide color, typography, brand, and glassmorphic
    UI direction.
-   Defined the core product workflow.
-   Locked multiple-event support.
-   Locked the three assignment restrictions.
-   Clarified directional previous-year pairing semantics.
-   Selected email as the previous-year recipient identifier.
-   Confirmed international city-and-country comparison.
-   Confirmed that post-draw assignments may change even after
    participants have viewed them.
-   Established privacy/mystery as a non-negotiable requirement.
-   Confirmed organizer is also a participant and cannot inspect secret
    assignments.
-   Defined mathematical engine as assignment authority.
-   Confirmed the main frontend/backend/AWS technology direction.
-   Confirmed manual invitation-link distribution for MVP.
-   Resolved event currency, shipping, registration-date, automatic
    organizer participation, invitation, previous-year email,
    country-code, withdrawal, retention, AWS-region, API Gateway,
    DynamoDB, backup, and migration policies.
-   Finalized the pure-Python assignment/repair engine contract in
    `backend/assignment_and_repair_engine.py`.
-   Deferred anonymous messaging and gift commitment protection to V2.
-   Prepared the project documentation package.

## 3. Not accomplished

-   No live deployed AWS resources (Amplify, Cognito, API Gateway, Lambda, DynamoDB) yet.
-   AWS Free Tier capacity benchmarking (`OQ-008`, `OQ-021`) not yet executed on live AWS.
-   Backup/restore rehearsal in AWS not yet executed.
-   No demo recording.
-   No public project submission.

Do not describe these items as complete until verified in the repository
or deployed environment.

## 4. Current work

All demo data, pre-seeded demo prior-year registries, hardcoded fallback secrets, and multi-account browser session switching have been removed. Single-session security (sessionStorage on client + server-side `active_session_jti` rotation on login + immediate server-side `/auth/logout` and Cognito `GlobalSignOut` revocation), direct Amazon Cognito User Pool sign-up/verification/sign-in/password-reset flows, chunked 2 MB private wishlist image persistence in DynamoDB, Asia-region SAM enforcement, `amplify.yml`, and portable Docker files are complete and verified (`11 passed` in Pytest, clean `tsc -b && vite build`). Live provisioning in the product owner's AWS account via `scripts/deploy-aws.ps1` and AWS Amplify Console connection is the next operational step.

## 5. Next actions --- recommended order

### Immediate

1.  Create the public Git repository and add this documentation package.
2.  Integrate `backend/assignment_and_repair_engine.py` through the
    documented adapter and independent validator.
3.  Resolve the remaining implementation questions in
    `OPEN_QUESTIONS.md`.
4.  Scaffold React/TypeScript/Tailwind and FastAPI projects.
5.  Create the initial SAM template and AWS environment.
6.  Configure Cognito authentication and protected API access.

### Core product

7.  Implement event creation and multi-event membership.
8.  Implement manual invitation-link join flow.
9.  Implement participant profile, city/country, and previous-year
    recipient input.
10. Implement private wishlist storage and access rules.
11. Integrate assignment engine and independent validator.
12. Implement draw publication and own-assignment endpoint.
13. Implement dropout recovery with versioned atomic commit.
14. Implement organizer operational dashboard with deterministic
    feasibility and recovery status.

### Verification and delivery

15. Run assignment, privacy, concurrency, and integration tests.
16. Deploy the complete workflow.
17. Record the under-three-minute demo.
18. Prepare public README/writeup and submit before the official
    deadline.

## 6. Definition of current completion

The project is not MVP-complete until every mandatory acceptance
criterion in `ACCEPTANCE_CRITERIA.md` passes in an integrated
environment.
