"""Tests for validate_bic. Run with: uv run --with pytest pytest"""

import pytest

from bankid import Reason, validate_bic

# --- valid --------------------------------------------------------------------

@pytest.mark.parametrize("bic", [
    "DEUTDEFF",      # Deutsche Bank, Frankfurt (8)
    "DEUTDEFF500",   # with branch (11)
    "NEDSZAJJXXX",   # primary office branch XXX
    "BOFAUS3N",      # alphanumeric location
    "BNPAFRPP",
    "CHASUS33",
    "MIDLGB22",
    "BKTRUS33XXX",
    "RZTIAT22263",
    "DEUTXKFF",      # XK (Kosovo) is used by SWIFT
])
def test_valid_bics(bic):
    result = validate_bic(bic)
    assert result.valid, result.message
    assert result.reason is Reason.OK
    assert result.normalized == bic


def test_lowercase_and_surrounding_whitespace_are_normalized():
    result = validate_bic("  deutdeff500\n")
    assert result.valid
    assert result.normalized == "DEUTDEFF500"


def test_test_bic_is_valid_but_flagged_in_message():
    # A '0' as the second location character marks a test & training BIC.
    result = validate_bic("ABCDDE22")
    assert result.valid
    assert "test" not in result.message.lower()
    result = validate_bic("ABCDDE20")
    assert result.valid
    assert "test" in result.message.lower()


@pytest.mark.parametrize("value", [
    "DEUTDE01",     # location may not start with 0
    "DEUTDE0A",
    "DEUTDE1A",     # ... or with 1
    "DEUTDE1O",
    "DEUTDE2O",     # second character may not be letter O (confusable with 0)
    "DEUTDEFO500",
    "DEUTDE00",
])
def test_invalid_location_code(value):
    result = validate_bic(value)
    assert not result.valid
    assert result.reason is Reason.INVALID_LOCATION_CODE
    assert value[6:8] in result.message


# --- invalid ------------------------------------------------------------------

@pytest.mark.parametrize("value", ["", "   ", "\n"])
def test_empty(value):
    result = validate_bic(value)
    assert not result.valid
    assert result.reason is Reason.EMPTY
    assert result.normalized is None


@pytest.mark.parametrize("value", ["DEUTDEF", "DEUTDEFF5", "DEUTDEFF50", "DEUTDEFF5000", "D"])
def test_length_must_be_8_or_11(value):
    result = validate_bic(value)
    assert not result.valid
    assert result.reason is Reason.INVALID_LENGTH
    assert str(len(value)) in result.message


@pytest.mark.parametrize("value", ["DEUT DEFF", "DEUTDE_F", "DEUTDEFF-500", "DEUTDÉFF", "DEUTDEFF５00", "DEUTDEFFß5"])
def test_invalid_characters(value):
    result = validate_bic(value)
    assert not result.valid
    assert result.reason is Reason.INVALID_CHARACTERS


def test_invalid_characters_still_reports_canonical_normalized():
    result = validate_bic(" deut deff ")
    assert result.reason is Reason.INVALID_CHARACTERS
    assert result.normalized == "DEUTDEFF"


@pytest.mark.parametrize("value", ["DEU1DEFF", "1EUTDEFF", "1234DEFF500"])
def test_bank_code_must_be_four_letters(value):
    result = validate_bic(value)
    assert not result.valid
    assert result.reason is Reason.INVALID_BANK_CODE


@pytest.mark.parametrize("value", ["DEUTD1FF", "DEUT12FF", "DEUT1EFF500"])
def test_country_code_must_be_two_letters(value):
    result = validate_bic(value)
    assert not result.valid
    assert result.reason is Reason.INVALID_COUNTRY_CODE


@pytest.mark.parametrize("value", ["DEUTZZFF", "DEUTUKFF", "DEUTAAFF500"])
def test_country_code_must_be_iso_3166(value):
    # UK is not an ISO 3166-1 code (Great Britain is GB).
    result = validate_bic(value)
    assert not result.valid
    assert result.reason is Reason.UNKNOWN_COUNTRY
    assert value[4:6] in result.message


@pytest.mark.parametrize("value", ["DEUTDEFFXAB", "DEUTDEFFXX1", "DEUTDEFFX00"])
def test_branch_starting_with_x_must_be_xxx(value):
    result = validate_bic(value)
    assert not result.valid
    assert result.reason is Reason.INVALID_BRANCH_CODE


# --- API contract -------------------------------------------------------------

@pytest.mark.parametrize("value", [None, 12345678, b"DEUTDEFF"])
def test_non_string_raises_type_error(value):
    with pytest.raises(TypeError):
        validate_bic(value)


def test_result_is_truthy_only_when_valid():
    assert validate_bic("DEUTDEFF")
    assert not validate_bic("DEUTZZFF")
