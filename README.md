# Corner Cafe Order System

A menu-driven command line program for a small cafe, written in Python.
Staff use it to keep the menu up to date, take orders, print bills and
check the sales figures. All data is stored in plain CSV files, and the
program uses only the Python standard library.

Created by Syed Mohtashim Ali.

## Purpose

Small cafes often take orders on paper and add up bills by hand. That is
slow at busy times, mistakes in the total are easy to make, and at the end
of the day nobody knows what was sold. This program gives the person at
the counter one simple tool that:

- shows the current menu and prices,
- builds an order item by item and works out the bill,
- saves every paid order to a file, and
- turns the saved orders into a short sales report.

## Key features

- **Menu**: view the menu by category, search it by keyword, add items,
  change prices, switch items on or off when they sell out, remove items.
- **Orders**: add items, change quantities, remove items, view the order,
  cancel with a confirmation.
- **Billing**: optional discount in percent, 10 % tax, payment by cash or
  card, receipt shown on screen and saved as a text file.
- **Sales report**: number of orders, revenue, average order value,
  revenue per payment method and best sellers, for today, for one date or
  for all orders. Items with the same name and different codes are
  shown separately.
- **Data files**: menu, orders and order lines are read from and written
  to CSV files, so they can also be opened in a spreadsheet.
- **Error handling**: invalid input is explained and asked again. The
  program warns when it skips an invalid row. CSV replacements are
  written to temporary files first, so a partial write leaves the live
  file intact. A failed checkout can then be retried.

## Requirements

- Python 3.10 or newer (developed and tested with Python 3.14)
- No third-party packages

## Installation

```bash
git clone https://github.com/syedmohtashimalix-ai/cafe-order-system.git
cd cafe-order-system
```

## Running the program

```bash
python main.py
```

Choose an option by typing its number and pressing Enter. `0` always goes
back or exits.

## Example usage

The session below takes an order for table 3, applies a 10 % discount and
then shows the sales report. Repeated option lists are left out to keep it
short.

```text
=== Corner Cafe order system ===

--- Main menu ---
  1. View menu
  2. Search menu
  3. Manage menu
  4. New order
  5. Sales report
  0. Exit
Choose an option: 4
Table number or customer name: Table 3

--- Order #9 (Table 3) ---
  1. Add item
  2. Change quantity
  3. Remove item
  4. View order
  5. Show menu
  6. Checkout
  0. Cancel order
Choose an option: 1
Item code: D02
Quantity: 2
Added. The order now has 2 x Cappuccino.

Choose an option: 1
Item code: S01
Quantity: 1
Added. The order now has 1 x Carrot Cake.

Choose an option: 6

  D02    2 x Cappuccino                 6.80 EUR
  S01    1 x Carrot Cake                4.20 EUR
  Subtotal: 11.00 EUR
Discount in percent (press Enter for none): 10
Payment method (cash/card): card

========================================
              Corner Cafe
========================================
Order #0009
Table/customer: Table 3
Date: 2026-12-05 04:32
----------------------------------------
 2 x Cappuccino                 6.80 EUR
 1 x Carrot Cake                4.20 EUR
----------------------------------------
Subtotal                       11.00 EUR
Discount (10%)                 -1.10 EUR
Tax (10%)                       0.99 EUR
TOTAL                          10.89 EUR
----------------------------------------
Paid by card
       Thank you for your visit!

Receipt saved to receipts/receipt_0009.txt

Choose an option: 5

--- Sales report ---
  1. Today
  2. A specific date
  3. All orders
  0. Back
Choose an option: 3

Sales for all orders
--------------------
Orders:          9
Revenue:         139.24 EUR
Average order:   15.47 EUR
Paid by card:    97.55 EUR
Paid by cash:    41.69 EUR
Best sellers:
  1. Cappuccino (8 sold)
  2. Carrot Cake (4 sold)
  3. Butter Croissant (3 sold)

Choose an option: 0
Goodbye!
```

Wrong input is explained and asked again:

```text
Item code: D01
Quantity: two
  Please enter a whole number.
Quantity: 0
  The number must be at least 1.
Quantity: 2
Added. The order now has 2 x Espresso.
```

## Project files

| File | Contents |
|---|---|
| `main.py` | Entry point. Creates the data store and starts the interface. |
| `cafe/models.py` | `MenuItem` class: one product on the menu. |
| `cafe/menu.py` | `Menu` class: the collection of menu items. |
| `cafe/order.py` | `Order` and `OrderLine` classes: what a customer is buying. |
| `cafe/billing.py` | `Bill` class: discount, tax, total and receipt text. |
| `cafe/storage.py` | `DataStore` class: all reading and writing of files. |
| `cafe/reports.py` | `SalesReport` class: figures from the saved orders. |
| `cafe/cli.py` | `CafeApp` class: the menu-driven text interface. |
| `cafe/inputs.py` | Functions that ask for input until it is valid. |
| `cafe/money.py` | Functions for converting, rounding and formatting money. |
| `cafe/exceptions.py` | The custom exception classes. |
| `data/menu.csv` | Sample menu with 13 items. |
| `data/orders.csv` | Sample data: 8 paid orders, one row per order. |
| `data/order_items.csv` | Sample data: the lines of those orders. |
| `tests/` | Unit tests for the classes, the input functions and whole sessions. |
| `docs/report.md` | Project report with the design and a class diagram. |
| `docs/report.docx` | The same report as a Word document. |
| `output/pdf/corner-cafe-project-report.pdf` | PDF version of the project report. |
| `docs/class_diagram.png` | UML class diagram used in the report. |

Receipts are written to a `receipts/` folder, which the program creates
the first time an order is paid.

## Data files

| File | Columns |
|---|---|
| `menu.csv` | `code, name, category, price, available` |
| `orders.csv` | `order_id, date, time, table, items, subtotal, discount, tax, total, payment` |
| `order_items.csv` | `order_id, code, name, unit_price, quantity, line_total` |

The menu can also be edited in a spreadsheet or text editor. Use `yes`
or `no` in its `available` column. The program skips rows with an invalid
price or availability value and prints a warning when it starts.

## Tests and code style

Run the unit tests from the project folder:

```bash
python -m unittest
```

The code follows PEP 8. To check it with flake8:

```bash
pip install -r requirements-dev.txt
python -m flake8
```
