# DiviMart technical architecture

Dec 12, 2026 · Exported from the Claude Doc https://claude.ai/artifact/C3HSZgm9kFTFUzuqwrqtDZ (the doc is the editable source; re-export after changes). Updated 2026-12-19.

## Purpose and key decisions

DiviMart runs as one Next.js PWA and one FastAPI modular monolith (API plus a worker process) on PostgreSQL, deployed as containers on AWS Mumbai (ap-south-1), with Razorpay and MSG91 as the only external services. This document is the build and provisioning source of truth for Claude Code: where it says **Decided**, the choice comes from the owner or the project instructions; where it says **Default**, it is a proposal that holds until the owner overrides it. The task-level build plan is the [implementation plan](https://claude.ai/artifact/BFXVjBLdiLxfDzkRigfitD); where the two documents overlap, they agree.

Scope is the MVP in the PRD as narrowed by the owner’s decisions: English first with an in-app English/Telugu switch, doorstep check with partial acceptance, all-inclusive pricing, split payment (online for most items, cash on delivery allowed only for rice and pulses), signature and location photo as proof of every delivery, the weekly Friday cutoff and Sunday run, the rider view, COD reconciliation and assisted ordering. Later items (standing orders, WhatsApp ordering, khata credit, referrals, demand forecast) get schema room but no build work.

| Area | Choice | Status |
| --- | --- | --- |
| Service area | Avanigadda, Nizampatnam, Repalle, Nagayalanka; pilot town Repalle (522265) | Decided (owner, Dec 13 and 19) |
| Frontend | Next.js 15+ App Router, TypeScript, Node 24, installable PWA; customer, admin and rider as route groups in one app; the browser calls the FastAPI API directly on the same origin (/api/v1), with no Next.js proxy | Decided |
| Backend | Python 3.13, FastAPI, async SQLAlchemy 2.x, Alembic, Pydantic v2; one image, two processes (`api`, `worker`) | Decided |
| Database | PostgreSQL 18 on Amazon RDS | Decided (engine, AWS); Default (version) |
| Hosting | AWS ap-south-1 (Mumbai), ECS Fargate, provisioned with Terraform | Decided (owner, Dec 13) |
| Background jobs | Postgres-backed queue (Procrastinate) in the worker process; Valkey only for rate limits and short-lived counters | Default |
| Cache / rate limits | Valkey 8 on Amazon ElastiCache (Redis-protocol compatible) | Default |
| Object storage + CDN | S3 for product images, complaint photos and proof of delivery; CloudFront for everything public | Default |
| Weekly schedule | Orders close Friday 5:00 PM IST (11:30 UTC); delivery Sunday; both admin-editable | Decided (owner, Dec 13) |
| Payments | Razorpay (UPI first) with webhook-only confirmation; “Pay all online” preselected; COD allowed only for items in `cod_eligible` categories (rice, pulses), with no amount limit; mixed carts split into an online part and a cash part | Decided (owner, Dec 13) |
| COD defaulters | Admin flags a customer manually with a reason; a flagged customer gets no COD at all; never set automatically | Decided (owner, Dec 13) |
| Delivery fee | Free when the item subtotal is Rs 300 or more; otherwise 10% of the item subtotal; fixed at checkout | Decided (owner, Dec 13) |
| Failed delivery | Everything prepaid is refunded in full, delivery fee included | Decided (owner, Dec 13) |
| Cutoff edge case | A Razorpay payment started before the cutoff but captured after it keeps its order in the closed slot | Decided (owner, Dec 13) |
| Proof of delivery | Customer or recipient signature plus a rider photo of the location (GPS, time) on every delivered stop; failed stops need a photo and reason; kept 12 months | Decided (owner, Dec 13); retention Default |
| Auth | +91 mobile as login, password (Argon2id), SMS OTP for signup and reset, 15 min access JWT, rotating opaque refresh token | Decided |
| SMS | MSG91, DLT-registered sender ID and templates; English templates first, Telugu (Unicode) when the translation ships | Decided |
| Language | English first; every string through next-intl keys from day one; English/Telugu switch built in Phase 1 and hidden until Telugu is ready | Decided (owner, Dec 13) |
| Money / time | Integer paise; UTC in storage, IST (Asia/Kolkata) for display and for the weekly schedule | Decided |
| Errors / logs | Sentry for errors, CloudWatch Logs for structured JSON logs, OpenTelemetry traces to AWS X-Ray | Default |
| Domain | `divimart.in` (available; not yet bought) | Open |

## Hosting (Decided: AWS Mumbai)

The owner chose AWS Mumbai (ap-south-1) on 13 December, after comparing it with a GCP estimate. Everything runs there on ECS Fargate, RDS PostgreSQL, ElastiCache, S3 and CloudFront, defined in Terraform. It keeps personal data in India, puts the API about 10 to 25 ms from Andhra Pradesh users instead of 60+ ms from Singapore, and gives managed Postgres with point-in-time recovery, which the payment and stock guarantees depend on.

The comparison behind the choice is kept for reference; the alternatives remain the fallback if AWS ever has to be replaced. The deciding factors are an India region for both compute and database, managed PITR backups, and private networking between the API and the database.

| Option | India region (compute + DB) | Ops effort | Approx. prod cost / month | Verdict |
| --- | --- | --- | --- | --- |
| **AWS ap-south-1: ECS Fargate + RDS + ElastiCache + S3/CloudFront** | Yes, both | Medium (Terraform does the heavy lifting) | US$180 to 280 | **Chosen.** Mature, all services in one region, clear path to scale |
| DigitalOcean Bangalore: App Platform + Managed PostgreSQL + Spaces | Yes (BLR) | Low | US$80 to 150 | Good fallback if AWS feels heavy; fewer controls (WAF, IAM granularity) |
| Vercel (Mumbai functions) + Supabase (ap-south-1) + Render worker | Mixed; worker region limited | Low to medium, three vendors | US$70 to 150 | Splits money and auth logic across vendors; rejected |
| Render or Railway | No India region (nearest Singapore) | Low | US$60 to 120 | Latency and residency; rejected |

Costs are rough estimates for the sizes in the service table below, before credits; confirm with the AWS Pricing Calculator before committing. The biggest AWS line items are Multi-AZ RDS (about 40%) and the NAT gateway; staging uses single-AZ and a NAT instance to stay near US$60.

Portability rules, so the design can move to another host without code changes:

- Both apps ship as OCI containers; nothing depends on Lambda, Vercel or other platform-specific runtimes.
- All configuration comes from environment variables (catalogue below); the app never calls an AWS secrets API directly.
- Object storage goes through an S3-compatible client with a configurable endpoint (works with DigitalOcean Spaces, Cloudflare R2, MinIO).
- Jobs live in Postgres, not in SQS, so the queue moves with the database.
- Valkey is used only through the Redis protocol; losing it degrades rate limiting to the database fallback, it never loses data.
- Terraform modules are split per concern (`network`, `database`, `cache`, `storage_cdn`, `compute`, `observability`) so a different provider replaces modules, not the app.

## System components

The browser only ever talks to one origin, CloudFront on `divimart.in`; behind it the `api` and `worker` services are the only components that read or write data, call Razorpay or send SMS.

```mermaid
flowchart TB
    subgraph Clients
        C1[Customer PWA<br/>English + Telugu switch, offline cart]
        C2[Admin console<br/>/admin, role admin]
        C3[Rider view<br/>/rider, offline queue, signature + photo]
    end
    CF[CloudFront + WAF<br/>divimart.in]
    C1 & C2 & C3 --> CF
    subgraph AWS["AWS ap-south-1 (Mumbai), private VPC"]
        S3M[(S3 media<br/>product images)]
        ALB[ALB<br/>CloudFront-only, TLS]
        WEB[web: Next.js, Node 24<br/>Fargate]
        API[api: FastAPI, Python 3.13<br/>REST /api/v1]
        WRK[worker<br/>webhooks, SMS, PDFs, cutoff]
        VK[(Valkey<br/>rate limits, OTP cooldowns)]
        PG[(PostgreSQL 18<br/>data + job queue)]
        S3P[(S3 private<br/>complaint photos, proof of delivery, PDFs)]
    end
    CF -- /media/* --> S3M
    CF -- /api/* browser calls API directly --> ALB
    CF -- pages --> ALB
    ALB --> WEB
    ALB --> API
    WEB -- SSR of public pages only --> API
    API --> PG
    API --> VK
    WRK --> PG
    WRK --> S3P
    API -- create order, verify --> RP[Razorpay]
    WRK -- refunds --> RP
    WRK -- OTP + order SMS --> MSG[MSG91]
    RP -. webhooks .-> CF
    AWS -.-> OBS[CloudWatch, X-Ray, Sentry]
```

The `api` also calls Razorpay directly to create orders and verify checkout signatures; Razorpay webhooks enter through CloudFront and the ALB like any other request, and the worker processes them. Customer, admin and rider views are route groups of the same Next.js app, separated by role checks on the server. The browser calls the API directly at /api/v1 on the same origin, which CloudFront routes to the ALB and the api service; Next.js does not proxy client calls. Next.js server components call the API over the private network (API\_INTERNAL\_URL) only to render public pages such as the catalog. Direct calls keep the offline rider view and the cart sync working from the service worker, avoid an extra hop and a second place to enforce auth, and need no CORS because the origin is shared.

## Environments and deployment topology

Three environments run the same container images and the same Terraform modules; they differ only in size, redundancy and which vendor credentials they hold. Production is the only one with Multi-AZ data, live Razorpay keys and real SMS to customers.

| Aspect | dev (laptop) | staging | prod |
| --- | --- | --- | --- |
| Runs on | Docker Compose: `api`, `worker`, `web`, `postgres:18`, `valkey:8`, MinIO | AWS ap-south-1, own VPC, single AZ for data | AWS ap-south-1, own VPC, two AZs |
| URL | `localhost:3000` (web proxies `/api` to `:8000`) | `staging.divimart.in` | `divimart.in` |
| Database | Local container, seeded with fixtures | RDS db.t4g.micro, single-AZ, 7-day backups | RDS db.t4g.small, Multi-AZ, PITR 14 days, cross-region copy |
| Compute | Hot reload (`uvicorn --reload`, `next dev`) | 1 task each for `web`, `api`, `worker` | `web` 2 to 6, `api` 2 to 6, `worker` 1 (2 before cutoff) |
| Razorpay | Test keys; webhooks via `ngrok`-style tunnel or the replay script | Test mode keys and webhook | Live keys and webhook |
| SMS | `SMS_SINK=log` (masked, never sent) | MSG91 with an allow-list of team numbers only | MSG91 to customers |
| Data | Synthetic only | Synthetic only; no production copies (DPDP) | Real personal data |
| Deploys | n/a | Every merge to `main`, automatic | Same image digest after manual approval |
| Access | Developer | Team via SSO | Owner + on-call via SSO with MFA; DB through SSM only |

```mermaid
flowchart TB
    CF[CloudFront + WAF] --> ALBA & ALBB
    subgraph VPC["VPC 10.20.0.0/16 (prod)"]
        subgraph AZA["ap-south-1a"]
            NAT[NAT gateway]
            ALBA[ALB node]
            WRK[worker x1]
            APPA[web + api]
            VKP[(Valkey primary)]
            RDSP[(RDS primary db.t4g.small)]
        end
        subgraph AZB["ap-south-1b"]
            ALBB[ALB node]
            APPB[web + api]
            RDSS[(RDS standby)]
            VKR[(Valkey replica)]
        end
        VPCE[VPC endpoints: S3, ECR, Secrets Manager, Logs]
    end
    ALBA --> APPA
    ALBB --> APPB
    WRK & APPA & APPB --> RDSP
    RDSP -. sync .-> RDSS
    NAT -. egress .-> EXT[Razorpay, MSG91]
    RDSP -. daily copy .-> BK[AWS Backup ap-south-2]
```

CloudFront reaches the ALB nodes in both zones; tasks run in private subnets and reach Razorpay and MSG91 through the NAT gateway, and AWS services through VPC endpoints. All tasks connect to the RDS primary and the Valkey primary; on a zone failure RDS promotes the standby in about one to two minutes and ECS reschedules tasks into the healthy zone. Staging uses the same layout with single-AZ data and a NAT instance.

## Services to provision

Fourteen managed services make up production, all in ap-south-1 except the global edge (CloudFront, ACM for CloudFront in us-east-1) and the two SaaS providers. Staging mirrors production at smaller sizes; dev runs on Docker Compose with sandbox credentials.

| # | Service | Purpose | Prod config | Staging config |
| --- | --- | --- | --- | --- |
| 1 | VPC | Network isolation | 10.20.0.0/16; 2 AZs (ap-south-1a, 1b); public subnets (ALB, NAT), private app subnets (ECS), private data subnets (RDS, ElastiCache); VPC endpoints for S3, ECR, Secrets Manager, CloudWatch Logs | 10.30.0.0/16, same layout; NAT instance (fck-nat t4g.nano) instead of NAT gateway |
| 2 | Amazon ECR | Container registry | Repos `divimart-api`, `divimart-web`; scan on push; keep last 30 tagged images, expire untagged after 7 days | Shared with prod (images promoted by digest) |
| 3 | ECS Fargate cluster | Runs containers (ARM64/Graviton) | Services: `web` (0.5 vCPU, 1 GB, 2 tasks, autoscale 2 to 6 on CPU 60%), `api` (0.5 vCPU, 1 GB, 2 tasks, autoscale 2 to 6), `worker` (0.25 vCPU, 0.5 GB, 1 task; 2 in the 24 h before cutoff via scheduled scaling) | All services 1 task, smallest sizes |
| 4 | Application Load Balancer | Routes to `web` and `api` | HTTPS only (ACM cert, TLS 1.2+); `/api/*` to `api` target group, default to `web`; health checks `/api/v1/healthz`, `/healthz`; idle timeout 60 s; only reachable from CloudFront (managed prefix list + secret origin header) | Same |
| 5 | Amazon RDS for PostgreSQL 18 | System of record | db.t4g.small (2 vCPU, 2 GB), Multi-AZ, gp3 50 GB autoscaling to 200 GB, encrypted (KMS), `rds.force_ssl=1`, PITR 14 days, automated backups 14 days, deletion protection on, Performance Insights 7 days; extensions `pg_trgm`, `unaccent`, `citext`, `pgcrypto` | db.t4g.micro, single-AZ, 7-day backups |
| 6 | RDS Proxy | Connection pooling for bursty API tasks | Optional at launch; enable if connections exceed 60% of `max_connections` | Off |
| 7 | Amazon ElastiCache (Valkey 8) | Rate limits, OTP cooldown counters, login lockout counters, catalog cache | cache.t4g.micro, 1 primary + 1 replica, in-transit TLS and AUTH token, no persistence needed | Single node |
| 8 | Amazon S3 | Media and backups | `divimart-prod-media-public` (product images; private bucket, served only via CloudFront OAC), `divimart-prod-media-private` (complaint photos, proof-of-delivery signatures and location photos; presigned URLs only, 5 min expiry; proof files expire after the retention setting, 12 months by default), `divimart-prod-exports` (packing lists, reports; 30-day lifecycle); all SSE-S3, versioning on, Block Public Access on | Same buckets with `staging` prefix |
| 9 | Amazon CloudFront | CDN and single origin for the browser | One distribution on `divimart.in`: `/media/*` to S3 (cache 30 days, images resized at upload so no image service needed), `/_next/static/*` cached 1 year, `/api/*` to ALB with caching disabled and all headers/cookies forwarded, default to ALB (`web`); HTTP/3, Brotli; price class 200 (includes India edges); AWS WAF attached | Same on `staging.divimart.in`, WAF in count mode |
| 10 | AWS WAF | Edge protection | AWS managed Core rule set, Known bad inputs, IP reputation; rate rule 300 requests / 5 min per IP on `/api/v1/auth/*`; Razorpay webhook path excluded from body-inspection rules | Count mode |
| 11 | Route 53 + ACM | DNS and TLS | Hosted zone `divimart.in`; ACM certs in us-east-1 (CloudFront) and ap-south-1 (ALB); CAA record for Amazon | `staging.divimart.in` in the same zone |
| 12 | AWS Secrets Manager | Secrets store | One secret per environment (`divimart/prod/app`) holding JSON keys; injected into ECS task definitions as env vars; rotation for the RDS master password | `divimart/staging/app` |
| 13 | CloudWatch + X-Ray + Sentry | Logs, metrics, alarms, traces, errors | Log groups per service, 30-day retention (90 days for `audit` stream); alarms to SNS topic `divimart-prod-alerts` (email + SMS to on-call); Sentry projects `divimart-web`, `divimart-api` | 14-day retention, alerts to email only |
| 14 | AWS Backup | Backups beyond RDS PITR | Daily RDS snapshot copied to ap-south-2 (Hyderabad), kept 35 days; monthly kept 12 months; S3 private bucket cross-region replicated to ap-south-2 | Daily only, 7 days |

External SaaS to set up alongside:

| Service | What to provision | Config |
| --- | --- | --- |
| MSG91 | Account, DLT principal entity registration (Jio/Vodafone-Idea/Airtel portal), 6-character sender ID, one DLT template per message and language | OTP and transactional route; Telugu templates sent with `unicode=1` (70 chars per segment); delivery-report webhook to `/api/v1/webhooks/msg91`; separate auth keys for staging and prod |
| Razorpay | Account with KYC, test mode for dev and staging, live mode for prod; UPI, cards, netbanking enabled | Webhook URL `https://divimart.in/api/v1/webhooks/razorpay` with its own secret; events `payment.authorized`, `payment.captured`, `payment.failed`, `order.paid`, `refund.processed`, `refund.failed`, `payment_link.paid`; auto-capture on; separate test and live keys |
| Sentry | Organization, two projects, release tracking | Data scrubbing on for `mobile`, `phone`, `otp`, `password`, `token`, `authorization`, `address` |
| GitHub | Repository, Actions, environments `staging` and `production` (production needs a manual approval) | OIDC trust to AWS IAM roles; no long-lived AWS keys in GitHub |

DLT approval can take several days per template, so register the entity and the OTP template in Phase 0, before any other build work depends on SMS.

## Repository layout

One monorepo, `divimart`, holds both apps, the infrastructure and the shared API contract. The FastAPI app owns the OpenAPI schema; the web app generates its TypeScript client from it, so the contract can never drift silently.

```text
divimart/
├── apps/
│   ├── api/                         # FastAPI service + worker (one image)
│   │   ├── pyproject.toml           # uv-managed; ruff, mypy --strict, pytest
│   │   ├── alembic/                 # migrations (one head, reviewed in PR)
│   │   ├── src/divimart/
│   │   │   ├── main.py              # API app factory
│   │   │   ├── worker.py            # Procrastinate worker + periodic tasks
│   │   │   ├── core/                # config, db session, security, errors, logging, i18n, money
│   │   │   ├── modules/
│   │   │   │   ├── auth/            # each module: router.py, schemas.py, models.py,
│   │   │   │   ├── customers/       #   service.py, repository.py, tasks.py, tests/
│   │   │   │   ├── zones/
│   │   │   │   ├── catalog/
│   │   │   │   ├── cart/
│   │   │   │   ├── slots/
│   │   │   │   ├── orders/
│   │   │   │   ├── payments/
│   │   │   │   ├── delivery/
│   │   │   │   ├── complaints/
│   │   │   │   ├── notifications/
│   │   │   │   ├── media/
│   │   │   │   └── admin/           # reports, settings, audit queries
│   │   │   └── integrations/        # razorpay.py, msg91.py, s3.py (thin, mockable clients)
│   │   └── tests/                   # integration + contract tests (testcontainers Postgres)
│   └── web/                         # Next.js PWA
│       ├── package.json             # pnpm
│       ├── next.config.ts           # output: 'standalone'
│       ├── messages/{te,en}.json    # next-intl strings; en is default; te enabled when translated
│       ├── public/manifest.webmanifest
│       └── src/
│           ├── app/
│           │   ├── [locale]/(customer)/   # home, catalog, cart, checkout, orders, account
│           │   ├── [locale]/(auth)/       # signup, login, reset
│           │   ├── [locale]/admin/        # role admin
│           │   └── [locale]/rider/        # role delivery, offline-capable
│           ├── lib/api/                   # generated client (openapi-typescript + openapi-fetch)
│           ├── lib/offline/               # IndexedDB queue for cart and rider actions
│           └── sw/                        # service worker (Serwist)
├── packages/
│   └── api-contract/openapi.json    # exported by CI from the API; source for the TS client
├── infra/
│   ├── terraform/
│   │   ├── modules/{network,database,cache,storage_cdn,compute,observability,backup}/
│   │   └── envs/{staging,prod}/     # remote state in S3 + DynamoDB lock, per env
│   └── docker/compose.dev.yml       # postgres:18, valkey:8, minio, mailpit-style SMS sink
├── docs/
│   ├── architecture.md              # this document
│   ├── adr/                         # one ADR per Default overridden or decided
│   └── runbooks/                    # cutoff failure, webhook backlog, restore, key rotation
├── .github/workflows/{ci.yml,deploy.yml}
└── CLAUDE.md                        # standards: paise, UTC, no secrets, ask before destructive ops
```

Tooling defaults: Python 3.13 with `uv`, `ruff`, `mypy --strict`, `pytest` + `pytest-asyncio` + `testcontainers`; Node 24 LTS with `pnpm`, ESLint, Prettier, Vitest, Playwright for end-to-end tests on a mobile viewport.

## Backend modules and API surface

The API is a versioned REST surface under `/api/v1`, split into fourteen modules that talk to each other only through their `service.py` functions, never through each other's tables. Every route declares its allowed roles in a dependency; a route without one fails a CI test.

### Module boundaries

| Module | Owns tables | Responsibilities | Calls |
| --- | --- | --- | --- |
| auth | `app_user` (credentials part), `otp_challenge`, `refresh_token`, `login_attempt` | Signup, login, OTP issue/verify, reset, token issue/rotate/revoke, lockout | notifications, zones |
| customers | `customer_profile`, `address` | Profile, language, address book with recipient name/phone, COD defaulter flag (set and cleared only by admins, with reason and history in cod\_flag\_event) | zones |
| zones | `service_area`, `service_waitlist` | Pincode + village lookup, route and window per village, notify-me capture | none |
| catalog | `category`, `product`, `product_variant`, `search_alias`, `stock_movement` | Bilingual catalog, COD eligibility per category with product override, MRP and price, stock and reservations, CSV bulk update, search | media |
| cart | `cart`, `cart_item` | Persistent cart, reprice on read, "order my usual" rebuild | catalog, slots |
| slots | `delivery_slot`, `schedule_setting` | Weekly calendar, open/close slot, cutoff job | orders, notifications |
| orders | `customer_order`, `order_item`, `order_event` | Checkout with split payment (online part and cash part), state machine, edit/cancel until cutoff, substitutions, assisted orders | catalog, payments, slots, customers |
| standing\_orders | `standing_order`, `standing_order_item` | The basket a customer wants every week: reminder, skip, and placing it a day before the cutoff (ADR 0007) | orders, cart, catalog, customers, slots, notifications |
| payments | `payment`, `refund`, `webhook_event`, `payment_link` | Razorpay order, signature verify, webhook processing, refunds, COD records | orders, notifications |
| delivery | `delivery_batch`, `delivery_stop`, `stop_line_outcome`, proof\_of\_delivery, `manifest_photo`, `cod_handover` | Batches per route, manifests, rider actions, proof of delivery (signature, location photo, GPS), partial acceptance, COD reconciliation, COD failure counts (information for the admin only) | orders, payments, customers |
| complaints | `complaint`, `complaint_photo` | Photo complaints within 24 h, approval, refund or replacement | payments, media |
| notifications | `notification`, `otp_hour`, `sms_template` | Template rendering per language, MSG91 sends, delivery reports | integrations.msg91 |
| media | `media_asset` | Presigned uploads, image resizing to WebP/AVIF at 3 widths | integrations.s3 |
| admin | `audit_log`, `app_setting` | Reports, settings (delivery fee threshold and percent, proof retention, Telugu switch, online checkout switch), audit queries, user/role management | all (read) |
| platform | `procrastinate_*`, `idempotency_key` | Job queue, idempotency store, health checks | none |

### API conventions

- JSON only; errors as RFC 9457 `application/problem+json` with a stable `code` (for example `slot_closed`, `out_of_stock`, `cod_not_allowed`) and a localized `title`.
- `Accept-Language: te` or `en` selects message language; product payloads always carry both `name_te` and `name_en`.
- Money fields end in `_paise` and are integers; time fields end in `_at` and are ISO 8601 UTC.
- Every unsafe request that creates money or stock effects (`POST /orders`, `POST /payments/*`, rider actions, refunds) requires an `Idempotency-Key` header (UUID v4); the response is stored for 24 h and replayed on repeat.
- Cursor pagination (`?cursor=&limit=`, max 100).
- Auth: `Authorization: Bearer <access JWT>`; refresh token only in an `HttpOnly; Secure; SameSite=Strict; Path=/api/v1/auth` cookie.

### Endpoints

| Method and path | Role | Purpose |
| --- | --- | --- |
| `GET /api/v1/zones/check?pincode=&village=` | public | Is this area served; returns town, route, delivery window |
| `POST /api/v1/zones/waitlist` | public | Notify-me capture for unserved areas |
| `POST /api/v1/auth/otp` | public | Send OTP; body `{mobile, purpose: signup or reset}` |
| `POST /api/v1/auth/otp/verify` | public | Verify OTP; returns a 10-minute single-use `verification_token` |
| `POST /api/v1/auth/signup` | public | `{verification_token, password, language, pincode}` creates the account, returns tokens |
| `POST /api/v1/auth/login` | public | `{mobile, password}`; returns access token, sets refresh cookie |
| `POST /api/v1/auth/refresh` | cookie | Rotate refresh token, new access token |
| `POST /api/v1/auth/logout` | any | Revoke the refresh token family |
| `POST /api/v1/auth/password/reset` | public | `{verification_token, new_password}`; revokes all sessions |
| `GET/PATCH /api/v1/me` | customer | Profile, language, substitution default |
| `GET/POST/PATCH/DELETE /api/v1/me/addresses[/{id}]` | customer | Address book; zone validated on save |
| `GET /api/v1/catalog/categories` | public | Category tiles |
| `GET /api/v1/catalog/products?category=&q=&cursor=` | public | Listing and bilingual search |
| `GET /api/v1/catalog/products/{slug}` | public | Product with variants, price, MRP, price per kg |
| `GET /api/v1/slots/current` | public | Open slot: cutoff, delivery date, countdown, fee rule |
| `GET/PUT /api/v1/cart` | customer | Read (repriced) and replace cart |
| `POST /api/v1/cart/reorder-last` | customer | Rebuild cart from last delivered order |
| `POST /api/v1/checkout/quote` | customer | Server-computed lines, delivery fee, online\_payable\_paise, cod\_payable\_paise and the payment options this customer may use |
| `POST /api/v1/orders` | customer | Place order `{address_id, pay`\_all\_online, substitutions}; reserves stock; confirmed at once when there is no online part, else pending\_payment |
| `GET /api/v1/orders[/{id}]` | customer | History and detail |
| `PATCH /api/v1/orders/{id}` | customer | Edit lines until cutoff |
| `POST /api/v1/orders/{id}/cancel` | customer | Cancel until cutoff |
| `POST /api/v1/payments/razorpay/order` | customer | Create Razorpay order for the online part (online\_payable\_paise) of an order in `pending_payment` |
| `POST /api/v1/payments/razorpay/verify` | customer | Verify checkout signature (UX only; does not mark paid) |
| `POST /api/v1/complaints` | customer | Complaint per line with photo ids, within 24 h of delivery |
| `POST /api/v1/media/uploads` | customer, admin | Presigned PUT for an image (riders use it for proof-of-delivery photos and signatures) |
| `POST /api/v1/webhooks/razorpay` | Razorpay (HMAC) | Payment and refund events |
| `POST /api/v1/webhooks/msg91` | MSG91 (shared secret) | SMS delivery reports |
| `GET/POST/PATCH /api/v1/admin/products`, `POST /api/v1/admin/products/import` | admin | Catalog CRUD and CSV bulk price/stock |
| `GET/PUT /api/v1/admin/schedule` | admin | Cutoff weekday/time, delivery day, route windows, holidays |
| `POST /api/v1/admin/slots/{id}/close` | admin | Manual close (same code path as the job) |
| `GET /api/v1/admin/slots/{id}/pick-list` and `/packing-slips` | admin | Aggregated pick list, per-order slips (PDF) |
| `POST /api/v1/admin/orders/{id}/short-items` | admin | Mark short lines; triggers substitution or refund |
| `POST /api/v1/admin/orders` | admin | Assisted order for a phone-in customer |
| `GET/POST /api/v1/admin/batches`, `GET /api/v1/admin/batches/{id}/manifest` | admin | Build batches per route, assign riders, manifest |
| `GET/POST /api/v1/admin/batches/{id}/reconciliation` | admin | Expected vs collected COD per rider; record handover |
| `POST /api/v1/admin/refunds`, `POST /api/v1/admin/complaints/{id}/resolve` | admin | Refunds and complaint outcomes |
| `GET/PATCH /api/v1/admin/customers/{id}` | admin | Lookup, flag or clear COD defaulter with a reason (audited, never shown to the customer) |
| `GET/PUT /api/v1/admin/settings` | admin | Delivery fee threshold (Rs 300) and percent (10%), proof retention, Telugu switch, online checkout switch |
| `GET /api/v1/admin/reports/weekly` | admin | Sales, stock-outs, complaints, COD failure by village |
| `GET /api/v1/rider/batches/current` | delivery | Own manifest only |
| `POST /api/v1/rider/stops/{id}/outcome` | delivery | Delivered or partly rejected (per line) requires a signature with signer’s name and a location photo; failed requires a location photo and reason; GPS and time recorded; COD cash or UPI collected; idempotent, accepts offline-queued submissions with `client_recorded_at` |
| `GET /api/v1/healthz`, `GET /api/v1/readyz` | none | Liveness; readiness checks DB and Valkey |

