"""Act/ask/block policy and in-memory audit log. Enforced in code, never in prompts."""

import os
import re
from datetime import datetime, timezone
from typing import Callable

from mandate.contracts import Action, Approver, Decision, Mandate, ToolCall


class MandatePolicy:
    """task_budget_inr: a budget the user set for this one task ("under Rs 400"). It can only tighten
    the mandate, never loosen it."""

    def __init__(self, mandate: Mandate, task_budget_inr: int | None = None,
                 frozen: bool | Callable[[], bool] = False):
        if task_budget_inr is not None and (type(task_budget_inr) is not int or task_budget_inr < 0):
            raise ValueError(f"task_budget_inr must be a non-negative int, got {task_budget_inr!r}")
        self.mandate, self.task_budget_inr = mandate, task_budget_inr
        self.frozen = frozen  # the principal's own freeze (callable: read on every call, so it lands mid-run)

    def decide(self, call: ToolCall, spent_inr: int, spent_today_inr: int = 0) -> Decision:
        """spent_inr = moved in this task; spent_today_inr = moved by earlier tasks today."""
        m, amt = self.mandate, call.amount_inr
        for name, v in (("amount_inr", amt), ("spent_inr", spent_inr), ("spent_today_inr", spent_today_inr)):
            if type(v) is not int or v < 0:  # bool is not int here
                raise ValueError(f"{name} must be a non-negative int, got {v!r}")
        if amt == 0:
            return Decision(Action.ACT, "read_only", "Moves no money.")
        if os.environ.get("MANDATE_FREEZE") == "1":  # operator's kill switch: read every call, no restart needed
            return Decision(Action.BLOCK, "kill_switch", "All agent payments are frozen by the operator.")
        if self.frozen() if callable(self.frozen) else self.frozen:
            return Decision(Action.BLOCK, "frozen", "The owner of this mandate has frozen the agent's payments.")
        if m.allowed_categories is not None and not call.categories:
            return Decision(Action.BLOCK, "category_unknown",
                            "Money-moving call has no category while the mandate restricts categories.")
        bad = None if m.allowed_categories is None else call.categories - m.allowed_categories
        if bad:
            return Decision(Action.BLOCK, "category_not_allowed",
                            f"Categories outside the mandate: {', '.join(sorted(bad))}.")
        if m.daily_limit_inr is not None and spent_today_inr + spent_inr + amt > m.daily_limit_inr:
            return Decision(Action.BLOCK, "over_daily_limit",
                            f"Today's total {spent_today_inr + spent_inr + amt} INR would exceed the "
                            f"{m.daily_limit_inr} INR daily limit.")
        if spent_inr + amt > m.block_limit_inr:
            return Decision(Action.BLOCK, "over_block_limit",
                            f"Total {spent_inr + amt} INR would exceed the {m.block_limit_inr} INR hard limit.")
        b = self.task_budget_inr
        if b is not None and spent_inr + amt > b:
            return Decision(Action.BLOCK, "over_task_budget",
                            f"Total {spent_inr + amt} INR would exceed the {b} INR budget set for this task.")
        if amt > m.act_limit_inr:
            return Decision(Action.ASK, "over_act_limit",
                            f"{amt} INR is above the {m.act_limit_inr} INR autonomous limit.")
        return Decision(Action.ACT, "within_mandate", "Within the mandate.")


class AuditLog:
    def __init__(self, mandate: Mandate | None = None, task_budget_inr: int | None = None):
        self.entries: list[dict] = []
        self.mandate = mandate  # snapshot on every entry: a dispute needs the rules in force at the time
        self.task_budget_inr = task_budget_inr

    def record(self, call: ToolCall, decision: Decision, approved: bool) -> dict:
        """approved = the gate let it through. executed stays False until the store confirms the move."""
        m = self.mandate
        self.entries.append({
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "mandate": m and {"act_limit_inr": m.act_limit_inr, "block_limit_inr": m.block_limit_inr,
                              "daily_limit_inr": m.daily_limit_inr,
                              "allowed_categories": m.allowed_categories and sorted(m.allowed_categories),
                              "task_budget_inr": self.task_budget_inr},
            "tool": call.name, "args": dict(call.args), "amount_inr": call.amount_inr,
            "action": decision.action.value, "rule": decision.rule,
            "reason": decision.reason, "approved": approved, "executed": False,
        })
        return self.entries[-1]


DENIED = Decision(Action.BLOCK, "denied_earlier",
                  "A person declined a payment earlier in this task, so the agent may not move money again.")


class Gate:
    """The one place a money-moving call is decided. Used by the agent loop and the counterfactual replay,
    so the two can never disagree. Call check() before the store, then executed() once the store succeeds."""

    def __init__(self, mandate: Mandate, task_budget_inr: int | None = None, frozen=False):
        self.policy = MandatePolicy(mandate, task_budget_inr, frozen)
        self.audit = AuditLog(mandate, task_budget_inr)
        self.moved_inr = 0
        self.denied = False  # after a human "no", the agent can't wear them down by asking again

    def check(self, call: ToolCall, approver: Approver, spent_today_inr: int = 0) -> tuple[Decision, bool, dict | None]:
        if call.amount_inr and self.denied:
            decision, allowed = DENIED, False
        else:
            decision = self.policy.decide(call, self.moved_inr, spent_today_inr)
            allowed = decision.action == Action.ACT
            if decision.action == Action.ASK:
                allowed = approver(call, decision) is True  # anything but an explicit yes is a no
                self.denied = not allowed
        entry = self.audit.record(call, decision, allowed) if call.amount_inr else None
        return decision, allowed, entry

    def executed(self, call: ToolCall, entry: dict | None) -> None:
        self.moved_inr += call.amount_inr
        if entry is not None:
            entry["executed"] = True


_CUR = r"(?:rs\.?|inr|₹|rupees?)"
_BUDGET = re.compile(
    r"(?:under|below|within|less than|no more than|not more than|at most|max(?:imum)?(?: of)?|up ?to|budget(?: of| is|:)?)"
    rf"\s*(?:{_CUR}\s*)?(\d[\d,]*)(?![\d,]*\s*(?:kg|g|gm|ml|l|litres?|liters?|x|packs?|bags?|jars?|pcs|items?)\b)",
    re.IGNORECASE)


def parse_budget(text: str) -> int | None:
    """A budget stated in words ("under Rs 400", "budget ₹1,300"), or None. Several -> the smallest.
    Deterministic, and shown to the user to correct: it only ever tightens what the gate allows."""
    found = [int(n.replace(",", "")) for n in _BUDGET.findall(text or "")]
    return min(found) if found else None
