"""Pure greeting core: depends on nothing external."""

from __future__ import annotations


class BlankNameError(ValueError):
    """Raised when the supplied name is empty or blank."""


def greet(name: str) -> str:
    """Return a greeting for *name*.

    Raises:
        TypeError: If *name* is not a string.
        BlankNameError: If *name* is empty or blank.
    """
    if not isinstance(name, str):
        raise TypeError(f"name must be str, got {type(name).__name__}")
    if not name.strip():
        raise BlankNameError("name must not be empty or blank")
    return f"Hello, {name.strip()}!"
