"""The MenuItem class: one product on the cafe menu."""

from decimal import Decimal

from cafe.exceptions import ValidationError
from cafe.money import format_money, to_money

# Column names of menu.csv, in the order they are written.
MENU_FIELDS = ("code", "name", "category", "price", "available")
MAX_CODE_LENGTH = 4
MAX_NAME_LENGTH = 24
MAX_PRICE = Decimal("999.99")


class MenuItem:
    """A single product that the cafe sells.

    Attributes:
        code: Short unique code typed by staff, for example "D01".
        name: Name shown on the menu and on receipts.
        category: Group the item belongs to, for example "Drinks".
        price: Price of one unit, stored as a Decimal.
        available: False when the item is sold out or switched off.
    """

    def __init__(self, code, name, category, price, available=True):
        """Clean and check the values. Raises ValidationError if invalid."""
        self.code = str(code).strip().upper()
        self.name = str(name).strip()
        self.category = str(category).strip().title()
        if not self.code.isalnum() or len(self.code) > MAX_CODE_LENGTH:
            raise ValidationError(
                f"Code must be 1 to {MAX_CODE_LENGTH} letters or digits."
            )
        if not self.name or len(self.name) > MAX_NAME_LENGTH:
            raise ValidationError(
                f"Name must be 1 to {MAX_NAME_LENGTH} characters long."
            )
        if not self.category:
            raise ValidationError("Category must not be empty.")
        self.price = self._check_price(price)
        self.available = bool(available)

    @staticmethod
    def _check_price(price):
        """Return the price as money, or raise ValidationError."""
        amount = to_money(price)
        if amount <= 0 or amount > MAX_PRICE:
            raise ValidationError(
                f"Price must be between 0.01 and {MAX_PRICE}."
            )
        return amount

    def update_price(self, new_price):
        """Change the price after checking that it is valid."""
        self.price = self._check_price(new_price)

    def toggle_availability(self):
        """Switch the item on or off and return the new state."""
        self.available = not self.available
        return self.available

    def matches(self, keyword):
        """Return True if keyword is part of the code, name or category."""
        searchable = f"{self.code} {self.name} {self.category}".lower()
        return keyword.strip().lower() in searchable

    def to_row(self):
        """Return the item as a dictionary for the CSV writer."""
        return {
            "code": self.code,
            "name": self.name,
            "category": self.category,
            "price": f"{self.price:.2f}",
            "available": "yes" if self.available else "no",
        }

    @classmethod
    def from_row(cls, row):
        """Build a MenuItem from one row of menu.csv.

        Raises ValidationError if a column is missing or a value is
        not valid.
        """
        values = [row.get(field) for field in MENU_FIELDS]
        if None in values:
            raise ValidationError("one or more columns are missing.")
        code, name, category, price, available = values
        available = str(available).strip().lower()
        if available not in ("yes", "no"):
            raise ValidationError("Availability must be 'yes' or 'no'.")
        return cls(code, name, category, price, available == "yes")

    def __str__(self):
        """Return one line for the printed menu."""
        text = f"{self.code:<6}{self.name:<26}{format_money(self.price):>10}"
        if not self.available:
            text += "  (not available)"
        return text
