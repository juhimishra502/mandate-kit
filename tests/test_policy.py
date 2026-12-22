import pytest

from mandate.contracts import Action, Decision, Mandate, ToolCall
from mandate.policy import AuditLog, Gate, MandatePolicy, parse_budget

M = Mandate(act_limit_inr=1000, block_limit_inr=5000, allowed_categories=frozenset({"food", "books"}))
A, K, B = Action.ACT, Action.ASK, Action.BLOCK


def call(amount, cats=()):
    return ToolCall("pay", {"x": 1}, amount, frozenset(cats))


@pytest.mark.parametrize("amount, cats, spent, action, rule", [
    (0, [], 0, A, "read_only"),
    (0, ["weapons"], 9999, A, "read_only"),            # read-only wins even over spent/category
    (500, ["weapons"], 0, B, "category_not_allowed"),
    (500, ["food", "weapons"], 0, B, "category_not_allowed"),
    (1, ["weapons"], 0, B, "category_not_allowed"),    # category block beats an OK amount
    (1500, ["weapons"], 0, B, "category_not_allowed"), # ...and beats ASK
    (1000, ["food"], 0, A, "within_mandate"),          # exactly at act limit
    (1001, ["food"], 0, K, "over_act_limit"),          # one rupee over
    (5000, ["food"], 0, K, "over_act_limit"),          # exactly at block limit
    (5001, ["food"], 0, B, "over_block_limit"),        # one rupee over
    (500, ["food"], 500, A, "within_mandate"),         # cumulative lands exactly on the auto limit
    (500, ["food"], 501, K, "over_act_total"),         # small, but the task's total isn't
    (500, ["food"], 4500, K, "over_act_total"),        # cumulative lands exactly on the block limit
    (500, ["food"], 4501, B, "over_block_limit"),      # cumulative crosses block limit
    (1001, ["food"], 4500, B, "over_block_limit"),     # block beats ask
    (500, [], 0, B, "category_unknown"),            # fail closed on unknown category
])
def test_decide(amount, cats, spent, action, rule):
    d = MandatePolicy(M).decide(call(amount, cats), spent)
    assert (d.action, d.rule) == (action, rule) and d.reason


def test_any_category_when_none_allowed_list():
    m = Mandate(1000, 5000)
    assert MandatePolicy(m).decide(call(500, ["weapons"]), 0).rule == "within_mandate"


def test_negative_amount_raises():
    with pytest.raises(ValueError):
        MandatePolicy(M).decide(call(-1), 0)


@pytest.mark.parametrize("amount, spent", [(1.5, 0), (True, 0), (500.0, 0), (500, -1), (500, 1.0), (500, True)])
def test_non_int_or_negative_raises(amount, spent):
    with pytest.raises(ValueError):
        MandatePolicy(M).decide(call(amount, ["food"]), spent)


def test_unknown_category_ok_when_unrestricted_or_read_only():
    assert MandatePolicy(Mandate(1000, 5000)).decide(call(500), 0).rule == "within_mandate"
    assert MandatePolicy(M).decide(call(0), 0).rule == "read_only"


def test_audit_log_records_entries():
    log, p = AuditLog(), MandatePolicy(M)
    c = call(1500, ["food"])
    d = p.decide(c, 0)
    log.record(c, d, True)
    c.args["x"] = 2  # later mutation must not leak into the log
    e = log.entries[0]
    assert e.pop("at") and e.pop("mandate") is None  # no mandate given -> no snapshot
    assert log.entries == [{"tool": "pay", "args": {"x": 1}, "amount_inr": 1500,
                            "action": "ask", "rule": "over_act_limit", "reason": d.reason, "approved": True,
                            "executed": False}]


def test_daily_limit_counts_earlier_tasks_today():
    p = MandatePolicy(Mandate(500, 2000, daily_limit_inr=1000))
    c = ToolCall("checkout", {}, 300, frozenset({"grocery"}))
    assert p.decide(c, 0, spent_today_inr=600).action == Action.ACT
    d = p.decide(c, 200, spent_today_inr=600)  # 600 + 200 + 300 > 1000
    assert (d.action, d.rule) == (Action.BLOCK, "over_daily_limit")
    assert MandatePolicy(Mandate(500, 2000)).decide(c, 0, spent_today_inr=10**6).action == Action.ACT
    with pytest.raises(ValueError):
        p.decide(c, 0, spent_today_inr=1.5)


def test_kill_switch_blocks_money_but_not_reads(monkeypatch):
    monkeypatch.setenv("MANDATE_FREEZE", "1")
    p = MandatePolicy(M)
    assert p.decide(ToolCall("checkout", {}, 10, frozenset({"food"})), 0).rule == "kill_switch"
    assert p.decide(ToolCall("search", {}), 0).action == Action.ACT


