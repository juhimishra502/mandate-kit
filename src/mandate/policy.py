"""Act/ask/block policy and in-memory audit log. Enforced in code, never in prompts."""

import os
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

    def _frozen(self) -> Decision | None:
        if os.environ.get("MANDATE_FREEZE") == "1":  # operator's kill switch: read every call, no restart needed
            return Decision(Action.BLOCK, "kill_switch", "All agent payments are frozen by the operator.")
        if self.frozen() if callable(self.frozen) else self.frozen:
            return Decision(Action.BLOCK, "frozen", "The owner of this mandate has frozen the agent's payments.")
        return None

    def allowance(self, spent_inr: int, spent_today_inr: int = 0) -> int:
        """The most this task could still move, even with approvals: the tightest of every limit."""
        if self._frozen():
            return 0
        m, left = self.mandate, []
        left.append(m.block_limit_inr - spent_inr)
        if self.task_budget_inr is not None:
            left.append(self.task_budget_inr - spent_inr)
        if m.daily_limit_inr is not None:
            left.append(m.daily_limit_inr - spent_today_inr - spent_inr)
        return max(0, min(left))

    def decide(self, call: ToolCall, spent_inr: int, spent_today_inr: int = 0) -> Decision:
        """spent_inr = moved in this task; spent_today_inr = moved by earlier tasks today."""
        m, amt = self.mandate, call.amount_inr
        for name, v in (("amount_inr", amt), ("spent_inr", spent_inr), ("spent_today_inr", spent_today_inr)):
            if type(v) is not int or v < 0:  # bool is not int here
                raise ValueError(f"{name} must be a non-negative int, got {v!r}")
        if amt == 0:
            return Decision(Action.ACT, "read_only", "Moves no money.")
        if stop := self._frozen():
            return stop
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
        if spent_inr + amt > m.act_limit_inr:  # small payments can't be split to stay under the auto limit
            return Decision(Action.ASK, "over_act_total",
                            f"With {spent_inr} INR already moved in this task, {amt} INR more goes above the "
                            f"{m.act_limit_inr} INR autonomous limit.")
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
DUPLICATE = Decision(Action.ASK, "possible_duplicate",
                     "The same payment already went through in this task, so a person must confirm the repeat.")
FREEZES = {"frozen", "kill_switch"}
BLOCKING = {"no_purchase_requested", "checkout_not_requested"}  # request checks that block rather than ask


def _same_payment(call: ToolCall) -> tuple:
    """What makes two payments "the same": the action, what it targets and the amount. Not the wording."""
    return (call.name, call.amount_inr, repr(sorted((k, v) for k, v in call.args.items() if k != "reason")))


class Gate:
    """The one place a money-moving call is decided. Used by the agent loop and the counterfactual replay,
    so the two can never disagree. Call check() before the store, then executed() once the store succeeds.
    enforce=False is shadow mode: decide and log, interrupt nobody, stop nothing. A freeze still stops everything."""

    def __init__(self, mandate: Mandate, task_budget_inr: int | None = None, frozen=False, enforce: bool = True):
        self.policy = MandatePolicy(mandate, task_budget_inr, frozen)
        self.audit = AuditLog(mandate, task_budget_inr)
        self.enforce = enforce
        self.moved_inr = 0
        self._done: set[tuple] = set()  # payments that executed in this task
        self.denied = False  # after a human "no", the agent can't wear them down by asking again

    def check(self, call: ToolCall, approver: Approver, spent_today_inr: int = 0,
              doubt: str | tuple[str, str] | None = None) -> tuple[Decision, bool, dict | None]:
        """doubt: a reason a person should look first, as (rule, reason); a bare reason is the store's record
        (no_recorded_problem). It turns an ACT into an ASK, and on an ASK it is added to what the person reads.
        A BLOCKING rule (nothing was asked to be bought) blocks instead. It never loosens a decision."""
        rule, why = doubt if isinstance(doubt, tuple) else ("no_recorded_problem", doubt)
        if call.amount_inr and self.denied:
            decision, allowed = DENIED, False
        else:
            decision = self.policy.decide(call, self.moved_inr, spent_today_inr)
            if why and rule in BLOCKING and decision.action != Action.BLOCK and call.amount_inr:
                decision, why = Decision(Action.BLOCK, rule, why), None  # nothing asked to buy: no approval can fix that
            if decision.action == Action.ACT and call.amount_inr and _same_payment(call) in self._done:
                decision = DUPLICATE
            elif decision.action == Action.ACT and call.amount_inr and why:
                decision, why = Decision(Action.ASK, rule, why), None
            if decision.action == Action.ASK and why:  # already asking: the person also reads the other reason
                decision = Decision(Action.ASK, decision.rule, f"{decision.reason} Also: {why}")
            allowed = decision.action == Action.ACT
            if decision.action == Action.ASK and self.enforce:
                allowed = approver(call, decision) is True  # anything but an explicit yes is a no
                self.denied = not allowed
        entry = self.audit.record(call, decision, allowed) if call.amount_inr else None  # the policy's verdict
        if not self.enforce:
            allowed = decision.rule not in FREEZES
        return decision, allowed, entry

    def executed(self, call: ToolCall, entry: dict | None) -> None:
        self.moved_inr += call.amount_inr
        self._done.add(_same_payment(call))
        if entry is not None:
            entry["executed"] = True


def parse_budget(text: str) -> int | None:
    """The tightest budget stated in words ("under Rs 400", "budget 2k"), or None. See mandate.budget."""
    from mandate.budget import read_budget
    return read_budget(text).amount_inr
