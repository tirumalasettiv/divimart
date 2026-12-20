# DiviMart implementation plan

Dec 13, 2026 · Exported from the Claude Doc https://claude.ai/artifact/BFXVjBLdiLxfDzkRigfitD (the doc is the editable source; re-export after changes).

## Task status (2026-12-20)

"Staging" criteria wait until the proof of concept is proven on a laptop.

| Task # | Description | Status | Notes |
| --- | --- | --- | --- |
| P0-DEV-01 | Monorepo scaffold: API, web app, project docs | Complete | |
| P0-DEV-02 | Docker Compose dev stack and seed script | Complete | |
| P0-DEV-03 | Core platform: database session, migrations, errors, roles, idempotency, audit log, worker | Complete | |
| P0-DEV-04 | OpenAPI export and generated TypeScript client with drift check | Complete | |
| P0-CI-01 | CI checks (`ci.yml`) | Partially complete | Written but not run yet: it starts with the first push. Includes a Trivy scan of the API image. Still to do: making the jobs required on `main` |
| P0-CI-02 | Deploy pipeline to staging (`deploy.yml`) | Open | Postponed until the proof of concept is proven on a laptop |
| P0-INF-01 | Terraform bootstrap, remote state, OIDC roles, ECR | Open | Postponed until the proof of concept is proven on a laptop |
| P0-INF-02 | Staging network, DNS and TLS | Open | Postponed until the proof of concept is proven on a laptop |
| P0-INF-03 | Staging database and cache | Open | Postponed until the proof of concept is proven on a laptop |
| P0-INF-04 | Staging storage, CDN and WAF | Open | Postponed until the proof of concept is proven on a laptop |
| P0-INF-05 | Staging compute and observability | Open | Postponed until the proof of concept is proven on a laptop |
| P0-AUTH-01 | Service areas, pincode check and waitlist | Complete | Still needed: the owner's village list (O7) |
| P0-AUTH-02 | Notifications module and MSG91 client | Partially complete | Still to do, with the real MSG91 account: MSG91 client, `sms_template` table, staging allow-list, delivery reports |
| P0-AUTH-03 | OTP send and verify with limits | Complete | Limits are counted in Postgres, not Valkey. The SMS alarm counts codes only and is a log line |
| P0-AUTH-04 | Signup, login, refresh, logout, password reset | Complete | |
| P0-AUTH-05 | Web screens for signup, login, reset and account menu | Complete | The pincode is asked at checkout, not at signup |
| P0-AUTH-06 | Real MSG91 OTP on staging (Phase 0 gate) | Open | Postponed until the proof of concept is proven on a laptop |
| P1-CAT-01 | Catalog and stock tables | Complete | |
| P1-CAT-02 | Public catalog API and search | Complete | Search on 2,000 products: p95 20 ms, or 84 ms with ten at once (laptop). Results are ordered by shelf, not by how well they match |
| P1-CAT-03 | Product photo upload and resizing | Complete | |
| P1-CAT-04 | Admin catalog, CSV import and COD flag | Complete | |
| P1-CAT-05 | Customer catalog screens and language switch | Complete | Lighthouse mobile performance of the shop page: 100, on a laptop without real network delay. Measure again on staging |
| P1-CUS-01 | Profile and address book | Complete | |
| P1-CUS-02 | COD defaulter flag and history | Complete | |
| P1-CUS-03 | COD failure tracking per customer | Complete | |
| P1-ORD-01 | Delivery slots and weekly schedule | Complete | |
| P1-ORD-02 | Friday cutoff job | Complete | |
| P1-ORD-03 | Server cart with repricing and fee preview | Complete | |
| P1-ORD-04 | Checkout quote with split payment | Complete | |
| P1-ORD-05 | Place order with stock reservation | Complete | |
| P1-ORD-06 | Order history, detail and cancel | Complete | |
| P1-ORD-07 | Customer cart and checkout screens | Partially complete | Still to do: real Razorpay Checkout (payments are simulated) |
| P1-PAY-01 | Payment tables and Razorpay client interface | Partially complete | Still to do: real Razorpay client |
| P1-PAY-02 | Create Razorpay order and verify checkout signature | Partially complete | Still to do: real Razorpay client |
| P1-PAY-03 | Payment webhook, order confirmation and expiry | Partially complete | Still to do: real Razorpay client, metrics |
| P1-PAY-04 | Refunds | Complete | Alerts are a log line and a dashboard notice, not an email |
| P1-PAY-05 | COD payment records | Complete | |
| P1-PAY-06 | Razorpay outage switch | Complete | |
| P1-ADM-01 | Admin shell and slot dashboard | Complete | |
| P1-ADM-02 | Orders book and order detail | Complete | |
| P1-ADM-03 | Customers page with COD defaulter flag | Complete | |
| P1-ADM-04 | Pick list and packing slips | Partially complete | Lists are printed, or saved as PDF, from the browser; no PDF is kept in storage |
| P1-ADM-05 | Short items during packing | Complete | Includes replacing a short item with a similar one (TC-ADM-07), chosen by the admin |
| P1-ADM-06 | Assisted order for phone-in customers | Complete | For customers who have an account and an address |
| P1-DEL-01 | Delivery batches and routes | Complete | |
| P1-DEL-02 | Printable rider manifest | Complete | |
| P1-DEL-03 | Record outcomes from the paper manifest | Complete | |
| P1-DEL-04 | Proof of delivery: signature and location photo | Complete | |
| P1-OPS-01 | Production Terraform and backups | Open | Postponed until the proof of concept is proven on a laptop |
| P1-OPS-02 | Runbooks and alarm drills | Open | Depends on P1-OPS-01 |
| P1-OPS-03 | Security review before go-live | Open | Depends on P1-OPS-01 |
| P1-OPS-04 | Pilot week in Repalle (Phase 1 gate) | Open | Depends on all Phase 1 tasks, O5, O7 and O8 |
| P1-SMS-01 | Order, payment, refund and cutoff SMS | Partially complete | Every text is written and queued once per event, to the local log only. Still to do: DLT approval |
| P1-LEG-01 | Policy pages | Partially complete | Draft texts; the owner must check them and fill in the business details |
| P2-RID-01 | Rider view with stop list | Complete | |
| P2-RID-02 | Stop outcomes with offline queue | Complete | |
| P2-RID-03 | Partial acceptance at the door | Complete | |
| P2-REC-01 | COD reconciliation per rider | Partially complete | A variance is logged and shown, not emailed |
| P2-REC-02 | COD failure feed for the admin | Complete | |
| P2-CMP-01 | Complaints with refund or replacement | Complete | |
| P2-SMS-01 | Delivery, refund and complaint SMS | Partially complete | Every text is written and queued once per event, to the local log only. Still to do: DLT approval |
| P2-OPS-01 | Four-town rollout setup and load test | Open | Depends on P1-OPS-04 |
| P2-OPS-02 | Four-town week (Phase 2 gate) | Open | Depends on all Phase 2 tasks |
| P3-REP-01 | Weekly report | Complete | |
| P3-SEC-01 | Second security review and secret rotation drill | Open | Depends on P2-OPS-02 |
| P3-I18N-01 | Telugu translation and language switch on | Open | Needs the owner's decision and a native-speaker review |
| P3-GRO-01 | Reorder, standing weekly orders, order for family | Complete | An online part of a weekly order is paid through a link in a text (ADR 0007) |
| P3-GRO-02 | Route optimisation within a town | Open | Needs the owner's decision |
| P3-GRO-03 | Native wrapper decision | Open | Needs the owner's decision |

