"""Tests for the Order and OrderLine classes."""

import unittest
from decimal import Decimal

from cafe.exceptions import (
    ItemNotFoundError,
    ItemUnavailableError,
    ValidationError,
)
from cafe.models import MenuItem
from cafe.order import MAX_QUANTITY, Order, OrderLine


class OrderLineTests(unittest.TestCase):
    """A single line of an order."""

    def setUp(self):
        self.line = OrderLine("D01", "Espresso", Decimal("2.20"), 2)

    def test_line_total(self):
        self.assertEqual(self.line.line_total(), Decimal("4.40"))

    def test_set_and_add_quantity(self):
        self.line.set_quantity(5)
        self.line.add_quantity(2)
        self.assertEqual(self.line.quantity, 7)

    def test_invalid_quantities_are_rejected(self):
        for bad_quantity in (0, -1, MAX_QUANTITY + 1, "two", 2.5, None):
            with self.subTest(quantity=bad_quantity):
                with self.assertRaises(ValidationError):
                    self.line.set_quantity(bad_quantity)
        self.assertEqual(self.line.quantity, 2)

    def test_quantity_validation_is_exact_and_handles_nonfinite_values(self):
        for value in (Decimal("2.00000000000000000001"),
                      Decimal("Infinity"), float("inf"), float("nan")):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    self.line.set_quantity(value)
        for value in ("3", 3.0, Decimal("3.00")):
            with self.subTest(value=value):
                self.line.set_quantity(value)
                self.assertEqual(self.line.quantity, 3)

    def test_add_quantity_cannot_pass_the_maximum(self):
        self.line.set_quantity(MAX_QUANTITY)
        with self.assertRaises(ValidationError):
            self.line.add_quantity(1)
        self.assertEqual(self.line.quantity, MAX_QUANTITY)

    def test_to_row(self):
        row = self.line.to_row(7)
        self.assertEqual(row["order_id"], 7)
        self.assertEqual(row["unit_price"], "2.20")
        self.assertEqual(row["line_total"], "4.40")

    def test_text_is_forty_characters_wide(self):
        self.assertEqual(len(str(self.line)), 40)


class OrderTests(unittest.TestCase):
    """Building up an order."""

    def setUp(self):
        self.espresso = MenuItem("D01", "Espresso", "Drinks", "2.20")
        self.cake = MenuItem("S01", "Carrot Cake", "Sweets", "4.20")
        self.iced_tea = MenuItem("D06", "Iced Tea", "Drinks", "3.00", False)
        self.order = Order(1, " Table 4 ")

    def test_new_order_is_empty(self):
        self.assertTrue(self.order.is_empty())
        self.assertEqual(self.order.table, "Table 4")
        self.assertEqual(self.order.subtotal(), Decimal("0.00"))
        self.assertEqual(self.order.total_items(), 0)

    def test_add_items(self):
        self.order.add_item(self.espresso, 2)
        self.order.add_item(self.cake)
        self.assertFalse(self.order.is_empty())
        self.assertEqual(self.order.total_items(), 3)
        self.assertEqual(self.order.subtotal(), Decimal("8.60"))

    def test_adding_the_same_item_twice_makes_one_line(self):
        self.order.add_item(self.espresso, 1)
        self.order.add_item(self.espresso, 2)
        self.assertEqual(len(self.order.lines()), 1)
        self.assertEqual(self.order.lines()[0].quantity, 3)

    def test_unavailable_item_is_rejected(self):
        with self.assertRaises(ItemUnavailableError):
            self.order.add_item(self.iced_tea)
        self.assertTrue(self.order.is_empty())

    def test_invalid_quantity_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.order.add_item(self.espresso, 0)
        self.assertTrue(self.order.is_empty())

    def test_update_quantity(self):
        self.order.add_item(self.espresso, 1)
        self.order.update_quantity("d01", 4)
        self.assertEqual(self.order.subtotal(), Decimal("8.80"))

    def test_remove_item(self):
        self.order.add_item(self.espresso, 1)
        self.order.add_item(self.cake, 1)
        removed = self.order.remove_item("D01")
        self.assertEqual(removed.name, "Espresso")
        self.assertEqual(self.order.subtotal(), Decimal("4.20"))

    def test_item_that_is_not_in_the_order_raises(self):
        self.order.add_item(self.espresso)
        with self.assertRaises(ItemNotFoundError):
            self.order.remove_item("S01")
        with self.assertRaises(ItemNotFoundError):
            self.order.update_quantity("S01", 2)

    def test_menu_price_change_does_not_change_the_order(self):
        self.order.add_item(self.espresso, 2)
        self.espresso.update_price("9.99")
        self.assertEqual(self.order.subtotal(), Decimal("4.40"))


if __name__ == "__main__":
    unittest.main()
