# fx-summary

Command-line tool that reads a CSV of daily FX rates (`date,pair,rate`) and prints, per pair:

- **Latest** – rate on the pair's most recent date
- **30d High / Low** – over the 30 days ending on that date (inclusive)
- **30d %Chg** – `(latest − first rate in window) / first rate × 100`

## Usage

```
uv run fx_summary.py sample.csv
```

```
Pair       Latest  30d High   30d Low  30d %Chg       As of
-------  --------  --------  --------  --------  ----------
JPY/EUR  0.006000  0.006185  0.005991    -1.31%  2026-12-09
JPY/SGD  0.008770  0.008798  0.008637    +1.55%  2026-12-09
JPY/USD  0.006539  0.006582  0.006409    +0.94%  2026-12-09
USD/EUR  0.943066  0.953790  0.934476    +0.47%  2026-12-09
```

No dependencies beyond the Python standard library.

## Behaviour notes

- The 30-day window is computed per pair, from that pair's own latest date.
- Rows may be in any order. Duplicate `(date, pair)` rows: the last one wins.
- Unparseable rows are skipped with a warning on stderr; a missing file or column exits with code 1.

## Files

| File | Purpose |
|---|---|
| `fx_summary.py` | The tool |
| `generate_sample.py` | Regenerates `sample.csv` (seeded random walk, weekdays only, ~60 days) |
| `sample.csv` | Synthetic data for JPY/USD, JPY/SGD, JPY/EUR, USD/EUR — not real market rates |
| `test_fx_summary.py` | Tests: `uv run --with pytest pytest` |
