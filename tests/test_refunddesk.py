import json

from test_agent import FakeClient, call

from mandate.refunddesk import SYSTEM, run


def test_loop_looks_up_then_replaces_and_rejects_a_double_replacement(tmp_path):
    client = FakeClient([
        [call("a", "lookup_order", {"order_id": "ORD-1002"})],
        [call("b", "send_replacement", {"order_id": "ORD-1002", "sku": "HEADPH-01"}),
         call("c", "send_replacement", {"order_id": "ORD-1002", "sku": "HEADPH-01"})],
        "Replacement sent.",
    ])
    # Rs 2499 is over the merchant's Rs 500 auto limit, so a human must approve it.
    r = run("my headphones arrived broken, order ORD-1002", client=client,
            approver=lambda c, d: True, trace_dir=str(tmp_path))

    assert r["stop_reason"] == "stop" and r["turns"] == 3
    assert r["decisions"][0]["action"] == "ask" and r["moved_inr"] == 2499
    assert [o["kind"] for o in r["orders"]] == ["replacement"] and r["orders"][0]["amount_inr"] == 2499
    assert client.calls[0]["messages"][0]["content"] == SYSTEM
    assert {t["function"]["name"] for t in client.calls[0]["tools"]} >= {"lookup_order", "issue_refund"}
    tool_msgs = [m["content"] for m in client.calls[2]["messages"] if m["role"] == "tool"]
    assert "already replaced" in json.loads(tool_msgs[-1])
