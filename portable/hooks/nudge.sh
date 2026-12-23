#!/usr/bin/env bash
# audit — SessionStart hook.
#
# Stateless: emits ONE JSON object carrying a one-line, MODEL-ONLY nudge
# (hookSpecificOutput.additionalContext). No user-visible banner and no marker —
# the rule is REACTIVE, meant to fire at end-of-task / when the user signals a
# wrap-up / when durable records changed. The full procedure lives in the audit skill.
#
# Pure bash (3.2-compatible); no jq/python dependency at runtime.

set -uo pipefail

# --- pure-bash JSON string escaper (bash 3.2 verified) ---
json_escape() {
  local s=$1
  s=${s//\\/\\\\}    # backslash -> \\  (MUST run first)
  s=${s//\"/\\\"}    # "         -> \"
  s=${s//$'\n'/\\n}  # newline   -> \n
  s=${s//$'\t'/\\t}  # tab       -> \t
  s=${s//$'\r'/\\r}  # CR        -> \r
  printf '%s' "$s"
}

PLUGIN_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")/.." && pwd)"
AUDIT_SCAN_PATH="$PLUGIN_ROOT/scripts/audit-scan.py"
REDACT_SECRET_PATH="$PLUGIN_ROOT/scripts/redact-secret.py"

# Probe for task-observer skill (soft dependency — silent if absent)
TASK_OBSERVER_SKILL=""
for d in ~/.claude/skills/task-observer ~/.agents/skills/task-observer; do
  if [ -f "$d/SKILL.md" ]; then
    TASK_OBSERVER_SKILL="$d"
    break
  fi
done

# Also check if task-observer plugin has its own SessionStart hook (then we go silent)
TASK_OBSERVER_HAS_HOOK=""
if [ -n "$TASK_OBSERVER_SKILL" ]; then
  plugin_hooks="$TASK_OBSERVER_SKILL/.claude-plugin/hooks/hooks.json"
  if [ -f "$plugin_hooks" ]; then
    TASK_OBSERVER_HAS_HOOK="$plugin_hooks"
  fi
fi

# Probe for the waypoints CLI (soft dependency — silent when absent).
# This nudge is injected into EVERY session's context on EVERY machine, so naming a CLI the
# machine does not have is a leak that prose cannot fix: the words are already in context by
# the time a reader is told to probe. The clause is therefore BUILT only when the CLI resolves.
WAYPOINTS_CLI=""
if command -v waypoints.py >/dev/null 2>&1; then
  WAYPOINTS_CLI="waypoints.py"
fi

# Build the NUDGE string with resolved paths, using a heredoc to avoid command substitution in backticks
read -r -d '' NUDGE <<EOF
✍️ audit-loose-ends: when a substantive task ends, when the user signals to wrap up / conclude the session, or when THIS session has created or changed durable records (memories, project notes, reminders/crons, the task list, or a follow-up store) — run the audit reconciliation before closing. Start at STEP 0: run \`$AUDIT_SCAN_PATH\` (no flags — it identifies THIS session from CLAUDE_CODE_SESSION_ID; do NOT pass \`--last 1\`, which reverts to picking the newest file by mtime and can land on a different session) to learn what the session actually CHANGED from the transcript rather than from recollection — it streams the raw JSONL from outside and prints a few KB (durable records by surface, follow-up-store commands, commits/tags/releases, automation actually changed, plus a GAPS section), so a long session can be audited from a FRESH cheap session instead of reloading a 300k-token one that costs dollars to resume. Use \`--quote '<regex>' --budget N\` to follow up on ONE thread instead of loading the session. Worth running for an ordinary wrap too: after a compaction your own record of the early session is gone while the transcript's is not, and that early work is exactly what gets left stale. It tells you WHERE to look, never whether a change was correct — the surface checks still apply. Then scan those surfaces for anything REDUNDANT, ORPHANED, or FALSELY still-flagged as to-do when it's actually done, and fix it; distinguish a historical completion record (keep) from a stale pending flag on finished work (fix). Then confirm touched repos are committed/clean with nothing accidentally public. For that last check run \`$REDACT_SECRET_PATH --scan-only [--explain-filtered] <the files you touched>\` — do NOT hand-roll a \`grep\` for sk-/password/token: an improvised pattern has no word-boundary, shape or value filtering and buries a real key in false positives. This is NOT length-based — trigger on durable-state change, not on effort; skip read-only/exploratory turns. 🎬 A standalone "wrap", "wrap up", "wrap it up" or "let's wrap" (or /wrap) is a keyword wrap — a checkpoint, not a stand-down: load the wrap skill, run harvest-lessons on every candidate without asking, finish or durably record each open item, deliver state to concurrent peers and walled parents, name unowned work in progress, peers waiting on this session and your own running background work, then ask whether it is a wrap — recommend keep going while any remain, and stop no background task or queued commitment unless the user says to close out. Consult the audit-loose-ends skill for the full procedure.
EOF

# Waypoints lane: appended only when the CLI resolves. The wording below is the 0.16.5 text
# verbatim, so a machine WITH waypoints installed sees exactly what it saw before this gate.
if [ -n "$WAYPOINTS_CLI" ]; then
  NUDGE="${NUDGE} Mark finished items done (e.g. \`waypoints.py done <id> --evidence \"commit <sha>, tests N/N\"\` or \`--no-evidence \"superseded by <id>\"\`), capture genuinely-open follow-ups as waypoints, then \`waypoints.py resolve\` to release any \`waiting\` item whose block is gone, then \`waypoints.py prune\` so the closed pile moves to the archive instead of accumulating in the live store (soft dependency: probe with \`command -v waypoints.py\` first and skip the whole step if it is absent — never hand-edit the store JSON). A falsely-parked \`waiting\` item is the same defect as a stale done-flag, pointed the other way: it hides work that is ready. \`resolve\` only checks whether the target is \`done\`, so ALSO read \`waypoints.py list --waiting\` yourself and judge each MILESTONE — when the milestone has landed but the target has not, release it with \`waypoints.py triage <id> --clear\`."
fi

# Append task-observer nudge if skill exists and doesn't have its own hook
if [ -n "$TASK_OBSERVER_SKILL" ] && [ -z "$TASK_OBSERVER_HAS_HOOK" ]; then
  NUDGE="${NUDGE} Also: invoke task-observer before your first substantive tool use (it logs corrections, gaps and methodology worth turning into reusable skills — proposals for review, never authoritative state)."
fi

# 🧠 knowledge block: run-5 §C memories migrated from the MEMORY.md index (2026-11-25,
# plan 2026-11-25-memory-plugin-primer Task 2) — one line per memory, literal trigger
# vocabulary preserved; pinned by tests/test_memory_primers_20261125.sh on both lanes.
NUDGE="${NUDGE}
🧠 knowledge (migrated from the memory index, 2026-11-25):
- Doc trims to a budget are deletion reviews: red/green diff, map every removed paragraph to its new home, independent different-family review BEFORE shipping.
- Trigger vocabulary (error strings, flags, commands) survives body/doc trims — word-diff the whole doc; a budget yields to correctness. Exception (user): MEMORY.md index lines are hooks for the situation of need — rephrase freely; literal triggers live in the memory's description/body.
- Dumping a config/credential file: key NAMES for everything, VALUES only on an explicit safe allowlist — a denylist regex leaks (pass$ missed password).
- On a leak: say so at once in the next reply and name the credential. Recommend rotation only for PUBLIC exposure (a repo, a website, a shared doc); a local transcript and the inference gateway the session already talks to are private: say it once, then drop it (user, 2026-12-14).
- Verify by OUTCOME, never 'no error': WORKS/PARTIAL/BROKEN/INCONCLUSIVE, before→after snapshot, independent read.
- A NEGATIVE result needs a planted positive; a green test never seen red proves nothing — mutation-test the check."

printf '{"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":"%s"}}\n' \
  "$(json_escape "$NUDGE")"
