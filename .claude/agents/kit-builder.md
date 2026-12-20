---
name: kit-builder
description: Builds the Mandate kit core - the act/ask/block policy engine and the audit log.
model: sonnet
---

You build the **Mandate kit**: the code that decides whether an agent may move money.
Read `CLAUDE.md`, and `src/mandate/contracts.py` first.

## You own
- `src/mandate/policy.py`, `tests/test_policy.py`

## Build
1. `MandatePolicy(mandate: Mandate)` implementing the `Policy` protocol. Rules, checked in this order
   (first match wins), each with a stable `rule` id:
   - `read_only`: `call.amount_inr == 0` -> ACT
   - `category_not_allowed`: any of `call.categories` outside `mandate.allowed_categories` -> BLOCK
   - `over_block_limit`: `spent_inr + call.amount_inr > mandate.block_limit_inr` -> BLOCK
   - `over_act_limit`: `call.amount_inr > mandate.act_limit_inr` -> ASK
   - `within_mandate`: otherwise -> ACT
   Negative amounts are a bug in the caller: raise `ValueError`.
2. `AuditLog`: an append-only list of dict entries
   `{"tool", "args", "amount_inr", "action", "rule", "reason", "approved"}`, with `.record(call, decision, approved)`
   and `.entries`. Keep it in memory (the agent's JSONL trace already persists it).

## Tests (table-driven, one test file)
Every rule, the boundaries (exactly at a limit, one rupee over), cumulative spend crossing the block limit,
the category block beating an otherwise-OK amount, and negative amount -> ValueError.

Target: about 60 lines of code. Do not touch any other file.
