"""Tests for the DataStore class, using a temporary folder."""

import tempfile
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from cafe.billing import Bill
from cafe.exceptions import DataFileError
from cafe.menu import Menu
from cafe.models import MenuItem
from cafe.order import Order
from cafe.reports import SalesReport
from cafe.storage import DataStore
from tests.helpers import failing_writer


class DataStoreTests(unittest.TestCase):
    """Reading and writing the menu, orders and receipts."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name)
        self.store = DataStore(base / "data", base / "receipts")
        self.espresso = MenuItem("D01", "Espresso", "Drinks", "2.20")
        self.cake = MenuItem("S01", "Carrot Cake", "Sweets", "4.20")

    def make_bill(self, order_id, method="cash"):
        """Return a bill for two espressos and one cake."""
        order = Order(order_id, "Table 1", datetime(2026, 12, 1, 10, 15))
        order.add_item(self.espresso, 2)
        order.add_item(self.cake, 1)
        bill = Bill(order)
        bill.set_payment_method(method)
        return bill

    def write_menu_file(self, text):
        """Create menu.csv with the given text."""
        self.store.data_dir.mkdir(parents=True, exist_ok=True)
        self.store.menu_file.write_text(text, encoding="utf-8")

    def test_missing_files_give_empty_results(self):
        self.assertEqual(len(self.store.load_menu()), 0)
        self.assertEqual(self.store.load_orders(), [])
        self.assertEqual(self.store.load_order_lines(), [])
        self.assertEqual(self.store.next_order_id(), 1)

    def test_menu_round_trip(self):
        self.cake.toggle_availability()
        self.store.save_menu(Menu([self.espresso, self.cake]))
        loaded = self.store.load_menu()
        self.assertEqual(len(loaded), 2)
        self.assertEqual(loaded.get_item("D01").price, Decimal("2.20"))
        self.assertFalse(loaded.get_item("S01").available)
        self.assertEqual(self.store.pop_warnings(), [])

    def test_item_name_with_a_comma_survives(self):
        item = MenuItem("F09", "Ham, Egg and Chips", "Food", "7.50")
        self.store.save_menu(Menu([item]))
        loaded = self.store.load_menu()
        self.assertEqual(loaded.get_item("F09").name, "Ham, Egg and Chips")

    def test_bad_menu_rows_are_skipped_with_a_warning(self):
        self.write_menu_file(
            "code,name,category,price,available\n"
            "D01,Espresso,Drinks,2.20,yes\n"
            "D02,Cappuccino,Drinks,abc,yes\n"
            "D01,Double Espresso,Drinks,3.00,yes\n"
            "D03,Flat White\n"
            "S01,Carrot Cake,Sweets,4.20,no\n"
        )
        menu = self.store.load_menu()
        self.assertEqual(len(menu), 2)
        warnings = self.store.pop_warnings()
        self.assertEqual(len(warnings), 3)
        self.assertIn("line 3", warnings[0])
        self.assertIn("line 4", warnings[1])
        self.assertIn("line 5", warnings[2])
        self.assertEqual(self.store.pop_warnings(), [])

    def test_menu_file_without_required_columns_raises(self):
        self.write_menu_file("code,name\nD01,Espresso\n")
        with self.assertRaises(DataFileError):
            self.store.load_menu()

    def test_empty_menu_file_gives_empty_menu(self):
        self.write_menu_file("")
        self.assertEqual(len(self.store.load_menu()), 0)

    def test_saved_bills_can_be_loaded(self):
        self.store.save_bill(self.make_bill(1))
        self.store.save_bill(self.make_bill(2, "card"))
        orders = self.store.load_orders()
        self.assertEqual([order["order_id"] for order in orders], [1, 2])
        self.assertEqual(orders[0]["total"], Decimal("9.46"))
        self.assertEqual(orders[0]["date"], "2026-12-01")
        self.assertEqual(orders[1]["payment"], "card")
        lines = self.store.load_order_lines()
        self.assertEqual(len(lines), 4)
        self.assertEqual(lines[0]["name"], "Espresso")
        self.assertEqual(lines[0]["quantity"], 2)

    def test_header_is_written_only_once(self):
        self.store.save_bill(self.make_bill(1))
        self.store.save_bill(self.make_bill(2))
        text = self.store.orders_file.read_text(encoding="utf-8")
        self.assertEqual(text.count("order_id"), 1)
        self.assertEqual(len(text.splitlines()), 3)

    def test_next_order_id_follows_the_highest_saved_id(self):
        self.store.save_bill(self.make_bill(7))
        self.store.save_bill(self.make_bill(3))
        self.assertEqual(self.store.next_order_id(), 8)

    def test_bad_order_rows_are_skipped_with_a_warning(self):
        self.store.save_bill(self.make_bill(1))
        with open(self.store.orders_file, "a", encoding="utf-8") as handle:
            handle.write("two,2026-12-01,10:20,Table 5,1,x,x,x,x,cash\n")
        self.assertEqual(len(self.store.load_orders()), 1)
        warnings = self.store.pop_warnings()
        self.assertEqual(len(warnings), 1)
        self.assertIn("orders.csv line 3", warnings[0])

    def test_save_receipt(self):
        path = self.store.save_receipt(self.make_bill(5))
        self.assertEqual(path.name, "receipt_0005.txt")
        text = path.read_text(encoding="utf-8")
        self.assertIn("Order #0005", text)
        self.assertIn("TOTAL", text)

    def test_unwritable_location_raises_data_file_error(self):
        # A file where the data folder should be makes writing impossible.
        blocker = self.store.data_dir
        blocker.write_text("not a folder", encoding="utf-8")
        with self.assertRaises(DataFileError):
            self.store.save_menu(Menu([self.espresso]))


class FailedWriteTests(unittest.TestCase):
    """What is left on disk when a write fails, and after a retry."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name)
        self.store = DataStore(base / "data", base / "receipts")
        self.espresso = MenuItem("D01", "Espresso", "Drinks", "2.20")
        self.cake = MenuItem("S01", "Carrot Cake", "Sweets", "4.20")

    def make_bill(self, order_id):
        """Return a bill of 9.46 for two espressos and one cake."""
        order = Order(order_id, "Table 1", datetime(2026, 12, 1, 10, 15))
        order.add_item(self.espresso, 2)
        order.add_item(self.cake, 1)
        return Bill(order)

    def save_with_failure(self, bill, file_name, partial=False):
        """Try to save a bill while writes to one file fail."""
        writer = failing_writer(self.store, file_name, partial=partial)
        with patch.object(self.store, "_write_csv", writer):
            with self.assertRaisesRegex(DataFileError, file_name):
                self.store.save_bill(bill)

    def save_with_failed_order_commit(self, bill):
        """Fail the order file replacement after the lines are live."""
        real_replace = Path.replace

        def replace(path, target):
            if target == self.store.orders_file:
                raise OSError("Permission denied")
            return real_replace(path, target)

        with patch.object(Path, "replace", replace):
            with self.assertRaisesRegex(DataFileError, "orders.csv"):
                self.store.save_bill(bill)

    def test_menu_file_survives_a_save_that_fails_half_way(self):
        self.store.save_menu(Menu([self.espresso]))

        def half_written(path, *args):
            path.write_text("code,name\nD0", encoding="utf-8")
            raise OSError("No space left on device")

        with patch.object(self.store, "_write_csv", half_written):
            with self.assertRaises(DataFileError):
                self.store.save_menu(Menu([self.espresso, self.cake]))
        loaded = self.store.load_menu()
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded.get_item("D01").price, Decimal("2.20"))
        self.assertEqual(self.store.pop_warnings(), [])

    def test_nothing_is_saved_when_the_lines_cannot_be_written(self):
        bill = self.make_bill(1)
        self.save_with_failure(bill, "order_items.csv")
        self.assertEqual(self.store.load_orders(), [])
        self.assertEqual(self.store.load_order_lines(), [])

    def test_order_does_not_count_until_its_file_is_replaced(self):
        bill = self.make_bill(1)
        self.save_with_failed_order_commit(bill)
        # The lines reached the disk, but without an order row the
        # sale is not counted and the order number is still free.
        self.assertEqual(self.store.load_orders(), [])
        self.assertEqual(len(self.store.load_order_lines()), 2)
        self.assertEqual(self.store.next_order_id(), 1)
        report = SalesReport(
            self.store.load_orders(), self.store.load_order_lines()
        )
        self.assertEqual(report.total_revenue(), Decimal("0.00"))
        self.assertEqual(report.top_items(), [])
        self.store.save_bill(bill)
        self.assertEqual(len(self.store.load_orders()), 1)
        self.assertEqual(len(self.store.load_order_lines()), 2)

    def test_retry_after_partial_writes_leaves_one_complete_order(self):
        self.store.save_bill(self.make_bill(1))
        bill = self.make_bill(2)
        original_orders = self.store.orders_file.read_bytes()
        original_lines = self.store.lines_file.read_bytes()
        for file_name in ("order_items.csv", "orders.csv"):
            with self.subTest(file_name=file_name):
                self.save_with_failure(bill, file_name, partial=True)
                self.assertEqual(
                    self.store.orders_file.read_bytes(), original_orders
                )
                self.assertEqual(
                    self.store.lines_file.read_bytes(), original_lines
                )
                self.assertEqual(list(self.store.data_dir.glob("*.tmp")), [])
        self.store.save_bill(bill)
        orders = self.store.load_orders()
        lines = self.store.load_order_lines()
        self.assertEqual([order["order_id"] for order in orders], [1, 2])
        self.assertEqual([line["order_id"] for line in lines], [1, 1, 2, 2])
        report = SalesReport(orders, lines)
        self.assertEqual(report.total_revenue(), Decimal("18.92"))
        self.assertEqual(report.top_items(1), [("Espresso", 4)])

    def test_retry_replaces_an_old_partial_order_row(self):
        self.store.save_bill(self.make_bill(1))
        with open(self.store.orders_file, "a", encoding="utf-8") as handle:
            handle.write("2,")
        self.assertEqual(self.store.next_order_id(), 2)
        self.store.pop_warnings()
        self.store.save_bill(self.make_bill(2))
        orders = self.store.load_orders()
        lines = self.store.load_order_lines()
        self.assertEqual([order["order_id"] for order in orders], [1, 2])
        self.assertEqual([line["order_id"] for line in lines], [1, 1, 2, 2])
        self.assertEqual(self.store.pop_warnings(), [])

    def test_saving_the_same_bill_twice_keeps_one_order(self):
        bill = self.make_bill(1)
        self.store.save_bill(bill)
        self.store.save_bill(bill)
        self.assertEqual(len(self.store.load_orders()), 1)
        self.assertEqual(len(self.store.load_order_lines()), 2)

    def test_leftover_lines_are_replaced_by_the_next_order(self):
        # Order 1 fails while saving and is then cancelled. The next
        # order gets the same number and must not inherit its lines.
        self.save_with_failed_order_commit(self.make_bill(1))
        order = Order(1, "Table 9", datetime(2026, 12, 1, 11, 0))
        order.add_item(self.cake, 3)
        self.store.save_bill(Bill(order))
        lines = self.store.load_order_lines()
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0]["name"], "Carrot Cake")
        self.assertEqual(lines[0]["quantity"], 3)


if __name__ == "__main__":
    unittest.main()
