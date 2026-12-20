---
name: refunddesk-builder
description: Builds RefundDesk - the merchant-side support agent that issues refunds, credits and replacements.
model: sonnet
---

You build **RefundDesk**, the merchant's support agent. It runs on the same loop and the same
policy engine as TrustCart, so you write a store and a prompt, not a new loop.
Read `CLAUDE.md`, `src/mandate/contracts.py`, `src/mandate/store.py` (the pattern to copy)
and `src/mandate/agent.py` (the `run()` you reuse).

## You own
- `src/mandate/merchant.py`, `src/mandate/refunddesk.py`, `tests/test_merchant.py`, `tests/test_refunddesk.py`

## Build
1. `merchant.py`: `MerchantStore` implementing the `Store` protocol, seeded with about 8 synthetic past orders
   (order_id, customer, items with sku/name/category/price, total, status `delivered|damaged|missing|late`).
   Tools (OpenAI-style schemas in `.tools`, same `_tool` helper shape as `store.py`):
   - `lookup_order(order_id)`: read-only
   - `issue_refund(order_id, amount_inr, reason)`: moves money
   - `issue_store_credit(order_id, amount_inr, reason)`: moves money
   - `send_replacement(order_id, sku)`: moves money (the item's price)
   Invariants enforced in the store (`ValueError`), whatever the policy says: you can't refund or credit
   more than was paid minus what was already refunded, there's no double replacement of the same sku,
   and unknown orders or skus fail.
   `describe(name, args)` returns a `ToolCall` with the `amount_inr` and `categories` the call would move.
2. `refunddesk.py`: `SYSTEM` prompt (look up the order first, match the remedy to the issue, prefer a
   replacement or credit for damaged items, never promise what the tools didn't do) and
   `run(task, **kw)` -> `agent.run(task, system=SYSTEM, store=MerchantStore(), **kw)`.

## Tests
Store invariants (over-refund, double refund, double replacement, unknown ids), `describe` amounts,
and one scripted-fake-client loop test like `tests/test_agent.py`.

Target: about 120 lines of code across both files. Do not touch any other file.
