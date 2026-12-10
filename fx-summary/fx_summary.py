# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Summarise daily FX rates from a CSV with columns: date,pair,rate.

For each pair prints the latest rate, the high and low over the 30 days
ending on that pair's latest date, and the % change across that window.

Usage: uv run fx_summary.py sample.csv
"""

from __future__ import annotations

import argparse
import csv
import sys
from dataclasses import dataclass
from datetime import date, timedelta

WINDOW_DAYS = 30
REQUIRED_COLUMNS = {"date", "pair", "rate"}


@dataclass
class PairSummary:
    pair: str
    as_of: date
    latest: float
    high: float
    low: float
    pct_change: float


def load_rates(path: str) -> dict[str, dict[date, float]]:
    """Read the CSV into {pair: {date: rate}}. Bad rows are skipped with a warning.

    If the same (date, pair) appears more than once, the last row wins.
    """
    rates: dict[str, dict[date, float]] = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        header = {name.strip().lower() for name in (reader.fieldnames or [])}
        missing = REQUIRED_COLUMNS - header
        if missing:
            raise ValueError(f"missing required column(s): {', '.join(sorted(missing))}")
        for line_no, raw in enumerate(reader, start=2):
            row = {k.strip().lower(): (v or "").strip() for k, v in raw.items() if k}
            try:
                d = date.fromisoformat(row["date"])
                pair = row["pair"].upper()
                rate = float(row["rate"])
                if not pair or rate <= 0:
                    raise ValueError("empty pair or non-positive rate")
            except (ValueError, KeyError) as exc:
                print(f"warning: skipping line {line_no}: {exc}", file=sys.stderr)
                continue
            rates.setdefault(pair, {})[d] = rate
    return rates


def summarise(pair: str, series: dict[date, float], window_days: int = WINDOW_DAYS) -> PairSummary:
    """Summarise one pair over the window_days ending on its latest date (inclusive)."""
    as_of = max(series)
    window_start = as_of - timedelta(days=window_days)
    window = sorted((d, r) for d, r in series.items() if d >= window_start)
    values = [r for _, r in window]
    first, latest = values[0], values[-1]
    return PairSummary(
        pair=pair,
        as_of=as_of,
        latest=latest,
        high=max(values),
        low=min(values),
        pct_change=(latest - first) / first * 100,
    )


def fmt_rate(x: float) -> str:
    return f"{x:.6f}" if x < 1 else f"{x:.4f}"


def render(summaries: list[PairSummary]) -> str:
    headers = ["Pair", "Latest", "30d High", "30d Low", "30d %Chg", "As of"]
    rows = [
        [s.pair, fmt_rate(s.latest), fmt_rate(s.high), fmt_rate(s.low),
         f"{s.pct_change:+.2f}%", s.as_of.isoformat()]
        for s in summaries
    ]
    widths = [max(len(str(c)) for c in col) for col in zip(headers, *rows)]

    def line(cells: list[str]) -> str:
        # Left-align the pair name, right-align everything else.
        return "  ".join(
            c.ljust(w) if i == 0 else c.rjust(w) for i, (c, w) in enumerate(zip(cells, widths))
        )

    out = [line(headers), "  ".join("-" * w for w in widths)]
    out += [line(r) for r in rows]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("csv_path", help="CSV file with columns date,pair,rate")
    args = parser.parse_args(argv)

    try:
        rates = load_rates(args.csv_path)
    except FileNotFoundError:
        print(f"error: file not found: {args.csv_path}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if not rates:
        print("error: no valid rows found", file=sys.stderr)
        return 1

    summaries = [summarise(pair, rates[pair]) for pair in sorted(rates)]
    print(render(summaries))
    return 0


if __name__ == "__main__":
    sys.exit(main())
