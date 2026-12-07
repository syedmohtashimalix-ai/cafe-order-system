"""Tests for the Menu class."""

import unittest

from cafe.exceptions import DuplicateItemError, ItemNotFoundError
from cafe.menu import Menu
from cafe.models import MenuItem


class MenuTests(unittest.TestCase):
    """Adding, finding and removing items."""

    def setUp(self):
        self.menu = Menu([
            MenuItem("S01", "Carrot Cake", "Sweets", "4.20"),
            MenuItem("D02", "Cappuccino", "Drinks", "3.40"),
            MenuItem("D01", "Espresso", "Drinks", "2.20"),
            MenuItem("D06", "Iced Tea", "Drinks", "3.00", available=False),
        ])

    def test_length(self):
        self.assertEqual(len(self.menu), 4)
        self.assertEqual(len(Menu()), 0)

    def test_get_item_ignores_case_and_spaces(self):
        self.assertEqual(self.menu.get_item(" d01 ").name, "Espresso")

    def test_get_unknown_item_raises(self):
        with self.assertRaises(ItemNotFoundError):
            self.menu.get_item("X99")

    def test_duplicate_code_raises(self):
        with self.assertRaises(DuplicateItemError):
            self.menu.add_item(MenuItem("d01", "Ristretto", "Drinks", "2.40"))
        self.assertEqual(self.menu.get_item("D01").name, "Espresso")

    def test_has_item(self):
        self.assertTrue(self.menu.has_item("s01"))
        self.assertFalse(self.menu.has_item("S02"))

    def test_remove_item(self):
        removed = self.menu.remove_item("S01")
        self.assertEqual(removed.name, "Carrot Cake")
        self.assertFalse(self.menu.has_item("S01"))
        with self.assertRaises(ItemNotFoundError):
            self.menu.remove_item("S01")

    def test_all_items_are_sorted(self):
        codes = [item.code for item in self.menu.all_items()]
        self.assertEqual(codes, ["D01", "D02", "D06", "S01"])

    def test_available_items_leave_out_switched_off_items(self):
        codes = [item.code for item in self.menu.available_items()]
        self.assertEqual(codes, ["D01", "D02", "S01"])

    def test_search(self):
        names = [item.name for item in self.menu.search("drinks")]
        self.assertEqual(names, ["Espresso", "Cappuccino", "Iced Tea"])
        self.assertEqual(self.menu.search("pizza"), [])

    def test_copy_is_independent(self):
        draft = self.menu.copy()
        draft.get_item("D01").update_price("9.99")
        draft.remove_item("S01")
        self.assertEqual(len(draft), 3)
        self.assertEqual(len(self.menu), 4)
        self.assertEqual(str(self.menu.get_item("D01").price), "2.20")

    def test_by_category(self):
        groups = self.menu.by_category()
        self.assertEqual(list(groups), ["Drinks", "Sweets"])
        self.assertEqual(len(groups["Drinks"]), 3)
        self.assertEqual(groups["Sweets"][0].code, "S01")


if __name__ == "__main__":
    unittest.main()
