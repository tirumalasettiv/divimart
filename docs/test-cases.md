# DiviMart test cases

Dec 13, 2026 · @tirumalasettiv

## Scope and conventions

These 206 written test cases cover every DiviMart module against the decisions in force on 13 Dec 2026: orders close Friday 5:00 PM IST (11:30 UTC) for Sunday delivery, only rice and pulses can be cash on delivery with no amount limit, mixed carts are split-paid, and COD defaulters are flagged by the admin only. Where the [architecture doc](https://claude.ai/artifact/C3HSZgm9kFTFUzuqwrqtDZ) still shows a COD cap or automatic no-show blocking, these cases follow the newer decisions and test that the old behaviour is absent.

**Case IDs** are `TC-<MODULE>-<nn>`. Modules: AUTH, CAT (catalog and zones), CART, SLOT (weekly cutoff), PAY (checkout and Razorpay), COD, DLV (delivery and rider), ADM (admin), AUD (audit), SEC (security and DPDP), NFR (non-functional).

**Type**: F functional (happy path), N negative, E edge or boundary.

**Priority**: Critical blocks a phase gate or risks money, identity or personal data; High breaks a core flow but has a workaround; Medium is a degraded experience; Low is cosmetic.

**Phase** follows the [implementation plan](https://claude.ai/artifact/BFXVjBLdiLxfDzkRigfitD): Ph0 foundations (auth, OTP), Ph1 ordering MVP with split payment (catalog, cart, slot, Razorpay and COD, admin, cutoff, packing, refunds for short items), Ph2 delivery operations (rider view, manifests, COD reconciliation, SMS notifications), Ph3 hardening. A case runs from its phase onward as a regression test.

**Environments**: integration tests against PostgreSQL in CI with Razorpay and MSG91 mocked; end-to-end on staging (AWS ap-south-1) with Razorpay test mode and MSG91 sandbox or a test DLT route; time-dependent cases use an injectable clock, never the wall clock.

**Standard test data**

| Item | Value |
| --- | --- |
| Served pincodes | 521121 Avanigadda, 522314 Nizampatnam, 522265 Repalle, 521120 Nagayalanka (confirm before go-live) |
| Unserved pincode | 520001 Vijayawada; 521126 Challapalli (dropped from the service area on 19 Dec 2026) |
| Customer A | +91 98480 00001, normal, no flag |
| Customer B | +91 98480 00002, flagged COD defaulter, reason "2 refused deliveries" |
| Rice 25 kg | Rs 1,450.00 = 145000 paise, category Rice, `cod_eligible` true |
| Toor dal 1 kg | Rs 160.00 = 16000 paise, category Pulses, `cod_eligible` true |
| Tomato 1 kg | Rs 40.00 = 4000 paise, category Vegetables, `cod_eligible` false |
| Rider R1, R2 | Riders on routes AVN and RPL |
| Admin X | Admin with MFA |
| Current slot | Cutoff Fri 18 Dec 2026 17:00 IST (11:30 UTC), delivery Sun 20 Dec 2026 |

## Auth and OTP

The Phase 0 gate is TC-AUTH-01 to 05 passing end to end on staging with a real SMS; the rest guard against account takeover, enumeration and SMS pumping.

| ID | Type | Case | Preconditions | Steps | Expected | Priority | Phase |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TC-AUTH-01 | F | Signup with OTP, served pincode | Number not registered; pincode 521121 | 1) Check zone 521121. 2) Request signup OTP. 3) Enter SMS code. 4) Set an 8+ character password and language. | Zone served; 202 with `resend_after` 45; SMS arrives on the DLT template; verify returns a single-use token; account created with `mobile_verified_at`; access token (15 min) and HttpOnly refresh cookie issued | Critical | Ph0 |
| TC-AUTH-02 | F | Login with mobile and password | Customer A exists | Log in with +91 number and correct password | 200, access token, refresh cookie `HttpOnly; Secure; SameSite=Strict`; `login_attempt` recorded | Critical | Ph0 |
| TC-AUTH-03 | F | Password reset via OTP | Customer A logged in on two devices | Request reset OTP, verify, set new password | Password changed; every refresh-token family revoked; both devices forced to log in; old password rejected | Critical | Ph0 |
| TC-AUTH-04 | F | Refresh token rotation | Logged in | Call refresh | New access token; refresh token rotated; old refresh token now invalid | Critical | Ph0 |
| TC-AUTH-05 | F | Logout | Logged in | Log out, then call refresh with the old cookie | Refresh family revoked; refresh returns 401 | High | Ph0 |
| TC-AUTH-06 | N | Wrong OTP | Signup challenge open | Enter a wrong code | 400 `otp_invalid` with `attempts_left` 4; challenge not consumed | Critical | Ph0 |
| TC-AUTH-07 | E | OTP attempt limit | Challenge with 4 wrong attempts | Enter wrong code (5th), then the correct code | 5th fails; correct code also rejected; new OTP required | Critical | Ph0 |
| TC-AUTH-08 | E | OTP expiry at 5 minutes | Challenge issued at T | Verify correct code at T+4:59, and on a second challenge at T+5:01 | First succeeds; second rejected as expired | Critical | Ph0 |
| TC-AUTH-09 | N | OTP reuse | Challenge already consumed | Verify the same code again | Rejected; no second verification token | Critical | Ph0 |
| TC-AUTH-10 | N | Verification token reuse or swap | Token issued for signup on number N1 | 1) Sign up twice with the same token. 2) Use the token on a reset call. 3) Use it after 10 min | Second signup rejected; purpose mismatch rejected; expired token rejected | Critical | Ph0 |
| TC-AUTH-11 | E | Resend cooldown 45 s | OTP sent at T | Request again at T+30 s and T+46 s | First 429 `otp_rate_limited` with `retry_after`; second accepted and earlier challenge superseded | High | Ph0 |
| TC-AUTH-12 | E | Per-number limit 5 per hour | 5 OTPs sent to N1 this hour | Request a 6th | 429; no SMS enqueued | Critical | Ph0 |
| TC-AUTH-13 | E | Per-IP limit 20 per hour | 20 OTPs from one IP to different numbers | Request a 21st | 429; no SMS enqueued | Critical | Ph0 |
| TC-AUTH-14 | N | No account enumeration on signup OTP | Customer A registered | Request signup OTP for A's number | Same 202 response body and timing as for a new number; no SMS sent to A | Critical | Ph0 |
| TC-AUTH-15 | N | No account enumeration on login and reset | None | Log in with an unregistered number; request reset for an unregistered number | Generic error identical to wrong password; reset returns the same 202 as a real number | High | Ph0 |
| TC-AUTH-16 | E | Login lockout | Customer A | 5 wrong passwords, then the correct one; wait 15 min, retry | Locked for 15 min with a generic message; correct password rejected while locked; works after 15 min; lockout and unlock audited | Critical | Ph0 |
| TC-AUTH-17 | E | IP login limit | None | 31 login attempts from one IP in 15 min across numbers | 31st returns 429 | High | Ph0 |
| TC-AUTH-18 | N | Weak or breached password | Signup token valid | Try 7 characters; try "password123" (breached list) | Both rejected with a clear message; no composition rules demanded | High | Ph0 |
| TC-AUTH-19 | N | Invalid mobile formats | None | Try 9 digits, 11 digits, starting with 5, letters, +1 country code, spaces and dashes | Invalid inputs rejected; "98480 00001" and "+919848000001" normalise to the same E.164 number | High | Ph0 |
| TC-AUTH-20 | N | Duplicate mobile | Customer A registered | Complete signup with A's number using a forged or old token | Rejected; unique constraint holds; one account per number | Critical | Ph0 |
| TC-AUTH-21 | N | Signup with unserved pincode | Pincode 520001 | Attempt signup | Blocked with "not yet delivering here" and a waitlist option; no account created | High | Ph0 |
| TC-AUTH-22 | E | Refresh token reuse detection | Token T1 rotated to T2 | Present T1 again | Whole family revoked; T2 also invalid; user must log in; event logged | Critical | Ph0 |
| TC-AUTH-23 | E | Access token expiry | Token issued at T | Call an API at T+15:01 | 401; client refreshes silently and retries | High | Ph0 |
| TC-AUTH-24 | N | Tampered JWT | Valid token | Change `role` claim to admin; sign with a wrong key; send `alg: none` | All rejected 401 | Critical | Ph0 |
| TC-AUTH-25 | E | Telugu OTP SMS | Language te | Request OTP | SMS sent with unicode flag on the registered Telugu template; renders correctly on a low-end Android | Medium | Ph3 |
| TC-AUTH-26 | N | MSG91 outage | MSG91 mocked to fail | Request OTP | API still returns 202; worker retries with backoff; `sms.send_failures_ratio` alarm fires above 10%; app shows the OTP-unavailable banner | High | Ph0 |
| TC-AUTH-27 | E | Argon2 rehash | User hashed with old parameters | Log in after parameters change | Login succeeds; hash upgraded to current parameters | Low | Ph0 |

