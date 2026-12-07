# Corner Cafe Order System: Project Report

**Author:** Syed Mohtashim Ali

**Student ID:** GH1050167

**Repository:** https://github.com/syedmohtashimalix-ai/cafe-order-system

## 1. Introduction

### The organisation

Corner Cafe is a small independent cafe with a counter, six tables and
takeaway service. It sells around a dozen drinks, snacks and cakes. Two or
three people work there at a time, and whoever stands at the counter takes
the orders and the payments.

### The problem

Orders are written on a paper pad and the bill is added up by hand or
with a calculator. This causes three problems:

- It is slow when there is a queue.
- Totals are sometimes wrong, especially when a discount or tax has to be
  worked out.
- Nothing is recorded, so at the end of the day the owner cannot say how
  much was sold or which items sell best.

### Purpose and scope

The program is a command line tool for the person at the counter. It
keeps the menu, builds an order, works out the bill and saves every paid
order so that sales can be reported later.

| In scope | Out of scope |
|---|---|
| Viewing, searching and editing the menu | Stock levels and suppliers |
| Taking an order and changing it before payment | Several users at the same time |
| Discount, tax, total and a printed receipt | Real card payments |
| Saving orders and receipts to files | Logins and staff accounts |
| Sales report by day or for all orders | A graphical interface |

## 2. System Design

### 2.1 Main classes

The program has eight classes, each in the module named after its topic.

| Class | Module | Responsibility |
|---|---|---|
| `MenuItem` | `models.py` | One product with code, name, category, price and availability |
| `Menu` | `menu.py` | The collection of menu items, stored by code |
| `OrderLine` | `order.py` | One line of an order: item, unit price and quantity |
| `Order` | `order.py` | Everything one table or customer has ordered |
| `Bill` | `billing.py` | Discount, tax, total and payment method for an order |
| `DataStore` | `storage.py` | All reading and writing of files |
| `SalesReport` | `reports.py` | Figures worked out from the saved orders |
| `CafeApp` | `cli.py` | The menu-driven interface between the user and the other classes |

Each of these eight application classes has at least four methods. The
diagram lists the main ones. Section 3.5 describes seven separate
exception classes.

### 2.2 Relationships

![UML class diagram of the eight classes](class_diagram.png)

- A `Menu` **contains** `MenuItem` objects in a dictionary keyed by the
  item code.
- An `Order` **is made of** `OrderLine` objects. A line copies the name
  and price of the menu item, so a later price change does not alter an
  order that is already being taken.
- A `Bill` **belongs to** exactly one `Order`.
- `CafeApp` is the only class that talks to the user. It holds the
  `DataStore` and the `Menu` and creates orders, bills and reports.
- `DataStore` is the only class that opens files.

### 2.3 Key functions

Three modules contain plain functions:

- `money.py` converts, rounds and formats money. `to_money` accepts both
  `3.50` and `3,50`.
- `inputs.py` has one function per kind of input (`ask_int`, `ask_money`,
  `ask_choice` and others). Each repeats its question until the answer is
  valid.
- `order.py` has `check_quantity`, which accepts whole numbers from 1 to
  50.

### 2.4 Data management

All data is kept in three CSV files in the `data/` folder.

| File | One row is | Written |
|---|---|---|
| `menu.csv` | a menu item | replaced completely after every menu change |
| `order_items.csv` | one line of an order | file replaced first at checkout |
| `orders.csv` | a paid order with its totals | file replaced last at checkout |

Orders are split over two files because one order has many lines. The
`order_id` column links them. An order counts as paid once its order row
is saved. A failed checkout may leave unused lines, which the sales
report ignores. Each paid order also produces a receipt in `receipts/`.
The next order number is the highest saved `order_id` plus one.

### 2.5 Evaluation of the data design

CSV was a reasonable choice for this cafe. One person uses the program at
a time, the data is small, the files can be opened and corrected in a
spreadsheet, and nothing has to be installed.

