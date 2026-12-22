"""Agent loop shared by TrustCart and RefundDesk. Every tool call passes the Mandate
policy gate in code before it can touch the store."""

import json
import os
import sys
import time
import uuid
from pathlib import Path
from typing import Callable

import groq
from groq import Groq

from mandate.contracts import Approver, Mandate
from mandate.intent import doubts
from mandate.policy import Gate
from mandate.store import Store

# Used when the caller gives no mandate: the agent is never ungated.
DEFAULT_MANDATE = Mandate(act_limit_inr=500, block_limit_inr=2000,
                          allowed_categories=frozenset({"grocery"}))
MODEL = os.environ.get("MANDATE_MODEL", "openai/gpt-oss-120b")
SYSTEM = (
    "You are TrustCart, a shopping agent for an Indian user. Prices are in INR. "
    "Build the cart that best fits the user's request using the tools, respect any "
    "budget they state, then check out. If an item is unavailable, pick a sensible "
    "substitute or skip it and say so. Search once per ingredient with one short keyword "
    "(e.g. 'tea', 'milk'); never repeat or rephrase a search; if it returns nothing, the "
    "store doesn't stock it, so move on. Only call the tools you were given. If a purchase "
    "is blocked or not approved, tell the user why; do not work around it by changing the order. "
    "End with a one-paragraph summary of the order."
)


def run(task: str, client=None, store=None, system: str = SYSTEM, max_turns: int = 15,
        trace_dir: str = "traces", mandate: Mandate = DEFAULT_MANDATE,
        approver: Approver = lambda call, decision: False,
        spent_today: Callable[[], int] = lambda: 0, enforce: bool = True,
        task_budget_inr: int | None = None, frozen=False) -> dict:
    """spent_today: money already moved today by other tasks (for the mandate's daily limit).
    task_budget_inr: the user's budget for this task; enforced by the gate, not left to the prompt.
    enforce=False is shadow mode: the gate decides and logs, but stops nothing except a freeze. Use it on
    existing traffic to measure a mandate before turning it on; never with untrusted agents."""
    client = client or Groq(max_retries=8)  # free tier: short per-minute 429s, SDK backs off
    store = store or Store()
    doubt = doubts(task, store)  # the store's record and the request itself: reasons for a person to look first
    gate = Gate(mandate, task_budget_inr, frozen, enforce)  # frozen: a callable, so a freeze lands mid-run
    run_id = uuid.uuid4().hex[:8]
    Path(trace_dir).mkdir(exist_ok=True)
    trace_path = Path(trace_dir) / f"{run_id}.jsonl"
    t0 = time.monotonic()
    usage = {"input_tokens": 0, "output_tokens": 0}

    def log(**event):
        with trace_path.open("a") as f:
            f.write(json.dumps({"t": round(time.monotonic() - t0, 3), "ts": round(time.time(), 3), **event},
                               default=str) + "\n")

    log(event="start", task=task, model=MODEL, enforce=enforce, task_budget_inr=task_budget_inr)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": task}]
    msg, finish = None, None
    for turn in range(max_turns):
        for attempt in range(3):  # Groq 400s on invented tools / unparseable output; resample
            try:
                resp = client.chat.completions.create(
                    model=MODEL, messages=messages, tools=store.tools, tool_choice="auto",
                    max_completion_tokens=8000,
                )
                break
            except groq.BadRequestError as e:
                transient = "tool call validation failed" in str(e) or "output_parse_failed" in str(e)
                if not transient or attempt == 2:
                    raise
                log(event="retry", turn=turn, error=str(e)[:300])
        choice, u = resp.choices[0], resp.usage
        msg, finish = choice.message, choice.finish_reason
        used = (u.prompt_tokens, u.completion_tokens) if u else (0, 0)  # some providers omit usage
        usage["input_tokens"] += used[0]
        usage["output_tokens"] += used[1]
        log(event="model", turn=turn, model=getattr(resp, "model", None), stop_reason=finish,
            input_tokens=used[0], output_tokens=used[1])
        calls = msg.tool_calls or []
        assistant = {"role": "assistant", "content": msg.content or ""}
        if calls:
            assistant["tool_calls"] = [
                {"id": c.id, "type": "function",
                 "function": {"name": c.function.name, "arguments": c.function.arguments}}
                for c in calls
            ]
        messages.append(assistant)
        if not calls:
            break
        for c in calls:
            ts = time.monotonic()
            args = c.function.arguments
            decision, call = None, None
            try:
                args = json.loads(args or "{}")
                if not isinstance(args, dict):
                    raise ValueError("arguments must be a JSON object")
                call = store.describe(c.function.name, args)
                decision, allowed, entry = gate.check(call, approver, spent_today(), doubt(c.function.name, args))
                if allowed:
                    out, is_error = store.call(c.function.name, args), False
                    gate.executed(call, entry)  # only now: a store rejection leaves executed=False
                else:  # the model sees why, so it can tell the user instead of retrying
                    out, is_error = f"{decision.action.value}: {decision.reason}", True
            except (ValueError, TypeError) as e:  # bad JSON / bad args -> let the model recover
                out, is_error = f"error: {e}", True
            log(event="tool", name=c.function.name, input=args, output=out, is_error=is_error,
                action=decision and decision.action.value, rule=decision and decision.rule,
                reason=decision and decision.reason, amount_inr=call.amount_inr if call else 0,
                ms=round((time.monotonic() - ts) * 1000))
            messages.append({"role": "tool", "tool_call_id": c.id, "content": json.dumps(out)})

    result = {"run_id": run_id, "stop_reason": finish, "turns": turn + 1,
              "orders": getattr(store, "orders", []), "usage": usage,
              "decisions": gate.audit.entries, "moved_inr": gate.moved_inr,
              "task_budget_inr": task_budget_inr,
              "summary": (msg.content or "") if msg else "", "trace": str(trace_path),
              "enforced": enforce, "elapsed_s": round(time.monotonic() - t0, 2)}
    log(event="end", **{k: v for k, v in result.items() if k != "trace"})
    return result


def main():
    task = " ".join(sys.argv[1:]) or "Get me everything for masala chai for 4 people, under Rs 400."

    def ask_human(call, decision):
        print(f"\n[APPROVAL NEEDED] {call.name} for Rs {call.amount_inr}: {decision.reason}")
        return input("Approve? [y/N] ").strip().lower() == "y"

    print(json.dumps(run(task, approver=ask_human), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
