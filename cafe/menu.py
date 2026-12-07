"""The Menu class: the collection of items the cafe sells."""

import copy

from cafe.exceptions import DuplicateItemError, ItemNotFoundError


class Menu:
    """All menu items, stored by code so they can be found quickly.

    Attributes:
        _items: Dictionary that maps an item code to its MenuItem.
    """

    def __init__(self, items=None):
        """Create the menu, optionally with a list of starting items."""
        self._items = {}
        for item in items or []:
            self.add_item(item)

    def add_item(self, item):
        """Add a new item. Raises DuplicateItemError if the code is taken."""
        if item.code in self._items:
            raise DuplicateItemError(
                f"An item with code {item.code} already exists."
            )
        self._items[item.code] = item

    def has_item(self, code):
        """Return True if an item with this code is on the menu."""
        return code.strip().upper() in self._items

    def get_item(self, code):
        """Return the item with this code or raise ItemNotFoundError."""
        key = code.strip().upper()
        try:
            return self._items[key]
        except KeyError:
            raise ItemNotFoundError(
                f"No menu item with code '{key}'."
            ) from None

    def remove_item(self, code):
        """Remove the item with this code from the menu and return it."""
        item = self.get_item(code)
        del self._items[item.code]
        return item

    def all_items(self):
        """Return every item, sorted by category and then by code."""
        return sorted(
            self._items.values(),
            key=lambda item: (item.category, item.code),
        )

    def available_items(self):
        """Return only the items that can be ordered right now."""
        return [item for item in self.all_items() if item.available]

    def search(self, keyword):
        """Return the items whose code, name or category has the keyword."""
        return [item for item in self.all_items() if item.matches(keyword)]

    def by_category(self):
        """Return a dictionary of category name to list of items."""
        groups = {}
        for item in self.all_items():
            groups.setdefault(item.category, []).append(item)
        return groups

    def copy(self):
        """Return an independent copy of the menu and all its items.

        Changing the copy, or an item in it, leaves this menu as it is.
        """
        return copy.deepcopy(self)

    def __len__(self):
        """Return the number of items on the menu."""
        return len(self._items)
