"""The CafeApp class: the menu-driven text interface."""

from datetime import date

from cafe.billing import Bill, CAFE_NAME, PAYMENT_METHODS
from cafe.exceptions import (
    CafeError,
    DataFileError,
    DuplicateItemError,
    ValidationError,
)
from cafe.inputs import (
    ask_choice,
    ask_date,
    ask_int,
    ask_money,
    ask_text,
    ask_yes_no,
)
from cafe.menu import Menu
from cafe.models import MenuItem
from cafe.money import format_money
from cafe.order import MAX_QUANTITY, Order
from cafe.reports import SalesReport

MAIN_OPTIONS = (
    ("1", "View menu"),
    ("2", "Search menu"),
    ("3", "Manage menu"),
    ("4", "New order"),
    ("5", "Sales report"),
    ("0", "Exit"),
)
MANAGE_OPTIONS = (
    ("1", "Add item"),
    ("2", "Change price"),
    ("3", "Switch item on/off"),
    ("4", "Remove item"),
    ("0", "Back"),
)
ORDER_OPTIONS = (
    ("1", "Add item"),
    ("2", "Change quantity"),
    ("3", "Remove item"),
    ("4", "View order"),
    ("5", "Show menu"),
    ("6", "Checkout"),
    ("0", "Cancel order"),
)
REPORT_OPTIONS = (
    ("1", "Today"),
    ("2", "A specific date"),
    ("3", "All orders"),
    ("0", "Back"),
)


