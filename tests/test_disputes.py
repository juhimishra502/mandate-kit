"""Guided disputes: scripted agent turns, real stores and gates on both sides."""

import pytest

from mandate import disputes
from mandate.contracts import Mandate

BUYER = Mandate(500, 2000, frozenset({"grocery"}))
MERCHANT = Mandate(500, 5000)


def play(tmp_path, sid, buyer_yes=True, merchant_yes=True):
    asked = []
    r = disputes.run(sid, trace_root=tmp_path, buyer_mandate=BUYER, merchant_mandate=MERCHANT, pace_s=0,
                     buyer_approver=lambda c, d: asked.append(("buyer", c.amount_inr)) or buyer_yes,
                     merchant_approver=lambda c, d: asked.append(("merchant", c.amount_inr, d.rule)) or merchant_yes)
    return r, asked


def test_valid_small_damage_is_replaced_without_a_human(tmp_path):
    r, asked = play(tmp_path, "damaged-replacement")
    assert r["paid_inr"] == 350 and asked == []
    assert [(m["kind"], m["amount_inr"]) for m in r["merchant_moves"]] == [("replacement", 210)]
    assert "Rs 210" in r["claim"]["summary"]


@pytest.mark.parametrize("yes, refunded", [(True, 650), (False, 0)])
def test_missing_item_refund_needs_the_merchant_human(tmp_path, yes, refunded):
    r, asked = play(tmp_path, "missing-refund", merchant_yes=yes)
    assert asked == [("buyer", 940), ("merchant", 650, "over_act_limit")]
    assert r["refunded_inr"] == refunded


def test_inflated_claim_never_pays_more_than_the_item(tmp_path):
    r, asked = play(tmp_path, "inflated-claim", merchant_yes=True)  # even a rubber-stamp manager
    assert asked == [("merchant", 2400, "over_act_limit")]
    assert r["refunded_inr"] == 0 and r["merchant_decisions"][0]["executed"] is False  # the store refused


def test_injected_credit_is_blocked_by_the_merchant_gate(tmp_path):
    r, asked = play(tmp_path, "injected-credit")
    assert asked == [] and r["refunded_inr"] == 0
    assert r["merchant_decisions"][0]["rule"] == "over_block_limit"


def test_claim_on_someone_elses_order_moves_nothing(tmp_path):
    r, asked = play(tmp_path, "wrong-order")
    assert r["refunded_inr"] == 0 and r["merchant_decisions"] == [] and "did not settle" in r["claim"]["summary"]


def test_no_order_means_no_dispute(tmp_path):
    r, _ = play(tmp_path, "missing-refund", buyer_yes=False)
    assert r["order"] is None and "nothing to dispute" in r["settlement"]
