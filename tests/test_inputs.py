"""Tests for the input functions, with typed answers simulated."""

import contextlib
import io
import unittest
from decimal import Decimal
from unittest.mock import patch

from cafe.inputs import (
    ask_choice,
    ask_date,
    ask_int,
    ask_money,
    ask_text,
    ask_yes_no,
)


def ask_with(answers, function, *args, **kwargs):
    """Call an input function with fake answers.

    Returns the function result and everything it printed.
    """
    output = io.StringIO()
    with patch("builtins.input", side_effect=answers):
        with contextlib.redirect_stdout(output):
            result = function(*args, **kwargs)
    return result, output.getvalue()


class InputTests(unittest.TestCase):
    """Each function repeats the question until the answer is valid."""

    def test_ask_text_repeats_on_empty_answer(self):
        result, output = ask_with(["", "   ", " Anna "], ask_text, "Name: ")
        self.assertEqual(result, "Anna")
        self.assertEqual(output.count("Please type something."), 2)

    def test_ask_text_can_allow_empty_answer(self):
        result, _ = ask_with([""], ask_text, "Note: ", allow_empty=True)
        self.assertEqual(result, "")

    def test_ask_int_repeats_until_valid(self):
        answers = ["two", "2.5", "0", "99", "3"]
        result, output = ask_with(answers, ask_int, "Quantity: ", 1, 50)
        self.assertEqual(result, 3)
        self.assertEqual(output.count("whole number"), 2)
        self.assertIn("at least 1", output)
        self.assertIn("at most 50", output)

    def test_ask_money(self):
        result, output = ask_with(["cheap", "4,5"], ask_money, "Price: ")
        self.assertEqual(result, Decimal("4.50"))
        self.assertIn("not a valid amount", output)

    def test_ask_choice_ignores_case(self):
        choices = ("cash", "card")
        result, output = ask_with(["coins", "CARD"], ask_choice, "?", choices)
        self.assertEqual(result, "card")
        self.assertIn("Please choose one of: cash, card.", output)

    def test_ask_yes_no(self):
        self.assertTrue(ask_with(["y"], ask_yes_no, "Sure?")[0])
        self.assertFalse(ask_with(["maybe", "N"], ask_yes_no, "Sure?")[0])

    def test_ask_date(self):
        answers = [
            "yesterday", "2026-02-30", "20261201", "2026-W49-2", "2026-12-01",
        ]
        result, output = ask_with(answers, ask_date, "Date: ")
        self.assertEqual(result, "2026-12-01")
        self.assertEqual(output.count("YYYY-MM-DD"), 4)


if __name__ == "__main__":
    unittest.main()
