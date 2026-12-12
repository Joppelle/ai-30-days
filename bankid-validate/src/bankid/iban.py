"""IBAN validation (ISO 13616, check digits per ISO 7064 MOD 97-10)."""

from __future__ import annotations

from ._iban_registry import IBAN_LENGTHS
from ._result import Reason, ValidationResult
from ._text import ALNUM, DIGITS, LETTERS, ascii_upper, only, require_str

# MOD 97-10 check digits are 98 - (n mod 97), so always in 02..98. Values 00, 01 and
# 99 are congruent to 97, 98 and 02 and could pass a naive "mod 97 == 1" test.
_IMPOSSIBLE_CHECK_DIGITS = frozenset({"00", "01", "99"})


def _fail(reason: Reason, message: str, normalized: str | None) -> ValidationResult:
    return ValidationResult(False, reason, message, normalized)


def _mod97(iban: str) -> int:
    """ISO 7064 MOD 97-10 over the rearranged IBAN; 1 means the check digits are right."""
    rearranged = iban[4:] + iban[:4]
    # int(c, 36) maps 0-9 -> 0-9 and A-Z -> 10-35, as ISO 13616 requires.
    return int("".join(str(int(c, 36)) for c in rearranged)) % 97


def validate_iban(value: str) -> ValidationResult:
    """Validate an International Bank Account Number.

    Accepts the electronic form (``DE89370400440532013000``) and the print form
    with spaces (``DE89 3704 0044 0532 0130 00``), in any case. Checks, in order:
    allowed characters, country code, country supported by the IBAN Registry,
    length for that country, check-digit format, and the MOD 97-10 checksum.

    Never raises for bad data; raises ``TypeError`` if ``value`` is not a ``str``.
    """
    raw = "".join(require_str(value, "IBAN").split())  # drops all whitespace incl. NBSP/tab
    if not raw:
        return _fail(Reason.EMPTY, "IBAN is empty", None)

    # Upper-case ASCII only: 'ß'.upper() == 'SS' would change the length.
    iban = ascii_upper(raw)
    if not only(iban, ALNUM):
        return _fail(Reason.INVALID_CHARACTERS,
                     "IBAN may contain only letters A-Z, digits 0-9 and spaces", iban)

    country = iban[:2]
    if len(country) < 2 or not only(country, LETTERS):
        return _fail(Reason.INVALID_COUNTRY_CODE,
                     "IBAN must start with a two-letter country code", iban)

    expected = IBAN_LENGTHS.get(country)
    if expected is None:
        return _fail(Reason.UNSUPPORTED_COUNTRY,
                     f"Country {country} does not use IBANs", iban)

    if len(iban) != expected:
        return _fail(Reason.INVALID_LENGTH,
                     f"IBAN for {country} must be {expected} characters, got {len(iban)}", iban)

    check_digits = iban[2:4]
    if not only(check_digits, DIGITS):
        return _fail(Reason.INVALID_CHECK_DIGITS_FORMAT,
                     "Characters 3-4 of an IBAN (check digits) must be digits", iban)

    if check_digits in _IMPOSSIBLE_CHECK_DIGITS or _mod97(iban) != 1:
        return _fail(Reason.INVALID_CHECKSUM,
                     "IBAN check digits do not match (possible typo)", iban)

    return ValidationResult(True, Reason.OK, "Valid IBAN", iban)
