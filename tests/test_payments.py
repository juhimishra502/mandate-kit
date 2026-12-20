import hashlib
import hmac
import io
import json
import urllib.request

import pytest

from mandate import payments


@pytest.fixture
def keys(monkeypatch):
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_abc")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "s3cret")


def test_verify_accepts_real_signature_rejects_forged(keys):
    sig = hmac.new(b"s3cret", b"order_1|pay_1", hashlib.sha256).hexdigest()
    assert payments.verify("order_1", "pay_1", sig)
    assert not payments.verify("order_1", "pay_2", sig)
    assert not payments.verify("order_1", "pay_1", "deadbeef")


def test_live_key_refused(monkeypatch):
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_live_abc")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "s3cret")
    assert not payments.enabled()
    with pytest.raises(RuntimeError):
        payments.create_order(100, "r")


def test_disabled_without_secret(monkeypatch):
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_abc")
    monkeypatch.delenv("RAZORPAY_KEY_SECRET", raising=False)
    assert not payments.enabled()


def test_create_order_sends_paise(keys, monkeypatch):
    seen = {}

    def fake(req, timeout):
        seen["body"], seen["url"] = json.loads(req.data), req.full_url
        return io.BytesIO(b'{"id": "order_1"}')

    monkeypatch.setattr(urllib.request, "urlopen", fake)
    assert payments.create_order(650, "rcpt")["id"] == "order_1"
    assert seen["body"] == {"amount": 65000, "currency": "INR", "receipt": "rcpt"}
    assert seen["url"] == "https://api.razorpay.com/v1/orders"
    for bad in (6.5, True, 0, "5"):
        with pytest.raises(ValueError):
            payments.create_order(bad, "r")


def test_non_ascii_signature_is_false_not_a_crash(keys):
    assert payments.verify("o", "p", "sig\u00e9") is False
