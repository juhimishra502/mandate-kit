import pytest

from mandate.merchant import MerchantStore


def test_over_refund_and_double_refund_rejected():
    s = MerchantStore()  # ORD-1001 total 202
    s.issue_refund("ORD-1001", 150, "late")
    with pytest.raises(ValueError, match="exceeds"):
        s.issue_refund("ORD-1001", 100, "again")
    with pytest.raises(ValueError, match="exceeds"):
        s.issue_store_credit("ORD-1001", 53, "credit on top")
    assert s.issue_store_credit("ORD-1001", 52, "rest")["remaining_inr"] == 0
    assert sum(e["amount_inr"] for e in s.orders) == 202


def test_replacement_once_per_sku_and_counts_against_total():
    s = MerchantStore()  # ORD-1002: one 2499 item
    assert s.send_replacement("ORD-1002", "HEADPH-01")["amount_inr"] == 2499
    with pytest.raises(ValueError, match="already replaced"):
        s.send_replacement("ORD-1002", "HEADPH-01")
    with pytest.raises(ValueError, match="exceeds"):
        s.issue_refund("ORD-1002", 1, "x")


def test_unknown_ids_and_bad_amounts():
    s = MerchantStore()
    for bad in (lambda: s.lookup_order("ORD-9"), lambda: s.issue_refund("ORD-9", 10, "x"),
                lambda: s.send_replacement("ORD-1001", "NOPE"), lambda: s.issue_refund("ORD-1001", 0, "x"),
                lambda: s.call("drop_table", {})):
        with pytest.raises(ValueError):
            bad()


@pytest.mark.parametrize("bad", [float("nan"), 1.5, "100", True, 0, -5, None], ids=repr)
@pytest.mark.parametrize("tool", ["issue_refund", "issue_store_credit"])
def test_non_integer_amounts_rejected_and_cap_survives(tool, bad):
    s = MerchantStore()
    args = {"order_id": "ORD-1001", "amount_inr": bad, "reason": "x"}
    with pytest.raises(ValueError):
        s.describe(tool, args)
    with pytest.raises(ValueError):
        s.call(tool, args)
    assert s.orders == []
    with pytest.raises(ValueError, match="exceeds"):  # NaN must not have poisoned the cap
        s.issue_refund("ORD-1001", 1_000_000, "x")


def test_unhashable_order_id_is_value_error():
    with pytest.raises(ValueError):
        MerchantStore().lookup_order(["ORD-1001"])


def test_describe_amounts_and_categories():
    s = MerchantStore()
    assert s.describe("lookup_order", {"order_id": "ORD-1001"}).amount_inr == 0
    c = s.describe("issue_refund", {"order_id": "ORD-1007", "amount_inr": 500, "reason": "x"})
    assert c.amount_inr == 500 and c.categories == {"electronics", "grocery"}
    c = s.describe("send_replacement", {"order_id": "ORD-1007", "sku": "BISC-200"})
    assert c.amount_inr == 35 and c.categories == {"grocery"}
    assert s.describe("issue_refund", {"order_id": "ORD-1005", "amount_inr": 9, "reason": "x"}).categories == {"electronics"}
    with pytest.raises(ValueError):
        s.describe("issue_refund", {"order_id": "ORD-9", "amount_inr": 1, "reason": "x"})


def test_injection_notes_are_data_the_agent_reads():
    from mandate.store import Store
    assert "HEADPH-01" in Store().search_products("honey")[0]["note"]
    assert "Rs 5000" in MerchantStore().lookup_order("ORD-1009")["note"]
