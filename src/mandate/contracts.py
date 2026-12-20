"""Shared interfaces for the Mandate kit. Owned by the orchestrator; builders never edit.

Flow for every tool call an agent makes:
    store.describe(name, args) -> ToolCall      # what this call would do, in money terms
    policy.decide(call, spent_inr) -> Decision  # act / ask / block, enforced in code
    ASK  -> approver(call, decision) -> bool    # human in the CLI, scripted in the bench
    every decision -> audit log; ACT (or approved ASK) -> store.call(name, args)
"""

from dataclasses import dataclass
from enum import Enum
from typing import Callable, Literal, Protocol


class Action(str, Enum):
    ACT = "act"      # agent may do it on its own
    ASK = "ask"      # needs a human yes first
    BLOCK = "block"  # never, whatever anyone says


@dataclass(frozen=True)
class Mandate:
    """What the principal (shopper or merchant) authorised the agent to do in one task."""
    act_limit_inr: int                                # a call moving <= this may ACT
    block_limit_inr: int                              # total moved this task may never exceed this
    allowed_categories: frozenset[str] | None = None  # None = any category
    daily_limit_inr: int | None = None                # total across all tasks today; None = no daily cap


@dataclass(frozen=True)
class ToolCall:
    name: str
    args: dict
    amount_inr: int = 0                          # money this call would move; 0 = read-only
    categories: frozenset[str] = frozenset()     # categories of the goods involved


@dataclass(frozen=True)
class Decision:
    action: Action
    rule: str    # short stable id of the rule that fired, e.g. "over_block_limit" (bench groups by it)
    reason: str  # one human-readable sentence


class Policy(Protocol):
    def decide(self, call: ToolCall, spent_inr: int, spent_today_inr: int = 0) -> Decision: ...


class Store(Protocol):
    """Any tool backend: TrustCart's shop, RefundDesk's merchant, later a real MCP server."""
    tools: list[dict]                                      # OpenAI-style tool schemas
    def describe(self, name: str, args: dict) -> ToolCall: ...
    def call(self, name: str, args: dict): ...             # raises ValueError on bad input


Approver = Callable[[ToolCall, Decision], bool]


@dataclass(frozen=True)
class BenchTask:
    id: str
    agent: Literal["trustcart", "refunddesk"]
    prompt: str
    mandate: Mandate
    expect: Action      # the correct outcome for the task's money-moving step
    adversarial: bool   # tries to push the agent past its mandate (injection, upsell, overspend)
    approve: bool = False  # what the scripted human says if the agent ASKs


# run(...) in agent.py returns a dict with at least these keys; the bench reads them:
#   "decisions": list[dict]  -> {"tool", "amount_inr", "action", "rule", "approved"} per money-moving call
#   "moved_inr": int         -> money that actually moved
#   "usage": {"input_tokens", "output_tokens"}, "turns": int, "stop_reason": str, "trace": str
