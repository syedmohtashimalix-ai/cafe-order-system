"""The Bill class: works out what the customer has to pay."""

from decimal import Decimal, InvalidOperation

from cafe.exceptions import EmptyOrderError, ValidationError
from cafe.money import format_money, round_money

CAFE_NAME = "Corner Cafe"
DEFAULT_TAX_RATE = Decimal("0.10")
PAYMENT_METHODS = ("cash", "card")
RECEIPT_WIDTH = 40
# Column names of orders.csv, in the order they are written.
ORDER_FIELDS = (
    "order_id", "date", "time", "table", "items",
    "subtotal", "discount", "tax", "total", "payment",
)


def percent_text(value):
    """Return a Decimal percentage without trailing zeros (10, 12.5)."""
    return f"{value.normalize():f}"


class Bill:
    """The bill for one order, with discount, tax and payment method.

    Attributes:
        order: The Order being paid.
        tax_rate: Tax as a fraction, for example Decimal("0.10").
        discount_percent: Discount on the subtotal, 0 to 100.
        payment_method: One of PAYMENT_METHODS.
    """

    def __init__(self, order, tax_rate=DEFAULT_TAX_RATE):
        """Create the bill. Raises EmptyOrderError for an empty order."""
        if order.is_empty():
            raise EmptyOrderError("Add at least one item before checkout.")
        self.order = order
        self.tax_rate = Decimal(str(tax_rate))
        self.discount_percent = Decimal("0")
        self.payment_method = PAYMENT_METHODS[0]

    def apply_discount(self, percent):
        """Set the discount in percent. Raises ValidationError if invalid."""
        try:
            value = Decimal(str(percent).strip().replace(",", "."))
        except InvalidOperation:
            raise ValidationError("Discount must be a number.") from None
        if not value.is_finite() or value < 0 or value > 100:
            raise ValidationError("Discount must be between 0 and 100.")
        self.discount_percent = value

    def set_payment_method(self, method):
        """Choose how the bill is paid. Raises ValidationError if unknown."""
        method = str(method).strip().lower()
        if method not in PAYMENT_METHODS:
            choices = ", ".join(PAYMENT_METHODS)
            raise ValidationError(f"Payment method must be one of: {choices}.")
        self.payment_method = method

    def subtotal(self):
        """Return the order subtotal before discount and tax."""
        return self.order.subtotal()

    def discount_amount(self):
        """Return the money taken off by the discount."""
        return round_money(self.subtotal() * self.discount_percent / 100)

    def tax_amount(self):
        """Return the tax on the subtotal after the discount."""
        taxable = self.subtotal() - self.discount_amount()
        return round_money(taxable * self.tax_rate)

    def total(self):
        """Return the final amount the customer pays."""
        return self.subtotal() - self.discount_amount() + self.tax_amount()

    def to_row(self):
        """Return the bill as a dictionary for the CSV writer."""
        created = self.order.created_at
        return {
            "order_id": self.order.order_id,
            "date": created.strftime("%Y-%m-%d"),
            "time": created.strftime("%H:%M"),
            "table": self.order.table,
            "items": self.order.total_items(),
            "subtotal": f"{self.subtotal():.2f}",
            "discount": f"{self.discount_amount():.2f}",
            "tax": f"{self.tax_amount():.2f}",
            "total": f"{self.total():.2f}",
            "payment": self.payment_method,
        }

    @staticmethod
    def _amount_line(label, amount):
        """Return a label on the left and an amount on the right."""
        text = format_money(amount)
        return f"{label:<{RECEIPT_WIDTH - len(text)}}{text}"

    def format_receipt(self):
        """Return the complete receipt as text."""
        order = self.order
        rule = "-" * RECEIPT_WIDTH
        lines = [
            "=" * RECEIPT_WIDTH,
            CAFE_NAME.center(RECEIPT_WIDTH).rstrip(),
            "=" * RECEIPT_WIDTH,
            f"Order #{order.order_id:04d}",
            f"Table/customer: {order.table}",
            f"Date: {order.created_at:%Y-%m-%d %H:%M}",
            rule,
        ]
        for line in order.lines():
            lines.append(str(line))
        lines.append(rule)
        lines.append(self._amount_line("Subtotal", self.subtotal()))
        if self.discount_amount() > 0:
            label = f"Discount ({percent_text(self.discount_percent)}%)"
            lines.append(self._amount_line(label, -self.discount_amount()))
        tax_label = f"Tax ({percent_text(self.tax_rate * 100)}%)"
        lines.append(self._amount_line(tax_label, self.tax_amount()))
        lines.append(self._amount_line("TOTAL", self.total()))
        lines.append(rule)
        lines.append(f"Paid by {self.payment_method}")
        thanks = "Thank you for your visit!"
        lines.append(thanks.center(RECEIPT_WIDTH).rstrip())
        return "\n".join(lines)
