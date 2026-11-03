# Order Status Policy

Document ID: `order_status` | Version: `DEMO-1.0`

## Meaning of Normalized Order Statuses (`STAT-01`)
Rule reference: `POL-02`

The system standardizes orders into statuses: created, approved, invoiced, processing, shipped, delivered, canceled, and unavailable.

## Missing Data and Fulfillment Limitations (`STAT-02`)
Rule reference: `POL-09`

Orders in unavailable status or missing payment/item lines are not eligible for self-service actions and must be routed to human staff for operational review.
