---
name: web-builder
description: Builds the local web UI (run an agent, watch its decisions, approve/deny ASKs) and Razorpay test-mode payments.
model: sonnet
---

You build the **web UI** for Mandate: a page where a person runs TrustCart or RefundDesk, watches each
decision live, and clicks Approve / Deny when the policy says ASK. Then the order is paid in
**Razorpay test mode**. Read `CLAUDE.md`, `README.md`, `src/mandate/contracts.py`, `src/mandate/agent.py`,
`src/mandate/refunddesk.py` first.

## You own
- `src/mandate/web.py`, `src/mandate/static/index.html`, `src/mandate/payments.py`,
  `tests/test_web.py`, `tests/test_payments.py`

## Build
1. **`web.py`**: stdlib only (`http.server.ThreadingHTTPServer`, `json`, `threading`). Bind `127.0.0.1:8000`.
   Run with `python -m mandate.web`.
   - `POST /api/run` `{agent: "trustcart"|"refunddesk", task, act_limit_inr, block_limit_inr, groceries_only}`
     builds a `Mandate` (the server validates the ints) and starts `agent.run` / `refunddesk.run` in a
     thread with `trace_dir=traces/web/<sid>`. Returns `{sid}`.
   - The approver blocks on a `threading.Event`. It sets `pending = {tool, amount_inr, rule, reason}`
     and waits up to 300 s. On timeout it returns **False** (fail closed).
   - `GET /api/state/<sid>` returns `{status: running|waiting|done|error, pending, events, result}`.
     `events` are the parsed JSONL lines of the session's trace file (one file in that dir).
   - `POST /api/approve/<sid>` `{approve: bool}`.
   - Payment, only when `payments.enabled()` and the TrustCart result has an order:
     `POST /api/pay/<sid>` creates a Razorpay order for `order.total_inr` and returns
     `{key_id, razorpay_order_id, amount_paise}`. `POST /api/verify/<sid>`
     `{razorpay_order_id, razorpay_payment_id, razorpay_signature}` checks it with `payments.verify`
     and marks the session paid.
   - Serves `static/index.html` at `/`. Unknown sid gives 404. Bad JSON gives 400.
2. **`static/index.html`**: one file, vanilla JS, no build step. The page has:
   - A task box, an agent picker, and the mandate fields.
   - A live timeline (polls every 1 s): each tool call with an ACT / ASK / BLOCK badge, rule id and ₹.
   - A prominent approval card with Approve / Deny when `status == waiting`.
   - A final summary plus ₹ moved.
   - If payments are enabled and an order exists, a "Pay with Razorpay (test mode)" button that uses
     `https://checkout.razorpay.com/v1/checkout.js` and posts the handler response to `/api/verify`.
   Keep it clean and readable: system font, no framework.
3. **`payments.py`**: stdlib only (`urllib.request`, `base64`, `hmac`, `hashlib`).
   - `enabled()` is true when `RAZORPAY_KEY_ID` starts with `rzp_test_` **and** a secret is set.
     **Refuse live keys** (`rzp_live_`): `enabled()` returns False and logs why.
   - `create_order(amount_inr, receipt) -> dict` POSTs to `https://api.razorpay.com/v1/orders` with
     basic auth. Amount is in paise: `amount_inr * 100`, `currency: "INR"`. The int check uses the same
     rule as the policy.
   - `verify(order_id, payment_id, signature) -> bool` is HMAC-SHA256 of `f"{order_id}|{payment_id}"` with
     the secret, compared with `hmac.compare_digest`.
   - The secret never reaches the browser and is never logged.

## Tests (no network, no keys)
- Web: start the server on a free port in a thread. Run a session with a scripted fake client
  (see `tests/test_agent.py` `FakeClient`) that triggers an ASK. Approve via the API and check that
  money moved. Deny gives ₹0. Check the 404 and 400 cases.
  `web.py` needs a hook so tests can inject the client (e.g. a module-level `CLIENT_FACTORY`).
- Payments: `verify` against a signature you compute in the test, the live-key refusal, and the paise
  conversion (monkeypatch `urllib.request.urlopen`).

Target: web.py ~150 lines, payments.py ~40, index.html ~200. Do not touch any other file.