class CafeApp:
    """Connects the user to the menu, orders, bills and data files.

    Attributes:
        store: The DataStore used to load and save data.
        menu: The Menu that is currently loaded.
    """

    def __init__(self, store):
        """Keep the data store. The menu is loaded later by load_data."""
        self.store = store
        self.menu = Menu()

    # ----- start-up and main loop -----

    def load_data(self):
        """Read the menu file. Return False if it cannot be used."""
        try:
            self.menu = self.store.load_menu()
        except DataFileError as error:
            print(f"Error: {error}")
            print("Please fix the file and start the program again.")
            return False
        self._show_warnings()
        return True

    def run(self):
        """Show the main menu until the user chooses to exit."""
        print(f"\n=== {CAFE_NAME} order system ===")
        if not self.load_data():
            return
        actions = {
            "1": self.show_menu,
            "2": self.search_menu,
            "3": self.manage_menu,
            "4": self.new_order,
            "5": self.sales_report,
        }
        try:
            while True:
                choice = self._choose("Main menu", MAIN_OPTIONS)
                if choice == "0":
                    break
                try:
                    actions[choice]()
                except CafeError as error:
                    print(f"Error: {error}")
        except (KeyboardInterrupt, EOFError):
            # Ctrl+C or a closed input stream ends the program cleanly.
            print()
        print("Goodbye!")

    @staticmethod
    def _choose(title, options):
        """Print numbered options and return the key the user picks."""
        print(f"\n--- {title} ---")
        for key, label in options:
            print(f"  {key}. {label}")
        keys = [key for key, _ in options]
        return ask_choice("Choose an option: ", keys)

    def _show_warnings(self):
        """Print the warnings collected while reading data files."""
        for warning in self.store.pop_warnings():
            print(f"Warning: {warning}")

    # ----- menu -----

    def show_menu(self):
        """Print every menu item, grouped by category."""
        if len(self.menu) == 0:
            print("\nThe menu is empty.")
            return
        for category, items in self.menu.by_category().items():
            print(f"\n{category}")
            for item in items:
                print(f"  {item}")

    def search_menu(self):
        """Ask for a keyword and print the matching items."""
        keyword = ask_text("Search for: ")
        results = self.menu.search(keyword)
        if not results:
            print(f"No items match '{keyword}'.")
            return
        print(f"\n{len(results)} item(s) found:")
        for item in results:
            print(f"  {item}")

    def manage_menu(self):
        """Show the menu management options until the user goes back."""
        actions = {
            "1": self.add_menu_item,
            "2": self.change_price,
            "3": self.switch_item,
            "4": self.remove_menu_item,
        }
        while True:
            choice = self._choose("Manage menu", MANAGE_OPTIONS)
            if choice == "0":
                return
            try:
                actions[choice]()
            except CafeError as error:
                print(f"Error: {error}")

    def _save_changes(self, draft):
        """Save a changed copy of the menu, then start using it.

        Every menu change is made on a copy (the draft). The draft only
        replaces the current menu after it has been written to
        menu.csv. If saving fails, DataFileError is raised and the menu
        in memory still matches the file.
        """
        try:
            self.store.save_menu(draft)
        except DataFileError as error:
            raise DataFileError(
                f"{error} The menu was not changed."
            ) from error
        self.menu = draft

    def add_menu_item(self):
        """Ask for the details of a new item and save it."""
        code = ask_text("New item code (for example D07): ")
        if self.menu.has_item(code):
            raise DuplicateItemError(
                f"An item with code {code.upper()} already exists."
            )
        name = ask_text("Name: ")
        category = ask_text("Category: ")
        price = ask_money("Price: ")
        item = MenuItem(code, name, category, price)
        draft = self.menu.copy()
        draft.add_item(item)
        self._save_changes(draft)
        print(f"Added {item.name} ({item.code}).")

    def change_price(self):
        """Ask for an item and its new price, then save the menu."""
        draft = self.menu.copy()
        item = draft.get_item(ask_text("Item code: "))
        print(f"Current price of {item.name}: {format_money(item.price)}")
        while True:
            try:
                item.update_price(ask_money("New price: "))
                break
            except ValidationError as error:
                print(f"  {error}")
        self._save_changes(draft)
        print(f"{item.name} now costs {format_money(item.price)}.")

    def switch_item(self):
        """Mark an item as available or not available."""
        draft = self.menu.copy()
        item = draft.get_item(ask_text("Item code: "))
        is_available = item.toggle_availability()
        self._save_changes(draft)
        state = "available" if is_available else "not available"
        print(f"{item.name} is now {state}.")

    def remove_menu_item(self):
        """Delete an item from the menu after a confirmation."""
        draft = self.menu.copy()
        item = draft.get_item(ask_text("Item code: "))
        if not ask_yes_no(f"Remove {item.name} from the menu?"):
            print("Nothing was removed.")
            return
        draft.remove_item(item.code)
        self._save_changes(draft)
        print(f"Removed {item.name}.")

    # ----- orders -----

    def new_order(self):
        """Take an order step by step until checkout or cancel."""
        if not self.menu.available_items():
            print("\nThere are no available items to order.")
            return
        order_id = self.store.next_order_id()
        self._show_warnings()
        table = ask_text("Table number or customer name: ")
        order = Order(order_id, table)
        actions = {
            "1": self._add_to_order,
            "2": self._change_quantity,
            "3": self._remove_from_order,
            "4": self._show_order,
        }
        title = f"Order #{order.order_id} ({order.table})"
        while True:
            choice = self._choose(title, ORDER_OPTIONS)
            try:
                if choice == "0":
                    if order.is_empty() or ask_yes_no("Cancel this order?"):
                        print("Order cancelled.")
                        return
                elif choice == "5":
                    self.show_menu()
                elif choice == "6":
                    self.checkout(order)
                    return
                else:
                    actions[choice](order)
            except CafeError as error:
                print(f"Error: {error}")

    def _add_to_order(self, order):
        """Ask for an item code and quantity and add them to the order."""
        item = self.menu.get_item(ask_text("Item code: "))
        quantity = ask_int("Quantity: ", 1, MAX_QUANTITY)
        line = order.add_item(item, quantity)
        print(f"Added. The order now has {line.quantity} x {line.name}.")

    def _change_quantity(self, order):
        """Ask for an item in the order and its new quantity."""
        code = ask_text("Item code: ")
        quantity = ask_int("New quantity: ", 1, MAX_QUANTITY)
        order.update_quantity(code, quantity)
        print("Quantity updated.")

    def _remove_from_order(self, order):
        """Ask for an item code and take it out of the order."""
        line = order.remove_item(ask_text("Item code: "))
        print(f"Removed {line.name}.")

    def _show_order(self, order):
        """Print the lines of the order and its subtotal."""
        if order.is_empty():
            print("The order is empty.")
            return
        print()
        for line in order.lines():
            print(f"  {line.code:<6}{line}")
        print(f"  Subtotal: {format_money(order.subtotal())}")

    def checkout(self, order):
        """Create the bill, ask for discount and payment, and save it.

        Raises EmptyOrderError if the order has no items.
        """
        bill = Bill(order)
        self._show_order(order)
        while True:
            answer = ask_text(
                "Discount in percent (press Enter for none): ",
                allow_empty=True,
            )
            try:
                bill.apply_discount(answer or 0)
                break
            except ValidationError as error:
                print(f"  {error}")
        choices = "/".join(PAYMENT_METHODS)
        method = ask_choice(f"Payment method ({choices}): ", PAYMENT_METHODS)
        bill.set_payment_method(method)
        self.store.save_bill(bill)
        print()
        print(bill.format_receipt())
        try:
            path = self.store.save_receipt(bill)
            print(f"\nReceipt saved to {path.parent.name}/{path.name}")
        except DataFileError as error:
            # The order is already saved, so only warn about the receipt.
            print(f"Warning: {error}")

    # ----- reports -----

    def sales_report(self):
        """Show sales figures for today, one date or all orders."""
        orders = self.store.load_orders()
        lines = self.store.load_order_lines()
        self._show_warnings()
        report = SalesReport(orders, lines)
        choice = self._choose("Sales report", REPORT_OPTIONS)
        if choice == "0":
            return
        if choice == "1":
            day = date.today().isoformat()
            report = report.for_date(day)
            title = f"Sales for today ({day})"
        elif choice == "2":
            day = ask_date("Date (YYYY-MM-DD): ")
            report = report.for_date(day)
            title = f"Sales for {day}"
        else:
            title = "Sales for all orders"
        print()
        print(report.format_summary(title))
