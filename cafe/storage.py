"""The DataStore class: reads and writes the CSV and receipt files."""

import csv
from contextlib import suppress
from pathlib import Path

from cafe.billing import ORDER_FIELDS, PAYMENT_METHODS
from cafe.exceptions import CafeError, DataFileError, ValidationError
from cafe.menu import Menu
from cafe.models import MENU_FIELDS, MenuItem
from cafe.money import to_money
from cafe.order import LINE_FIELDS


def error_reason(error):
    """Return the short reason of an error, without the full file path."""
    return getattr(error, "strerror", None) or str(error)


def has_order_id(row, order_id):
    """Return True if a raw CSV row belongs to the given order."""
    try:
        return int(row.get("order_id")) == order_id
    except (TypeError, ValueError):
        return False


def parse_order(row):
    """Convert a complete order row to the values used in reports."""
    if any(row.get(field) is None for field in ORDER_FIELDS):
        raise ValidationError("The order row is incomplete.")
    payment = row["payment"].strip().lower()
    if payment not in PAYMENT_METHODS:
        raise ValidationError("The order row has an invalid payment method.")
    return {
        "order_id": int(row["order_id"]),
        "date": row["date"].strip(),
        "time": row["time"].strip(),
        "table": row["table"].strip(),
        "total": to_money(row["total"]),
        "payment": payment,
    }


