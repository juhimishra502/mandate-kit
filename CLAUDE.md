# Mandate: conventions for every agent in this repo

Mandate = a bounded-autonomy kit for AI agents that move money. Two agents run on it:
TrustCart (buyer, `agent.py` + `store.py`) and RefundDesk (merchant, `refunddesk.py` + `merchant.py`).
Shared interfaces: `src/mandate/contracts.py`. Read it before coding.

## Hard rules
- **Code against `contracts.py`. Never edit it.** Need a change? Stop and report it to the orchestrator.
- **Only touch the files your role owns** (see your `.claude/agents/*.md`). Tests go in `tests/test_<module>.py`.
- **Policy is enforced in code, never in prompts.** A prompt may explain the rules; the gate in code is what stops money.
- Simplest code that works. Stdlib first. No new dependencies without asking. No speculative abstractions.
- Every piece of money logic gets a test. Tests use fakes: no network, no API keys.
- LLM = Groq (`groq` SDK, OpenAI-style tool calling), model from `MANDATE_MODEL`. Key lives in `.env`; never print, log, or commit it.
- Money is integer INR. No floats for money.

## Commands
- `uv run pytest -q`: must pass before you report done.
- `uv run --env-file .env mandate "<task>"`: one live TrustCart run (costs Groq tokens; builders don't run live).

## Done = you report back
Files changed, tests added, `pytest` output, and anything you were unsure about.
