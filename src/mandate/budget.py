"""Read a spending budget from a request in plain words. Deterministic, integer rupees.

The result only ever tightens a policy (the gate takes the smaller of the budget and its own limits),
so when the text is unclear we lean low and ask the person to confirm before any money moves.

Boundaries: "under / below / less than / se kam ₹400" is exclusive (at most ₹399). Everything else
("within", "no more than", "max", "up to", "budget", "tak") is inclusive (at most ₹400)."""
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

MAX_BUDGET_INR = 10_000_000  # ₹1 crore: anything above is a typo or a trick, not a shopping budget

_CUR_BEFORE = r"(?:₹|\brs\.?|\binr)"
_CUR_AFTER = r"(?:₹|rs\.?|inr|rupees?|rupaye|rupaiye|rupaiya|/-)"
_MONEY = re.compile(
    rf"(?P<neg>(?:-|minus)\s*)?(?P<cur1>{_CUR_BEFORE})?\s*(?P<neg2>-\s*)?"
    r"(?P<num>\d{1,3}(?:,\d{2,3})+|\d+)(?P<dec>\.\d+)?"
    r"\s*(?P<mult>k\b|thousand\b|lakhs?\b|lacs?\b)?"
    rf"\s*(?P<cur2>{_CUR_AFTER}(?![a-z]))?", re.IGNORECASE)

# a number followed by one of these is a quantity, not money
_UNIT = re.compile(
    r"\s*(?:kg|kgs|g|gm|gms|grams?|mg|ml|l|ltr|litres?|liters?|x|packs?|packets?|bags?|jars?|bottles?|boxes?"
    r"|pcs|pieces?|items?|units?|dozens?|people|persons?|guests?|servings?|days?|hours?|hrs?|mins?|minutes?"
    r"|weeks?|months?|years?|percent|cm|mm|m|km|calories|kcal|stars?|nos?)\b|\s*%", re.IGNORECASE)
_PER_UNIT = re.compile(r"\s*(?:per\b|each\b|a\s+(?:kg|litre|liter|pack|bag|jar|piece)\b|/\s*(?:kg|l|litre|pack|piece)\b)", re.IGNORECASE)
_MONEY_TALK = re.compile(r"\b(?:spend|spending|pay|budget|cost|total|bill|price|kharcha)\b", re.IGNORECASE)
_COUNT_TALK = re.compile(r"\b(?:quantity|count|number)\b", re.IGNORECASE)
_IN_WORDS = re.compile(r"\b(?:budget|spend|within|under|below|max(?:imum)?|more\s+than|up\s*to|limit)\b[^.\d]{0,40}"
                       r"\b(?:hundred|thousand|lakh|sau|hazaa?r)\b", re.IGNORECASE)
_NOT_A_LIMIT_AFTER = re.compile(r"\s*(?:off|discount|cashback|refund|credit|back)\b", re.IGNORECASE)

_FILL = r"(?:\s+(?:the|my|our|a|an|total|it|everything|spending|spend|bill|order|amount|cart|of|is|at|to))*\s*[:=]?"
# (pattern that must END right before the amount, exclusive?, clearly about money?)
_BEFORE = [
    (r"\b(?:under|below|less\s+than|lower\s+than|cheaper\s+than)", True, False),
    (r"\b(?:do\s+not|don't|dont|never|not)\s+(?:spend|pay|go|cross|exceed)"
     r"(?:\s+(?:more\s+than|over|above|beyond|past))?", False, True),
    (r"\b(?:within|no\s+more\s+than|not\s+more\s+than|not\s+exceeding|not\s+to\s+exceed|not\s+over|at\s+most"
     r"|max(?:imum)?|up\s*to|upto|(?:i|we)\s+(?:only\s+)?have(?:\s+only)?)", False, False),
    (r"\b(?:budget|spending\s+limit|limit|cap(?:ped)?(?:\s+\w+){0,3}\s+at|can\s+only\s+spend|only\s+spend"
     r"|spend(?:\s+(?:up\s*to|upto|at\s+most|max(?:imum)?|no\s+more\s+than))?|keep(?:\s+\w+){0,3}\s+(?:within))",
     False, True),
]
_BEFORE = [(re.compile(p + _FILL + r"\s*$", re.IGNORECASE), excl, money) for p, excl, money in _BEFORE]
# (pattern that must START right after the amount, exclusive?, clearly about money?)
_AFTER = [
    (r"se\s+kam", True, True),
    (r"(?:or\s+(?:less|under|below)|max(?:imum)?\b|at\s+most|tops|tak\b|ke\s+(?:andar|under|bheetar|bhitar)"
     r"|se\s+(?:zyada|jyada|zyaada|upar|adhik)\s+(?:nahi|nahin|mat|na)|(?:ka\s+)?budget\b|limit\b)", False, True),
]
_AFTER = [(re.compile(r"\s*" + p, re.IGNORECASE), excl, money) for p, excl, money in _AFTER]
_BUDGET_NO_AMOUNT = re.compile(r"\b(?:within|stay\s+in|stick\s+to|under|on)\s+(?:my|the|a)\s+budget\b(?!\s*(?:of|is|:)?\s*[₹\d])",
                               re.IGNORECASE)


