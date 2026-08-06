#!/bin/bash
# PreToolUse hook: block banned shell commands and tell the agent what to do instead.
#
# A rule registry, not a single-purpose blocker. Shared plumbing parses the agent's
# shell command into individual invocations (handling chaining, wrappers, env prefixes
# and absolute paths); each rule inspects one invocation and returns a deny reason.
#
# Current rules:
#   rm -rf            → use `trash` (macOS Trash is recoverable)
#   blind git staging → stage explicit paths and read `git diff --staged`
#
# To add a rule: write a `rule_*(base, args) -> str | None` function and append it to
# RULES. Add cases to command-blocker.test.sh first — red before green.
#
# Works with both GitHub Copilot CLI (camelCase `preToolUse`) and Claude Code
# (PascalCase `PreToolUse`) payloads. Reads the hook JSON on stdin and writes a deny
# decision in both dialects.
#
# Always exits 0: Copilot treats a non-zero exit from a preToolUse command hook
# as a deny, so a crash here must not block unrelated tool calls. That guarantee
# covers runtime errors only — a *syntax* error stops bash before `exit 0` is ever
# reached and denies every shell command on the machine. Two consequences:
#
#   1. The Python payload below is assigned inside single quotes, so it must not
#      contain a literal apostrophe. Use \x27 in regexes and double-quoted strings.
#   2. Run the test suite (it syntax-checks this file first) before saving an edit.
#
# Test: bash command-blocker.test.sh

PY='
import json
import os
import re
import shlex
import sys

SEPARATORS = {";", "&&", "||", "|", "&", "(", ")", "{", "}", "|&"}
# Commands that run another command, so the command after them is still a command.
WRAPPERS = {
    "sudo", "doas", "env", "xargs", "time", "nohup", "command",
    "nice", "ionice", "stdbuf", "setsid", "builtin", "exec",
}
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
SHELL_TOOLS = {"bash", "sh", "shell", "zsh", "run_command", "execute_shell_command"}
# `<<EOF`, `<<-EOF`, `<< "EOF"`, `<<'EOF'` — but not the `<<<` here-string.
# \x27 is an apostrophe: this Python source cannot contain a literal one (see header).
HEREDOC_START = re.compile(r"(?<!<)<<(?!<)(-?)\s*(?:\x27([^\x27]*)\x27|\"([^\"]*)\"|([A-Za-z_][\w.-]*))")


# ── payload handling ───────────────────────────────────────────────────────

def extract_command(payload):
    args = payload.get("toolArgs")
    if args is None:
        args = payload.get("tool_input")
    if args is None:
        args = payload.get("toolInput")
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except Exception:
            return args
    if isinstance(args, dict):
        for key in ("command", "cmd", "script"):
            value = args.get(key)
            if isinstance(value, str):
                return value
    return ""


def is_shell_tool(payload):
    name = payload.get("toolName") or payload.get("tool_name") or ""
    if not name:
        return True
    return name.lower() in SHELL_TOOLS


# ── shared parsing ─────────────────────────────────────────────────────────

def strip_heredocs(command):
    """Drop heredoc bodies. They are data the shell never executes, so a commit
    message or doc that quotes a banned command must not trip a rule."""
    lines = command.splitlines()
    kept = []
    index = 0
    while index < len(lines):
        line = lines[index]
        kept.append(line)
        index += 1
        # `<<<` is a here-string: single line, no body to skip.
        delimiters = [
            (dash == "-", quoted_single or quoted_double or bare)
            for dash, quoted_single, quoted_double, bare in HEREDOC_START.findall(line)
        ]
        for strip_tabs, delimiter in delimiters:
            while index < len(lines):
                body = lines[index]
                index += 1
                candidate = body.lstrip("\t") if strip_tabs else body
                if candidate.rstrip() == delimiter:
                    break
    return "\n".join(kept)


