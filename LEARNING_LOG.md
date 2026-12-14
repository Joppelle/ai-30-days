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

---

## Day 2 — 2026-12-11

**Learned:**
- Claude Code in the terminal is much better now than it was a year ago. Planning to make it my go-to.
- Code review is something I haven't done while creating stuff in Claude Code. I need to do this more to be a serious developer.

---

## Day 4 — 2026-12-14 — miniagent

**Learned:**
- How coding agents work, was a great articulation of what I have been missing in the last few months.
