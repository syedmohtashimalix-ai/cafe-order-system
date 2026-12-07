"""Functions that ask the user for input and repeat until it is valid."""

from datetime import date

from cafe.exceptions import ValidationError
from cafe.money import to_money


def ask_text(prompt, allow_empty=False):
    """Ask for a line of text and return it without outer spaces."""
    while True:
        answer = input(prompt).strip()
        if answer or allow_empty:
            return answer
        print("  Please type something.")


def ask_int(prompt, minimum=None, maximum=None):
    """Ask for a whole number, optionally inside a range."""
    while True:
        answer = input(prompt).strip()
        try:
            number = int(answer)
        except ValueError:
            print("  Please enter a whole number.")
            continue
        if minimum is not None and number < minimum:
            print(f"  The number must be at least {minimum}.")
        elif maximum is not None and number > maximum:
            print(f"  The number must be at most {maximum}.")
        else:
            return number


def ask_money(prompt):
    """Ask for an amount of money and return it as a Decimal."""
    while True:
        try:
            return to_money(input(prompt))
        except ValidationError as error:
            print(f"  {error}")


def ask_choice(prompt, choices):
    """Ask until the answer is one of the allowed choices."""
    while True:
        answer = input(prompt).strip().lower()
        if answer in choices:
            return answer
        print(f"  Please choose one of: {', '.join(choices)}.")


def ask_yes_no(question):
    """Ask a yes/no question and return True for yes."""
    return ask_choice(f"{question} (y/n): ", ("y", "n")) == "y"


def ask_date(prompt):
    """Ask for a date and return it as text in the form YYYY-MM-DD."""
    while True:
        answer = input(prompt).strip()
        try:
            if date.fromisoformat(answer).isoformat() == answer:
                return answer
        except ValueError:
            pass
        print("  Please use the form YYYY-MM-DD, for example 2026-12-01.")