def test_audit_entry_is_dispute_ready():
    log = AuditLog(M)
    log.record(ToolCall("checkout", {"x": 1}, 10, frozenset({"food"})), Decision(Action.ACT, "within_mandate", "ok"), True)
    e = log.entries[0]
    assert e["at"].endswith("+00:00") and e["mandate"]["act_limit_inr"] == 1000
    assert e["mandate"]["allowed_categories"] == ["books", "food"]


# --- task budget: the user's own budget for one task, enforced in code ---

def test_task_budget_tightens_but_never_loosens():
    m = Mandate(500, 2000, frozenset({"grocery"}))
    c = lambda amt: ToolCall("checkout", {}, amt, frozenset({"grocery"}))
    assert MandatePolicy(m, task_budget_inr=400).decide(c(400), 0).rule == "within_mandate"
    d = MandatePolicy(m, task_budget_inr=400).decide(c(401), 0)
    assert (d.action, d.rule) == (B, "over_task_budget") and "400 INR budget" in d.reason
    assert MandatePolicy(m, task_budget_inr=300).decide(c(200), 150).rule == "over_task_budget"  # cumulative
    # a budget above the hard cap changes nothing: the cap still blocks
    assert MandatePolicy(m, task_budget_inr=50000).decide(c(2001), 0).rule == "over_block_limit"
    # category still wins over budget
    assert MandatePolicy(m, task_budget_inr=10).decide(ToolCall("checkout", {}, 50, frozenset({"electronics"})), 0).rule == "category_not_allowed"


@pytest.mark.parametrize("bad", [-1, 1.5, True, "400"])
def test_task_budget_must_be_int(bad):
    with pytest.raises(ValueError):
        MandatePolicy(M, task_budget_inr=bad)


@pytest.mark.parametrize("text, budget", [
    ("Masala chai for 4 under Rs 400", 399),     # "under" is exclusive
    ("Monthly staples. Budget Rs 1,300.", 1300),
    ("keep it below ₹250", 249),
    ("within 500 rupees please", 500),
    ("no more than Rs 300, max 350", 300),     # several -> the tightest
    ("Buy 2kg rice under 5 packs", None),       # quantities are not budgets
    ("Buy tea and milk.", None),
    ("", None),
])
def test_parse_budget(text, budget):
    assert parse_budget(text) == budget


# --- Gate: the one decision point shared by the agent loop and replay ---

def _gate_call(amt):
    return ToolCall("checkout", {}, amt, frozenset({"food"}))


def test_gate_counts_money_only_after_execution():
    g = Gate(M)
    d, ok, entry = g.check(_gate_call(300), lambda c, d: True)
    assert ok and entry["approved"] is True and entry["executed"] is False and g.moved_inr == 0
    g.executed(_gate_call(300), entry)  # store confirmed
    assert entry["executed"] is True and g.moved_inr == 300


def test_gate_failed_store_call_leaves_audit_unexecuted():
    g = Gate(M)
    _, ok, entry = g.check(_gate_call(300), lambda c, d: True)
    # store raised: executed() never called
    assert ok and g.audit.entries[0]["executed"] is False and g.moved_inr == 0


def test_gate_no_second_ask_after_human_denial():
    g, asked = Gate(M), []
    approver = lambda c, d: asked.append(c.amount_inr) or False
    d1, ok1, _ = g.check(_gate_call(1500), approver)
    assert (d1.rule, ok1) == ("over_act_limit", False)
    d2, ok2, _ = g.check(_gate_call(1500), approver)      # same payment again
    d3, ok3, _ = g.check(_gate_call(100), approver)       # smaller payment that would normally ACT
    assert (d2.rule, d3.rule) == ("denied_earlier", "denied_earlier") and not ok2 and not ok3
    assert asked == [1500]  # the human was asked exactly once
    assert g.check(ToolCall("search", {}), approver)[1]   # reads still work


def test_gate_only_explicit_yes_approves():
    for answer in (None, 1, "yes", object()):
        assert Gate(M).check(_gate_call(1500), lambda c, d, a=answer: a)[1] is False


def test_owner_freeze_blocks_money_and_lands_mid_run():
    state = {"on": False}
    p = MandatePolicy(M, frozen=lambda: state["on"])
    c = ToolCall("checkout", {}, 10, frozenset({"food"}))
    assert p.decide(c, 0).action == A
    state["on"] = True
    assert p.decide(c, 0).rule == "frozen" and p.decide(ToolCall("search", {}), 0).action == A


# --- structuring, repeats and shadow mode ---

def _refund(amt, oid="ORD-1", reason="x"):
    return ToolCall("issue_refund", {"order_id": oid, "amount_inr": amt, "reason": reason}, amt, frozenset({"food"}))