The main limitation is that CSV files have no transactions. An order and
its lines are saved by two writes that cannot be made to succeed or fail
together. In the first version the order row was written first and the
lines second. If the second write failed, `orders.csv` held an order
without lines, and choosing checkout again wrote the order row a second
time. Reproducing this with a simulated failed write gave a revenue of
18.92 for a bill of 9.46.

Checkout writes both replacement CSVs to temporary files before changing
either live file. It then saves the files in this order:

1. The lines file is replaced first. A retry replaces any unused lines
   for that order ID. `SalesReport` ignores lines without a paid order.
2. The orders file is replaced last. If a valid order with the same ID
   already exists, checkout leaves the saved sale as it is.

The tests simulate failures before and partway through a write. They
check that the live files remain readable and that a retry records one
paid order with one set of lines (section 4.3).

Two weaknesses remain. A failure between replacements can leave unused
lines, and rewriting the CSV files becomes slower as they grow. With
more data or a second till, SQLite could save an order and its lines in
one transaction.

## 3. Implementation Overview

### 3.1 Classes and objects

Each class sets its attributes in `__init__`. Validation is placed where
wrong data can enter the program:

- `MenuItem` rejects a code that is empty, longer than four characters or
  not made of letters and digits, a name that is empty or longer than 24
  characters, an empty category, and a price that is not a number or lies
  outside 0.01 to 999.99. Imported availability must be `yes` or `no`.
- `Menu.add_item` rejects a code that is already on the menu.
- `OrderLine` and `Order` reject a quantity that is not a whole number
  from 1 to 50, and `Order.add_item` rejects an item that is switched off.
- `Bill` cannot be created for an empty order, and rejects a discount
  outside 0 to 100 and a payment method other than cash or card.

Not everything is checked. `OrderLine` stores the code, name and price
it is given, because they come from an already checked `MenuItem`.
`Order` keeps the table name as typed, and `DataStore`, `SalesReport` and
`CafeApp` simply keep the objects they receive. Python also does not stop
later code from assigning a wrong value to an attribute, so the checks
protect the normal paths, not every possible misuse.

Other class features in use are a class method (`MenuItem.from_row`
builds an item from a CSV row), static methods for helpers that do not
need the object, the special methods `__str__` and `__len__`, and a
leading underscore for internal names such as `Menu._items`.

### 3.2 Functions

Logic not tied to one object is written as small functions (section
2.3). They take the prompt and limits as parameters, so one `ask_int`
serves every quantity.

### 3.3 Control structures

- `while True` loops keep each menu on screen until the user chooses
  `0`, and keep asking for input until it is valid.
- `for` loops print the menu by category, build receipt lines, add up
  totals and read the CSV rows.
- `if`/`elif`/`else` chains choose the message for a number that is out
  of range and the action for an order option.
- The menus use a dictionary that maps the typed number to a method,
  which avoids a long `if` chain.

### 3.4 File handling

`DataStore` reads with `csv.DictReader` and writes with
`csv.DictWriter` (Python Software Foundation, 2026a). Files are opened in
a `with` block so they are closed even after an error, and the `csv`
module handles commas inside names. Paths are built with `pathlib` from
the folder of `main.py`, so the program can be started from anywhere. A
missing data file is treated as empty, and folders are created when first
needed.

### 3.5 Exception handling

All errors that the program raises on purpose inherit from one base
class, `CafeError`:

| Exception | Raised when |
|---|---|
| `ValidationError` | a price, quantity, discount, name or code is not acceptable |
| `ItemNotFoundError` | a code is not on the menu or not in the order |
| `DuplicateItemError` | a new item uses a code that already exists |
| `ItemUnavailableError` | a switched-off item is added to an order |
| `EmptyOrderError` | checkout is chosen for an order with no items |
| `DataFileError` | a file cannot be read or written |

Errors are handled at three levels:

1. **Input functions** catch `ValueError` and `ValidationError` and ask
   the question again.
2. **Menu loops** in `CafeApp` catch `CafeError`, print the message and
   show the menu again, so a mistake does not end the order.
