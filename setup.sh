#!/usr/bin/env bash
# setup.sh — Set up shared skills for Claude Code (local) or OpenClaw (VPS)
#
# Usage:
#   ./setup.sh local           # Symlink skills into Claude Code directories
#   ./setup.sh openclaw        # Deploy to OpenClaw VPS via git clone + symlinks
#   ./setup.sh local --dry-run # Preview changes

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SKILLS_DIR="$SCRIPT_DIR/skills"
HOOKS_DIR="$SCRIPT_DIR/hooks"
DRY_RUN=false

# ═══════════════════════════════════════════════════════════
# Skill routing — defines where each skill gets symlinked.
# Every skill in skills/ should appear in exactly one list.
# ═══════════════════════════════════════════════════════════

# ── User-level: loaded in ALL Claude Code projects ──
# (~/.claude/skills/, ~/.copilot/skills/ and Codex's ~/.agents/skills/)
USER_SKILLS=(
  # General engineering patterns
  ai-agent-debugging-guide
  async-dedup-race-in-streaming-pipelines
  fix-at-appropriate-layer
  git-commit-practices
  test-debugging-without-hacking

  # Agent/orchestration
  criteria-elicitation
  agent-team-orchestration-patterns
  semantic-corpus-extraction
  bug-basher-5000
  create-cli-skill
  claude-code-session-transcript-analysis
  claude-code-token-usage
  claudeception
  code-review
  ralph-wiggum-loop-setup
  simplify

  # macOS / system
  browser-tab-resource-investigation
  findmy
  macos-window-capture-and-input
  playwright-cli
  swift-macos-native-apis
  speech-to-text

  # Google tools
  gog

  # Stack Overflow
  so

  # Notion (generic)
  notion-child-page-preservation
  notion-page-link-syntax

  # Next.js / Prisma
  git-worktree-nextjs-prisma
  nextjs-client-server-boundary-dns-error
  nextjs-prisma-client-component-import
  prisma-7-driver-adapter
  prisma-migration-drift-recovery

  # Writing
  eli5
  humanizer
  update-readme
  writing-density

  # Svelte
  svelte-best-practices

  # TypeScript
  typescript-best-practices

  # Vitest
  vitest-class-mocking
  vitest-mock-implementation-persistence
  vitest-recharts-mocking
)

# ── Project: personal_assistant_claude ──
# (~/projects/personal_assistant_claude/.claude/skills/)
PA_PROJECT_SKILLS=(
  beeper
  femi-calendar
  friend-finder
  macos-messages-contacts-access
  message-review
  notion-style-matching
  notion-todo-organization
  querying-and-updating-notion
  swarm-research
  facebook-group-corpus-collection
  x-cli
)

# ── Project: peronal_budget_tracking ──
# (~/projects/peronal_budget_tracking/.claude/skills/)
BUDGET_PROJECT_SKILLS=(
  architecture-parity-review
  multi-agent-orchestration
)

# ── Parse args ──
TARGET="${1:-}"
shift || true
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=true ;;
  esac
done

if [[ -z "$TARGET" ]]; then
  echo "Usage: $0 <local|openclaw> [--dry-run]"
  exit 1
fi

symlink_skill() {
  local skill="$1"
  local target_dir="$2"

  local src="$SKILLS_DIR/$skill"
  local dst="$target_dir/$skill"

  if [[ ! -d "$src" ]]; then
    echo "  SKIP $skill (not in shared-skills/skills/)"
    return
  fi

  if $DRY_RUN; then
    echo "  WOULD LINK $dst → $src"
    return
  fi

  # Remove existing (dir or symlink) and replace with symlink
  if [[ -e "$dst" || -L "$dst" ]]; then
    rm -rf "$dst"
  fi
  ln -s "$src" "$dst"
  echo "  ✓ $skill"
}

# ═══════════════════════════════════════════════════════════
# Hook registration in settings.json
# Maps hook files to their event types for auto-registration.
# Format: "filename:EventType" or "filename:EventType:matcher"
# ═══════════════════════════════════════════════════════════
HOOK_REGISTRATIONS=(
  "readonly-gate.sh:PreToolUse"
  "eslint-disable-blocker.sh:PreToolUse"
  "eslint-config-protector.sh:PreToolUse"
  "lint-feedback-loop.sh:PostToolUse"
  "command-blocker.sh:PreToolUse:Bash"
)

# ═══════════════════════════════════════════════════════════
# Hooks that were renamed or retired. setup.sh deletes their symlinks and
# settings.json registrations so a rename propagates to every machine instead
# of leaving a dangling symlink that makes the agent deny every shell command.
# ═══════════════════════════════════════════════════════════
RETIRED_HOOKS=(
  "rm-rf-blocker.sh"        # generalized into command-blocker.sh
  "rm-rf-blocker.test.sh"
  "rm-rf-blocker.json"
)

