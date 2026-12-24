# agentic-awesomeness

Claude Code (in the Claude Desktop Code tab) is the one place you work. From there it drives OpenAI Codex CLI and the [pi coding agent](https://pi.dev) as headless workers. It can hand them tasks, run the same prompt across many models, get a blind second opinion on a design, and send every Claude-written change through a Codex review before any push. Everything runs on your Mac. Only the model API calls leave it.

## Pieces

| path | what it does |
|---|---|
| `bin/agent` | One wrapper: `agent codex`, `agent pi`, `agent review`, `agent stamp`. Read-only unless `--write`. Prints only the final answer; saves prompt, raw events, answer, and metadata in a unique folder under `~/.agent-runs/`. |
| `hooks/aws-profile-gate.py` | Claude Code `PreToolUse` and `UserPromptSubmit` hook. Asks before a Bash command that names an AWS profile or credentials, until you type `aws-write on` for that session (12 h). |
| `hooks/push-gate.py` | Claude Code `PreToolUse` hook. Blocks Claude's `git push` unless the tip of each pushed ref has a review stamp. |
| `skills/delegate` | Hand a task to Codex or pi in a folder Claude controls, review the result, land it. |
| `skills/bakeoff` | Same prompt to many models, results side by side. |
| `skills/blind-draft` | A list of models each drafts a design from the same brief without seeing the others; the lead agent compares them. |
| `skills/review-gate` | Another vendor's model reviews the branch before it ships (T3 Code `delegate_task`, or `agent review`); P0/P1 get fixed without asking; max 5 rounds. |
| `tests/smoke.sh` | Offline checks for the gate and stamps, one live prompt per agent, `--review` for one real review. |

```
agent codex  [-m MODEL] [-e EFFORT] [-C DIR] [--write] [--resume ID] PROMPT|-
agent pi     [-m PROVIDER/ID] [-e THINKING] [-C DIR] [--write] [--resume ID] PROMPT|-
agent review [-m MODEL] [-e EFFORT] [-C DIR] [--base REF | --uncommitted] [PROMPT]
agent stamp  [-C DIR] --by claude|craig --note TEXT
```

## Why CLIs and not MCP servers

Codex CLI 0.155 no longer ships `codex mcp-server`. Hermes Agent's MCP mode exposes messaging conversations, not task runs. pi has no MCP server. Claude Code already runs CLIs in the background and gets a notice when each one ends, so a thin wrapper is less code than three servers and has no tool-call timeout.

## Models

| job | harness | default model |
|---|---|---|
| delegated code work | `agent codex` | `gpt-6.1-sol` |
| design back-and-forth | `agent codex` | `gpt-6.1-sol` high |
| blind drafts | T3 Code `delegate_task`, or `agent codex` and `agent pi` | the panel in `skills/blind-draft`, or the models Craig names |
| pre-push review | `agent review` (`codex review`) | `gpt-6.2-sol` high. Set by `REVIEW_MODEL` in `bin/agent`. |
| second reviewer, complex diffs (800+ lines or 15+ files) | `agent review` (pi, in parallel) | `openrouter/deepseek/deepseek-v4.1-flash-1017` high. Set by `COMPLEX_*` in `bin/agent`. Retries an empty answer once. Fails open. |
| local models | `agent pi` | oMLX `Qwen4-35B-A3B-oQ8e-mtp` |
| open-weight models | `agent pi -m openrouter/<id>` | any OpenRouter model |
| Claude models | Claude Code subagents | per call |

## Rules the setup enforces

- **Claude owns git.** Claude creates worktrees and branches, commits, and pushes. Workers only read and edit inside the folder they get. `agent` prepends these rules to every task.
- **Codex** runs in its sandbox: `read-only`, or `workspace-write` with network on for `--write`.
- **pi** read-only mode is a tool allowlist (`read,grep,find,ls,evaluate`, no MCP tools). With `--write` pi has no path sandbox, so Claude checks the main tree for stray edits after each pi job.
- **Cross-family review.** Claude-written code goes to a Codex review before the first push (the review-gate skill). Code written only by Codex or pi goes to Claude, who then runs `agent stamp --by claude`.
- **After the first push** the PR reviewer (CodeRabbit here) re-reviews every push. Claude never stamps its own code, fixes included. Each fix gets a delta review: `agent review --base origin/<branch>`.
- **Every review** also applies the `ponytail-review` lens: over-engineering comes back as `[P3]`, which never blocks. The review prompt tells the reviewer to skip Bugbot. In Codex, Bugbot is only a same-model subagent, and `codex review` has no subagent tools.
- **Review stamps** live in `<git-common-dir>/agent-review/<sha>`. `agent review` stamps HEAD only when the review has no `[P0]` or `[P1]` finding. In a T3 Code thread, `agent stamp --by t3 --thread <childThreadId>` reads a `delegate_task` review from T3 and stamps HEAD by the same rule. An overruled P0/P1 is stamped with `agent stamp --by craig --note ...`. The gate checks the tip of each pushed ref (HEAD, or each refspec source). A stamp covers the whole reviewed diff from the base to that commit, so commits below it need no stamp of their own. The gate blocks `--all`, `--tags`, `--mirror`, and refs it cannot resolve. A new commit needs a new stamp. The gate only stops Claude Code; pushes from your own terminal are not touched. `AGENT_REVIEW_SKIP=1 git push` bypasses it; the prefix must sit on the push itself.

## Install

Needs: Claude Code, Codex CLI (logged in), pi 0.86+ with the `pi-mcp-adapter` extension, python3. oMLX is optional, for local models.

```bash
git clone git@github.com:suddenrushofsushi/agentic-awesomeness.git ~/github/agentic-awesomeness
ln -s ~/github/agentic-awesomeness/bin/agent ~/.local/bin/agent
for d in ~/.claude/skills ~/.agents/skills; do for s in delegate bakeoff blind-draft review-gate; do ln -s ~/github/agentic-awesomeness/skills/$s $d/$s; done; done
```

Add the gate to `hooks.PreToolUse` in `~/.claude/settings.json`:

```json
{ "matcher": "Bash", "hooks": [ { "type": "command", "command": "~/github/agentic-awesomeness/hooks/push-gate.py", "timeout": 10 } ] }
```

Then run `tests/smoke.sh` (add `--review` for one real Codex review).

Environment overrides: `CODEX_BIN` (default: the ChatGPT app's `Contents/Resources/codex-cli/bin/codex`, then the older `Contents/Resources/codex`, then `codex` on PATH), `AGENT_RUNS` (default `~/.agent-runs`).

pi on oMLX, in `~/.pi/agent/models.json`:

```json
{ "providers": { "omlx": {
  "baseUrl": "http://localhost:11800/v1",
  "api": "openai-completions",
  "apiKey": "!python3 -c 'import json;print(json.load(open(\"<home>/.omlx/settings.json\"))[\"auth\"][\"api_key\"])'",
  "models": [ { "id": "Qwen4-35B-A3B-oQ8e-mtp", "reasoning": true } ] } } }
```

The OpenRouter key goes in `~/.pi/agent/auth.json`. The skills write run notes to an Obsidian vault through an Obsidian MCP server (`Agents/Runs/`). Without one, the reports stay in chat and `~/.agent-runs/`.

## Scheduled runs

Use Claude Desktop scheduled tasks. They run on your Mac with your local MCP servers and files. The app must be open; a run that was missed fires at the next launch. Cloud Routines run on Anthropic machines and cannot reach local MCP servers or files.

## Traps

- `pi -p` waits for stdin when stdin is open. `agent` closes it.
- `codex exec resume` takes no `-s` or `-C`. `agent` uses `-c sandbox_mode=...` and the working folder.
- `codex review` writes findings to stdout and its transcript to stderr. `agent review` keeps them apart.
- `codex review` rejects `--base` together with custom instructions. `agent review` names the base inside the prompt instead (`git diff <base>...HEAD`).
- The ChatGPT app moves its Codex binary between releases. Since 2026-09-30 it lives at `Contents/Resources/codex-cli/bin/codex`, a launcher that follows symlinks, with `codex-code-mode-host` beside it. Older builds kept a bare `Contents/Resources/codex` that looked for the host next to the path it was started from, so a symlink made shell tools fail closed. After an app update, relink `/usr/local/bin/codex` if you use it.
- "Selected model is at capacity" is an OpenAI `server_overloaded` error. It is transient: retry, or use the backup model.
- oMLX defaults to port 8000, which docker compose web stacks also like. Move it (`server.port` in `~/.omlx/settings.json`).

## Legacy

`legacy/buzz/` holds the first version: a local [Buzz](https://github.com/block/buzz) chat workspace with the harnesses as bots that talk to each other. Retired 2026-09-23 because the local Buzz stack was unstable. Its README still documents that setup.

## License

MIT
