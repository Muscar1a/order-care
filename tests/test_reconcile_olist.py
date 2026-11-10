import csv
import hashlib
import tempfile
import unittest
from pathlib import Path

from scripts.olist_csv import verified_rows
from scripts.reconcile_olist import reconcile, to_centavos


def item(order_id, line, price, freight="0.00"):
    return {
        "order_id": order_id,
        "order_item_id": line,
        "price": price,
        "freight_value": freight,
    }


def payment(order_id, line, amount, installments="1", method="credit_card"):
    return {
        "order_id": order_id,
        "payment_sequential": line,
        "payment_value": amount,
        "payment_installments": installments,
        "payment_type": method,
    }


class MoneyTests(unittest.TestCase):
    def test_exact_centavos_without_rounding_or_float(self):
        for text, expected in [
            ("0.01", 1),
            ("0.10", 10),
            ("19.90", 1990),
            ("-0.01", -1),
            ("0", 0),
            ("12.3", 1230),
            ("123456789012345678901234567890.12", 12345678901234567890123456789012),
        ]:
            with self.subTest(text=text):
                self.assertEqual(to_centavos(text), expected)
        for text in ("", " ", "0.001", "1,20", "NaN", "Infinity", "1e2"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                to_centavos(text)

    def test_multiple_items_payments_and_installments_do_not_multiply_money(self):
        summary, rows = reconcile(
            [{"order_id": "001", "order_status": "delivered"}],
            [item("001", "1", "10.00", "1.00"), item("001", "2", "20.00", "2.00")],
            [
                payment("001", "1", "30.00", "12"),
                payment("001", "2", "3.00", method="voucher"),
            ],
        )
        self.assertEqual(rows[0]["expected_centavos"], 3300)
        self.assertEqual(rows[0]["paid_centavos"], 3300)
        self.assertEqual(rows[0]["delta_centavos"], 0)
        self.assertEqual(rows[0]["order_id"], "001")
        self.assertEqual(summary["groups"], {"matched": 1})
        self.assertEqual(summary["multiple_items_and_payments"], 1)

    def test_missing_tables_and_invalid_amounts_are_not_zero_or_matched(self):
        orders = [{"order_id": str(i), "order_status": "created"} for i in range(5)]
        summary, rows = reconcile(
            orders,
            [item("0", "1", "1.00"), item("2", "1", "-1.00"), item("3", "1", "1.00")],
            [
                payment("1", "1", "1.00"),
                payment("2", "1", "1.00"),
                payment("3", "1", "0.001"),
            ],
        )
        self.assertEqual(
            summary["groups"],
            {
                "invalid_amounts": 2,
                "missing_both": 1,
                "missing_items": 1,
                "missing_payments": 1,
            },
        )
        self.assertTrue(all(row["delta_centavos"] is None for row in rows))
        self.assertIsNone(rows[0]["paid_centavos"])
        self.assertIsNone(rows[1]["expected_centavos"])
        self.assertEqual(summary["amount_fields"]["price"]["negative_rows"], 1)

    def test_one_centavo_and_cancelling_deltas_stay_mismatched(self):
        summary, rows = reconcile(
            [{"order_id": str(i), "order_status": "delivered"} for i in range(2)],
            [item("0", "1", "1.00"), item("1", "1", "1.00")],
            [payment("0", "1", "0.99"), payment("1", "1", "1.01")],
        )
        self.assertEqual(summary["groups"], {"mismatched": 2})
        self.assertEqual(summary["comparable_net_delta_centavos"], 0)
        self.assertEqual(summary["mismatch_buckets"]["one_centavo"], 2)
        self.assertEqual([row["delta_centavos"] for row in rows], [-1, 1])

    def test_zero_payment_and_installments_are_reported_without_rewriting_amount(self):
        summary, rows = reconcile(
            [{"order_id": "1", "order_status": "canceled"}],
            [item("1", "1", "0.00")],
            [payment("1", "1", "0.00", "0", "not_defined")],
        )
        self.assertEqual(rows[0]["paid_centavos"], 0)
        self.assertEqual(rows[0]["zero_payment_rows"], 1)
        self.assertEqual(rows[0]["invalid_installment_rows"], 1)
        self.assertEqual(summary["payment_methods"]["not_defined"]["zero_rows"], 1)

    def test_duplicate_keys_and_orphans_stop_reconciliation(self):
        order = {"order_id": "1", "order_status": "created"}
        for orders, items, payments in (
            ([order, order], [], []),
            ([order], [item("2", "1", "1")], []),
            ([order], [item("1", "1", "1")] * 2, []),
            ([order], [], [payment("1", "1", "1")] * 2),
        ):
            with (
                self.subTest(items=items, payments=payments),
                self.assertRaises(ValueError),
            ):
                reconcile(orders, items, payments)

    def test_source_bom_shape_count_and_digest(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.csv"
            with path.open("w", encoding="utf-8-sig", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(["id", "amount"])
                writer.writerow(["001", "1.00"])
            entry = {
                "path": path.name,
                "columns": ["id", "amount"],
                "rows_excluding_header": 1,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
            self.assertEqual(
                list(verified_rows(Path(directory), entry)),
                [{"id": "001", "amount": "1.00"}],
            )
            for changes in (
                {"sha256": "wrong"},
                {"rows_excluding_header": 2},
                {"columns": ["wrong"]},
            ):
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    list(verified_rows(Path(directory), {**entry, **changes}))


if __name__ == "__main__":
    unittest.main()
