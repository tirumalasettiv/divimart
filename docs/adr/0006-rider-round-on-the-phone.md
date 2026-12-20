# 0006. The rider's round is kept in the phone's IndexedDB

Status: proposed, 2026-12-19

## Decision

The rider app keeps the current round, and every outcome not sent yet, in IndexedDB (the browser's
own database). The service worker keeps only an empty rider page, `/~rider`, which it opens when there
is no signal. Pages and API answers are still never cached.

## Why

P2-RID-01 needs the stop list without signal, and it left the place to store it open. The service
worker's cache is hard to empty reliably and could keep one rider's round for the next. With
IndexedDB the app decides exactly what is kept and when it goes:

- The round is removed on signing out and once the admin has counted the money.
- An outcome leaves the phone when the API has taken it, or has refused it for good. The rider is then
  told why.
- Signing out is not offered while something is unsent, because the phone holds the only copy.

Each outcome carries an id made once at the door, so sending it twice records it once. A phone that is
lost with unsent outcomes loses them; the printed manifest is the fallback.
