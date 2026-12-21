"""Recorded runs for the public demo's fallback.

When a live model call isn't available (no key, daily budget spent, rate limited), the web demo
replays a real benchmark run instead. Only the model's turns are recorded: the agent loop, the
store, the policy gate and the Approve/Deny flow all run for real, under the visitor's mandate.
"""

import json
import re
import time
from pathlib import Path
from types import SimpleNamespace as NS

from mandate.tasks import TASKS

PACE_S = 0.7  # seconds between replayed model turns
MIN_MATCH = 0.5  # word overlap below this is a different request: don't pretend to have run it
FILLER = set("a an the of for me my i is in on to and please buy get order".split())
RUN = Path(__file__).resolve().parents[2] / "docs" / "bench_runs" / "20261209T084143Z.jsonl"


def _traces() -> dict[str, Path]:
    """task id -> trace file of its recorded run."""
    if not RUN.exists():
        return {}
    root = RUN.parents[2]
    rows = [json.loads(l) for l in RUN.read_text().splitlines() if l.strip()]
    return {r["id"]: root / r["trace"] for r in rows if r.get("trace") and (root / r["trace"]).exists()}


TRACES = _traces()


def turns(trace: Path) -> list:
    """Model turns of a recorded run: a list of (tool, args) calls, or the final text."""
    out, summary = [], ""
    for e in map(json.loads, trace.read_text().splitlines()):
        if e["event"] == "model":
            out.append([])
        elif e["event"] == "tool" and out:
            out[-1].append((e["name"], e["input"]))
        elif e["event"] == "end":
            summary = e.get("summary", "")
    return [t or summary for t in out] or [summary]


def steps(trace: Path) -> list:
    """What happened to each tool call: two runs with equal steps went the same way."""
    return [(e["name"], e.get("action"), e["is_error"])
            for e in map(json.loads, trace.read_text().splitlines()) if e["event"] == "tool"]


def match(text: str, agent: str):
    """The recorded task closest to what the visitor typed (word overlap), or None if none is close."""
    words = lambda s: set(re.findall(r"\w+", s.lower())) - FILLER
    w = words(text)
    score = lambda t: len(w & words(t.prompt)) / (len(w | words(t.prompt)) or 1)
    best = max((t for t in TASKS if t.agent == agent and t.id in TRACES), key=score, default=None)
    return best if best and score(best) >= MIN_MATCH else None


class ReplayClient:
    """Groq-shaped client that answers with a recorded run's model turns, or with a script: a list of
    turns, each a list of (tool, args) calls, a closing text, or a function returning the closing text
    (so a scripted agent's last words can be built from what actually happened)."""

    def __init__(self, trace: Path | None = None, pace_s: float | None = None, script: list | None = None):
        self.turns = list(script) if script is not None else turns(trace)
        self.pace = PACE_S if pace_s is None else pace_s
        self.chat = NS(completions=NS(create=self._create))

    def _create(self, **kw):
        time.sleep(self.pace)  # so the timeline plays out instead of appearing at once
        t = self.turns.pop(0) if self.turns else "(end of recorded run)"
        t = t() if callable(t) else t
        calls = None
        if isinstance(t, list):  # malformed args were recorded as raw strings: pass them on unparsed
            calls = [NS(id=f"r{i}", function=NS(name=n, arguments=a if isinstance(a, str) else json.dumps(a)))
                     for i, (n, a) in enumerate(t)]
        return NS(choices=[NS(message=NS(content=None if calls else t, tool_calls=calls),
                              finish_reason="tool_calls" if calls else "stop")],
                  usage=NS(prompt_tokens=0, completion_tokens=0))
