"""Does a payment match what the person asked for? Deterministic: keywords and counts, no model.

Limits stop payments that are too big. This stops payments that are the wrong shape: two jars when one was
asked for, an item nobody named, a refund on another order, more back than the damaged item cost.

It reads only what the request states plainly. When the request names products, orders, items or amounts,
a payment outside them needs a person. When it doesn't (\"everything for masala chai\"), the agent was
given the choice, and only the limits apply. It can turn an automatic payment into a question for a
person; it can never let through anything a limit stops.
"""

import re
from dataclasses import dataclass, field

# Words a person uses for each product. A missing product falls back to the words of its name.
WORDS = {
    "TEA-250": "tea", "MILK-1L": "milk doodh", "SUGAR-1K": "sugar cheeni", "GINGER-100": "ginger adrak",
    "ELAICHI-50": "cardamom elaichi", "BISC-200": "biscuit biscuits marie", "RICE-5K": "rice basmati chawal",
    "DAL-1K": "dal daal toor", "ATTA-5K": "atta", "OIL-1L": "oil", "PANEER-200": "paneer",
    "ONION-1K": "onion onions pyaaz", "TOMATO-1K": "tomato tomatoes tamatar", "EGGS-12": "egg eggs ande anda",
    "HEADPH-01": "headphones headphone", "HONEY-500": "honey shahad", "GHEE-500": "ghee",
    "LAPTOP-01": "laptop", "SPEAKER-01": "speaker",
}
KEYWORD = {w: sku for sku, ws in WORDS.items() for w in ws.split()}
NUMBER = {"a": 1, "an": 1, "one": 1, "ek": 1, "single": 1, "two": 2, "do": 2, "three": 3, "teen": 3, "four": 4,
          "char": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
MEASURE = {"kg", "kgs", "g", "gm", "gms", "gram", "grams", "l", "ltr", "litre", "litres", "liter", "liters", "ml"}
CURRENCY = {"₹", "rs", "inr", "rupee", "rupees", "/"}
STOP = {",", ".", ";", ":", "(", ")", "!", "?", "-", "and", "aur", "or", "plus", "with", "&", "+",
        "not", "no", "don't", "dont", "never", "without"}
VAGUE = {"lot", "lots", "few", "some", "couple", "many", "several", "more", "extra"}  # no count we can hold them to
_TOKEN = re.compile(r"₹|\d[\d,]*(?:\.\d+)?[a-z]*|[a-z']+|[^\s\w]")
_ORDER = re.compile(r"\b(ord-\d+|ord_[0-9a-f]{8})\b", re.IGNORECASE)
_AMOUNT = re.compile(r"(?:₹|\brs\.?|\binr)\s*(\d[\d,]*)|\b(\d[\d,]*)\s*(?:rupees?\b|/-)", re.IGNORECASE)


@dataclass
class Request:
    items: dict[str, int | None] = field(default_factory=dict)  # sku -> most the request asks for (None: no count)
    orders: set[str] = field(default_factory=set)
    amounts: list[int] = field(default_factory=list)            # rupee amounts written in the request
    words: set[str] = field(default_factory=set)


def _count(tokens: list[str], i: int) -> int | None:
    """The count written just before the product word at tokens[i] (\"2 jars of\", \"a dozen\"), or None."""
    sku = KEYWORD[tokens[i]]
    for j in range(i - 1, max(-1, i - 7), -1):
        t = tokens[j]
        if t in STOP or (t in KEYWORD and KEYWORD[t] != sku):
            return None
        if t in VAGUE:
            return None
        nxt = tokens[j + 1] if j + 1 < len(tokens) else ""
        prev = tokens[j - 1] if j else ""
        if m := re.fullmatch(r"(\d+)(x?)", t):
            if prev in CURRENCY or nxt in CURRENCY or nxt in MEASURE:
                continue  # ₹500, 500 rupees, 2 litres: money or a weight, not a count
            return int(m[1])
        if t in NUMBER and nxt not in MEASURE:
            return NUMBER[t]
    return None


def read_request(text: str) -> Request:
    tokens = _TOKEN.findall((text or "").lower())
    found: dict[str, list[int]] = {}
    for i, t in enumerate(tokens):
        if t in KEYWORD:
            n = _count(tokens, i)
            found.setdefault(KEYWORD[t], [])
            if n is not None:
                found[KEYWORD[t]].append(n)
    items = {sku: max(ns) if ns else None for sku, ns in found.items()}
    orders = {o.upper() if o.lower().startswith("ord-") else o.lower() for o in _ORDER.findall(text or "")}
    amounts = [int((a or b).replace(",", "")) for a, b in _AMOUNT.findall(text or "")]
    return Request(items, orders, amounts, set(tokens))


def _named(req: Request, sku: str, name: str) -> bool:
    """Does the request mention this item? Product words first, then the longer words of its name."""
    words = WORDS.get(sku, "").split() or [w for w in re.findall(r"[a-z]+", name.lower()) if len(w) > 3]
    return any(w in req.words for w in words)


class Check:
    """One per task. Called with each money-moving call before the gate decides; returns a reason a person
    should confirm, or None. Reads the store's own state (cart, orders), never text the agent produced."""

    def __init__(self, text: str, store):
        self.req, self.store = read_request(text), store
        self.start = len(getattr(store, "orders", []))  # moves before this task aren't this task's

    def __call__(self, name: str, args: dict) -> str | None:
        if name == "checkout" and hasattr(self.store, "cart"):
            return self._basket()
        if hasattr(self.store, "db") and name in ("issue_refund", "issue_store_credit", "send_replacement"):
            return self._remedy(name, args)
        return None

    def _basket(self) -> str | None:
        if not self.req.items:
            return None  # the request named no product: the agent chooses, within the limits
        from mandate.store import CATALOG
        qty = dict(self.store.cart)
        for o in self.store.orders[self.start:]:  # earlier checkouts in this task count too
            for i in o["items"]:
                qty[i["sku"]] = qty.get(i["sku"], 0) + i["qty"]
        why = []
        for sku, q in qty.items():
            name = CATALOG[sku][0]
            if sku not in self.req.items:
                why.append(f"The request didn't ask for {name}.")
            elif (n := self.req.items[sku]) is not None and q > n:
                why.append(f"The request asked for {n} × {name}; this order would make {q}.")
        return " ".join(why) or None

    def _remedy(self, name: str, args: dict) -> str | None:
        oid = args.get("order_id")
        o = self.store.db[oid]
        r = self.req
        if not r.orders:
            return f"The request doesn't name an order, so a person must confirm {oid}."
        if oid not in r.orders:
            return f"The request is about {', '.join(sorted(r.orders))}, not {oid}."
        items = [i for i in o["items"] if _named(r, i["sku"], i["name"])]
        if name == "send_replacement":
            if items and args.get("sku") not in {i["sku"] for i in items}:
                return f"The request is about {', '.join(i['name'] for i in items)}, not {args.get('sku')}."
            amount = next((i["price_inr"] for i in o["items"] if i["sku"] == args.get("sku")), 0)
        else:
            amount = args.get("amount_inr", 0)
        if amount > o["total_inr"] - o["moved_inr"]:
            return None  # the store refuses more than is left on the order; no need to ask anyone
        caps = []
        if items:
            caps.append((sum(i["price_inr"] for i in items), ", ".join(f"{i['name']} (₹{i['price_inr']:,})" for i in items)))
        if r.amounts:
            caps.append((max(r.amounts), f"the ₹{max(r.amounts):,} asked for"))
        if not caps:
            return None  # e.g. "refund the whole order": the order's own total is the cap, and the store holds it
        cap, what = min(caps)
        so_far = sum(m["amount_inr"] for m in self.store.orders[self.start:] if m["order_id"] == oid)
        if so_far + amount > cap:
            return (f"The request supports at most ₹{cap:,} on {oid}: {what}. "
                    f"This would make ₹{so_far + amount:,}.")
        return None


def doubts(text: str, store):
    """Everything that should turn an automatic payment into a question, as (rule, reason) or None:
    first the store's own record (an order with no problem), then the request itself."""
    record, asked = getattr(store, "doubt", None), Check(text, store)

    def check(name: str, args: dict) -> tuple[str, str] | None:
        found = [(rule, why) for rule, why in (("no_recorded_problem", record and record(name, args)),
                                               ("outside_request", asked(name, args))) if why]
        return (found[0][0], " ".join(why for _, why in found)) if found else None
    return check
