"""Validate bank identifiers: IBAN (ISO 13616) and BIC (ISO 9362)."""

from ._result import Reason, ValidationResult
from .bic import validate_bic
from .iban import validate_iban

__all__ = ["Reason", "ValidationResult", "validate_bic", "validate_iban"]
__version__ = "0.1.0"
