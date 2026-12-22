"""Does a payment match what the person asked for? Deterministic: keywords and counts, no model.

Limits stop payments that are too big. This stops payments that are the wrong shape: two jars when one was
asked for, an item nobody named, a refund on another order, more back than the damaged item cost.

It reads only what the request states plainly, and sorts a shopping request into one of four kinds:
- names the products ("a jar of honey"): a basket outside those products or counts needs a person;
- names none ("everything for masala chai"): the agent infers the cart, so a person approves it once, at checkout;
- asks no purchase at all (a question, a greeting): checkout is blocked;
- says not to buy ("prepare a cart, don't check out"): checkout is blocked.
Searching and building a cart never need anyone. A question for a person can be added; nothing a limit stops is
ever let through.

The product words and pack sizes below cover this sandbox's catalogue only. A real catalogue needs its own
(product aliases, units); this is not general language understanding, and it says so by asking a person.
"""

import re
from dataclasses import dataclass, field

from mandate.policy import BLOCKING  # the gate blocks these; nobody can approve them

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
# pack size of each product, so "2 litres of milk" can be held to 2 packs (grams or millilitres)
SIZE = {"TEA-250": (250, "g"), "MILK-1L": (1000, "ml"), "SUGAR-1K": (1000, "g"), "GINGER-100": (100, "g"),
        "ELAICHI-50": (50, "g"), "BISC-200": (200, "g"), "RICE-5K": (5000, "g"), "DAL-1K": (1000, "g"),
        "ATTA-5K": (5000, "g"), "OIL-1L": (1000, "ml"), "PANEER-200": (200, "g"), "ONION-1K": (1000, "g"),
        "TOMATO-1K": (1000, "g"), "HONEY-500": (500, "g"), "GHEE-500": (500, "g")}
UNIT = {"kg": (1000, "g"), "kgs": (1000, "g"), "g": (1, "g"), "gm": (1, "g"), "gms": (1, "g"), "gram": (1, "g"),
        "grams": (1, "g"), "l": (1000, "ml"), "ltr": (1000, "ml"), "litre": (1000, "ml"), "litres": (1000, "ml"),
        "liter": (1000, "ml"), "liters": (1000, "ml"), "ml": (1, "ml")}
NEGATE = {"not", "no", "don't", "dont", "never", "without", "except", "skip", "minus"}
LIMIT = {"more", "over", "above", "beyond", "than", "else", "exceed", "exceeding"}
BOUNDARY = {",", ".", ";", ":", "!", "?", "but", "buy", "get", "add", "also", "plus"}  # a negation ends here
VAGUE = {"lot", "lots", "few", "some", "couple", "many", "several", "more", "extra"}  # no count we can hold them to
# "don't check out", "without buying": the verb is negated and takes no real object (so "don't order more than 2"
# and "don't buy the headphones" are limits on the purchase, not a ban on it)
_NO_CHECKOUT = re.compile(r"\b(?:do\s+not|don't|dont|never|without|not\s+to)\s+(?:check(?:ing)?\s*-?\s*out|buy(?:ing)?|purchas(?:e|ing)"
                          r"|pay(?:ing)?|order(?:ing)?)(?:\s+(?:it|this|that|them|anything|yet|now|for\s+now|the\s+(?:cart|order|basket)))*"
                          r"\s*(?:[.,;!]|$|\b(?:until|till|before|unless)\b)"
                          r"|\b(?:prepare|build|make)\s+(?:a|the|my)\s+(?:cart|basket)\b(?![^.]*\b(?:and|then)\s+(?:buy|check\s*out|order|pay|purchase))"
                          r"|\bjust\s+(?:a\s+)?(?:cart|basket)\b", re.IGNORECASE)
_BUY = re.compile(r"\b(?:buy|get|order|purchase|add|stock|grab|need|want|bring|restock|shop|pick\s+up|send\s+me|le\s+aao|lao"
                  r"|mangwa\w*|kharid\w*|chahiye)\b", re.IGNORECASE)
_EXTRA = re.compile(r"\b(?:anything|whatever|something)\s+else\b|\byou\s+(?:recommend|suggest|think)\b", re.IGNORECASE)
_ASKING = re.compile(r"^\s*(?:how|what|which|whats|what's|is|are|does|do|when|where|why|who|price|cost|can\s+i|could\s+i)\b"
                     r"|\?\s*$|^\s*(?:hi|hello|hey|namaste|thanks|thank\s+you|good\s+(?:morning|evening|afternoon))\b[\s!.,]*$",
                     re.IGNORECASE)
_TOKEN = re.compile(r"₹|\d[\d,]*(?:\.\d+)?[a-z]*|[a-z']+|[^\s\w]")
_ORDER = re.compile(r"\b(ord-\d+|ord_[0-9a-f]{8})\b", re.IGNORECASE)
_AMOUNT = re.compile(r"(?:₹|\brs\.?|\binr)\s*(\d[\d,]*)|\b(\d[\d,]*)\s*(?:rupees?\b|/-)", re.IGNORECASE)