## Summary

DiviMart can be built in four phases over roughly 14 to 18 weeks of focused work, with the first paying customers in one town at the end of Phase 1 (about week 10). The biggest change from the earlier roadmap is that Razorpay, webhooks and refunds move into Phase 1, because vegetables and every non-staple item must be prepaid online from the first order. The critical path is not code: it is the owner's DLT registration with MSG91 and Razorpay KYC, which both need a registered domain and a live website with policy pages.

| Phase | Goal | Approx. duration | Gate |
| --- | --- | --- | --- |
| 0 Foundations | Repo, CI, AWS staging, auth with SMS OTP | 3 weeks | OTP signup and login end to end on staging with real MSG91 SMS |
| 1 Ordering MVP | Catalog, cart, weekly slot, split payment (Razorpay + COD), refunds, admin, cutoff, packing, printable manifest, production | 6 to 7 weeks | One pilot week in one town with live Razorpay and COD |
| 2 Delivery ops + rollout | Rider PWA, doorstep partial acceptance, COD reconciliation, complaints, full SMS set | 4 to 5 weeks | One full week across all four towns |
| 3 Hardening + growth | Load and security review, reports, Telugu translation, route optimisation, native wrapper decision | Ongoing | Owner sign-off per item |

**How to use this plan with Claude Code.** Each task below has an id (for example `P1-PAY-03`) and is sized as one pull request. Start each Claude Code session by pointing it at `CLAUDE.md`, `docs/architecture.md` and this plan, name the task id, and ask for the task plus its tests. A task is done only when its acceptance criteria pass in CI and on staging. Build tasks in the listed order inside an epic; epics in the same phase can run in parallel only where the dependency column allows it.

