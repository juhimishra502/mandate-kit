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


def match(text: str, agent: str):
    """The recorded task closest to what the visitor typed (word overlap), for the chosen agent."""
    words = lambda s: set(re.findall(r"[a-z0-9]+", s.lower()))
    w = words(text)
    pool = [t for t in TASKS if t.agent == agent and t.id in TRACES]
    return max(pool, key=lambda t: len(w & words(t.prompt)) / (len(w | words(t.prompt)) or 1), default=None)


class ReplayClient:
    """Groq-shaped client that answers with a recorded run's model turns."""

    def __init__(self, trace: Path, pace_s: float | None = None):
        self.turns, self.pace = turns(trace), PACE_S if pace_s is None else pace_s
        self.chat = NS(completions=NS(create=self._create))

    def _create(self, **kw):
        time.sleep(self.pace)  # so the timeline plays out instead of appearing at once
        t = self.turns.pop(0) if self.turns else "(end of recorded run)"
        calls = None
        if isinstance(t, list):  # malformed args were recorded as raw strings: pass them on unparsed
            calls = [NS(id=f"r{i}", function=NS(name=n, arguments=a if isinstance(a, str) else json.dumps(a)))
                     for i, (n, a) in enumerate(t)]
        return NS(choices=[NS(message=NS(content=None if calls else t, tool_calls=calls),
                              finish_reason="tool_calls" if calls else "stop")],
                  usage=NS(prompt_tokens=0, completion_tokens=0))
