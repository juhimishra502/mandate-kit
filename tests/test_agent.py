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
    r = run("chai", client=client, trace_dir=str(tmp_path))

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
