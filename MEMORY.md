# DiviMart memory

Durable decisions and learnings. Working notes go in `scratchpad.md`.
The editable sources are the Claude Docs linked in each file under `docs/`; the files here are exports.

## Product

- Online grocery staples (rice, pulses, vegetables) for Avanigadda, Nizampatnam, Repalle and Nagayalanka (Andhra Pradesh). Currency INR. Pilot town: Repalle (522265).
- Weekly batch delivery: orders close Friday 5:00 PM IST (11:30 UTC), delivery Sunday.
- Free delivery at Rs 300 and above; below that the fee is 10% of the item subtotal, fixed at checkout.
- Failed delivery refunds everything prepaid, delivery fee included.
- Proof of delivery on every order: customer signature plus rider photo with time and GPS.
- Sold-out packs are left out of the shop list and search, and return when stock does. A direct product link still opens and says "Sold out".
- English first; in-app English/Telugu switch built in Phase 1, hidden until Telugu is ready.

## Payments

- Razorpay (UPI-first) plus cash on delivery. Only `cod_eligible` categories (rice, pulses) may be COD, no amount limit; everything else is prepaid. Mixed carts split-pay. "Pay all online" is preselected.
- COD defaulter flag is set and cleared manually by admin with a reason, never automatically. A flagged customer has no COD at all. Shown to admin and on the rider manifest, audited, never shown to other customers.
- A payment started before cutoff but confirmed after it keeps its order in the closed slot.

## Architecture

- AWS Mumbai (ap-south-1): ECS Fargate, RDS PostgreSQL, Terraform.
- Next.js App Router (TypeScript, Node 24) PWA; the browser calls the FastAPI API directly at `/api/v1` (no Next.js proxy).
- Python 3.13 FastAPI modular monolith, async SQLAlchemy, Alembic, Pydantic; background worker for webhooks, SMS and the cutoff job.
- Auth: +91 mobile number as login ID, Argon2id passwords, MSG91 SMS OTP for signup and reset.
- Money as integer paise, timestamps in UTC, secrets from environment variables only, personal data handled per DPDP Act 2023.

## Working rules

- As each task is built and tested, mark it Complete, Partially complete or Open in the implementation plan (Claude Doc and `docs/implementation-plan.md`).
- Coding standards live in `docs/standards/`; technical decisions are recorded one per file in `docs/adr/`.
- Ask before destructive actions (dropping tables, force-push, production changes).
