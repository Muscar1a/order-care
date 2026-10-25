# Refund Policy

Document ID: `refund` | Version: `DEMO-1.0`

## Refund for Late Delivery Exceeding 7 Days (`REF-01`)
Rule reference: `POL-04` | SHA-256 hash: `8abc54bf6cd9dbb8d0bee44eef2e46bf6e1224b26f78f75949ea19b46b86ecc8`

If an order is undelivered and the business date is overdue by at least 7 days past the estimated delivery date, the customer is eligible to submit a full 100% refund proposal (in centavos). This proposal strictly requires approver review.

## Refund for Canceled Orders (`REF-02`)
Rule reference: `POL-07` | SHA-256 hash: `5d841f386e7524dfc343a42601abfb08806e40193ad118bc48e135b2bf90c1ec`

Canceled orders with valid reconciled payments are eligible to submit a full refund proposal for approver review.

## Delivered Orders Disallow Automatic Refunds (`REF-03`)
Rule reference: `POL-02` | SHA-256 hash: `a5b4ff13ffc4be8116018f08c2720ea9fd94cecff8365d47a1f2524469dcd7ed`

Successfully delivered orders are not eligible for automatic refund proposals, even if fulfillment delays occurred prior to final receipt.

## Prevention of Over-Refund and Double Refunds (`REF-04`)
Rule reference: `POL-11` | SHA-256 hash: `895963852a770eebb7ee1df28a85b153067b7e83f875c275515ab1a45957dbe1`

The sum of simulated refunds and active reservations must not exceed the reconciled payment cap. An order already fully refunded cannot receive additional refund proposals.
