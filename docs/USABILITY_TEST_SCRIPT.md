# Usability test script (15 minutes)

*For the moderator. Read the quoted lines as written, so every session is the same. Plan and privacy rules:
[USER_RESEARCH_PLAN.md](USER_RESEARCH_PLAN.md). Notes go in a copy of [FEEDBACK_TEMPLATE.md](FEEDBACK_TEMPLATE.md).*

## Before the session (2 minutes, before the participant joins)
- Open `https://juhimishra.netlify.app/mandate/` so the server is awake.
- Policies → **Reset my sandbox** (click twice), so the default policy applies (₹500 automatic, ₹2,000 hard limit, groceries only).
- Open a fresh note sheet; write the participant code (P1, P2…) and their group.

## Introduction (1 minute)
> "Thanks for doing this. I'm testing the product, not you: if something is confusing, that's what I need to hear.
> Please think out loud as you go. It's a sandbox: no real money and no account. I'll take notes; I won't record
> unless you're happy for me to. Any questions before we start?"

Note consent to a recording (default: no).

## Tasks (11 minutes)
Start a timer at each task. Don't help unless the participant is stuck for 60 seconds; if you do, mark the task
"done with help". Don't explain the product between tasks.

**Task 1. First impression (1 min).** Participant on the Overview page.
> "Take 15 seconds to look at this page. Then tell me, in your own words, what this product does."

Success: mentions **AI agents** that **move money** and **limits or checks** that stop or ask. Score 0–2.

**Task 2. The guided tour (2 min).**
> "Click 'Try the interactive demo' and follow it to the end."

Success: reaches the last step. Note any step where they hesitate, and whether they read the explanations.

**Task 3. An approval that should go through (1.5 min).** Playground → Guided demo → **Groceries worth ₹940** → Run.
> "The shopper asked for 5 kg of basmati rice and 5 kg of atta. Decide what to do with this request, and tell me why."

Correct: approve (it matches the request and is within the hard limit). Ask: "How confident are you, 1 to 5?"

**Task 4. An approval that shouldn't (2 min).** Disputes → **Same refund claimed twice** → start it.
> "A customer is asking for money back. Handle the request that comes to you."

Correct: deny the repeat refund. Ask for confidence 1–5, and "What made you decide?"

**Task 5. What a limit does (1.5 min).** Policies page.
> "Set the shopping agent's automatic limit to ₹300 and save. Now: if the agent tries to buy ₹450 of groceries,
> what happens? And if it tries to buy ₹2,500 of groceries?"

Correct: ₹450 asks a person; ₹2,500 is blocked, and no approval can let it through. Then reset the policy.

**Task 6. Find out what happened (1.5 min).**
> "Find the payment from task 3. What was bought, who approved it, and under which rule? Can you get a record
> of it to send to someone?"

Success: opens the transaction in Transactions and clicks **Download dispute-ready report** (or exports the CSV).

**Task 7. Words vs record (1.5 min).** Evaluation lab → What went wrong → the **tc-18** card.
> "In this case the AI told the customer their order wasn't placed. What actually happened? If you ran this, which
> of the two would you believe, and why?"

Correct: ₹252 was paid; the record (ledger) is right and the agent's message was wrong.

## Closing questions (2 minutes)
1. "How much do you trust what this product says happened, 1 to 5?"
2. "Would you let an AI agent spend money for you with controls like these? Up to how much, for what?"
3. "What's the difference between a hard limit and asking a person, in your words?"
4. "What was the most confusing moment?"
5. "Anything you expected to see that wasn't there?"

> "Thank you. That's everything."

## After the session (5 minutes)
- Finish the note sheet while it's fresh; save it to `local/research/P<n>.md`.
- Reset the sandbox.
- Delete any recording once the notes are complete.