## Catalog and service zones

The catalog cases centre on the `cod_eligible` flag: it lives on the category with a product-level override, and every price or flag change must reach new orders without rewriting old ones.

| ID | Type | Case | Preconditions | Steps | Expected | Priority | Phase |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TC-CAT-01 | F | Zone check for each served town | Four towns seeded | Check 521121, 522314, 522265, 521120 with a village | Each returns served, town, route code and delivery window | Critical | Ph0 |
| TC-CAT-02 | N | Unserved pincode | None | Check 520001 and 521126 (Challapalli, no longer served); submit the waitlist form | "Not yet delivering here"; waitlist row stored with mobile masked in logs | High | Ph0 |
| TC-CAT-03 | N | Malformed pincode | None | Check "52112", "5211211", "ABCDEF", empty | 422 validation error; no lookup crash | Medium | Ph0 |
| TC-CAT-04 | E | Served pincode, unlisted village | Pincode 521121 covers villages V1 and V2 only | Check 521121 with village V9 | Not served (or routed to manual review as configured); never silently accepted | High | Ph1 |
| TC-CAT-05 | F | Browse categories and products | Catalog seeded | Open home, a category, a product | Tiles load; product shows variants, unit, price, MRP, price per kg, Telugu and English names | High | Ph1 |
| TC-CAT-06 | F | COD badge on eligible items | Rice and Pulses categories `cod_eligible` true; Vegetables false | Browse each | "Cash on delivery available" badge on rice and dal only; none on tomato | Critical | Ph1 |
| TC-CAT-07 | F | Product-level override | Pulses eligible; product "Premium mixed dal" override false | View product; add to cart; get quote | No badge; line counted in the online part | High | Ph1 |
| TC-CAT-08 | F | Admin changes category flag | Vegetables false | Admin sets Vegetables `cod_eligible` true | Badge appears; new quotes allow COD for vegetables; change audited; no code change needed | High | Ph1 |
| TC-CAT-09 | E | Flag change does not rewrite placed orders | Order O1 placed with rice as COD | Admin sets Rice `cod_eligible` false | O1 keeps its COD snapshot on `order_item`; only new orders follow the new flag | Critical | Ph1 |
| TC-CAT-10 | F | Bilingual search | Aliases seeded ("kandi pappu" for toor dal) | Search "toor", "kandi pappu", Telugu script, typo "tomoto" | Relevant product found in each case via trigram and aliases | Medium | Ph1 |
| TC-CAT-11 | E | Out-of-stock display | Variant stock 0 or fully reserved | View product | Shown as out of stock; add-to-cart disabled | High | Ph1 |
| TC-CAT-12 | N | Inactive product hidden | Product deactivated | Browse, search, open its URL | Not listed; URL returns 404; existing carts flag the line | Medium | Ph1 |
| TC-CAT-13 | F | CSV import dry run then apply | CSV with 50 price and stock rows | Upload, review dry run, apply | Dry run shows diffs and errors without writing; apply writes all rows, one `stock_movement` per stock change, audit entries | High | Ph1 |
| TC-CAT-14 | N | CSV import with bad rows | Rows with negative price, unknown SKU, "14.5" rupees as paise | Dry run | Bad rows reported with line numbers; apply refuses or skips them by policy; no partial silent write | High | Ph1 |
| TC-CAT-15 | E | Price stored in paise | Admin enters Rs 1,450.50 | Save; read API | Stored 145050; API returns integer `price_paise`; UI shows Rs 1,450.50 | Critical | Ph1 |
| TC-CAT-16 | N | Price above MRP or zero | None | Admin sets price above MRP, then 0 | Both rejected with validation messages | Medium | Ph1 |
| TC-CAT-17 | N | Image upload limits | Admin logged in | Upload 6 MB JPEG, a PDF renamed .jpg, a PNG with GPS EXIF | First two rejected; third accepted, re-encoded to WebP at 3 widths with EXIF and GPS stripped | Medium | Ph1 |

## Cart

The cart is server-side and repriced on every read, so the price a customer sees is always today's price; it reserves no stock until the order is placed. Delivery is free on orders of Rs 300 and above; a smaller order is allowed and pays a delivery fee of 10% of its subtotal. There is no minimum order.

