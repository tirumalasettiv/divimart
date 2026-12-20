# Scratchpad

Working notes, in-progress state and next steps. Durable decisions go in `MEMORY.md`.

## Current state (2026-12-20)

- Owner gave the go-ahead for a local-only POC: build and test everything on a laptop first, no cloud
  services, domain, real SMS or live payments.
- P0-DEV-01 (scaffold) is complete and merged to `main`.
- P0-DEV-02 (local containers) is complete on branch `p0-dev-02-local-containers`.
- The customer app from `docs/design/D-Mix.dc.html` works end to end on the same branch:
  OTP signup, login, password reset, shop, cart, checkout, simulated payment, confirmation,
  order tracking, English and Telugu. Task by task status is at the top of
  `docs/implementation-plan.md`.
- Most of phases 1 to 3 that can be built on a laptop now works on the same branch (the
  rest is under Next steps): the admin console, the rider app with its offline queue, refunds, complaints, search, photos,
  phone orders, the weekly report, replacing short items, standing weekly orders and photos of the
  signed paper sheet. `make admin` and `make rider` give an account its role.
- Postponed until the POC is proven locally: all P0-INF tasks, P0-CI-02, P0-AUTH-06, P1-OPS-01. DLT
  registration and Razorpay KYC are postponed too, which delays a real launch but not the POC.
- Repo holds the source-of-truth docs (exported from Claude Docs), coding standards and design previews:
  - `docs/prd.md`, `docs/architecture.md`, `docs/implementation-plan.md`, `docs/test-cases.md`
  - `docs/standards/` and `.editorconfig`
  - `docs/adr/` (owner's technical decisions)
  - `docs/design/` (customer app previews; D-Mix is the one that was built)

## Known gaps

- Nizampatnam's pincode (522314) and Nagayalanka's (521120) are placeholders to confirm before the pilot.
- The Telugu switch is visible because the design shows it, but the Telugu text is an unreviewed draft.
  The plan hides it until a native speaker has checked it (P3-I18N-01).
- Admins log in with a password only; two-step login and the idle timeout (TC-ADM-13) are not specified
  in the architecture yet.
- Deleting an account also forgets its COD defaulter flag: signing up again with the same number may
  pay cash. Keeping a scrambled form of flagged numbers would prevent it, but is a privacy decision
  for the owner.
- The policy pages are drafts with the business details left open, and say so on every page.
- Villages have no position yet (`service_area.geo_lat`, `geo_lng`), so a delivery photo taken far away
  is not noticed until the owner's village list has them.
- What happens to the stock of a failed delivery is not decided. It stays counted as gone.
- `pnpm audit` reports one moderate problem in `semver`, used by `@serwist/turbopack` while building.
- Rebuilding the images needs about 2 GB of free Docker disk. When the disk is full, Postgres crashes.
  Colima's disk was enlarged from 20 to 40 GB on 2026-12-20 and the images were rebuilt.
- Search results are ordered by shelf, not by how well they match. With many similar names the best
  match can be far down the list.
- The command guard hook misses some forms, such as `git -p push --force`.

## Next steps

1. Owner reviews ADR 0003 (Silo), 0004 (one Postgres driver), 0005 (pictures go through the API),
   0006 (the rider's round on the phone) and 0007 (weekly orders place themselves).
2. Owner gives the support phone number, the village list with positions, and the business details for
   the policy pages. A native speaker checks the Telugu.
3. Open a pull request for `p0-dev-02-local-containers`, which runs CI for the first time.
