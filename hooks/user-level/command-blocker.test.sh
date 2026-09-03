#!/bin/bash
# Test suite for command-blocker.sh
# Run: bash hooks/user-level/command-blocker.test.sh [-v]

set -uo pipefail

HOOK="$(cd "$(dirname "$0")" && pwd)/command-blocker.sh"
PASS=0
FAIL=0
VERBOSE=false

for arg in "$@"; do
  case "$arg" in
    -v | --verbose) VERBOSE=true ;;
  esac
done

log() { if $VERBOSE; then echo "$@"; fi; }

# A syntax error in the hook stops bash before its `exit 0`, and both agents read a
# non-zero exit as a deny — that bricks every shell command on the machine. Catch it
# here, loudly, before anything else runs.
if ! bash -n "$HOOK" 2>/tmp/command-blocker-syntax.err; then
  echo "FATAL: $HOOK has a bash syntax error — it would deny every shell command."
  cat /tmp/command-blocker-syntax.err
  echo "Hint: the Python payload is single-quoted, so it cannot contain an apostrophe."
  exit 1
fi

# $1 description, $2 payload json, $3 expected decision ("deny" or "none")
run_raw() {
  local description="$1" payload="$2" expected="$3"
  local out decision
  out=$(printf '%s' "$payload" | "$HOOK" 2>/dev/null)
  decision=$(printf '%s' "$out" | jq -r '.permissionDecision // "none"' 2>/dev/null)
  [ -z "$decision" ] && decision="none"

  if [ "$decision" = "$expected" ]; then
    log "  PASS: $description"
    PASS=$((PASS + 1))
  else
    echo "  FAIL: $description (expected=$expected got=$decision)"
    FAIL=$((FAIL + 1))
  fi
}

# Copilot camelCase payload (toolArgs as object)
run_copilot() {
  local description="$1" command="$2" expected="$3"
  run_raw "$description [copilot]" \
    "$(jq -nc --arg c "$command" '{toolName:"bash",toolArgs:{command:$c}}')" "$expected"
}

# Claude / VS Code PascalCase payload (tool_input as object)
run_claude() {
  local description="$1" command="$2" expected="$3"
  run_raw "$description [claude]" \
    "$(jq -nc --arg c "$command" '{hook_event_name:"PreToolUse",tool_name:"Bash",tool_input:{command:$c}}')" "$expected"
}

run_both() {
  run_copilot "$1" "$2" "$3"
  run_claude "$1" "$2" "$3"
}

# ═══════════════════════════════════════════════════════════
# Rule: rm -f / rm -rf
# ═══════════════════════════════════════════════════════════

log "=== rm -f / rm -rf: should DENY ==="
run_both "plain rm -rf"                "rm -rf /tmp/foo"                     "deny"
run_both "rm -f only"                  "rm -f /tmp/foo"                      "deny"
run_both "rm --force only"             "rm --force /tmp/foo"                 "deny"
run_both "rm -fv single file"          "rm -fv /tmp/foo"                     "deny"
run_both "rm -fr"                      "rm -fr /tmp/foo"                     "deny"
run_both "separated flags"             "rm -r -f /tmp/foo"                   "deny"
run_both "separated flags reversed"    "rm -f -r /tmp/foo"                   "deny"
run_both "capital R"                   "rm -Rf /tmp/foo"                     "deny"
run_both "long flags"                  "rm --recursive --force /tmp/foo"     "deny"
run_both "bundled with other flags"    "rm -rfv /tmp/foo"                    "deny"
run_both "sudo rm -rf"                 "sudo rm -rf /tmp/foo"                "deny"
run_both "after &&"                    "cd /tmp && rm -rf foo"               "deny"
run_both "after semicolon"             "echo hi; rm -rf /tmp/foo"            "deny"
run_both "after pipe"                  "true | rm -rf /tmp/foo"              "deny"
run_both "on second line"              $'echo hi\nrm -rf /tmp/foo'           "deny"
run_both "absolute path /bin/rm"       "/bin/rm -rf /tmp/foo"                "deny"
run_both "leading whitespace"          "   rm -rf /tmp/foo"                  "deny"
run_both "xargs rm -rf"                "find . -name x | xargs rm -rf"       "deny"
run_both "env prefix"                  "FOO=1 rm -rf /tmp/foo"               "deny"

log "=== rm -f / rm -rf: should ALLOW ==="
run_both "plain rm"                    "rm /tmp/foo"                         "none"
run_both "rm -r only"                  "rm -r /tmp/foo"                      "none"
run_both "rm -rv only"                 "rm -rv /tmp/foo"                     "none"
run_both "trash"                       "trash /tmp/foo"                      "none"
run_both "grep for rm -rf"             "grep -r 'rm -rf' ."                  "none"
run_both "echo mentioning rm -rf"      "echo 'never run rm -rf'"             "none"
run_both "git rm -rf is not rm"        "git rm -r --cached foo"              "none"
run_both "npm script named rm-rf"      "npm run rm-rf"                       "none"
run_both "unrelated command"           "ls -la"                              "none"
run_both "rimraf helper"               "npx rimraf dist"                     "none"