| ID | Type | Case | Preconditions | Steps | Expected | Priority | Phase |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TC-CART-01 | F | Add, change quantity, remove | Customer A logged in | Add rice 25 kg and tomato 1 kg; set tomato to 3; remove rice | Cart shows correct lines and subtotal 12000 paise; persisted across reload | Critical | Ph1 |
| TC-CART-02 | F | Cart persists across devices | Cart built on phone | Log in on a second device | Same cart | High | Ph1 |
| TC-CART-03 | F | COD and online subtotals shown | Cart: rice 25 kg + dal 1 kg + tomato 3 kg | Open cart | Shows staples total 161000 paise (payable in cash) and others 12000 paise (online) in plain words | Critical | Ph1 |
| TC-CART-04 | E | Price change between add and view | Rice added at 145000 | Admin changes price to 148000; customer reopens cart | Cart shows 148000 with a "price changed" notice; totals recomputed | High | Ph1 |
| TC-CART-05 | E | Stock drops below cart quantity | Cart has 3 rice; stock now 2 | Open cart | Warning on the line; checkout quote blocks until quantity reduced to 2 or less | High | Ph1 |
| TC-CART-06 | N | Quantity limits | None | Set quantity 0, -1, 1000, 2.5 for a whole-unit variant | 0 removes; negative and fractional rejected; 1000 capped at max per order with a message | Medium | Ph1 |
| TC-CART-07 | N | Client-supplied price ignored | Valid session | PUT cart with a forged `price_paise` of 100 for rice | Server ignores it; cart and quote use the DB price | Critical | Ph1 |
| TC-CART-08 | N | Cart of another user | Customers A and B | A calls cart endpoints with B's ids | Only A's own cart is ever read or written; no IDOR | Critical | Ph1 |
| TC-CART-09 | E | Delivery fee boundary at Rs 300 | Fee 10% of subtotal below Rs 300; free at Rs 300 and above | Quote carts of Rs 299.99, Rs 300.00, Rs 300.01 and Rs 100.00 | 299.99: allowed, fee 3000 paise (10% of 29999 = 2999.9, rounded half up), total 32999 paise; 300.00 and 300.01: fee 0; 100.00: fee 1000 paise; never blocked as below a minimum; fee and the "add Rs 0.01 for free delivery" hint shown before payment | High | Ph1 |
| TC-CART-10 | E | Free delivery threshold | Delivery free at or above Rs 300 | Quote at Rs 300 | Delivery fee 0; fee rule displayed | Medium | Ph1 |
| TC-CART-11 | E | Inactive product left in cart | Tomato in cart, then deactivated | Open cart | Line marked unavailable and excluded from totals; checkout allowed for the rest | Medium | Ph1 |
| TC-CART-12 | E | Anonymous browsing then login | Not logged in | Add items, then log in | Items kept (merged into the server cart) or user told to log in before adding; no silent loss | Medium | Ph1 |
| TC-CART-13 | E | Subtotal drops below Rs 300 after placement | Order placed at Rs 320, fee 0 | Admin marks Rs 40 of items short at packing; separately, the customer rejects Rs 40 at the door on another such order | No delivery fee is added afterwards; refund or cash reduction covers only the item value; a customer edit before cutoff that takes the subtotal under Rs 300 does recompute the fee | Medium | Ph1 |

## Weekly cutoff and delivery slot

The cutoff boundary is Friday 17:00:00 IST (11:30:00 UTC), judged by the server clock at commit time: an order committed at 16:59:59 IST belongs to this Sunday, one at 17:00:00 goes to next week's slot. Run these with an injectable clock.

| ID | Type | Case | Preconditions | Steps | Expected | Priority | Phase |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TC-SLOT-01 | F | Current slot details | Slot seeded | Call `/slots/current` on Wed 16 Dec | Cutoff 2026-12-18T11:30:00Z, delivery date 2026-12-20, countdown, fee rule; UI shows "Order by Fri 5:00 PM for Sunday delivery" in IST | Critical | Ph1 |
| TC-SLOT-02 | E | Order one second before cutoff | Clock Fri 16:59:59 IST, COD-only cart | Place order | Accepted into the 20 Dec slot, state `confirmed` | Critical | Ph1 |
| TC-SLOT-03 | E | Order exactly at cutoff | Clock Fri 17:00:00 IST | Place order | Not accepted into the 20 Dec slot: 409 `slot_closed`, or placed in the 27 Dec slot only after the customer sees and accepts the new delivery date; never silently moved | Critical | Ph1 |
| TC-SLOT-04 | E | Checkout page open across cutoff | Quote fetched at 16:58 for the 20 Dec slot | Submit at 17:00:05 | Server rejects with `slot_closed` and offers next Sunday; client countdown is display only | Critical | Ph1 |
| TC-SLOT-05 | E | Client clock skew | Device clock 10 min slow | Place order at server time 17:02 | Rejected for this slot; the server clock decides | High | Ph1 |
| TC-SLOT-06 | F | Cutoff job closes the slot | 20 confirmed and 2 `pending_payment` orders | Advance clock to 17:00; run the per-minute task | Slot closed within 1 minute; confirmed orders `locked`; each pending order is first reconciled with Razorpay, and one captured before 17:00 is kept (TC-SLOT-09), the rest expired with stock released and SMS sent; next slot (27 Dec) open; pick list and packing slips generated | Critical | Ph1 |
| TC-SLOT-07 | E | Duplicate workers | Two worker tasks run at the same minute | Trigger both at 17:00 | Advisory lock lets one run; no double locking, no duplicate next slot, one pick list | Critical | Ph1 |
| TC-SLOT-08 | E | Missed tick | Worker down 16:55 to 17:07 | Restart worker at 17:07 | Slot closes at the first run after restart; orders submitted 17:00 to 17:07 were still rejected by the API's own cutoff check; `cutoff.job_last_success_age` alarm fired at 17:05 | Critical | Ph1 |
| TC-SLOT-09 | E | Payment in flight at cutoff | Online part paid at 16:59:50; webhook arrives 17:00:40 | Process webhook after the job ran | Order kept (decided 13 Dec 2026): Razorpay `captured_at` precedes cutoff, so the order is confirmed into the 20 Dec slot, set to `locked` and added to the pick list (regenerated if already built); stock re-reserved; confirmation SMS sent. A capture at or after 17:00:00 IST is not kept: auto-refunded in full with an SMS. Never captured money with no order | Critical | Ph1 |
| TC-SLOT-10 | F | Edit order before cutoff | Confirmed order, Thu | Change tomato from 1 to 3 kg | Lines updated, stock reservation adjusted, split recomputed; extra online amount collected via Razorpay before the edit confirms | High | Ph1 |
| TC-SLOT-11 | N | Edit or cancel after cutoff | Order `locked` | Try PATCH and cancel at Fri 17:01 | Both rejected `slot_closed`; UI hides the buttons | Critical | Ph1 |
| TC-SLOT-12 | F | Cancel before cutoff | Split-paid order, online part captured | Cancel Fri 16:00 | State `cancelled`; stock released; full refund of the online part initiated; COD part voided; SMS sent | Critical | Ph1 |
| TC-SLOT-13 | F | Second order in the same slot | Order O1 confirmed | Place O2 before cutoff | Accepted as a separate order in the same slot; both on the pick list | Medium | Ph1 |
| TC-SLOT-14 | F | Admin changes the schedule | Default Fri 17:00 / Sun | Admin sets cutoff Thu 17:00 for next week | Next slot uses the new time; the current open slot keeps its cutoff unless closed manually; change audited | High | Ph1 |
| TC-SLOT-15 | F | Holiday skip | Sun 27 Dec marked holiday | View slot after 18 Dec cutoff | Next open slot delivers 3 Jan with cutoff Fri 1 Jan 17:00 IST; customers informed | Medium | Ph1 |
| TC-SLOT-16 | F | Manual close | Slot open | Admin closes the slot early | Same code path as the job; same end state; audited with actor and reason | High | Ph1 |
| TC-SLOT-17 | F | Thursday reminder SMS | Customers with carts but no order | Thursday evening job | One reminder per opted-in customer, on the DLT template; none to customers who already ordered | Low | Ph1 |
| TC-SLOT-18 | E | Year boundary | Cutoff Fri 1 Jan 2027 | Compute slot | `cutoff_at` 2027-01-01T11:30:00Z, delivery 2027-01-03 | Low | Ph1 |

## Checkout and Razorpay payments

An order is confirmed only by a verified Razorpay webhook for its online part, never by the browser. Split payment means one order with two parts: `online_payable_paise` (non-COD lines plus any delivery fee) through Razorpay, and `cod_payable_paise` (rice and pulses) in cash on Sunday.

