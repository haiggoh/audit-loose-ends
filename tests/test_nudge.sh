#!/usr/bin/env bash
# Framework-free test for hooks/nudge.sh: it must emit ONE valid JSON object whose
# additionalContext carries the audit reminder. Requires bash + python3 (test-only, for JSON parse).
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
NUDGE="$HERE/../hooks/nudge.sh"
fail=0
check() { if [ "$1" = 0 ]; then echo "  ok: $2"; else echo "  FAIL: $2"; fail=1; fi; }

# Positive control for the present lane. Every assertion below about the waypoints clause only
# means anything if the CLI actually resolves on this machine; without this, a machine WITHOUT
# waypoints would run them against the absent text and fail confusingly -- or, if the base prose
# were ever neutralized further, pass while proving nothing. A negative lane needs its positive.
if command -v waypoints.py >/dev/null 2>&1; then
  check 0 "present lane is real: waypoints.py resolves on PATH"
else
  check 1 "present lane is real: waypoints.py resolves on PATH (install waypoints, or read every present-lane assertion below as vacuous)"
fi

OUT="$(bash "$NUDGE")"

# 1) valid JSON + correct shape; extract additionalContext
CTX="$(printf '%s' "$OUT" | python3 -c 'import json,sys
d=json.load(sys.stdin)
assert d["hookSpecificOutput"]["hookEventName"]=="SessionStart"
print(d["hookSpecificOutput"]["additionalContext"])')"
check $? "emits valid SessionStart additionalContext JSON"

# 2) no user-visible banner (model-only nudge)
case "$OUT" in *systemMessage*) check 1 "no systemMessage (model-only)";; *) check 0 "no systemMessage (model-only)";; esac

# 3) key content present
# The credit-moment mark (plan 2026-10-28): the nudge leads with the About-emoji — exact prefix,
# not a substring assert (R2).
case "$CTX" in "✍️ audit-loose-ends: when a substantive task ends"*) check 0 "leads with '✍️ audit-loose-ends:'";; *) check 1 "leads with '✍️ audit-loose-ends:'";; esac
LC="$(printf '%s' "$CTX" | tr 'A-Z' 'a-z')"
case "$LC" in *redundant*orphaned*) check 0 "names redundant/orphaned drift";; *) check 1 "names redundant/orphaned drift";; esac
# The CLI is `waypoints.py` (note the .py) -- the bare name is a different, extensionless
# launcher that is NOT what the plugin puts on the Bash-tool PATH under that name.
# The evidence gate (0.10.0) requires --evidence or --no-evidence to close an item.
case "$CTX" in *"waypoints.py done <id> --evidence"*) check 0 "references the waypoints CLI";; *) check 1 "references the waypoints CLI";; esac
case "$CTX" in *"waypoints.py prune"*) check 0 "names prune as part of the routine";; *) check 1 "names prune as part of the routine";; esac
# Releasing a falsely-parked `waiting` item is the mirror of pruning a done one, so the nudge must
# name `resolve` -- and must not stop there: `resolve` keys only on the target's done flag, so the
# reader has to be told to judge the MILESTONE by hand and how to release it when it has landed.
case "$CTX" in *"waypoints.py resolve"*) check 0 "names resolve as part of the routine";; *) check 1 "names resolve as part of the routine";; esac
case "$CTX" in *"list --waiting"*) check 0 "points at the waiting view for hand-judgement";; *) check 1 "points at the waiting view for hand-judgement";; esac
case "$CTX" in *"triage <id> --clear"*) check 0 "gives the manual release command";; *) check 1 "gives the manual release command";; esac
case "$CTX" in *MILESTONE*|*milestone*) check 0 "says the milestone is judged by the reader";; *) check 1 "says the milestone is judged by the reader";; esac
# Soft dependency: the nudge must tell the reader to PROBE, so a machine without waypoints is
# unaffected rather than being told to run a command it does not have.
case "$CTX" in *"command -v waypoints.py"*) check 0 "prune is gated on a probe";; *) check 1 "prune is gated on a probe";; esac
# Step 0 is the cost lever: without it the reader resumes a 300k-token session to do a job whose
# output is a handful of edits. The nudge must name the script, the follow-up mode that keeps it
# cheap, and the reason it is worth running even for an ordinary wrap.
case "$CTX" in *"audit-scan.py"*) check 0 "names the transcript scanner";; *) check 1 "names the transcript scanner";; esac
case "$CTX" in *"STEP 0"*) check 0 "puts the scan FIRST";; *) check 1 "puts the scan FIRST";; esac
case "$CTX" in *"--quote"*) check 0 "names --quote for per-thread follow-up";; *) check 1 "names --quote for per-thread follow-up";; esac
case "$CTX" in *compaction*) check 0 "gives the after-compaction reason it applies to a normal wrap";; *) check 1 "gives the after-compaction reason it applies to a normal wrap";; esac
# The scanner locates drift; it never judges it. Losing that caveat turns "a memory file changed"
# into "the memory is fine", which is the one misreading that would make the pass worse than none.
case "$CTX" in *"WHERE to look"*) check 0 "says the scan locates drift but does not judge it";; *) check 1 "says the scan locates drift but does not judge it";; esac
# There are now TWO scripts referenced, so the resolved-path check must cover both.
# The invocation is now bare — `--last 1` was REMOVED from the advice (it opts out of
# self-identification), so the path must be matched on the backtick boundary alone.
SCAN2="$(printf '%s' "$CTX" | sed -n 's|.*`\(/[^`]*audit-scan.py\)`.*|\1|p')"
[ -n "$SCAN2" ] && [ -f "$SCAN2" ]
check $? "the scanner pointer names an existing audit-scan.py ($SCAN2)"