# ═══════════════════════════════════════════════════════════
# Rule: blind git staging
# ═══════════════════════════════════════════════════════════

log "=== git blind-staging: should DENY ==="
run_both "git add -A"                  "git add -A"                          "deny"
run_both "git add --all"               "git add --all"                       "deny"
run_both "git add ."                   "git add ."                           "deny"
run_both "git add .."                  "git add .."                          "deny"
run_both "git add -u"                  "git add -u"                          "deny"
run_both "git add --update"            "git add --update"                    "deny"
run_both "git add star"                "git add *"                           "deny"
run_both "git add repo-root pathspec"  "git add :/"                          "deny"
run_both "git add -A with path"        "git add -A src/"                     "deny"
run_both "git add bundled -Av"         "git add -Av"                         "deny"
run_both "git add bundled -uv"         "git add -uv"                         "deny"
run_both "git add -- ."                "git add -- ."                        "deny"
run_both "git add -f ."                "git add -f ."                        "deny"
run_both "git stage -A"                "git stage -A"                        "deny"
run_both "git stage ."                 "git stage ."                         "deny"
run_both "git commit -a"               "git commit -a"                       "deny"
run_both "git commit -am"              "git commit -am 'msg'"                "deny"
run_both "git commit -a -m"            "git commit -a -m 'msg'"              "deny"
run_both "git commit --all"            "git commit --all -m 'msg'"           "deny"
run_both "git commit -m then -a"       "git commit -m 'msg' -a"              "deny"
run_both "git add -A after &&"         "cd /tmp && git add -A"               "deny"
run_both "git add . after semicolon"   "echo hi; git add ."                  "deny"
run_both "git add -A on second line"   $'echo hi\ngit add -A'                "deny"
run_both "sudo git add -A"             "sudo git add -A"                     "deny"
run_both "env prefix git add -A"       "FOO=1 git add -A"                    "deny"
run_both "absolute git path"           "/usr/bin/git add -A"                 "deny"
run_both "git -C dir add -A"           "git -C /tmp/repo add -A"             "deny"
run_both "git -c opt add ."            "git -c user.name=x add ."            "deny"
run_both "add-all then commit chain"   "git add -A && git commit -m 'x'"     "deny"

log "=== git explicit staging: should ALLOW ==="
run_both "explicit single path"        "git add src/auth.ts"                 "none"
run_both "explicit multiple paths"     "git add src/a.ts src/b.ts"           "none"
run_both "dot-relative path"           "git add ./src/a.ts"                  "none"
run_both "patch mode"                  "git add -p"                          "none"
run_both "patch mode long"             "git add --patch"                     "none"
run_both "patch mode with path"        "git add -p src/a.ts"                 "none"
run_both "force explicit path"         "git add -f dist/bundle.js"           "none"
run_both "dry run explicit path"       "git add -n src/a.ts"                 "none"
run_both "double dash explicit path"   "git add -- src/a.ts"                 "none"
run_both "pathspec under root"         "git add :/src/a.ts"                  "none"
run_both "intent to add explicit"      "git add -N src/a.ts"                 "none"
run_both "git commit -m only"          "git commit -m 'Fix session bug'"     "none"
run_both "git commit amend"            "git commit --amend --no-edit"        "none"
run_both "commit msg containing -a"    "git commit -m '-a'"                  "none"
run_both "commit msg mentioning add"   "git commit -m 'git add -A is bad'"   "none"
run_both "commit with author flag"     "git commit --author 'A <a@b.c>' -m x" "none"
run_both "commit -F file"              "git commit -F /tmp/msg.txt"          "none"

log "=== git index reads: should ALLOW ==="
run_both "git status"                  "git status --short"                  "none"
run_both "git diff staged"             "git diff --staged"                   "none"
run_both "git restore staged"          "git restore --staged ."              "none"
run_both "git reset"                   "git reset"                           "none"
run_both "git add --help"              "git add --help"                      "none"

log "=== non-staging commands: should ALLOW ==="
run_both "grep for the pattern"        "grep -r 'git add -A' ."              "none"
run_both "echo mentioning it"          "echo 'never run git add -A'"         "none"
run_both "npm add"                     "npm add lodash"                      "none"
run_both "gh command"                  "gh pr create --fill"                 "none"
run_both "git submodule add"           "git submodule add https://x/y.git"   "none"
run_both "git remote add"              "git remote add origin https://x"     "none"
run_both "git worktree add"            "git worktree add ../wt main"         "none"
run_both "git notes add"               "git notes add -m x"                  "none"

