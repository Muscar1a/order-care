import csv
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from scripts.profile_olist import profile_table, relation_summary


class ProfileTests(unittest.TestCase):
    def test_bom_keys_missing_cells_multiline_text_and_leading_zero(self):
        columns = ["order_id", "line_id", "customer_id", "text"]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.csv"
            with path.open("w", encoding="utf-8-sig", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(columns)
                writer.writerows(
                    [
                        ["001", "1", "00012", "hai\ndòng"],
                        ["001", "2", "00012", ""],
                        ["001", "2", "00012", "   "],
                        ["002", "", "00013", "đủ"],
                    ]
                )
            result, values, _ = profile_table(
                path, columns, [("order_id", "line_id")], ["customer_id"]
            )
        self.assertEqual(result["rows"], 4)
        self.assertEqual(result["missing"]["text"], {"rows": 2, "percent": 50.0})
        self.assertEqual(
            result["keys"][0],
            {
                "columns": ["order_id", "line_id"],
                "distinct_complete_keys": 2,
                "missing_rows": 1,
                "duplicate_groups": 1,
                "rows_in_duplicate_groups": 2,
                "excess_rows": 1,
                "examples": [{"key": ["001", "2"], "rows": 2}],
            },
        )
        self.assertEqual(values["customer_id"], {"00012": 3, "00013": 1})

    def test_relations_count_rows_and_distinct_values_in_both_directions(self):
        result = relation_summary(
            Counter({"00001": 2, "absent": 3, "": 1, " ": 2}),
            Counter({"00001": 4, "unused": 2}),
        )
        self.assertEqual(
            result,
            {
                "missing_child_rows": 3,
                "orphan_rows": 3,
                "orphan_distinct_values": 1,
                "orphan_examples": ["absent"],
                "unreferenced_parent_values": 1,
                "unreferenced_parent_rows": 2,
                "unreferenced_parent_examples": ["unused"],
                "repeated_parent_values": 2,
            },
        )

    def test_order_states_include_missing_fields(self):
        columns = ["order_id", "order_status", "delivered_at"]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.csv"
            path.write_text(
                "order_id,order_status,delivered_at\n001,shipped,\n002,delivered,2018-01-01\n",
                encoding="utf-8",
            )
            result, _, states = profile_table(path, columns, [("order_id",)], [])
        self.assertEqual(result["states"], {"delivered": 1, "shipped": 1})
        self.assertEqual(result["missing_by_state"]["shipped"]["delivered_at"], 1)
        self.assertEqual(states, {"001": "shipped", "002": "delivered"})

    def test_invalid_headers_width_and_empty_tables_fail(self):
        for content in ("wrong\n1\n", "id\n1,2\n", "id\n", ""):
            with (
                self.subTest(content=content),
                tempfile.TemporaryDirectory() as directory,
            ):
                path = Path(directory) / "sample.csv"
                path.write_text(content, encoding="utf-8")
                with self.assertRaises(ValueError):
                    profile_table(path, ["id"], [("id",)], [])


if __name__ == "__main__":
    unittest.main()
