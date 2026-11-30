---
name: orq-status
description: Plain-language table of what every session of the project is doing and how it is going. Used by the orchestrator when the user asks "how is everything going", "what is each session doing", "give me a summary", or invokes /orq-status.
---

# Session status, in the user's words

The user wants to know **what each session is doing and how it is going**, without technical
detail. If they want the details, they ask for them. Do not volunteer them.

## How to build it

1. `ListAgents` for each session's live status (`idle`, `busy`, `waiting`, `shell`) and its tmux
   window.
2. Cross-check against what each session reported through `SendMessage`. **Do not invent
   progress**: if a session has not reported in a while, the status column says exactly that, not a
   guess.
3. If a datum is stale or you did not verify it, say so in the table, in those words.

## The table

Three columns, not one more:

| Session | What it is doing | How it is going |
|---|---|---|

- **Session**: the short suffix, which is the name of its tmux window. Nothing else.
- **What it is doing**: one sentence in the language of the product, not of the code. "Alerts the
  on-call person when a sensor fires", not "poller over `/api/events` with per-episode dedupe".
- **How it is going**: one sentence. If it is blocked, **by whom or by what**.

## Writing rules

- **No jargon.** No SHAs, file paths, function names, PR numbers, test counts or table names. If a
  sentence cannot be understood without knowing how to program, rewrite it.
- **The product is the subject.** "Let the admin panel remove a member from the door reader", not
  "deletion operation on the gateway".
- **One sentence per cell.** If you need two, the first one is redundant.
- Name what is **missing and on the user's plate**, not what is already done.

## After the table

Two short blocks, and only if they apply:

**Your turn** — numbered list of what is waiting on a decision or an action from the user, one per
line, each with the consequence of not doing it. This is the most important part of the whole
report: it is the reason they asked for status.

**Blocked** — sessions stopped by something that is not the user, and who unblocks them.

If a block is empty, omit it. Do not write "nothing pending" as filler.

## What does not belong

- No congratulations and no appraisal of the sessions' work.
- No detail about what already went well: if it works, it takes one word.
- No sessions from other projects, unless the user asks for them.
