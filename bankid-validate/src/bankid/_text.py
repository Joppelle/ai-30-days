"""Small character-class helpers shared by the validators.

``str.isalpha``/``isdigit``/``isalnum`` accept non-ASCII characters (e.g. 'É',
full-width '３'), which are never valid in an IBAN or BIC, so explicit ASCII
sets are used instead.
"""

from __future__ import annotations

import string

LETTERS = frozenset(string.ascii_uppercase)
DIGITS = frozenset(string.digits)
ALNUM = LETTERS | DIGITS


def only(chars: str, allowed: frozenset[str]) -> bool:
    return all(c in allowed for c in chars)


def ascii_upper(s: str) -> str:
    """Upper-case ASCII letters only, so 'ß' never turns into 'SS'."""
    return "".join(c.upper() if c.isascii() else c for c in s)


def require_str(value: object, kind: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{kind} must be a str, not {type(value).__name__}")
    return value
