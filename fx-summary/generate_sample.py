# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Generate sample.csv: ~60 days of synthetic daily FX rates (weekdays only).

Rates follow a seeded random walk so the output is reproducible.
Usage: uv run generate_sample.py [output.csv]
"""

import csv
import random
import sys
from datetime import date, timedelta

# pair -> (starting rate, daily volatility as a fraction)
PAIRS = {
    "JPY/USD": (0.00660, 0.006),
    "JPY/SGD": (0.00880, 0.005),
    "JPY/EUR": (0.00610, 0.005),
    "USD/EUR": (0.92000, 0.004),
}

END_DATE = date(2026, 12, 9)
CALENDAR_DAYS = 60
SEED = 30


def main() -> None:
    out_path = sys.argv[1] if len(sys.argv) > 1 else "sample.csv"
    rng = random.Random(SEED)
    start = END_DATE - timedelta(days=CALENDAR_DAYS - 1)
    days = [start + timedelta(days=i) for i in range(CALENDAR_DAYS)]
    business_days = [d for d in days if d.weekday() < 5]

    rates = {pair: start_rate for pair, (start_rate, _) in PAIRS.items()}
    with open(out_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["date", "pair", "rate"])
        for d in business_days:
            for pair, (_, vol) in PAIRS.items():
                rates[pair] *= 1 + rng.gauss(0, vol)
                precision = 6 if rates[pair] < 1 else 4
                writer.writerow([d.isoformat(), pair, f"{rates[pair]:.{precision + 2}f}"])
    print(f"Wrote {len(business_days) * len(PAIRS)} rows to {out_path}")


if __name__ == "__main__":
    main()
