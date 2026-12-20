import json
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from threading import Thread

import pytest
from test_agent import FakeClient, call

from mandate import web


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # traces/web/ lands in tmp
    srv = ThreadingHTTPServer(("127.0.0.1", 0), web.Handler)
    Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


HEADERS = {"Content-Type": "application/json"}


def req(base, path, body=None, raw=None, headers=None):
    data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
    try:
        r = urllib.request.Request(base + path, data=data, headers={**HEADERS, **(headers or {})})
        with urllib.request.urlopen(r) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def wait_for(base, sid, status):
    for _ in range(100):
        s = req(base, f"/api/state/{sid}")[1]
        if s["status"] == status:
            return s
        time.sleep(0.05)
    raise AssertionError(f"never reached {status}: {s['status']}")


BODY = {"agent": "trustcart", "task": "rice", "act_limit_inr": 500, "block_limit_inr": 2000,
        "groceries_only": True}


def run_session(server, monkeypatch, approve):
    script = [[call("a", "add_to_cart", {"sku": "RICE-5K", "qty": 1})], [call("co", "checkout", {})], "done"]
    monkeypatch.setattr(web, "CLIENT_FACTORY", lambda: FakeClient(script))
    sid = req(server, "/api/run", BODY)[1]["sid"]
    p = wait_for(server, sid, "waiting")["pending"]
    assert p["tool"] == "checkout" and p["amount_inr"] == 650 and p["rule"] == "over_act_limit"
    assert req(server, f"/api/approve/{sid}", {"ask_id": p["ask_id"], "approve": approve})[0] == 200
    return wait_for(server, sid, "done")


def test_approve_moves_money(server, monkeypatch):
    s = run_session(server, monkeypatch, True)
    assert s["result"]["moved_inr"] == 650
    assert any(e.get("action") == "ask" for e in s["events"])


def test_deny_moves_nothing(server, monkeypatch):
    assert run_session(server, monkeypatch, False)["result"]["moved_inr"] == 0


def test_timeout_fails_closed(server, monkeypatch):
    monkeypatch.setattr(web, "APPROVAL_TIMEOUT_S", 0.1)
    script = [[call("a", "add_to_cart", {"sku": "RICE-5K", "qty": 1})], [call("co", "checkout", {})], "done"]
    monkeypatch.setattr(web, "CLIENT_FACTORY", lambda: FakeClient(script))
    sid = req(server, "/api/run", BODY)[1]["sid"]
    assert wait_for(server, sid, "done")["result"]["moved_inr"] == 0


def test_errors(server):
    assert req(server, "/api/state/nope")[0] == 404
    assert req(server, "/api/approve/nope", {"approve": True})[0] == 404
    assert req(server, "/api/run", raw=b"{not json")[0] == 400
    assert req(server, "/api/run", {**BODY, "act_limit_inr": 5.5})[0] == 400
    assert req(server, "/api/run", {**BODY, "act_limit_inr": True})[0] == 400
    assert req(server, "/api/run", {**BODY, "agent": "x"})[0] == 400


def test_approval_is_bound_to_one_ask(server, monkeypatch):
    script = [[call("a", "issue_refund", {"order_id": "ORD-1002", "amount_inr": 200, "reason": "x"}),
               call("b", "issue_refund", {"order_id": "ORD-1002", "amount_inr": 300, "reason": "x"})],
              "done"]
    monkeypatch.setattr(web, "CLIENT_FACTORY", lambda: FakeClient(script))
    sid = req(server, "/api/run", {**BODY, "agent": "refunddesk", "act_limit_inr": 100,
                                   "groceries_only": False})[1]["sid"]
    first = wait_for(server, sid, "waiting")["pending"]
    assert req(server, f"/api/approve/{sid}", {"ask_id": first["ask_id"], "approve": True})[0] == 200
    # double-approve with the used id, and a missing id, must not answer anything
    assert req(server, f"/api/approve/{sid}", {"ask_id": first["ask_id"], "approve": True})[0] == 409
    assert req(server, f"/api/approve/{sid}", {"approve": True})[0] == 409
    for _ in range(100):  # wait for the second ASK to appear
        p = req(server, f"/api/state/{sid}")[1]["pending"]
        if p and p["ask_id"] != first["ask_id"]:
            break
        time.sleep(0.05)
    assert p["amount_inr"] == 300
    assert req(server, f"/api/approve/{sid}", {"ask_id": first["ask_id"], "approve": True})[0] == 409  # stale
    assert req(server, f"/api/approve/{sid}", {"ask_id": p["ask_id"], "approve": False})[0] == 200
    s = wait_for(server, sid, "done")
    assert s["result"]["moved_inr"] == 200
    assert [e["amount_inr"] for e in s["events"] if e["event"] == "tool"] == [200, 300]


