# Approval and Processing Policy

Document ID: `approval_and_processing` | Version: `DEMO-1.0`

## Customer Confirmation and Approver Review Timeouts (`APP-01`)
Rule reference: `POL-04` | SHA-256 hash: `26b2aa58ef9f295b217093f773bb9ad270daaaee2563e45a3643dff51b5d5cfb`

Customer confirmation tokens are valid for 15 minutes by server UTC clock. Approver review cases have a maximum window of 24 hours. After these deadlines, requests automatically expire.

## Single Active Sensitive Proposal Invariant (`APP-02`)
Rule reference: `POL-10` | SHA-256 hash: `ab5b09a7281c1bf14fc3b1841a522b4f1347befbad28dfd32707b0045755640a`

Only one active sensitive proposal (cancel or refund) is permitted on an order at any given time to eliminate race conditions and conflicting actions.

## Mandatory Reason for Approver Decisions (`APP-03`)
Rule reference: `POL-04` | SHA-256 hash: `a3c3a5129c5d5f03a74171b1aa107b34ca375ade01ae18efae407a9856407b4b`

Approvers are required to provide a reason when approving or rejecting a proposal. Approvers are prohibited from arbitrarily altering the refund amount computed by the server.
