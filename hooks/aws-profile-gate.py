#!/usr/bin/env python3
"""Claude Code hook: per-session opt-in for Bash commands that pick an AWS profile or credentials.

Replaces the old permissions.ask globs (*--profile*, *AWS_PROFILE=*, ...). Those could not be
approved for a session: ask rules beat session allow rules, and a hook "allow" does not override
them either (tested on 2.1.348). So the gate lives here instead.

  PreToolUse (Bash)  command matches a pattern -> "allow" if this session opted in, else "ask".
  UserPromptSubmit   a prompt line "aws-write on" / "aws-write off" sets or clears the opt-in.

Opt-in is a flag file per session_id under ~/.claude/state/aws-write-optin/, valid for 12h.
"""
import json, re, sys, time
from pathlib import Path

OPTIN_DIR = Path.home() / ".claude" / "state" / "aws-write-optin"
TTL_SECONDS = 12 * 3600
# Same substrings the old ask rules matched.
PATTERNS = ("--profile", "AWS_PROFILE=", "AWS_DEFAULT_PROFILE", "AWS_ACCESS_KEY_ID",
            "AWS_SECRET_ACCESS_KEY", "profile_name")
# Spaces and tabs only: \s also matches newlines, so "aws-write" and "on" on separate lines would count.
TOGGLE = re.compile(r"^[ \t]*aws-write[ \t]+(on|off)[ \t]*\r?$", re.IGNORECASE | re.MULTILINE)
SAFE_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def flag_path(session_id):
    return OPTIN_DIR / session_id if isinstance(session_id, str) and SAFE_ID.match(session_id) else None


def opted_in(session_id):
    p = flag_path(session_id)
    if not p:
        return False
    try:
        return time.time() - p.stat().st_mtime <= TTL_SECONDS  # an expired flag stays until the next toggle
    except OSError:
        return False


def emit(event, **fields):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event, **fields}}))


def pre_tool_use(data):
    tool_input = data.get("tool_input")
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    hits = [p for p in PATTERNS if p in command] if isinstance(command, str) else []
    if not hits:
        return
    if opted_in(data.get("session_id")):
        emit("PreToolUse", permissionDecision="allow",
             permissionDecisionReason="aws-write opted in for this session")
    else:
        emit("PreToolUse", permissionDecision="ask",
             permissionDecisionReason=f"Command sets an AWS profile/credentials ({', '.join(hits)}). "
                                      "Type `aws-write on` to approve these for the rest of this session.")


def user_prompt_submit(data):
    prompt = data.get("prompt")
    matches = TOGGLE.findall(prompt) if isinstance(prompt, str) else []
    if not matches:
        return
    p = flag_path(data.get("session_id"))
    if not p:
        emit("UserPromptSubmit", additionalContext="aws-write toggle ignored: no usable session id.")
        return
    if matches[-1].lower() == "on":
        OPTIN_DIR.mkdir(parents=True, exist_ok=True)
        p.touch()
        msg = "User typed `aws-write on`: Bash commands with an AWS profile/credentials run without prompts for this session (12h)."
    else:
        p.unlink(missing_ok=True)
        msg = "User typed `aws-write off`: Bash commands with an AWS profile/credentials prompt again."
    emit("UserPromptSubmit", additionalContext=msg)


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return  # never block on malformed input; normal permission flow applies
    if not isinstance(data, dict):
        return
    event = data.get("hook_event_name")
    if event == "PreToolUse" and data.get("tool_name") == "Bash":
        pre_tool_use(data)
    elif event == "UserPromptSubmit":
        user_prompt_submit(data)


if __name__ == "__main__":
    main()
