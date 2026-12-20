# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

DiviMart sells grocery staples online: orders close Friday 17:00 IST, delivery is on Sunday. It is a
proof of concept that must build and run entirely on a laptop. Do not add or call cloud services,
real SMS or live payments; `scratchpad.md` lists the postponed tasks and the current state.

This project's stack and hosting replace any personal defaults: FastAPI, SQLAlchemy and Alembic for
the back end and, after the proof of concept, AWS Mumbai.

This file holds only what applies everywhere. Commands, structure and rules for one area are in its
own file; read it before planning or writing code there:

| Area | File |
| --- | --- |
| Web app (customer, admin, rider) | `apps/web/CLAUDE.md` |
| API and worker | `apps/api/CLAUDE.md` |
| Database: models, queries, migrations | `apps/api/alembic/CLAUDE.md` |

Coding standards are in `docs/standards/` and load automatically when you open or edit a matching
file. Before creating the first file in an area, read the matching standard and
`docs/standards/naming.md` yourself.

The customer, admin and rider apps work end to end on a laptop, with simulated payments and text
messages written to a file.
These files describe the target in `docs/architecture.md`, so check the code before assuming a part is
built. Task status is at the top of `docs/implementation-plan.md`.

## Rules for every change

- Money is integer paise in fields ending `_paise`. Timestamps are UTC in fields ending `_at`. The
  weekly schedule is computed in Asia/Kolkata.
- The server is the only authority on price, stock, COD eligibility and payment status. Amounts sent
  by the client are ignored. COD eligibility comes from the `cod_eligible` flag, never from category
  names in code.
- A cart can split into a Razorpay part and a cash part. Only the Razorpay webhook confirms an order
  that has an online part, never the browser's payment callback.
- Every money or stock write carries an `Idempotency-Key`.
- Never log mobile numbers, addresses, OTPs, passwords or tokens.
- Secrets come from environment variables only: none in code, fixtures, Terraform outputs or tests.
- No table or column drop, force-push or production change without the owner's explicit approval.

## Docs

- Work is organised by task id (for example `P0-DEV-02`) in `docs/implementation-plan.md`, one pull
  request per task. Record each task's status when it is built and tested.
- Where the plan and `docs/architecture.md` disagree, the plan is newer. Both win over
  `docs/standards/`.
- The plan, `docs/architecture.md` and `docs/test-cases.md` are exports of Claude Docs. An edit made
  only here is lost at the next export, so tell the owner when the source needs the same change.
- Record technical decisions in `docs/adr/`, durable product rules in `MEMORY.md` and working notes
  in `scratchpad.md`.
