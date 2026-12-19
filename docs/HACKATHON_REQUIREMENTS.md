# Hackathon Requirements and Submission Context

**Event:** Winter Hacks 2026, in collaboration with AWS Builder Center\
**Snapshot checked:** 2026-12-17\
**Official pages:** - https://www.wemakedevs.org/aws/winter -
https://www.wemakedevs.org/aws/winter/rules

## 1. Problem brief

The Santastic Sync brief asks for a Christmas gift exchange for
friends in different cities: - Set a budget. - Let people share a
wishlist privately. - Tell each person who they drew.

The hard part is making a valid draw when some pairs are off-limits and
then handling a late dropout without revealing assignments.

The brief highlights these AWS services: - AWS Amplify. - Amazon
Cognito. - AWS Lambda. - Amazon DynamoDB.

This project plans to use all four functionally. The official hackathon
rule is that the project must use AWS and the demo must show where/how
AWS is used; the highlighted services are the selected solution
architecture, not four separate mandatory judging criteria.

## 2. Event timing

The official event page states: - Starts Thursday, December 17, 2026, at
8:00 AM IST. - Submission closes Sunday, December 20, 2026, at midnight
IST.

Always re-check the official event page and submission form for the
final deadline.

## 3. Build rules

The official rules state: - Build something new during the hackathon
window. - Learning, planning, and practice before the event are
allowed. - Old projects do not qualify as new hackathon submissions. -
Open-source libraries, frameworks, public APIs, boilerplate, and starter
templates are permitted. - The project must use AWS; AWS usage must be
shown in the demo. - AI coding tools may be used, but list them in the
writeup. - Credit third-party work and ensure licenses permit use. -
Repository history must match the event dates.

## 4. Submission deliverables

The official rules require: 1. Public repository. 2. YouTube demo video
up to three minutes (the event page asks for under three minutes; target
2:45--2:55 to be safe). 3. Short writeup covering the problem, the
build, and where AWS fits. 4. Submission through the event-specific
submission form before its deadline.

Video must be public or unlisted and accessible when signed out. Judges
evaluate the submitted materials; there is no live demo/call. A feature
that is not shown in the video may not receive credit.

## 5. Judging criteria

The event page lists: - Idea and impact. - Built on AWS. - Design and
usability. - Execution. - Demo video.

Build one complete feature that works rather than many incomplete
features.

## 6. Recommended demo story

1.  Show the problem: friends in different cities, three restrictions,
    and a late withdrawal.
2.  Create an event and set a budget.
3.  Show participants joining and private wishlists.
4.  Run the valid draw and reveal one participant's own assignment.
5.  Trigger a dropout.
6.  Show the engine find a valid reassignment while preserving as many
    unaffected edges as possible.
7.  Show that organizer cannot see the assignment graph.
8.  Show AWS services operating in the deployed workflow.

Do not stage or claim results that are not produced by the real
implementation.

## 7. AWS demonstration checklist

The demo should visibly establish the actual role of: - Amplify:
frontend hosting/build. - Cognito: authentication. - API Gateway:
backend request entry. - Lambda: FastAPI execution. - DynamoDB:
persistence.

Do not merely list AWS services in the writeup. Show a running workflow
or architecture/deployment evidence.

## 8. External links

-   [Winter Hacks overview](https://www.wemakedevs.org/aws/winter)
-   [Winter Hacks rules](https://www.wemakedevs.org/aws/winter/rules)
-   [AWS Free Tier](https://aws.amazon.com/free/)
-   [AWS Builder Center](https://builder.aws.com/)
