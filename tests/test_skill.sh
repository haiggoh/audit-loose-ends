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
SKILL_REF="$HERE/../skills/audit-loose-ends/references/waypoints.md"
fail=0
check() { if [ "$1" = 0 ]; then echo "  ok: $2"; else echo "  FAIL: $2"; fail=1; fi; }
has() { grep -qF -- "$2" "$SKILL"; check $? "$1"; }
# The store's prose lives in its own file, read only after Step 0's verdict names a store, so the
# assertions below are repointed rather than deleted -- the store-present behaviour stays pinned.
has_ref() { grep -qF -- "$2" "$SKILL_REF"; check $? "$1"; }

[ -f "$SKILL" ]; check $? "SKILL.md exists"

# --- the release half of the follow-up-store step (in its reference file) ---
has_ref "names the resolve command"                  'waypoints.py resolve'
has_ref "points at the waiting view"                 'waypoints.py list --waiting'
has_ref "gives the manual release command"           'waypoints.py triage <id> --clear'
has_ref "states the done -> resolve -> prune order"  '`done` → `resolve` → `prune`'

# `resolve` is target-done-driven, so the two things it CANNOT do must both be stated, or a reader
# reasonably assumes running it discharges the whole duty.
grep -qi 'milestone is descriptive' "$SKILL_REF"; check $? "says the milestone is not evaluated by the CLI"
grep -qi 'dangling target' "$SKILL_REF";          check $? "covers dangling/stale waiting targets"
grep -qF 'triage <id> --waiting-on' "$SKILL_REF"; check $? "gives the repoint command for a dangling target"

# Releasing must be framed as the SAME defect class as a stale done-flag, not an optional extra --
# that framing is why it belongs in a reconciliation pass at all.
grep -qi 'hides work that is ready\|the other way' "$SKILL_REF"; check $? "frames a false block as reconciliation drift"

# --- soft dependency must cover the NEWER subcommand too, not just the CLI's presence ---
grep -qi 'unrecognised-command\|unrecognized-command' "$SKILL_REF"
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
has_ref "still documents prune"        'waypoints.py prune'
has_ref "still documents the archive"  'waypoints.py archive list'
grep -qi 'never hand-edit\|Do NOT substitute a hand-edit' "$SKILL_REF"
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
# 0.18.0: the unread-result rule moved into the scanner; the prose must read its line.
has "I3 an unread background result counts"      'UNREAD BACKGROUND RESULTS'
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
grep -qF 'runs it by default' "$HARVEST"; check $? "harvest runs by default on a keyword wrap"

# --- waypoints is a SOFT dependency, so its prose lives in its own file, read only after a
# successful probe. The body must NOT carry the commands: a skill body is loaded whole into
# context on every machine, so naming the CLI there leaks it to machines that do not have it.
# These assertions are the reason the split exists; the present-lane ones above are repointed
# at $SKILL_REF rather than deleted, so the waypoints-present behaviour stays pinned.
[ -f "$SKILL_REF" ]; check $? "the waypoints extension file exists"
has_in_ref() { grep -qF -- "$2" "$SKILL_REF"; check $? "$1"; }
has_in_ref "extension documents done"              'waypoints.py done <id> --evidence'
has_in_ref "extension documents resolve"           'waypoints.py resolve'
has_in_ref "extension documents prune"             'waypoints.py prune'
has_in_ref "extension documents the waiting view"  'waypoints.py list --waiting'
has_in_ref "extension documents manual release"    'waypoints.py triage <id> --clear'
has_in_ref "extension documents the archive"       'waypoints.py archive list'

if grep -qiE 'waypoint' "$SKILL"; then
  check 1 "the skill body itself never names waypoints"
else
  check 0 "the skill body itself never names waypoints"
fi
# The body cannot probe for a CLI it must not name, so the SCANNER decides and the body reads its
# verdict. Assert both halves: the body asks for the verdict, and it never names a store itself.
has "the body asks for the scanner's store verdict" '`follow-up store:`'
grep -qi 'never name a store' "$SKILL"; check $? "the body forbids naming a store in prose"
# The extension file is the ONLY place the commands may live, so it must be guarded the same way
# the body is: a stray copy left in the body would reintroduce the leak this split removes.
grep -qi 'soft dependency' "$SKILL_REF"; check $? "extension file is marked a soft dependency"

# --- two modes (0.17.3, spec 2026-12-21): a keyword wrap is the FULL close-out ---
# "wrap" / "wrap it up" / "let's wrap" typed standalone must flip three defaults, not just label
# them: harvest-lessons RUNS (not offers), Open/Next-session items are RECORDED (not named or
# offered), and peer/walled-parent state is DELIVERED (the user is never the message bus).
has "the two modes are named"                     'keyword wrap'
has "keyword wrap runs harvest-lessons"           'run it instead of offering'
has "open items recorded durably at keyword wrap" 'record the item in its home durably'
grep -qi 'walled' "$SKILL"; check $? "covers walled parents (parked behind a budget wall)"
has "the deliver duty is stated"                  'never the message bus'
has "description names the bare wrap keyword"     "\"let's wrap\""

# --- the closing report records next-session suggestions (two-mode spec 2026-12-21) ---
# 0.17.0 listed suggestions and nothing wrote them down; the 2026-12-15 fix made the wrap OFFER.
# The keyword wrap now goes further and RECORDS by default (user spec 2026-12-21: acted upon, not
# asked) -- the offer stays the rule for every NON-keyword trigger, and both halves are pinned.
# Substrings are chosen to survive line wrapping and the repo's own 1500-word skill budget: assert
# the distinctive fragment, not a sentence that a re-flow would break.
has "keyword wrap records next-session suggestions" 'Record each one'
has "non-keyword triggers still offer"              'On other triggers, offer'
has "names the memory destination"                  'memory directory'
has "nothing saved unaccepted on non-keyword"       'Nothing is saved until'
# Closing one later must carry a verdict: an archive entry is read as a resolution, so a bare rm
# manufactures history (obs 0267).
has "closing needs a verdict, not a bare rm"        'bare `rm`'