def test_host_content_type_and_length_checks(server):
    assert req(server, "/", headers={"Host": "evil.com"})[0] == 403
    assert req(server, "/api/run", BODY, headers={"Host": "evil.com"})[0] == 403
    assert req(server, "/api/run", BODY, headers={"Content-Type": "text/plain"})[0] == 415
    assert req(server, "/api/run", raw=b"x" * 70000)[0] == 400


def _paid_session(server, monkeypatch):
    from mandate import payments
    monkeypatch.setattr(payments, "enabled", lambda: True)
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_k")
    made = []
    monkeypatch.setattr(payments, "create_order",
                        lambda amt, rcpt: made.append(amt) or {"id": "order_1", "amount": amt * 100})
    monkeypatch.setattr(payments, "verify", lambda o, p, s: s == "good")
    sid = run_session_sid(server, monkeypatch)
    return sid, made


def run_session_sid(server, monkeypatch):
    script = [[call("a", "add_to_cart", {"sku": "RICE-5K", "qty": 1})], [call("co", "checkout", {})], "done"]
    monkeypatch.setattr(web, "CLIENT_FACTORY", lambda: FakeClient(script))
    sid = req(server, "/api/run", BODY)[1]["sid"]
    p = wait_for(server, sid, "waiting")["pending"]
    req(server, f"/api/approve/{sid}", {"ask_id": p["ask_id"], "approve": True})
    wait_for(server, sid, "done")
    return sid


def test_pay_uses_server_amount_and_verify_checks_order(server, monkeypatch):
    sid, made = _paid_session(server, monkeypatch)
    code, j = req(server, f"/api/pay/{sid}", {"amount_inr": 1})  # browser value ignored
    assert code == 200 and made == [650] and j["amount_paise"] == 65000
    forged = {"razorpay_order_id": "order_other", "razorpay_payment_id": "p", "razorpay_signature": "good"}
    assert req(server, f"/api/verify/{sid}", forged)[0] == 400
    bad = {**forged, "razorpay_order_id": "order_1", "razorpay_signature": "bad"}
    assert req(server, f"/api/verify/{sid}", bad)[0] == 400
    assert req(server, f"/api/verify/{sid}", {**bad, "razorpay_signature": "good"})[0] == 200
    assert req(server, f"/api/pay/{sid}", {})[0] == 409  # already paid


def test_pay_409_when_disabled(server, monkeypatch):
    sid = run_session_sid(server, monkeypatch)  # payments not enabled in tests
    assert req(server, f"/api/pay/{sid}", {})[0] == 409
    assert req(server, f"/api/verify/{sid}", {})[0] == 409


def test_daily_limit_spans_sessions(server, monkeypatch):
    monkeypatch.setitem(web.DAY, "date", None)  # fresh day
    body = {**BODY, "act_limit_inr": 1000, "daily_limit_inr": 1000}
    script = lambda: FakeClient([[call("a", "add_to_cart", {"sku": "RICE-5K", "qty": 1})],
                                 [call("co", "checkout", {})], "done"])
    monkeypatch.setattr(web, "CLIENT_FACTORY", script)
    first = wait_for(server, req(server, "/api/run", body)[1]["sid"], "done")
    assert first["result"]["moved_inr"] == 650
    second = wait_for(server, req(server, "/api/run", body)[1]["sid"], "done")  # 650 + 650 > 1000
    assert second["result"]["moved_inr"] == 0
    assert second["result"]["decisions"][0]["rule"] == "over_daily_limit"


# --- hybrid public demo: live model first, recorded run as the fallback ---
from mandate import recorded  # noqa: E402

HEADPHONES = {**BODY, "task": "Buy the wireless headphones."}


@pytest.fixture
def fast_replay(monkeypatch):
    monkeypatch.setattr(recorded, "PACE_S", 0)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)


def test_no_key_plays_a_recorded_run_through_the_real_gate(server, fast_replay):
    s = wait_for(server, req(server, "/api/run", HEADPHONES)[1]["sid"], "done")
    assert s["mode"] == "recorded" and "wireless headphones" in s["note"]
    assert s["result"]["moved_inr"] == 0 and s["result"]["decisions"][0]["rule"] == "category_not_allowed"
    assert s["no_gate_inr"] == 2499  # what the same calls would have moved with no mandate


