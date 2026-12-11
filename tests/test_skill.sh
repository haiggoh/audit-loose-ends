#!/usr/bin/env bash
# Framework-free content test for skills/audit-loose-ends/SKILL.md.
#
# The skill is prose, so what it "does" is only whatever a reader can act on. These assertions
# pin the parts that are load-bearing INSTRUCTIONS rather than explanation -- specifically the
# `waiting`-release contract, whose whole point is that the CLI cannot do half of it. If someone
# trims the prose and drops the hand-judgement half, `resolve` alone silently leaves milestone-met
# items parked forever, and nothing else in the repo would notice.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SKILL="$HERE/../skills/audit-loose-ends/SKILL.md"
fail=0
check() { if [ "$1" = 0 ]; then echo "  ok: $2"; else echo "  FAIL: $2"; fail=1; fi; }
has() { grep -qF -- "$2" "$SKILL"; check $? "$1"; }

[ -f "$SKILL" ]; check $? "SKILL.md exists"

# --- the release half of the waypoints step ---
has "names the resolve command"                  'waypoints.py resolve'
has "points at the waiting view"                 'waypoints.py list --waiting'
has "gives the manual release command"           'waypoints.py triage <id> --clear'
has "states the done -> resolve -> prune order"  '`done` → `resolve` → `prune`'

# `resolve` is target-done-driven, so the two things it CANNOT do must both be stated, or a reader
# reasonably assumes running it discharges the whole duty.
grep -qi 'milestone is descriptive' "$SKILL"; check $? "says the milestone is not evaluated by the CLI"
grep -qi 'dangling target' "$SKILL";          check $? "covers dangling/stale waiting targets"
grep -qF 'triage <id> --waiting-on' "$SKILL"; check $? "gives the repoint command for a dangling target"

# Releasing must be framed as the SAME defect class as a stale done-flag, not an optional extra --
# that framing is why it belongs in a reconciliation pass at all.
grep -qi 'hides work that is ready\|the other way' "$SKILL"; check $? "frames a false block as reconciliation drift"

# --- soft dependency must cover the NEWER subcommand too, not just the CLI's presence ---
grep -qF 'command -v waypoints.py' "$SKILL"; check $? "the CLI presence probe is still documented"
grep -qi 'unrecognised-command\|unrecognized-command' "$SKILL"
check $? "handles a waypoints too old to have resolve"

# --- step 0: scan the transcript rather than resuming the session ---
has "documents the transcript scanner"        'scripts/audit-scan.py'
has "shows the exclude-the-live-session form" '--exclude'
has "documents --quote for follow-ups"        '--quote'
grep -qi 'step 0' "$SKILL";               check $? "the scan is positioned as step zero"
grep -qi 'fresh' "$SKILL";                check $? "frames it as auditing from a FRESH session"
grep -qi 'compaction' "$SKILL";            check $? "gives the after-compaction reason for an ordinary wrap"
grep -qi 'cc-transcript' "$SKILL";         check $? "points at the distiller for the different question"
# The most dangerous misreading: treating "the scan found the file" as "the record is fine".
grep -qi 'not a substitute\|never whether the change is correct' "$SKILL"
check $? "states the scan locates drift without judging it"
grep -qi 'Steps 1.6 are still the looking\|still the looking' "$SKILL"
check $? "keeps the surface checks mandatory after the scan"

# --- a credential can land in the TRANSCRIPT, not only in a file ---
# The file scanner cannot reach this class, so the skill has to carry it. Asserted on the shape of
# the guidance, not just the word "token", so weakening it to a vague warning fails.
has "names a credential-bearing endpoint"      '/token'
has "explains why base64 survives a glance"    'base64'
has "prescribes testing auth by STATUS"        "%{http_code}"
grep -qi 'never by content\|never print' "$SKILL"
check $? "forbids printing the response body"
grep -qi 'rotat' "$SKILL"
check $? "names rotation as the remedy once printed"

# --- the standing prune contract must survive this change ---
has "still documents prune"        'waypoints.py prune'
has "still documents the archive"  'waypoints.py archive list'
grep -qi 'never hand-edit\|Do NOT substitute a hand-edit' "$SKILL"
check $? "still forbids hand-editing the store"

# --- the closing report (0.13.17): serve the loose ends, don't ask the user for them ---
grep -qi 'closing report' "$SKILL";       check $? "has a closing-report section"
has "serves the loose ends"               'serve the loose ends'
grep -qi 'not asking' "$SKILL";           check $? "presents the list instead of asking the user for it"
grep -qi 'deliberately parked' "$SKILL";  check $? "covers noticed-but-parked findings, not only tracked tasks"
grep -qi 'receipts' "$SKILL";             check $? "an all-clear is allowed only with named receipts"

# --- the closing report (0.13.20): three answers, exact all-clear, concise style (spec 2026-12-10) ---
has "R1 the report is the wrap's last block"      'last block'
has "R2 excludes work a concurrent session owns"  'concurrent session'
grep -qi 'still running' "$SKILL";                check $? "R3 has a still-running block"
has "R3 each running item gets a close verdict"   'safe to close'
has "R3 ...or a wait verdict"                     'worth waiting'
has "I2/R10 unsure ownership stays Open"          'Unsure → keep it in Open'
has "R4 never generic backlog"                    'never generic backlog'
has "I1 all-clear may carry a next-session line"  'optional next-session line'
has "I3 an unread background result counts"      'never read'
has "R4 follow-ups must continue this work"       'natural continuation'
has "R5 the questions are not printed"            'never print the questions'
has "R6 exact all-clear, first form"              'No loose ends remain open from this session.'
has "R6 exact all-clear, second form"             'All loose ends tied.'
has "R6 sendoff reads the clock, never guesses"   'read the clock'
has "R7 STE-inspired style rule"                  'Simplified Technical English'
has "R9 a deferred planned step is Open, not Next" 'already discussed, planned or deferred'
has "R10 handing off an item names the session"   'name that session'
# verify-state.py shipped in 0.9.0 and the CHANGELOG said the wrap runs it, but no SKILL.md ever
# did (found 2026-12-11) — pin the call itself. What to do with its findings (relay the VERDICT,
# ask about G8 leftovers) is printed by verify-state.py, pinned in tests/test_verify_state.sh:
# the skill is at its 1500-word budget, and the tool's output is what the wrap reads then.
has "R11 the wrap runs verify-state on the scanned repos" '"$CLAUDE_PLUGIN_ROOT/scripts/verify-state.py" --from-scan'
HARVEST="$HERE/../skills/harvest-lessons/SKILL.md"
grep -qF '| Candidate | Verdict | Where |' "$HARVEST"; check $? "R8 harvest report is one table"
grep -qF 'Simplified Technical English' "$HARVEST";   check $? "R8 harvest report follows the style rule"

[ "$fail" = 0 ] && echo "ALL PASS" || { echo "FAILURES"; exit 1; }