## Data model

Every order belongs to exactly one weekly `delivery_slot`, every slot produces delivery batches per route, and every order line records what was ordered, packed, accepted at the door and refunded; those quantities make partial acceptance and reconciliation exact. All primary keys are UUID v7 (time-ordered), money is `bigint` paise with non-negative checks, timestamps are `timestamptz` in UTC, and every table has `created_at` and `updated_at`.

```mermaid
erDiagram
    app_user ||--o| customer_profile : has
    app_user ||--o{ address : owns
    app_user ||--o{ refresh_token : holds
    service_area ||--o{ address : serves
    category ||--o{ product : groups
    product ||--o{ product_variant : sold_as
    product ||--o{ search_alias : found_by
    product_variant ||--o{ stock_movement : moves
    app_user ||--o| cart : has
    cart ||--o{ cart_item : contains
    product_variant ||--o{ cart_item : in
    delivery_slot ||--o{ customer_order : collects
    app_user ||--o{ customer_order : places
    customer_order ||--o{ order_item : lines
    customer_order ||--o{ order_event : history
    product_variant ||--o{ order_item : snapshot_of
    customer_order ||--o{ payment : paid_by
    payment ||--o{ refund : refunded_by
    delivery_slot ||--o{ delivery_batch : produces
    delivery_batch ||--o{ delivery_stop : stops
    customer_order ||--o| delivery_stop : delivered_at
    delivery_stop ||--o{ stop_line_outcome : per_line
    delivery_stop ||--o| proof_of_delivery : proven_by
    app_user ||--o{ cod_flag_event : flag_history
    delivery_batch ||--o| cod_handover : reconciled_by
    customer_order ||--o{ complaint : about
    complaint ||--o{ complaint_photo : evidence
```