def tokenize(line):
    lexer = shlex.shlex(line, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    return list(lexer)


def iter_invocations(tokens):
    """Yield (basename, args) for each command position in a token stream."""
    expect_command = True
    after_wrapper = False
    index = 0
    count = len(tokens)
    while index < count:
        token = tokens[index]
        if token in SEPARATORS:
            expect_command = True
            after_wrapper = False
            index += 1
            continue
        if expect_command:
            if ASSIGNMENT.match(token):
                index += 1
                continue
            base = os.path.basename(token)
            if base in WRAPPERS:
                after_wrapper = True
                index += 1
                continue
            if after_wrapper and token.startswith("-"):
                index += 1
                continue
            end = index + 1
            while end < count and tokens[end] not in SEPARATORS:
                end += 1
            yield base, tokens[index + 1:end]
            expect_command = False
            after_wrapper = False
        index += 1


# ── rule: rm -rf ───────────────────────────────────────────────────────────

RM_REASON = (
    "Blocked: `rm -rf` is banned on this machine. Use `trash <path>` instead "
    "(macOS Trash, recoverable). For directories `trash` works recursively "
    "with no flags. If a permanent recursive delete is genuinely required, "
    "stop and ask Femi to run it himself."
)


def rule_rm_rf(base, args):
    if base != "rm":
        return None
    recursive = False
    force = False
    for token in args:
        if token == "--":
            break
        if token.startswith("--"):
            if token == "--recursive":
                recursive = True
            elif token == "--force":
                force = True
        elif token.startswith("-") and len(token) > 1:
            for char in token[1:]:
                if char in ("r", "R"):
                    recursive = True
                elif char == "f":
                    force = True
        if recursive and force:
            return RM_REASON
    return None


# ── rule: blind git staging ────────────────────────────────────────────────

GIT_REASON = (
    "Blocked: blind staging is banned on this machine. `git add -A`, `git add .`, "
    "`git add -u`, `git add *` and `git commit -a` stage changes you have not read.\n"
    "Do this instead:\n"
    "  1. git status --short          # see everything in the tree\n"
    "  2. git add <explicit paths>    # stage BY NAME, never a wildcard sweep\n"
    "  3. git diff --staged           # READ what you are about to commit\n"
    "  4. git commit -m \"...\"         # message must match that diff\n"
    "You share this working tree with the human and other agents: a sweep silently "
    "steals their uncommitted work and can commit secrets or scratch files. For large "
    "change sets, stage explicit paths in batches or use `git add -p`. Do NOT script a "
    "sweep (`git add $(git ls-files -m)`, xargs, etc.) - that defeats the point. If you "
    "truly need to stage everything, stop and ask Femi."
)

# `git <these> <value>` before the subcommand, e.g. `git -C /repo add -A`.
GIT_GLOBAL_VALUE_FLAGS = {
    "-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env",
}
# Pathspecs that mean "everything", so they are sweeps even without a flag.
BLIND_PATHSPECS = {".", "..", "./", "../", "*", ":/", ":", ":(top)"}
# `git add --all` and its aliases.
ADD_SWEEP_LONG = {"--all", "--no-ignore-removal", "--update"}
ADD_VALUE_FLAGS = {"--chmod", "--pathspec-from-file"}
COMMIT_VALUE_FLAGS = {
    "-m", "--message", "-F", "--file", "-t", "--template", "-c", "--reedit-message",
    "-C", "--reuse-message", "--author", "--date", "--fixup", "--squash", "--cleanup",
    "--trailer", "--pathspec-from-file",
}


def git_subcommand(args):
    index = 0
    while index < len(args):
        token = args[index]
        if token.startswith("-"):
            if token in GIT_GLOBAL_VALUE_FLAGS:
                index += 2
            else:
                index += 1
            continue
        return token, args[index + 1:]
    return None, []


def add_sweeps(rest):
    index = 0
    past_ddash = False
    while index < len(rest):
        token = rest[index]
        if token == "--":
            past_ddash = True
            index += 1
            continue
        if not past_ddash and token.startswith("--"):
            name = token.split("=", 1)[0]
            if name in ADD_SWEEP_LONG:
                return True
            if name in ADD_VALUE_FLAGS and "=" not in token:
                index += 2
                continue
            index += 1
            continue
        if not past_ddash and token.startswith("-") and len(token) > 1:
            for char in token[1:]:
                if char in ("A", "u"):
                    return True
            index += 1
            continue
        if token in BLIND_PATHSPECS:
            return True
        index += 1
    return False


def commit_sweeps(rest):
    index = 0
    past_ddash = False
    while index < len(rest):
        token = rest[index]
        if token == "--":
            past_ddash = True
            index += 1
            continue
        if not past_ddash and token.startswith("--"):
            name = token.split("=", 1)[0]
            if name == "--all":
                return True
            if name in COMMIT_VALUE_FLAGS and "=" not in token:
                index += 2
                continue
            index += 1
            continue
        if not past_ddash and token.startswith("-") and len(token) > 1:
            flags = token[1:]
            takes_value = False
            for position, char in enumerate(flags):
                if char == "a":
                    return True
                if "-" + char in COMMIT_VALUE_FLAGS:
                    # A value-taking short flag swallows the rest of the bundle, or
                    # the next token when it ends the bundle.
                    takes_value = position == len(flags) - 1
                    break
            index += 2 if takes_value else 1
            continue
        if token in BLIND_PATHSPECS:
            return True
        index += 1
    return False


def rule_git_blind_staging(base, args):
    if base != "git":
        return None
    subcommand, rest = git_subcommand(args)
    if subcommand is None:
        return None
    if "--help" in rest or "-h" in rest:
        return None
    if subcommand in ("add", "stage") and add_sweeps(rest):
        return GIT_REASON
    if subcommand == "commit" and commit_sweeps(rest):
        return GIT_REASON
    return None


# ── dispatch ───────────────────────────────────────────────────────────────

RULES = (rule_rm_rf, rule_git_blind_staging)


def deny_reason(command):
    for line in strip_heredocs(command).splitlines():
        if not line.strip():
            continue
        try:
            tokens = tokenize(line)
        except ValueError:
            tokens = line.split()
        for base, args in iter_invocations(tokens):
            for rule in RULES:
                try:
                    reason = rule(base, args)
                except Exception:
                    reason = None
                if reason:
                    return reason
    return None


def main():
    try:
        payload = json.loads(sys.stdin.read())
    except Exception:
        return
    if not isinstance(payload, dict) or not is_shell_tool(payload):
        return
    command = extract_command(payload)
    if not isinstance(command, str) or not command.strip():
        return
    reason = deny_reason(command)
    if not reason:
        return

    print(json.dumps({
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        },
    }))


main()
'

python3 -c "$PY" 2>/dev/null
exit 0
