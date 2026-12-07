"""The SalesReport class: simple figures from the saved orders."""

from collections import Counter
from decimal import Decimal

from cafe.money import format_money, round_money


class SalesReport:
    """Summary of the orders that DataStore has saved.

    Attributes:
        orders: Order dictionaries from DataStore.load_orders().
        lines: Line dictionaries from DataStore.load_order_lines(),
            limited to the orders in this report.
    """

    def __init__(self, orders, lines):
        """Keep the orders and only the lines that belong to them."""
        self.orders = list(orders)
        order_ids = {order["order_id"] for order in self.orders}
        self.lines = [line for line in lines if line["order_id"] in order_ids]

    def for_date(self, day):
        """Return a new report with only the orders of one day.

        day is text in the form YYYY-MM-DD.
        """
        selected = [order for order in self.orders if order["date"] == day]
        return SalesReport(selected, self.lines)

    def order_count(self):
        """Return the number of orders in the report."""
        return len(self.orders)

    def total_revenue(self):
        """Return the sum of all order totals."""
        revenue = Decimal("0.00")
        for order in self.orders:
            revenue += order["total"]
        return revenue

    def average_order_value(self):
        """Return the average order total, or 0.00 if there are none."""
        if not self.orders:
            return Decimal("0.00")
        return round_money(self.total_revenue() / len(self.orders))

    def revenue_by_payment(self):
        """Return a dictionary of payment method to revenue."""
        totals = {}
        for order in self.orders:
            method = order["payment"]
            totals[method] = totals.get(method, Decimal("0.00"))
            totals[method] += order["total"]
        return totals

    def top_items(self, limit=3):
        """Return (label, quantity) pairs, adding codes for shared names."""
        counts = {}
        for line in self.lines:
            item = (line["name"], line["code"])
            counts[item] = counts.get(item, 0) + line["quantity"]
        # Highest quantity first, then name and code for ties.
        ranked = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
        name_counts = Counter(name for name, _ in counts)
        return [
            (f"{name} [{code}]" if name_counts[name] > 1 else name, quantity)
            for (name, code), quantity in ranked[:limit]
        ]

    def format_summary(self, title):
        """Return the report as text under the given title."""
        text = [title, "-" * len(title)]
        if not self.orders:
            text.append("No orders found.")
            return "\n".join(text)
        text.append(f"{'Orders:':<17}{self.order_count()}")
        revenue = format_money(self.total_revenue())
        text.append(f"{'Revenue:':<17}{revenue}")
        average = format_money(self.average_order_value())
        text.append(f"{'Average order:':<17}{average}")
        for method, amount in sorted(self.revenue_by_payment().items()):
            label = f"Paid by {method}:"
            text.append(f"{label:<17}{format_money(amount)}")
        text.append("Best sellers:")
        for position, (name, quantity) in enumerate(self.top_items(), 1):
            text.append(f"  {position}. {name} ({quantity} sold)")
        return "\n".join(text)
