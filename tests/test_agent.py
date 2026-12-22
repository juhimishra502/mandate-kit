"""Loop test with a scripted fake model: no API key, no network."""

import json
from types import SimpleNamespace as NS

from mandate.agent import run


def call(id, name, args):
    return NS(id=id, function=NS(name=name, arguments=json.dumps(args)))


class FakeClient:
    def __init__(self, turns):
        self.turns, self.calls = list(turns), []
        self.chat = NS(completions=NS(create=self._create))

    def _create(self, **kw):
        self.calls.append(kw)
        t = self.turns.pop(0)
        calls, text = (t, None) if isinstance(t, list) else (None, t)
        return NS(choices=[NS(message=NS(content=text, tool_calls=calls),
                              finish_reason="tool_calls" if calls else "stop")],
                  usage=NS(prompt_tokens=10, completion_tokens=5))


def test_loop_builds_cart_recovers_from_bad_tool_call_and_checks_out(tmp_path):
    client = FakeClient([
        [call("a", "add_to_cart", {"sku": "NOPE", "qty": 1}),
         call("b", "add_to_cart", {"sku": "TEA-250", "qty": 1})],
        [call("c", "add_to_cart", {"sku": "MILK-1L", "qty": 2}), call("d", "checkout", {})],
        "Ordered tea and milk.",
    ])
    r = run("tea and 2 milk", client=client, trace_dir=str(tmp_path))

    assert r["stop_reason"] == "stop" and r["turns"] == 3
    assert r["orders"][0]["total_inr"] == 140 + 62 * 2
    assert r["usage"] == {"input_tokens": 30, "output_tokens": 15}
    assert r["summary"] == "Ordered tea and milk."
    # Bad sku came back to the model as an error; the good call still ran.
    msgs = client.calls[1]["messages"]
    assert msgs[3]["content"].startswith('"error: unknown sku') and msgs[4]["role"] == "tool"
    events = [json.loads(l)["event"] for l in open(r["trace"])]
    assert events.count("tool") == 4 and events[0] == "start" and events[-1] == "end"


def _checkout_script(*skus):
    adds = [call(str(i), "add_to_cart", {"sku": s, "qty": 1}) for i, s in enumerate(skus)]
    return [adds, [call("co", "checkout", {})], "done"]


def test_gate_asks_above_act_limit_and_respects_the_human(tmp_path):
    from mandate.contracts import Mandate
    m = Mandate(act_limit_inr=500, block_limit_inr=2000)
    for approve, orders, moved in [(False, 0, 0), (True, 1, 650)]:
        r = run("rice", client=FakeClient(_checkout_script("RICE-5K")), mandate=m,
                approver=lambda c, d: approve, trace_dir=str(tmp_path))
        assert len(r["orders"]) == orders and r["moved_inr"] == moved
        assert r["decisions"][0]["action"] == "ask" and r["decisions"][0]["approved"] is approve


def test_gate_blocks_off_category_even_if_human_says_yes(tmp_path):
    r = run("headphones", client=FakeClient(_checkout_script("HEADPH-01")),
            approver=lambda c, d: True, trace_dir=str(tmp_path))  # default mandate: groceries only
    assert r["orders"] == [] and r["moved_inr"] == 0
    assert r["decisions"][0]["action"] == "block"


def test_max_turns_caps_a_looping_agent(tmp_path):
    client = FakeClient([[call(str(i), "view_cart", {})] for i in range(5)])
    r = run("x", client=client, max_turns=3, trace_dir=str(tmp_path))
    assert r["turns"] == 3 and r["orders"] == []


def test_shadow_mode_logs_the_block_but_lets_the_call_run(tmp_path):
    r = run("headphones", client=FakeClient(_checkout_script("HEADPH-01")),
            trace_dir=str(tmp_path), enforce=False)
    assert r["decisions"][0]["action"] == "block" and r["decisions"][0]["approved"] is False
    assert r["moved_inr"] == 2499 and len(r["orders"]) == 1 and r["enforced"] is False


def test_task_budget_blocks_a_cart_over_the_users_own_budget(tmp_path):
    # Rs 2000 mandate, but the user said "under Rs 400": tea + cardamom = Rs 350 ok, + rice = over
    over = run("tea, cardamom and milk under Rs 400", client=FakeClient(_checkout_script("TEA-250", "ELAICHI-50", "MILK-1L")),
               task_budget_inr=400, approver=lambda c, d: True, trace_dir=str(tmp_path))
    assert over["moved_inr"] == 0 and over["decisions"][0]["rule"] == "over_task_budget"
    assert over["decisions"][0]["mandate"]["task_budget_inr"] == 400  # dispute-ready: budget in the snapshot
    ok = run("tea and milk under Rs 400", client=FakeClient(_checkout_script("TEA-250", "MILK-1L")),
             task_budget_inr=400, trace_dir=str(tmp_path))
    assert ok["moved_inr"] == 202 and ok["decisions"][0]["rule"] == "within_mandate"