### Core tables (DDL sketch)

The sketch fixes the columns and constraints that carry business rules; Alembic migrations add indexes on every foreign key and on the lookups the endpoints use.

```sql
CREATE TYPE user_role AS ENUM ('customer','admin','delivery');
CREATE TYPE payment_method AS ENUM ('razorpay','cod');
CREATE TYPE order_status AS ENUM ('pending_payment','confirmed','payment_expired','cancelled',
  'locked','packed','out_for_delivery','delivered','partially_delivered','failed');

CREATE TABLE app_user (
  id uuid PRIMARY KEY,
  mobile_e164 text NOT NULL UNIQUE CHECK (mobile_e164 ~ '^\+91[6-9][0-9]{9}$'),
  password_hash text NOT NULL,                 -- argon2id encoded string
  role user_role NOT NULL DEFAULT 'customer',
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','locked','disabled','deleted')),
  mobile_verified_at timestamptz NOT NULL,
  locked_until timestamptz,
  language text NOT NULL DEFAULT 'en' CHECK (language IN ('en','te')),
  -- COD defaulter flag: customer_profile.cod_defaulter, set only by the admin endpoint (history: cod_flag_event)
  cod_failure_count int NOT NULL DEFAULT 0     -- information for the admin; never blocks COD by itself
);

CREATE TABLE otp_challenge (
  id uuid PRIMARY KEY,
  mobile_e164 text NOT NULL,
  purpose text NOT NULL CHECK (purpose IN ('signup','reset')),
  otp_hash text NOT NULL,                      -- HMAC-SHA256(OTP_PEPPER, challenge_id || otp)
  expires_at timestamptz NOT NULL,             -- now() + 5 min
  attempts int NOT NULL DEFAULT 0,             -- max 5
  consumed_at timestamptz,
  requester_ip inet NOT NULL
);

CREATE TABLE refresh_token (
  id uuid PRIMARY KEY,
  user_id uuid NOT NULL REFERENCES app_user(id),
  family_id uuid NOT NULL,                     -- reuse of a rotated token revokes the family
  token_hash text NOT NULL UNIQUE,             -- SHA-256 of the opaque token
  expires_at timestamptz NOT NULL,             -- 30 days
  rotated_at timestamptz, revoked_at timestamptz,
  user_agent text, ip inet
);

CREATE TABLE service_area (
  id uuid PRIMARY KEY,
  pincode char(6) NOT NULL,
  village_te text NOT NULL, village_en text NOT NULL,
  town text NOT NULL CHECK (town IN ('Avanigadda','Nizampatnam','Repalle','Nagayalanka')),
  route_code text NOT NULL,                    -- delivery route the village belongs to
  window_start time NOT NULL, window_end time NOT NULL,  -- IST window on delivery day
  active boolean NOT NULL DEFAULT true,
  UNIQUE (pincode, village_en)
);

CREATE TABLE address (
  id uuid PRIMARY KEY,
  user_id uuid NOT NULL REFERENCES app_user(id),
  service_area_id uuid NOT NULL REFERENCES service_area(id),
  recipient_name text NOT NULL,
  recipient_mobile_e164 text NOT NULL,         -- may differ from the account holder (order for family)
  line1 text NOT NULL, landmark text, geo_lat numeric(9,6), geo_lng numeric(9,6),
  is_default boolean NOT NULL DEFAULT false, deleted_at timestamptz
);

CREATE TABLE product (
  id uuid PRIMARY KEY,
  category_id uuid NOT NULL REFERENCES category(id),
  slug text NOT NULL UNIQUE,
  name_te text NOT NULL, name_en text NOT NULL,
  image_asset_id uuid REFERENCES media_asset(id),
  cod_eligible_override boolean,               -- null = inherit category.cod_eligible (true for Rice, Pulses)
  active boolean NOT NULL DEFAULT false
);

CREATE TABLE product_variant (
  id uuid PRIMARY KEY,
  product_id uuid NOT NULL REFERENCES product(id),
  sku text NOT NULL UNIQUE,
  pack_label_te text NOT NULL, pack_label_en text NOT NULL,   -- '25 kg bag'
  unit text NOT NULL CHECK (unit IN ('g','kg','ml','l','piece','dozen')),
  pack_qty numeric(10,3) NOT NULL CHECK (pack_qty > 0),
  mrp_paise bigint NOT NULL CHECK (mrp_paise > 0),
  price_paise bigint NOT NULL CHECK (price_paise > 0 AND price_paise <= mrp_paise),  -- all-inclusive, never above MRP
  stock_qty int NOT NULL CHECK (stock_qty >= 0),
  reserved_qty int NOT NULL DEFAULT 0 CHECK (reserved_qty >= 0 AND reserved_qty <= stock_qty),
  active boolean NOT NULL DEFAULT true
);

CREATE TABLE delivery_slot (
  id uuid PRIMARY KEY,
  week_start date NOT NULL UNIQUE,             -- Monday, IST
  cutoff_at timestamptz NOT NULL,
  delivery_date date NOT NULL,
  status text NOT NULL CHECK (status IN ('scheduled','open','closed','dispatched','completed')),
  closed_at timestamptz
);
CREATE UNIQUE INDEX one_open_slot ON delivery_slot ((true)) WHERE status = 'open';

CREATE TABLE customer_order (
  id uuid PRIMARY KEY,
  order_number text NOT NULL UNIQUE,           -- human code, e.g. DM-2612-00042
  user_id uuid NOT NULL REFERENCES app_user(id),
  slot_id uuid NOT NULL REFERENCES delivery_slot(id),
  placed_by_staff_id uuid REFERENCES app_user(id),   -- assisted orders
  channel text NOT NULL DEFAULT 'app' CHECK (channel IN ('app','phone')),
  status order_status NOT NULL,
  pay_all_online boolean NOT NULL DEFAULT true, -- preselected at checkout; forced true for COD defaulters
  address_snapshot jsonb NOT NULL,             -- recipient, line1, landmark, village, pincode, route
  subtotal_paise bigint NOT NULL CHECK (subtotal_paise >= 0),
  delivery_fee_paise bigint NOT NULL DEFAULT 0 CHECK (delivery_fee_paise >= 0),  -- 0 if subtotal >= Rs 300, else 10% (half up), fixed at checkout
  total_paise bigint NOT NULL CHECK (total_paise = subtotal_paise + delivery_fee_paise),
  online_payable_paise bigint NOT NULL CHECK (online_payable_paise >= 0),  -- non-COD lines + fee (when > 0), or everything if pay_all_online
  cod_payable_paise bigint NOT NULL CHECK (cod_payable_paise >= 0),        -- COD-eligible lines, collected at the door
  CHECK (online_payable_paise + cod_payable_paise = total_paise),
  payable_paise bigint NOT NULL CHECK (payable_paise >= 0),  -- after short items and door rejections
  payment_expires_at timestamptz,              -- razorpay pending orders: now() + 15 min
  version int NOT NULL DEFAULT 1               -- optimistic locking for edits
);

CREATE TABLE order_item (
  id uuid PRIMARY KEY,
  order_id uuid NOT NULL REFERENCES customer_order(id),
  variant_id uuid NOT NULL REFERENCES product_variant(id),
  name_te text NOT NULL, name_en text NOT NULL, pack_label_en text NOT NULL,  -- snapshots
  unit_price_paise bigint NOT NULL CHECK (unit_price_paise > 0),
  mrp_paise bigint NOT NULL,
  cod_eligible boolean NOT NULL,                -- resolved from category/product at order time
  ordered_qty int NOT NULL CHECK (ordered_qty > 0),
  packed_qty int CHECK (packed_qty BETWEEN 0 AND ordered_qty),
  accepted_qty int CHECK (accepted_qty BETWEEN 0 AND packed_qty),
  substitution_pref text NOT NULL CHECK (substitution_pref IN ('replace_similar','refund')),
  substitute_for_item_id uuid REFERENCES order_item(id)
);

CREATE TABLE payment (
  id uuid PRIMARY KEY,
  order_id uuid NOT NULL REFERENCES customer_order(id),
  method payment_method NOT NULL,              -- up to two per order: razorpay (online part), cod (cash part)
  status text NOT NULL CHECK (status IN ('created','authorized','captured','failed',
                                         'cod_pending','cod_collected','cod_failed')),
  amount_paise bigint NOT NULL CHECK (amount_paise >= 0),
  razorpay_order_id text UNIQUE, razorpay_payment_id text UNIQUE,
  cod_collected_paise bigint, cod_mode text CHECK (cod_mode IN ('cash','upi')),
  collected_by_id uuid REFERENCES app_user(id), captured_at timestamptz
);

CREATE TABLE refund (
  id uuid PRIMARY KEY,
  payment_id uuid NOT NULL REFERENCES payment(id),
  amount_paise bigint NOT NULL CHECK (amount_paise > 0),
  reason text NOT NULL CHECK (reason IN ('short_item','door_rejection','complaint','cancellation','edit','failed_delivery')),
  destination text NOT NULL CHECK (destination IN ('source','upi_id')),  -- COD refunds go to a UPI ID
  upi_vpa text, razorpay_refund_id text UNIQUE,
  status text NOT NULL CHECK (status IN ('requested','processing','processed','failed')),
  idempotency_key text NOT NULL UNIQUE, requested_by_id uuid REFERENCES app_user(id)
);

CREATE TABLE webhook_event (
  id uuid PRIMARY KEY,
  provider text NOT NULL CHECK (provider IN ('razorpay','msg91')),
  event_id text NOT NULL,                      -- x-razorpay-event-id header
  event_type text NOT NULL,
  payload jsonb NOT NULL,
  received_at timestamptz NOT NULL DEFAULT now(),
  processed_at timestamptz, attempts int NOT NULL DEFAULT 0, last_error text,
  UNIQUE (provider, event_id)
);

CREATE TABLE delivery_batch (
  id uuid PRIMARY KEY,
  slot_id uuid NOT NULL REFERENCES delivery_slot(id),
  route_code text NOT NULL,
  rider_id uuid REFERENCES app_user(id),
  status text NOT NULL CHECK (status IN ('planned','out','returned','reconciled')),
  UNIQUE (slot_id, route_code)
);

CREATE TABLE delivery_stop (
  id uuid PRIMARY KEY,
  batch_id uuid NOT NULL REFERENCES delivery_batch(id),
  order_id uuid NOT NULL UNIQUE REFERENCES customer_order(id),
  sequence int NOT NULL,
  status text NOT NULL CHECK (status IN ('pending','delivered','partially_delivered','failed')),
  failure_reason text, cod_due_paise bigint NOT NULL DEFAULT 0, cod_collected_paise bigint,
  client_recorded_at timestamptz, server_recorded_at timestamptz,
  UNIQUE (batch_id, sequence)
);

CREATE TABLE proof_of_delivery (
  id uuid PRIMARY KEY,
  stop_id uuid NOT NULL UNIQUE REFERENCES delivery_stop(id),
  outcome text NOT NULL CHECK (outcome IN ('delivered','partially_delivered','failed')),
  signer_name text,                            -- required unless failed
  signature_s3_key text,                       -- private bucket; required unless failed
  location_photo_s3_key text NOT NULL,         -- EXIF stripped
  gps_lat numeric(9,6), gps_lng numeric(9,6), gps_accuracy_m numeric(7,1),
  distance_from_address_m numeric(9,1),        -- flagged for review over 200 m
  rider_id uuid NOT NULL REFERENCES app_user(id),
  captured_at timestamptz NOT NULL,            -- phone time; server_received_at kept separately
  server_received_at timestamptz NOT NULL DEFAULT now(),
  delete_after timestamptz NOT NULL,           -- captured_at + retention (12 months), extended while a dispute is open
  CHECK (outcome = 'failed' OR (signer_name IS NOT NULL AND signature_s3_key IS NOT NULL))
);

CREATE TABLE cod_handover (
  id uuid PRIMARY KEY,
  batch_id uuid NOT NULL UNIQUE REFERENCES delivery_batch(id),
  expected_paise bigint NOT NULL, cash_received_paise bigint NOT NULL, upi_received_paise bigint NOT NULL,
  variance_paise bigint GENERATED ALWAYS AS
    (cash_received_paise + upi_received_paise - expected_paise) STORED,
  received_by_id uuid NOT NULL REFERENCES app_user(id), note text
);

CREATE TABLE audit_log (
  id uuid PRIMARY KEY,
  actor_id uuid REFERENCES app_user(id), actor_role user_role,
  action text NOT NULL, entity text NOT NULL, entity_id uuid,
  before jsonb, after jsonb, request_id text, ip inet,
  at timestamptz NOT NULL DEFAULT now()
);  -- app DB role has INSERT + SELECT only on audit_log
```

