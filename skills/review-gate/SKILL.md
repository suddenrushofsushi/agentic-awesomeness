---
name: review-gate
description: Use before any git push of code that an agent wrote, and whenever the push gate blocks a push. Another vendor's model reviews the branch (T3 Code delegate_task inside T3, `agent review` outside), the lead agent fixes every valid finding including P0 and P1, loops up to 5 rounds, then waits for Craig's go. Triggers - "review gate", "review before push", "luna review" (old name), "Push blocked" from the gate.
---
# review-gate

The push gate (`hooks/push-gate.py` and `hooks/pre-push` in agentic-awesomeness) blocks an agent's `git push` until the tip of each pushed ref has a review stamp. A stamp covers the whole reviewed diff from the base to that commit. A new commit needs a new stamp.

## Who reviews
- The reviewer comes from a vendor that did not write the code. You never review or stamp your own code, fixes included (Craig, 2026-11-30).
- Claude wrote it, or the branch is mixed: Codex `gpt-6.2-sol`, high effort. Codex or pi wrote it: the current Claude Opus, high effort.
- Complex diff (800+ changed lines or 15+ files): also Pi `openrouter/deepseek/deepseek-v4.1-flash-1017`, high effort, in parallel. Same defect from both: handle it once. If this second reviewer fails twice, go on with the first and say so.
- Craig named models: use those.

## Steps
1. **Commit first.** All work is committed and the working tree is clean. Run the repo's checks. Base is the branch the PR will target: `git fetch`, then `origin/<pr-base>`. After the first push, a fix needs only a delta review: base `origin/<branch>`.
2. **Review** (below).
3. **Triage every finding against the code.** The reviewer can be wrong.
   - Valid P0 or P1: fix it now, in a new commit. Prove the fix (a failing test or repro that now passes). Do not ask Craig first.
   - Valid P2 or P3: fix it when the fix is small, else list it as open.
   - Invalid, any level: write the evidence (`file:line`, test, or output). For a P0 or P1, the next round's reviewer must accept that evidence. You cannot dismiss it alone.
4. **Loop** while a P0 or P1 is open or HEAD has no stamp. Max 5 rounds. Each round is a fresh review.
5. **Stop and ask Craig about a P0 or P1 only when** one of these is true:
   - the reviewer still holds it after round 5
   - the fix changes the agreed behavior or scope, or grows the PR a lot
   - the fix touches a migration, infra, shared state, or production
   Give him the finding, both positions, and your pick. If he overrules it: `agent stamp -C <repo> --by craig --note "Craig overruled [P1] <finding>: <his reason>"`, only after he says so in chat.
6. **Report.** Fixed (one line each, P0/P1 first), disputed and withdrawn, held for Craig, still open. Then wait.
7. **Push on Craig's go only.** If he asked up front to push, open the PR, "full stop", or "full send", that was the go: push as soon as HEAD is stamped. Read the pr-notes skill if it exists, open the PR, then watch it with babysit-pr. Never merge, unless Craig said "full send": then follow the full-send skill's merge gate and merge step exactly, including its check of the reviewed SHA.

## Review in T3 Code
You are in T3 when you have `delegate_task`. It can be deferred, so search for it. Call `orchestrator_capabilities` once first.

One `delegate_task` per reviewer: `role: "review"`, `isolation: "shared"`, `mode: "async"`, the reviewer's `target`. Do not poll, and do not edit files until every reviewer is done. A new round is a new `delegate_task`, never a `t3_thread_send`. Send this brief with real values:

```
Review only. Do not create, change, or delete files, commit, push, post anywhere, or start subagents.
Repo: <absolute path>
Commit under review: <full HEAD sha>
Diff: git diff <base sha>...<full HEAD sha>
Intent: <1-2 sentences>. Out of scope: <scope>.
Checks: <what ran, result>
Earlier rounds: <each finding: fixed in <sha>, or disputed with evidence; "none" in round 1>

Read the surrounding code. Find real bugs, broken callers, and mismatches with the intent.
Tag every open finding: [P0] breaks production or loses data, [P1] a real bug that users or callers will hit, [P2] should fix, [P3] nit.
Flag over-engineering (speculative abstractions, reinvented stdlib, unneeded dependencies) as [P3].
Format: [P1] path:line: problem. Fix: one line.
For each earlier finding say "resolved", "withdrawn", or report it again as an open finding. Use a [P0] or [P1] tag only for a finding that is open now.
If there are no findings, say "No findings".
End with this line, exactly: REVIEWED <full HEAD sha>
```

Then stamp with every reviewer's `childThreadId`:

`agent stamp -C <repo> --by t3 --thread <childThreadId> [--thread <childThreadId>]`

The command reads each review from T3 itself. It refuses when the review is unfinished, is for another commit, or has an open P0 or P1. A refusal is a result, not an obstacle: fix the cause. Never use `--by claude` or `--by craig` to get past it.

## Review outside T3
`agent review -C <repo> --base <base>`, in the background when the diff is large. It runs Sol, adds the second reviewer on complex diffs, and stamps HEAD when no P0 or P1 is open. Its models are set at the top of `bin/agent`. Pass earlier fixes and disputes as the prompt. Code that only Codex or pi wrote: Claude reviews it, then `agent stamp -C <repo> --by claude --note "<what you checked>"`.

Bypass: `AGENT_REVIEW_SKIP=1 git push`, only when Craig says to skip review.