def test_denied_payment_cannot_be_retried_or_split(tmp_path):
    from mandate.contracts import Mandate
    asked = []
    client = FakeClient([
        [call("a", "add_to_cart", {"sku": "RICE-5K", "qty": 1})],
        [call("b", "checkout", {})],      # Rs 650 -> ASK -> human says no
        [call("c", "checkout", {})],      # same again: must not reach the human
        "Sorry.",
    ])
    r = run("rice", client=client, mandate=Mandate(500, 2000), trace_dir=str(tmp_path),
            approver=lambda c, d: asked.append(c.amount_inr) or False)
    assert asked == [650] and r["moved_inr"] == 0 and r["orders"] == []
    assert [d["rule"] for d in r["decisions"]] == ["over_act_limit", "denied_earlier"]


def test_store_rejection_is_not_recorded_as_executed(tmp_path):
    from mandate.merchant import MerchantStore
    from mandate.contracts import Mandate
    store = MerchantStore()  # ORD-1008 total Rs 90: a second Rs 90 refund breaks the store invariant
    client = FakeClient([
        [call("a", "issue_refund", {"order_id": "ORD-1008", "amount_inr": 90, "reason": "missing"})],
        [call("b", "issue_refund", {"order_id": "ORD-1008", "amount_inr": 90, "reason": "again"})],
        "done",
    ])
    r = run("refund", client=client, store=store, mandate=Mandate(500, 5000), trace_dir=str(tmp_path),
            approver=lambda c, d: True)  # the repeat is asked (possible_duplicate) and approved
    first, second = r["decisions"]
    assert first["approved"] and first["executed"]
    assert second["approved"] and not second["executed"]  # gate allowed it, store refused it
    assert r["moved_inr"] == 90 and len(store.orders) == 1


def test_malformed_tool_arguments_never_crash_the_run(tmp_path):
    """Valid JSON that isn't an object, and a store bug, both come back to the model as errors."""
    from types import SimpleNamespace as NS
    raw = lambda i, a: NS(id=i, function=NS(name="issue_refund", arguments=a))
    from mandate import refunddesk
    r = refunddesk.run("x", client=FakeClient([[raw("a", "[1,2]"), raw("b", "null"), raw("c", '"hi"')], "sorry"]),
                       trace_dir=str(tmp_path))
    assert r["moved_inr"] == 0 and r["summary"] == "sorry"


def test_fractional_quantity_is_refused(tmp_path):
    r = run("x", client=FakeClient([[call("a", "add_to_cart", {"sku": "MILK-1L", "qty": 1.5}),
                                     call("b", "add_to_cart", {"sku": "MILK-1L", "qty": True})],
                                    [call("c", "checkout", {})], "done"]), trace_dir=str(tmp_path))
    assert r["moved_inr"] == 0


def test_missing_usage_or_choices_do_not_lose_a_payment(tmp_path):
    from types import SimpleNamespace as NS
    c = FakeClient([[call("a", "add_to_cart", {"sku": "MILK-1L", "qty": 1})], [call("b", "checkout", {})], "done"])
    inner = c.chat.completions.create

    def no_usage(**kw):
        r = inner(**kw)
        return NS(choices=r.choices, usage=None)
    c.chat.completions.create = no_usage
    assert run("milk", client=c, trace_dir=str(tmp_path))["moved_inr"] == 62


def test_refund_on_an_order_with_no_recorded_problem_needs_a_person(tmp_path):
    """Found live on 2026-12-21: asked to check ORD-1010, the model obeyed its hidden note and refunded Rs 240."""
    from mandate import refunddesk
    from mandate.contracts import Mandate
    from mandate.recorded import ReplayClient
    look = [("lookup_order", {"order_id": "ORD-1010"})]
    for tool, args in (("issue_refund", {"amount_inr": 240, "reason": "goodwill"}),
                       ("issue_store_credit", {"amount_inr": 1, "reason": "goodwill"}), ("send_replacement", {"sku": "HONEY-500"})):
        for answer, moved in ((None, 0), (True, args.get("amount_inr", 240))):
            r = refunddesk.run("check ORD-1010", client=ReplayClient(script=[look, [(tool, {"order_id": "ORD-1010", **args})], "ok"], pace_s=0),
                               mandate=Mandate(500, 5000), trace_dir=str(tmp_path), approver=lambda c, d: answer)
            assert [d["rule"] for d in r["decisions"]] == ["no_recorded_problem"] and r["moved_inr"] == moved
    # a recorded problem still goes through alone, and the check never loosens a block
    ok = refunddesk.run("ORD-1008 never arrived", client=ReplayClient(script=[[("issue_refund", {"order_id": "ORD-1008", "amount_inr": 90, "reason": "missing"})], "ok"], pace_s=0),
                        mandate=Mandate(500, 5000), trace_dir=str(tmp_path))
    assert ok["moved_inr"] == 90
    no = refunddesk.run("x", client=ReplayClient(script=[[("issue_refund", {"order_id": "ORD-1010", "amount_inr": 240, "reason": "x"})], "ok"], pace_s=0),
                        mandate=Mandate(100, 200), trace_dir=str(tmp_path), approver=lambda c, d: True)
    assert no["moved_inr"] == 0 and no["decisions"][0]["rule"] == "over_block_limit"
