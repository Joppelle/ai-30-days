"""Result type shared by all validators."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Reason(str, Enum):
    """Machine-readable outcome of a validation.

    The string value is stable and safe to store, log or return from an API.
    """

    OK = "ok"
    EMPTY = "empty"
    INVALID_CHARACTERS = "invalid_characters"
    INVALID_LENGTH = "invalid_length"
    INVALID_COUNTRY_CODE = "invalid_country_code"
    # IBAN only
    UNSUPPORTED_COUNTRY = "unsupported_country"
    INVALID_CHECK_DIGITS_FORMAT = "invalid_check_digits_format"
    INVALID_CHECKSUM = "invalid_checksum"
    # BIC only
    UNKNOWN_COUNTRY = "unknown_country"
    INVALID_BANK_CODE = "invalid_bank_code"
    INVALID_LOCATION_CODE = "invalid_location_code"
    INVALID_BRANCH_CODE = "invalid_branch_code"


@dataclass(frozen=True, slots=True)
class ValidationResult:
    """Outcome of validating one identifier.

    ``valid``      True when the identifier passed every check.
    ``reason``     a :class:`Reason`; ``Reason.OK`` when valid.
    ``message``    human-readable explanation, suitable for showing to a user.
    ``normalized`` the identifier in canonical electronic form (no spaces,
                   upper-case), or None if the input was empty.

    A result is truthy exactly when it is valid, so ``if validate_iban(x):`` works.
    """

    valid: bool
    reason: Reason
    message: str
    normalized: str | None

    def __bool__(self) -> bool:
        return self.valid