3. **`DataStore`** catches `OSError` from the operating system and
   raises a `DataFileError` with a short message. While loading, a row
   with bad data is skipped and reported as a warning. If `menu.csv` is
   missing a whole column, the program stops with an explanation and does
   not overwrite the file.

A failed save must not leave the screen and the files disagreeing. Menu
changes are therefore made on a copy of the menu, which only replaces the
current menu after it has been saved. If saving fails, the menu in memory
still matches the file. A failed checkout keeps the order open so that it
can be tried again (section 2.5).

Ctrl+C ends the program with a goodbye message, which is tested by
raising `KeyboardInterrupt` in a simulated session.

### 3.6 Modules and packages

The code is a package, `cafe`, with one module per topic, and a short
`main.py` that starts it (the README lists the files). The classes for
menu items, orders and bills do not import the file or screen modules,
which is why they can be tested without either.

### 3.7 Readability and style

- The code follows PEP 8 (van Rossum, Warsaw and Coghlan, 2001).
  `python -m flake8` (79 characters per line) was
  run on the final version and reported no problems.
- Every module, class, method and function in the `cafe` package and in
  `main.py` has a docstring, including the constructors. In the tests,
  the modules, classes and shared helpers have docstrings, and the
  individual test methods are described by their names.
- Names say what a thing is (`discount_amount`, `next_order_id`), and
  fixed values are named constants (`MAX_QUANTITY`, `DEFAULT_TAX_RATE`).
- Money is stored as `Decimal`, not `float`, so that amounts are not
  affected by binary rounding (Python Software Foundation, 2026b), and
  rounding to cents is done in one function.

## 4. Testing and Demonstration

### 4.1 Normal use

This session was recorded from the program with the sample data.
Repeated option lists are left out.

```text
--- Order #9 (Table 3) ---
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
```

The figures can be checked by hand: 2 x 3.40 + 4.20 = 11.00, the
discount is 10 % of 11.00 = 1.10, the tax is 10 % of 9.90 = 0.99, and
11.00 - 1.10 + 0.99 = 10.89. The sales report for 2026-12-01 of the
sample data then shows 3 orders and a revenue of 40.70 EUR, which matches
the three rows for that day in `orders.csv`.

### 4.2 Error handling

Each row was tried in the running program. The right-hand column is the
message the program printed.

| Situation | Input | Program response |
|---|---|---|
| Menu option that does not exist | `7` | `Please choose one of: 1, 2, 3, 4, 5, 0.` |
| Checkout before adding an item | `6` | `Error: Add at least one item before checkout.` |
| Unknown item code | `X99` | `Error: No menu item with code 'X99'.` |
| Item that is switched off | `D06` | `Error: Iced Tea is not available right now.` |
| Quantity that is not a number | `two` | `Please enter a whole number.` |
| Quantity out of range | `0` | `The number must be at least 1.` |
| Changing an item that is not in the order | `F01` | `Error: Item 'F01' is not in this order.` |
| Discount out of range | `150` | `Discount must be between 0 and 100.` |
| Unknown payment method | `cheque` | `Please choose one of: cash, card.` |
| New item with an existing code | `D01` | `Error: An item with code D01 already exists.` |
| Price that is not a number | `free` | `'free' is not a valid amount.` |
| Price out of range | `-4` | `Price must be between 0.01 and 999.99.` |
| Date in the wrong form | `01/12/2026` | `Please use the form YYYY-MM-DD, for example 2026-12-01.` |

In each of these cases the program stayed open and either asked again or
went back to the menu.

File errors were tested on a copy of the data. With two bad lines added
to `menu.csv`, the program started and skipped them:

```text
Warning: menu.csv line 15 skipped: 'four euros' is not a valid amount.
Warning: menu.csv line 16 skipped: An item with code D01 already exists.
```

A failed save was produced by making a data file read-only. With
`orders.csv` locked, checkout reported the error and kept the order open.
After unlocking, a second checkout saved it, and the report counted it
once (9 orders; the sample data has 8):

