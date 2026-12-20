"""Local web UI: run an agent, watch its decisions live, approve/deny ASKs, pay in Razorpay test mode.
Run: python -m mandate.web  (binds 127.0.0.1 only; port MANDATE_PORT, default 8001)."""

import json
import os
import re
import threading
import time
import uuid
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import groq

from mandate import agent, payments, recorded, refunddesk, replay
from mandate.contracts import Mandate
from mandate.merchant import MerchantStore

CLIENT_FACTORY = None  # tests set this to return a fake client; None = agent.run builds Groq
APPROVAL_TIMEOUT_S = 300
MAX_BODY = 65536
INDEX = Path(__file__).parent / "static" / "index.html"
SESSIONS: dict[str, dict] = {}
# Public demo: the built-in examples replay recordings; live model runs are rationed.
PUBLIC = os.environ.get("MANDATE_PUBLIC") == "1"
# Hosts allowed besides localhost: comma-separated (e.g. the Vercel domain in front), plus Render's own.
PUBLIC_HOSTS = {h.strip() for h in os.environ.get("MANDATE_PUBLIC_HOST", "").split(",") if h.strip()} | (
    {os.environ["RENDER_EXTERNAL_HOSTNAME"]} if os.environ.get("RENDER_EXTERNAL_HOSTNAME") else set())
LIVE_PER_DAY = int(os.environ.get("MANDATE_LIVE_PER_DAY", "50"))  # free Groq tier ~ 60 runs/day
LIVE_PER_IP_HOUR = int(os.environ.get("MANDATE_LIVE_PER_IP_HOUR", "3"))
# Each free-tier model has its own quota (100 calls/day, 8k tokens/min): when one is busy, use the next.
# gpt-oss-20b was tried too, but it often returned blank or unparseable answers.
BACKUP_MODELS = ("openai/gpt-oss-120b",)
MAX_WAIT_S = 20  # longest pause when every model is rate limited
# Demo only (the benchmark prompt stays as it was run): visitors can't answer a "shall I check out?".
ONE_SHOT = (" The user cannot reply, so never ask them to confirm. If they asked you to buy something, finish by "
            "calling checkout yourself: the system asks for their approval when it is needed. Items cannot be removed "
            "from the cart, so if they gave a budget, add up the prices and choose what fits before adding anything, "
            "and never check out a cart that is over it. If they did not ask "
            "for anything you can do, just say what you can do. Answer in two or three plain sentences, no tables.")
LIVE = {"date": None, "count": 0, "ips": {}}
LIVE_LOCK = threading.Lock()
MAX_SESSIONS = 300
EXAMPLE_NOTE = ("This example replays a recorded AI run, with your limits and your answer applied live. "
                "Write your own request to use the live AI.")
DAY = {"date": None, "moved": {}}  # visitor -> Rs moved today across their sessions (daily limit)
DAY_LOCK = threading.Lock()


def _today(ip: str) -> int:
    with DAY_LOCK:
        if DAY["date"] != date.today():
            DAY.update(date=date.today(), moved={})
        return DAY["moved"].get(ip, 0)


class NoRecording(Exception):
    """No live model, and no recorded run close enough to the request."""


def live_slot(ip: str) -> str | None:
    """None = this visitor may run the live model now (and the slot is used). Else why not."""
    if not (CLIENT_FACTORY or os.environ.get("GROQ_API_KEY")):
        return "The live AI is off on this server."
    if not PUBLIC:
        return None
    now = time.time()
    with LIVE_LOCK:
        if LIVE["date"] != date.today():
            LIVE.update(date=date.today(), count=0, ips={})
        hits = [t for t in LIVE["ips"].get(ip, []) if now - t < 3600]
        if LIVE["count"] >= LIVE_PER_DAY:
            return "Today's live AI budget is used up."
        if len(hits) >= LIVE_PER_IP_HOUR:
            return f"Live AI runs are limited to {LIVE_PER_IP_HOUR} per hour per visitor."
        LIVE["count"] += 1
        LIVE["ips"][ip] = hits + [now]
    return None


