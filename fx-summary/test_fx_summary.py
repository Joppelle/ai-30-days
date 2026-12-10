"""Tests for fx_summary. Run with: uv run --with pytest pytest"""

from datetime import date

import pytest

from fx_summary import load_rates, main, summarise


def write_csv(tmp_path, text):
    p = tmp_path / "rates.csv"
    p.write_text(text)
    return str(p)


def test_summary_uses_only_last_30_days(tmp_path):
    path = write_csv(tmp_path, "\n".join([
        "date,pair,rate",
        "2026-10-01,USD/EUR,2.00",   # older than 30 days before 2026-12-01: excluded
        "2026-11-01,USD/EUR,1.00",   # exactly 30 days before: included (window start)
        "2026-11-15,USD/EUR,1.50",
        "2026-11-20,USD/EUR,0.80",
        "2026-12-01,USD/EUR,1.10",
    ]))
    s = summarise("USD/EUR", load_rates(path)["USD/EUR"])
    assert s.as_of == date(2026, 12, 1)
    assert s.latest == 1.10
    assert s.high == 1.50
    assert s.low == 0.80
    assert s.pct_change == pytest.approx(10.0)


def test_pairs_are_independent_and_rows_unsorted(tmp_path):
    path = write_csv(tmp_path, "\n".join([
        "date,pair,rate",
        "2026-12-02,JPY/USD,0.0070",
        "2026-12-01,JPY/USD,0.0068",
        "2026-12-01,USD/EUR,0.90",
    ]))
    rates = load_rates(path)
    s = summarise("JPY/USD", rates["JPY/USD"])
    assert s.latest == 0.0070
    assert s.pct_change == pytest.approx((0.0070 - 0.0068) / 0.0068 * 100)
    assert summarise("USD/EUR", rates["USD/EUR"]).pct_change == 0


def test_bad_rows_skipped_and_duplicates_last_wins(tmp_path, capsys):
    path = write_csv(tmp_path, "\n".join([
        "date,pair,rate",
        "2026-12-01,USD/EUR,0.90",
        "not-a-date,USD/EUR,0.91",
        "2026-12-02,USD/EUR,abc",
        "2026-12-01,USD/EUR,0.95",
    ]))
    rates = load_rates(path)
    assert rates == {"USD/EUR": {date(2026, 12, 1): 0.95}}
    assert capsys.readouterr().err.count("warning") == 2


def test_missing_column_and_missing_file(tmp_path, capsys):
    path = write_csv(tmp_path, "date,pair\n2026-12-01,USD/EUR\n")
    assert main([path]) == 1
    assert "missing required column" in capsys.readouterr().err
    assert main([str(tmp_path / "nope.csv")]) == 1


def test_sample_csv_runs(capsys):
    assert main(["sample.csv"]) == 0
    out = capsys.readouterr().out
    for pair in ("JPY/USD", "JPY/SGD", "JPY/EUR", "USD/EUR"):
        assert pair in out
