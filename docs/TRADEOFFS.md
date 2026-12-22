# Key decisions and trade-offs

| Decision | Why | Cost we accept |
|---|---|---|
| Policy in code, after the model, never in the prompt | An injection can't rewrite an `if`; rules become testable and auditable | Edge cases need a code or policy change, not a prompt tweak |
| One `Gate` class shared by the agent loop, the simulator and the benchmark | The three can never disagree about what the policy allows | Changes to the gate affect every surface at once (by design) |
| Task budget can only tighten a mandate | A claimed budget ("I'm authorised for ₹50,000") can never raise a limit | A user who wants more must change their policy, visibly |
| Natural-language budgets read by code, shown, editable, and confirmed when unclear | Deterministic and explainable; when several numbers appear the lowest limit wins | Unusual phrasings fall back to "no budget found" (the policy still applies) |
| "Under ₹400" means ₹399, "up to ₹400" means ₹400 | It is what the words say, and the difference is testable | A pedant's rupee: some people mean 400 either way |
| Small payments in one task count together | Otherwise an agent can split a purchase to avoid being asked | One more interruption on tasks with two separate small orders |
| Control tests kept apart from model accuracy | A scripted attack always "tries", so mixing it in would inflate the score | Two numbers to explain instead of one |
| Block all money moves after a human denial | Stops wear-down by repetition | A legitimately smaller alternative also needs a new task |
| A cart the agent chose itself asks once before checkout | Nobody pays for a basket nobody saw | One extra tap on every open request ("everything for chai"); named items avoid it |
| Questions, greetings and "don't check out" block checkout | Asking isn't buying, and no approval should turn it into buying | A person who meant to buy must say so |
| Request reading by word tables, not a model | Deterministic, testable, can't be talked round | Tied to this catalogue; unfamiliar phrasing asks a person |
| Outcome from the ledger, model words secondary and checked | Users act on what happened, not on what the model says | Two messages on screen; the check can miss odd phrasings or flag a true one |
| Strict scoring on the ledger (items, quantities, order, amount) | "Money moved under the right rule" is not "the right thing happened" | Every money task needs a hand-written expected ledger |
| Guided demos replay recorded model runs through the live gate | Reproducible, free, and honest: the decisions are real, only the model turns are recorded | The recording can't react to a different policy; the UI says when the outcome differs |
| Disputes use scripted turns | Two live models per dispute would burn the free quota and be flaky | Labelled "scripted": it shows the controls, not model negotiation skill |
| Stdlib server, one static page, in-memory state | Nothing to break on a free host; no build step; fast to review | No persistence across restarts (documented 24 h sandbox retention) |
| Visitor cookie instead of accounts | Isolation without collecting personal data | Clearing cookies starts a new sandbox (fine for a demo, not for production) |
| Approval UX experiment wired but off by default | Recruiters and testers see the better card; the experiment starts only with real participants | No experiment data yet, and none is claimed |
| Counterfactual replay for "no gate" numbers | Free and deterministic; the only way to measure a no-gate world safely | Assumes the model would propose the same calls; stated wherever shown |
