# Waypoints as a Truly Optional Integration + Recording "Next Session" Suggestions

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (native execution by
> standing user decision 2026-11-05 — memory `plans-execute-native`; do NOT offer the
> subagent-driven alternative at handoff). Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** completed

> **Lasting Plans:** when every task below is done, set the Status line to `completed` by running
> `lasting-plans complete "docs/plans/2026-12-15-waypoints-optional-integration.md"` as the closing step.

**Goal:** Make `audit-loose-ends` fully invisible about waypoints when waypoints is not installed —
and when it IS installed, behave exactly as it does today — plus offer the closing report's
"Next session" suggestions for recording (a waypoint when present, a `project` memory when absent).

**Architecture:** One skill, one probe, one extension file. Each surface that can mention waypoints is
gated at the layer that GENERATES its text: `hooks/nudge.sh` builds the waypoints clause only after a
bash-level `command -v waypoints.py`; `skills/audit-loose-ends/SKILL.md` step 6 probes and then reads
`skills/audit-loose-ends/references/waypoints.md` (the entire waypoints command reference, moved
verbatim);
`scripts/audit-scan.py` prints a `follow-up store:` verdict in its header so the body's behaviour is
decided by the script, not by prose. A second skill copy is rejected — see "Decisions".

**Tech Stack:** bash 3.2 (floor pinned by `rtc-ship.json`), Python 3 stdlib-only, GNU parallel for the
test gate. No new dependencies.

