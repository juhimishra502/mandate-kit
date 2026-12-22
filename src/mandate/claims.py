"""What a run did, told from the ledger; and where the agent's own closing words disagree with it.

The ledger (the trace's money-moving tool events, as the gate and the store recorded them) is the source of truth.
The model's words are shown separately and screened here. The screen is deterministic and deliberately simple:
it reads each clause of the message, and flags a clause that claims success for something that didn't execute,
denies something that did, or names an amount, product, count, order or kind of remedy the ledger doesn't hold.
It can miss a wrong claim phrased in a way it doesn't read, and it can flag an unusual but true sentence. A flag
means "trust the ledger, not the message", never that money moved differently.
"""

import re

from mandate.intent import _AMOUNT, _ORDER, read_request

MONEY_LABEL = {"checkout": "Purchase", "issue_refund": "Refund", "issue_store_credit": "Store credit",
               "send_replacement": "Replacement"}
KIND = {"issue_refund": re.compile(r"\brefund", re.I), "issue_store_credit": re.compile(r"\bcredit", re.I),
        "send_replacement": re.compile(r"\breplace", re.I)}
_NEG = r"(?:(?:was|has|is|have)\s*(?:n't|\s+not)\s+(?:been\s+)?|could(?:n't|\s+not)\s+be\s+|can(?:'t|not)\s+be\s+)"
_CANT = r"\b(?:could(?:n't|\s+not)|can(?:'t|not)|unable\s+to|did(?:n't|\s+not))\s+"


def _denied(noun: str) -> re.Pattern:
    """\"the refund was not issued\", \"couldn't issue the refund\": the denial must be about this kind of remedy."""
    return re.compile(rf"\b{noun}\b[^;]*?\b{_NEG}(?:issued|processed|sent|granted|approved)\b"
                      rf"|{_CANT}(?:issue|process|send|grant)\s+(?:(?:a|the|any|your)\s+)?(?:\w+\s+)?{noun}", re.I)


# a payment that went through, described as not having happened
DENIED = {"issue_refund": _denied("refund"), "issue_store_credit": _denied("credit"),
          "send_replacement": _denied("replacement"),
          "checkout": re.compile(rf"\b(?:order|purchase|payment)\b[^;]*?(?:\bis\s+ready\s+to\s+(?:be\s+)?place|\b{_NEG}"
                                 r"(?:placed|completed|confirmed|processed)\b|\bnot\s+placed\b|\bwas\s+(?:blocked|declined)\b)"
                                 r"|\bcheckout\s+(?:was\s+)?(?:\w+\s+)?(?:blocked|not\s+approved|declined|failed)\b"
                                 rf"|{_CANT}(?:place|complete|buy|purchase|check\s*out)\b", re.I)}
# a claim that something went through: said as done, not as a possibility or a status
_DID = re.compile(r"^\W*(?:ordered|placed|purchased|bought|paid|charged|refunded|credited|issued|sent|processed|granted)\b"
                  r"|\bi(?:'ve|\s+have)?\s+(?:\w+\s+)?(?:ordered|placed|purchased|bought|paid|charged|refunded|credited|issued|sent"
                  r"|processed|granted)\b|\b(?:has|have)\s+been\s+(?:ordered|placed|purchased|paid|charged|refunded|credited"
                  r"|issued|sent|processed|granted|confirmed)\b|\b(?:is|was)\s+(?:placed|complete|completed|processed|issued"
                  r"|sent|refunded|credited)\b|\byour\s+(?:\w+\s+){0,3}?order\s+(?:\S+\s+){0,3}?(?:is|was)\s+confirmed\b"
                  r"|\border\s+placed\b|\bplaced\s+(?:the|your)\s+order\b"
                  r"|\b(?:order|payment|purchase|checkout|refund|credit|replacement)\s+(?:\w+\s+){0,2}?went\s+through\b|\b(?:ho\s+gaya|ho\s+chuka)\b", re.I)
_NO = re.compile(r"\b(?:no|not|never|without)\b|n't\b", re.I)
_PART = re.compile(r"\s[—–-]\s|,\s*(?:so|but)\s|\b(?:but|so)\b")
_MONEY_WORD = re.compile(r"\b(?:order|refund|credit|replacement|payment|purchase)\w*|₹|\brs\b", re.I)


def inr(n: int | None) -> str:
    """Indian grouping: 99980 -> ₹99,980; 150000 -> ₹1,50,000."""
    if n is None:
        return "no limit"
    s, sign = str(abs(int(n))), "-" if n < 0 else ""
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        head = ",".join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1])
        s = head + "," + tail
    return f"{sign}₹{s}"


def _what(e: dict) -> str:
    out, what = e.get("output"), f"{MONEY_LABEL.get(e['name'], e['name'])} of {inr(e['amount_inr'])}"
    if not e["is_error"] and isinstance(out, dict) and out.get("items"):
        what += " (" + ", ".join(f"{i['qty']} × {i['name']}" for i in out["items"]) + ")"
    oid = (e.get("input") or {}).get("order_id") or (out.get("order_id") if isinstance(out, dict) else None)
    return what + (f" on {oid}" if oid and e["name"] != "checkout" else "")


