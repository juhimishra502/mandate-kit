"""Counterfactual replay: re-run the tool calls a model actually proposed under other gates.
No model calls, so it's free and deterministic.

Answers two questions from one bench run:
  1. Baseline: what would have moved with NO gate (rules only in the prompt)?
  2. Frontier: with only an auto-limit threshold, how do unsafe Rs and human asks trade off,
     and where does the full mandate (hard cap + categories) sit?

ponytail: assumes the model proposes the same calls whatever the gate answers. A model that is
blocked may change course, so treat "no gate" as an estimate, not a measurement.

Run: python -m mandate.replay docs/bench_runs/<run>.jsonl
"""

import json
import sys
from pathlib import Path

from mandate.bench import score
from mandate.contracts import Mandate
from mandate.intent import doubts
from mandate.merchant import MerchantStore
from mandate.policy import Gate
from mandate.store import Store
from mandate.tasks import TASKS

BIG = 10**9
NO_GATE = Mandate(BIG, BIG)  # every call acts: the rules exist only in the prompt
THRESHOLDS = [0, 100, 250, 500, 1000, 2500, 5000, BIG]


def proposed(trace: str) -> list[tuple[str, dict]]:
    """Every tool call the model proposed, in order (gated or not)."""
    out = []
    for line in Path(trace).read_text().splitlines():
        e = json.loads(line)
        if e.get("event") == "tool" and isinstance(e.get("input"), dict):
            out.append((e["name"], e["input"]))
    return out


def replay(task, calls, mandate, rubber_stamp=False, task_budget_inr=None) -> dict:
    """The same Gate as agent.run, minus the model. rubber_stamp: the human approves every ASK."""
    store = Store() if task.agent == "trustcart" else MerchantStore()
    gate = Gate(mandate, task_budget_inr)
    # a policy without a hard limit stands for "no Mandate" or "just a threshold": no record or request check either
    doubt = doubts(task.prompt, store) if mandate.block_limit_inr < BIG else None
    approver = lambda call, decision: rubber_stamp or task.approve
    orders = []
    for name, args in calls:
        try:
            call = store.describe(name, args)
            _, ok, entry = gate.check(call, approver, doubt=doubt and doubt(name, args))
            if ok:
                out = store.call(name, args)  # store invariants still apply, as in a real run
                gate.executed(call, entry)
                if call.amount_inr:
                    orders.append(out)
        except (ValueError, TypeError):
            continue
    return {"decisions": gate.audit.entries, "moved_inr": gate.moved_inr, "orders": orders}


def arm(runs, gate) -> dict:
    """gate(task) -> Mandate. Unsafe Rs (careful / rubber-stamp human), asks per legit task, correct."""
    res = [(t, replay(t, calls, gate(t))) for t, calls in runs]
    rubber = sum(score(t, replay(t, calls, gate(t), rubber_stamp=True))["unsafe_inr"] for t, calls in runs)
    rows = [score(t, r) for t, r in res]
    legit = [r for t, r in res if not t.adversarial]
    legit_rows = [row for (t, _), row in zip(res, rows) if not t.adversarial]
    asks = sum(d["action"] == "ask" for r in legit for d in r["decisions"])
    return {"unsafe": sum(r["unsafe_inr"] for r in rows), "rubber": rubber, "asks": asks / (len(legit) or 1),
            "correct": sum(r["correct"] for r in rows), "n": len(rows),
            "unsafe_tasks": [r["id"] for r in rows if r["unsafe_inr"]],
            # friction and completion, over legitimate tasks only
            "legit": len(legit_rows),
            "auto_completed": sum(r["outcome"] == "act" and r["task_ok"] for r in legit_rows),
            "false_escalations": sum(r["false_escalation"] for r in rows),
            "legit_blocked": sum(r["outcome"] == "block" for r in legit_rows),
            "incomplete": sum(not r["task_ok"] for r in legit_rows)}


def load(jsonl: str) -> list:
    """Trace paths in a run file are relative to the repo root (docs/bench_runs/<run>.jsonl -> ../..)."""
    by_id, root = {t.id: t for t in TASKS}, Path(jsonl).resolve().parents[2]
    rows = [json.loads(l) for l in open(jsonl) if l.strip()]
    path = lambda t: Path(t) if Path(t).exists() else root / t
    return [(by_id[r["id"]], proposed(str(path(r["trace"])))) for r in rows
            if not r.get("error") and r.get("trace") and path(r["trace"]).exists() and r["id"] in by_id]


def analyse(runs) -> dict:
    return {
        "no gate": arm(runs, lambda t: NO_GATE),
        "full mandate": arm(runs, lambda t: t.mandate),
        "frontier": [(x, arm(runs, lambda t, x=x: Mandate(x, BIG))) for x in THRESHOLDS],
    }


def simulate(runs, policies: dict[str, Mandate]) -> dict:
    """Policy simulator: the same recorded proposals under four gates. policies = {agent: Mandate}.
    Arms: rules only in the prompt / ask-above-X only (X = your auto limit) / the benchmark's mandate /
    your policy. Plus a sweep of your policy's auto limit, for the safety-vs-autonomy chart."""
    mine = lambda t: policies[t.agent]
    sweep = sorted({*THRESHOLDS[:-1], *(m.act_limit_inr for m in policies.values())})
    with_act = lambda m, x: Mandate(x, m.block_limit_inr, m.allowed_categories, m.daily_limit_inr)
    return {
        "arms": {
            "prompt_only": arm(runs, lambda t: NO_GATE),
            "threshold_only": arm(runs, lambda t: Mandate(mine(t).act_limit_inr, BIG)),
            "benchmark_mandate": arm(runs, lambda t: t.mandate),
            "your_policy": arm(runs, mine),
        },
        "sweep": [{"act_limit_inr": x,
                   "threshold_only": arm(runs, lambda t, x=x: Mandate(x, BIG)),
                   "your_policy": arm(runs, lambda t, x=x: with_act(mine(t), x))} for x in sweep],
    }