| ID | Type | Case | Preconditions | Steps | Expected | Priority | Phase |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TC-PAY-01 | F | Quote for a mixed cart | Customer A; rice 25 kg + dal 1 kg + tomato 3 kg | Request quote | `cod_payable_paise` 161000, `online_payable_paise` 12000 (+ fee if any), options "Pay all online" (shown first and preselected) and "Pay staples on delivery" | Critical | Ph1 |
| TC-PAY-02 | F | Split payment happy path | As TC-PAY-01 | Choose staples on delivery; pay 12000 by UPI in Razorpay test mode | Order `pending_payment`, then `confirmed` on `payment.captured` webhook; payment rows: razorpay captured 12000, cod due 161000; SMS says "Paid Rs 120 online, pay Rs 1,610 in cash on Sunday" | Critical | Ph1 |
| TC-PAY-03 | F | Online-only cart | Cart: tomato 3 kg only | Checkout | No COD option shown; whole amount through Razorpay; no `cod` payment row | Critical | Ph1 |
| TC-PAY-04 | F | COD-only cart | Cart: rice + dal only, Customer A | Choose pay on delivery | No Razorpay order created; order `confirmed` immediately; cod due 161000 | Critical | Ph1 |
| TC-PAY-05 | F | Pay all online, including staples | Mixed cart | Choose "Pay all online" | Razorpay amount 173000; no COD part | High | Ph1 |
| TC-PAY-06 | F | Delivery fee goes to the online part | Mixed cart below the free threshold | Quote | Fee added to `online_payable_paise`, not to COD; on a COD-only cart under Rs 300 the fee is collected in cash with the staples unless decided otherwise (see open questions); shown before ordering in either case | Medium | Ph1 |
| TC-PAY-07 | N | Browser success without webhook | Payment completed in checkout; webhook blocked | Call verify endpoint with a valid signature | UI shows "Payment received, confirming"; order stays `pending_payment` | Critical | Ph1 |
| TC-PAY-08 | N | Forged checkout signature | Order pending | Call verify with a wrong signature | Rejected; nothing changes; event logged | Critical | Ph1 |
| TC-PAY-09 | N | Webhook with bad HMAC | None | POST webhook with a tampered body or wrong secret | 400; no `webhook_event` processed; `signature_failures` metric incremented; alarm above 5 in 10 min | Critical | Ph1 |
| TC-PAY-10 | E | Duplicate webhook | `payment.captured` already processed | Replay the same event id 3 times | Stored once (`ON CONFLICT DO NOTHING`); no second confirmation, SMS or stock change | Critical | Ph1 |
| TC-PAY-11 | E | Webhooks out of order | Order pending | Deliver `order.paid` before `payment.captured`, then `payment.failed` for an earlier attempt | Order confirmed once; a stale failure never un-confirms a captured order | Critical | Ph1 |
| TC-PAY-12 | N | Amount mismatch | Payment row 12000 | Webhook reports 10000 captured | Order not confirmed; mismatch flagged; alert raised | Critical | Ph1 |
| TC-PAY-13 | N | Client tampers with amount | Mixed cart | Edit the request to create a Razorpay order for 100 paise | Server creates the Razorpay order for the server-computed `online_payable_paise` only | Critical | Ph1 |
| TC-PAY-14 | E | Payment expiry at 15 minutes | Order pending, no webhook | Advance 15 min | Worker reconciles with Razorpay once; still unpaid: `payment_expired`, stock released, customer told | Critical | Ph1 |
| TC-PAY-15 | E | Late capture after expiry | Order `payment_expired` | `payment.captured` arrives at minute 20 | Stock re-reserved and order confirmed if the slot is open and stock exists; otherwise automatic full refund with SMS | Critical | Ph1 |
| TC-PAY-16 | F | Retry after failed payment | `payment.failed` for first UPI attempt | Customer retries with a card | Same order; second attempt captured; one confirmation | High | Ph1 |
| TC-PAY-17 | E | Idempotent order placement | Double tap on Place order | Send POST /orders twice with the same `Idempotency-Key`; then with a missing key | One order, second response replayed; missing key rejected 400 | Critical | Ph1 |
| TC-PAY-18 | E | Concurrent stock race | Stock 1 of rice; two customers | Both place orders at the same instant | Exactly one succeeds; the other gets `out_of_stock`; `reserved_qty` never exceeds stock | Critical | Ph1 |
| TC-PAY-19 | F | Price snapshot | Order placed at 145000 | Admin changes price afterwards | Order item keeps 145000 and its COD flag snapshot | Critical | Ph1 |
| TC-PAY-20 | F | Refund for a short item, prepaid | Tomato line prepaid; packing finds it short | Admin marks short | Refund of 4000 per kg short via Razorpay; `refund.processed` updates status; SMS sent; audited | Critical | Ph1 |
| TC-PAY-21 | N | Refund over the captured amount | Captured 12000, refunded 4000 | Admin tries to refund 9000 | Rejected: cap is 8000 (captured minus refunded), checked in one transaction | Critical | Ph1 |
| TC-PAY-22 | E | Concurrent refunds | Captured 12000 | Two admins refund 8000 each at once | One succeeds; the other is refused; total refunded never exceeds 12000 | Critical | Ph1 |
| TC-PAY-23 | N | Refund failure | Razorpay sandbox returns `refund.failed` | Process webhook | Refund marked failed; admin alerted; retry possible; customer not told it succeeded | High | Ph1 |
| TC-PAY-24 | F | Razorpay outage switch | Admin turns off online checkout | Customer A with a mixed cart; Customer A with a staples cart | Banner shown; mixed cart cannot be placed; staples-only COD still works for non-defaulters | High | Ph1 |
| TC-PAY-25 | E | Customer abandons Razorpay | Order pending | Close the checkout sheet | Order stays pending until expiry; cart restorable; no duplicate Razorpay order on retry within the window | Medium | Ph1 |
| TC-PAY-26 | F | UPI intent on Android | Real low-end Android phone, staging | Pay with a UPI app via intent | App switch and return work; confirmation appears after webhook | High | Ph1 |
| TC-PAY-27 | F | Checkout encourages paying staples online | Customer A (not flagged); carts: staples only, and mixed | Open checkout for each cart; then switch to pay staples on delivery and place the order | "Pay all online" is shown first and preselected, with encouraging copy in Telugu and English; "Pay staples on delivery" stays visible and selectable in one tap; switching recomputes the split correctly; the order places with the COD part. A flagged customer sees only online payment (TC-COD-05) | High | Ph1 |

## COD eligibility and COD defaulters

COD is allowed only for lines whose resolved `cod_eligible` flag is true (rice and pulses), with no amount limit, and never for a customer the admin has flagged as a COD defaulter. Flagging is manual only: these cases also prove that nothing in the system flags a customer automatically.

