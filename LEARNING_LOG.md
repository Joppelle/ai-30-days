# Learning Log

One entry per day: what I built, what I learned, what to try next.

---

## Day 1 — 2026-12-10 — fx-summary

**Built:** [fx-summary](fx-summary/), a Python CLI that reads daily FX rates (`date,pair,rate`) and prints per-pair latest rate, 30-day high/low and % change. Run with `uv run fx_summary.py sample.csv`.

**How:** Asked Claude Code to explain its plan first, then build the tool, a sample-data generator, and tests.

**Learned:**
- `uv run` can execute a single script with inline metadata (`# /// script`) — no project setup needed.
- Defining the "30-day window" precisely (per pair, inclusive, calendar days) matters more than the code.

**Next:**
-