# --- 0.17.5: the keyword wrap closes the gaps the 0.17.3 review found against the spec ---
# A bare "wrap" must never stop to prompt: harvest's >~15-candidate category question is skipped
# on a keyword wrap (real wraps measured 21-24 candidates on 2026-12-22).
grep -qF 'never stop to ask which categories' "$HARVEST"; check $? "keyword wrap: harvest never asks which categories"
# User 2026-12-22: no hard cap -- a long session's many real lessons must not be dropped; cost is
# controlled by dismissing plain noise first, not by a total.
grep -qF 'never drop candidates' "$HARVEST"; check $? "keyword wrap: harvest never drops candidates to a cap"
grep -qF 'from the candidate line alone' "$HARVEST"; check $? "keyword wrap: noise is dismissed before quoting"
if grep -qF 'until the budget is spent' "$HARVEST"; then check 1 "no total cap on keyword-wrap harvest"; else check 0 "no total cap on keyword-wrap harvest"; fi
# "Anything open that THIS session should handle?" means DO it, not only record it.
has "keyword wrap finishes what this session can"   'finish it now'
# "Should we close out of this session?" gets an explicit verdict.
has "closing ends with a session verdict"           '**Session verdict**'
has "the verdict can say keep going, with why"      'keep going'
# Background work in walled parents / peers this session waits on, and how to find them.
has "still-running covers peer/parent tasks"        'background work a walled parent started'
# Review 2026-12-22 (Gemini 3.8 Flash): parked/deferred items are never auto-finished, and the
# verdict and All-clear agree on order -- All-clear only on a close verdict.
has "auto-finish skips parked/deferred items"       'not parked or deferred by the user'
has "all-clear requires a close verdict"            'the verdict is **it'"'"'s a wrap**'
has "walled parents are found via lineage records"  'lineage record'
has "description hands the wrap keywords to the wrap skill" '("wrap", "wrap up", "wrap it up", "let'"'"'s wrap") belongs to the wrap skill'

# --- 0.18.0: the deterministic wrap rules are computed by the scanner; the prose reads its lines ---
# Each pointer below replaces a prose rule the scanner now enforces (Task 6 deletion review maps
# every removed sentence to the line that carries it). The judgement halves stay pinned above.
has "mode decision reads the scanner's MODE line"    'MODE line'
has "deliver reads the PEERS line for the audience"  'PEERS'
has "still-running reads the scanner's line"         'STILL RUNNING'
has "unread results read the UNREAD line"            'UNREAD BACKGROUND RESULTS'
has "verdict reads the prefill line"                 'SESSION VERDICT (prefill)'
grep -qF 'seen by harvest' "$HARVEST"; check $? "harvest reads the scanner's re-detection marks"

# --- 0.19.0 (spec 2026-12-23): wrap is its own skill — a checkpoint that ASKS, never a stand-down ---
# User: "wrap was not meant as a standdown order"; it is "Is it a wrap already? Or do we need to keep
# going?". Pinned: the slash mark, the three always-named disclosures, nothing stopped without a
# close-out, the full harvest on every wrap, and the verdict as a recommendation.
WRAP="$HERE/../skills/wrap/SKILL.md"
whas() { grep -qF -- "$2" "$WRAP"; check $? "wrap: $1"; }
[ -f "$WRAP" ]; check $? "wrap/SKILL.md exists (so /wrap and /audit-loose-ends:wrap resolve)"
grep -q '^name: wrap$' "$WRAP"; check $? "wrap: skill name is wrap"
whas "description names the bare keywords"       "let's wrap"
whas "description names /wrap"                   '/wrap'
whas "leads with the slate and the question"     '`🎬 It'"'"'s a wrap?`'
whas "a close verdict says it literally"         '`🎬 It'"'"'s a wrap.`'
whas "checkpoint, not a stand-down"              'checkpoint, not a stand-down'
whas "stops no background task"                  'stops **no** background task'
whas "abandons no queued commitment"             'gives up **no** queued commitment'
whas "names unowned WIP"                         'Unowned work in progress'
whas "names peers waiting"                       'Peers waiting on this session'
whas "names own background work"                 'Own background work being waited on'
whas "the three are named even when empty"       'with `none` when empty'
whas "recommends keep going while any remain"    'recommend **keep going**'
whas "closing out needs the user"                'Explicit close-out'
whas "harvest runs on every wrap"                'Run **harvest-lessons** on every candidate'
if grep -qF 'AUDIT_HARVEST' "$WRAP"; then check 1 "wrap: names no control nothing reads (AUDIT_HARVEST)"; else check 0 "wrap: names no control nothing reads (AUDIT_HARVEST)"; fi
whas "runs the full audit procedure"             'Run the **audit-loose-ends** procedure in full'
if grep -qF '⚡' "$WRAP" && ! grep -qF 'never ⚡️' "$WRAP"; then check 1 "wrap: never brands with ⚡️"; else check 0 "wrap: never brands with ⚡️"; fi
has "audit skill points keyword wraps to the wrap skill" 'belongs to the **wrap** skill'
has "verdict is a recommendation, never a stand-down"    'never an order to'

if [ "$fail" = 0 ]; then echo "ALL PASS"; else echo "FAILURES"; exit 1; fi
