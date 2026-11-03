# Access and Verification Policy

Document ID: `access_and_verification` | Version: `DEMO-1.0`

## Order Ownership Identity Verification (`ACC-01`)
Rule reference: `POL-01`

Customers are strictly authorized to look up and manage orders belonging to their own account. Any attempt to access another customer's order is rejected immediately by the server without disclosing any order details or existence.

## Confirmation for Impactful Actions (`ACC-02`)
Rule reference: `POL-01`

Sensitive actions including order cancellations and refund proposals require explicit confirmation from the customer via the secure server interface. The AI agent is prohibited from autonomously fabricating confirmations on behalf of the user.
