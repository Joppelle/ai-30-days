"""BIC validation (ISO 9362), a.k.a. SWIFT code.

Layout: ``BBBB CC LL [bbb]``
  BBBB  bank (business party prefix)  4 letters
  CC    country (ISO 3166-1 alpha-2)  2 letters
  LL    location                      2 letters/digits
  bbb   branch, optional              3 letters/digits; "XXX" = primary office
"""

from __future__ import annotations

from ._countries import ISO_3166_ALPHA2
from ._result import Reason, ValidationResult
from ._text import ALNUM, LETTERS, ascii_upper, only, require_str


def _fail(reason: Reason, message: str, normalized: str | None) -> ValidationResult:
    return ValidationResult(False, reason, message, normalized)


def validate_bic(value: str) -> ValidationResult:
    """Validate a Business Identifier Code (8 or 11 characters).

    Surrounding whitespace is ignored and lower case is accepted; inner spaces are
    not. Checks structure only: a valid result does not mean the BIC is registered
    with SWIFT.

    Never raises for bad data; raises ``TypeError`` if ``value`` is not a ``str``.
    """
    raw = require_str(value, "BIC").strip()
    if not raw:
        return _fail(Reason.EMPTY, "BIC is empty", None)

    bic = ascii_upper(raw)
    if not only(bic, ALNUM):
        # Report a canonical form (inner whitespace removed) for display/logging.
        return _fail(Reason.INVALID_CHARACTERS,
                     "BIC may contain only letters A-Z and digits 0-9", "".join(bic.split()))

    if len(bic) not in (8, 11):
        return _fail(Reason.INVALID_LENGTH,
                     f"BIC must be 8 or 11 characters, got {len(bic)}", bic)

    bank, country, location, branch = bic[0:4], bic[4:6], bic[6:8], bic[8:]

    if not only(bank, LETTERS):
        return _fail(Reason.INVALID_BANK_CODE,
                     f"BIC bank code {bank!r} must be 4 letters", bic)

    if not only(country, LETTERS):
        return _fail(Reason.INVALID_COUNTRY_CODE,
                     f"BIC country code {country!r} must be 2 letters", bic)
    if country not in ISO_3166_ALPHA2:
        return _fail(Reason.UNKNOWN_COUNTRY,
                     f"BIC country code {country} is not an ISO 3166-1 country", bic)

    # SWIFT: the first location character cannot be 0 or 1, and the second cannot be
    # the letter O (it is confusable with the digit 0, which marks a test BIC).
    if location[0] in "01" or location[1] == "O":
        return _fail(Reason.INVALID_LOCATION_CODE,
                     f"BIC location code {location!r} is invalid: it cannot start with "
                     "0 or 1, and its second character cannot be the letter O", bic)

    if branch and branch[0] == "X" and branch != "XXX":
        return _fail(Reason.INVALID_BRANCH_CODE,
                     f"BIC branch code {branch!r} is invalid: branch codes starting "
                     "with X are reserved, except XXX (primary office)", bic)

    message = "Valid BIC"
    if location[1] == "0":
        message += " (test & training BIC: location code ends in 0, not live on SWIFT)"
    return ValidationResult(True, Reason.OK, message, bic)
