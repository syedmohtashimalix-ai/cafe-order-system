"""Helper functions for money values.

Prices are stored as Decimal instead of float so that totals do not
pick up rounding errors (with floats, 0.1 + 0.2 is not exactly 0.3).
"""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from cafe.exceptions import ValidationError

CURRENCY = "EUR"
CENT = Decimal("0.01")


def round_money(amount):
    """Round a Decimal to two places, with halves rounded up."""
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def to_money(value):
    """Convert a number or text to a Decimal with two decimal places.

    A comma is accepted as the decimal separator, so both "3.50" and
    "3,50" work. Raises ValidationError if the value is not a number.
    """
    text = str(value).strip().replace(",", ".")
    try:
        amount = Decimal(text)
        if not amount.is_finite():
            raise InvalidOperation
        return round_money(amount)
    except InvalidOperation:
        raise ValidationError(f"'{value}' is not a valid amount.") from None


def format_money(amount):
    """Return an amount as text, for example '4.50 EUR'."""
    return f"{amount:.2f} {CURRENCY}"