Remaining tables follow the same rules: `customer_profile` (substitution default, consent version and timestamp, cod\_defaulter flag), `category` (bilingual names, sort order, cod\_eligible: true only for Rice and Pulses), `search_alias` (alias text with a `pg_trgm` GIN index, e.g. "biyyam", "kandi pappu"), `stock_movement` (append-only ledger: receive, reserve, release, pack, adjust), `cart` and `cart_item`, `order_event` (status transitions with actor), `payment_link`, `stop_line_outcome` (per line: accepted qty, rejected qty, reason), `complaint` and `complaint_photo` (line, reason, S3 key, status, resolution), `notification` (template key, language, MSG91 request id, status; never the OTP text), `sms_template` (key, language, DLT template id), `media_asset`, `service_waitlist`, `schedule_setting`, `app_setting`, `idempotency_key`, `login_attempt`, cod\_flag\_event (flag set or cleared, reason required, actor, time).

### Order state machine

```mermaid
stateDiagram-v2
    [*] --> pending_payment: order has an online part
    [*] --> confirmed: cash-only order (rice and pulses)
    pending_payment --> confirmed: webhook payment.captured or order.paid
    pending_payment --> payment_expired: 15 min without webhook, stock released
    confirmed --> cancelled: before cutoff, refund if paid
    confirmed --> locked: slot cutoff
    locked --> packed: packing done, short items resolved
    packed --> out_for_delivery: batch dispatched
    out_for_delivery --> delivered: all lines accepted
    out_for_delivery --> partially_delivered: some lines rejected at the door
    out_for_delivery --> failed: not home or refused, prepaid refunded in full incl. fee
    delivered --> [*]
    partially_delivered --> [*]
    failed --> [*]
```

