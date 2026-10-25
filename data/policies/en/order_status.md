# Order Status Policy

Document ID: `order_status` | Version: `DEMO-1.0`

## Meaning of Normalized Order Statuses (`STAT-01`)
Rule reference: `POL-02` | SHA-256 hash: `b1dd34e4a5d830e53fd73ccb9af0e08475c6847f582f20891196a6c8ebfc1894`

The system standardizes orders into statuses: created, approved, invoiced, processing, shipped, delivered, canceled, and unavailable.

## Missing Data and Fulfillment Limitations (`STAT-02`)
Rule reference: `POL-09` | SHA-256 hash: `16218f4e201db31f30ab128ccda5b71919a60d7f0cad2a3eaed4b3bdc8e5d4fa`

Orders in unavailable status or missing payment/item lines are not eligible for self-service actions and must be routed to human staff for operational review.