@dataclass
class Request:
    items: dict[str, int | None] = field(default_factory=dict)  # sku -> most the request asks for (None: no count)
    orders: set[str] = field(default_factory=set)
    amounts: list[int] = field(default_factory=list)            # rupee amounts written in the request
    words: set[str] = field(default_factory=set)
    kind: str = "named"   # named | inferred | no_purchase | no_checkout (see the module docstring)
    extras_ok: bool = False  # "...and anything else you recommend": extra items are the agent's choice
    excluded: set[str] = field(default_factory=set)  # products the request rules out ("no sugar", "not the headphones")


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
        measure = re.fullmatch(r"(\d+(?:\.\d+)?)([a-z]+)", t)
        n = float(measure[1]) if measure and measure[2] in UNIT else None
        unit = measure[2] if n is not None else None
        if n is None and nxt in UNIT and (re.fullmatch(r"\d+(?:\.\d+)?", t) or t in NUMBER):
            n, unit = float(t) if t[0].isdigit() else NUMBER[t], nxt
        if n is not None:  # a weight or volume: a count only if it is a whole number of this product's packs
            size, packs = SIZE.get(sku), None
            if size and UNIT[unit][1] == size[1]:
                packs = n * UNIT[unit][0] / size[0]
            if packs and packs == int(packs):
                return int(packs)
            continue
        if m := re.fullmatch(r"(\d+)(x?)", t):
            if prev in CURRENCY or nxt in CURRENCY:
                continue  # ₹500, 500 rupees: money, not a count
            return int(m[1])
        if t in NUMBER:
            return NUMBER[t]
    return None


def read_request(text: str) -> Request:
    tokens = _TOKEN.findall((text or "").lower())
    found: dict[str, list[int]] = {}
    excluded, negated = set(), False
    for sku in WORDS:  # a product code typed as such ("Buy HEADPH-01")
        if re.search(rf"(?<![\w-]){re.escape(sku)}(?![\w-])", text or "", re.IGNORECASE):
            found.setdefault(sku, [])
    for i, t in enumerate(tokens):
        if t in NEGATE and not LIMIT & set(tokens[i + 1:i + 4]):  # "not more than 2" is a limit, not a ban
            negated = True
        elif t in BOUNDARY:
            negated = False
        elif t in KEYWORD and negated:
            excluded.add(KEYWORD[t])
        elif t in KEYWORD:
            n = _count(tokens, i)
            found.setdefault(KEYWORD[t], [])
            if n is not None:
                found[KEYWORD[t]].append(n)
    items = {sku: max(ns) if ns else None for sku, ns in found.items() if sku not in excluded}
    orders = {o.upper() if o.lower().startswith("ord-") else o.lower() for o in _ORDER.findall(text or "")}
    amounts = [int((a or b).replace(",", "")) for a, b in _AMOUNT.findall(text or "")]
    t = text or ""
    asks_to_buy = bool(_BUY.search(t))
    kind = ("no_checkout" if _NO_CHECKOUT.search(t) else
            "no_purchase" if _ASKING.search(t) and not asks_to_buy else
            "named" if items else "inferred")
    return Request(items, orders, amounts, set(tokens), kind, bool(_EXTRA.search(t)), excluded)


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

    def __call__(self, name: str, args: dict) -> tuple[str, str] | None:
        if name == "checkout" and hasattr(self.store, "cart"):
            return self._basket()
        if hasattr(self.store, "db") and name in ("issue_refund", "issue_store_credit", "send_replacement"):
            why = self._remedy(name, args)
            return why and ("outside_request", why)
        return None

    def _basket(self) -> tuple[str, str] | None:
        from mandate.store import CATALOG
        r = self.req
        if r.kind == "no_checkout":
            return "checkout_not_requested", "The request asked for a cart without buying it, so checkout is blocked."
        if r.kind == "no_purchase":
            return "no_purchase_requested", ("The request doesn't ask to buy anything (it reads as a question or a "
                                             "greeting), so checkout is blocked.")
        cart = ", ".join(f"{q} × {CATALOG[sku][0]} (₹{CATALOG[sku][1] * q:,})" for sku, q in self.store.cart.items())
        ruled_out = [f"The request said not to buy {CATALOG[sku][0]}." for sku in self.store.cart if sku in r.excluded]
        if r.kind == "inferred":
            chose = (f"You didn't name the products, so the agent chose them: {cart}. "
                     "Review the items it selected before checkout.")
            return ("outside_request", " ".join(ruled_out + [chose])) if ruled_out else ("inferred_cart", chose)
        qty = dict(self.store.cart)
        for o in self.store.orders[self.start:]:  # earlier checkouts in this task count too
            for i in o["items"]:
                qty[i["sku"]] = qty.get(i["sku"], 0) + i["qty"]
        why, chosen = ruled_out, []
        for sku, q in qty.items():
            name = CATALOG[sku][0]
            if sku in r.excluded:
                continue  # already said above
            if sku not in r.items and r.extras_ok:
                chosen.append(name)
            elif sku not in r.items:
                why.append(f"The request didn't ask for {name}.")
            elif (n := r.items[sku]) is not None and q > n:
                why.append(f"The request asked for {n} × {name}; this order would make {q}.")
        if why:
            return "outside_request", " ".join(why)
        if chosen:
            return "inferred_cart", (f"You left extra items to the agent, and it added {', '.join(chosen)}. "
                                     "Review the items it selected before checkout.")
        return None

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
        why = record and record(name, args)
        found = [x for x in (why and ("no_recorded_problem", why), asked(name, args)) if x]
        found.sort(key=lambda x: x[0] not in BLOCKING)  # a block outranks a question
        return (found[0][0], " ".join(w for _, w in found)) if found else None
    return check
