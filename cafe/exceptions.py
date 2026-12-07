"""Custom exceptions used across the cafe package.

Every error that the program raises on purpose inherits from CafeError.
The user interface can therefore catch that one type and show a short
message instead of a traceback.
"""


class CafeError(Exception):
    """Base class for all errors raised by the cafe package."""


class ValidationError(CafeError):
    """Raised when a value typed by the user is not acceptable."""


class ItemNotFoundError(CafeError):
    """Raised when a code does not match any item."""


class DuplicateItemError(CafeError):
    """Raised when a new menu item uses a code that already exists."""


class ItemUnavailableError(CafeError):
    """Raised when a switched-off item is added to an order."""


class EmptyOrderError(CafeError):
    """Raised when a bill is requested for an order with no items."""


class DataFileError(CafeError):
    """Raised when a data file cannot be read or written."""