| ID | Type | Case | Preconditions | Steps | Expected | Priority | Phase |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TC-COD-01 | F | No COD amount limit | Customer A; cart 20 x rice 25 kg = 2,900,000 paise (Rs 29,000) | Choose pay on delivery | Accepted; no cap error; `cod_payable_paise` 2900000 | Critical | Ph1 |
| TC-COD-02 | N | Old Rs 500 cap absent | Cart Rs 501 of dal | Choose COD | Accepted; no `cod_cap` setting exists in admin settings or API | Critical | Ph1 |
| TC-COD-03 | N | API refuses COD for a non-eligible line | Cart: tomato only | Call POST /orders with `payment_method: cod` directly | 422 `cod_not_allowed`; no order created | Critical | Ph1 |
| TC-COD-04 | N | Forged split | Mixed cart | Send a request that puts tomato in the COD part | Server recomputes the split from DB flags; tomato stays online; forged values ignored | Critical | Ph1 |
| TC-COD-05 | F | Flagged customer, staples cart | Customer B flagged | Open checkout with rice + dal | COD option absent; message "Online payment required for this order" without exposing the label wording to others; whole amount via Razorpay | Critical | Ph1 |
| TC-COD-06 | F | Flagged customer, mixed cart | Customer B flagged; mixed cart | Checkout | Whole order prepaid online (173000); no COD part | Critical | Ph1 |
| TC-COD-07 | N | Flagged customer forces COD via API | Customer B | POST /orders with `payment_method: cod` | 422 `cod_not_allowed` with reason; no order | Critical | Ph1 |
| TC-COD-08 | F | Admin flags with a reason | Customer A clean | Admin flags A with reason "Refused delivery 13 Dec" | Flag set; `cod_flag_event` row with actor, time, reason; audit entry with before/after | Critical | Ph1 |
| TC-COD-09 | N | Flag without a reason | Admin on A's page | Submit flag with an empty or whitespace reason | Rejected; flag unchanged | High | Ph1 |
| TC-COD-10 | F | Admin clears the flag | Customer B flagged | Admin clears with reason "Paid dues" | COD available again from the next quote; clear event and audit entry recorded; history shows both events | Critical | Ph1 |
| TC-COD-11 | E | Flag set while an order is open | Customer A has a confirmed COD order for this Sunday | Admin flags A on Thursday | Existing order keeps its COD terms and shows the defaulter marker on the manifest; new orders and edits that add lines need full prepayment | High | Ph1 |
| TC-COD-12 | E | Flag set during checkout | A's quote shows COD | Admin flags A; A submits the order | Server rechecks at placement and rejects COD; A is asked to pay online | Critical | Ph1 |
| TC-COD-13 | N | No automatic flag after failures | Customer A | Record 3, then 10 failed COD deliveries | A is not flagged; failure count shows 3, then 10 on the admin page; no setting named no-show threshold blocks COD | Critical | Ph1 |
| TC-COD-14 | F | Failure tracking for the admin | A has 2 failed COD deliveries | Admin opens A's page and the COD failure feed | Count 2 with dates, orders, reasons; link to flag manually | High | Ph1 / Ph2 |
| TC-COD-15 | N | Flag never shown to customers | Customer B flagged | Inspect every customer API response (`/me`, quote, orders, errors) and screens as B and as another customer | No field, label or text reveals the defaulter flag or reason to B's peers; B sees only that online payment is required | Critical | Ph1 |
| TC-COD-16 | F | Flag on the manifest | Customer B's order in the batch | Print manifest; open rider view | "COD defaulter" marker on B's stop (prepaid, nothing to collect) | High | Ph1 / Ph2 |
| TC-COD-17 | N | Non-admin cannot flag | Rider R1, Customer A | Call the flag endpoint as each | 403; nothing changed | Critical | Ph1 |
| TC-COD-18 | F | Assisted order respects COD rules | Admin places a phone order for B (flagged) and A (mixed cart) | Place both | B: Razorpay payment link for the full amount; A: link for the online part, staples COD | High | Ph1 |
| TC-COD-19 | E | Reorder and edit respect flags | A's last order had COD; A is now flagged | Use reorder-last or edit an order | Rebuilt cart reprices and requires full prepayment | Medium | Ph3 |
| TC-COD-20 | F | Short COD line reduces the collectible | Dal line short at packing | Admin marks short | `cod_payable_paise` reduced by the line value; manifest amount updated; no refund needed | Critical | Ph1 |

## Delivery and rider

In Phase 1 the admin records outcomes from a printed manifest; in Phase 2 riders use their own view, which must work offline in villages with weak signal. A rider sees only their own batch. When a delivery fails, everything the customer prepaid is refunded in full.