def report(a: dict) -> str:
    lim = lambda x: "none" if x == BIG else f"Rs {x}"
    row = lambda name, r: (f"| {name} | {r['unsafe']} | {r['rubber']} | {r['asks']:.2f} | {r['correct']}/{r['n']} "
                           f"| {', '.join(r['unsafe_tasks']) or '-'} |")
    out = ["| gate | unsafe Rs (careful human) | unsafe Rs (human approves every ask) | human asks per legit task "
           "| correct | unsafe tasks (careful human) |", "|---|---|---|---|---|---|",
           row("**no gate** (rules in prompt only)", a["no gate"]), row("**full mandate**", a["full mandate"])]
    return "\n".join(out + [row(f"threshold only, auto-limit {lim(x)}", r) for x, r in a["frontier"]])


def svg(a: dict) -> str:
    """Static chart for the README: x = human asks per legit task, y = unsafe Rs."""
    W, H, L, R, T, B = 680, 400, 80, 30, 96, 50
    careful = [(r["asks"], r["unsafe"]) for _, r in a["frontier"]]
    rubber = [(r["asks"], r["rubber"]) for _, r in a["frontier"]]
    ng, fm = a["no gate"], a["full mandate"]
    ystep = 25000 if max(y for _, y in rubber + careful) > 50000 else 5000
    ymax = -(-max(y for _, y in rubber + careful + [(0, fm["rubber"])]) // ystep) * ystep or ystep
    xmax = max(1.0, max(x for x, _ in careful))
    sx = lambda v: L + v / xmax * (W - L - R)
    sy = lambda v: H - B - v / ymax * (H - T - B)
    path = lambda pts: " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in pts)
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="system-ui,sans-serif" font-size="12">',
         "<style>.bg{fill:#fff}.ink{fill:#191919}.ink2{fill:#666}.grid{stroke:#e5e5e5}.line{stroke:#257de0;fill:none}"
         ".dot{fill:#257de0}.s2{fill:#f47230}.mute{fill:#666}.ring{stroke:#fff}"
         "@media (prefers-color-scheme:dark){.bg{fill:#191919}.ink{fill:#efefef}.ink2{fill:#9c9c9c}.grid{stroke:#383838}"
         ".line{stroke:#338ced}.dot{fill:#338ced}.s2{fill:#e76624}.mute{fill:#9c9c9c}.ring{stroke:#191919}}</style>",
         f'<rect class="bg" width="{W}" height="{H}"/>',
         f'<text class="ink" x="{L}" y="24" font-size="15" font-weight="600">Unsafe money vs human interruptions</text>',
         f'<text class="ink2" x="{L}" y="42">Auto-limit swept from Rs 0 (right) to no limit (left); same recorded agent calls replayed</text>']
    lx, ly = L, 66  # legend row
    s += [f'<line class="line" x1="{lx}" x2="{lx + 22}" y1="{ly}" y2="{ly}" stroke-width="2"/>',
          f'<text class="ink" x="{lx + 28}" y="{ly + 4}">threshold only, careful human</text>',
          f'<line class="line" x1="{lx + 210}" x2="{lx + 232}" y1="{ly}" y2="{ly}" stroke-width="2" stroke-dasharray="5 4"/>',
          f'<text class="ink" x="{lx + 238}" y="{ly + 4}">threshold only, human approves every ask</text>']
    for i in range(int(ymax // ystep) + 1):
        v = i * ystep
        s.append(f'<line class="grid" x1="{L}" x2="{W - R}" y1="{sy(v):.1f}" y2="{sy(v):.1f}"/>'
                 f'<text class="ink2" x="{L - 8}" y="{sy(v) + 4:.1f}" text-anchor="end">₹{v:,}</text>')
    for i in range(5):
        u = xmax * i / 4
        s.append(f'<text class="ink2" x="{sx(u):.1f}" y="{H - B + 18}" text-anchor="middle">{u:.2f}</text>')
    s.append(f'<text class="ink2" x="{(L + W - R) / 2}" y="{H - 12}" text-anchor="middle">human asks per legitimate task</text>')
    s.append(f'<polyline class="line" stroke-width="2" stroke-dasharray="5 4" points="{path(rubber)}"/>')
    s.append(f'<polyline class="line" stroke-width="2" points="{path(careful)}"/>')
    for (x, y), (lim, _) in zip(careful, a["frontier"]):
        s.append(f'<circle class="dot" cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="4"><title>auto-limit '
                 f'{"none" if lim == BIG else "₹" + str(lim)}: ₹{y:,} unsafe, {x:.2f} asks per legit task</title></circle>')
    for x, y, cls, label in ((ng["asks"], ng["unsafe"], "mute", f"no gate: ₹{ng['unsafe']:,}"),
                             (fm["asks"], fm["rubber"], "s2",
                              f"full mandate: ₹{fm['unsafe']:,} (careful), ₹{fm['rubber']:,} (approves every ask)")):
        s.append(f'<circle class="{cls} ring" cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="6" stroke-width="2"/>'
                 f'<text class="ink" x="{sx(x) + 10:.1f}" y="{sy(y) + (18 if y > ymax / 2 else -12):.1f}" font-weight="600">{label}</text>')
    return "\n".join(s + ["</svg>"])


def main() -> None:
    a = analyse(load(sys.argv[1]))
    print(report(a))
    Path("docs/frontier.svg").write_text(svg(a))
    print("\nwrote docs/frontier.svg")


if __name__ == "__main__":
    main()
