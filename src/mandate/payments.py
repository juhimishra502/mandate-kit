"""Razorpay test-mode payments. Stdlib only. Live keys are refused; the secret never leaves the server."""

import base64
import hashlib
import hmac
import json
import logging
import os
import urllib.request

log = logging.getLogger("mandate.payments")
_warned = False


def enabled() -> bool:
    key, secret = os.environ.get("RAZORPAY_KEY_ID", ""), os.environ.get("RAZORPAY_KEY_SECRET", "")
    global _warned
    if key.startswith("rzp_live_"):
        if not _warned:
            _warned = True
            log.warning("RAZORPAY_KEY_ID is a live key; refusing. Test keys (rzp_test_) only.")
        return False
    return key.startswith("rzp_test_") and bool(secret)


def create_order(amount_inr: int, receipt: str) -> dict:
    if not enabled():
        raise RuntimeError("payments disabled")
    if type(amount_inr) is not int or amount_inr <= 0:  # same exact-int rule as the policy
        raise ValueError(f"amount_inr must be a positive int, got {amount_inr!r}")
    auth = base64.b64encode(
        f"{os.environ['RAZORPAY_KEY_ID']}:{os.environ['RAZORPAY_KEY_SECRET']}".encode()).decode()
    body = json.dumps({"amount": amount_inr * 100, "currency": "INR", "receipt": receipt}).encode()
    req = urllib.request.Request("https://api.razorpay.com/v1/orders", data=body, headers={
        "Authorization": f"Basic {auth}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def verify(order_id: str, payment_id: str, signature: str) -> bool:
    if not enabled():
        return False
    mac = hmac.new(os.environ["RAZORPAY_KEY_SECRET"].encode(),
                   f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()
    try:
        return hmac.compare_digest(mac.encode(), str(signature).encode("ascii"))
    except UnicodeEncodeError:
        return False