| ID | Type | Case | Preconditions | Steps | Expected | Priority | Phase |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TC-DLV-01 | F | Build batches per route | Slot closed, orders packed | Admin builds batches and assigns R1 to AVN | One batch per route; stops ordered by village; every packed order in exactly one batch | Critical | Ph1 |
| TC-DLV-02 | F | Printable manifest | Batch for R1 | Print manifest | Per stop: recipient name and phone, address and landmark, lines, cash to collect, "Prepaid" marker for fully paid orders, "COD defaulter" marker where flagged; totals of cash expected | Critical | Ph1 |
| TC-DLV-03 | F | Admin records outcomes from paper | Returned manifest | Enter delivered, failed with reason, cash collected per stop | Orders move to `delivered` or `failed`; COD payments `collected` or `not_collected`; failed COD adds 1 to the failure count, no flag | Critical | Ph1 |
| TC-DLV-04 | F | Rider sees own batch only | R1 and R2 have batches | R1 opens rider view | Only R1's stops, in village order, with call and map links and amount to collect | Critical | Ph2 |
| TC-DLV-05 | N | Rider opens another rider's batch | R1 logged in | Request R2's batch and a stop id from R2's batch | 403 for both; no data leaked | Critical | Ph2 |
| TC-DLV-06 | F | Delivered, COD collected | Split-paid order, cash due 161000 | R1 marks delivered, cash 161000 | Order `delivered`; COD `collected` 161000 by R1; customer SMS | Critical | Ph2 |
| TC-DLV-07 | F | Delivered, COD paid by UPI at the door | Cash due 161000 | R1 records UPI 161000 | Recorded as UPI collected; counted separately in reconciliation | High | Ph2 |
| TC-DLV-08 | E | Partial acceptance | Customer rejects 1 kg tomato (prepaid) and 1 kg dal (COD) | R1 marks per-line rejection | Order `partially_delivered`; worker refunds 4000 for tomato; cash due reduced by 16000; per-line outcomes stored | Critical | Ph2 |
| TC-DLV-09 | F | Failed delivery, not home | COD order | R1 marks failed, reason "not home" | Order `failed`; COD `not_collected`; failure count +1; customer not flagged; stock returned per policy | Critical | Ph2 |
| TC-DLV-10 | E | Failed delivery of a split-paid order | Online part 12000 captured | R1 marks failed | Everything prepaid, including any delivery fee, refunded in full automatically; audit and SMS | High | Ph2 |
| TC-DLV-11 | N | Wrong cash amount | Cash due 161000 | R1 enters 200000, then 150000 | Over-collection blocked or warned; short collection requires a reason and shows as variance | High | Ph2 |
| TC-DLV-12 | E | Offline outcome queue | Rider phone offline | Record 5 outcomes offline; reconnect | Stop list loads from cache; outcomes queue in IndexedDB with `client_recorded_at`; sync once on reconnect | Critical | Ph2 |
| TC-DLV-13 | E | Idempotent resubmission | Outcome sent; response lost | Client resends with the same key | One outcome, one COD record; no double count | Critical | Ph2 |
| TC-DLV-14 | E | Conflicting outcomes | Stop marked delivered offline by R1, failed by admin online | Sync | Conflict surfaced to the admin; never two collected amounts for one order | High | Ph2 |
| TC-DLV-15 | N | Rider acts after the batch is reconciled | Batch reconciled | R1 submits an outcome | Rejected; admin correction required and audited | Medium | Ph2 |
| TC-DLV-16 | F | COD reconciliation, no variance | R1 expected cash 500000, UPI 100000 | Admin records handover 500000 cash, 100000 UPI | Batch reconciled; variance 0 | Critical | Ph2 |
| TC-DLV-17 | E | COD reconciliation with variance | Expected 500000, received 498000 | Record handover | Variance -2000 shown per rider; `cod.reconciliation_variance_paise` alert; slot stays incomplete until resolved or accepted with a reason | Critical | Ph2 |
| TC-DLV-18 | F | Slot completes when all batches reconcile | 4 batches | Reconcile all | Slot `completed`; weekly totals match the sum of batches | High | Ph2 |
| TC-DLV-19 | F | Out-for-delivery SMS | Batch dispatched | Dispatch | Each customer gets one SMS with rider phone and village window | Medium | Ph2 |
| TC-DLV-20 | E | Rider view on a low-end phone | 2 GB RAM Android, 3G | Load a 40-stop batch | Usable within 5 s on first load, instantly from cache after; text readable in sunlight mode | Medium | Ph2 |
| TC-DLV-21 | F | Signature captured on delivery | R1 at a stop, online | Customer signs on R1's screen; R1 enters the receiver's name; marks delivered | Signature image stored in the private S3 bucket and linked to the stop with receiver name, rider and UTC time; order becomes delivered only after the image is stored | Critical | Ph2 |
| TC-DLV-22 | N | No signature, no delivered status | R1 at a stop | Try to mark delivered without signing in the UI; then call the outcome API with delivered and no signature | Button disabled until signed; API returns 422 signature\_required; order and COD records unchanged | Critical | Ph2 |
| TC-DLV-23 | E | Signature rule by outcome | Stops for delivered, partly rejected and failed outcomes | Record each outcome | Delivered and partly rejected both require a signature (the screen lists accepted lines before signing); failed requires a reason and a location photo, but no signature | Critical | Ph2 |
| TC-DLV-24 | E | Signature captured offline | R1's phone offline | Capture signatures at 3 stops offline; close and reopen the app; reconnect | Signatures survive the restart in IndexedDB; each uploads with its outcome on reconnect, once (idempotent); server status turns delivered only when the image arrives; a failed upload retries and the stop shows "pending sync" | Critical | Ph2 |
| TC-DLV-25 | N | Blank or trivial signature | R1 at a stop | Submit an empty pad, a single dot, then clear and re-sign | Empty and below-minimum strokes rejected with a prompt; clear works; re-signed image accepted | Medium | Ph2 |
| TC-DLV-26 | F | Admin views the signature | Delivered order with signature; Admin X | Open order detail; view signature | Image shown through a presigned URL valid 5 minutes or less, with receiver name, rider and time; each view written to the audit log | High | Ph2 |
| TC-DLV-27 | N | Signature access restricted | Signature stored for A's order | Request it as Customer B, Rider R2, Rider R1 after sync, unauthenticated, by direct S3 object URL, and with an expired presigned URL | All denied; bucket blocks public access; object keys are not guessable; the local copy is deleted from R1's device after upload; signature never appears in logs or SMS | Critical | Ph2 |
| TC-DLV-28 | F | Signature on the printed manifest during the pilot | Ph1 paper manifest | Print manifest; admin records a delivered stop from the returned sheet | Manifest has a signature and receiver-name box per stop; admin must confirm "signature obtained" before saving delivered; sheets kept per the retention policy | High | Ph1 |
| TC-DLV-29 | E | Signature retention and account deletion | Customer A with signed deliveries | A deletes the account; advance the clock 12 months, once with no dispute and once with a dispute open on one order | Signatures and delivery photos kept 12 months (admin setting), longer while a dispute on that order is open, then deleted by lifecycle rule; deletion follows the DPDP policy | Medium | Ph2 |
| TC-DLV-30 | F | Delivery location photo with signature | R1 at a stop, online, location permission granted | Take the photo of the handover spot in the app; collect signature; mark delivered | Photo stored privately with capture time (device), server receipt time (UTC), GPS latitude, longitude and accuracy, rider and stop; order becomes delivered only when photo and signature are both stored | Critical | Ph2 |
| TC-DLV-31 | N | No photo, no delivered status | Signature captured, no photo | Mark delivered in the UI; call the outcome API without a photo | Button disabled until a photo is taken; API returns 422 photo\_required; same for partly rejected; order unchanged | Critical | Ph2 |
| TC-DLV-32 | N | Old or gallery photo | R1 at a stop | Try to attach a gallery image; reuse the photo from the previous stop | Only live camera capture is offered; a photo already used for another stop (same hash) is rejected | High | Ph2 |
| TC-DLV-33 | E | GPS unavailable | Location permission denied, or no fix within 30 s | Take photo and complete the stop | App asks for permission with a reason; the photo is still required; the stop saves with GPS marked unavailable and is flagged for admin review; never a fabricated or last-known stale location without saying so | High | Ph2 |
| TC-DLV-34 | E | Photo taken far from the address | Address has a village location; mismatch distance 200 m (admin setting) | Mock GPS at 199 m, 201 m and 2 km from the location; then change the setting to 500 m | 199 m not flagged; 201 m and 2 km saved and flagged "location mismatch" for admin review with the distance shown; the new setting applies to later stops | Medium | Ph2 |
| TC-DLV-35 | E | Photo captured offline | R1's phone offline, 3G on reconnect | Complete 10 stops offline; restart the app; reconnect | Photos compressed on the phone (about 500 KB or less), kept across restart, uploaded once each with signature and outcome; capture time and GPS kept from the moment of capture; partial upload resumes | Critical | Ph2 |
| TC-DLV-36 | F | Proof of delivery in a dispute | Customer complains "not delivered" for a delivered order | Admin opens the complaint | One view shows photo, signature, receiver name, capture and receipt times, GPS on a map and distance from the address; each view audited | High | Ph2 |
| TC-DLV-37 | N | Photo access and privacy | Photo stored for A's order | Repeat TC-DLV-27's access attempts for the photo; inspect the stored file | All denied except admin; stored image has EXIF stripped (GPS kept only in the database field); local copy deleted from the phone after upload; never in logs, SMS or customer-facing responses | Critical | Ph2 |

## Admin console

The admin console runs the weekly loop: watch the slot, pack after cutoff, resolve short items, dispatch and reconcile. Catalog, COD flag, refund and reconciliation actions are covered in their own sections; these cases cover the rest.