class DataStore:
    """Handles every file the program reads or writes.

    The other classes never open files themselves. They hand their data
    to this class, which keeps file handling and its errors in one place.

    Attributes:
        data_dir: Folder that holds the CSV files.
        receipts_dir: Folder where receipt text files are saved.
        menu_file: Path of menu.csv.
        orders_file: Path of orders.csv (one row per paid order).
        lines_file: Path of order_items.csv (one row per order line).
        warnings: Messages about rows that were skipped while loading.
    """

    def __init__(self, data_dir, receipts_dir):
        """Work out the file paths. No file is opened yet."""
        self.data_dir = Path(data_dir)
        self.receipts_dir = Path(receipts_dir)
        self.menu_file = self.data_dir / "menu.csv"
        self.orders_file = self.data_dir / "orders.csv"
        self.lines_file = self.data_dir / "order_items.csv"
        self.warnings = []

    def _read_rows(self, path, fields):
        """Return the rows of a CSV file as a list of dictionaries.

        A missing or empty file is normal on the first run, so it gives
        an empty list. Raises DataFileError if the file cannot be read
        or does not have the expected columns.
        """
        if not path.exists():
            return []
        try:
            with open(path, newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                if reader.fieldnames is None:
                    return []
                missing = [
                    name for name in fields if name not in reader.fieldnames
                ]
                if missing:
                    raise DataFileError(
                        f"{path.name} is missing the column(s): "
                        f"{', '.join(missing)}."
                    )
                return list(reader)
        except (OSError, UnicodeDecodeError, csv.Error) as error:
            raise DataFileError(
                f"Could not read {path.name}: {error_reason(error)}."
            ) from error

    @staticmethod
    def _write_csv(path, fields, rows):
        """Write a complete CSV file with its header and rows."""
        with open(path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=fields,
                lineterminator="\n",
                extrasaction="ignore",
            )
            writer.writeheader()
            writer.writerows(rows)

    def _replace_csv_files(self, *files):
        """Write all temporary CSVs before replacing any live files."""
        staged = []
        try:
            for path, fields, rows in files:
                path.parent.mkdir(parents=True, exist_ok=True)
                temp = path.with_name(path.name + ".tmp")
                staged.append((temp, path))
                self._write_csv(temp, fields, rows)
            for temp, path in staged:
                temp.replace(path)
        except OSError as error:
            raise DataFileError(
                f"Could not write {path.name}: {error_reason(error)}."
            ) from error
        finally:
            for temp, _ in staged:
                with suppress(OSError):
                    temp.unlink(missing_ok=True)

    def load_menu(self):
        """Read menu.csv and return a Menu.

        Rows that cannot be used (bad price, repeated code and so on)
        are skipped and noted in self.warnings, so that one bad line
        does not stop the whole program.
        """
        menu = Menu()
        rows = self._read_rows(self.menu_file, MENU_FIELDS)
        for line_number, row in enumerate(rows, start=2):
            try:
                menu.add_item(MenuItem.from_row(row))
            except CafeError as error:
                self.warnings.append(
                    f"menu.csv line {line_number} skipped: {error}"
                )
        return menu

    def save_menu(self, menu):
        """Write the whole menu to menu.csv, replacing the old file."""
        rows = [item.to_row() for item in menu.all_items()]
        self._replace_csv_files((self.menu_file, MENU_FIELDS, rows))

    def save_bill(self, bill):
        """Save a paid bill. Calling it again never saves it twice.

        Both CSVs are prepared before either is replaced. Orders.csv is
        replaced last, so reports only count the order when both sets of
        rows have reached the live files. A retry replaces any lines or
        incomplete order row left by an earlier attempt with this ID.
        """
        order = bill.order
        saved_orders = self._read_rows(self.orders_file, ORDER_FIELDS)
        kept_orders = []
        for row in saved_orders:
            if not has_order_id(row, order.order_id):
                kept_orders.append(row)
                continue
            try:
                parse_order(row)
            except (ValueError, ValidationError):
                # An incomplete row from an older checkout is not a sale.
                continue
            # A previous call already saved this order completely.
            return
        new_lines = [line.to_row(order.order_id) for line in order.lines()]
        old_lines = self._read_rows(self.lines_file, LINE_FIELDS)
        kept_lines = [
            row for row in old_lines
            if not has_order_id(row, order.order_id)
        ]
        self._replace_csv_files(
            (self.lines_file, LINE_FIELDS, kept_lines + new_lines),
            (self.orders_file, ORDER_FIELDS, kept_orders + [bill.to_row()]),
        )

    def load_orders(self):
        """Return the saved orders as a list of dictionaries.

        Numbers are converted from text. Rows with invalid values are
        skipped and noted in self.warnings.
        """
        orders = []
        rows = self._read_rows(self.orders_file, ORDER_FIELDS)
        for line_number, row in enumerate(rows, start=2):
            try:
                orders.append(parse_order(row))
            except (ValueError, ValidationError):
                self.warnings.append(
                    f"orders.csv line {line_number} skipped: invalid data."
                )
        return orders

    def load_order_lines(self):
        """Return the saved order lines as a list of dictionaries."""
        lines = []
        rows = self._read_rows(self.lines_file, LINE_FIELDS)
        for line_number, row in enumerate(rows, start=2):
            try:
                lines.append({
                    "order_id": int(row["order_id"]),
                    "code": row["code"].strip(),
                    "name": row["name"].strip(),
                    "quantity": int(row["quantity"]),
                    "line_total": to_money(row["line_total"]),
                })
            except (AttributeError, TypeError, ValueError, ValidationError):
                self.warnings.append(
                    f"order_items.csv line {line_number} skipped: "
                    "invalid data."
                )
        return lines

    def next_order_id(self):
        """Return the number for the next order (highest saved + 1)."""
        orders = self.load_orders()
        if not orders:
            return 1
        return max(order["order_id"] for order in orders) + 1

    def save_receipt(self, bill):
        """Write the receipt to a text file and return the file path."""
        name = f"receipt_{bill.order.order_id:04d}.txt"
        path = self.receipts_dir / name
        try:
            self.receipts_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(bill.format_receipt() + "\n", encoding="utf-8")
        except OSError as error:
            raise DataFileError(
                f"Could not save the receipt: {error_reason(error)}."
            ) from error
        return path

    def pop_warnings(self):
        """Return the collected warnings and clear the list."""
        warnings, self.warnings = self.warnings, []
        return warnings
