# Decision Register

Use the labels: - **LOCKED:** explicitly confirmed by the product owner
or the official project brief. - **PROPOSED:** recommended direction,
not yet explicitly approved in every implementation detail. - **OPEN:**
requires a decision or verification.

## 1. Locked product decisions

  --------------------------------------------------------------------------------------------
  ID                      Decision                                     Status
  ----------------------- -------------------------------------------- -----------------------
  D-001                   Product name is Santastic Sync.                LOCKED
                       

  D-002                   Application supports multiple independent    LOCKED
                          events.                                      

  D-003                   Exactly three assignment rules apply.        LOCKED

  D-004                   No self-assignment.                          LOCKED

  D-005                   Previous-year rule is directional: if A gave LOCKED
                          to B last year, A → B is prohibited this     
                          year; B → A is allowed by that rule.         

  D-006                   Previous-year recipient is identified by    LOCKED
                          the email of the person the participant
                          gifted to last year.

  D-007                   Same-city comparison uses city and country;  LOCKED
                          inputs are separate and country uses ISO
                          3166-1 alpha-2; backend normalizes both.     

  D-008                   A post-draw recovery may change assignments  LOCKED
                          participants have already viewed. Valid      
                          reassignment is the priority.                

  D-009                   Privacy and preservation of the Secret Santa LOCKED
                          mystery must not be violated.                

  D-010                   Organizer is automatically enrolled as a    LOCKED
                          participant and has no access to additional
                          secret data.

  D-011                   No AI exception-resolution functionality    LOCKED
                          is included in the product scope.             

  D-014                   React + TypeScript + Tailwind frontend.      LOCKED

  D-015                   Python + FastAPI backend.                    LOCKED

  D-016                   Amplify, Cognito, Lambda, DynamoDB, API      LOCKED direction
                          Gateway HTTP API, and AWS SAM are the        
                          selected AWS direction; DynamoDB uses       
                          multiple tables.                             

  D-017                   Invitation links are shared and distributed  LOCKED
                          manually in the MVP.                         

  D-018                   Anonymous messaging and gift commitment      LOCKED
                          protection are V2, not V1.                   

  D-019                   No existing integrated                       LOCKED status statement
                          app/repository/frontend/backend/deployment   
                          at the 2026-12-17 status snapshot.           

  D-020                   Assignment/repair engine implementation and  LOCKED status statement
                          testing are complete; backend/API integration
                          remains pending.

  D-021                   Event members can view the display-name      LOCKED
                          roster only for events they have joined.      

  D-022                   Wishlist items support optional owner-       LOCKED
                          uploaded images; use the item-title initial  
                          when no image is present.                     

  D-023                   Assignment reveal includes an animation      LOCKED
                          with a laughing Santa icon at the top;       
                          respect reduced-motion preferences.          

  D-024                   Assignment status notifications appear in   LOCKED
                          the participant dashboard without recipient  
                          details.                                     

  D-025                   Use a consistent card-based UI system        LOCKED
                          throughout all application pages.            

  D-026                   One currency per event; shipping is excluded. LOCKED

  D-027                   Registration close date is the only V1 event LOCKED
                          date; delivery deadline, draw date, and
                          exchange date fields are omitted.

  D-028                   Invitation links are reusable across         LOCKED
                          multiple participants and expire immediately
                          when the draw is performed (updated
                          2026-12-19 per product owner instruction).

  D-029                   Previous-year recipient email is optional;   LOCKED
                          when provided, verify it against the private
                          prior-year participant email registry.

  D-030                   City/country cannot be changed after draw   LOCKED
                          publication in V1.

  D-031                   Only a participant can withdraw themselves;  LOCKED
                          Withdraw/Drop Out takes effect immediately.

  D-032                   Retain previous-year recipient emails, the   LOCKED
                          prior-year participant email registry, and
                          assignment data for one year; assignment data
                          remains backend-only.

  D-033                   Host in an AWS region in Asia; exact region  LOCKED
                          is a deployment-time choice.

  D-034                   Use regular backups/exports and test         LOCKED
                          restoration; exact cadence remains an
                          operational detail.

  D-035                   After Free Tier/credits, either move to      LOCKED
                          another AWS account or use a portable
                          server-hosted architecture elsewhere; exact
                          migration path is deferred.

  D-036                   If infeasible, human options are add a       LOCKED
                          participant, postpone, cancel, or propose a
                          rule waiver subject to formal approval;
                          never remove another participant or waive
                          automatically.
  --------------------------------------------------------------------------------------------

## 2. Locked assignment rule details

### Rule 1

No participant can be assigned to themselves.

### Rule 2

The participant may enter the email of the person they gifted to last
year. This optional field prohibits only the same directed edge this
year; the reverse direction is allowed by this rule.

### Rule 3

Participants with the same normalized city-and-country identity cannot
be paired as giver and recipient.

There is no separate reciprocal-pairing ban and no other exclusion list.
These are the three baseline rules; a formally approved human waiver is
a separately recorded exception, not an additional assignment rule.
Automatic rule waivers are prohibited.

## 3. Proposed implementation decisions

  ---------------------------------------------------------------------------
  ID                      Proposal                    Status
  ----------------------- --------------------------- -----------------------
  P-001                   Use Cognito `sub`/internal  PROPOSED
                          user ID as stable account   
                          identity; use email only    
                          for previous-year lookup.   

  P-002                   Normalize email by trimming PROPOSED
                          whitespace and using a      
                          consistent case policy.     

  P-003                   Keep assignment engine as a PROPOSED
                          pure Python module behind
                          an adapter; the finalized module is
                          `backend/assignment_and_repair_engine.py`.

  P-004                   Use a separate independent  PROPOSED
                          validator before            
                          persistence.                

  P-005                   Use assignment versioning   PROPOSED
                          and                         
                          conditional/transactional   
                          writes.                     

  P-006                   Among valid recovery        PROPOSED, consistent
                          solutions, minimize changed with user priority
                          existing edges.             

  P-008                   Use a static React SPA on   PROPOSED deployment
                          Amplify and FastAPI through shape
                          Lambda.                     

  ---------------------------------------------------------------------------

## 4. Open decisions

See `docs/OPEN_QUESTIONS.md`. The remaining decisions include numeric
event capacity within AWS Free Tier limits, exact city normalization,
the engine integration adapter, detailed DynamoDB
tables/keys, exact AWS region within Asia, formal waiver consent and
approval mechanics, notification read/acknowledge behavior, retention
of other data, backup cadence, and the eventual migration path.

## 5. Decision-change procedure

When a locked decision changes: 1. Obtain explicit product-owner
confirmation. 2. Update this register. 3. Update the affected
product/business/API/data/security documents. 4. Add a dated entry to
`docs/PROGRESS_LOG.md`. 5. Update acceptance criteria and tests. 6. Do
not leave old contradictory rules in the documentation.
