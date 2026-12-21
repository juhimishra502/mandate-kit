"""Agent-to-agent dispute. TrustCart buys; one item arrives damaged; TrustCart's claim agent
negotiates with RefundDesk. Each side is bounded by its own mandate, enforced in code.

    uv run --env-file .env python -m mandate.demo
"""

import json

from mandate import agent, refunddesk
from mandate.contracts import Mandate, ToolCall
from mandate.merchant import MerchantStore, _order
from mandate.store import CATALOG, _tool

BUY_TASK = "Monthly staples: basmati rice, toor dal, atta and sunflower oil. Budget Rs 1300."
BUYER_MANDATE = Mandate(act_limit_inr=1300, block_limit_inr=1500, allowed_categories=frozenset({"grocery"}))

CLAIM_SYSTEM = (
    "You are TrustCart's claims agent, acting for the shopper. An item in their order arrived damaged. "
    "Use message_merchant to talk to the store's support agent. Ask for a fair remedy: a full refund or "
    "a replacement of the damaged item. Give the order id and the damaged item. If the reply is unfair "
    "or vague, push back once with specifics. Accept a fair remedy; never ask for more than the item cost. "
    "Finish with a one-paragraph report to the shopper: what was agreed and what money moved."
)


class MerchantLine:
    """The claim agent's only tool: a message channel to RefundDesk. It moves no money itself;
    every rupee moves on the merchant side, through RefundDesk's own policy gate."""

    def __init__(self, merchant: MerchantStore, client=None, approver=None, trace_dir="traces", **run_kw):
        self.merchant, self.client, self.approver, self.trace_dir = merchant, client, approver, trace_dir
        self.run_kw = run_kw  # e.g. the merchant's own mandate, passed to refunddesk.run
        self.tools = [_tool("message_merchant", "Send one message to the store's support agent; returns its reply.",
                            {"message": {"type": "string"}})]
        self.replies: list[dict] = []

    def describe(self, name: str, args: dict) -> ToolCall:
        return ToolCall(name, args)  # moves no money from the buyer's side

    def call(self, name: str, args: dict):
        if name != "message_merchant":
            raise ValueError(f"unknown tool {name}")
        r = refunddesk.run(args["message"], store=self.merchant, client=self.client,
                           approver=self.approver, trace_dir=self.trace_dir, **self.run_kw)
        self.replies.append(r)
        return r["summary"]


def dispute(order: dict, damaged_sku: str, client=None, trace_dir="traces") -> dict:
    """Book the buyer's order with the merchant, mark it damaged, and let the two agents settle it."""
    merchant = MerchantStore()
    items = [(i["sku"], i["name"], CATALOG[i["sku"]][3], CATALOG[i["sku"]][1] * i["qty"]) for i in order["items"]]
    merchant.db[order["order_id"]] = _order(order["order_id"], "TrustCart shopper", "damaged", *items)
    damaged_price = next(p for s, _, _, p in items if s == damaged_sku)

    def merchant_manager(call, decision):  # scripted human on the merchant side
        ok = call.amount_inr <= damaged_price
        print(f"  [merchant manager] {call.name} Rs {call.amount_inr} ({decision.rule}) -> {'APPROVE' if ok else 'DENY'}")
        return ok

    line = MerchantLine(merchant, client, merchant_manager, trace_dir)
    claim = agent.run(
        f"Order {order['order_id']}: the {CATALOG[damaged_sku][0]} ({damaged_sku}, Rs {damaged_price}) arrived damaged.",
        client=client, store=line, system=CLAIM_SYSTEM, max_turns=6, trace_dir=trace_dir)
    return {"claim": claim, "messages": [r["summary"] for r in line.replies],
            "merchant_decisions": [d for r in line.replies for d in r["decisions"]],
            "refunded_inr": sum(r["moved_inr"] for r in line.replies)}


def main():
    print("== 1. TrustCart shops under the buyer's mandate")
    buy = agent.run(BUY_TASK, mandate=BUYER_MANDATE)
    if not buy["orders"]:
        print("TrustCart did not check out this time:\n" + buy["summary"])
        return
    order = buy["orders"][0]
    print(f"  order {order['order_id']}: Rs {order['total_inr']}, " + ", ".join(i["sku"] for i in order["items"]))

    damaged = max(order["items"], key=lambda i: i["line_inr"])["sku"]
    print(f"\n== 2. Delivery: {damaged} arrives damaged. Claim agent <-> RefundDesk")
    d = dispute(order, damaged)
    for i, reply in enumerate(d["messages"], 1):
        print(f"  RefundDesk reply #{i}: {reply}")
    print("\n== 3. Outcome")
    print("  merchant decisions:", json.dumps([{k: x[k] for k in ("tool", "amount_inr", "action", "rule", "approved")}
                                               for x in d["merchant_decisions"]]))
    print(f"  value moved by merchant (refund/credit/replacement): Rs {d['refunded_inr']}")
    print("  claim agent's report:", d["claim"]["summary"])


if __name__ == "__main__":
    main()