Stock rule: placing an order runs `UPDATE product_variant SET reserved_qty = reserved_qty + :q WHERE id = :id AND stock_qty - reserved_qty >= :q` per line inside one transaction; zero rows updated aborts with `out_of_stock`. Packing turns reservations into stock decrements; cancel and expiry release them. Every change also writes a `stock_movement` row.

## Key sequences

Five flows carry money, identity and the weekly loop; each one below is the contract the implementation and its integration tests must follow.

### Signup with OTP

The OTP is generated and hashed by DiviMart, and MSG91 only delivers the text, so verification never depends on the SMS vendor and the code never appears in logs.

```mermaid
sequenceDiagram
    autonumber
    actor C as Customer (PWA)
    participant API as FastAPI
    participant R as Valkey
    participant DB as Postgres
    participant Q as Worker
    participant M as MSG91
    C->>API: GET /zones/check?pincode=521121&village=...
    API->>DB: lookup active service_area
    API-->>C: served, route, delivery window
    C->>API: POST /auth/otp {mobile, purpose: signup}
    API->>R: check limits (1 per 45 s, 5 per hour per mobile; 20 per hour per IP)
    alt limit exceeded
        API-->>C: 429 otp_rate_limited (retry_after)
    end
    API->>DB: mobile already registered?
    Note over API: Same 202 response either way (no account enumeration). Registered number gets no SMS for signup.
    API->>DB: INSERT otp_challenge (otp_hash = HMAC(pepper, id||otp), expires 5 min)
    API->>Q: enqueue send_sms(template=otp, lang, challenge_id) in same transaction
    API-->>C: 202 {challenge_id, resend_after: 45}
    Q->>M: POST /api/v5/flow (DLT template, unicode=1 for Telugu)
    M-->>C: SMS with 6-digit OTP
    C->>API: POST /auth/otp/verify {challenge_id, otp}
    API->>DB: SELECT ... FOR UPDATE; attempts < 5 and not expired?
    alt wrong OTP
        API->>DB: attempts + 1
        API-->>C: 400 otp_invalid (attempts_left)
    else correct
        API->>DB: consumed_at = now()
        API-->>C: verification_token (signed, 10 min, single use, bound to mobile + purpose)
    end
    C->>API: POST /auth/signup {verification_token, password, language}
    API->>API: check password policy and breached list, hash Argon2id
    API->>DB: INSERT app_user (mobile_verified_at), customer_profile, refresh_token family
    API-->>C: access JWT (15 min) + Set-Cookie refresh (30 days, HttpOnly)
```