```text
Payment method (cash/card): cash
Error: Could not write orders.csv: Permission denied.

--- Order #9 (Table 2) ---
Choose an option: 6
```

With `menu.csv` locked, a price change was refused and the old price
stayed on screen:

```text
New price: 2.50
Error: Could not write menu.csv: Access is denied. The menu was not changed.
```

### 4.3 Automated tests

The `tests/` folder holds 105 unit tests written with the standard
`unittest` module (Python Software Foundation, 2026c).
`python -m unittest` runs them, and all pass.

| Test file | Tests | What is checked |
|---|---|---|
| `test_models.py` | 15 | Money conversion, rounding and menu item validation |
| `test_menu.py` | 11 | Adding, finding, removing, searching, grouping and copying |
| `test_order.py` | 16 | Order lines, quantity precision, subtotal, unavailable items |
| `test_billing.py` | 11 | Discount, tax, rounding, totals, receipt text |
| `test_storage.py` | 19 | Saving and loading files, bad rows, partial writes and retries |
| `test_reports.py` | 10 | Revenue, averages, product rankings and date filters |
| `test_inputs.py` | 7 | Each input function repeats until the answer is valid |
| `test_cli.py` | 16 | Whole sessions, including failed saves and Ctrl+C |

Four techniques are used:

- **Temporary folders.** The storage and interface tests use a
  `DataStore` in a temporary folder, so they never touch the real data.
- **Simulated input.** `unittest.mock.patch` replaces `input` with
  prepared answers, and the printed output is captured and checked, so a
  whole order can be tested from the first choice to the saved CSV row.
- **Simulated write failures.** The writer is replaced with one that
  raises `OSError`, including partway through writing a temporary file.
  These tests check checkout retries and preservation of the saved menu.
- **Values that are easy to check by hand.** The billing tests use an
  order of exactly 10.00, and one case (3.35 with a 15 % discount) checks
  the rounding.

The tests do not cover a crash of the whole program in the middle of a
write, or two programs writing the same files at once.

### 4.4 Style check

`python -m flake8` was run after the last change and reported no problems
for the package, the tests or `main.py`.

## 5. Reflection

The hardest part of the project was making the program behave correctly
when saving fails. My first version of `save_bill` wrote the order row to
`orders.csv` and then the lines to `order_items.csv`. All tests of normal
use passed, but when I simulated a failed second write and chose checkout
again, the sale was saved twice and a bill of 9.46 appeared as 18.92 in
the sales report. The menu had a similar problem: a price change stayed on
screen even though `menu.csv` had not been updated.

I handled this by first writing tests that reproduced each failure, using
a write method that raises `OSError`. The program now saves the order row
last, prepares each replacement in a temporary file, and only updates
the menu on screen after saving it. The tests cover failed writes and
verify that retrying checkout records one sale.

The main lesson was that tests of the normal path are not enough. Errors
need their own tests, and a program that reports an error must also leave
its data consistent. I also learned to check statements in the
documentation against the code instead of assuming them.

Next time I would plan for failed writes from the start and write those
tests before the code. With more time I would replace CSV with SQLite, so
that an order and its lines are saved in one transaction, and add stock
levels and staff logins.

## References

Python Software Foundation (2026a) *csv: CSV File Reading and Writing*.
Available at: https://docs.python.org/3/library/csv.html (Accessed: 5
December 2026).

Python Software Foundation (2026b) *decimal: Decimal fixed-point and
floating-point arithmetic*. Available at:
https://docs.python.org/3/library/decimal.html (Accessed: 5 December
2026).

Python Software Foundation (2026c) *unittest: Unit testing framework*.
Available at: https://docs.python.org/3/library/unittest.html (Accessed:
5 December 2026).

van Rossum, G., Warsaw, B. and Coghlan, A. (2001) *PEP 8: Style Guide for
Python Code*. Available at: https://peps.python.org/pep-0008/ (Accessed:
5 December 2026).