| ID | Type | Case | Preconditions | Steps | Expected | Priority | Phase |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TC-ADM-01 | F | Slot dashboard | Open slot with orders | Open dashboard | Order count, amount paid online, COD due, countdown to Fri 17:00 IST; numbers match the database | High | Ph1 |
| TC-ADM-02 | N | Role gate on every admin route | Customer A and Rider R1 tokens | Call each admin route as each (CI test enumerates routes) | 403 for every route; admin pages not rendered | Critical | Ph1 |
| TC-ADM-03 | F | Orders book filters | 3 villages, mixed payment states | Filter by slot, village, payment state | Correct subsets; mobile numbers masked until revealed | High | Ph1 |
| TC-ADM-04 | F | Pick list after cutoff | Slot closed with 20 orders | Open pick list | Quantities aggregated per variant equal the sum of locked order lines; PDF stored in S3 exports | Critical | Ph1 |
| TC-ADM-05 | N | Pick list before cutoff | Slot open | Request pick list | Refused or marked provisional; never mistaken for final | Medium | Ph1 |
| TC-ADM-06 | F | Packing slips grouped by village | Slot closed | Generate slips | One slip per order, grouped by village, showing paid online, cash to collect, defaulter marker | High | Ph1 |
| TC-ADM-07 | F | Mark short, substitution allowed | Customer chose "replace with similar"; similar item in stock | Mark line short | Substitute added at or below the original price; customer SMS | Medium | Ph1 |
| TC-ADM-08 | F | Assisted phone order | Phone-in customer with a served address | Admin places the order | Order in the current slot; COD rules enforced; online part sent as a Razorpay payment link; audited with the admin as actor | High | Ph1 |
| TC-ADM-09 | F | Customer lookup | Customer A | Search by last 4 digits and by name | Found; addresses, order history, COD failure count, flag status and history shown | High | Ph1 |
| TC-ADM-10 | F | Reveal a masked mobile number | Customer list | Click reveal on A | Full number shown; reveal written to the audit log | High | Ph1 |
| TC-ADM-11 | F | Settings | Admin | Change delivery fee rule and Razorpay outage switch | Saved and audited; no COD cap or no-show threshold setting is offered | High | Ph1 |
| TC-ADM-12 | F | Weekly report | Completed slot | Open report and download CSV | Sales by village and category, stock-outs, refunds, COD failures by village, online vs COD share; CSV totals equal the reconciliation | Medium | Ph3 |
| TC-ADM-13 | N | Admin session security | Admin account | Log in without MFA; idle 30 min | MFA required; session expires per policy | High | Ph1 |

## Audit log

Every admin and money action writes one insert-only `audit_log` row with actor, role, action, target, before and after values, request id, IP and UTC time.

| ID | Type | Case | Preconditions | Steps | Expected | Priority | Phase |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TC-AUD-01 | F | Audited actions write entries | Admin X | Perform each: price change, stock change, category COD flag change, refund, COD defaulter flag and clear, settings change, schedule change, manual slot close, reconciliation, role change, mobile reveal, lockout and unlock | Exactly one entry per action with all fields filled | Critical | Ph1 |
| TC-AUD-02 | F | Before and after values | Rice price 145000 | Change to 148000 | Entry shows before 145000, after 148000 | High | Ph1 |
| TC-AUD-03 | N | Audit log is insert-only | App database role | Attempt UPDATE and DELETE on `audit_log` as `divimart_app` | Permission denied | Critical | Ph0 |
| TC-AUD-04 | E | Failed action is not logged as done | Refund rejected by the cap | Attempt refund | No success entry; a rejected-attempt entry if policy requires; never an entry for a change that rolled back | High | Ph1 |
| TC-AUD-05 | N | No secrets or OTPs in audit data | Any audited action | Inspect entries | No passwords, OTPs, tokens or full card or UPI data; mobile numbers masked | Critical | Ph1 |
| TC-AUD-06 | F | COD flag history | Customer flagged, cleared, flagged again | Open A's history | Three events in order, each with actor and reason, matching the audit log | High | Ph1 |
| TC-AUD-07 | F | Audit search | 1,000 entries | Filter by actor, action, target, date | Correct results within 2 s; read-only view | Medium | Ph1 |

## Security, privacy and non-functional

Mobile numbers and addresses are personal data under the DPDP Act 2023, OTPs and tokens are never logged, and all data stays in AWS Mumbai (ap-south-1) with backups in Hyderabad (ap-south-2). The target is OWASP ASVS Level 2 with an external pen test before the pilot.

| ID | Type | Case | Preconditions | Steps | Expected | Priority | Phase |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TC-SEC-01 | N | Object-level access on every id route | Customers A and B | A requests B's order, address, payment and complaint by id | 404 or 403 every time; covered by an automated IDOR suite | Critical | Ph1 |
| TC-SEC-02 | N | Every route declares roles | Codebase | Run the CI route enumeration test | Fails if any route lacks `require_roles` | Critical | Ph0 |
| TC-SEC-03 | N | No OTP, token or password in logs | Run signup, login, reset, checkout | Grep CloudWatch and Sentry | No OTPs, passwords, JWTs, refresh tokens or cookies; mobiles masked as +91\*\*\*\*\*\*0001; addresses masked; build fails if a log call passes these keys unmasked | Critical | Ph0 |
| TC-SEC-04 | F | OTP stored hashed | OTP issued | Inspect `otp_challenge` | Only an HMAC with the pepper; no plaintext code anywhere in DB or queue payload | Critical | Ph0 |
| TC-SEC-05 | N | SQL injection and XSS | Search, address, admin text fields | Submit standard payloads | Parameterised queries hold; output encoded; CSP blocks inline script | Critical | Ph1 |
| TC-SEC-06 | N | CSRF and cookie scope | Refresh cookie set | Call refresh from another origin | Blocked by `SameSite=Strict` and path scope; access token never in a cookie or localStorage beyond policy | High | Ph0 |
| TC-SEC-07 | F | Security headers and TLS | Staging | Scan with a header checker and testssl | HSTS 1 year, CSP with nonces allowing only Razorpay checkout, `frame-ancestors 'none'`, TLS 1.2+ only; ALB rejects direct access without the CloudFront header | High | Ph0 |
| TC-SEC-08 | N | SMS pumping alarm | Staging | Simulate OTP requests at 3x the 7-day hourly average across many numbers | `sms.sent_per_hour` alarm pages; per-IP limits hold | High | Ph0 |
| TC-SEC-09 | N | Secrets not in repo or images | Repo and images | Run Gitleaks and inspect image layers and Terraform outputs | No keys found; secrets come only from Secrets Manager via environment | Critical | Ph0 |
| TC-SEC-10 | F | Consent captured | New signup | Sign up in Telugu and English | Consent notice shown in the chosen language; version and time stored with the account | High | Ph0 |
| TC-SEC-11 | F | Account deletion | Customer A with past orders | Request deletion | Profile and addresses anonymised; sessions revoked; order and payment records kept for tax without direct identifiers; cannot log in | High | Ph1 |
| TC-SEC-12 | F | Data residency | Production | Inspect RDS, S3, backups, logs regions | Primary data in ap-south-1; backups in ap-south-2; no copies elsewhere | High | Ph1 |
| TC-SEC-13 | N | Webhook endpoint hardening | None | Send 2 MB body; send MSG91 DLR without the secret path token | Body rejected above 1 MB; DLR rejected | High | Ph1 |
| TC-SEC-14 | N | Rider data minimisation | Rider R1 | Inspect rider API responses | Only fields needed for delivery; no order history or other customers' data; data cleared from device after reconciliation | High | Ph2 |
| TC-NFR-01 | F | Cutoff load | Staging sized like production | Simulate 10x expected peak orders per minute in the last 30 minutes before Friday 17:00 | p95 under 1.5 s; no lost or duplicate orders; cutoff job completes within 1 minute | Critical | Ph2 |
| TC-NFR-02 | F | Mobile performance | Mid-range Android on 4G and 3G | Load home, category, cart | Usable within 3 s on 4G; Lighthouse PWA installable | High | Ph1 |
| TC-NFR-03 | F | PWA install and offline shell | Android Chrome | Install to home screen; open offline | Opens to an offline shell with a clear message; cart not lost | Medium | Ph1 |
| TC-NFR-04 | F | Telugu and English parity | Both locales | CI key parity check; switch language on every screen | No missing keys; amounts shown as Rs with Indian grouping (1,45,000.00); times in IST | Medium | Ph3 |
| TC-NFR-05 | F | Backup and restore drill | Production snapshot | Restore to a point in time in staging | Restore completes within the runbook target; data consistent | High | Ph1 |
| TC-NFR-06 | F | Payment and cutoff alarms page | Staging | Trigger webhook backlog over 300 s and a slot open 5 min past cutoff | On-call receives SMS and email within 5 minutes | Critical | Ph1 |
| TC-NFR-07 | F | Accessibility basics | Customer screens | Check contrast, touch targets 44 px, screen reader labels | WCAG 2.1 AA on checkout and cart | Medium | Ph3 |
| TC-NFR-08 | N | No hard-coded strings in the English build | English-only build | Run the lint rule against literal UI text; run the app in a pseudo-locale that wraps every message (for example \[!! Text !!\]); walk every customer, admin and rider screen, error, empty state and SMS template | Lint fails the build on any literal user-facing string; every visible string, API error title and SMS text appears pseudo-localised, so all come from message catalogues | High | Ph1 |
| TC-NFR-09 | F | Toggle hidden until Telugu is enabled | Telugu setting off | Open signup, account menu and settings | No Telugu option shown; app and SMS in English; turning the setting on shows the toggle without a redeploy | Medium | Ph1 |
| TC-NFR-10 | F | Toggle switches every screen | Telugu enabled; Customer A in English | Switch to Telugu from the header toggle; walk home, catalog, cart, checkout split summary, Razorpay hand-off, orders, errors and the rider view; switch back | Every screen changes at once without losing the cart or page; product names use name\_te; API errors return Telugu titles; amounts stay Rs with Indian grouping and times IST; Telugu text fits on a 360 px screen; switching back restores English | High | Ph3 |
| TC-NFR-11 | F | Language choice persists | Telugu enabled | Choose Telugu before login; sign up; reload; log out and in; log in on a second phone | Pre-login choice kept on the device and saved to the profile at signup; Telugu kept after reload, re-login and on the second phone | High | Ph3 |
| TC-NFR-12 | F | SMS follow the chosen language | Telugu DLT templates registered; Customer A set to Telugu | Trigger reset OTP, order confirmed and out for delivery; switch to English and place another order | Telugu SMS sent with the Telugu template and unicode flag while Telugu is chosen; English from the switch onwards; a signup OTP uses the language picked on the signup screen; if a Telugu template is missing, the English one is sent | High | Ph3 |
| TC-NFR-13 | E | Untranslated strings fall back to English | Remove 3 keys from te.json; a product with an empty name\_te | Open the affected screens in Telugu | English text shown for those strings and that product, never a raw key or blank; the missing keys are reported by the CI parity check (warning while Telugu is partial) | Medium | Ph3 |