# The default self-identifies from CLAUDE_CODE_SESSION_ID as of 0.6.0, so the advice must
# actively steer AWAY from --last 1, which reverts to mtime ordering and can pick a different
# session. Asserting only that the path exists would let the stale invocation come back.
case "$CTX" in *"CLAUDE_CODE_SESSION_ID"*) check 0 "names the env var the default relies on";; *) check 1 "names the env var the default relies on";; esac
case "$CTX" in *"do NOT pass"*) check 0 "warns against --last 1 reverting to mtime picking";; *) check 1 "warns against --last 1 reverting to mtime picking";; esac

case "$CTX" in *"NOT length-based"*) check 0 "states the non-length trigger";; *) check 1 "states the non-length trigger";; esac
# 0.17.5: the always-injected nudge names the keyword wrap and what it adds, so a bare "wrap"
# reaches the full close-out even before the skill body is read.
case "$CTX" in *"keyword wrap"*"harvest-lessons"*"peers"*) check 0 "names the keyword wrap's full close-out";; *) check 1 "names the keyword wrap's full close-out";; esac

# the secret-sweep pointer must carry a RESOLVED absolute path (not the literal
# variable name) and must reach a file that actually exists
case "$CTX" in *'$PLUGIN_ROOT'*) check 1 "pointer path is resolved, not literal";; *) check 0 "pointer path is resolved, not literal";; esac
SCANPATH="$(printf '%s' "$CTX" | sed -n 's|.*`\(/[^`]*redact-secret.py\) --scan-only.*|\1|p')"
[ -n "$SCANPATH" ] && [ -f "$SCANPATH" ]
check $? "pointer names an existing redact-secret.py ($SCANPATH)"
case "$CTX" in *"hand-roll"*) check 0 "warns against hand-rolling a grep";; *) check 1 "warns against hand-rolling a grep";; esac

# --- the absent lane: waypoints.py NOT on PATH ---------------------------------
# The waypoints step is a SOFT dependency. A machine without waypoints must not be told
# about a CLI it does not have, so the nudge text itself must be free of the word --
# not merely accompanied by an instruction to probe. The assertions above cover the
# present lane; these cover the absent one, and both must hold.
#
# Prove the scrub first: a negative result needs a planted positive. If waypoints.py
# still resolves under the scrub, every assertion below is vacuous.
SCRUB_PATH="/usr/bin:/bin"
if ! PATH="$SCRUB_PATH" command -v waypoints.py >/dev/null 2>&1; then
  check 0 "scrub removes waypoints.py (else the absent lane proves nothing)"
else
  check 1 "scrub removes waypoints.py (else the absent lane proves nothing)"
fi
if PATH="$SCRUB_PATH" command -v bash >/dev/null 2>&1; then
  check 0 "scrub still resolves bash (the hook needs it)"
else
  check 1 "scrub still resolves bash (the hook needs it)"
fi

OUT_ABSENT="$(PATH="$SCRUB_PATH" bash "$NUDGE")"
CTX_ABSENT="$(printf '%s' "$OUT_ABSENT" | python3 -c 'import json,sys
d=json.load(sys.stdin)
assert d["hookSpecificOutput"]["hookEventName"]=="SessionStart"
print(d["hookSpecificOutput"]["additionalContext"])')"
check $? "absent lane still emits valid SessionStart JSON"

# A bash-level conditional is easy to get wrong in a way that truncates the heredoc and
# emits a half-written object; the parse above already failed in that case, so this one
# only guards the case where the JSON is valid but the text is not what it should be.
case "$OUT_ABSENT" in *hookSpecificOutput*) check 0 "absent lane keeps the hook envelope";; *) check 1 "absent lane keeps the hook envelope";; esac

LC_ABSENT="$(printf '%s' "$CTX_ABSENT" | tr '[:upper:]' '[:lower:]')"
# The nudge substitutes RESOLVED absolute paths for the two scripts, so a checkout directory
# whose name happens to contain "waypoints" (this worktree is .wt/ale-waypoints) would otherwise
# trip the assertion below without any prose leak at all. Replace the root with a placeholder
# first: what is asserted is that the PROSE never names the integration.
WT_ROOT="$(cd "$HERE/.." && pwd)"
PROSE_ABSENT="$(printf '%s' "$CTX_ABSENT" | sed "s|$WT_ROOT|<PLUGIN_ROOT>|g")"
LC_ABSENT="$(printf '%s' "$PROSE_ABSENT" | tr '[:upper:]' '[:lower:]')"
case "$LC_ABSENT" in *waypoint*) check 1 "absent lane never names waypoints";; *) check 0 "absent lane never names waypoints";; esac
case "$LC_ABSENT" in *"follow-up store"*) check 0 "absent lane still covers the follow-up store surface";; *) check 1 "absent lane still covers the follow-up store surface";; esac
case "$LC_ABSENT" in *redundant*orphaned*) check 0 "absent lane keeps the core reminder";; *) check 1 "absent lane keeps the core reminder";; esac
case "$LC_ABSENT" in *"audit-scan.py"*) check 0 "absent lane still names the scanner";; *) check 1 "absent lane still names the scanner";; esac

[ "$fail" = 0 ] && echo "ALL PASS" || { echo "FAILURES"; exit 1; }