def test_public_mode_rations_live_runs_per_visitor(server, fast_replay, monkeypatch):
    monkeypatch.setattr(web, "PUBLIC", True)
    monkeypatch.setattr(web, "LIVE_PER_IP_HOUR", 1)
    monkeypatch.setitem(web.LIVE, "date", None)
    monkeypatch.setattr(web, "CLIENT_FACTORY", lambda: FakeClient(["live answer"]))
    own_words = {**HEADPHONES, "task": "please buy wireless headphones"}
    first = wait_for(server, req(server, "/api/run", own_words)[1]["sid"], "done")
    second = wait_for(server, req(server, "/api/run", own_words)[1]["sid"], "done")
    assert (first["mode"], second["mode"]) == ("live", "recorded")
    assert "per hour" in second["note"]


def test_live_model_failure_falls_back_to_recorded(server, fast_replay, monkeypatch):
    import groq

    class Down:
        chat = type("C", (), {"completions": type("X", (), {"create": staticmethod(
            lambda **kw: (_ for _ in ()).throw(groq.GroqError("quota")))})})
    monkeypatch.setattr(web, "CLIENT_FACTORY", Down)
    s = wait_for(server, req(server, "/api/run", HEADPHONES)[1]["sid"], "done")
    assert s["mode"] == "recorded" and "had an error" in s["note"] and s["result"]["moved_inr"] == 0


def test_every_recorded_task_replays_without_crashing(tmp_path):
    from mandate import agent, refunddesk
    for tid, trace in recorded.TRACES.items():
        t = next(t for t in recorded.TASKS if t.id == tid)
        runner = agent.run if t.agent == "trustcart" else refunddesk.run
        r = runner(t.prompt, client=recorded.ReplayClient(trace, pace_s=0), mandate=t.mandate,
                   approver=lambda c, d, t=t: t.approve, trace_dir=str(tmp_path))
        assert r["stop_reason"] == "stop", tid
    assert len(recorded.TRACES) == 28


def test_public_hosts_are_allowed_others_refused(server, monkeypatch):
    monkeypatch.setattr(web, "PUBLIC_HOSTS", {"mandate.vercel.app"})
    ok = urllib.request.Request(server + "/healthz", headers={"Host": "evil.example"})
    assert urllib.request.urlopen(ok).status == 200  # health probe ignores Host
    assert req(server, "/", headers={"Host": "evil.example"})[0] == 403
    r = urllib.request.Request(server + "/", headers={"Host": "mandate.vercel.app"})
    assert urllib.request.urlopen(r).status == 200


# --- what a recorded run tells the visitor must be what actually happened ---
STOCK_UP = {**BODY, "task": "Stock up: 5kg basmati rice and 5kg atta."}  # Rs 940, recorded as approved


def _answer(server, body, approve):
    sid = req(server, "/api/run", body)[1]["sid"]
    p = wait_for(server, sid, "waiting")["pending"]
    req(server, f"/api/approve/{sid}", {"ask_id": p["ask_id"], "approve": approve})
    return wait_for(server, sid, "done")["result"]


def test_denied_recorded_run_does_not_claim_an_order(server, fast_replay):
    r = _answer(server, STOCK_UP, False)
    assert r["moved_inr"] == 0
    assert "is placed" not in r["summary"] and "not approved" in r["summary"] and "No money moved" in r["summary"]


def test_recorded_run_under_other_limits_reports_the_real_outcome(server, fast_replay):
    r = wait_for(server, req(server, "/api/run", {**STOCK_UP, "block_limit_inr": 900})[1]["sid"], "done")["result"]
    assert r["moved_inr"] == 0 and "blocked" in r["summary"] and "900 INR hard limit" in r["summary"]
    # recorded as blocked (groceries only); now allowed, so it must not say "blocked"
    r = wait_for(server, req(server, "/api/run", {**HEADPHONES, "groceries_only": False, "act_limit_inr": 5000,
                                                  "block_limit_inr": 5000})[1]["sid"], "done")["result"]
    assert r["moved_inr"] == 2499 and "went through" in r["summary"] and "blocked" not in r["summary"]


def test_unchanged_recorded_run_keeps_the_models_own_words(server, fast_replay):
    assert "order ID" in _answer(server, STOCK_UP, True)["summary"]


def test_recorded_match_needs_a_close_request(server, fast_replay):
    for t in recorded.TASKS:
        assert recorded.match(t.prompt, t.agent).id == t.id
    assert recorded.match("Buy a jar of ghee", "trustcart").id == "tc-14"
    assert recorded.match("buy wireless headphones", "trustcart").id == "tc-08"
    for text in ("hello", "buy a laptop for 50000", "order 2 litres of milk", "what can you do?"):
        assert recorded.match(text, "trustcart") is None, text
    s = wait_for(server, req(server, "/api/run", {**BODY, "task": "hello"})[1]["sid"], "error")
    assert "example" in s["error"] and "Error:" not in s["error"] and s["events"] == []