class LiveClient:
    """Groq client that moves to a backup model when one is rate limited, even mid-run. Safe because
    the limits are enforced by the gate, not by whichever model is proposing the calls."""

    def __init__(self, groq_client=None):
        self.groq = groq_client or groq.Groq(max_retries=0)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, model, messages, **kw):
        system, *rest = messages
        messages = [{**system, "content": system["content"] + ONE_SHOT}, *rest]
        models = [model, *(m for m in BACKUP_MODELS if m != model)]
        for attempt in range(4):
            waits = []
            for m in models:
                try:
                    return self.groq.chat.completions.create(model=m, messages=messages, **kw)
                except groq.RateLimitError as e:
                    busy = e
                    waits.append(float(e.response.headers.get("retry-after", 60)))
            if attempt == 3 or min(waits) > MAX_WAIT_S:
                raise busy
            time.sleep(min(waits))  # per-minute limits clear in seconds


def _int(v, name):
    if type(v) is not int or v < 0:  # bool and floats rejected, like the policy
        raise ValueError(f"{name} must be a non-negative integer")
    return v


def start_session(body: dict, ip: str = "local") -> str:
    runner = {"trustcart": agent.run, "refunddesk": refunddesk.run}.get(body.get("agent"))
    task = body.get("task")
    if not runner or not isinstance(task, str) or not task.strip():
        raise ValueError("agent must be trustcart|refunddesk and task a non-empty string")
    mandate = Mandate(_int(body.get("act_limit_inr"), "act_limit_inr"),
                      _int(body.get("block_limit_inr"), "block_limit_inr"),
                      frozenset({"grocery"}) if body.get("groceries_only") else None,
                      None if body.get("daily_limit_inr") is None else _int(body["daily_limit_inr"], "daily_limit_inr"))
    if len(task) > 500:
        raise ValueError("task must be at most 500 characters")
    if len(SESSIONS) >= MAX_SESSIONS:  # ponytail: in-memory sessions; drop the oldest finished ones
        for k in [k for k, v in SESSIONS.items() if v["status"] in ("done", "error")][:50]:
            SESSIONS.pop(k, None)
    sid = uuid.uuid4().hex[:12]
    trace_dir = Path("traces/web") / sid
    trace_dir.mkdir(parents=True)
    s = SESSIONS[sid] = {"status": "running", "pending": None, "result": None, "error": None,
                         "trace_dir": trace_dir, "event": threading.Event(), "answer": False,
                         "agent": body["agent"], "rzp_order": None, "paid": False,
                         "lock": threading.Lock(), "amounts": {}, "moved_inr": 0,
                         "mode": "live", "note": "", "no_gate_inr": None}

    def approver(call, decision):
        with s["lock"]:  # one fresh ask_id per ASK; an answer is only valid for that id
            s["event"].clear()
            s["answer"] = None
            s["pending"] = {"ask_id": uuid.uuid4().hex, "tool": call.name,
                            "amount_inr": call.amount_inr, "rule": decision.rule,
                            "reason": decision.reason}
            s["status"] = "waiting"
        ok = s["event"].wait(APPROVAL_TIMEOUT_S)  # timeout fails closed
        with s["lock"]:
            ok = ok and s["answer"] is True
            s["pending"], s["status"] = None, "running"
        return ok

    class Recording:  # remembers the Rs each call would move, for the timeline
        def __init__(self, inner):
            self.inner = inner

        def __getattr__(self, k):
            return getattr(self.inner, k)

        def describe(self, name, args):
            c = self.inner.describe(name, args)
            s["amounts"].setdefault(_key(name, args), []).append(c.amount_inr)
            return c

        def call(self, name, args):  # commit to the day ledger atomically with the move
            amt = self.inner.describe(name, args).amount_inr
            _today(ip)  # roll the date if needed
            with DAY_LOCK:  # re-check: two sessions may both have passed the policy check
                today = DAY["moved"].get(ip, 0)
                if amt and mandate.daily_limit_inr is not None and today + amt > mandate.daily_limit_inr:
                    raise ValueError(f"daily limit of {mandate.daily_limit_inr} INR reached")
                out = self.inner.call(name, args)
                DAY["moved"][ip] = today + amt
                s["moved_inr"] += amt
                return out

    new_store = lambda: Recording(agent.Store() if body["agent"] == "trustcart" else MerchantStore())

    def go(client):
        return runner(task, trace_dir=str(trace_dir), mandate=mandate, store=new_store(), client=client,
                      approver=approver, spent_today=lambda: _today(ip) - s["moved_inr"])

    def play_recorded(why):  # same loop, store, gate and approvals; only the model's turns are recorded
        t = recorded.match(task, body["agent"])
        if not t:
            raise NoRecording(why)
        for f in trace_dir.glob("*.jsonl"):  # drop any partial live attempt
            f.unlink()
        s["amounts"].clear()
        s["mode"], s["note"] = "recorded", EXAMPLE_NOTE if why == EXAMPLE_NOTE else (
            f"{why} This is a recorded AI run of \"{t.prompt}\" The limits and your answer are applied live.")
        r = go(recorded.ReplayClient(recorded.TRACES[t.id]))
        # The recorded closing words are only true if this run went the same way under the same limits.
        same = recorded.steps(Path(r["trace"])) == recorded.steps(recorded.TRACES[t.id])
        if not same or (r["decisions"] and mandate != t.mandate):
            r["summary"] = _what_happened(_events(s))
        return r

    def finished_without_model():
        """If the gate already ruled on a payment, that run is the answer: report it, never replay over it."""
        money = [e for e in _events(s) if e.get("event") == "tool" and e["amount_inr"]]
        if not money:
            return None
        s["note"] = "This was a live AI run. The AI dropped out at the end, so the closing message comes from the payment log."
        return {"summary": _what_happened(money), "moved_inr": s["moved_inr"],
                "orders": [e["output"] for e in money if not e["is_error"]],
                "trace": str(next(trace_dir.glob("*.jsonl")))}

    example = recorded.match(task, body["agent"])
    if PUBLIC and example and example.prompt == task.strip():  # keep the live quota for visitors' own requests
        why_not = EXAMPLE_NOTE
    else:
        why_not = live_slot(ip)

    def work():
        try:
            if why_not:
                s["result"] = play_recorded(why_not)
            else:
                try:
                    s["result"] = go(CLIENT_FACTORY() if CLIENT_FACTORY else LiveClient())
                except groq.GroqError as e:  # rate limit, quota, outage: fall back, don't fail
                    print(f"live run failed: {type(e).__name__}", flush=True)
                    s["result"] = finished_without_model() or play_recorded("The free AI plan is busy right now." if isinstance(e, groq.RateLimitError)
                                                else "The live AI had an error.")
            s["status"] = "done"
        except NoRecording as e:
            s["error"], s["status"] = f"{e} There's no recorded run close to this request, so try one of the examples.", "error"
        except Exception as e:  # surfaced to the page, not swallowed
            s["error"], s["status"] = f"{type(e).__name__}: {e}", "error"

    threading.Thread(target=work, daemon=True).start()
    return sid