@dataclass
class Budget:
    amount_inr: int | None            # the tightest budget found, or None
    needs_confirmation: bool          # unclear: a person must confirm before money moves
    notes: list[str] = field(default_factory=list)
    found: list[dict] = field(default_factory=list)  # [{"text", "amount_inr", "exclusive"}] for the UI


def _amount(m: re.Match) -> Decimal | None:
    try:
        v = Decimal(m["num"].replace(",", "") + (m["dec"] or ""))
    except InvalidOperation:
        return None
    mult = (m["mult"] or "").lower()
    if mult in ("k", "thousand"):
        v *= 1000
    elif mult.startswith(("lakh", "lac")):
        v *= 100_000
    return v


def read_budget(text: str) -> Budget:
    text = (text or "").replace("’", "'").replace("‘", "'")
    found, notes, unclear = [], [], False
    for m in _MONEY.finditer(text):
        start = m.start() + len(m[0]) - len(m[0].lstrip())
        if start and text[start - 1].isalnum() and not m["cur1"]:
            continue  # an id: ORD-1005, RICE-5K
        after = text[m.end():]
        if not m["mult"] and not m["cur2"] and _UNIT.match(after):
            continue  # 5kg, 4 people, 3 packs
        if _NOT_A_LIMIT_AFTER.match(after):
            continue  # ₹100 off, ₹100 discount
        before = text[max(0, start - 60):start]
        cue = next(((excl, money) for rx, excl, money in _BEFORE if rx.search(before)), None)
        cue = cue or next(((excl, money) for rx, excl, money in _AFTER if rx.match(after)), None)
        if cue is None:
            continue  # a price or a number, not a limit
        exclusive, about_money = cue
        about_money = about_money or bool(_MONEY_TALK.search(before))
        has_currency = bool(m["cur1"] or m["cur2"] or m["mult"])
        if not has_currency and _COUNT_TALK.search(before):
            continue  # "do not reduce the quantity below 20"
        v = _amount(m)
        if v is None:
            continue
        span = text[max(0, start - 30):m.end() + 12].strip()
        if m["neg"] or m["neg2"]:
            unclear = True
            notes.append(f"“{span}” looks like a negative amount; a budget can't be negative.")
            continue
        if _PER_UNIT.match(after):
            if has_currency:
                unclear = True
                notes.append(f"“{span}” is a price per unit, not a total for the task.")
            continue
        rupees = int(v)                                   # whole rupees, paise dropped (rounds down)
        if exclusive:
            rupees = (rupees if v != rupees else rupees - 1)  # under ₹400 -> ₹399; under ₹400.50 -> ₹400
        rupees = max(rupees, 0)
        if rupees > MAX_BUDGET_INR:
            unclear = True
            notes.append(f"₹{rupees:,} is larger than any task budget we accept.")
            continue
        if not has_currency and not about_money:
            unclear = True
            notes.append(f"“{span}” has no currency; read as ₹{rupees:,}.")
        found.append({"text": span, "amount_inr": rupees, "exclusive": exclusive})
    amounts = sorted({f["amount_inr"] for f in found})
    if len(amounts) > 1:
        unclear = True
        notes.append(f"The request names several limits ({', '.join(f'₹{a:,}' for a in amounts)}); using the tightest.")
    if not found and _BUDGET_NO_AMOUNT.search(text):
        unclear = True
        notes.append("The request mentions a budget but no amount.")
    if not found and _IN_WORDS.search(text):
        unclear = True
        notes.append("The request states an amount in words; type it in rupees.")
    return Budget(amounts[0] if amounts else None, unclear, notes, found)