# ═══════════════════════════════════════════════════════════
# Shared plumbing
# ═══════════════════════════════════════════════════════════

log "=== heredoc bodies are data, not commands ==="
run_both "banned text in heredoc"      $'git commit -F - <<\'EOF\'\ngit add -A\nEOF'      "none"
run_both "rm -rf in heredoc"           $'cat <<\'EOF\'\nrm -rf /tmp/foo\nEOF'             "none"
run_both "unquoted delimiter"          $'cat <<EOF\ngit add .\nEOF'                       "none"
run_both "double-quoted delimiter"     $'cat <<"EOF"\ngit commit -a\nEOF'                 "none"
run_both "indented heredoc"            $'cat <<-EOF\n\tgit add -A\n\tEOF'                 "none"
run_both "custom delimiter"            $'cat <<MSG\nrm -rf /tmp/foo\nMSG'                 "none"
run_both "heredoc then trailing cmd"   $'cat <<\'EOF\'\nhi\nEOF\ngit add -A'              "deny"
run_both "rm -rf after heredoc"        $'cat <<\'EOF\'\nhi\nEOF\nrm -rf /tmp/foo'         "deny"
run_both "real cmd on heredoc line"    $'git add -A <<\'EOF\'\nhi\nEOF'                   "deny"
run_both "here-string is not heredoc"  $'cat <<< "hi"\nrm -rf /tmp/foo'                   "deny"
run_both "two heredocs one line"       $'diff <(cat <<A\nrm -rf x\nA\n) <(cat <<B\ngit add -A\nB\n)' "none"

log "=== Non-bash tools should ALLOW ==="
run_raw "view tool [copilot]" '{"toolName":"view","toolArgs":{"path":"/tmp/x"}}' "none"
run_raw "Read tool [claude]" '{"hook_event_name":"PreToolUse","tool_name":"Read","tool_input":{"file_path":"/tmp/x"}}' "none"

log "=== Payload shape robustness ==="
run_raw "toolArgs as JSON string (rm)" \
  '{"toolName":"bash","toolArgs":"{\"command\":\"rm -rf /tmp/foo\"}"}' "deny"
run_raw "toolArgs as JSON string (git)" \
  '{"toolName":"bash","toolArgs":"{\"command\":\"git add -A\"}"}' "deny"
run_raw "empty payload" '{}' "none"
run_raw "malformed json" 'not json at all' "none"

log "=== Claude output shape ==="
claude_out=$(jq -nc '{hook_event_name:"PreToolUse",tool_name:"Bash",tool_input:{command:"rm -rf /tmp/foo"}}' | "$HOOK")
claude_decision=$(printf '%s' "$claude_out" | jq -r '.hookSpecificOutput.permissionDecision // "none"')
if [ "$claude_decision" = "deny" ]; then
  log "  PASS: emits hookSpecificOutput for Claude Code"
  PASS=$((PASS + 1))
else
  echo "  FAIL: emits hookSpecificOutput for Claude Code (got=$claude_decision)"
  FAIL=$((FAIL + 1))
fi

log "=== Deny reasons are rule-specific ==="
reason_rm=$(jq -nc '{toolName:"bash",toolArgs:{command:"rm -rf /tmp/foo"}}' | "$HOOK" | jq -r '.permissionDecisionReason // ""')
if printf '%s' "$reason_rm" | grep -qi "trash"; then
  log "  PASS: rm deny reason mentions trash"
  PASS=$((PASS + 1))
else
  echo "  FAIL: rm deny reason mentions trash (got=$reason_rm)"
  FAIL=$((FAIL + 1))
fi

reason_git=$(jq -nc '{toolName:"bash",toolArgs:{command:"git add -A"}}' | "$HOOK" | jq -r '.permissionDecisionReason // ""')
if printf '%s' "$reason_git" | grep -qi "diff --staged"; then
  log "  PASS: git deny reason tells the agent to read the staged diff"
  PASS=$((PASS + 1))
else
  echo "  FAIL: git deny reason mentions 'diff --staged' (got=$reason_git)"
  FAIL=$((FAIL + 1))
fi

if printf '%s' "$reason_git" | grep -qi "trash"; then
  echo "  FAIL: git deny reason leaked the rm rule's text (got=$reason_git)"
  FAIL=$((FAIL + 1))
else
  log "  PASS: git deny reason does not leak the rm rule's text"
  PASS=$((PASS + 1))
fi

echo ""
echo "Passed: $PASS  Failed: $FAIL"
[ "$FAIL" -eq 0 ]
