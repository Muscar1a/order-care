# Approval and Processing Policy

Document ID: `approval_and_processing` | Version: `DEMO-1.0`

## Customer Confirmation and Approver Review Timeouts (`APP-01`)
Rule reference: `POL-04`

Customer confirmation tokens are valid for 15 minutes by server UTC clock. Approver review cases have a maximum window of 24 hours. After these deadlines, requests automatically expire.

## Single Active Sensitive Proposal Invariant (`APP-02`)
Rule reference: `POL-10`

Only one active sensitive proposal (cancel or refund) is permitted on an order at any given time to eliminate race conditions and conflicting actions.

## Mandatory Reason for Approver Decisions (`APP-03`)
Rule reference: `POL-04`

Approvers are required to provide a reason when approving or rejecting a proposal. Approvers are prohibited from arbitrarily altering the refund amount computed by the server.