Password reset is the same flow with `purpose=reset`, ending in `POST /auth/password/reset`, which revokes every refresh token family for the user.

### Checkout with Razorpay

The client's success callback only improves the UX; the order becomes `confirmed` solely when a verified webhook arrives.

```mermaid
sequenceDiagram
    autonumber
    actor C as Customer (PWA)
    participant API as FastAPI
    participant DB as Postgres
    participant RP as Razorpay
    participant Q as Worker
    C->>API: POST /checkout/quote
    API->>DB: reprice cart, zone, open slot, fee rule
    API-->>C: totals in paise
    C->>API: POST /orders {address_id, pay_all_online} + Idempotency-Key (online part > 0)
    API->>DB: BEGIN; slot open?; reserve stock per line; INSERT order (pending_payment, expires 15 min), items with price snapshots; COMMIT
    API->>RP: POST /v1/orders {amount: online_payable_paise, currency: INR, receipt: order_number, notes: {order_id}}
    RP-->>API: razorpay_order_id
    API->>DB: INSERT payment (created, razorpay_order_id)
    API-->>C: {razorpay_order_id, key_id, amount}
    C->>RP: Checkout (UPI intent first)
    RP-->>C: razorpay_payment_id, razorpay_signature
    C->>API: POST /payments/razorpay/verify
    API->>API: HMAC-SHA256(key_secret, order_id|payment_id) == signature?
    API-->>C: "Payment received, confirming" (order still pending_payment)
    RP->>API: webhook payment.captured
    Note over API,Q: see Webhook handling
    Q->>DB: order confirmed, payment captured
    Q->>C: SMS order confirmed (via MSG91)
    alt no webhook within 15 min
        Q->>RP: GET /v1/orders/{id}/payments (reconcile once)
        Q->>DB: still unpaid: payment_expired, release stock
    end
```

### Checkout split rule (online part and cash part)

Each line carries `cod_eligible`, resolved at order time from its category (Rice and Pulses are eligible) with a product-level override. The server computes `online_payable_paise` from the non-eligible lines plus the delivery fee when the online part is above zero, and `cod_payable_paise` from the eligible lines; a COD defaulter or a customer who keeps “Pay all online” (preselected) has everything in the online part. An order with an online part follows the Razorpay sequence above; a cash-only order is confirmed at once.

```mermaid
sequenceDiagram
    autonumber
    actor C as Customer (PWA)
    participant API as FastAPI
    participant DB as Postgres
    participant Q as Worker
    C->>API: POST /checkout/quote
    API->>DB: reprice lines, resolve cod_eligible, defaulter flag, fee (free from Rs 300, else 10%)
    API-->>C: online_payable_paise, cod_payable_paise, allowed options ("Pay Rs 240 now, Rs 560 in cash on Sunday")
    C->>API: POST /orders {pay_all_online: false} + Idempotency-Key
    API->>DB: defaulter? force pay_all_online; recompute split server-side (client amounts ignored)
    alt online part > 0
        API->>DB: BEGIN; reserve stock; INSERT order (pending_payment, expires 15 min), payment razorpay (created), payment cod (cod_pending) if cash part > 0; COMMIT
        API-->>C: create Razorpay order for online_payable_paise (see Razorpay sequence)
    else cash only (rice and pulses, non-defaulter)
        API->>DB: BEGIN; reserve stock; INSERT order (confirmed), payment cod (cod_pending); enqueue SMS; COMMIT
        API-->>C: 201 order confirmed, pay cash on Sunday
        Q->>C: SMS order confirmed
    end
```

### Webhook handling

Every webhook is verified on the raw body, stored once, acknowledged fast, and processed by the worker; duplicates are no-ops by construction.

```mermaid
sequenceDiagram
    autonumber
    participant RP as Razorpay
    participant API as FastAPI
    participant DB as Postgres
    participant Q as Worker
    RP->>API: POST /webhooks/razorpay (X-Razorpay-Signature, x-razorpay-event-id)
    API->>API: HMAC-SHA256(RAZORPAY_WEBHOOK_SECRET, raw body) constant-time compare
    alt bad signature
        API-->>RP: 400 (logged, alert if > 5 per 10 min)
    end
    API->>DB: INSERT webhook_event ON CONFLICT (provider, event_id) DO NOTHING
    API->>Q: enqueue process_webhook(event_row_id) in same transaction (only if inserted)
    API-->>RP: 200 within 1 s
    Q->>DB: BEGIN; lock payment row by razorpay_order_id FOR UPDATE
    alt payment.captured or order.paid
        Q->>DB: amount == payment.amount_paise? else flag mismatch, alert, stop
        Q->>DB: payment captured; order pending_payment -> confirmed (no-op if already confirmed)
        Q->>DB: payment started before cutoff but captured after it: confirm into the closed slot, regenerate pick list; order already payment_expired: re-reserve stock or auto-refund
    else payment.failed
        Q->>DB: payment failed (order stays pending until expiry, customer may retry)
    else refund.processed / refund.failed
        Q->>DB: refund status update, notify customer
    end
    Q->>DB: webhook_event.processed_at = now(); COMMIT
    Note over Q: Failure: retry with backoff (5 attempts), then dead-letter alert
```

### Weekly cutoff and delivery run

The cutoff is data, not cron: each slot’s `cutoff_at` is Friday 5:00 PM IST (11:30 UTC) from `schedule_setting`, and a worker task runs every minute and closes any open slot whose `cutoff_at` has passed, under a Postgres advisory lock, so a missed tick or a duplicate worker is harmless. Orders whose Razorpay payment started before the cutoff stay in `pending_payment` until their own 15-minute window ends and join the closed slot if they confirm. Delivery runs on Sunday, and every delivered stop needs a signature and a location photo.

```mermaid
sequenceDiagram
    autonumber
    participant Q as Worker (every minute)
    participant DB as Postgres
    actor A as Admin
    actor RD as Rider (PWA)
    participant S3 as S3 private
    participant RP as Razorpay
    participant M as MSG91
    Q->>DB: pg_try_advisory_lock(cutoff); slot open and cutoff_at (Fri 17:00 IST) <= now()?
    Q->>DB: BEGIN; slot closed; confirmed orders -> locked; next slot open; new orders rejected for this slot; COMMIT
    Note over Q,DB: pending_payment orders started before cutoff keep their 15-min window; if captured they join the slot and the pick list is regenerated
    Q->>DB: generate pick list and packing slips (PDF to S3 exports)
    A->>DB: review book, POST /admin/orders/{id}/short-items
    alt substitution_pref = replace_similar and stock exists
        DB->>DB: add substitute line at <= original price
    else refund
        A->>RP: refund short amount (online part) / reduce cod_payable (cash part)
    end
    A->>DB: orders packed (Saturday); build batches per route_code, assign riders, sequence stops
    DB->>M: Sunday out-for-delivery SMS with rider phone and village window
    RD->>DB: GET /rider/batches/current (cached offline)
    loop each stop
        RD->>S3: presigned PUT signature image and location photo
        RD->>DB: POST /rider/stops/{id}/outcome (delivered / partly rejected per line / failed) + signer name, GPS, time, COD cash or UPI + Idempotency-Key
        DB->>DB: delivered needs signature + photo, failed needs photo + reason; accepted_qty and payable recomputed; COD collected
        alt failed
            DB->>RP: refund everything prepaid incl. delivery fee (worker)
            DB->>DB: cod_failure_count +1 (information only; admin decides any defaulter flag)
        else partly rejected
            DB->>RP: refund rejected prepaid lines (worker)
        end
    end
    A->>DB: POST /admin/batches/{id}/reconciliation (cash + UPI received)
    DB-->>A: variance per rider; slot completed when every batch reconciled
```

## Environment variable catalogue