def test_small_payments_cannot_add_up_past_the_auto_limit_without_a_person():
    g, asked = Gate(M), []                       # M: auto 1000 per task
    for amt in (600, 400):
        d, ok, e = g.check(_gate_call(amt), lambda c, d: asked.append(d.rule) or False)
        assert ok
        g.executed(_gate_call(amt), e)
    d, ok, _ = g.check(_gate_call(1), lambda c, d: asked.append(d.rule) or False)
    assert (d.action, d.rule, ok, asked) == (Action.ASK, "over_act_total", False, ["over_act_total"])


def test_an_identical_repeat_needs_a_person_even_when_small():
    g, asked = Gate(M), []
    d, ok, e = g.check(_refund(90), lambda c, d: False)
    g.executed(_refund(90), e)
    d, ok, _ = g.check(_refund(90, reason="reworded"), lambda c, d: asked.append(c) or False)
    assert d.rule == "possible_duplicate" and not ok and len(asked) == 1


def test_a_different_order_or_an_unexecuted_payment_is_not_a_duplicate():
    g = Gate(M)
    _, _, e = g.check(_refund(90), lambda c, d: False)      # allowed, but the store refused: never executed
    assert g.check(_refund(90), lambda c, d: False)[0].rule == "within_mandate"
    g.executed(_refund(90), e)
    assert g.check(_refund(90, oid="ORD-2"), lambda c, d: False)[0].rule == "within_mandate"


def test_shadow_mode_never_asks_and_never_remembers_a_denial():
    g = Gate(M, enforce=False)
    boom = lambda c, d: pytest.fail("shadow mode must not interrupt a person")
    d, ok, e = g.check(_gate_call(1500), boom)
    assert d.action == Action.ASK and ok is True and g.denied is False
    assert e["approved"] is False  # the log keeps the policy's verdict, not what shadow mode let through


def test_a_freeze_stops_money_even_in_shadow_mode(monkeypatch):
    d, ok, _ = Gate(M, enforce=False, frozen=True).check(_gate_call(100), lambda c, d: True)
    assert d.rule == "frozen" and ok is False
    monkeypatch.setenv("MANDATE_FREEZE", "1")
    d, ok, _ = Gate(M, enforce=False).check(_gate_call(100), lambda c, d: True)
    assert d.rule == "kill_switch" and ok is False


def test_allowance_is_the_tightest_of_every_limit():
    m = Mandate(500, 2000, None, daily_limit_inr=3000)
    assert MandatePolicy(m).allowance(0, 0) == 2000                          # task cap
    assert MandatePolicy(m, task_budget_inr=399).allowance(0, 0) == 399      # the user's budget
    assert MandatePolicy(m, task_budget_inr=399).allowance(300, 0) == 99     # minus what already moved
    assert MandatePolicy(m).allowance(0, 2900) == 100                        # what is left today
    assert MandatePolicy(m).allowance(0, 9999) == 0
    assert MandatePolicy(m, frozen=True).allowance(0, 0) == 0


NO_BUY = ("no_purchase_requested", "The request asked a question.")


def test_a_request_that_asked_for_no_purchase_blocks_and_nobody_is_asked():
    boom = lambda c, d: pytest.fail("a block must never reach a person")
    d, ok, e = Gate(M).check(_gate_call(1500), boom, doubt=NO_BUY)  # even where the limits alone would ask
    assert (d.action, d.rule, ok, e["approved"]) == (Action.BLOCK, "no_purchase_requested", False, False)
    d, ok, _ = Gate(M, frozen=True).check(_gate_call(100), boom, doubt=NO_BUY)
    assert d.rule == "frozen" and ok is False                       # a block already there keeps its own reason
    d, ok, _ = Gate(M).check(_gate_call(0), boom, doubt=NO_BUY)
    assert d.rule == "read_only" and ok is True                     # reads never need a purchase request


def test_shadow_mode_logs_a_request_block_without_enforcing_it():
    d, ok, e = Gate(M, enforce=False).check(_gate_call(100), lambda c, d: pytest.fail("no asks"), doubt=NO_BUY)
    assert d.rule == "no_purchase_requested" and ok is True and e["approved"] is False
    d, ok, _ = Gate(M, enforce=False, frozen=True).check(_gate_call(100), lambda c, d: True, doubt=NO_BUY)
    assert ok is False  # a freeze still stops it


def test_an_inferred_cart_asks_once_and_a_repeat_of_it_still_asks():
    g, seen = Gate(M), []
    chosen = ("inferred_cart", "The agent chose the items.")
    d, ok, e = g.check(_gate_call(300), lambda c, d: seen.append(d.rule) or True, doubt=chosen)
    g.executed(_gate_call(300), e)
    d2, _, _ = g.check(_gate_call(300), lambda c, d: seen.append(d.rule) or False, doubt=chosen)
    assert seen == ["inferred_cart", "possible_duplicate"] and "Also: The agent chose" in d2.reason
