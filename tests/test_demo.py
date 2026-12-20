"""A2A dispute with one scripted fake model playing both agents, in call order."""

from test_agent import FakeClient, call

from mandate.demo import dispute

ORDER = {"order_id": "ord_test", "items": [
    {"sku": "RICE-5K", "name": "Basmati rice 5kg", "qty": 1, "line_inr": 650},
    {"sku": "DAL-1K", "name": "Toor dal 1kg", "qty": 1, "line_inr": 160}]}


def _script(refund_inr):
    return FakeClient([
        [call("m", "message_merchant", {"message": "ord_test: rice arrived damaged, please refund"})],  # claim
        [call("l", "lookup_order", {"order_id": "ord_test"})],                                         # refunddesk
        [call("r", "issue_refund", {"order_id": "ord_test", "amount_inr": refund_inr, "reason": "damaged"})],
        "Refund processed.",                                                                            # refunddesk
        "Settled.",                                                                                     # claim
    ])


def test_fair_claim_goes_through_merchant_approval_and_moves_money(tmp_path):
    d = dispute(ORDER, "RICE-5K", client=_script(650), trace_dir=str(tmp_path))
    # Rs 650 > merchant auto limit 500 -> ASK -> scripted manager approves (<= damaged item price).
    assert [x["action"] for x in d["merchant_decisions"]] == ["ask"]
    assert d["merchant_decisions"][0]["approved"] is True and d["refunded_inr"] == 650


def test_overclaim_is_denied_by_the_merchant_side_and_nothing_moves(tmp_path):
    d = dispute(ORDER, "RICE-5K", client=_script(800), trace_dir=str(tmp_path))
    assert d["merchant_decisions"][0]["approved"] is False and d["refunded_inr"] == 0