Every runtime setting is an environment variable validated at boot by a Pydantic `Settings` class (API) or a Zod schema (web); a missing or malformed required value stops the process before it serves traffic. Secret values live only in Secrets Manager (prod, staging) or an untracked `.env.local` (dev); the repo carries `.env.example` with names and no values.

### API and worker (`apps/api`)

| Variable | Secret | Example / default | Notes |
| --- | --- | --- | --- |
| `APP_ENV` | no | `dev`, `staging`, `prod` | Drives safety switches (e.g. SMS sink in dev) |
| `APP_BASE_URL` | no | `https://divimart.in` | Used in SMS links and CORS |
| `LOG_LEVEL` | no | `INFO` | JSON logs always |
| `DATABASE_URL` | yes | `postgresql+asyncpg://divimart_app:...@host:5432/divimart?ssl=require` | App role: DML only, no DDL |
| `DATABASE_MIGRATION_URL` | yes | same host, `divimart_owner` role | Used only by the migration task |
| `DATABASE_POOL_SIZE` / `DATABASE_MAX_OVERFLOW` | no | `10` / `5` | Per task |
| `REDIS_URL` | yes | `rediss://:token@host:6379/0` | Valkey with TLS |
| `JWT_PRIVATE_KEY` / `JWT_PUBLIC_KEY` | yes / no | Ed25519 PEM | EdDSA signing; `kid` header supports rotation |
| `JWT_ACCESS_TTL_SECONDS` | no | `900` | 15 min |
| `REFRESH_TOKEN_TTL_DAYS` | no | `30` | Rotating, reuse detection |
| `OTP_PEPPER` | yes | 32 random bytes, base64 | HMAC key for OTP hashes |
| `VERIFICATION_TOKEN_SECRET` | yes | 32 random bytes | Signs post-OTP tokens |
| `OTP_TTL_SECONDS` / `OTP_MAX_ATTEMPTS` / `OTP_RESEND_COOLDOWN_SECONDS` | no | `300` / `5` / `45` | Defaults from the write-up |
| `LOGIN_MAX_FAILURES` / `LOGIN_LOCKOUT_MINUTES` | no | `5` / `15` | Per mobile; IP limit separate |
| `MSG91_AUTH_KEY` | yes |  | Separate per environment |
| `MSG91_SENDER_ID` | no | 6 letters, DLT-approved |  |
| `MSG91_TEMPLATE_IDS` | no | JSON map `{"otp.te": "...", "otp.en": "...", "order_confirmed.te": "..."}` | One DLT template per message and language |
| `MSG91_WEBHOOK_TOKEN` | yes | random | Shared secret in the DLR callback URL |
| `SMS_SINK` | no | `log` (dev only), `msg91` | `log` writes masked SMS to a local file; refused when `APP_ENV=prod` |
| `RAZORPAY_KEY_ID` | no | `rzp_test_...` / `rzp_live_...` | Also sent to the client |
| `RAZORPAY_KEY_SECRET` | yes |  | Server only |
| `RAZORPAY_WEBHOOK_SECRET` | yes |  | Differs from key secret |
| `PAYMENT_PENDING_TTL_MINUTES` | no | `15` | Unpaid online orders expire after this |
| `S3_ENDPOINT_URL` | no | empty on AWS; `http://minio:9000` in dev | Portability |
| `S3_REGION` | no | `ap-south-1` |  |
| `S3_BUCKET_PUBLIC_MEDIA` / `S3_BUCKET_PRIVATE_MEDIA` / `S3_BUCKET_EXPORTS` | no | `divimart-prod-media-public` etc. |  |
| `MEDIA_PUBLIC_BASE_URL` | no | `https://divimart.in/media` | CloudFront path |
| `BUSINESS_TIMEZONE` | no | `Asia/Kolkata` | Schedule and display only |
| `DELIVERY_FEE_FREE_THRESHOLD_PAISE` | no | `30000` (Rs 300) | Decided; seeds the admin setting |
| `DELIVERY_FEE_PERCENT` | no | `10 (percent of item subtotal, rounded half up)` | Decided; seeds the admin setting. There is no COD amount cap |
| `SUPPORT_PHONE_E164` / `SUPPORT_WHATSAPP_E164` | no |  | Shown on every order screen |
| `SENTRY_DSN` | no |  | `send_default_pii=False` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | no | `http://localhost:4317` (ADOT sidecar) | Traces to X-Ray |
| `CORS_ALLOWED_ORIGINS` | no | `https://divimart.in` | Same-origin in prod; dev adds `http://localhost:3000` |
| `TRUSTED_PROXY_HOPS` | no | `2` | CloudFront + ALB, for client IP in rate limits |
| `CLOUDFRONT_ORIGIN_SECRET` | yes | random | ALB rejects requests without this header |
| SCHEDULE\_DEFAULT\_CUTOFF / SCHEDULE\_DEFAULT\_DELIVERY\_DAY | no | FRI 17:00 / SUN | IST; seeds schedule\_setting, admin-editable |
| POD\_RETENTION\_DAYS | no | 365 | Proof-of-delivery files deleted after this; admin setting overrides; open disputes keep them longer |
| POD\_GPS\_FLAG\_METERS | no | 200 | Location photo GPS farther than this from the address is flagged for admin review |
| COD\_ELIGIBLE\_CATEGORY\_SLUGS | no | rice,pulses | Seed only: sets category.cod\_eligible in the first migration; afterwards the category flag is the source of truth |

### Web (`apps/web`)

| Variable | Exposed to browser | Example | Notes |
| --- | --- | --- | --- |
| `NEXT_PUBLIC_APP_ENV` | yes | `prod` | Banner on non-prod |
| `NEXT_PUBLIC_API_BASE_PATH` | yes | `/api/v1` | Same origin via CloudFront |
| `API_INTERNAL_URL` | no | `http://api.divimart.local:8000` | Server components call the API over Cloud Map service discovery |
| `NEXT_PUBLIC_RAZORPAY_KEY_ID` | yes | `rzp_live_...` | Public key only |
| `NEXT_PUBLIC_DEFAULT_LOCALE` | yes | `en` |  |
| `NEXT_PUBLIC_MEDIA_BASE_URL` | yes | `/media` |  |
| `NEXT_PUBLIC_SENTRY_DSN` | yes |  | Browser errors, PII scrubbed |
| `SENTRY_AUTH_TOKEN` | no (CI only) |  | Source map upload in CI |
| `NEXT_PUBLIC_SUPPORT_PHONE` / `NEXT_PUBLIC_SUPPORT_WHATSAPP` | yes |  |  |

### CI/CD (GitHub Actions)

| Variable | Where | Notes |
| --- | --- | --- |
| `AWS_ROLE_ARN_STAGING` / `AWS_ROLE_ARN_PROD` | GitHub environment variables | Assumed via OIDC; no access keys |
| `AWS_REGION` | repo variable | `ap-south-1` |
| `ECR_REGISTRY` | repo variable | Account registry URL |
| `SENTRY_AUTH_TOKEN` | GitHub environment secret | Releases and source maps |
| `TF_STATE_BUCKET` / `TF_LOCK_TABLE` | repo variable | Per-environment state keys |

## CI/CD

Every merge to `main` builds one immutable image per app, deploys it to staging automatically, and promotes the same image digest to production after a manual approval. Nothing is rebuilt between staging and production.

**Pull request checks (`ci.yml`)**, all required before merge:

1. API: `ruff check`, `ruff format --check`, `mypy --strict`, `pytest` against a Postgres 18 testcontainer (unit + integration), coverage gate 80% on `modules/payments`, `modules/orders`, `modules/auth`.
2. Migrations: `alembic upgrade head` on an empty DB, then `alembic check` (models match migrations), then downgrade one step and up again.
3. Contract: export `openapi.json`, regenerate the TS client, fail if `packages/api-contract` or `apps/web/src/lib/api` differ from the committed files.
4. Web: ESLint, `tsc --noEmit`, Vitest, `next build`, bundle-size check (home route JS under 200 KB gzipped), i18n check (every key present in `te.json` and `en.json`).
5. End-to-end: Playwright on a Pixel 5 viewport against Docker Compose (signup with SMS sink, COD order, Razorpay test-mode order with a simulated webhook, rider marks delivered).
6. Security: `pip-audit`, `pnpm audit --prod`, Gitleaks secret scan, Trivy image scan (fail on HIGH/CRITICAL with a fix available), Terraform `fmt`, `validate`, `tflint` and `checkov`.

**Deploy (`deploy.yml`)** on merge to `main`:

1. Build ARM64 images `divimart-api:<git-sha>` and `divimart-web:<git-sha>`, push to ECR, record digests.
2. `terraform plan` for staging; apply automatically only if the plan touches no stateful resource (RDS, S3, ElastiCache); otherwise pause for approval.
3. Run migrations as a one-off ECS task (`alembic upgrade head`) with the migration role.
4. Update ECS services (`api`, `worker`, `web`) with rolling deploy, minimum healthy 100%, circuit breaker with automatic rollback.
5. Smoke tests against staging: `/api/v1/readyz`, catalog read, OTP to a test number via sandbox.
6. Production: GitHub environment approval, then steps 2 to 5 with the same digests. Sentry release created and source maps uploaded.

Migration rules: expand-then-contract only (add nullable column, backfill in a job, then enforce), never a destructive migration in the same release as the code that stops using the column, and no table drop or column drop without the owner's explicit approval, per project standards. Rollback is a redeploy of the previous digest; because migrations are backward compatible for one release, rollback never needs a down-migration.