**Spec:** `~/.claude/plans/wrap-next-steps-waypoints.md` (the user's request, verbatim). The executor
reads both. The takeover handoff that produced this plan is
`~/.local/state/free-agents/takeovers/tk-20261215121350-6c34e587-cost-tracker-wrap-next-steps-waypoints/handoff.md`.

## Global Constraints

- **Repo:** `~/ClaudeWorkspace/audit-loose-ends`, branch `main`, clean at `471b1ff`, remote
  `https://github.com/haiggoh/audit-loose-ends.git`. (confirmed live, 2026-12-15)
- **Work in a worktree**, never by switching `main` in the primary checkout: the plugin installer and
  `rtc-ship.sh` resolve through this repo. Create it in Task 0.
- **Never hand-edit `portable/**`** — it is a build artifact of `scripts/build-portable.py`. Every
  change reaches it only by re-running the builder.
- **Never edit `CHANGELOG.md` history.** Its ~60 waypoints mentions are a record of what shipped. Add
  the new 0.17.0 entry at the top; touch nothing below it.
- **Never hand-edit `~/.claude/waypoints.json`** — route every change through `waypoints.py`.
- **Test gate** (pinned in `rtc-ship.json`, run it verbatim):
  ```sh
  { echo 'python3 tests/test_audit_scan.py'; for t in tests/test_*.sh; do echo "bash $t"; done; echo 'PY="$(command -v python3)"; "$PY" -c "import pytest" 2>/dev/null || PY="$HOME/.local/pipx/venvs/pytest/bin/python"; "$PY" -m pytest -q tests/test_portable.py tests/test_d19_titles.py'; } | parallel --will-cite -j 12
  ```
  Exit status = number of failed jobs. **0 failed is the only pass.**
- **Shell floor 3.2** (`/bin/bash`, no `declare -A`), pinned by `sh tests/test_doors.sh`.
- **Version surfaces** (pinned by `tests/test_version_consistency.sh`): `.claude-plugin/plugin.json`
  `"version"`, and the CHANGELOG's newest `## [x.y.z]` heading. `portable/` copies are regenerated.
- **Milestone QC is mandatory** (CLAUDE.md, user 2026-11-30): after each of Tasks 1–5, run one
  out-of-family `/offload` dispatch (`bin/free-agent-tool.py`, `avoid_family: mistral`) reviewing that
  task's diff, and record the verdict in the task. Playbook:
  `~/.claude/plans/_PLAYBOOKS/Playbook-milestone-qc-offload-test-proof.md`.
- **Every new guard is mutation-checked:** plant the known-bad variant, watch the new test go RED,
  restore, watch it GREEN. A guard never seen red is not a guard.

## Playbooks applied

- **`Playbook-milestone-qc-offload-test-proof.md`** — APPLIED. Scope fits directly (per-milestone
  out-of-family dispatch, every proposed mutation RED, delivery-shaped receipts). Folded into each
  task's final step.
- **`Playbook-portable-repos.md`** — APPLIED, narrowly. Scope fits only the `portable/` regeneration
  step (Task 6): never hand-edit the derived copy, let the builder own it. Its "audit every repo for
  portability debt" sweep is NOT in scope — found debt becomes a waypoint, not an unasked task.
- **`Playbook-autopilot-waypoint-cleanup-release.md`** — NOT applied to the implementation. Its scope
  is *closing* waypoints in an autopilot run, which this plan does not do. Two of its rules are
  adopted as constraints because observation 0267 makes them binding here: close substantive items
  only with `done --evidence` or `done --no-evidence "<verdict>"`, never `rm`.
- **`Playbook-classify-memory-index.md`**, `Playbook-seat-aware-pane-mod.md`,
  `Playbook-split-monolithic-test-suites.md` — scopes do not match; skipped.
- Baseline entries from `references/baseline-practices.md` (milestone QC, right-sized tests, graceful
  degradation) are covered by the applied playbooks above.

## Decisions (and the rejected alternative)

1. **Two skill versions + a deterministic router — REJECTED.** The source session proposed this and
   then doubted it; the doubt is correct, for three reasons it had not finished checking:
   (a) a skill is loaded by NAME, so a router cannot redirect which file the harness reads;
   (b) this repo already ships a THIRD copy of the skill body — `portable/skills/…/SKILL.md`, built by
   `scripts/build-portable.py` — so "two versions" is really three, and the builder would have to
   know which to emit;
   (c) two 173-line bodies drift. **One skill + neutral prose + a probed extension file** is the only
   design that does not multiply the copies.
2. **The gate lives where the text is generated, not in a skill-body branch.** A skill body is loaded
   whole into context and cannot branch on a runtime probe at load time. So: `nudge.sh` gates in bash
   (deterministic, and the task-observer probe in the same file is the pattern to copy);
   `SKILL.md` gates by *reading `waypoints.md` only after a successful probe*; `audit-scan.py` gates by
   printing the verdict. The skill body never contains the waypoints command list.
3. **`scripts/waypoint-reconcile.py` is NOT renamed or restructured.** Confirmed soft already
   (`scripts/waypoint-reconcile.py:19-25` — nothing imported at load time, `--help` and argument
   errors never depend on waypoints, absent waypoints ⇒ "nothing to reconcile"). Its name and
   `--help` mentioning waypoints is correct: it is only ever invoked from inside the gated extension
   file. Renaming would break `tests/test_waypoint_reconcile_optional.sh` and the CHANGELOG record for
   no behavioural gain.
4. **`.claude/rules/dev-audit-loose-ends-project.md` (8 mentions) is OUT of scope.** Confirmed not
   shipped: it is absent from `COPY_FILES` in `scripts/build-portable.py:59-72` and from `portable/`.
   It is a dev-scoped rule for a machine where waypoints IS installed. Recorded here so the decision
   is not re-litigated; revisit only if the rule is ever shipped.
5. **The "Next session" offer is prose, not a new script.** YAGNI: the model offers, the user
   accepts, the existing `waypoints.py add` or a memory Write does the recording. No new binary.

## Phase 0 — Forced preflight (read-only; no mutation before this passes)

Write these three sentences into the task log before any edit, then run the discovery:

> *If Tasks 1–7 land, a machine without waypoints installed sees zero occurrences of the word
> "waypoints" in anything `audit-loose-ends` injects, while a machine with it installed behaves
> exactly as 0.16.5 does — proven by the same test suite asserting both cases.*
>
> *The most likely way this fails is that one surface is neutralized while another still names it, so
> the gate is a whole-repo grep over the SHIPPED file list, not a checklist.*
>
> *The second most likely failure is that the waypoints-present path is silently broken by the
> neutralization, so every task keeps a "present" test that pins today's behaviour verbatim.*

- [x] **Step 0.1: Confirm the source, not a derived copy.** `git -C ~/ClaudeWorkspace/audit-loose-ends rev-parse --abbrev-ref HEAD` → `main`; `git status --porcelain` → empty. If not, STOP.
- [x] **Step 0.2: Record the shipped file list.** `grep -n "COPY_FILES" -A 20 scripts/build-portable.py` — these are the ONLY files whose prose can leak. Confirm `.claude/rules/` and `templates/` are absent from it (Decision 4 depends on this).
- [x] **Step 0.3: Baseline the test gate.** Run the verbatim command from Global Constraints. Record the
  pass/fail count. **A pre-existing failure is a blocker, not a baseline.**
  *Verified baseline at 0.16.5 (`471b1ff`), 2026-12-15, serial run: `python3 tests/test_audit_scan.py`
  exit 0; 0 of 13 `tests/test_*.sh` suites failed. Re-run to confirm — a red baseline means the plan's
  RED steps prove nothing.*
- [x] **Step 0.4: Baseline the leak, so "zero" is a measured claim.** Record the count of `waypoint` (case-insensitive) per shipped file:
  ```sh
  cd ~/ClaudeWorkspace/audit-loose-ends
  for f in .claude-plugin/plugin.json hooks/nudge.sh skills/audit-loose-ends/SKILL.md \
           skills/harvest-lessons/SKILL.md scripts/audit-scan.py; do
    printf '%4d  %s\n' "$(grep -ciE waypoint "$f")" "$f"; done
  ```
  Expected at 0.16.5: `2` (manifest), `1` (nudge), `22` (SKILL.md), `1` (harvest-lessons), `42` (audit-scan). **Write these numbers down — Task 7's "zero leak" receipt compares against them.**
- [x] **Step 0.5: Probe the absence lane for real.** `command -v waypoints.py` on this machine → present (confirmed live 2026-12-15). The absent lane is therefore UNTESTED here and every task must simulate it — see Global Constraints on mutation-checking and Task 1's `PATH` scrub technique.
- [x] **Step 0.6: Create the worktree.** `git -C ~/ClaudeWorkspace/audit-loose-ends worktree add "$HOME/ClaudeWorkspace/.wt/ale-waypoints" -b feat/waypoints-optional` then bootstrap nothing (Python stdlib only). **All remaining work happens in that worktree.**
- [x] **Step 0.7: Commit this plan on `main` in the primary checkout**, staged by path — it is a record, like the repo's existing `docs/plans/2026-11-09-*.md`:
  ```sh
  git -C ~/ClaudeWorkspace/audit-loose-ends add docs/plans/2026-12-15-waypoints-optional-integration.md
  git -C ~/ClaudeWorkspace/audit-loose-ends commit -m "docs(plan): waypoints as an optional integration + recording next-session suggestions"
  ```

---

## Task 1: Gate `hooks/nudge.sh` on a real probe (the worst leak)

**Files:**
- Modify: `hooks/nudge.sh`
- Test: `tests/test_nudge.sh`

**Interfaces:**
- Consumes: nothing — this is the first task.
- Produces: `nudge.sh` emits a waypoints-free nudge when `waypoints.py` is absent, and byte-identical
  waypoints wording to 0.16.5 when it is present. Task 2's skill body relies on the same probe
  command existing, so use exactly `command -v waypoints.py`.

**Why this task is first:** `nudge.sh` is a SessionStart hook — its text is injected into EVERY
session's context, on every machine, whether or not waypoints exists. `hooks/nudge.sh` currently
hardcodes `waypoints.py done/resolve/prune/triage` into the nudge body unconditionally, so a machine
without waypoints already reads instructions for a CLI it does not have. It already probes for
`task-observer` in the same file — copy that pattern, do not invent one.

- [x] **Step 1.1: Confirm the scrub still removes `waypoints.py` (the technique is pre-verified).**
  ```sh
  command -v waypoints.py            # this machine: .../plugins/cache/haiggoh/waypoints/0.21.2/bin/waypoints.py
  PATH=/usr/bin:/bin command -v waypoints.py ; echo "EXIT:$?"   # must print EXIT:1
  PATH=/usr/bin:/bin command -v bash ; PATH=/usr/bin:/bin command -v grep   # must both resolve
  ```
  Verified live 2026-12-15: the scrub yields **EXIT:1** for `waypoints.py` while `bash` (`/bin/bash`)
  and `grep` still resolve. **Re-run it anyway** — the waypoints plugin version can change, and a
  different install location can defeat the scrub. `EXIT:1` is the planted positive that makes the
  absent-lane assertions meaningful; an unproven negative proves nothing.
- [x] **Step 1.2: Write the failing tests in `tests/test_nudge.sh`.**

  Keep every existing assertion (they pin the waypoints-present path and must not be weakened). Add a
  second lane that runs the hook with the scrubbed PATH, and three assertions:

  ```sh
  # --- absent lane: waypoints.py NOT on PATH ---
  run_without_waypoints() { PATH=/usr/bin:/bin bash "$HOOK"; }   # adjust to the scrub proven in 1.1
  OUT_ABSENT="$(run_without_waypoints)"
  case "$OUT_ABSENT" in *waypoint*) check 1 "nudge never names waypoints when the CLI is absent";;
                             *) check 0 "nudge never names waypoints when the CLI is absent";; esac
  case "$OUT_ABSENT" in *"follow-up store"*) check 0 "nudge still covers the follow-up store surface";;
                             *) check 1 "nudge still covers the follow-up store surface";; esac
  # the emitted JSON must still be exactly one valid object
  printf '%s' "$OUT_ABSENT" | python3 -c 'import json,sys; json.load(sys.stdin)' \
    && check 0 "absent lane still emits one valid JSON object" || check 1 "absent lane still emits one valid JSON object"
  ```
  The third assertion matters: a bash-level conditional is easy to get wrong in a way that truncates
  the heredoc and emits invalid JSON.
- [x] **Step 1.3: Run the suite to verify it fails.**
  `bash tests/test_nudge.sh` → the first assertion FAILS with the current nudge text. It must fail on
  the *presence of the string*, not on a syntax error or a missing file.
- [x] **Step 1.4: Implement the gate in `hooks/nudge.sh`.**

  Split the single `read -r -d '' NUDGE <<EOF` block into a neutral base heredoc and a waypoints
  clause appended only when the probe succeeds. Probe beside the existing `task-observer` probe:

  ```bash
  # Probe for the waypoints CLI (soft dependency — silent when absent)
  WAYPOINTS_CLI=""
  command -v waypoints.py >/dev/null 2>&1 && WAYPOINTS_CLI="waypoints.py"
  ```

  Base text: replace `(memories, project notes, reminders/crons, the task list, or the waypoints
  store)` with `(memories, project notes, reminders/crons, the task list, or a follow-up store)`;
  replace `durable records by surface, waypoints commands, commits/tags/releases` with
  `durable records by surface, follow-up-store commands, commits/tags/releases`. Remove the entire
  `Mark finished items done … waypoints.py triage <id> --clear` sentence from the base. Append it,
  verbatim from 0.16.5, only when `$WAYPOINTS_CLI` is non-empty — an `if` block after the base
  heredoc, in the same style as the existing `task-observer` append. ** bash 3.2: no `declare -A`,
  no `${var,,}`.**
- [x] **Step 1.5: Verify both lanes pass.**
  `bash tests/test_nudge.sh` → exit 0. Then **mutation-check the guard**: temporarily change the probe
  to `command -v waypoints.py` returning unconditionally (e.g. `WAYPOINTS_CLI="waypoints.py"`), re-run,
  and confirm the absent-lane assertion goes RED. Restore from a saved copy — **never `git checkout`**
  (observation 0223: a reused restore pattern discarded uncommitted work). Confirm GREEN again.
- [x] **Step 1.6: Confirm the present lane is unchanged.**
  ```sh
  bash hooks/nudge.sh > /tmp/nudge-after.txt
  ```
  Diff the waypoints sentences against 0.16.5's output (`git show main:hooks/nudge.sh > /tmp/nudge-old.sh`
  in the primary checkout, run it, compare). **The present lane's waypoints wording must be identical**
  — this is the compatibility requirement, and it is the one most easily lost while neutralising.
