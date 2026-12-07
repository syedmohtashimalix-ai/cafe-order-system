"""Tests for the SalesReport class."""

import unittest
from decimal import Decimal

from cafe.reports import SalesReport


def make_order(order_id, day, total, payment):
    """Return an order dictionary like DataStore.load_orders() gives."""
    return {
        "order_id": order_id,
        "date": day,
        "time": "10:00",
        "table": "Table 1",
        "total": Decimal(total),
        "payment": payment,
    }


def make_line(order_id, name, quantity, code=None):
    """Return a line dictionary like DataStore.load_order_lines() gives."""
    return {
        "order_id": order_id,
        "code": code or name[:3].upper(),
        "name": name,
        "quantity": quantity,
        "line_total": Decimal("1.00"),
    }


class SalesReportTests(unittest.TestCase):
    """Figures worked out from saved orders."""

    def setUp(self):
        orders = [
            make_order(1, "2026-12-01", "10.00", "cash"),
            make_order(2, "2026-12-01", "5.50", "card"),
            make_order(3, "2026-12-02", "7.00", "card"),
        ]
        lines = [
            make_line(1, "Espresso", 2),
            make_line(1, "Carrot Cake", 1),
            make_line(2, "Cappuccino", 2),
            make_line(3, "Espresso", 3),
            make_line(3, "Flat White", 1),
            make_line(99, "Deleted Order Item", 40),
        ]
        self.report = SalesReport(orders, lines)

    def test_count_revenue_and_average(self):
        self.assertEqual(self.report.order_count(), 3)
        self.assertEqual(self.report.total_revenue(), Decimal("22.50"))
        self.assertEqual(self.report.average_order_value(), Decimal("7.50"))

    def test_average_is_rounded(self):
        report = SalesReport(self.report.orders[:2] + [
            make_order(4, "2026-12-03", "4.51", "cash"),
        ], [])
        # 20.01 / 3 = 6.67
        self.assertEqual(report.average_order_value(), Decimal("6.67"))

    def test_lines_of_unknown_orders_are_ignored(self):
        names = [name for name, _ in self.report.top_items(10)]
        self.assertNotIn("Deleted Order Item", names)

    def test_top_items(self):
        self.assertEqual(self.report.top_items(2), [
            ("Espresso", 5),
            ("Cappuccino", 2),
        ])

    def test_items_with_equal_sales_sort_by_name(self):
        names = [name for name, _ in self.report.top_items(4)]
        self.assertEqual(names[2:], ["Carrot Cake", "Flat White"])

    def test_top_items_keep_shared_names_and_reused_codes_separate(self):
        lines = [
            make_line(1, "Tea", 2, code="D01"),
            make_line(1, "Tea", 3, code="D02"),
            make_line(2, "Tea", 2, code="D01"),
            make_line(3, "Coffee", 1, code="D01"),
        ]
        report = SalesReport(self.report.orders, lines)
        self.assertEqual(report.top_items(), [
            ("Tea [D01]", 4), ("Tea [D02]", 3), ("Coffee", 1),
        ])
        self.assertIn("1. Tea [D01] (4 sold)", report.format_summary("Sales"))

    def test_revenue_by_payment(self):
        self.assertEqual(self.report.revenue_by_payment(), {
            "cash": Decimal("10.00"),
            "card": Decimal("12.50"),
        })

    def test_for_date(self):
        day = self.report.for_date("2026-12-02")
        self.assertEqual(day.order_count(), 1)
        self.assertEqual(day.total_revenue(), Decimal("7.00"))
        self.assertEqual(day.top_items(1), [("Espresso", 3)])
        # The original report is not changed.
        self.assertEqual(self.report.order_count(), 3)

    def test_empty_report(self):
        empty = self.report.for_date("2025-01-01")
        self.assertEqual(empty.order_count(), 0)
        self.assertEqual(empty.total_revenue(), Decimal("0.00"))
        self.assertEqual(empty.average_order_value(), Decimal("0.00"))
        self.assertEqual(empty.top_items(), [])
        self.assertIn("No orders found.", empty.format_summary("Sales"))

    def test_summary_text(self):
        summary = self.report.format_summary("All sales")
        self.assertIn("All sales\n---------", summary)
        self.assertIn("22.50 EUR", summary)
        self.assertIn("Paid by card:", summary)
        self.assertIn("1. Espresso (5 sold)", summary)


if __name__ == "__main__":
    unittest.main()
