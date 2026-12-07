"""Tests for the Bill class."""

import unittest
from datetime import datetime
from decimal import Decimal

from cafe.billing import Bill
from cafe.exceptions import EmptyOrderError, ValidationError
from cafe.models import MenuItem
from cafe.order import Order


def make_order():
    """Return an order with a subtotal of exactly 10.00."""
    order = Order(12, "Table 2", datetime(2026, 12, 1, 9, 30))
    order.add_item(MenuItem("F02", "Cheese Toastie", "Food", "5.90"), 1)
    order.add_item(MenuItem("X01", "House Coffee", "Drinks", "2.05"), 2)
    return order


class BillTests(unittest.TestCase):
    """Discount, tax, totals and the receipt."""

    def setUp(self):
        self.bill = Bill(make_order())

    def test_empty_order_cannot_be_billed(self):
        with self.assertRaises(EmptyOrderError):
            Bill(Order(1, "Table 1"))

    def test_totals_without_discount(self):
        self.assertEqual(self.bill.subtotal(), Decimal("10.00"))
        self.assertEqual(self.bill.discount_amount(), Decimal("0.00"))
        self.assertEqual(self.bill.tax_amount(), Decimal("1.00"))
        self.assertEqual(self.bill.total(), Decimal("11.00"))

    def test_totals_with_discount(self):
        self.bill.apply_discount("10")
        self.assertEqual(self.bill.discount_amount(), Decimal("1.00"))
        self.assertEqual(self.bill.tax_amount(), Decimal("0.90"))
        self.assertEqual(self.bill.total(), Decimal("9.90"))

    def test_amounts_are_rounded_to_cents(self):
        order = Order(1, "Table 1")
        order.add_item(MenuItem("A01", "Small Cookie", "Sweets", "3.35"), 1)
        bill = Bill(order)
        bill.apply_discount("15")
        # 15 % of 3.35 is 0.5025, and 10 % of 2.85 is 0.285.
        self.assertEqual(bill.discount_amount(), Decimal("0.50"))
        self.assertEqual(bill.tax_amount(), Decimal("0.29"))
        self.assertEqual(bill.total(), Decimal("3.14"))

    def test_full_discount_gives_a_total_of_zero(self):
        self.bill.apply_discount(100)
        self.assertEqual(self.bill.total(), Decimal("0.00"))

    def test_invalid_discounts_are_rejected(self):
        for bad_discount in ("-5", "101", "ten", "nan"):
            with self.subTest(discount=bad_discount):
                with self.assertRaises(ValidationError):
                    self.bill.apply_discount(bad_discount)
        self.assertEqual(self.bill.discount_percent, Decimal("0"))

    def test_payment_method(self):
        self.assertEqual(self.bill.payment_method, "cash")
        self.bill.set_payment_method(" Card ")
        self.assertEqual(self.bill.payment_method, "card")
        with self.assertRaises(ValidationError):
            self.bill.set_payment_method("cheque")

    def test_custom_tax_rate(self):
        bill = Bill(make_order(), tax_rate="0.07")
        self.assertEqual(bill.tax_amount(), Decimal("0.70"))

    def test_to_row(self):
        self.bill.apply_discount("12.5")
        self.bill.set_payment_method("card")
        self.assertEqual(self.bill.to_row(), {
            "order_id": 12,
            "date": "2026-12-01",
            "time": "09:30",
            "table": "Table 2",
            "items": 3,
            "subtotal": "10.00",
            "discount": "1.25",
            "tax": "0.88",
            "total": "9.63",
            "payment": "card",
        })

    def test_receipt_text(self):
        self.bill.apply_discount("12.5")
        receipt = self.bill.format_receipt()
        self.assertIn("Order #0012", receipt)
        self.assertIn(" 2 x House Coffee", receipt)
        self.assertIn("Discount (12.5%)", receipt)
        self.assertIn("Tax (10%)", receipt)
        self.assertIn("9.63 EUR", receipt)
        for line in receipt.splitlines():
            self.assertLessEqual(len(line), 40)

    def test_receipt_has_no_discount_line_without_discount(self):
        self.assertNotIn("Discount", self.bill.format_receipt())


if __name__ == "__main__":
    unittest.main()
