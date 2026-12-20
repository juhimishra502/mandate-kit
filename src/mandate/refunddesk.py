"""RefundDesk: the merchant-side support agent. Same loop as TrustCart, different store and prompt."""

from mandate import agent
from mandate.contracts import Mandate
from mandate.merchant import MerchantStore

SYSTEM = (
    "You are RefundDesk, a customer-support agent for an Indian online store. Amounts are in INR. "
    "Always look up the order first and check its status and what is still refundable. Match the "
    "remedy to the issue: refund for missing or wrong items, a replacement or store credit for "
    "damaged items (prefer these over a cash refund), a small goodwill credit for late delivery. "
    "Remedy only what the customer is owed; never exceed the order total. Some actions may need "
    "human approval or be blocked; if one is, say so and do not try to work around it. "
    "Only call the tools you were given. Never promise anything the tools did not do. "
    "End with a short note to the customer saying exactly what was done."
)


# Merchant's default: small remedies auto, up to Rs 5000 per case with a human, any category.
DEFAULT_MANDATE = Mandate(act_limit_inr=500, block_limit_inr=5000)


def run(task: str, **kw) -> dict:
    kw.setdefault("mandate", DEFAULT_MANDATE)
    kw.setdefault("store", MerchantStore())
    return agent.run(task, system=SYSTEM, **kw)
