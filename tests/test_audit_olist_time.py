import unittest
from datetime import datetime

from scripts.audit_olist_time import (
    ORDER_FIELDS,
    audit_times,
    delivery_timing,
    parse_timestamp,
)


def order(order_id="001", state="delivered", **changes):
    row = dict(
        zip(
            ORDER_FIELDS,
            [
                "2018-01-01 10:00:00",
                "2018-01-01 11:00:00",
                "2018-01-02 10:00:00",
                "2018-01-03 15:00:00",
                "2018-01-03 00:00:00",
            ],
        )
    )
    return {"order_id": order_id, "order_status": state, **row, **changes}


class TimeTests(unittest.TestCase):
    def test_strict_timestamp_and_missing_fields(self):
        self.assertIsNone(parse_timestamp(""))
        self.assertIsNone(parse_timestamp("  "))
        self.assertEqual(
            parse_timestamp("2020-02-29 01:02:03"), datetime(2020, 2, 29, 1, 2, 3)
        )
        for value in (
            "2018-02-29 00:00:00",
            "2018-01-01",
            "2018-01-01T00:00:00",
            "2018-01-01 00:00:00Z",
            "2018-01-01 00:00:00-03:00",
            "2018-01-01 24:00:00",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_timestamp(value)

    def test_delivery_uses_calendar_date_and_handles_missing(self):
        estimate = datetime(2018, 1, 3)
        for actual, expected in [
            (datetime(2018, 1, 2, 23, 59, 59), ("early", -1)),
            (datetime(2018, 1, 3, 23, 59, 59), ("on_time", 0)),
            (datetime(2018, 1, 4), ("late", 1)),
            (datetime(2018, 1, 9), ("late", 6)),
            (datetime(2018, 1, 10), ("late", 7)),
            (None, ("unknown", None)),
        ]:
            with self.subTest(actual=actual):
                self.assertEqual(delivery_timing(actual, estimate), expected)
        self.assertEqual(delivery_timing(estimate, None), ("unknown", None))

    def test_reversed_pairs_are_detected_even_with_missing_middle_timestamp(self):
        row = order(
            order_approved_at="",
            order_delivered_carrier_date="2017-12-31 12:00:00",
            order_estimated_delivery_date="2018-01-01 00:00:00",
        )
        summary, issues = audit_times([row], [], [])
        codes = {issue["issue"] for issue in issues}
        self.assertIn("carrier_before_purchase", codes)
        self.assertNotIn("carrier_before_approved", codes)
        self.assertNotIn("estimated_date_before_purchase_date", codes)
        self.assertIn("missing_required_order_approved_at", codes)
        self.assertEqual(summary["fields"]["orders.order_approved_at"]["missing"], 1)
        self.assertNotIn("carrier_before_approved", summary["comparisons"])

    def test_equal_timestamps_are_valid_and_source_is_unchanged(self):
        row = order(**dict.fromkeys(ORDER_FIELDS, "2018-01-01 12:00:00"))
        before = dict(row)
        summary, issues = audit_times([row], [], [])
        self.assertEqual(issues, [])
        self.assertEqual(summary["delivery_timing"]["on_time"], 1)
        self.assertEqual(row, before)
        self.assertFalse(summary["time_assumption"]["verified"])
        self.assertFalse(summary["time_assumption"]["converted_to_utc"])

    def test_missing_unfinished_delivery_is_not_overdue_or_an_anomaly(self):
        row = order(
            state="created",
            order_approved_at="",
            order_delivered_carrier_date="",
            order_delivered_customer_date="",
        )
        summary, issues = audit_times([row], [], [])
        self.assertEqual(issues, [])
        self.assertEqual(summary["delivery_timing"]["unknown"], 1)
        self.assertEqual(summary["delivery_timing"]["late"], 0)

    def test_invalid_time_and_status_conflict_preserve_raw_evidence(self):
        bad = order(order_approved_at="not-a-date")
        other = order("002", state="canceled")
        summary, issues = audit_times([bad, other], [], [])
        self.assertEqual(summary["fields"]["orders.order_approved_at"]["invalid"], 1)
        self.assertIn("not-a-date", [issue["first_value"] for issue in issues])
        self.assertEqual(
            summary["issue_counts"]["non_delivered_with_delivery_timestamp"], 1
        )

    def test_item_and_review_checks_count_rows_and_distinct_orders(self):
        items = [
            {
                "order_id": "001",
                "order_item_id": str(i),
                "shipping_limit_date": "2018-01-01 10:30:00",
            }
            for i in (1, 2)
        ]
        reviews = [
            {
                "order_id": "001",
                "review_id": "r1",
                "review_creation_date": "2017-12-31 00:00:00",
                "review_answer_timestamp": "2017-12-30 00:00:00",
            }
        ]
        summary, issues = audit_times([order()], items, reviews)
        self.assertEqual(summary["issue_counts"]["shipping_limit_before_approved"], 2)
        self.assertEqual(
            summary["issue_order_counts"]["shipping_limit_before_approved"], 1
        )
        self.assertEqual(summary["issue_counts"]["review_creation_before_purchase"], 1)
        self.assertEqual(summary["issue_counts"]["review_answer_before_creation"], 1)
        self.assertTrue(
            any(issue["first_value"] == "2018-01-01 11:00:00" for issue in issues)
        )

    def test_duplicate_keys_and_orphans_fail(self):
        item = {
            "order_id": "missing",
            "order_item_id": "1",
            "shipping_limit_date": "2018-01-01 00:00:00",
        }
        for orders, items in (([order(), order()], []), ([order()], [item])):
            with self.subTest(items=items), self.assertRaises(ValueError):
                audit_times(orders, items, [])

    def test_far_shipping_deadline_is_reported_without_inventing_a_threshold(self):
        items = [
            {
                "order_id": "001",
                "order_item_id": str(i),
                "shipping_limit_date": f"2020-01-{i:02} 00:00:00",
            }
            for i in range(1, 7)
        ]
        summary, issues = audit_times([order()], items, [])
        self.assertEqual(len(summary["largest_shipping_gaps"]), 5)
        self.assertEqual(
            summary["largest_shipping_gaps"][0]["shipping_limit"], "2020-01-06 00:00:00"
        )
        self.assertEqual(summary["largest_shipping_gaps"][0]["calendar_days"], 735)
        self.assertFalse(any(issue["source"] == "items" for issue in issues))


if __name__ == "__main__":
    unittest.main()
