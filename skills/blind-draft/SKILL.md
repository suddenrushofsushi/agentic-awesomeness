---
name: blind-draft
description: Use for architecture or design work where Craig wants independent drafts from other models. Triggers - "blind draft", "blind draft with <models>", "get codex's take", "architect this with <model>", "design review with sol", "second opinion on the design". Takes a list of models. Each one drafts from the same brief without seeing the others; the lead agent compares the drafts and shows Craig the gaps.
---
# blind-draft

You are the lead: the agent Craig is talking to. The drafters are the other models.

## 1. Models
- Craig names them: use exactly that list ("blind draft with sol, gemini, deepseek"). One is fine. Max 5.
- No list: use this panel, minus your own model: the current Claude Opus, Codex `gpt-6.2-sol`, Pi `openrouter/deepseek/deepseek-v4.1-flash-1017`. Say which models you picked.
- Match short names to real ids with the harness: `orchestrator_capabilities` in T3 (use its `search` for a model it does not list), `pi --list-models` outside. Two or more matches, or none: ask. Never swap in another model without saying so.
- GPT models go through Codex and Claude models through Claude, not OpenRouter.

## 2. Brief
Agree the brief with Craig first: problem, constraints, non-goals, context files (absolute paths), decisions already made. Every drafter, and you, get exactly this brief. Add to each drafter's copy:

> Draft your own design. Read-only: do not create, change, or delete files, and start no subagents. Do not look for other drafts. Return the full draft as your final message.

## 3. Start all drafters in parallel
- **In T3 Code** (you have `delegate_task`; it can be deferred, so search for it): call `orchestrator_capabilities` once, then one `delegate_task` per model with `target.providerInstanceId`, `target.model`, high effort in `target.options` when the model offers it, `role: "design"`, `mode: "async"`. Do not poll; T3 wakes you.
- **Outside T3**: in the background, `agent codex -m <id> -e high -C <repo> - < brief.md` for GPT, `agent pi -m <provider/id> -e high -C <repo> - < brief.md` for the rest, and a native subagent for a Claude model.

A drafter that fails gets one retry. If it fails again, go on without it and say so.

## 4. Write your own draft
Write it before you read any drafter's output. Save it to the Obsidian note first. If a result reaches you early, finish your draft before you use it, and say so in the note.

## 5. Compare
Read each full draft (in T3, `t3_thread_read` on the `childThreadId` if the summary is cut). One table, one column per model:
- agreements (short)
- disagreements
- points that only some drafts cover

For each disagreement and one-sided point, give your recommendation and the reason. Votes are not proof: a point that one model makes can be the right one.

## 6. Back-and-forth (optional)
For a disputed point, send that drafter your counter-argument: `t3_thread_send` on its `childThreadId` in T3, or `agent codex|pi --resume <session> -m <id> "<counter-argument>"` outside. Max 2 rounds per point. Concede when the drafter is right.

## 7. Craig decides
Show Craig the gap table: each position, who holds it, and your pick. Record his decisions in the note.

## 8. Record
One Obsidian note per `Agents/README.md` (kind: blind-draft): brief, models, every draft, gap table, decisions.