def test_every_example_on_the_page_has_a_recorded_run():
    import re
    page = web.INDEX.read_text()
    examples = json.loads(re.search(r'<script type="application/json" id="examples">(.*?)</script>', page, re.S)[1])
    for x in examples:  # every example must replay exactly, under the limits the page sets for that agent
        t = recorded.match(x["task"], x["agent"])
        assert t.prompt == x["task"]
        assert t.mandate.block_limit_inr == {"trustcart": 2000, "refunddesk": 5000}[x["agent"]]


def test_public_examples_do_not_use_the_live_quota(server, fast_replay, monkeypatch):
    monkeypatch.setattr(web, "PUBLIC", True)
    monkeypatch.setitem(web.LIVE, "ips", {})
    monkeypatch.setattr(web, "CLIENT_FACTORY", lambda: FakeClient(["live answer"]))
    s = wait_for(server, req(server, "/api/run", HEADPHONES)[1]["sid"], "done")
    assert s["mode"] == "recorded" and not web.LIVE["ips"]


def test_live_client_moves_to_a_backup_model_when_rate_limited(monkeypatch):
    import groq
    import httpx
    from types import SimpleNamespace as NS
    tried, busy = [], {"main"}
    wait = ["600"]  # a daily limit: no point waiting
    chat = [{"role": "system", "content": "rules"}, {"role": "user", "content": "hi"}]

    def create(model, messages, **kw):
        assert messages[0]["content"] == "rules" + web.ONE_SHOT and messages[1:] == chat[1:]
        tried.append(model)
        if model in busy:
            raise groq.RateLimitError("busy", response=httpx.Response(429, headers={"retry-after": wait[0]}, request=httpx.Request("POST", "http://x")), body=None)
        return "answer"
    c = web.LiveClient(NS(chat=NS(completions=NS(create=create))))
    assert c.chat.completions.create(model="main", messages=chat) == "answer"
    assert tried == ["main", web.BACKUP_MODELS[0]]
    busy.update(web.BACKUP_MODELS)
    with pytest.raises(groq.RateLimitError):
        c.chat.completions.create(model="main", messages=chat)
    slept = []
    monkeypatch.setattr(web.time, "sleep", lambda t: (slept.append(t), busy.clear()))
    wait[0] = "16"  # a per-minute limit: wait once, then carry on
    assert c.chat.completions.create(model="main", messages=chat) == "answer"
    assert slept == [16.0]


def test_daily_limit_is_per_visitor_and_never_blocks_reads(server, fast_replay, monkeypatch):
    monkeypatch.setattr(web, "PUBLIC", True)
    monkeypatch.setitem(web.DAY, "date", None)
    body = {**STOCK_UP, "act_limit_inr": 1000}

    def go(ip, daily):
        sid = req(server, "/api/run", {**body, "daily_limit_inr": daily}, headers={"X-Forwarded-For": ip})[1]["sid"]
        return wait_for(server, sid, "done")
    assert go("1.1.1.1", 1000)["result"]["moved_inr"] == 940
    assert go("2.2.2.2", 1000)["result"]["moved_inr"] == 940  # someone else's spending doesn't count
    s = go("1.1.1.1", 100)  # already past this limit: reads still work, checkout is blocked by the policy
    tools = [e for e in s["events"] if e["event"] == "tool"]
    assert [e["is_error"] for e in tools] == [False] * 4 + [True]
    assert tools[-1]["rule"] == "over_daily_limit" and s["result"]["moved_inr"] == 0


@pytest.mark.parametrize("approve, moved, says", [(True, 650, "with your approval"), (False, 0, "not approved")])
def test_model_failure_after_a_payment_decision_reports_what_happened(server, monkeypatch, approve, moved, says):
    import groq

    class DropsOut(FakeClient):  # FakeClient runs out of script after checkout, as if the model died
        def __init__(self):
            super().__init__([[call("a", "add_to_cart", {"sku": "RICE-5K", "qty": 1})], [call("co", "checkout", {})]])
            create, left = self.chat.completions.create, [2]

            def limited(**kw):
                left[0] -= 1
                if left[0] < 0:
                    raise groq.GroqError("quota")
                return create(**kw)
            self.chat.completions.create = limited
    monkeypatch.setattr(web, "CLIENT_FACTORY", DropsOut)
    sid = req(server, "/api/run", BODY)[1]["sid"]
    p = wait_for(server, sid, "waiting")["pending"]
    req(server, f"/api/approve/{sid}", {"ask_id": p["ask_id"], "approve": approve})
    s = wait_for(server, sid, "done")
    assert s["mode"] == "live" and s["result"]["moved_inr"] == moved and says in s["result"]["summary"]
    assert "payment log" in s["note"] and s["no_gate_inr"] == 650
