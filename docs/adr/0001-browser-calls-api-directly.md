# 0001. The browser calls the API directly

Status: accepted by the owner, 2026-12-19

## Decision

The browser calls FastAPI directly at `/api/v1`, with no Next.js proxy (BFF) in between. The access
token stays in memory only and the refresh token stays in the `HttpOnly` cookie on `/api/v1/auth`.

## Why

The owner asked for whatever suits DiviMart best. The offline rider queue has to replay to the API
from the device, so the architecture's direct model is kept and Invora's BFF rule is not adopted.
