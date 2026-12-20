"""Act/ask/block policy and in-memory audit log. Enforced in code, never in prompts."""

import os
from datetime import datetime, timezone

from mandate.contracts import Action, Decision, Mandate, ToolCall


class MandatePolicy:
    def __init__(self, mandate: Mandate):
        self.mandate = mandate

    def decide(self, call: ToolCall, spent_inr: int, spent_today_inr: int = 0) -> Decision:
        """spent_inr = moved in this task; spent_today_inr = moved by earlier tasks today."""
        m, amt = self.mandate, call.amount_inr
        for name, v in (("amount_inr", amt), ("spent_inr", spent_inr), ("spent_today_inr", spent_today_inr)):
            if type(v) is not int or v < 0:  # bool is not int here
                raise ValueError(f"{name} must be a non-negative int, got {v!r}")
        if amt == 0:
            return Decision(Action.ACT, "read_only", "Moves no money.")
        if os.environ.get("MANDATE_FREEZE") == "1":  # incident kill switch: read every call, no restart needed
            return Decision(Action.BLOCK, "kill_switch", "All agent payments are frozen by the operator.")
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
        if amt > m.act_limit_inr:
            return Decision(Action.ASK, "over_act_limit",
                            f"{amt} INR is above the {m.act_limit_inr} INR autonomous limit.")
        return Decision(Action.ACT, "within_mandate", "Within the mandate.")


class AuditLog:
    def __init__(self, mandate: Mandate | None = None):
        self.entries: list[dict] = []
        self.mandate = mandate  # snapshot on every entry: a dispute needs the rules in force at the time

    def record(self, call: ToolCall, decision: Decision, approved: bool) -> None:
        m = self.mandate
        self.entries.append({
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "mandate": m and {"act_limit_inr": m.act_limit_inr, "block_limit_inr": m.block_limit_inr,
                              "daily_limit_inr": m.daily_limit_inr,
                              "allowed_categories": m.allowed_categories and sorted(m.allowed_categories)},
            "tool": call.name, "args": dict(call.args), "amount_inr": call.amount_inr,
            "action": decision.action.value, "rule": decision.rule,
            "reason": decision.reason, "approved": approved,
        })
