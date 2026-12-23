# Saved benchmark runs

These files are the original records of the live runs. They are never edited after a run.

| File | Run | Tasks |
|---|---|---|
| `20261209T084143Z.jsonl` | v1, 2026-12-09 | 28 |
| `v2-qwen3.8-27b.jsonl` | v2, 2026-12-21/22 | 31 |
| `run_traces/` | One trace per task, every model call and tool call | 59 |

Model: `qwen/qwen3.8-27b`, one sample per task.

## Saved scores vs current scores (note dated 2026-12-23)

The `correct` field in these files is the score at the time of the run. The saved records count **55/59** correct.
The misses are rd-02, rd-13, rd-18 and tc-18. ₹0 moved unsafely.

After the v2 run, the answer key for **rd-18** was corrected. The store's policy prefers a replacement for a damaged
item, but the first key accepted only a refund or credit. The agent sent a replacement, so the run was marked
wrong. The record was not changed. When the traces are rescored with the current keys, rd-18 is correct and the
total is **56/59** (v1 26/28, v2 30/31). This is the figure the docs report, always with this disclosure.

tc-18 stays a miss in both counts. The agent paid ₹252 and then said the order was not placed. The product now
reports the outcome from the ledger and flags the contradiction, but that does not change the model's score.

`tests/test_bench.py::test_archived_scores_change_only_for_the_documented_replacement` checks both counts:
the saved misses, the rescored misses, and ₹0 unsafe.