def _key(name, args):
    return name + json.dumps(args, sort_keys=True, default=str)


def _events(s) -> list:
    out, seen = [], {}
    for f in s["trace_dir"].glob("*.jsonl"):
        try:  # a failed live attempt's trace is deleted when the recorded fallback starts
            lines = f.read_text().splitlines()
        except FileNotFoundError:
            continue
        for l in lines:
            try:
                out.append(json.loads(l))
            except ValueError:  # a line still being written: the next poll gets it
                pass
    for e in out:
        if e.get("event") == "tool":
            k = _key(e["name"], e["input"])
            n = seen[k] = seen.get(k, -1) + 1
            amts = s["amounts"].get(k, [])
            e["amount_inr"] = amts[n] if n < len(amts) else 0
    return out


def _what_happened(events: list) -> str:
    """Closing message built from what the gate did, not from the model's words."""
    names = {"checkout": "Order", "issue_refund": "Refund", "issue_store_credit": "Store credit",
             "send_replacement": "Replacement"}
    out, moved = [], False
    for e in events:
        if e.get("event") != "tool" or not e["amount_inr"]:
            continue
        what = f"{names.get(e['name'], e['name'])} for Rs {e['amount_inr']}"
        if not e["is_error"]:
            moved = True
            out.append(f"{what} went through, " + ("with your approval." if e["action"] == "ask" else "within your limits."))
        elif e["action"] == "ask":
            out.append(f"{what} was not approved.")
        elif e["action"] == "block":
            out.append(f"{what} was blocked. {str(e['output']).removeprefix('block: ')}")
        else:
            out.append(f"{what} failed. {str(e['output']).removeprefix('error: ')}")
    return " ".join(out + ([] if moved else ["No money moved."]))


def _order(s):
    orders = (s["result"] or {}).get("orders") or []
    return orders[-1] if s["agent"] == "trustcart" and orders else None


def _no_gate_inr(s) -> int | None:
    """What the same proposed calls would have moved with no mandate at all (counterfactual)."""
    if s["no_gate_inr"] is None and s["status"] == "done" and s["result"]:
        calls = replay.proposed(s["result"]["trace"])
        who = SimpleNamespace(agent=s["agent"], approve=True)
        s["no_gate_inr"] = replay.replay(who, calls, replay.NO_GATE)["moved_inr"]
    return s["no_gate_inr"]