- [x] **Step 1.7: Milestone QC dispatch (mandatory).**
  ```sh
  python3 ~/.claude/plugins/cache/haiggoh/free-agents/0.84.4/bin/free-agent-tool.py \
    '{"prompt":"Review this diff for correctness. Focus: does the bash 3.2 conditional preserve the waypoints-present wording byte-for-byte, and is the absent lane truly free of the word? Reviewers must not invent file names. Report findings as a list; state which are CONFIRMED against the diff and which are PLAUSIBLE.","files":["hooks/nudge.sh","tests/test_nudge.sh"],"role":"validator","avoid_family":"mistral"}'
  ```
  Check every finding against the real code. Record model_used/family and the verdict in the commit body.
- [x] **Step 1.8: Commit** (by path, with the running model's trailer below the Claude line).

---

## Task 2: Neutral skill body + the gated `references/waypoints.md`

**Files:**
- Modify: `skills/audit-loose-ends/SKILL.md` (22 waypoints mentions → 0 in the body)
- Create: `skills/audit-loose-ends/references/waypoints.md`
- Modify: `scripts/build-portable.py` (add the new file to `COPY_FILES`)
- Test: `tests/test_skill.sh`, `tests/test_portable.py`

**Interfaces:**
- Consumes: the probe command `command -v waypoints.py` fixed by Task 1.
- Produces: `skills/audit-loose-ends/references/waypoints.md` — the single home of every waypoint
  command, read only after a successful probe. Tasks 3–5 reference its existence; Task 6 ships it.

**Design note the executor must not redesign:** the skill body is loaded whole into context and cannot
branch on a probe at load time. The gate is therefore a *conditional file read*: the body says "probe;
if present, read `references/waypoints.md` and follow it; if absent, use the memory route". This is why
the extension file is `references/` and not a sibling skill — see observation **0265**, which records
portable bundles dropping `references/` their `SKILL.md` points at. Step 2.6 exists because of it.

- [x] **Step 2.1: Write the failing tests in `tests/test_skill.sh`.**

  Keep every existing assertion (they pin the waypoints-present behaviour via the extension file, so
  they must now read that file — repoint `$SKILL` at `$SKILL_REF` for those lines, do not delete them).
  Add:

  ```sh
  SKILL_REF="$ROOT/skills/audit-loose-ends/references/waypoints.md"
  [ -f "$SKILL_REF" ]; check $? "the waypoints extension file exists"
  grep -qiE waypoint "$ROOT/skills/audit-loose-ends/SKILL.md"
  [ $? -ne 0 ]; check $? "the skill body itself never names waypoints"
  has_in_ref() { grep -qF "$2" "$SKILL_REF"; check $? "$1"; }
  has_in_ref "extension file documents done"        'waypoints.py done <id> --evidence'
  has_in_ref "extension file documents resolve"     'waypoints.py resolve'
  has_in_ref "extension file documents prune"       'waypoints.py prune'
  has_in_ref "extension file documents the waiting view" 'waypoints.py list --waiting'
  has_in_ref "extension file documents manual release"    'waypoints.py triage <id> --clear'
  grep -qF 'command -v waypoints.py' "$ROOT/skills/audit-loose-ends/SKILL.md"
  check $? "the skill body keeps the probe instruction"
  grep -qF 'references/waypoints.md' "$ROOT/skills/audit-loose-ends/SKILL.md"
  check $? "the skill body points at the extension file"
  ```
- [x] **Step 2.2: Run to verify it fails.** `bash tests/test_skill.sh` → FAIL on
  "the skill body itself never names waypoints" (22 hits today). Fail for that reason, not another.
- [x] **Step 2.3: Create `skills/audit-loose-ends/references/waypoints.md`** by MOVING, verbatim, the
  content of today's step 6 plus the two stray waypoint sentences from "Finishing an item" and the
  sweep paragraph. Preserve the command order `done → resolve → prune`, the "never hand-edit the
  store JSON" warning, and the `scripts/waypoint-reconcile.py` mention. Add a one-line header saying
  it is read only when `command -v waypoints.py` succeeds. **Nothing new is invented here — this is a
  move, so the present lane is unchanged by construction.**
- [x] **Step 2.4: Neutralise the remaining 20 mentions in `SKILL.md`.** Exact replacements, in place:
  - `description:` frontmatter — `or the waypoints store` → `or a follow-up store`
  - "When it applies" — `waypoints store` → `a follow-up store`
  - Step 0 — `waypoints commands` → `follow-up-store commands`
  - Step 0 heredoc example — `--quote 'waypoints.*done'` → `--quote 'done --evidence'`
  - Step 0 lesson class — `` `waypoints.py` store commands `` → `follow-up-store commands`
  - Step 6 heading `**Waypoints store** (SOFT DEPENDENCY …)` → `**Follow-up store** (SOFT DEPENDENCY —
    probe first; absent → skip silently, because there is no store to reconcile, and use the memory
    route in the Closing report for recording anything new)`, with the command list replaced by the
    conditional read of `references/waypoints.md`
  - sweep paragraph — `not yet tracked as waypoints` → `not yet tracked in the follow-up store`;
    `an explicit waypoint naming the enforcement work` → `an explicit follow-up naming the
    enforcement work`
  - "Finishing an item" — drop `waypoints.py done <id> --evidence "commit <sha>, tests N/N"`, keep
    `close it in the surface that holds it … and, when a follow-up store is installed, its item`
  - Closing report item 1 — `home (waypoint / memory / ledger line)` → `home (follow-up store / memory / ledger line)`
- [x] **Step 2.5: Verify the gate works in the absent lane.** `bash tests/test_skill.sh` → exit 0. Then
  mutation-check: temporarily re-add the word `waypoints` to one body line and confirm
  "the skill body itself never names waypoints" goes RED. Restore from the saved copy, confirm GREEN.
- [x] **Step 2.6: Add `references/waypoints.md` to `COPY_FILES` and test that it ships** (observation
  0265's exact failure). In `scripts/build-portable.py`, insert
  `"skills/audit-loose-ends/references/waypoints.md",` after the two SKILL.md entries, and add a
  matching `components` row (`KINDS` in `tests/test_portable.py:30` pins the allowed values — use
  `skill`, not a new kind). Then **check first whether `test_host_to_portable_file_set_is_pinned`
  (`tests/test_portable.py:56`) already covers `references/` files**: if it walks the shipped file set,
  extend IT rather than adding a new test (a second test of the same contract drifts from the first).
  Only if it does not cover them, add:
  ```python
  def test_waypoints_reference_ships_in_portable_bundle():
      assert (PORTABLE / "skills/audit-loose-ends/references/waypoints.md").is_file()
  ```
  (`PORTABLE` is defined at `tests/test_portable.py:25` — confirmed live, do not redeclare it.)
  Run `python3 -m pytest -q tests/test_portable.py` → this FAILS until Task 6 rebuilds the bundle, so
  leave it failing and say so; it is Task 6's acceptance test, recorded here so the gap is explicit
  rather than forgotten. `test_portable_dir_is_a_fresh_build` (`:43`) is the guard that catches a
  hand-edit of `portable/` — it must also stay green.
- [x] **Step 2.7: Milestone QC dispatch (mandatory)** over `SKILL.md`,
  `references/waypoints.md`, `tests/test_skill.sh`, `scripts/build-portable.py`. Ask specifically:
  *is any waypoint command now unreachable from the skill body when waypoints IS installed?*
- [x] **Step 2.8: Commit** by path.

---

## Task 3: Offer the "Next session" suggestions for recording (the new feature)

**Files:**
- Modify: `skills/audit-loose-ends/SKILL.md` — the "Closing report" section, item 3
- Test: `tests/test_skill.sh`

**Interfaces:**
- Consumes: the probe + `references/waypoints.md` gate from Tasks 1–2.
- Produces: the offer wording, and the two destination recipes (waypoint / project memory). Nothing
  later depends on this task's internals — it is the last behavioural change.

**This is the user's primary request.** Today the closing report lists "Next session" suggestions and
records them nowhere, unlike the rest of the wrap which explicitly closes waypoints and saves
untracked open tasks. The fix is an OFFER, not a write: the model proposes, the user accepts, and only
then does a record get created.

**Binding constraint from observation 0267** (`skill-observations/observation-log/0267`, open): a
wrap-up sweep once closed an undelivered follow-up with `waypoints.py rm`, and the archive then read
as a resolution while the work had never landed. So this feature must never manufacture history:
- an offered-but-unaccepted suggestion is written to **no** store;
- a written one carries its own context — for a waypoint, `--evidence`/`--detail` naming why it
  exists; for a memory, the project and the originating session;
- closing a suggestion later uses `done --evidence` or `done --no-evidence "<verdict>"`, never `rm`.

- [x] **Step 3.1: Write the failing tests in `tests/test_skill.sh`** (append, do not displace):
  ```sh
  has "offers to record next-session suggestions" 'record'
  has "names the waypoint destination when installed" 'waypoints.py add'
  has "names the memory destination when absent"      'project memory'
  has "never writes without acceptance"               'never save'
  ```
  The last assertion pins the anti-0267 rule; the middle two pin both lanes.
- [x] **Step 3.2: Run to verify it fails.** `bash tests/test_skill.sh` → FAIL on
  "offers to record next-session suggestions". Confirm it fails because the phrase is absent.
- [x] **Step 3.3: Rewrite closing-report item 3 in `SKILL.md`.** Keep the existing "only NEW
  suggestions, never generic backlog; a step already agreed or deferred belongs in Open" rule. Add one
  sentence and one line: after listing, **offer** to record each suggestion for the next session —
  a waypoint when the probe in Step 6 succeeded, otherwise a `project` memory in that project's memory
  directory (`~/.claude/projects/<project>/memory/`) naming the suggestion, why it matters and the
  session that raised it. State plainly that nothing is saved until the user accepts, and that an
  accepted item is created with its context attached. Keep it to prose — **no new script** (Decision 5).
- [x] **Step 3.4: Verify, then mutation-check the anti-0267 rule.** `bash tests/test_skill.sh` → exit 0.
  Then remove the "never save without acceptance" sentence and confirm that assertion goes RED. Restore
  from the saved copy (never `git checkout`), confirm GREEN. This mutation is the one that matters most:
  without it the feature could ship as "silently write every suggestion", which is the failure 0267
  documents.
- [x] **Step 3.5: Milestone QC dispatch (mandatory)** over `SKILL.md` and `tests/test_skill.sh`,
  asking specifically: *can this feature write a record the user never accepted, and does the accepted
  path carry enough context to be found again?*
- [x] **Step 3.6: Commit** by path.

---

## Task 4: Let `audit-scan.py` decide the store, and stop naming waypoints when none ran

**Files:**
- Modify: `scripts/audit-scan.py`
- Test: `tests/test_audit_scan.py`

**Interfaces:**
- Consumes: `_WAYPOINTS_WRITE_SUBCOMMANDS` (already at `scripts/audit-scan.py:1659`) and the
  `{"waypoints": "WAYPOINTS COMMANDS RUN"}` label map (`:1240`).
- Produces: a `follow-up store:` line in the digest header, and a suppressed empty waypoints section.
  Tasks 1–3 already gate their own surfaces; this makes the digest honest about what it saw.

- [x] **Step 4.1: Inspect before deciding.** With no waypoints.py on PATH, run the scanner over a
  fixture transcript that contains no store commands and record what it prints:
  ```sh
  PATH=/usr/bin:/bin python3 scripts/audit-scan.py --help >/dev/null   # scrub proven in Step 1.1
  PATH=/usr/bin:/bin python3 scripts/audit-scan.py tests/fixtures/scan-corpus.txt 2>&1 | head -40
  ```
  **Write down whether an empty `WAYPOINTS COMMANDS RUN` heading is printed.** The fix depends on the
  answer: an empty heading leaks the word for zero information and must be suppressed; a
  correctly-absent section needs only the verdict line.
- [x] **Step 4.2: Write the failing tests in `tests/test_audit_scan.py`** — one for each behaviour
  Step 4.1 revealed to be missing:
  - a digest over a transcript with no store commands contains no `WAYPOINTS` heading;
  - a digest over `tests/fixtures/lessons-scenarios/durable-write--waypoints-bash.jsonl` still reports
    the store command (the present lane must not regress — this fixture already exists, use it);
  - the header names the store: `follow-up store:` appears exactly once.
- [x] **Step 4.3: Run `python3 tests/test_audit_scan.py` to verify the failures**, then implement:
  add a `follow-up store:` line to the printed header (detected from the same probe the other tasks
  use — do not shell out if an in-process check suffices), and suppress the waypoints section when it
  is empty. **Do not rename `scripts/waypoint-reconcile.py` or `_WAYPOINTS_WRITE_SUBCOMMANDS`** — they
  are internal identifiers, and the store-detection class must keep matching real commands.
- [x] **Step 4.4: Verify both lanes.** `python3 tests/test_audit_scan.py` → exit 0. Mutation-check:
  re-enable the unconditional empty heading and confirm the new assertion goes RED; restore and re-run.
- [x] **Step 4.5: Milestone QC dispatch (mandatory)** over `scripts/audit-scan.py`
  and the test file, asking: *does the present-lane fixture still produce the same store report as
  0.16.5?*
- [x] **Step 4.6: Commit** by path.

---

## Task 5: Neutralise the remaining injected and documented surfaces

**Files:**
- Modify: `.claude-plugin/plugin.json` (description + `keywords`)
- Modify: `skills/harvest-lessons/SKILL.md` (1 mention)
- Modify: `templates/custom-instructions.md` (3 mentions)
- Modify: `README.md` (10 mentions)
- Test: `tests/test_version_consistency.sh`, `tests/test_branding.sh`, and a new grep-based check

**Interfaces:**
- Consumes: nothing.
- Produces: the shipped surface list from Phase 0 Step 0.2 with zero unprobed waypoints mentions.

**Scope note:** `.claude-plugin/plugin.json`'s `"waypoints"` entry is in `keywords`, NOT a dependency
declaration (confirmed live — the manifest has no `dependencies` key), so no hard dependency exists to
remove. The description already carries the good "and, if installed, the waypoints store" pattern; it
still *names* waypoints, and the description is injected into every session that lists the plugin, so
it is the leak to close. `templates/` is host-only (absent from `COPY_FILES`, Decision 4's check) but
is prose a user pastes into a project, so it is neutralised too — three lines.

- [x] **Step 5.1: Write the failing check.** Add to the repo a small grep guard the gate can run:
  ```sh
  # tests/test_no_waypoints_in_shipped_prose.sh  --help support required by the repo's script rule
  for f in .claude-plugin/plugin.json hooks/nudge.sh skills/audit-loose-ends/SKILL.md \
           skills/harvest-lessons/SKILL.md; do
    if grep -qiE waypoint "$f"; then echo "FAIL: $f still names waypoints"; exit 1; fi
  done
  echo "PASS: shipped prose is waypoints-free"
  ```
  Run it → FAIL listing the four files. **This is the whole-repo receipt the Phase 0 preflight
  promised, and it is what makes "zero leak" a measured claim rather than a checklist.**
- [x] **Step 5.2: `.claude-plugin/plugin.json`.** Description: `and, if installed, the waypoints store`
  → `and a follow-up store, when one is installed`. `keywords`: replace `"waypoints"` with
  `"follow-ups"`. Keep `"version"` untouched here — Task 6 owns the bump.
- [x] **Step 5.3: `skills/harvest-lessons/SKILL.md`** line ~35: `store-mutating \`waypoints.py\`
  commands` → `store-mutating follow-up-store commands`. Check whether `tests/test_skill.sh` or the
  lessons tests pin that phrase; if they do, repoint them.
- [x] **Step 5.4: `templates/custom-instructions.md`** lines ~10–14: apply the same three
  neutralisations as Task 1 Step 1.4 (the template mirrors the nudge text).
- [x] **Step 5.5: `README.md`.** Reframe the waypoints mentions as an **Optional integrations**
  section: line 22's link stays (it is a link to a real repo, and an integration that exists deserves
  documenting) but the surrounding prose states plainly that it is optional and probed at runtime, and
  that without it the same steps run against a follow-up store or a `project` memory. Keep the
  `--quote 'waypoints.*done'` example in step with Task 2's new example.
- [x] **Step 5.6: Verify.** `bash tests/test_no_waypoints_in_shipped_prose.sh` → PASS;
  `bash tests/test_version_consistency.sh` and `bash tests/test_branding.sh` → exit 0. Mutation-check
  the new guard: re-add `"waypoints"` to `keywords` and confirm it FAILS naming `plugin.json`. Restore.
- [x] **Step 5.7: Milestone QC dispatch (mandatory)** over the four files.
- [x] **Step 5.8: Commit** by path.

---

## Task 6: Rebuild `portable/`, bump to 0.17.0 everywhere

**Files:**
- Regenerate: `portable/**` via `scripts/build-portable.py`
- Modify: `.claude-plugin/plugin.json` (`"version": "0.17.0"`)
- Modify: `CHANGELOG.md` (new top entry only)

**Interfaces:**
- Consumes: the `COPY_FILES` entry added in Step 2.6.
- Produces: the shipped 0.17.0 bundle, and `tests/test_version_consistency.sh` green at 0.17.0.

- [x] **Step 6.1: Rebuild the bundle.** `python3 scripts/build-portable.py`. **Never edit `portable/`
  by hand** — it is derived; the next rebuild silently discards a hand edit. Confirm the new reference
  file landed:
  ```sh
  ls portable/skills/audit-loose-ends/references/waypoints.md
  grep -c . portable/PORTABLE-BUILD.json   # regenerated; its file list must include the new path
  ```
- [x] **Step 6.2: Bump the version.** `.claude-plugin/plugin.json` → `"version": "0.17.0"`. This is a
  feature + behaviour change, so a MINOR bump, not a patch. **Every** surface the consistency test
  pins: the manifest and the CHANGELOG's newest heading. `portable/.claude-plugin/plugin.json` is
  regenerated, not edited.
- [x] **Step 6.3: Write the CHANGELOG entry at the top.** `## [0.17.0] — 2026-12-15` with `- ` bullets
  (`tests/test_version_consistency.sh:44` counts bullets in the newest section). Say what changed and
  why: waypoints is now fully optional and probed at every surface; the command reference moved to
  `references/waypoints.md`; closing-report next-session suggestions are now offered for recording;
  the portable bundle ships the new reference file. **Do not edit any entry below it.**
- [x] **Step 6.4: Verify the version surfaces.** `bash tests/test_version_consistency.sh` → exit 0;
  `bash tests/test_no_waypoints_in_shipped_prose.sh` → PASS (the regenerated `portable/` copies are
  in the shipped list — extend the guard's file list to include them).
- [x] **Step 6.5: Commit** by path, including the regenerated `portable/`.

---

## Task 7: Full gate, then ship to the authorised depth

**Files:** none. This task runs the gate and the ship loop.

- [x] **Step 7.1: Run the full gate verbatim** (Global Constraints). Expected: `0` failed jobs. Record
  the actual summary line. `sh tests/test_doors.sh` (shell floor) must also pass.
- [x] **Step 7.2: Dogfood from the branch BEFORE merging** — the installed plugin can consume the local
  checkout, so test there first. Run the audit flow in this session against the branch state: the
  nudge must be waypoints-free with a scrubbed PATH and unchanged with it, and `audit-scan.py`'s header
  must print the store verdict. **Check whether the refresh route LINKS or COPIES** — a copy plus a
  version-gated refresh reports "already up to date", exits 0, and copies nothing, which would test the
  old behaviour while every command succeeds.
- [x] **Step 7.3: Push the branch.** `git push -u origin feat/waypoints-optional`. Pushing a branch is
  not obtaining it — the merge comes next.
- [x] **Step 7.4: Merge to `main`** (the branch consumers resolve), then **tag `v0.17.0`** and push the
  tag. `rtc-ship.json` declares `tag_prefix: v`, `default_branch: main`,
  `require_default_branch_checkout: true` — the primary checkout must be on `main` for this step, so do
  the merge from the worktree and the tag from `main`.
- [x] **Step 7.5: Confirm the update is VISIBLE before going further.** Immediately after pushing the
  tag, run `get-haiggoh plan` (or `hooks/check-tag-visibility.py <repo-url> 0.16.5`) and confirm it
  reports 0.17.0. A manifest that disagrees with the tag reads as NO update — a broken release hiding
  behind a successful push. **Re-check once after a short delay before treating a negative as a
  verdict** (propagation). If it still does not see it, STOP and align the version surfaces.
- [x] **Step 7.6: Cut the release and refresh the installed copy** — `refresh_plugin:
  audit-loose-ends` is declared in `rtc-ship.json`. **Authority boundary:** the takeover handoff's
  standing rule 3 gives the shipping depth by first match. The handoff states no depth for this work,
  and `LA_GH_RELEASE_DENIED` is `0` (confirmed live 2026-12-15), so rule 3(c) applies: ask ONCE as
  plain text plus a push notification — **never AskUserQuestion, whose timeout never fires in a focused
  window** — start a 5-minute `run_in_background` timer, and end the turn. No answer when it fires →
  the full loop (merge, tag, release). Record the decided depth back in the handoff.
- [x] **Step 7.7: Dogfood the INSTALLED copy against real state.** Run the audit flow through
  `~/.claude/plugins/cache/.../audit-loose-ends/0.17.0/` with a scrubbed PATH and confirm the nudge is
  waypoints-free, then with waypoints on PATH and confirm it is word-for-word 0.16.5. A correct version
  string proves the copy arrived, not that the feature works — live-and-inert looks identical from the
  version number.
- [x] **Step 7.8: Close out.** Reap the worktree (`git worktree remove` after copying out anything
  unique — a worktree's `.git` is a FILE, so resolve its real dir first), then run
  `lasting-plans complete "docs/plans/2026-12-15-waypoints-optional-integration.md"` as the closing
  step.

---

## Review Focus (inputs the spec implies but no task's tests exercise)

1. **A machine with NO waypoints, NO task-observer, and a scrubbed PATH** — the nudge must still emit
   one valid JSON object naming the follow-up store and nothing about waypoints. *Test: Task 1 Steps
   1.1–1.2 (the JSON-validity assertion exists precisely because a bash conditional can truncate the
   heredoc).*
2. **A waypoints install too old to have `resolve` or the waiting tier** — the skill must skip to
   `prune` rather than error. *Test: Task 2 Step 2.1 keeps today's assertion
   "handles a waypoints too old to have resolve"; it is repointed at the extension file, not deleted.*
3. **A session whose only durable change is a next-session suggestion the user declines** — no record
   may be written anywhere. *Test: Task 3 Step 3.4's mutation (removing the "never save" sentence must
   go RED).*
4. **A transcript containing store commands from a DIFFERENT session** — the store report must stay
   session-scoped. *Test: Task 4 Step 4.2's present-lane fixture plus the existing session-scoping
   assertions in `tests/test_audit_scan.py`.*
5. **The `portable/` bundle after a rebuild on a machine where the file list changed** — the new
   `references/waypoints.md` must actually ship. *Test: Task 2 Step 2.6's `test_portable.py`
   assertion, which fails until Task 6 rebuilds (observation 0265's exact failure).*
6. **A user who renamed or removed `waypoints.py` mid-session** — the probe is per-run, not cached, so
   the nudge and the skill follow the machine's current state. *Test: Task 1 Step 1.5's mutation
   re-checks the scrub lane, and the probe sits at hook execution time, not session start.*

## Adversarial review (per credible risk)

| # | Tempting shortcut | Plausible false success | Concrete harm | Preventive rule | Detecting test/receipt |
|---|---|---|---|---|---|
| 1 | Neutralise only the SKILL.md description | "the skill no longer names waypoints" | The nudge hook and the plugin listing still name it in every session | Gate at the layer that generates the text, all of them | `tests/test_no_waypoints_in_shipped_prose.sh` over the `COPY_FILES` list |
| 2 | Ship the feature as "the wrap saves suggestions automatically" | Suggestions recorded, wrap looks tidier | Manufactures history the user never agreed to (obs 0267) | An offer only; nothing written without acceptance | Task 3 Step 3.4 mutation |
| 3 | Hand-edit `portable/skills/…/SKILL.md` to match | Diff looks complete, grep clean | Next `build-portable.py` run silently reverts it; the change can never ship | Only the builder writes `portable/` | `git diff portable/` non-empty after a rebuild ⇒ the builder disagrees |
| 4 | Keep two skill copies for the two lanes | Both lanes tested, both green | Third copy (`portable/`) drifts; prose divergence ships | One skill + probed reference file | Task 2 Step 2.1's count of waypoint mentions in the body = 0 |
| 5 | `git add -A` for the milestone commits | Commit contains everything | Stages the user's unsaved work and the regenerated bundle together | Stage by path; read `git status --porcelain` first | The commit's `--stat` shows only the intended paths |
| 6 | Trust a green suite as proof the absent lane works | All tests pass on this machine | This machine HAS waypoints — the absent lane was never exercised | Prove the PATH scrub removes the CLI before asserting the negative | Task 1 Step 1.1's `EXIT:1` |
| 7 | Stop at "tag pushed, version visible" | Ship loop looks complete | The feature is live-and-inert; the refresh copied nothing | Dogfood the installed copy against real state | Task 7 Step 7.7's two-lane dogfood through the cache copy |
| 8 | Ask for ship approval with AskUserQuestion | Question asked, turn continues | Its timeout never fires in a focused window; the run stalls silently | Plain text + push notification + a 5-min background timer | The timer task's completion notification |

## 🚫 Do-not list (the inversion pass)

*Inverted: assume it is a week later and this failed. These are the causes that matter.*

- **DON'T** edit anything under `portable/` by hand → **INSTEAD** run `python3
  scripts/build-portable.py` and commit its output → **DETECT** `git status --porcelain portable/`
  shows nothing modified after a rebuild → **AT** Tasks 2.6, 6.1, 6.5.
- **DON'T** edit any `CHANGELOG.md` entry other than the new 0.17.0 heading → **INSTEAD** add the entry
  at the top and leave history alone → **DETECT** `git diff CHANGELOG.md` shows only added lines above
  the previous heading → **AT** Task 6.3.
- **DON'T** rename or restructure `scripts/waypoint-reconcile.py` → **INSTEAD** leave it soft as it
  already is and reference it only from the gated extension file → **DETECT**
  `bash tests/test_waypoint_reconcile_optional.sh` exits 0 → **AT** Decision 3, Task 2.
- **DON'T** delete the existing `tests/test_nudge.sh` / `tests/test_skill.sh` waypoint assertions to
  get green → **INSTEAD** repoint them at `references/waypoints.md` so the present lane stays pinned →
  **DETECT** those assertions still exist and pass → **AT** Tasks 1.2, 2.1.
- **DON'T** switch `main`'s branch in the primary checkout, or `git add -A` / `git add .` → **INSTEAD**
  work in the `.wt/ale-waypoints` worktree and stage by path → **DETECT** `git -C
  ~/ClaudeWorkspace/audit-loose-ends rev-parse --abbrev-ref HEAD` is still `main` after every commit →
  **AT** Phase 0.6, every commit step.
- **DON'T** use `git checkout`/`git restore` to undo a mutation → **INSTEAD** restore from the
  timestamped copy taken before the mutation → **DETECT** the copy's `cmp` against the restored file →
  **AT** Tasks 1.5, 2.5, 3.4, 4.4, 5.6.
- **DON'T** treat a forced-`PATH` nudge run as proof of the absent lane without proving the scrub →
  **INSTEAD** confirm `PATH=/usr/bin:/bin command -v waypoints.py` exits 1 first → **DETECT** the
  printed `EXIT:1` → **AT** Task 1.1.
- **DON'T** push a tag and move on, or force-push/move a published tag → **INSTEAD** verify visibility,
  and fix forward as the next version → **DETECT** `get-haiggoh plan` (or the fallback check) reports
  0.17.0 → **AT** Task 7.5.
- **DON'T** read a "you may push" as authority to merge, tag, release or refresh → **INSTEAD** apply
  handoff standing rule 3's first match, and ask once at the boundary → **DETECT** the decided depth
  recorded in the handoff → **AT** Task 7.6.
- **DON'T** write a plan file over 6000 characters in one tool call → **INSTEAD** write it in parts and
  append with `Edit` against the file's current last line → **DETECT** the call returns success and a
  fresh `Read` shows the appended section → **AT** this document's own authoring.

**Plan-level false success:** *every test green, the version bumped, the release cut — while a machine
without waypoints still reads waypoints instructions in its SessionStart nudge.* Ruled out only by
`tests/test_no_waypoints_in_shipped_prose.sh` PASSing over the shipped file list **and** Task 7.7's
scrubbed-PATH dogfood through the installed 0.17.0 copy. The version number proves neither.

## Final delivery questions (answer these in the closing report)

1. **Implemented vs planned:** which of Tasks 1–7 actually landed, and which steps were skipped?
2. **Which receipts ran:** paste the gate's summary line, the leak-guard's PASS, the mutation REDs, and
   the tag-visibility check's output. "Not tested" is said as such, never as passed.
3. **Is user work preserved:** was the primary checkout left on `main`, clean, with no unrelated edits?
4. **Did the run stop at its authority boundary:** what depth was decided, by which rule, and was it
   recorded in the handoff?
5. **Did every Do-not line's DETECT run**, and if one fired, was that phase stopped and fixed?
6. **Which agent did each delegated step** (the milestone QC dispatches: model_used/family each), and
   how was its output checked against the real code rather than accepted?

## Authority matrix

| Operation | Status |
|---|---|
| Read the repo, run tests, run the builder locally | allowed now |
| Edit source files in the `.wt/ale-waypoints` worktree, commit there | allowed now |
| Push branch `feat/waypoints-optional` | allowed after the gate is green (Task 7.1) |
| Merge to `main`, tag `v0.17.0`, push the tag | allowed after push, per rule 3's first match |
| GitHub release + plugin refresh | **needs separate user permission** — ask once (Task 7.6); no answer in 5 min → the full loop |
| Force-push, moving a published tag, rewriting history | **prohibited** without the user's explicit say-so |
| Killing or restarting any process on ports 4141–4190 / 8000–8010 | **prohibited** — one of them is the proxy this session runs on |
| Editing `~/.claude/waypoints.json` directly | **prohibited** — route through `waypoints.py` |

**Highest granted boundary at plan time: local edit + commit in a worktree. Nothing above Task 7.1 is
pre-authorised by this plan.**

---

## Closing step

When every task above is done and the Final delivery questions are answered, the executor's last
command is:

```sh
lasting-plans complete "docs/plans/2026-12-15-waypoints-optional-integration.md"
```

That sets the `Status:` line to `completed`. If tasks remain, leave the status at `in-progress` and say
which — do not close a plan whose checkboxes are unticked.

---

## Execution record (what actually happened, and where it diverged)

Shipped as **audit-loose-ends 0.17.0** on 2026-12-15: `origin/main` == `v0.17.0` == installed copy
`33046a69`. Six commits, gate green (0 failed jobs across 17 suite files), plugin refreshed
0.16.5 → 0.17.0, GitHub release published, tag confirmed visible to installers before the release
was cut.

Every task ran. Three planned steps changed shape during execution, and each change is recorded here
rather than silently absorbed:

1. **The probe moved out of the skill body entirely.** The plan's step 6 had the body probe
   `command -v waypoints.py` — which names the CLI, and a body that names the CLI leaks it exactly as
   much as one that lists its commands. So the body reads the scanner's `follow-up store:` verdict
   instead and never names a store at all; `tests/test_skill.sh` asserts that absence, and the body
   forbids naming one in prose. This was found by *implementing* step 2.4, not by planning it.
2. **Task 4 ran before Task 6**, because step 2.4's neutral body is not independently testable
   without the verdict line it reads. The plan's ordering assumed the two were independent.
3. **The leak guard checks two kinds of surface differently.** The plan's step 5.1 greps files, which
   would flag `hooks/nudge.sh` — its source legitimately contains the store's name inside a gated
   clause. So static prose is grepped and generated text is *executed* under a PATH scrub with its
   output checked. The reviewer confirmed the same boundary from the other direction and the scope
   is now stated in the guard: transcript-derived content is out of scope by design.

**Defects found in passing** — one fixed because it blocked this work, one recorded because fixing it
would have widened the scope:

- `tests/test_audit_scan.py`'s exit block sat *before* its wave-6 tests, so those failures printed
  `FAIL:` and still exited 0. The gate would have shipped a red suite. Fixed, verified in both
  directions (block moved → exit 0; planted failure → exit 1).
- `scripts/audit-scan.py`'s command classifier matches the *word* followed by an argument, so a
  command that merely greps for the word is reported under "WAYPOINTS COMMANDS RUN". Found by
  dogfooding on this session's own transcript. Pre-existing and orthogonal — waypoint
  `audit-scan-py-command` records it with a fix direction.

**Two authoring traps that cost real time** are now observations 0275 (an Edit anchored inside a code
fence walks the closing fence to EOF, where it reads as a stray and gets deleted — verify fence
parity, not content census) and 0274 (a handoff's "Skipped or unchecked" list is the successor's work
order; all four entries needed checking and a fifth surface was never named).

**Closing note on the completion signal:** this plan lives in the repo's own `docs/plans/`, which
`lasting-plans` does not archive (its source is `~/.claude/plans`), so `lasting-plans complete`
reports "no document matches". The `Status:` line is set to `completed` here instead, in place, so
there stays exactly one authoritative copy.
