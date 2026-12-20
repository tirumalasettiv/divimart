# 0007. A weekly order is placed a day before the cutoff and paid by link

Status: proposed, 2026-12-20

## Decision

The worker places a customer's standing order 24 hours before the cutoff (Thursday 17:00 for a Friday
17:00 cutoff), at that day's prices. A text goes out a day earlier, so the customer can change the
basket or skip the week. Any online part is paid through a link in a second text, until the cutoff.

## Why

Nobody is at a screen when the order is placed, and only a customer can approve an online payment.
Automatic debits (UPI AutoPay) need Razorpay's approval and a mandate from each customer, so the
weekly order uses the same payment link as an order taken by phone. One day leaves time to pay, or to
cancel a confirmed order. An order nobody pays for is dropped at the cutoff and gives its stock back.

- What is sold out is left out, and the customer is told. If nothing is left, or the address is gone,
  nothing is ordered and the customer is asked to order in the shop.
- A customer who may no longer pay cash is asked to pay everything online. While online payment is
  switched off, rice and pulses are ordered with cash on delivery.
- If an admin closes orders early, that week is lost and the customer gets a text.
- A basket first saved after Thursday 17:00 starts with the next delivery.
- Stock is held from Thursday for orders that may never be paid for. If that hurts, place them later
  or ask for payment sooner.