register_hook() {
  local settings_file="$1"
  local event_type="$2"
  local hook_command="$3"
  local matcher="${4:-}"

  if $DRY_RUN; then
    echo "  WOULD REGISTER $event_type → $hook_command in $settings_file"
    return
  fi

  python3 "$SCRIPT_DIR/scripts/register_hook.py" "$settings_file" "$event_type" "$hook_command" "$matcher" "${@:5}"
}

unregister_hook() {
  local settings_file="$1"
  local hook_command="$2"

  [[ ! -f "$settings_file" ]] && return

  if $DRY_RUN; then
    echo "  WOULD UNREGISTER $hook_command from $settings_file"
    return
  fi

  python3 "$SCRIPT_DIR/scripts/unregister_hook.py" "$settings_file" "$hook_command"
}

symlink_hook() {
  local file="$1"
  local target_dir="$2"

  local name
  name=$(basename "$file")
  local dst="$target_dir/$name"

  if [[ ! -f "$file" ]]; then
    echo "  SKIP $name (not found)"
    return
  fi

  if $DRY_RUN; then
    echo "  WOULD LINK $dst → $file"
    return
  fi

  if [[ -e "$dst" || -L "$dst" ]]; then
    rm -f "$dst"
  fi
  ln -s "$file" "$dst"
  echo "  ✓ $name"
}

