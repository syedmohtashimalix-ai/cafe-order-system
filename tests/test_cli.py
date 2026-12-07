"""Tests that run the whole program with simulated user input."""

import contextlib
import io
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from cafe.cli import CafeApp
from cafe.menu import Menu
from cafe.models import MenuItem
from cafe.reports import SalesReport
from cafe.storage import DataStore
from tests.helpers import failing_writer


class CafeAppTests(unittest.TestCase):
    """Typical sessions from the main menu to exit."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name)
        self.store = DataStore(base / "data", base / "receipts")
        self.store.save_menu(Menu([
            MenuItem("D01", "Espresso", "Drinks", "2.20"),
            MenuItem("D06", "Iced Tea", "Drinks", "3.00", available=False),
            MenuItem("F01", "Butter Croissant", "Food", "2.50"),
        ]))

    def run_app(self, answers):
        """Run the program with the given answers and return its output."""
        output = io.StringIO()
        self.app = CafeApp(self.store)
        with patch("builtins.input", side_effect=answers):
            with contextlib.redirect_stdout(output):
                self.app.run()
        return output.getvalue()

    def test_exit(self):
        output = self.run_app(["0"])
        self.assertIn("Main menu", output)
        self.assertTrue(output.endswith("Goodbye!\n"))

    def test_invalid_menu_choices_are_asked_again(self):
        output = self.run_app(["9", "abc", "", "0"])
        self.assertEqual(output.count("Please choose one of"), 3)

    def test_view_and_search_menu(self):
        output = self.run_app(["1", "2", "crois", "2", "pizza", "0"])
        self.assertIn("Iced Tea", output)
        self.assertIn("(not available)", output)
        self.assertIn("1 item(s) found:", output)
        self.assertIn("No items match 'pizza'.", output)

    def test_complete_order_is_saved(self):
        answers = [
            "4", "Table 3",
            "1", "d01", "2",
            "1", "F01", "1",
            "6", "", "card",
            "0",
        ]
        output = self.run_app(answers)
        self.assertIn("Order #0001", output)
        self.assertIn("7.59 EUR", output)
        self.assertIn("Receipt saved to receipts/receipt_0001.txt", output)
        orders = self.store.load_orders()
        self.assertEqual(len(orders), 1)
        self.assertEqual(orders[0]["total"], Decimal("7.59"))
        self.assertEqual(orders[0]["payment"], "card")
        self.assertEqual(orders[0]["date"], date.today().isoformat())
        self.assertEqual(len(self.store.load_order_lines()), 2)
        receipt = self.store.receipts_dir / "receipt_0001.txt"
        self.assertTrue(receipt.exists())

    def test_order_with_changes_and_discount(self):
        answers = [
            "4", "Anna",
            "1", "D01", "1",
            "1", "F01", "3",
            "2", "F01", "2",
            "3", "D01",
            "4",
            "6", "150", "20", "cash",
            "0",
        ]
        output = self.run_app(answers)
        self.assertIn("Discount must be between 0 and 100.", output)
        self.assertIn("Discount (20%)", output)
        # 2 x 2.50 = 5.00, minus 20 % = 4.00, plus 10 % tax = 4.40
        self.assertEqual(self.store.load_orders()[0]["total"], Decimal("4.40"))

    def test_errors_inside_an_order_do_not_end_it(self):
        answers = [
            "4", "Table 1",
            "1", "X99",
            "1", "D06", "1",
            "1", "D01", "abc", "0", "51", "1",
            "3", "F01",
            "6", "", "cash",
            "0",
        ]
        output = self.run_app(answers)
        self.assertIn("Error: No menu item with code 'X99'.", output)
        self.assertIn("Error: Iced Tea is not available right now.", output)
        self.assertIn("Please enter a whole number.", output)
        self.assertIn("The number must be at least 1.", output)
        self.assertIn("The number must be at most 50.", output)
        self.assertIn("Error: Item 'F01' is not in this order.", output)
        self.assertEqual(self.store.load_orders()[0]["total"], Decimal("2.42"))

    def test_checkout_of_an_empty_order_is_refused(self):
        output = self.run_app(["4", "Table 1", "6", "0", "0"])
        self.assertIn("Error: Add at least one item before checkout.", output)
        self.assertIn("Order cancelled.", output)
        self.assertEqual(self.store.load_orders(), [])

    def test_cancel_needs_confirmation_when_order_has_items(self):
        answers = ["4", "Table 1", "1", "D01", "1", "0", "n", "0", "y", "0"]
        output = self.run_app(answers)
        self.assertEqual(output.count("Order cancelled."), 1)
        self.assertEqual(self.store.load_orders(), [])

    def test_manage_menu_changes_are_saved(self):
        answers = [
            "3",
            "1", "s01", "Carrot Cake", "sweets", "4,20",
            "1", "D01",
            "2", "D01", "free", "-4", "2.40",
            "3", "D06",
            "4", "F01", "y",
            "4", "X99",
            "0",
            "0",
        ]
        output = self.run_app(answers)
        self.assertIn("Added Carrot Cake (S01).", output)
        self.assertIn("Error: An item with code D01 already exists.", output)
        self.assertIn("'free' is not a valid amount.", output)
        self.assertIn("Price must be between 0.01 and 999.99.", output)
        self.assertIn("Espresso now costs 2.40 EUR.", output)
        self.assertIn("Iced Tea is now available.", output)
        self.assertIn("Removed Butter Croissant.", output)
        self.assertIn("Error: No menu item with code 'X99'.", output)
        menu = self.store.load_menu()
        self.assertEqual(len(menu), 3)
        self.assertEqual(menu.get_item("S01").price, Decimal("4.20"))
        self.assertEqual(menu.get_item("D01").price, Decimal("2.40"))
        self.assertTrue(menu.get_item("D06").available)
        self.assertFalse(menu.has_item("F01"))

    def test_sales_report(self):
        self.run_app(["4", "Table 1", "1", "D01", "2", "6", "", "cash", "0"])
        today = date.today().isoformat()
        answers = ["5", "1", "5", "2", "2020-01-01", "5", "3", "0"]
        output = self.run_app(answers)
        self.assertIn(f"Sales for today ({today})", output)
        self.assertIn("1. Espresso (2 sold)", output)
        self.assertIn("Sales for 2020-01-01", output)
        self.assertIn("No orders found.", output)
        self.assertIn("Sales for all orders", output)

    def test_bad_rows_in_menu_file_show_a_warning(self):
        with open(self.store.menu_file, "a", encoding="utf-8") as handle:
            handle.write("S09,Mystery Cake,Sweets,cheap,yes\n")
        output = self.run_app(["0"])
        self.assertIn("Warning: menu.csv line 5 skipped", output)

    def test_unusable_menu_file_stops_the_program(self):
        self.store.menu_file.write_text("code,name\nD01,Espresso\n")
        output = self.run_app([])
        self.assertIn("Error: menu.csv is missing the column(s)", output)
        self.assertNotIn("Main menu", output)

    def test_closed_input_ends_the_program_cleanly(self):
        output = self.run_app(["1", EOFError()])
        self.assertTrue(output.endswith("Goodbye!\n"))

    def test_checkout_retry_after_failed_save_records_the_sale_once(self):
        answers = [
            "4", "Table 1",
            "1", "D01", "2",
            "6", "", "cash",
            "6", "", "cash",
            "0",
        ]
        # The first checkout cannot write orders.csv; the second can.
        writer = failing_writer(self.store, "orders.csv")
        with patch.object(self.store, "_write_csv", writer):
            output = self.run_app(answers)
        self.assertEqual(output.count("Error: Could not write orders.csv"), 1)
        self.assertEqual(output.count("Receipt saved to"), 1)
        orders = self.store.load_orders()
        lines = self.store.load_order_lines()
        self.assertEqual(len(orders), 1)
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0]["quantity"], 2)
        report = SalesReport(orders, lines)
        self.assertEqual(report.total_revenue(), Decimal("4.84"))
        self.assertEqual(report.top_items(), [("Espresso", 2)])

    def test_menu_is_unchanged_when_saving_fails(self):
        answers = [
            "3",
            "1", "S01", "Carrot Cake", "Sweets", "4.20",
            "2", "D01", "9.99",
            "3", "D06",
            "4", "F01", "y",
            "0",
            "1",
            "0",
        ]
        writer = failing_writer(self.store, "menu.csv.tmp", failures=4)
        with patch.object(self.store, "_write_csv", writer):
            output = self.run_app(answers)
        self.assertEqual(output.count("The menu was not changed."), 4)
        for message in ("Added", "now costs", "is now", "Removed"):
            self.assertNotIn(message, output)
        # The menu in memory is the same as before the four attempts.
        menu = self.app.menu
        self.assertEqual(len(menu), 3)
        self.assertFalse(menu.has_item("S01"))
        self.assertEqual(menu.get_item("D01").price, Decimal("2.20"))
        self.assertFalse(menu.get_item("D06").available)
        self.assertTrue(menu.has_item("F01"))
        # It also still matches the file.
        saved = self.store.load_menu()
        self.assertEqual(
            [item.to_row() for item in saved.all_items()],
            [item.to_row() for item in menu.all_items()],
        )

    def test_ctrl_c_ends_the_program_cleanly(self):
        # Ctrl+C in the middle of an order raises KeyboardInterrupt.
        output = self.run_app(["4", "Table 1", "1", KeyboardInterrupt()])
        self.assertTrue(output.endswith("Goodbye!\n"))
        self.assertEqual(self.store.load_orders(), [])


if __name__ == "__main__":
    unittest.main()
