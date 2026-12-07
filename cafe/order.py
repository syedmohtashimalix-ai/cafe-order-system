"""Order and OrderLine classes: what one customer is buying."""

from datetime import datetime
from decimal import Decimal

from cafe.exceptions import (
    ItemNotFoundError,
    ItemUnavailableError,
    ValidationError,
)
from cafe.money import format_money

# Column names of order_items.csv, in the order they are written.
LINE_FIELDS = (
    "order_id", "code", "name", "unit_price", "quantity", "line_total",
)
MAX_QUANTITY = 50


def check_quantity(quantity):
    """Return quantity as a whole number, or raise ValidationError."""
    try:
        number = int(quantity)
        if not isinstance(quantity, (str, bytes, bytearray)) and (
            quantity != number
        ):
            raise ValueError
    except (TypeError, ValueError, OverflowError):
        raise ValidationError("Quantity must be a whole number.") from None
    if number < 1 or number > MAX_QUANTITY:
        raise ValidationError(
            f"Quantity must be between 1 and {MAX_QUANTITY}."
        )
    return number


class OrderLine:
    """One line of an order: an item, its price and how many.

    The name and price are copied from the menu item when the line is
    created. A later price change on the menu does not change an order
    that is already being taken.

    Attributes:
        code: Code of the menu item.
        name: Name of the menu item.
        unit_price: Price of one unit as a Decimal.
        quantity: How many units were ordered.
    """

    def __init__(self, code, name, unit_price, quantity):
        """Store the item details and check the quantity.

        Code, name and unit price are stored as given. Order.add_item
        takes them from a MenuItem, which has already checked them.
        """
        self.code = code
        self.name = name
        self.unit_price = unit_price
        self.quantity = check_quantity(quantity)

    def set_quantity(self, quantity):
        """Replace the quantity with a new valid value."""
        self.quantity = check_quantity(quantity)

    def add_quantity(self, extra):
        """Increase the quantity, keeping it within the allowed range."""
        self.quantity = check_quantity(self.quantity + check_quantity(extra))

    def line_total(self):
        """Return unit price multiplied by quantity."""
        return self.unit_price * self.quantity

    def to_row(self, order_id):
        """Return the line as a dictionary for the CSV writer."""
        return {
            "order_id": order_id,
            "code": self.code,
            "name": self.name,
            "unit_price": f"{self.unit_price:.2f}",
            "quantity": self.quantity,
            "line_total": f"{self.line_total():.2f}",
        }

    def __str__(self):
        """Return the line as it appears on the receipt."""
        amount = format_money(self.line_total())
        return f"{self.quantity:>2} x {self.name:<24}{amount:>11}"


class Order:
    """The items one table or customer has ordered.

    Attributes:
        order_id: Number that identifies the order.
        table: Table number or customer name typed by staff.
        created_at: Date and time the order was started.
        _lines: Dictionary that maps an item code to its OrderLine.
    """

    def __init__(self, order_id, table, created_at=None):
        """Start an empty order. created_at defaults to the current time."""
        self.order_id = order_id
        self.table = str(table).strip()
        self.created_at = created_at or datetime.now()
        self._lines = {}

    def add_item(self, item, quantity=1):
        """Add a menu item, or raise the quantity if it is already there.

        Raises ItemUnavailableError if the item is switched off and
        ValidationError if the quantity is not allowed.
        """
        if not item.available:
            raise ItemUnavailableError(
                f"{item.name} is not available right now."
            )
        if item.code in self._lines:
            self._lines[item.code].add_quantity(quantity)
        else:
            self._lines[item.code] = OrderLine(
                item.code, item.name, item.price, quantity
            )
        return self._lines[item.code]

    def _get_line(self, code):
        """Return the line for this code or raise ItemNotFoundError."""
        key = code.strip().upper()
        if key not in self._lines:
            raise ItemNotFoundError(f"Item '{key}' is not in this order.")
        return self._lines[key]

    def update_quantity(self, code, quantity):
        """Set a new quantity for an item that is already in the order."""
        self._get_line(code).set_quantity(quantity)

    def remove_item(self, code):
        """Take an item out of the order and return its line."""
        line = self._get_line(code)
        del self._lines[line.code]
        return line

    def lines(self):
        """Return the order lines in the order they were added."""
        return list(self._lines.values())

    def subtotal(self):
        """Return the sum of all line totals before discount and tax."""
        total = Decimal("0.00")
        for line in self._lines.values():
            total += line.line_total()
        return total

    def total_items(self):
        """Return the number of units in the order."""
        return sum(line.quantity for line in self._lines.values())

    def is_empty(self):
        """Return True if nothing has been added yet."""
        return not self._lines