# ── Local setup (Claude Code) ──
setup_local() {
  local claude_user="$HOME/.claude/skills"
  mkdir -p "$claude_user"

  echo "User-level skills → $claude_user"
  for skill in "${USER_SKILLS[@]}"; do
    symlink_skill "$skill" "$claude_user"
  done

  # ── Copilot CLI reads user skills from ~/.copilot/skills/ ──
  # (project skills are shared via .claude/skills/, so only user-level needs mirroring)
  local copilot_user="$HOME/.copilot/skills"
  mkdir -p "$copilot_user"
  echo ""
  echo "User-level skills (Copilot CLI) → $copilot_user"
  for skill in "${USER_SKILLS[@]}"; do
    symlink_skill "$skill" "$copilot_user"
  done

  # ── Codex reads user skills from ~/.agents/skills/ ──
  # (project skills reach Codex through each repo's .agents/skills symlink)
  local codex_user="$HOME/.agents/skills"
  mkdir -p "$codex_user"
  echo ""
  echo "User-level skills (Codex) → $codex_user"
  for skill in "${USER_SKILLS[@]}"; do
    symlink_skill "$skill" "$codex_user"
  done

  local local_bin="$HOME/.local/bin"
  mkdir -p "$local_bin"
  if $DRY_RUN; then
    echo "  WOULD LINK $local_bin/findmy-person → $SKILLS_DIR/findmy/findmy_person.py"
  else
    ln -sfn "$SKILLS_DIR/findmy/findmy_person.py" "$local_bin/findmy-person"
    echo "  ✓ findmy-person"
  fi

  # ── Project-specific skills (only if the project exists) ──
  local claude_pa="$HOME/projects/personal_assistant_claude/.claude/skills"
  if [[ -d "$HOME/projects/personal_assistant_claude" ]]; then
    mkdir -p "$claude_pa"
    echo ""
    echo "Project: personal_assistant_claude → $claude_pa"
    for skill in "${PA_PROJECT_SKILLS[@]}"; do
      symlink_skill "$skill" "$claude_pa"
    done
  fi

  local claude_budget="$HOME/projects/peronal_budget_tracking/.claude/skills"
  if [[ -d "$HOME/projects/peronal_budget_tracking" ]]; then
    mkdir -p "$claude_budget"
    echo ""
    echo "Project: peronal_budget_tracking → $claude_budget"
    for skill in "${BUDGET_PROJECT_SKILLS[@]}"; do
      symlink_skill "$skill" "$claude_budget"
    done
  fi

  # ── Hooks ──
  local user_hooks="$HOME/.claude/hooks"

  mkdir -p "$user_hooks"

  echo ""
  echo "User-level hooks → $user_hooks"
  for f in "$HOOKS_DIR"/user-level/*; do
    [[ -f "$f" ]] && symlink_hook "$f" "$user_hooks"
  done

  # ── Register hooks in settings.json ──
  local user_settings="$HOME/.claude/settings.json"
  echo ""
  echo "Hook registration → $user_settings"
  for entry in "${HOOK_REGISTRATIONS[@]}"; do
    local filename="${entry%%:*}"
    local rest="${entry#*:}"
    local event="${rest%%:*}"
    local matcher=""
    [[ "$rest" == *:* ]] && matcher="${rest#*:}"
    local cmd="~/.claude/hooks/$filename"
    if [[ -L "$user_hooks/$filename" || -f "$user_hooks/$filename" ]]; then
      register_hook "$user_settings" "$event" "$cmd" "$matcher"
      echo "  ✓ $event → $cmd${matcher:+ (matcher: $matcher)}"
    fi
  done

  # ── Copilot CLI hooks (JSON configs in ~/.copilot/hooks/) ──
  local copilot_hooks="$HOME/.copilot/hooks"
  if [[ -d "$HOME/.copilot" && -d "$HOOKS_DIR/copilot" ]]; then
    mkdir -p "$copilot_hooks"
    echo ""
    echo "Copilot CLI hooks → $copilot_hooks"
    for f in "$HOOKS_DIR"/copilot/*.json; do
      [[ -f "$f" ]] && symlink_hook "$f" "$copilot_hooks"
    done
  fi

  # ── Codex hooks ──
  # Codex does not expand Claude's @imports or read its auto-memory; this
  # SessionStart hook supplies both. Codex asks to trust a new or changed hook.
  local codex_hooks="$HOME/.codex/hooks"
  if [[ -d "$HOME/.codex" ]]; then
    mkdir -p "$codex_hooks"
    echo ""
    echo "Codex hooks → $codex_hooks"
    symlink_hook "$HOOKS_DIR/codex/claude_context_bridge.py" "$codex_hooks"
    # Codex cuts hook context to about 2.5k tokens by default; the bridge emits ~14k.
    register_hook "$HOME/.codex/hooks.json" SessionStart "$codex_hooks/claude_context_bridge.py" "" \
      --set additionalContextLimit=65536
    echo "  ✓ SessionStart → $codex_hooks/claude_context_bridge.py"
  fi

  # ── Clean stale project-level hook registrations ──
  # When hooks move from project to user level, remove old entries.
  local pa_settings="$HOME/projects/personal_assistant_claude/.claude/settings.json"
  if [[ -f "$pa_settings" ]]; then
    for entry in "${HOOK_REGISTRATIONS[@]}"; do
      local filename="${entry%%:*}"
      unregister_hook "$pa_settings" "\$CLAUDE_PROJECT_DIR/.claude/hooks/$filename"
    done
  fi

  # ── Remove retired hooks ──
  # A renamed hook leaves a dangling symlink behind. Both agents treat a failed
  # preToolUse hook as a deny, so a leftover would block every shell command.
  echo ""
  echo "Retired hooks"
  for filename in "${RETIRED_HOOKS[@]}"; do
    for stale in "$user_hooks/$filename" "$HOME/.copilot/hooks/$filename"; do
      if [[ -L "$stale" || -f "$stale" ]]; then
        if $DRY_RUN; then
          echo "  WOULD REMOVE $stale"
        else
          rm -f "$stale"
          echo "  ✓ removed $stale"
        fi
      fi
    done
    unregister_hook "$user_settings" "~/.claude/hooks/$filename"
    unregister_hook "$pa_settings" "\$CLAUDE_PROJECT_DIR/.claude/hooks/$filename"
  done

  echo ""
  if $DRY_RUN; then
    echo "Dry run complete."
  else
    echo "Done. Claude Code will pick these up on next session."
  fi
}

# ── OpenClaw setup (VPS) ──
# Pulls latest from GitHub and symlinks into OpenClaw's skill directory.
# Requires: deploy key on VPS with access to DavidTeju/shared-skills (already configured).
setup_openclaw() {
  local HOST="openclaw"
  local REMOTE_REPO="/root/shared-skills"
  local REMOTE_SKILLS="$REMOTE_REPO/skills"
  local OPENCLAW_SKILLS="/root/.openclaw/skills"

  if ! ssh -o ConnectTimeout=5 "$HOST" "true" 2>/dev/null; then
    echo "ERROR: Cannot reach OpenClaw VPS ($HOST)"
    exit 1
  fi

  if $DRY_RUN; then
    echo "Would git pull on $HOST:$REMOTE_REPO"
    echo "Would symlink all skills into $OPENCLAW_SKILLS"
    return
  fi

  # Pull latest from GitHub
  echo "Pulling latest on VPS..."
  ssh "$HOST" "cd $REMOTE_REPO && git pull --ff-only"

  # Symlink any new skills (idempotent)
  echo "Updating symlinks..."
  ssh "$HOST" "mkdir -p $OPENCLAW_SKILLS && for skill in $REMOTE_SKILLS/*/; do name=\$(basename \"\$skill\"); rm -rf $OPENCLAW_SKILLS/\$name; ln -s \"\$skill\" $OPENCLAW_SKILLS/\$name; echo \"  ✓ \$name\"; done"

  echo ""
  echo "Done. Skills are up to date on $HOST."
}

# ── Dispatch ──
case "$TARGET" in
  local)    setup_local ;;
  openclaw) setup_openclaw ;;
  *)
    echo "Unknown target: $TARGET"
    echo "Usage: $0 <local|openclaw> [--dry-run]"
    exit 1
    ;;
esac