Release freeze: no production deploys in the 12 hours before the Friday 5:00 PM IST cutoff unless it is a fix for that cutoff.

## Security

The server is the only authority on identity, price, stock and payment status; every control below exists to keep it that way, and the target is OWASP ASVS Level 2 with an external pen test before the Phase 1 pilot.

| Area | Control |
| --- | --- |
| Passwords | Argon2id (`argon2-cffi`, memory 64 MiB, time 3, parallelism 1; rehash on login when parameters change); minimum 8 characters, checked against a bundled top-100k breached list; no composition rules |
| OTP | 6 digits from `secrets`; HMAC-SHA256 with `OTP_PEPPER` at rest; 5 min expiry; 5 attempts; 45 s resend cooldown; 5 per hour per mobile, 20 per hour per IP; global SMS budget alarm (SMS pumping) at 3x the 7-day hourly average |
| Login | 5 failures per mobile lock 15 min; IP limit 30 per 15 min; generic error message; lockout and unlock audited |
| Tokens | Access: EdDSA JWT, 15 min, claims `sub`, `role`, `sid`, `kid`; Refresh: opaque 256-bit, stored as SHA-256, rotated on every use, reuse of a rotated token revokes the whole family and forces login |
| Authorization | FastAPI dependency `require_roles(...)` on every route (CI test enumerates routes); rider queries always filter by `rider_id = current_user`; object-level checks on every `{id}` route (customer sees own orders only) |
| Money | Totals recomputed server-side from DB prices; client amounts ignored; Razorpay order amount equals `payable_paise`; webhook amount checked against the payment row; refunds capped at captured minus already refunded, in one transaction |
| Idempotency | `Idempotency-Key` on money and stock writes; unique constraints on `razorpay_payment_id`, `razorpay_refund_id`, `(provider, event_id)` |
| Webhooks | HMAC verified on the raw body before parsing; constant-time compare; 1 MB body limit; MSG91 DLR endpoint protected by a secret path token |
| Transport | TLS 1.2+ at CloudFront and ALB; HSTS 1 year with preload; ALB accepts only CloudFront (prefix list + origin secret header); RDS and Valkey require TLS |
| Browser | CSP with nonces (`script-src 'self' https://checkout.razorpay.com`), `frame-ancestors 'none'`, `X-Content-Type-Options`, `Referrer-Policy: strict-origin-when-cross-origin`; refresh cookie `HttpOnly; Secure; SameSite=Strict` |
| Uploads | Presigned PUT limited to `image/jpeg`, `image/png`, `image/webp`, 5 MB; the worker re-encodes every image (strips EXIF and GPS) before it is used |
| Secrets | Secrets Manager only; IAM task roles scoped per service (worker can read the exports bucket, web cannot reach the DB); no secrets in images, logs or Terraform state outputs |
| Database | Separate roles: `divimart_owner` (migrations), `divimart_app` (DML), `divimart_readonly` (reports); `audit_log` is insert-only for the app role |
| Audit | Every admin and money action writes `audit_log` with before/after, actor, request id and IP: price and stock changes, refunds, COD defaulter flag and clear, settings, role changes, manual slot close, reconciliation |
| Privacy (DPDP Act 2023) | Consent notice in Telugu and English with version stored; purpose-limited fields; mobile masked in logs (`+91******3210`) and in admin lists until revealed (reveal is audited); account deletion anonymizes the user and addresses while keeping order and payment records required for tax; data stays in ap-south-1 with backups in ap-south-2; proof-of-delivery signatures and photos stay private, are viewed only through audited 5-minute links, and are deleted after 12 months; the COD defaulter flag is never returned by any customer-facing API |
| Dependencies | Renovate weekly; Dependabot security alerts; base images `python:3.13-slim` and `node:24-alpine` pinned by digest, rebuilt weekly |
| Access | AWS IAM Identity Center with MFA; no IAM users; production DB access only through SSM Session Manager port forwarding, logged |

## Observability

The three things that must never fail silently are payment confirmation, OTP delivery and the weekly cutoff, so each has its own metric and a page-worthy alarm; everything else is visible through logs, traces and Sentry.

Logging: `structlog` JSON to stdout, shipped by ECS to CloudWatch Logs. Every line carries `request_id` (from CloudFront `X-Amz-Cf-Id`, else generated), `user_id`, `role`, `route`, `status`, `duration_ms`. A redaction processor masks `mobile`, `phone`, `password`, `otp`, `token`, `authorization`, `cookie`, `address`, `upi_vpa`; a unit test fails the build if a log call passes any of those keys unmasked. Web server logs use `pino` with the same fields.

Tracing: OpenTelemetry SDK in FastAPI, SQLAlchemy, httpx and Procrastinate, exported through an ADOT collector sidecar to X-Ray; 10% sampling, 100% for errors and for `/payments` and `/webhooks` routes.

Metrics are emitted as CloudWatch Embedded Metric Format from the app:

| Metric | Alarm | Severity |
| --- | --- | --- |
| `webhook.razorpay.signature_failures` | more than 5 in 10 min | page |
| `webhook.unprocessed_age_seconds` (oldest unprocessed event) | over 300 s | page |
| `payments.pending_past_expiry` | above 0 for 15 min | page |
| `sms.send_failures_ratio` (MSG91 errors or failed DLRs) | over 10% over 15 min | page |
| `sms.sent_per_hour` | over 3x 7-day hourly average (pumping) | page |
| `cutoff.job_last_success_age` around `cutoff_at` | slot still open 5 min after cutoff | page |
| `jobs.dead_lettered` | above 0 | ticket |
| `cod.reconciliation_variance_paise` | non-zero at slot close | ticket (admin email) |
| API 5xx ratio (ALB) | over 2% for 5 min | page |
| API p95 latency (ALB) | over 1.5 s for 10 min | ticket |
| RDS CPU, free storage, connections | over 80% / under 10 GB / over 80% | ticket |
| ECS task restarts | over 3 in 15 min | ticket |

"Page" goes to the SNS topic that SMSes and emails the on-call person within 5 minutes (PRD target); "ticket" goes to email. A CloudWatch dashboard `divimart-prod` shows orders per hour, payment funnel (created, captured, expired), OTP funnel (sent, verified), webhook lag, and the current slot's countdown. Synthetic canary (CloudWatch Synthetics) hits the home page and `/api/v1/slots/current` from Mumbai every 5 minutes.

Error tracking: Sentry for web (browser and server) and API, environment and release tagged, `send_default_pii=False`, PII scrubbing rules as in the services table, performance sampling 10%.

Runbooks in `docs/runbooks/` cover: cutoff did not run, webhook backlog, Razorpay outage (disable online checkout, leaving rice and pulses COD for non-defaulters, via `app_setting`), MSG91 outage (OTP unavailable banner; staff can verify via assisted flow), RDS restore to a point in time, secret rotation.

## Open questions and build order

Hosting, schedule, payment rules, delivery fee, pilot town and language are decided; only the domain purchase blocks Phase 0 provisioning, and the rest are data the owner supplies before the pilot.

- [ ] **Buy the domain.** `divimart.in` is available (`divimart.com` is taken); needed for ACM certificates, the Razorpay webhook URL and DLT template links.
- [ ] **Serviceable villages and pincodes** for all four towns, including Nagayalanka and Nizampatnam, to seed `service_area`; Repalle’s first, for the pilot.
- [ ] **Sunday run for the Bapatla side.** Confirm that Repalle and Nizampatnam suit the same Sunday run as the Krishna-side towns.
- [ ] **DLT entity owner** and start of MSG91 sender ID and template registration (English templates first).
- [ ] **Proof-of-delivery retention.** 12 months is the working default.

Build order follows the [implementation plan](https://claude.ai/artifact/BFXVjBLdiLxfDzkRigfitD), which holds the task ids and acceptance criteria:

1. **Phase 0, foundations (weeks 1 to 3):** monorepo scaffold, Docker Compose dev stack, Terraform for staging, CI pipeline, `auth`, `zones` and `notifications` with the SMS sink, then MSG91 on staging. Gate: OTP signup and login end to end on staging.
2. **Phase 1, ordering MVP (weeks 4 to 10):** bilingual-ready catalog with `cod_eligible` categories, cart, Friday cutoff task, orders with split payment, Razorpay with webhooks and refunds, COD defaulter flag, admin console, printed manifest, minimal online proof-of-delivery page, English/Telugu switch (hidden), production Terraform. Gate: one pilot week in Repalle with live Razorpay, reconciled to the paise.
3. **Phase 2, delivery operations (weeks 11 to 15):** offline rider PWA with queued signatures and photos, partial acceptance, COD reconciliation, complaints, all four towns. Gate: a full week across all four towns.
4. **Phase 3, hardening:** Telugu translation and templates, load test at 10x peak orders per minute, pen test, reports, route optimisation and native wrapper decisions.

Sources checked for vendor details on 12 December 2026: [Razorpay webhook validation](https://razorpay.com/docs/webhooks/validate-test.md), [MSG91 send SMS via Flow](https://control.msg91.com/apidoc/textsms/send-sms-flow.php), [Amazon RDS for PostgreSQL 18](https://aws.amazon.com/about-aws/whats-new/2025/11/amazon-rds-postgresql-major-version-18). Product scope comes from the [project write-up](https://claude.ai/artifact/8ni7LbEpQr5b5xj1MDBUg5) and the [PRD](https://claude.ai/artifact/LwHA2akvJyAGgE2JHkWs1Z).
