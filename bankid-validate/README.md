# bankid-validate

Validate bank identifiers with a machine-readable reason:

- **IBAN** (ISO 13616) — country code, per-country length (SWIFT IBAN Registry), MOD 97-10 checksum
- **BIC / SWIFT code** (ISO 9362) — 8 or 11 characters: 4-letter bank, ISO 3166 country, 2-char location, optional 3-char branch

Pure Python, no runtime dependencies, typed (`py.typed`), Python 3.10+.

## Usage

```python
from bankid import validate_iban, validate_bic, Reason

r = validate_iban("GB82 WEST 1234 5698 7654 32")
r.valid        # True
r.reason       # Reason.OK
r.normalized   # 'GB82WEST12345698765432'

r = validate_iban("DE89370400440532013001")
r.valid        # False
r.reason       # Reason.INVALID_CHECKSUM   (r.reason.value == "invalid_checksum")
r.message      # 'IBAN check digits do not match (possible typo)'

if validate_bic("deutdeff500"):   # results are truthy when valid
    ...
```

Each function returns a frozen `ValidationResult(valid, reason, message, normalized)`:

| Field | Meaning |
|---|---|
| `valid` | `True` if every check passed |
| `reason` | `Reason` enum — stable string values, safe to store or return from an API |
| `message` | human-readable explanation for end users |
| `normalized` | canonical form (no spaces, upper-case), or `None` if input was empty |

Bad data never raises. A non-`str` argument raises `TypeError` (that's a programming error).

## Reason codes

| Reason | IBAN | BIC |
|---|---|---|
| `ok` | ✓ | ✓ |
| `empty` | ✓ | ✓ |
| `invalid_characters` — anything but ASCII A-Z / 0-9 (and spaces for IBAN) | ✓ | ✓ |
| `invalid_country_code` — not two letters | ✓ | ✓ |
| `unsupported_country` — country has no IBAN | ✓ | |
| `invalid_length` — IBAN: wrong for country; BIC: not 8 or 11 | ✓ | ✓ |
| `invalid_check_digits_format` — chars 3-4 not digits | ✓ | |
| `invalid_checksum` — MOD 97-10 fails, or check digits are 00/01/99 | ✓ | |
| `unknown_country` — not an ISO 3166-1 code | | ✓ |
| `invalid_bank_code` — first 4 not letters | | ✓ |
| `invalid_location_code` — starts with 0 or 1, or 2nd char is letter O | | ✓ |
| `invalid_branch_code` — branch starts with X but isn't XXX | | ✓ |

Checks run in the order listed in each function's docstring; the first failure is reported.

## Behaviour notes

- **IBAN** input may be in print format (`DE89 3704 ...`) and any case; all whitespace (incl. tabs and non-breaking spaces from copy-paste) is removed.
- **BIC** surrounding whitespace is stripped and lower case accepted; inner spaces are invalid.
- Only ASCII letters are upper-cased and any non-ASCII character is rejected, so look-alikes such as full-width digits or `ß` (which upper-cases to `SS`) cannot slip through.
- Check digits `00`, `01`, `99` are rejected: MOD 97-10 only produces 02–98, but those three values can pass a naive `mod 97 == 1` test.
- A BIC whose location code ends in `0` is a SWIFT test & training BIC: it is reported valid, with a note in `message`. Locations starting with `0`/`1`, or with letter `O` second, are invalid.
- `XK` (Kosovo) is accepted as a BIC country — SWIFT uses it.

## Limits

- Structure and checksum only. A valid result does **not** mean the account or bank exists — that needs the SWIFT BIC directory or a bank lookup service.
- No per-country BBAN format checks or national check digits (e.g. the Spanish or French internal keys).
- Country data in `src/bankid/_iban_registry.py` and `_countries.py` is a snapshot. Check it against the latest [SWIFT IBAN Registry](https://www.swift.com/standards/data-standards/iban-international-bank-account-number) before relying on it in production.

## Development

```
uv run --group dev pytest      # tests
uv build                        # sdist + wheel
```

In Claude Code, a hook (`.claude/hooks/run_pytest.py`) runs the tests after every file edit in this folder and shows Claude any failures. It is registered both here and in the repo root's `.claude/settings.json`, so it works from either starting folder.

Built test-first: tests in `tests/` were written and shown failing before the implementation.
