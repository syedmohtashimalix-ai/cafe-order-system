"""Tests for the money helpers and the MenuItem class."""

import unittest
from decimal import Decimal

from cafe.exceptions import ValidationError
from cafe.models import MenuItem
from cafe.money import format_money, to_money


class MoneyTests(unittest.TestCase):
    """to_money and format_money."""

    def test_rounds_to_two_places(self):
        self.assertEqual(to_money("2.345"), Decimal("2.35"))
        self.assertEqual(to_money(3), Decimal("3.00"))

    def test_accepts_comma_as_decimal_separator(self):
        self.assertEqual(to_money("3,50"), Decimal("3.50"))

    def test_rejects_values_that_are_not_numbers(self):
        for bad_value in ("abc", "", "nan", "1.2.3", None):
            with self.subTest(value=bad_value):
                with self.assertRaises(ValidationError):
                    to_money(bad_value)

    def test_format_money(self):
        self.assertEqual(format_money(Decimal("4.5")), "4.50 EUR")


class MenuItemTests(unittest.TestCase):
    """Creating, changing and converting menu items."""

    def setUp(self):
        self.item = MenuItem("d02", " Cappuccino ", "drinks", "3.40")

    def test_values_are_cleaned(self):
        self.assertEqual(self.item.code, "D02")
        self.assertEqual(self.item.name, "Cappuccino")
        self.assertEqual(self.item.category, "Drinks")
        self.assertEqual(self.item.price, Decimal("3.40"))
        self.assertTrue(self.item.available)

    def test_invalid_details_are_rejected(self):
        bad_details = (
            ("", "Tea", "Drinks", "2.00"),
            ("TOOLONG", "Tea", "Drinks", "2.00"),
            ("D 1", "Tea", "Drinks", "2.00"),
            ("D09", "", "Drinks", "2.00"),
            ("D09", "x" * 25, "Drinks", "2.00"),
            ("D09", "Tea", " ", "2.00"),
        )
        for details in bad_details:
            with self.subTest(details=details):
                with self.assertRaises(ValidationError):
                    MenuItem(*details)

    def test_invalid_prices_are_rejected(self):
        for bad_price in ("0", "-1", "1000", "free"):
            with self.subTest(price=bad_price):
                with self.assertRaises(ValidationError):
                    MenuItem("D09", "Tea", "Drinks", bad_price)

    def test_update_price(self):
        self.item.update_price("3,60")
        self.assertEqual(self.item.price, Decimal("3.60"))

    def test_update_price_keeps_old_price_when_invalid(self):
        with self.assertRaises(ValidationError):
            self.item.update_price("-2")
        self.assertEqual(self.item.price, Decimal("3.40"))

    def test_toggle_availability(self):
        self.assertFalse(self.item.toggle_availability())
        self.assertFalse(self.item.available)
        self.assertTrue(self.item.toggle_availability())

    def test_matches_ignores_case(self):
        self.assertTrue(self.item.matches("CAPP"))
        self.assertTrue(self.item.matches("drinks"))
        self.assertTrue(self.item.matches("d02"))
        self.assertFalse(self.item.matches("cake"))

    def test_row_round_trip(self):
        self.item.toggle_availability()
        copy = MenuItem.from_row(self.item.to_row())
        self.assertEqual(copy.to_row(), self.item.to_row())
        self.assertFalse(copy.available)

    def test_from_row_with_missing_column(self):
        row = {"code": "D01", "name": "Espresso", "category": "Drinks"}
        with self.assertRaises(ValidationError):
            MenuItem.from_row(row)

    def test_from_row_rejects_invalid_availability(self):
        row = self.item.to_row()
        for value in ("", "false", "true", "N/A"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValidationError, "Availability"):
                    MenuItem.from_row({**row, "available": value})
        self.assertFalse(MenuItem.from_row({**row, "available": " NO "})
                         .available)

    def test_text_shows_unavailable_items(self):
        self.assertNotIn("not available", str(self.item))
        self.item.toggle_availability()
        self.assertIn("not available", str(self.item))


if __name__ == "__main__":
    unittest.main()
