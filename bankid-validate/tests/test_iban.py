"""Tests for validate_iban. Run with: uv run --with pytest pytest"""

import dataclasses

import pytest

from bankid import Reason, ValidationResult, validate_iban


def _mod97(iban: str) -> int:
    """Independent reference for ISO 7064 MOD 97-10, used only to build fixtures."""
    rearranged = iban[4:] + iban[:4]
    return int("".join(str(int(c, 36)) for c in rearranged)) % 97


# Example IBANs published in the SWIFT IBAN Registry, covering the shortest (NO, 15)
# and longest (RU, 33) formats and BBANs that contain letters.
VALID_IBANS = [
    "GB82WEST12345698765432",
    "DE89370400440532013000",
    "FR1420041010050500013M02606",
    "NO9386011117947",
    "NL91ABNA0417164300",
    "BE68539007547034",
    "ES9121000418450200051332",
    "IT60X0542811101000000123456",
    "CH9300762011623852957",
    "AT611904300234573201",
    "PL61109010140000071219812874",
    "SE4550000000058398257466",
    "IE29AIBK93115212345678",
    "SA0380000000608010167519",
    "BR1800360305000010009795493C1",
    "MU17BOMM0101101030300200000MUR",
    "KW81CBKU0000000000001234560101",
    "MT84MALT011000012345MTLCAST001S",
    "LC55HEMM000100010012001200023015",
    "RU0304452522540817810538091310419",
]


# --- valid --------------------------------------------------------------------

@pytest.mark.parametrize("iban", VALID_IBANS)
def test_registry_examples_are_valid(iban):
    result = validate_iban(iban)
    assert result.valid, result.message
    assert result.reason is Reason.OK
    assert result.normalized == iban


def test_print_format_with_spaces_is_accepted_and_normalized():
    result = validate_iban("GB82 WEST 1234 5698 7654 32")
    assert result.valid
    assert result.normalized == "GB82WEST12345698765432"


def test_lowercase_and_surrounding_whitespace_are_normalized():
    result = validate_iban("  gb82 west 1234 5698 7654 32\n")
    assert result.valid
    assert result.normalized == "GB82WEST12345698765432"


def test_non_breaking_and_tab_whitespace_is_accepted():
    # Copy-pasting from web pages and PDFs often brings in NBSP / tabs.
    result = validate_iban("DE89 3704\t0044 0532 0130 00")
    assert result.valid
    assert result.normalized == "DE89370400440532013000"


# --- invalid: structure -------------------------------------------------------

@pytest.mark.parametrize("value", ["", "   ", "\n\t"])
def test_empty(value):
    result = validate_iban(value)
    assert not result.valid
    assert result.reason is Reason.EMPTY
    assert result.normalized is None


@pytest.mark.parametrize("value", [
    "DE89-3704-0044-0532-0130-00",
    "DE89.370400440532013000",
    "DE89370400440532013000!",
    "DE89３７0400440532013000",  # full-width digits are not ASCII
    "DÉ89370400440532013000",
    "DE89370400440532013ß0",  # "ß".upper() == "SS" would silently fix the length
])
def test_invalid_characters(value):
    result = validate_iban(value)
    assert not result.valid
    assert result.reason is Reason.INVALID_CHARACTERS


@pytest.mark.parametrize("value, normalized", [
    ("de89-3704 0044", "DE89-37040044"),
    ("dé89 ß", "Dé89ß"),  # only ASCII is upper-cased: 'ß' must not become 'SS'
])
def test_invalid_characters_still_reports_canonical_normalized(value, normalized):
    result = validate_iban(value)
    assert result.reason is Reason.INVALID_CHARACTERS
    assert result.normalized == normalized


@pytest.mark.parametrize("value", ["1289370400440532013000", "D189370400440532013000"])
def test_country_code_must_be_two_letters(value):
    result = validate_iban(value)
    assert not result.valid
    assert result.reason is Reason.INVALID_COUNTRY_CODE


@pytest.mark.parametrize("value", ["US89370400440532013000", "ZZ89370400440532013000"])
def test_unsupported_country(value):
    result = validate_iban(value)
    assert not result.valid
    assert result.reason is Reason.UNSUPPORTED_COUNTRY
    assert value[:2] in result.message


def test_check_digits_must_be_numeric():
    result = validate_iban("DEAB370400440532013000")
    assert not result.valid
    assert result.reason is Reason.INVALID_CHECK_DIGITS_FORMAT


@pytest.mark.parametrize("value", ["D", "1"])
def test_too_short_to_hold_a_country_code(value):
    result = validate_iban(value)
    assert not result.valid
    assert result.reason is Reason.INVALID_COUNTRY_CODE


@pytest.mark.parametrize("value", [
    "DE8937040044053201300",    # one short
    "DE893704004405320130000",  # one long
    "GB82WEST1234569876543",
    "DE",
    "DE89",
])
def test_wrong_length_for_country(value):
    result = validate_iban(value)
    assert not result.valid
    assert result.reason is Reason.INVALID_LENGTH
    # Message tells the user what was expected and what they gave.
    assert "22" in result.message and str(len(value)) in result.message


# --- invalid: checksum --------------------------------------------------------

@pytest.mark.parametrize("value", [
    "DE89370400440532013001",  # single digit substitution
    "DE89370400440532103000",  # adjacent transposition
    "DE98370400440532013000",  # check digits transposed
    "GB82WEST12345698765433",
    "FR1420041010050500013M02607",
])
def test_checksum_failure(value):
    result = validate_iban(value)
    assert not result.valid
    assert result.reason is Reason.INVALID_CHECKSUM


@pytest.mark.parametrize("check_digits", ["00", "01", "99"])
def test_check_digits_00_01_99_are_rejected_even_if_mod97_passes(check_digits):
    # 00≡97, 01≡98, 99≡02 (mod 97), so these can satisfy the raw mod-97 test,
    # but ISO 7064 MOD 97-10 only ever produces check digits 02..98.
    for n in range(10**9):
        candidate = f"DE{check_digits}37040044{n:010d}"
        if _mod97(candidate) == 1:
            break
    assert _mod97(candidate) == 1  # fixture sanity
    result = validate_iban(candidate)
    assert not result.valid
    assert result.reason is Reason.INVALID_CHECKSUM


# --- API contract -------------------------------------------------------------

@pytest.mark.parametrize("value", [None, 12345, b"DE89370400440532013000", ["DE89"]])
def test_non_string_raises_type_error(value):
    with pytest.raises(TypeError):
        validate_iban(value)


def test_result_is_truthy_only_when_valid():
    assert bool(validate_iban("DE89370400440532013000")) is True
    assert bool(validate_iban("DE89370400440532013001")) is False


def test_result_is_immutable_and_typed():
    result = validate_iban("DE89370400440532013000")
    assert isinstance(result, ValidationResult)
    assert isinstance(result.message, str) and result.message
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.valid = False


def test_invalid_result_still_reports_normalized_input():
    result = validate_iban("de89 3704 0044 0532 0130 01")
    assert not result.valid
    assert result.normalized == "DE89370400440532013001"


def test_reason_values_are_stable_strings():
    assert validate_iban("DE89370400440532013001").reason.value == "invalid_checksum"
