#!/usr/bin/env bash
# test_no_waypoints_in_shipped_prose.sh -- the whole-repo leak receipt.
#
# The follow-up store is a SOFT dependency. A machine without it must never be told about it, and
# a skill body or an injected nudge is loaded into context on EVERY machine -- so the leak is
# structural, not editorial, and a checklist cannot catch it. This is the single check that makes
# "waypoints is fully optional" a MEASURED claim rather than a remembered one.
#
# Two kinds of surface, checked two different ways, and the difference matters:
#   * STATIC prose  -- grep the file. The body must not contain the word at all.
#   * GENERATED text -- the nudge and the scanner digest legitimately CONTAIN the store's name in
#     their source (the gated clause, the probe, the section label), so grepping the file proves
#     nothing and would flag correct code. These are EXECUTED under a PATH scrub and their OUTPUT
#     is checked instead.
#
# Both generated-text lanes carry a planted positive proving the scrub actually removes the CLI;
# without it, an "absent" result is indistinguishable from a broken check.
#
# SCOPE, stated because a guarantee it does not give is worse than no guard: this checks the
# plugin's OWN text -- its prose, its labels, its hook output. It does NOT, and cannot, check what
# an audited TRANSCRIPT contains. A session that discussed the store will make the digest quote it,
# and that is a correct report of what happened, not the plugin naming a store to a machine that
# lacks one. Extending the check to the whole digest would make it impossible to pass (any session
# about the store trips it) while also suppressing real findings. The residual leak surface the
# review named -- unbacked-claim lines, durable paths, quoted commands -- is therefore OUT OF SCOPE
# BY DESIGN, and the deliberate boundary is the record of that decision.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
SCRUB_PATH="/usr/bin:/bin"
fail=0
check() { if [ "$1" = 0 ]; then echo "  ok: $2"; else echo "  FAIL: $2"; fail=1; fi; }

case "${1:-}" in
  -h|--help)
    cat <<'HELP'
test_no_waypoints_in_shipped_prose.sh -- assert the plugin never names the follow-up store when
                                        that store is not installed.

usage: test_no_waypoints_in_shipped_prose.sh [--help]

Checks two kinds of surface:
  static prose   skills/*/SKILL.md, .claude-plugin/plugin.json, templates/  -> grep the file
  generated text hooks/nudge.sh, scripts/audit-scan.py                       -> run under a PATH
                 scrub and check the EMITTED text, because their source legitimately names the
                 store inside a gated clause

Environment:
  PATH            the scrub uses /usr/bin:/bin; a machine whose store CLI lives there would make
                  both lanes vacuous, so the script verifies the scrub first and says so
HELP
    exit 0 ;;
esac

# --- the scrub must work, or every generated-text assertion below is vacuous ---
if ! PATH="$SCRUB_PATH" command -v waypoints.py >/dev/null 2>&1; then
  check 0 "scrub removes the store CLI (planted positive for the absent lanes)"
else
  check 1 "scrub removes the store CLI -- the store resolves under $SCRUB_PATH, so the absent lanes prove nothing"
fi
PATH="$SCRUB_PATH" command -v bash >/dev/null 2>&1
check $? "scrub still resolves bash (the hook needs it)"

# --- static prose: the word must not appear at all ---
for f in skills/audit-loose-ends/SKILL.md skills/harvest-lessons/SKILL.md \
         .claude-plugin/plugin.json templates/custom-instructions.md; do
  if grep -qiE 'waypoint' "$ROOT/$f"; then
    check 1 "static prose is store-free: $f"
    grep -niE 'waypoint' "$ROOT/$f" | head -3 | sed 's/^/        /'
  else
    check 0 "static prose is store-free: $f"
  fi
done

# --- generated text: run it under the scrub and check what it EMITS ---
nudge_out="$(PATH="$SCRUB_PATH" bash "$ROOT/hooks/nudge.sh" 2>/dev/null)"
# The nudge substitutes resolved absolute paths, so a checkout directory containing the word would
# otherwise trip the assertion with no prose leak at all.
nudge_prose="$(printf '%s' "$nudge_out" | sed "s|$ROOT|<PLUGIN_ROOT>|g")"
if printf '%s' "$nudge_prose" | grep -qi 'waypoint'; then
  check 1 "emitted nudge never names the store when it is absent"
else
  check 0 "emitted nudge never names the store when it is absent"
fi
printf '%s' "$nudge_out" | python3 -c 'import json,sys; json.load(sys.stdin)' >/dev/null 2>&1
check $? "emitted nudge is still one valid JSON object"

# The digest prints the transcript's own path and branch, which on this checkout contain the word,
# so assert on the scanner's LABELS rather than the whole digest.
scan_out="$(PATH="$SCRUB_PATH" python3 "$ROOT/scripts/audit-scan.py" "$ROOT/tests/fixtures/scan-corpus.txt" 2>/dev/null)"
if printf '%s' "$scan_out" | grep -q 'WAYPOINTS COMMANDS RUN'; then
  check 1 "absent digest emits no store-command section"
else
  check 0 "absent digest emits no store-command section"
fi
if printf '%s' "$scan_out" | grep -q 'follow-up store: none'; then
  check 0 "absent digest reports the store verdict as none"
else
  check 1 "absent digest reports the store verdict as none"
fi

# --- and the PRESENT lane must still work, or the above is a deleted feature, not a gate ---
if command -v waypoints.py >/dev/null 2>&1; then
  bash "$ROOT/hooks/nudge.sh" 2>/dev/null | grep -q 'waypoints.py done'
  check $? "present lane still carries the store clause"
  python3 "$ROOT/scripts/audit-scan.py" "$ROOT/tests/fixtures/scan-corpus.txt" 2>/dev/null \
    | grep -q 'follow-up store: waypoints'
  check $? "present lane still names the store in the digest"
else
  check 1 "present lane is real: the store CLI is not on PATH, so its two assertions were skipped"
fi

[ "$fail" = 0 ] && echo "ALL PASS" || { echo "FAILURES"; exit 1; }