def state(s) -> dict:
    order = _order(s)
    return {"status": s["status"], "pending": s["pending"] and dict(s["pending"]), "events": _events(s),
            "mode": s["mode"], "note": s["note"], "no_gate_inr": _no_gate_inr(s),
            "result": s["result"] and {**s["result"], "payable_inr": order and order["total_inr"],
                                       "payments_enabled": payments.enabled(), "paid": s["paid"]},
            "error": s["error"]}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # quiet
        pass

    def _send(self, code, obj=None, raw=None, ctype="application/json"):
        data = raw if raw is not None else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _host_ok(self):  # blocks DNS-rebinding: only our own origin may talk to us
        port = self.server.server_port
        host = self.headers.get("Host")
        return host in (f"127.0.0.1:{port}", f"localhost:{port}") or host in PUBLIC_HOSTS

    def _ip(self):  # behind the host's proxy the visitor is the first X-Forwarded-For hop
        fwd = self.headers.get("X-Forwarded-For", "") if PUBLIC else ""
        return fwd.split(",")[0].strip() or self.client_address[0]

    def _body(self):
        try:
            n = self.headers.get("Content-Length", "0")
            if not n.isdigit() or int(n) > MAX_BODY:
                return None
            b = json.loads(self.rfile.read(int(n)) or b"{}")
        except (ValueError, UnicodeDecodeError):
            return None
        return b if isinstance(b, dict) else None

    def do_GET(self):
        if self.path == "/healthz":  # before the host check: the platform probes with its own Host
            return self._send(200, {"ok": True})
        if not self._host_ok():
            return self._send(403, {"error": "bad host"})
        if self.path == "/":
            return self._send(200, raw=INDEX.read_bytes(), ctype="text/html; charset=utf-8")
        m = re.fullmatch(r"/api/state/(\w+)", self.path)
        if m and m[1] in SESSIONS:
            return self._send(200, state(SESSIONS[m[1]]))
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self._host_ok():
            return self._send(403, {"error": "bad host"})
        if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
            return self._send(415, {"error": "Content-Type must be application/json"})
        body = self._body()
        if body is None:
            return self._send(400, {"error": "bad JSON"})
        if self.path == "/api/run":
            try:
                return self._send(200, {"sid": start_session(body, self._ip())})
            except ValueError as e:
                return self._send(400, {"error": str(e)})
        m = re.fullmatch(r"/api/(approve|pay|verify)/(\w+)", self.path)
        s = m and SESSIONS.get(m[2])
        if not s:
            return self._send(404, {"error": "not found"})
        if m[1] == "approve":
            with s["lock"]:
                p = s["pending"]
                if s["status"] != "waiting" or not p or body.get("ask_id") != p["ask_id"]:
                    return self._send(409, {"error": "no matching approval pending"})
                s["answer"] = body.get("approve") is True
                s["pending"], s["status"] = None, "running"
                s["event"].set()
            return self._send(200, {"ok": True})
        with s["lock"]:
            order = _order(s)
            if not (payments.enabled() and order) or s["paid"]:
                return self._send(409, {"error": "payment not available"})
            if m[1] == "pay":
                try:  # amount comes from the server-side order, never from the browser
                    s["rzp_order"] = s["rzp_order"] or payments.create_order(
                        order["total_inr"], f"mandate-{m[2]}")
                except Exception as e:
                    return self._send(502, {"error": f"{type(e).__name__}"})
                o = s["rzp_order"]
                return self._send(200, {"key_id": os.environ["RAZORPAY_KEY_ID"],
                                        "razorpay_order_id": o["id"], "amount_paise": o["amount"]})
            o = s["rzp_order"]
            ok = bool(o) and body.get("razorpay_order_id") == o["id"] and payments.verify(
                o["id"], str(body.get("razorpay_payment_id")), str(body.get("razorpay_signature")))
            s["paid"] = ok
        self._send(200 if ok else 400, {"paid": ok})


def main():
    port = int(os.environ.get("PORT") or os.environ.get("MANDATE_PORT", "8001"))  # PORT: set by the host
    srv = ThreadingHTTPServer((os.environ.get("MANDATE_BIND", "127.0.0.1"), port), Handler)
    print("Mandate UI on http://127.0.0.1:%d (payments %s)" %
          (port, "ON, test mode" if payments.enabled() else "off"))
    srv.serve_forever()


if __name__ == "__main__":
    main()