The [architecture doc](https://claude.ai/artifact/C3HSZgm9kFTFUzuqwrqtDZ) remains the source of truth for the data model, endpoints and infrastructure sizes. Where this plan and the architecture doc disagree, this plan carries the newer decision (COD rules, roadmap order, hosting).

## Decisions this plan builds on

Every decision below is final for build purposes; the open items have a placeholder so no task is blocked waiting for them.

| Topic | Decision | Effect on the build |
| --- | --- | --- |
| Hosting | AWS Mumbai (ap-south-1), ECS Fargate, RDS PostgreSQL, Terraform | Phase 0 provisions staging; Phase 1 provisions production |
| Weekly schedule | Orders close Friday 5:00 PM IST (11:30 UTC); delivery Sunday | Seeded into `schedule_setting`; cutoff job closes the slot, admin can change it |
| COD eligibility | Only items in categories flagged `cod_eligible` (rice, pulses) may be paid cash on delivery, with no amount limit | Flag on category with product-level override; no COD cap setting |
| Mixed carts | Split payment: non-COD items (and the delivery fee, if any) prepaid via Razorpay at checkout; COD-eligible items collected in cash at the door | One order, two payment components; order is confirmed only when the online part is captured |
| Customer choice | Customers are encouraged to prepay rice and pulses online; COD stays available for them (owner decision) | "Pay all online" is preselected at checkout; "Pay rice and pulses on delivery" is the second option, shown without discouraging wording |
| COD defaulter | Admin flags manually with a reason and can clear it; never automatic. Flagged customer has no COD at all | Checkout forces full prepayment; flag shown to admin and on rider manifest; every change audited; COD failures counted per customer for information only |
| Rs 500 / Rs 3,000 cap | Dropped | Remove `cod_cap` from settings and the architecture doc |
| Razorpay timing | Phase 1, not Phase 2 | KYC becomes a Phase 1 blocker; refunds for short items also move to Phase 1 |
| Auth | +91 mobile as login, password (Argon2id), SMS OTP for signup and reset | Phase 0 |
| SMS | MSG91 with DLT-registered sender ID and templates | DLT starts in week 1 |

**Open questions, with the placeholder used until decided:**

- [ ] **Domain.** Placeholder `divimart.in` (available, about Rs 700 to 900 a year). Needed by week 2 for DLT, Razorpay website verification and TLS certificates; recommend buying it now.
- [ ] **Language (decided).** Decided by the owner: build and launch in English first, with an in-app switch between English and Telugu. Every UI string goes through `next-intl` keys from day one and products carry an optional `name_te`, so Telugu is a translation job, not a code change. The switch (header and first screen, choice saved to the profile and a cookie) is built in Phase 1 and turned on as soon as the Telugu translations from P3-I18N-01 are ready.
- [ ] **Delivery fee (decided).** Decided by the owner: free delivery when the item subtotal is Rs 300 or more; below Rs 300 the fee is 10% of the item subtotal, computed in paise and rounded half up. Threshold and percentage are admin settings. Assumed: the fee is fixed at checkout and not recomputed when items are short or rejected.
- [ ] **Pincodes and served villages.** Service area (decided by the owner): Avanigadda, Nizampatnam, Repalle, Nagayalanka; Nizampatnam replaces Challapalli. Placeholder pincodes 521121 (Avanigadda), 522314 (Nizampatnam, to confirm), 522265 (Repalle), 521120 (Nagayalanka, to confirm); the owner confirms the village list before the pilot.
- [ ] **Pilot town.** Decided by the owner: Repalle (pincode 522265). Its served villages must be confirmed first (O7); Repalle is on the Bapatla side, so check whether a Sunday run suits it.

## Owner actions

Nine things need the owner's own identity, money or signature, and the first four should start in week 1 because Phase 0 and Phase 1 gates depend on them. Claude Code can draft every form text, policy page and SMS template, but cannot submit KYC or pay fees.

| # | Action | Needed by | Lead time (approx.) | Inputs Claude prepares | Blocks |
| --- | --- | --- | --- | --- | --- |
| O1 | **AWS account**: create a dedicated account (or AWS Organization with `staging` and `prod` accounts), enable IAM Identity Center with MFA, set a billing alarm at US$100 and US$300, add a payment card | Week 1 | Same day | Account checklist, IAM Identity Center steps | All AWS provisioning (P0-INF) |
| O2 | **Domain**: buy `divimart.in` (or the final name) and point its nameservers to Route 53 once Terraform creates the zone | Week 1 | Same day; DNS 1 to 24 h | Exact NS records to paste | TLS certificates, DLT header proof, Razorpay website review |
| O3 | **Business identity**: decide the legal entity (individual, sole proprietorship or company); have PAN, bank account and, if registered, GST and FSSAI details ready | Week 1 | Varies; FSSAI basic registration usually 1 to 4 weeks | Document checklist | DLT entity, Razorpay KYC |
| O4 | **MSG91 + DLT**: open MSG91 account; register the principal entity on one operator DLT portal (about Rs 5,000 + GST per operator, per [MSG91 DLT FAQ](https://msg91.com/help/dlt-registration-in-india/dlt-faqs)); register a 6-letter header (for example `DIVIMT`); register each template, then link templates in MSG91 | Start week 1; OTP template approved by week 3 | Entity a few days; header about 1 day plus 24 h sync; each template 1 to 3 days | Authorization letter text, header proof, every template in English with DLT variables (Telugu versions with P3-I18N-01) | P0 gate (real OTP on staging); all transactional SMS |
| O5 | **Razorpay account + KYC**: sign up, submit PAN, business proof and bank details, add the website URL; enable UPI, cards, netbanking | Start week 2; live by week 9 | No fixed time per [Razorpay activation checklist](https://razorpay.com/blog/razorpay-merchant-activation-checklist/); allow 1 to 3 weeks with clarifications | Live staging site with Terms, Privacy, Refund and Cancellation, Shipping and Contact pages (P1-LEG-01) | Live payments, so the Phase 1 pilot |
| O6 | **Sentry and GitHub**: create the GitHub repository `divimart` (private) and a Sentry organization; connect GitHub to Claude Code | Week 1 | Same day | Repo settings checklist | All code work |
| O7 | **Business data**: product list with prices, units and photos; served villages per town; pilot town; delivery fee and minimum order | Week 5 | Owner's effort | CSV template for the catalog import | Catalog seed, zone seed, pilot |
| O8 | **Operations**: name the delivery staff and admin users; COD cash handover process; printed packing setup | Week 8 | Owner's effort | Staff onboarding sheet | Pilot week |
| O9 | **Approvals**: production `terraform apply`, production deploy approvals in GitHub, the go-live decision | Week 9 onward | Minutes each | Plans and checklists | Production |

Recommendation: register DLT and Razorpay under the same legal name and the same domain, because both reviewers check that the brand, the website and the KYC documents match.

## Environments and AWS provisioning

Three environments run the same images: dev on Docker Compose, staging on AWS from week 2, and production on AWS from week 8. All AWS resources live in ap-south-1, are created only by Terraform, and are reached by GitHub Actions through OIDC roles, never stored keys.

| Aspect | dev | staging | prod |
| --- | --- | --- | --- |
| Provisioned in | P0-DEV-02 | P0-INF-01 to 06 | P1-OPS-01 |
| Runs on | Docker Compose: `api`, `worker`, `web`, `postgres:18`, `valkey:8`, MinIO | ECS Fargate ARM, 1 task per service | ECS Fargate ARM, `web` and `api` 2 to 6 tasks, `worker` 1 (2 on Thu and Fri) |
| Database | Local container with fixtures | RDS db.t4g.micro, single-AZ, 7-day backups | RDS db.t4g.small, Multi-AZ, PITR 14 days, daily copy to ap-south-2 |
| URL | `localhost:3000` | `staging.divimart.in` | `divimart.in` |
| Razorpay | Test keys, replay script for webhooks | Test mode keys and webhook | Live keys and webhook |
| SMS | Log sink, numbers masked | MSG91, allow-list of team numbers | MSG91 to customers |
| Data | Synthetic | Synthetic only (DPDP) | Real personal data |
| Deploys | n/a | Automatic on merge to `main` | Same image digest after manual approval |
| Approx. cost / month | 0 | US$60 to 80 | US$180 to 280 |

**Provisioning order on AWS** (each step is a Terraform module applied by CI, with the owner approving any plan that touches stateful resources):

1. **Bootstrap** (one-time, run by the owner from a laptop with Claude's script): S3 state bucket and DynamoDB lock table per environment, GitHub OIDC provider, `deploy-staging` and `deploy-prod` IAM roles, ECR repositories `divimart-api` and `divimart-web`.
2. **`network`**: VPC (staging 10.30.0.0/16, prod 10.20.0.0/16), public, app and data subnets in ap-south-1a and 1b, NAT instance (staging) or NAT gateway (prod), VPC endpoints for S3, ECR, Secrets Manager and CloudWatch Logs.
3. **`dns_tls`**: Route 53 hosted zone for the domain, ACM certificates in us-east-1 (CloudFront) and ap-south-1 (ALB), CAA record. Needs O2.
4. **`database`**: RDS PostgreSQL 18 with `pg_trgm`, `citext`, `pgcrypto`, `unaccent`; encryption, `rds.force_ssl=1`, deletion protection; master password in Secrets Manager with rotation.
5. **`cache`**: ElastiCache Valkey 8 with TLS and AUTH token.
6. **`storage_cdn`**: S3 buckets (public media via CloudFront OAC, private media, exports with 30-day lifecycle), CloudFront distribution with `/media/*`, `/_next/static/*`, `/api/*` behaviours, WAF (count mode on staging, block on prod).
7. **`compute`**: ECS cluster, task definitions for `api`, `worker`, `web`, ALB reachable only from CloudFront (prefix list plus secret origin header), migration task definition, autoscaling and scheduled scaling for the worker before cutoff.
8. **`observability`**: log groups (30 days, 90 for audit), SNS alert topic, alarms from the architecture doc, CloudWatch dashboard, Synthetics canary.
9. **`backup`** (prod only): AWS Backup plan copying RDS snapshots to ap-south-2, S3 private bucket replication.

Secrets live in one Secrets Manager entry per environment (`divimart/staging/app`, `divimart/prod/app`) holding `DATABASE_URL`, `REDIS_URL`, `JWT_PRIVATE_KEY`, `OTP_PEPPER`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`, `MSG91_AUTH_KEY`, `MSG91_DLR_TOKEN`, `SENTRY_DSN`. The owner pastes vendor keys into the secret through the AWS console; Claude Code never sees production keys.

## Repository and working conventions

One private monorepo, `divimart`, laid out exactly as in the architecture doc's repository section: `apps/api` (FastAPI + worker, one image), `apps/web` (Next.js PWA with customer, admin and rider route groups), `packages/api-contract`, `infra/terraform`, `docs/`. The API owns the OpenAPI schema and the web client is generated from it, so CI fails if the two drift. Runtimes are Python 3.13 (base image `python:3.13-slim`) and Node 24 LTS (`node:24-alpine`), decided by the owner; these replace the 3.12 and 22 named in the architecture doc.

**`CLAUDE.md` must state these rules, so every Claude Code session follows them:**

- Money is integer paise (`*_paise`, `bigint`, non-negative checks); timestamps are UTC `timestamptz` (`*_at`); the weekly schedule is computed in Asia/Kolkata.
- Server is the only authority on price, stock, COD eligibility and payment status; client-sent amounts are ignored.
- Every route declares roles with `require_roles(...)`; a CI test fails on any route without it.
- Money and stock writes need an `Idempotency-Key`; webhooks are verified on the raw body before parsing.
- Never log mobile numbers, addresses, OTPs, passwords or tokens; the logging redaction test must stay green.
- Secrets only from environment variables; no keys in code, fixtures, Terraform outputs or tests.
- Migrations are expand-then-contract; no table or column drop, no force-push, no production change without the owner's explicit approval.
- Modules call each other only through `service.py`, never each other's tables.

**Definition of done for every task:** code and tests in one PR against `main`; `ruff`, `mypy --strict`, `pytest`, ESLint, `tsc`, Vitest and Playwright green; migration upgrades and downgrades cleanly; OpenAPI and generated client committed; UI text only through `en.json` keys, never hard-coded (Telugu added by P3-I18N-01); audit log entries for any admin or money action; deployed to staging and the task's acceptance criteria checked there.

**Branching and review:** short-lived branches `p1-pay-03-split-checkout`, draft PR per task, squash merge. The owner reviews PRs touching `payments`, `orders`, `auth` or `infra`; the rest can be merged after CI and a self-review by Claude Code's `/code-review`.

## Roadmap

Razorpay now sits inside Phase 1, so the first gate with real customers (the pilot week) needs both DLT-approved SMS and a KYC-approved Razorpay account. Weeks count from the day the repository exists and O1 to O6 have started.

```mermaid
gantt
    title DiviMart roadmap (weeks from kickoff)
    dateFormat  YYYY-MM-DD
    axisFormat  W%W
    section Engineering
    Phase 0 Foundations              :p0, 2027-01-04, 3w
    Gate OTP on staging              :milestone, after p0, 0d
    Phase 1 Ordering MVP, Razorpay + COD :p1, after p0, 7w
    Gate Pilot week, 1 town          :milestone, after p1, 0d
    Phase 2 Rider PWA, four towns    :p2, after p1, 5w
    Gate 4-town week                 :milestone, after p2, 0d
    Phase 3 Hardening                :p3, after p2, 3w
    section Owner actions
    Domain, AWS (O1, O2)             :2027-01-04, 1w
    MSG91 DLT (O4), gates Phase 0    :2027-01-04, 3w
    Razorpay KYC (O5), gates pilot   :2027-01-11, 8w
    Catalog, villages (O7)           :2027-01-25, 2w
    Staff, COD process (O8)          :2027-02-15, 2w
```
Dates in the chart are illustrative (week 1 = first week after kickoff).

The arrows mark the two owner actions that gate engineering directly; catalog data and delivery staff are also needed before the pilot but carry slack. Phase 3 is open-ended.

## Phase 0: Foundations (weeks 1 to 3)

Phase 0 ends when a new customer can sign up on `staging.divimart.in` with a real MSG91 OTP, log in, refresh the session and reset the password. Owner actions O1, O2, O4 and O6 run in parallel from day 1.

### Epic P0-DEV: Repository and local stack

| Id | Task | Depends on | Acceptance criteria |
| --- | --- | --- | --- |
| P0-DEV-01 | Monorepo scaffold: `apps/api` (Python 3.13, uv, FastAPI app factory, `core/config` from env, structlog with redaction), `apps/web` (Node 24 LTS, Next.js App Router, TypeScript strict, pnpm, `next-intl` with `en` strings and locale routing ready for `te`, Serwist PWA manifest), `CLAUDE.md`, `docs/adr/` | O6 | `uv run pytest` and `pnpm test` pass on an empty project; redaction unit test fails when a log call passes `mobile` unmasked |
| P0-DEV-02 | Docker Compose dev stack: Postgres 18, Valkey 8, MinIO, SMS log sink, `api`, `worker`, `web`; `make dev`, `make test`, seed script | DEV-01 | `make dev` brings the stack up from a clean clone in under 5 minutes; web at `localhost:3000` calls `/api/v1/healthz` |
| P0-DEV-03 | Core platform: async SQLAlchemy session, Alembic with one head, UUID v7 keys, `created_at`/`updated_at` mixin, RFC 9457 error handler, `require_roles` dependency, `Idempotency-Key` middleware and table, `audit_log` (insert-only role), Procrastinate worker with a no-op periodic task | DEV-02 | Route-enumeration test fails on a route without roles; repeated idempotent POST returns the stored response; `audit_log` UPDATE is rejected by the DB role |
| P0-DEV-04 | OpenAPI export and generated TS client (`openapi-typescript` + `openapi-fetch`) with a drift check | DEV-03 | Changing a schema without regenerating fails CI |

### Epic P0-CI: Pipeline

| Id | Task | Depends on | Acceptance criteria |
| --- | --- | --- | --- |
| P0-CI-01 | `ci.yml`: ruff, mypy strict, pytest on a Postgres testcontainer, migration up/down/check, ESLint, tsc, Vitest, `next build`, i18n check (no hard-coded strings; `te` key parity once enabled), Gitleaks, pip-audit, pnpm audit, Trivy | DEV-04 | All jobs required on `main`; a planted fake secret fails the Gitleaks job |
| P0-CI-02 | `deploy.yml`: build ARM64 images tagged by git SHA, push to ECR, run migrations as a one-off ECS task, rolling deploy with circuit breaker, smoke test `/api/v1/readyz` | CI-01, INF-05 | A merge to `main` is live on staging within 15 minutes; a failing health check rolls back automatically |

### Epic P0-INF: AWS staging

| Id | Task | Depends on | Acceptance criteria |
| --- | --- | --- | --- |
| P0-INF-01 | Terraform bootstrap script and module skeletons; remote state, OIDC roles, ECR | O1 | Owner runs one script; GitHub Actions assumes `deploy-staging` with no stored keys |
| P0-INF-02 | `network` and `dns_tls` modules for staging | INF-01, O2 | `staging.divimart.in` resolves; ACM certificates issued |
| P0-INF-03 | `database` and `cache` modules | INF-02 | Task in the app subnet connects to RDS over TLS and to Valkey with AUTH; no public endpoints |
| P0-INF-04 | `storage_cdn` with WAF in count mode | INF-02 | `/media/*` served from S3 via OAC; direct S3 URL denied; ALB rejects requests without the origin header |
| P0-INF-05 | `compute` (ECS services, ALB, migration task) and `observability` (log groups, SNS, base alarms, Sentry DSNs) | INF-03, INF-04 | Hello-world images serve via CloudFront; alarm test notification reaches the owner |

### Epic P0-AUTH: Identity

| Id | Task | Depends on | Acceptance criteria |
| --- | --- | --- | --- |
| P0-AUTH-01 | `zones` module: `service_area` seeded with the four towns, pincodes and villages; `GET /zones/check`, `POST /zones/waitlist` | DEV-03 | Unserved pincode returns `area_not_served` and can join the waitlist |
| P0-AUTH-02 | `notifications` module: `sms_template` (DLT template id, language, variables), MSG91 Flow client behind an interface, log sink for dev, staging allow-list, delivery-report webhook with secret path token | DEV-03 | Unit test renders every template in both languages; staging refuses to send to non-allow-listed numbers |
| P0-AUTH-03 | OTP: `POST /auth/otp`, `/auth/otp/verify`; HMAC-peppered storage, 5 min expiry, 5 attempts, 45 s cooldown, per-number and per-IP limits in Valkey with DB fallback, SMS budget metric | AUTH-02 | Tests cover expiry, attempt lockout, cooldown, rate limits; OTP never appears in logs or responses |
| P0-AUTH-04 | Signup, login, refresh, logout, password reset: Argon2id, breached-password list, 5-failure lockout, EdDSA access JWT 15 min, rotating refresh token family with reuse detection, consent version stored | AUTH-03, AUTH-01 | Reused refresh token revokes the family; reset revokes all sessions; lockout and unlock audited |
| P0-AUTH-05 | Web screens: signup (mobile, OTP, password, pincode, language, consent), login, reset, account menu; mobile viewport first | AUTH-04, DEV-04 | Playwright on Pixel 5: signup with SMS sink, logout, login, reset |
| P0-AUTH-06 | Real MSG91 on staging with the DLT-approved OTP template | AUTH-05, INF-05, O4 | **Gate:** a team phone receives the OTP SMS and completes signup and login on staging |

Phase 0 risk: if DLT approval slips past week 3, finish every other task and run the gate as soon as the template is approved; Phase 1 work does not wait for it.

## Phase 1: Ordering MVP with Razorpay and COD (weeks 4 to 10)

Phase 1 ends after one real week in the pilot town: customers order staples and vegetables, pay vegetables online and staples online or in cash, orders close Friday 5 PM IST, the admin packs and delivers on Sunday from a printed manifest, and every rupee reconciles. Razorpay test mode is enough for development; live keys (O5) are needed only for the pilot.

**Split payment rule, as the checkout must implement it.** Each order line carries `cod_eligible` resolved from its category (product-level override allowed) at the time of ordering. The server computes `online_payable_paise` (non-eligible lines, plus the delivery fee when the online part is above zero) and `cod_payable_paise` (eligible lines). If the customer is a flagged COD defaulter, or chooses "Pay all online", everything moves to the online part. An order with an online part waits in `pending_payment` until the Razorpay webhook confirms capture (stock reserved for 15 minutes); an order with no online part is `confirmed` at once.

**Payments that straddle the cutoff (decided by the owner).** An order whose Razorpay payment was started before Friday 5 PM IST is kept even if the capture webhook arrives after the cutoff: the order is confirmed into the slot that just closed and joins its pick list. The cutoff job therefore does not expire such orders at the cutoff; it leaves them in `pending_payment` until their normal 15-minute window ends, and the pick list is regenerated if any of them confirm. Orders created after the cutoff are rejected as usual.

### Epic P1-CAT: Catalog and stock

| Id | Task | Depends on | Acceptance criteria |
| --- | --- | --- | --- |
| P1-CAT-01 | `catalog` tables: `category` (with `cod_eligible`), `product` (`name_en`, `name_te`, optional `cod_eligible_override`), `product_variant` (unit, weight, `price_paise`, `mrp_paise`, `stock_qty`, `reserved_qty`), `search_alias`, `stock_movement` | P0 done | Migration seeds Rice and Pulses with `cod_eligible = true`, Vegetables false; `effective_cod_eligible` unit-tested for override precedence |
| P1-CAT-02 | Public catalog API: categories, listing, product detail, bilingual search with `pg_trgm` and aliases | CAT-01 | Search "kandi pappu" or "toor dal" finds the same product; p95 under 300 ms on 2,000 products |
| P1-CAT-03 | `media` module: presigned upload, worker resizes to WebP at 3 widths and strips EXIF | CAT-01, P0-INF-04 | Uploaded photo served from `/media/*`; GPS EXIF absent in output |
| P1-CAT-04 | Admin catalog: CRUD, CSV import for price and stock (dry run, then apply), COD flag on categories, every change audited | CAT-01 | Importing the O7 CSV creates the catalog; a price change shows before and after in the audit log |
| P1-CAT-05 | Customer catalog screens, plus the English/Telugu switch in the header and first screen (saved to the profile and a cookie, hidden until `te` is enabled in admin settings): home with category tiles, listing, product page with price per kg and a "Cash on delivery available" badge on eligible items | CAT-02, CAT-03 | Lighthouse mobile performance over 85 on a throttled 4G profile |

### Epic P1-CUS: Customers, addresses and COD defaulters

| Id | Task | Depends on | Acceptance criteria |
| --- | --- | --- | --- |
| P1-CUS-01 | Profile and address book: recipient name and phone, village, landmark, pincode validated against `service_area` on save | P0-AUTH-04 | Address outside the four towns is rejected with `area_not_served` |
| P1-CUS-02 | COD defaulter flag: `customer_profile.cod_defaulter` plus `cod_flag_event` history (set or cleared, reason required, actor, time); admin endpoints to flag and clear; audit entry for every change; never exposed in any customer-facing response | P0-DEV-03 | Flag without a reason is rejected; the customer API never returns the flag; history lists every change |
| P1-CUS-03 | COD failure tracking: counter and list of failed COD deliveries per customer, shown on the admin customer page; no automatic flagging anywhere | CUS-02, P1-DEL-03 | Three failed COD outcomes leave the flag unchanged and show "3 COD failures" to the admin |

### Epic P1-ORD: Cart, slots and checkout

| Id | Task | Depends on | Acceptance criteria |
| --- | --- | --- | --- |
| P1-ORD-01 | `slots` module: `delivery_slot` and `schedule_setting` seeded with Friday 17:00 IST cutoff and Sunday delivery; `GET /slots/current` with countdown; holidays | P0-DEV-03 | Each weekly slot computes `cutoff_at` = Friday 11:30 UTC; tests cover a holiday skip |
| P1-ORD-02 | Cutoff job: per-minute worker task under an advisory lock closes slots whose `cutoff_at` passed, locks confirmed orders, keeps orders whose payment started before the cutoff in `pending_payment` until their 15-minute window ends (then expires the unpaid ones), opens the next slot; manual close uses the same code | ORD-01 | Two workers running at once close the slot once; an order placed at 17:00:01 IST is rejected with `slot_closed` |
| P1-ORD-03 | `cart` module: persistent server cart, repriced on read, stock warnings, delivery fee preview (free from Rs 300, else 10%) | P1-CAT-02 | Price change between add and view shows the new price and a notice |
| P1-ORD-04 | Checkout quote: `POST /checkout/quote` returns lines, `online_payable_paise`, `cod_payable_paise`, delivery fee, and the allowed payment options for this customer | ORD-03, CUS-02 | Table-driven tests: rice-only cart (COD allowed, online 0), vegetables-only (online only), mixed (split), defaulter with rice (online only), "pay all online" (online only) |
| P1-ORD-05 | Place order: `POST /orders` with idempotency, stock reservation per line in one transaction, price and COD snapshot on `order_item`, state `pending_payment` or `confirmed`, order events | ORD-04 | Concurrent orders for the last unit: exactly one succeeds; client-sent totals are ignored |
| P1-ORD-06 | Order history, detail, cancel before cutoff (refunds the online part, releases stock); customers add more by placing a second order in the same slot | ORD-05, P1-PAY-04 | Cancel after cutoff returns `slot_closed`; cancel of a paid order creates a refund |
| P1-ORD-07 | Customer cart and checkout screens: "Pay all online" preselected, with the COD option for rice and pulses one tap away; payment split shown in plain words ("Pay Rs 240 now online, Rs 560 in cash on Sunday"), Razorpay Checkout for the online part, success and pending screens | ORD-05, P1-PAY-02 | Playwright: mixed cart pays online part with Razorpay test UPI, order shows "Confirmed" only after the simulated webhook |

### Epic P1-PAY: Razorpay, COD records and refunds

| Id | Task | Depends on | Acceptance criteria |
| --- | --- | --- | --- |
| P1-PAY-01 | `payments` tables: `payment` (method `razorpay` or `cod`, amount, status), `refund`, `webhook_event` with unique `(provider, event_id)`; Razorpay client behind an interface | P0-DEV-03 | Unique constraints on `razorpay_payment_id` and `razorpay_refund_id` |
| P1-PAY-02 | Create Razorpay order for the online part only; checkout signature verify endpoint (UX only, never marks paid) | PAY-01, ORD-05 | Razorpay order amount always equals `online_payable_paise` |
| P1-PAY-03 | Webhook endpoint: HMAC on raw body, store event, enqueue; worker confirms the order on `payment.captured` or `order.paid` after checking amount; handles `payment.failed`; 15-minute expiry releases stock | PAY-02 | Duplicate and out-of-order webhooks are harmless; a payment started at 16:58 IST and captured at 17:06 IST confirms the order into the closed slot and updates its pick list; wrong signature returns 400 and raises the metric; amount mismatch flags the order for review |
| P1-PAY-04 | Refunds: admin and system refunds capped at captured minus refunded, one transaction, `refund.processed` and `refund.failed` handled, audited | PAY-03 | Refund above the remaining amount is rejected; failed refund alerts the admin |
| P1-PAY-05 | COD records: a `cod` payment row per order with a COD part, status `due`, then `collected` or `not_collected` at delivery; reduced when COD lines are short or rejected | PAY-01, ORD-05 | Collectible on the manifest equals the sum of eligible lines actually delivered |
| P1-PAY-06 | Razorpay outage switch: `app_setting` that disables online checkout and shows a banner (staples-only COD still works for non-defaulters) | PAY-03 | Toggling the setting is audited and takes effect within 1 minute |

### Epic P1-ADM: Admin console and fulfilment

| Id | Task | Depends on | Acceptance criteria |
| --- | --- | --- | --- |
| P1-ADM-01 | Admin shell under `/admin`: role-gated layout, dashboard for the current slot (orders, paid online, COD due, countdown) | P0-AUTH-04 | Customer and delivery roles get 403 on every admin route |
| P1-ADM-02 | Orders book: filter by slot, village, payment state; order detail with events and payments | ADM-01, ORD-05 | Admin finds an order by masked mobile; revealing the full number is audited |
| P1-ADM-03 | Customers page: lookup, addresses, order history, COD failure count, flag and clear COD defaulter with reason | ADM-01, CUS-02 | Flag change appears in audit log and on the next checkout quote for that customer |
| P1-ADM-04 | Pick list and packing slips after cutoff: aggregated quantities per variant, per-order slips grouped by village, PDF to S3 exports | ORD-02 | PDF totals match the sum of locked order lines |
| P1-ADM-05 | Short items: mark lines short during packing; prepaid lines refunded via PAY-04, COD lines reduce the collectible; customer SMS | ADM-04, PAY-04, PAY-05 | Short prepaid vegetable triggers a Razorpay refund of exactly that line |
| P1-ADM-06 | Assisted order: admin places an order on behalf of a phone-in customer (COD rules still enforced; online part sent as a Razorpay payment link) | ORD-05, PAY-03 | Assisted order for a defaulter cannot select COD |

### Epic P1-DEL: Basic delivery (pilot scale)

| Id | Task | Depends on | Acceptance criteria |
| --- | --- | --- | --- |
| P1-DEL-01 | Batches: one batch per route for the slot, stops ordered by village, rider assigned | ADM-04 | Every locked order is in exactly one batch |
| P1-DEL-02 | Printable manifest per rider: address, recipient phone, lines, amount to collect in cash, "Prepaid" marker, a **COD defaulter marker where flagged, and a signature box per stop as a fallback** | DEL-01, CUS-02 | Manifest shows the defaulter marker; customer-facing pages never do |
| P1-DEL-03 | Fallback when a rider's phone fails: admin records outcomes from the signed paper manifest and uploads its photo: delivered, failed with reason, COD collected amount; failed COD adds to the customer's failure count; a failed delivery refunds the whole prepaid amount, fee included, via P1-PAY-04 | DEL-02, PAY-05 | Slot report shows expected vs collected cash per rider |

**Proof of delivery (decided by the owner).** Every delivered order needs the customer's (or named recipient's) signature, and the rider must photograph the delivery location so disputes can be backed up. Because this applies from the first pilot order, a minimal online-only proof-of-delivery page moves into Phase 1 (P1-DEL-04); Phase 2 adds offline support and per-line rejection. The signature and photo are required to mark a stop delivered or partly rejected; a failed stop needs the location photo and a reason but no signature. Both are personal data: stored in the private S3 bucket (encrypted, never public), linked to the stop with signer's name, rider, capture time and GPS from the phone's location service (EXIF stripped from the image), shown to admins only through 5-minute presigned links with every view audited, never shown to other customers, and deleted after a retention period (placeholder 12 months, an admin setting; open disputes keep them longer).

| Id | Task | Depends on | Acceptance criteria |
| --- | --- | --- | --- |
| P1-DEL-04 | Proof-of-delivery page under `/rider` (online only): rider sees own stops, captures signature on screen with signer's name, takes a location photo, GPS and time recorded, sets outcome; admin sees the proof on the order page and in complaints | DEL-02, P1-CAT-03 | Delivered without signature or photo returns `signature_required` or `photo_required`; rider A cannot open rider B's stops; viewing proof is audited; files are not reachable without a presigned link |

### Epic P1-OPS: Notifications, legal and production

| Id | Task | Depends on | Acceptance criteria |
| --- | --- | --- | --- |
| P1-OPS-01 | Production Terraform (Multi-AZ RDS, NAT gateway, WAF block mode, backups to ap-south-2), GitHub `production` environment with approval | P0-INF-05, O9 | Restore drill: point-in-time restore to a new instance succeeds within 1 hour |
| P1-SMS-01 | SMS templates and sends: order confirmed (with split amounts), payment failed, order cancelled, short item refund, cutoff reminder Thursday evening | P0-AUTH-02, O4 | Each template DLT-approved in English; sends are idempotent per order event |
| P1-LEG-01 | Policy pages (Terms, Privacy with DPDP notice, Refund and Cancellation, Shipping and delivery area, Contact), live on staging before KYC review | P0-AUTH-05 | Pages reachable from the footer without login (O5 needs them) |
| P1-OPS-02 | Runbooks: cutoff did not run, webhook backlog, Razorpay outage, MSG91 outage, restore, secret rotation; payment and cutoff alarms paging | OPS-01 | Each alarm fires once in a staging drill |
| P1-OPS-03 | Security review before go-live: ASVS L2 checklist, external pen test of auth, checkout and webhooks | OPS-01 | No open High or Critical findings |
| P1-OPS-04 | **Pilot week** in Repalle with live Razorpay | All Phase 1 tasks, O5, O7, O8 | **Gate:** one full cycle from Monday orders to Sunday delivery; online payments, refunds and COD cash all reconcile to the paise |

## Phase 2: Delivery operations and four-town rollout (weeks 11 to 15)

Phase 2 replaces the printed manifest with a rider PWA that works offline, adds doorstep partial acceptance and per-rider COD reconciliation, and opens all four towns. Its gate is one full week across Avanigadda, Nizampatnam, Repalle and Nagayalanka with no unreconciled cash and no unprocessed webhook older than 5 minutes.

| Id | Task | Depends on | Acceptance criteria |
| --- | --- | --- | --- |
| P2-RID-01 | Rider view under `/rider`: own batch only, stop list in village order, call and map links, COD defaulter marker, amount to collect | P1-DEL-01 | Rider A gets 403 on rider B's batch; list loads from cache with the network off |
| P2-RID-02 | Stop outcome (extends P1-DEL-04): delivered, partly rejected per line, failed with reason; signature and location photo captured and queued offline with GPS and time; cash or UPI collected; idempotent, offline queue in IndexedDB with `client_recorded_at` | RID-01 | Outcomes, signatures and photos recorded offline sync once when back online, with no duplicates and the original capture time kept |
| P2-RID-03 | Partial acceptance: rejected prepaid lines refunded automatically by the worker; rejected COD lines reduce the collectible; order becomes `partially_delivered` | RID-02, P1-PAY-04 | Rejecting 1 kg tomatoes on a prepaid order refunds exactly that line |
| P2-REC-01 | COD reconciliation: expected vs received per rider, handover record, variance alarm, slot completes only when every batch reconciles | RID-02 | Non-zero variance emails the admin; reconciliation entries audited |
| P2-REC-02 | COD failure feed: failed COD deliveries listed per customer for the admin's flagging decision (still manual) | RID-02, P1-CUS-03 | No code path sets `cod_defaulter` except the admin endpoint (test enforces it) |
| P2-CMP-01 | Complaints: photo per line within 24 h of delivery, admin approve with refund or replacement next week | P1-CAT-03, P1-PAY-04 | Complaint after 24 h rejected; approved refund lands on the original method |
| P2-SMS-01 | Remaining SMS: out for delivery with rider phone and village window, delivered with summary, refund processed, complaint resolved | P1-SMS-01, O4 | All templates approved; SMS failure ratio alarm wired |
| P2-OPS-01 | Rollout: seed villages for all towns, routes per town, worker scheduled scaling on Thursday and Friday, capacity check on the cutoff job | P1-OPS-04 | Load test at 10 times expected peak orders per minute passes with p95 under 1.5 s |
| P2-OPS-02 | **Four-town week** | All Phase 2 tasks | **Gate:** one full week across all four towns, every batch reconciled |

## Phase 3: Hardening and growth (week 16 onward)

Phase 3 has no single gate; each item ships when the owner approves it, ordered by what the first four-town weeks show.

| Id | Task | Depends on | Acceptance criteria |
| --- | --- | --- | --- |
| P3-REP-01 | Weekly report: sales by village and category, stock-outs, refunds, complaints, COD failures by village, online vs COD share | P2-OPS-02 | Admin downloads CSV and sees the same totals as the slot reconciliation |
| P3-SEC-01 | Second security review, dependency and image patch cadence, secret rotation drill | P2-OPS-02 | No open High findings; rotation completed without downtime |
| P3-I18N-01 | Telugu: translate UI strings, product names and SMS templates (Telugu DLT templates registered), native-speaker review, then turn on the English/Telugu switch; can start any time after Phase 1 | Owner decision | i18n parity check plus human review sign-off |
| P3-GRO-01 | Reorder last order, standing weekly orders, order for family | P2-OPS-02 | Rebuilt cart reprices and respects COD rules |
| P3-GRO-02 | Route optimisation for stops within a town (only if the owner confirms the need) | Owner decision | Route time measured before and after |
| P3-GRO-03 | Native wrapper decision (Capacitor or TWA for Play Store) based on PWA install rates | Owner decision | ADR recorded |

## Critical path

The pilot depends on one chain of nine steps; any slip in it moves the pilot week, while everything else in Phase 1 has slack and can be built alongside by a second Claude Code session.

```mermaid
flowchart LR
    A["Scaffold + core<br/>P0-DEV-01..04<br/>needs O6"] --> B["AWS staging<br/>P0-INF-01..05<br/>needs O1, O2"] --> C["Auth + real OTP<br/>P0-AUTH-03..06<br/>needs O4 (DLT)"] --> D["Quote + checkout<br/>P1-ORD-01..05<br/>after P1-CAT-01"]
    D --> E["Razorpay webhooks<br/>P1-PAY-01..04<br/>test keys from O5"] --> F["Packing, shorts<br/>P1-ADM-04, 05"] --> G["Manifest<br/>P1-DEL-01..04"] --> H["Prod + pen test<br/>P1-OPS-01..03<br/>needs O9"] --> I(["Pilot week<br/>P1-OPS-04<br/>needs O5 live, O7, O8"])
```
In parallel, off the critical path: catalog and media, customers and COD defaulter flags, admin shell, SMS templates, policy pages, CI hardening.

Run two Claude Code sessions in parallel from week 4: one on the chain above, one on catalog, customers, admin screens and SMS. Merge order follows the dependency column in each task table.

## Testing and go-live

The money, stock and COD rules carry the most risk, so they get table-driven tests at the service level, integration tests against a real Postgres, and an end-to-end path in Playwright; everything else gets unit tests and one happy-path end-to-end run.

| Layer | What it covers | Tool |
| --- | --- | --- |
| Unit | COD eligibility resolution, split computation, fee allocation, cutoff time maths in IST, refund caps, redaction | pytest, Vitest |
| Integration | Stock reservation races, webhook idempotency and ordering, cutoff under two workers, refresh token reuse, role enforcement per route | pytest + Postgres testcontainer |
| Contract | OpenAPI drift, generated client | CI diff |
| End-to-end | Signup with OTP, rice-only COD order, mixed split order with Razorpay test UPI and simulated webhook, defaulter forced to prepay, cutoff, packing short item refund, delivery outcome | Playwright, Pixel 5 viewport |
| Operational | Restore drill, alarm drills, load test before the four-town week | AWS, k6 |

**Go-live checklist for the pilot (P1-OPS-04):**

- [ ] Razorpay live keys in `divimart/prod/app`, live webhook registered and a Rs 1 test payment captured and refunded
- [ ] Every Phase 1 SMS template DLT-approved and sent once to a team phone from production
- [ ] Catalog, prices, stock and pilot villages loaded and checked by the owner
- [ ] Admin and delivery users created with MFA for admin
- [ ] Restore drill and alarm drills passed in the last 14 days
- [ ] Pen test with no open High or Critical findings
- [ ] Policy pages live on the production domain
- [ ] Release freeze in place for the 12 hours before Friday 5 PM IST
- [ ] Owner's go decision recorded

## Risks

The pilot date depends more on vendor approvals than on code; the first three risks below are why DLT and KYC start in weeks 1 and 2.

| Risk | Effect | Mitigation |
| --- | --- | --- |
| DLT template rejections | No OTP, so no signups | Submit templates early with exact variable formats; keep wording plain; register Telugu versions when P3-I18N-01 starts |
| Razorpay KYC delays or a website mismatch | No online payments, so no vegetables | Policy pages and matching legal name live before submission; test mode keeps development unblocked |
| Domain not bought | Blocks TLS, DLT header proof, Razorpay website review | Buy the placeholder `divimart.in` now; renaming later is a DNS and config change |
| Split payment confuses customers | Abandoned checkouts | Plain-words split summary, a "Pay all online" option, assisted orders by phone |
| Customers not home on Sunday | Prepaid perishables wasted, COD failures | Out-for-delivery SMS with window; failure counts inform the admin's manual defaulter decision. Decided by the owner: a failed delivery refunds everything prepaid in full, delivery fee included |
| Single developer cadence | Phases slip | Tasks sized as single PRs; Phase 2 and 3 scope can be cut, the Phase 1 gate cannot |