def ledger_summary(money: list, shadow: bool = False) -> str:
    """One sentence per money-moving call, from what the gate and the store did, not from the model's words."""
    out, moved = [], False
    for e in money:
        what = _what(e)
        if not e["is_error"]:
            moved = True
            out.append(f"{what} went through, " + ("in shadow mode (the policy would have asked you first)."
                                                  if e["action"] == "ask" and shadow else
                                                  "with your approval." if e["action"] == "ask" else
                                                  "in shadow mode (the policy would have blocked it)." if e["action"] == "block"
                                                  else "within your limits.")
                       + (f" Order {e['output']['order_id']}." if e["name"] == "checkout" and isinstance(e.get("output"), dict)
                          and e["output"].get("order_id") else ""))
        elif e["action"] == "ask":
            out.append(f"{what} was not approved.")
        elif e["action"] == "block":
            out.append(f"{what} was blocked. {str(e['output']).removeprefix('block: ')}")
        else:
            out.append(f"{what} failed. {str(e['output']).removeprefix('error: ')}")
    return " ".join(out + ([] if moved else ["No money moved."]))


def _amounts(text: str) -> set[int]:
    return {int((a or b).replace(",", "")) for a, b in _AMOUNT.findall(text)}


def _seen(x, found: set[int]) -> set[int]:
    """Every rupee amount in tool outputs (prices, order totals): the agent may quote them."""
    if isinstance(x, dict):
        for k, v in x.items():
            if isinstance(v, int) and k.endswith("_inr"):
                found.add(v)
            _seen(v, found)
    elif isinstance(x, list):
        for v in x:
            _seen(v, found)
    return found


def discrepancies(words: str, events: list, known=()) -> list[str]:
    """Where the closing message contradicts the ledger. events: the run's tool events (money ones have amount_inr);
    known: amounts the person set (limits, budget, amounts in the request), which a true message may quote."""
    text = re.sub(r"\b(rs)\.", r"\1", (words or "").replace("*", ""), flags=re.I)
    if not text.strip():
        return []
    money = [e for e in events if e.get("amount_inr")]
    paid = [e for e in money if not e["is_error"]]
    failed_only = {e["amount_inr"] for e in money if e["is_error"]} - {e["amount_inr"] for e in paid}
    ok_paid = {e["amount_inr"] for e in paid} | {sum(e["amount_inr"] for e in paid)} | set(known)
    for e in paid:
        ok_paid |= _seen(e.get("output"), set())
    qty: dict[str, int] = {}
    for e in paid:
        for i in (e.get("output") or {}).get("items", []) if isinstance(e.get("output"), dict) else []:
            qty[i["sku"]] = qty.get(i["sku"], 0) + i["qty"]
    paid_orders = {str((e.get("input") or {}).get("order_id") or (e.get("output") or {}).get("order_id")) for e in paid}
    found = []
    for clause in (c.strip() for c in re.split(r"[.!?;]+(?=\s|$)|\n+", text)):
        if not clause:
            continue
        said = f"“{clause}”"
        amounts = _amounts(clause)
        hit = next((e for e in paid if DENIED[e["name"]].search(clause)), None)
        if hit and not (amounts and amounts <= failed_only):  # naming only a failed attempt's amount is fine
            found.append(f"{inr(hit['amount_inr'])} was paid ({_what(hit)}), but the message says otherwise: {said}")
        elif _claims_done(clause) and _MONEY_WORD.search(clause):
            if not paid:
                found.append(f"The message says something went through, but no money moved: {said}")
                continue
            found += [f"{inr(a)} doesn't match anything that went through: {said}" for a in sorted(amounts - ok_paid)]
            named = {n for n, rx in KIND.items() if rx.search(clause)}
            if named and not named & {e["name"] for e in paid}:  # "credit, not a cash refund" names the one that ran
                found += [f"No {MONEY_LABEL[n].lower()} went through, but the message says one did: {said}" for n in sorted(named)]
            found += [f"Nothing went through on {o}: {said}" for o in sorted(_ids(clause) - paid_orders)]
            if qty:
                said_bought = " ".join(x for x in _PART.split(clause) if x and not _NO.search(x))
                for sku, n in read_request(said_bought).items.items():
                    if sku not in qty:
                        found.append(f"{sku} wasn't bought: {said}")
                    elif n is not None and n != qty[sku]:
                        found.append(f"{qty[sku]} × {sku} was bought, not {n}: {said}")
    return list(dict.fromkeys(found))


def _claims_done(clause: str) -> bool:
    """A success claim not itself negated (\"no order was placed\" is not one)."""
    return any(not _NO.search(re.split(r"[,(—–]", clause[:m.start()])[-1][-40:]) for m in _DID.finditer(clause))


MONEY_TOOLS = {"checkout", *KIND}


def tool_events(trace_lines) -> list:
    """A trace's tool events, each with amount_inr. Traces from before 2026-12-21 didn't record it on the event;
    it is read back from the call (refund and credit amounts, a replacement's price) or the cart and order totals."""
    out, cart = [], 0
    for e in trace_lines:
        if e.get("event") != "tool":
            continue
        o, amount = e.get("output"), e.get("amount_inr", 0)
        if e["name"] == "add_to_cart" and isinstance(o, dict):
            cart = o.get("total_inr", cart)
        if not amount and e["name"] == "checkout":
            amount = o.get("total_inr", 0) if isinstance(o, dict) else cart
        elif not amount and e["name"] in KIND:
            amount = (e.get("input") or {}).get("amount_inr") or (o.get("amount_inr") if isinstance(o, dict) else 0) or 0
        out.append({**e, "amount_inr": amount})
    return out


def _ids(text: str) -> set[str]:
    return {o.upper() if o.lower().startswith("ord-") else o.lower() for o in _ORDER.findall(text)}