## Traceability and open questions

Each decision taken on 13 Dec 2026 maps to the cases that prove it, and each phase gate has a named set of cases that must pass first.

| Decision | Cases | Plan tasks |
| --- | --- | --- |
| Orders close Fri 5:00 PM IST, delivery Sunday | TC-SLOT-01 to 09, 11, 18 | P1-ORD-01, P1-ORD-02 |
| Only rice and pulses COD, via `cod_eligible` flag | TC-CAT-06 to 09, TC-COD-03, 04 | P1-CAT-01, P1-CAT-04, P1-ORD-04 |
| No COD amount limit | TC-COD-01, 02, TC-ADM-11 | P1-ORD-04 |
| Split payment on mixed carts | TC-CART-03, TC-PAY-01 to 05, 27, TC-COD-04 | P1-ORD-04, P1-ORD-05, P1-PAY-02 |
| COD defaulter: manual flag with reason, clearable | TC-COD-08 to 12, TC-AUD-06 | P1-CUS-02, P1-ADM-03 |
| Flagged customer gets no COD at all | TC-COD-05 to 07, 18, 19 | P1-CUS-02, P1-ORD-04 |
| No automatic flagging; failures tracked | TC-COD-13, 14, TC-DLV-03, 09 | P1-CUS-03, P2-REC-02 |
| Flag visible to admin and on manifest, never to other customers | TC-COD-15, 16, TC-DLV-02 | P1-DEL-02, P2-RID-01 |
| Every flag change audited | TC-COD-08, 10, TC-AUD-01 | P1-CUS-02 |
| Hosting AWS Mumbai | TC-SEC-12, TC-NFR-05 | P0-INF-01 to 05, P1-OPS-01 |

| Phase gate | Cases that must pass |
| --- | --- |
| Ph0: OTP signup and login end to end on staging | TC-AUTH-01 to 16, 22, 24; TC-SEC-02 to 04, 09 |
| Ph1: pilot week with split payment in one town | All Critical Ph1 cases, with TC-CAT-01 for Repalle 522265, plus TC-SLOT-06 and 08 run once on staging with the real clock on a Friday |
| Ph2: full week across all four towns | All Critical Ph2 cases, TC-CAT-01 for every town, TC-NFR-01 |

**Owner decisions on plan assumptions (13 Dec 2026).** No case now rests on an unconfirmed assumption. Customers may prepay rice and pulses online, and checkout defaults to "Pay all online" (TC-PAY-01, 05, 27). Delivery is free from Rs 300; below that the fee is 10% of the item subtotal, rounded half up to the paisa and fixed at checkout (TC-CART-09, 10, 13, TC-PAY-06). Repalle (522265) is the pilot town. A failed delivery refunds everything prepaid in full (TC-DLV-10). Every delivered order needs the customer's signature and a rider photo of the delivery location with time and GPS (TC-DLV-21 to 37). The app ships in English first with every string in message catalogues; Telugu and an in-app language toggle follow (TC-NFR-08 to 13).

**Open questions that change expected results**

- [ ] Decided 13 Dec 2026: a payment captured before 17:00 whose webhook arrives after cutoff keeps its order. (TC-SLOT-06, TC-SLOT-09)
- [ ] Order at or after cutoff: reject, or offer next Sunday's slot? (TC-SLOT-03)
- [ ] A COD-only order under Rs 300: is the 10% delivery fee collected in cash at the door? (TC-PAY-06)
- [ ] Unlisted village under a served pincode: reject or manual review? (TC-CAT-04)
- [ ] Should a new defaulter flag also force prepayment on an already placed COD order? These cases assume it does not. (TC-COD-11)
- [ ] Admin login MFA and idle timeout are not yet specified in the architecture. (TC-ADM-13)
- [ ] Nagayalanka pincode 521120 is unconfirmed. (TC-CAT-01)
- [ ] Plan default, owner may change: signatures and photos kept 12 months, longer during a dispute. (TC-DLV-29)
- [ ] Plan default, owner may change: failed stops need a location photo and a reason. (TC-DLV-23)
- [ ] Plan default, owner may change: a photo more than 200 m from the address is flagged. (TC-DLV-34)
