# Changelog

## [0.19.1] — 2026-12-24 — the schema-error self-test guards each built-in shape on its own

### Fixed — the schema-error self-test guards each built-in shape on its own

- The 0.17.4 fixture `schema-error--builtin-tool.jsonl` held BOTH harness shapes (Read
  "Invalid pages parameter:" and ScheduleWakeup "… are required when") in one scenario. A
  scenario passes when any one record fires, so `--self-test` stayed green when either regex
  alternative broke on its own — only losing both turned it red (review 2026-12-22, mutation-
  verified). Split into `schema-error--builtin-read-pages.jsonl` and
  `schema-error--builtin-schedulewakeup.jsonl`: breaking either alternative now fails
  `--self-test` with a miss naming exactly that file.
- Test fixtures only; no scanner or skill change.

Receipts: `--self-test` 46 fired across 7 classes; each single-alternative mutation RED on its own
scenario; full suite green; portable/ rebuilt. Split by session aa725c3a (aa07770).

## [0.19.0] — 2026-12-23 — 🎬 wrap is its own skill: a checkpoint that asks, never a stand-down

### Added
- **`skills/wrap/`** — the keyword wrap is now its own skill, so `/wrap` and
  `/audit-loose-ends:wrap` work alongside `/audit-loose-ends` and `/harvest-lessons`. It runs the
  full audit-loose-ends procedure and harvest-lessons on every candidate (unchanged: always, no
  offer, no cap), then **asks** whether it is a wrap. Film-set framing: lead with
  `🎬 It's a wrap?`, and a close verdict says `🎬 It's a wrap.` — never ⚡️ (resume-interrupted).
- **Three disclosures on every wrap**, named even when `none`: unowned work in progress, peers
  waiting on this session, and the session's own background work still being waited on.
- **Scanner:** `/wrap` and `/audit-loose-ends:wrap` (with or without trailing words) print
  `MODE: keyword-wrap`; `/wrapper` does not.

### Changed — a wrap is a checkpoint (user spec 2026-12-23)
- A wrap stops **no** background task, watcher or subagent, abandons no in-progress task and gives
  up no queued commitment (release slot, baton) unless the user says in words to close out. While
  any of the three disclosures is non-empty it recommends **keep going**. This makes the
  per-user CLAUDE.md carve-out ("wrap is not a stand-down") unnecessary.
- **SESSION VERDICT (prefill)** wording: `keep open` → `keep going`, `close?` → `it's a wrap?` —
  a recommendation the user decides on. The audit skill's verdict prose follows.
- `STILL RUNNING` now says "wait for it, or ask the user whether it is safe to close" (was "say it
  is safe to close"), and the wrap skill no longer names an `AUDIT_HARVEST=0` switch that nothing
  reads — "no harvest" from the user is the only opt-out (pre-ship review L8, L6).
- The audit-loose-ends description hands the wrap keywords to the wrap skill; the nudge, the
  manual-install template and the README say the same.

## [0.18.0] — 2026-12-22 — the scanner decides the deterministic wrap rules

### Added — the wrap's deterministic rules are computed by `audit-scan.py` and printed as verdict lines
- **MODE line.** The scan's first line now says `MODE: keyword-wrap` / `MODE: audit` — decided from
  the session's last user prompt (a standalone closing signal vs an ordinary prompt; explicit
  `/audit-loose-ends` wins) — or `MODE: unknown` when the scan is of another session. The skill's
  Two-modes section reads the line instead of listing keywords.
- **STILL RUNNING / UNREAD BACKGROUND RESULTS.** Background tasks now come from the measured record
  shapes: a launch is `Bash` with `run_in_background` (or a foreground call auto-moved at the 120 s
  timeout), completion is a standalone `<task-notification>` record (a notification merely QUOTED
  inside another tool result marks nothing), and reading the output file, the task id, or the launch
  command's own redirect target counts as read. **This fixes a bug that made the old
  `_unread_background_results` check never fire on a real session** — it looked for a tool *named*
  `run_in_background`, which is a parameter of `Bash`, and its fixtures used the same wrong shape
  (measured on session bcb8b177: 0 of 5 background launches found, 7 of 8 unread misses).
- **PEERS.** Live sessions from the registry, pid AND start-time verified (pids recycle), related
  peers named with sent/received message counts and handoff records found in the transcript; the
  rest are a count. Deliver's audience comes from this line.
- **Harvest re-detections are marked, never dropped.** A lesson candidate that an earlier
  `--lessons` run in the same session already listed gets a `[seen by harvest @L<line>]` suffix and
  an `already seen` summary count — still printed, still counted (the user's no-cap rule:
  cost is controlled by precision, never by dropping). "Seen" means the earlier run's own OUTPUT
  listed that transcript line, not merely that it happened earlier.
- **SESSION VERDICT (prefill).** keep-open is prefilled from background state (running or unread
  work), `close?` when neither; the skill confirms or overrides — Open items and Deliver stay
  judgement.
- **Locale pin.** `ps -o lstart=` obeys the caller's `LC_TIME` (a de_DE shell prints
  "Di. 22 Dez. …"), which the C-locale `strptime` rejects — `_proc_alive` silently rejected every
  live peer under a non-English shell. Both `ps` calls now pin `LC_ALL=C`; a test asserts a live
  peer is still counted under `LC_ALL=de_DE.UTF-8`.

### Changed — skill prose reads the scanner's lines
- Two-modes, Deliver's peer discovery, Still-running's background enumeration, the verdict
  mechanism, and harvest's re-detection rule now point at the MODE / PEERS / STILL RUNNING +
  UNREAD / SESSION VERDICT (prefill) / `[seen by harvest]` lines; the judgement halves stay prose
  and every removed sentence is mapped to its carrying line in the commit body (`696b4fb`).
  Skill word counts (budget intentionally not enforced this release, user 2026-12-22):
  audit 1949 → 2024, harvest 1199 → 1221 — growth is three NEW rules (unknown-MODE neutrality,
  scanner-blind surfaces, prefill confirm-or-override) plus pointer syntax.

### Fixed before release — pre-ship adversarial check (2026-12-23)
- **Phantom STILL RUNNING (QC1 BUG1).** A Bash result that merely QUOTED launch text (a grep of a
  transcript) registered a background task that never cleared, so the verdict prefill said keep
  open. A launch now counts only in its two measured shapes: an explicit `run_in_background` call
  whose result STARTS with the launch line, or the harness's auto-move sentence at a line start.
- **"wrap it" (QC1 BUG6).** A bare "wrap it" no longer reads as a keyword wrap; "wrap it up" still does.
- Verified fixed already: the `ps lstart` German-locale parse (suite green under `de_DE.UTF-8`).
- **Launches come from the harness's own record (review M2).** When a result carries a
  `toolUseResult` dict, its `backgroundTaskId` decides — measured on both launch shapes — so launch
  text echoed raw by any command (`jq -r`, a pasted log) is never a launch. The text shapes stay as
  the fallback for older transcripts.
- **`VAR=/path` is an output only when `$VAR` is redirected to (review H1).** `TMPDIR=/tmp ./build`
  no longer makes a later `ls /tmp/...` count as reading the task's result.
- **One malformed record no longer kills the scan (review M1):** a user record whose `content` is
  neither a string nor a list crashed `_cross_session_messages`.

### Receipts
- Full suite 432/432 (`tests/test_audit_scan.py`, `test_portable.py`, the shell suites);
  `--self-test` green across all seven lesson classes.
- Milestone QC: 5/5 mutations RED (QC1) + 3/3 RED (QC2: procStart comparison, current-run-as-prior,
  prefill-ignores-unread), each drill restoring the original and diff-verified.
- Out-of-family review of the whole branch diff (Gemini 3.8 Flash, envelope-verified): VERDICT
  HOLD with 6 findings — all verified against the code and fixed: two whole-scan `KeyError`
  crashes on transcripts with id-less `tool_use`/`tool_result` pairs (background-task and harvest
  paths), cross-session tag attribute order, relative handoff paths (plan-spec deviation),
  `--json` self-exclusion without `CLAUDE_CODE_SESSION_ID`, and `--help` now names every new
  section. 10 new tests; final suite 442/442.

## [0.17.5] — 2026-12-22 — a bare "wrap" no longer stops to ask, and answers every question the spec asks

### Fixed — gaps a review of 0.17.3 found against the "extend wrap" plan spec
- **harvest-lessons never stops to ask on a keyword wrap.** Its >~15-candidate "ask which
  categories" question still applied, and real wraps measured 21–24 candidates (2026-12-22), so a
  bare "wrap" still prompted. On a keyword wrap it now takes every candidate — no total cap, since
  a long session can hold many real lessons — and keeps cost down by precision: plain noise
  (re-detections, a guard that fired and was obeyed) is dismissed from the candidate line alone,
  and only the rest gets `--quote` context.
- **The always-injected nudge names the keyword wrap.** `hooks/nudge.sh` described only "wrap up /
  conclude the session"; it now names the four keywords and the full close-out they run.
- **Open items this session can close are finished, not only recorded.** At a keyword wrap an item
  inside the session's existing authorization (no new push/release/spend) is done now; the rest is
  recorded durably as before.
- **Every wrap ends with a Session verdict:** close, or keep open with the reason (still drives a
  lineage, holds a watcher worth waiting on, owns an unrecorded item).
- **Still running covers work in a walled parent or peer** that this session waits on, and Deliver
  says where walled parents are found (the handoff or lineage record — a walled session is not live).
- Out-of-family review (Gemini 3.8 Flash) tightened two rules: an item the user parked or deferred
  is never auto-finished, and All-clear now needs a **close** verdict, with the verdict line placed
  before the closing sentence (a **keep open** wrap ends on the verdict and its reason).
- The description's summary sentence now lists "wrap up" with the other keywords; the
  manual-install template matches.

Skill body 1691 → ~1800 words against the 1500 budget (already over); the additions are rules,
not rationale. Tests: 13 new pins; the first 8 watched RED before the edit.

## [0.17.4] — 2026-12-21 — the schema-error class catches the harness's own tool schema violations

### Fixed — the schema-error class catches the harness's own tool schema violations

- Two measured shapes from session e565947e (2026-12-20) reported `0 schema-errors` while the
  transcript held two: the `Read` pages= rejection ("Invalid pages parameter: ... not a list")
  and the ScheduleWakeup missing-params message ("`delaySeconds` and `reason` are required when
  `stop` is not true."). Neither matched `_LESSON_SCHEMA_ERROR`. Both patterns are now added,
  fitted to the measured wording, with a corpus fixture carrying both messages verbatim and an
  app-usage near-miss negative (`NEG-USAGE`) that must stay unflagged.
- Residual, accepted and documented at the regex: an application error using the same shapes
  also fires — the class is advisory and candidates are dispositioned at harvest. Plausible
  but unmeasured variants (singular "is required when", kebab-case params, serial commas)
  deliberately wait for a real occurrence, per the measured-shapes rule.
- Extends task-observer observation 130 (scanner self-tests must cover each supported record
  protocol) with a measured instance; the corpus self-test watched the fixture fail before the
  regex change and pass after.

Gates: `--self-test` 45/45 across 7 classes; suite 20/20 (merged with 0.17.3's main first);
portable/ rebuilt.

## [0.17.3] — 2026-12-21 — the keyword wrap is the full close-out

### Changed
- **A wrap keyword — "wrap", "wrap up", "wrap it up" or "let's wrap" typed as a standalone closing
  signal — now runs the full close-out by default (user spec 2026-12-21, the "extend wrap" plan).**
  Three wrap-only defaults flip on that trigger only, each replacing an ask-first one:
  - **harvest-lessons RUNS** under its stated budget instead of being offered (Step 0 candidates);
  - **Open and Next-session items are RECORDED durably** in their home (the follow-up store Step 0
    named, a project memory, the owning session) instead of only named or offered — the 2026-12-15
    offer stays the rule for every non-keyword trigger ("audit", "tidy up", a bare `/audit-loose-ends`,
    the records-changed condition), and a declined item is still written nowhere;
  - a new **Deliver** block serves concurrent peers and walled parents: state their work depends on
    and corrections to stale beliefs go out now, through the channel that reaches them — the user
    is never the message bus; earlier messages whose facts moved are refreshed or retracted. A
    walled session is one parked behind a budget or rate wall holding unfinished state.
- All-clear now also requires the Deliver block empty (blocks 1–3).
- The skill description names the bare wrap keywords so "wrap" alone triggers the skill; the
  manual-install template documents the same behavior.
- Tests: the 2026-12-15 offer-only pins are re-scoped to the non-keyword lane; the three wrap-only
  defaults, the Deliver duty and the harvest-by-default trigger are pinned; suite green (see the
  release receipt).
- Skill-body size: 1564 → 1691 words against the 1500 budget (already over before this change);
  the growth buys the three standing defaults above. Further lean-down would move safety content
  out of the body — deliberately not done here.
- Shipped as 0.17.3 after a peer release took 0.17.2 first (same day, disjoint fixes; rebase
  clean apart from the shared version surfaces).

## [0.17.2] — 2026-12-21 — --session resolves space-containing cwds; the no-match error names the dir it searched

### Fixed
- **`--session` now finds transcripts in space-containing working directories.** `project_slug()`
  encoded only `/` as a dash, but Claude Code also encodes each space in a cwd (`Application
  Support`) as a dash in its project-dir name — so the PWD-derived lookup searched a directory
  that does not exist and then blamed the session id: `no session id starts with '9c0bf25c'`
  while the transcript sat in the default project all along (measured 2026-12-21, session
  094667cc; the workaround was passing the transcript path positionally or `--project=<slug>`
  in equals form — a space-separated value with the leading dash is eaten by argparse as a flag).
- **The `--session` no-match error names the project dir(s) it searched**, so a project-
  resolution failure is tellable from an genuinely absent session id instead of reading as one.

### Tests
- `tests/test_memory_index_audit.sh` is now hermetic about the no-session fallback: it controls
  its own `HOME`/`USER` and unsets `CLAUDE_CODE_SESSION_ID` explicitly, so the check no longer
  passed interactively and failed in a scrubbed gate on the same tree (measured on origin/main
  under `env -i`: pre-existing environment sensitivity, exposed by the ship gate).
- Three planted tests: the slug encoding, an end-to-end lookup whose fixture dir is the
  literal Claude-Code-encoded name (not built via the function under test — that was circular
  and passed pre-fix), and the error message. Two mutants watched RED.

## [0.17.1] — 2026-12-16 — a waypoint call sharing a command with read-only git reaches the digest

### Fixed
- **A waypoint (or automation / plugin / destructive) call sharing ONE shell command with a
  read-only git segment reaches the digest again.** The readonly-git early return exempted only
  the git- categories, so a compound like `git status --porcelain | head -1; waypoints.py add …`
  was classified "read-only, changed nothing" and skipped the whole category loop: the digest
  lost the add, and the UNBACKED-waypoint-claim gap fired on a TRUE claim (2026-12-16, session
  66e72e66: the digest said "no waypoints add/edit ran this session" while the store held the
  new item — caught because the reader knew otherwise and checked the store directly). Any
  `CMD_PATTERNS` category now exempts the command from the early return; a pure
  `git status | head` still counts as read-only.
- Tests: both new checks red-first on the real fixture shapes; the full script suite passes
  (392 checks).

## [0.17.0] — 2026-12-15 — the follow-up store is optional, and next-session suggestions are recorded

### Changed

- **Waypoints is now a *soft* dependency at every surface, not just in prose.** The SessionStart
  nudge previously hardcoded `waypoints.py done/resolve/prune/triage` into the text it injects into
  every session on every machine, then told the reader to probe first — by which point the words
  were already in context. `hooks/nudge.sh` now probes `command -v waypoints.py` in bash and builds
  the clause only when the CLI resolves. A machine with waypoints emits byte-identical text to
  0.16.5 (verified by diffing the emitted clause, not by reading the source).
- **The skill body no longer names the store at all.** It cannot: a skill body is loaded whole into
  context on every machine, and even `command -v waypoints.py` names the CLI. So step 6 reads the
  scanner's `follow-up store:` verdict instead, and every store command moved verbatim into
  `skills/audit-loose-ends/references/waypoints.md` — read only after the verdict names a store.
  The 13 assertions that pinned the old inline prose were repointed at that file, not deleted, so
  the store-present behaviour stays pinned. 22 mentions → 0 in the body.
- **`audit-scan.py` prints the store verdict** (`follow-up store: <name> | none`) and so decides the
  body's behaviour rather than prose deciding it. Its "WAYPOINTS COMMANDS RUN" section was already
  conditional, so no empty-section leak existed.

### Added

- **The closing report offers to record "Next session" suggestions.** These were listed and then
  written down nowhere, unlike the rest of the wrap. The block now offers each one as a store item
  when one is installed, otherwise a `project` memory in that project's memory directory carrying
  the suggestion and the session that raised it. Nothing is saved until the user accepts; closing
  one later needs `--evidence` or a stated verdict, never a bare `rm`.
- **`tests/test_no_waypoints_in_shipped_prose.sh`** — the whole-repo receipt. It checks static prose
  by grep but *executes* the nudge and the scanner under a PATH scrub and checks their output,
  because their source legitimately contains the store's name inside a gated clause. Both lanes
  carry a planted positive proving the scrub works.

### Fixed

- **`tests/test_audit_scan.py` printed `FAIL` and still exited 0.** Its exit block sat at line 1816,
  but the "wave 6" tests were appended after it, so their failures were invisible to the gate — a red
  run would have shipped green. The block moved to EOF; verified with a planted failure before
  (exit 0) and after (exit 1).
- The absent-lane leak assertion was rescoped to the scanner's *labels*: the digest legitimately
  prints the transcript's path and branch, and a checkout whose name contains the substring made the
  whole-digest check depend on where the repo lives.

### Portability

- `skills/audit-loose-ends/references/waypoints.md` added to `COPY_FILES`, so the store's
  instructions ship in the portable bundle. Without it the present lane would have silently lost its
  command reference (the failure observation 0265 records).

## [0.16.5] — 2026-12-15 — durable-write keeps the Write text, drops its path-only receipt

### Fixed

- **0.16.4's excerpt fix never reached real transcripts.** A `Write` is followed by a path-only
  `file-history-delta` receipt, and the dedupe kept the receipt and dropped the `Write` that
  carries the text, so excerpts stayed bare paths. The dedupe now keeps the `tool_use` and drops
  its receipt, in either record order; a receipt with no matching `tool_use` (a Bash write) still
  counts. Found by dogfooding 0.16.4 on session 98b8051d (lines 3441, 6375); pinned by two new
  checks in `tests/test_audit_scan.py` (red on 0.16.4) and re-verified on that session.

## [0.16.4] — 2026-12-15 — harvest-lessons recognises already-recorded durable-writes

### Fixed

- **`durable-write` excerpts now carry the written text for every write tool.** `Write` stores its
  text in `content` and `MultiEdit` in `edits[].new_string`, so both printed an empty payload;
  only `Edit` showed text. The excerpt also uses the file's basename, so a long memory-dir path no
  longer eats the 160-character budget. A harvester can now see what was written without a second
  `--quote` call. Pinned by three new checks in `tests/test_audit_scan.py` (red on 0.16.3).

### Changed

- **`harvest-lessons` has an "Already recorded" disposition for `durable-write` candidates** and a
  new **recorded** report verdict: the write is the record, so confirm it states a lesson and write
  nothing new. This stops a session's own memory/waypoint write from being promoted a second time.

## [0.16.3] — 2026-12-14 — New lesson class `durable-write`; RECALL GAP retired

### Added

- **`--lessons` now reports durable-surface writes as candidates of a new class `durable-write`:**
  an Edit/Write onto a `memory/*.md` or observation-log file, a playbook Pitfalls edit, or a
  store-mutating `waypoints.py` command. These lines previously fed only the RECALL GAP line
  ("N lesson-shaped write(s), 0 candidates — harvest by hand"), so real lessons (session
  98312927's waypoint add and memory edit) were never harvestable candidates. The RECALL GAP
  report is retired — every lesson-shaped write is now itself a candidate.
- Self-test coverage for the class: `tests/fixtures/lessons-scenarios/durable-write--memory-edit.jsonl`,
  `durable-write--waypoints-bash.jsonl` and two `silent--` negatives (a memory Read and a
  read-only `waypoints.py list`), so `--self-test` certifies 7 classes while a zero in an
  uncovered class still prints UNKNOWN.
- `--lessons` zero-line, summary and offer lines now count `durable-writes` alongside the six
  existing classes; the waypoints-store detector accepts the store-mutating subcommands only
  (`add edit done rm reopen triage resolve prune`), so read-only `list/show/search/config/journal`
  calls stay silent.
- Validator hardening (out-of-family review, Gemini 3.8 Flash): a `waypoints.py <sub> --help`
  call is a read and does not fire; an errored or blocked tool call wrote nothing and no longer
  fires (tool_use id paired with its errored tool_result); a write and its
  `file-history-delta` receipt count as ONE candidate; the Pitfalls branch is scoped to
  playbook paths. Pinned by four new checks in `tests/test_audit_scan.py`.

### Changed

- Portability: fixtures and tests use generic (`/home/...`) paths only.

## [0.16.2] — 2026-12-14 — SessionStart leak line advises rotation only for public exposure

### Fixed

- **The SessionStart leak line no longer recommends rotating every leaked key.** It said
  "recommend rotation" unconditionally, so a key seen only in a local transcript, or by the
  inference gateway the session already talks to, drew a rotation reminder in every later
  session, even after the user had declined. Rotation is now advised only for PUBLIC exposure
  (a repo, a website, a shared doc). Private exposure is reported once, then dropped. The
  skill's step 6 says the same. Pinned in `tests/test_memory_primers_20261125.sh`, which fails
  when the old line is put back.

## [0.16.1] — 2026-12-14 — audit-scan --title also finds sessions named only by their AI title

### Fixed

- **`--title` matches the WINDOW title: the last non-empty `customTitle`, else the last
  `aiTitle`.** 0.16.0 read `customTitle` only. Dogfooding the installed copy on real data showed
  that a session never given a custom title (a plain paid session: 189 `aiTitle` records, 0
  `customTitle`) could not be selected by the name its window shows. A custom title still
  outranks any `aiTitle`, even a later one, and a cleared (`""`) custom title still never revives
  an older one. Candidates are now listed as `title=…`. Three new mutations each turn
  `tests/test_d19_titles.py` red on an assertion.

## [0.16.0] — 2026-12-14 — audit-scan selects a session by window title; --session is a strict prefix

### Added

- **`audit-scan.py --title <substring>`** selects a transcript by its LAST `customTitle` record
  (the launcher hook re-sets it on every retitle): one match selects it, several are listed on
  stderr and exit non-zero, none exits non-zero. Only that record is read, never user,
  assistant or tool text, which quotes OTHER sessions' titles (obs 0141, decision D19a).

### Changed

- **`--session` is now a strict PREFIX of the transcript filename, and a no-match exits
  non-zero.** It used to also substring-match anywhere in the id, so a 2-hex fragment like
  `3c` matched dozens of sessions and printed an unfiltered list that read as a result. A
  caller that passed a mid-id fragment now gets a loud `no session id starts with …` instead.
  In-repo callers checked: `verify-state.py` treats the non-zero exit as "no repos" (unchanged
  outcome); `waypoint-reconcile.py` never forwarded `--session` at all (pre-existing, tracked
  as waypoint `audit-loose-ends-waypoint`).

### Tests

- `tests/test_d19_titles.py` (prefix, no-match, single/multi/no title, and a retitled session
  whose OLD title must not select); now part of the `rtc-ship.json` gate, which it was not
  before. Out-of-family QC (Gemini 3.8 Flash) found four real gaps, all fixed: the no-match
  case used a fragment no fixture contained, so it could not tell prefix from substring (now
  `1111`, inside `aaaa1111`); a non-dict JSON line crashed the title reader; a later empty
  `customTitle` (title cleared) left the old title selectable; the stderr candidate list was
  unasserted. Mutations, each red on its assertion: substring filter restored, first title kept,
  empty title skipped, non-dict guard removed, candidate list silenced.

## [0.15.2] — 2026-12-12 — base floor declared: shell_floor 3.2 with door tests pinning the nudge hook at the base floor

### Added — dependency floor declaration (floor-rollout plan, Task 7 READY instance)

- The plugin's one door, the SessionStart hook `hooks/nudge.sh`, is pure bash and already
  probed WORKS at the base floor (untouched Mac: `/bin/sh`, `/bin/bash` 3.2, no CLT). The
  floor is now declared, not assumed: `rtc-ship.json` sets `shell_floor` 3.2 with
  `tests/test_doors.sh` (floor-sandbox probe asserting WORKS/REASON for the hook) as the
  floor test command.
- README gains "Requirements and floor". No code change — the hook was already 3.2-safe;
  the release makes the guarantee a tested, gated one.

## [0.15.1] — 2026-12-11 — lessons budget excludes queued prompts; self-test gains the numbered bash denial; G8 prune lines are shlex-quoted

### Fixed
- audit-scan `--lessons`: the final budget line's total (x1.5K) now excludes `queued-prompt` records, which are bucketed separately (obs 0102 follow-up, 2026-12-10 QC finding). Pinned by `test_budget_line_excludes_queued_prompt`.
- audit-scan classifier: the numbered shell exec-denial `bash: line N: <script>: Permission denied` is excluded from `guard-block` like the other shell-exec shapes; new `silent--guard-block--bash-line-denied.jsonl` scenario raises the `--self-test` fired count 39 → 40.
- verify-state G8: prune commands now shlex-quote the repo path, worktree path and branch names, so a path containing a space pastes and executes as-is (peer review 2026-12-11, user decision recorded in session d77af606). Pinned by the g8o case in `tests/test_verify_state.sh` (quoted output, executed prune line, branch really deleted).

## [0.15.0] — 2026-12-11 — the wrap flags merged leftovers

### Added
- **verify-state G8: a branch already merged into the default branch is a redundant leftover.**
  Usually a ship's reap did not run. Each one is a WARN with its prune line: the worktree first if
  the branch is still checked out in one, then the local branch, then the origin branch when it
  exists. Not flagged: the default branch, the branch the canonical checkout stands on, unmerged
  branches, and fresh branches that never got a commit. run-to-completion's `"reap": false` keeps
  leftovers quietly: the repo's `rtc-ship.json` first, then the user template (unless
  `"extends": false`). A malformed `rtc-ship.json` is reported, never ignored. The default branch
  comes from `rtc-ship.json` `default_branch`, then `origin/HEAD`, then `origin/main` / `origin/master`.
  G8 only reads (no fetch, no writes) and runs once per repo, however many of its worktrees are checked.
- verify-state's output now carries its own instructions: relay the VERDICT line verbatim, and
  for G8 leftovers, ask the user before pruning and never report them as clean.

### Fixed
- **The wrap now actually runs verify-state.** The 0.9.0 notes said the wrap relays its
  `VERDICT:` line, but no SKILL.md ever called it. Step 7 now runs
  `verify-state.py --from-scan`. Found 2026-12-11, when a wrap called 4 merged worktrees and
  8 branches "clean".

## [0.14.0] — 2026-12-10 — obs 0102/0165/0183/0214/0215/0235: lessons classifier hardening + unread-background digest + fork map + --fail-on-hit

### Changed — six wave-6 observations in audit-scan.py / redact-secret.py

- obs 0102: `queuedCommand` queue-operation records are never corrections; queue-operation prompts are bucketed as `queued-prompt` in the --lessons summary, not counted as corrections.
- obs 0165: shell exec-permission denials (`(eval):N: permission denied`, `bash: …: Permission denied`, exit 126) are excluded from guard-block; pinned by a new `silent--` negative scenario in the self-test corpus.
- obs 0235: the correction predicate now fires on question/suggestion shapes too (surprise-at-a-choice, "couldn't you instead", "by X I mean Y", "also note that", "we can't rely on") — 5 new corpus MUST lines + a neutral-question MUSTNOT.
- obs 0214: the digest (and --json) gains UNREAD BACKGROUND RESULTS — run_in_background calls whose output file / task id no later Read/Bash touches.
- obs 0183: the digest gains FORKS — sibling transcripts sharing ≥3 message uuids, with each side's unique-tail record count, so audit acts only on the named copy's unique tail.
- obs 0215: `redact-secret.py --scan-only --fail-on-hit` exits 1 on hits, so the scan can gate an `&&` chain; SKILL.md step 7 uses it (never `| tail` / `;` after a scan). Body kept at 1500/1500 words.
- Tests: 5 new in tests/test_audit_scan.py + corpus/scenario additions. Mutants RED-checked (exec-exclusion, queuedCommand skip, fork threshold, fail-on-hit). Gate: test_audit_scan.py + all test_*.sh + portable pytest — all pass; --self-test 39 fired / 6 classes.

## [0.13.21] — 2026-12-10 — closing report: deferred steps stay Open, named owners; skill back in budget

### Changed — closing report refined after the user's review of I1–I4 (2026-12-10; spec R9–R11)
- **Open** now holds anything already discussed, planned or deferred in this session and still
  open; **Next session** holds only NEW natural continuations, so the two can't be confused (R9).
- Scanning every concurrent session is optional, but an item is left out only when the agent knows
  which session owns it (a takeover lineage knows its driver), saying "handled by <session>" in one
  line; unsure → it stays Open (R10).

### Changed — skill body back inside the 1500-word budget (R11)
- Version notes and tool details moved to `docs/skill-history.md` ("Moved out of SKILL.md in
  0.13.21"); every rule stays. Deletion review: red/green word diff, each removed span mapped to its
  new home, different-family review (StepFun Step 5 Preview) — its 5 valid findings fixed
  (`never leave a dangling target` and `Committed` fixtures restored, R9/R10 wording tightened).
- `tests/test_skill.sh`: 2 new pins (R9, R10), both mutation-checked RED.

## [0.13.20] — 2026-12-10 — wrap closing report: three answers, exact all-clear

### Changed — the wrap ends with a fixed closing report (user, 2026-12-10; spec `docs/superpowers/specs/2026-12-10-wrap-closing-report.md`)
- `skills/audit-loose-ends/SKILL.md` "Closing report": the wrap's last block answers three
  questions, without printing them: **Open** (only what no known concurrent session handles),
  **Still running** (each with a worth-waiting / safe-to-close verdict; an unread result counts),
  **Next session** (natural continuations only). All-clear only when nothing is open or running:
  exactly `No loose ends remain open from this session.` or `All loose ends tied.` plus a friendly
  sendoff (read the clock, never guess the hour).
- Standing style rule for the whole wrap: concise, STE-inspired but human, markdown structure, no
  prose paragraphs.
- `skills/harvest-lessons/SKILL.md` "6. Report": one table (Candidate | Verdict | Where) plus one
  noise-count line.
- `tests/test_skill.sh`: 17 new content checks, seen RED first; out-of-family QC mutations RED.

### Fixed — the ship gate ran 1 of 14 suites
- `rtc-ship.json` `test_cmd`: the brace group closed before the pytest line, so 13 suites were
  echoed to stdout instead of reaching `parallel` (since b1cdaad). Now all 14 run; a planted
  SKILL.md mutation turns the gate red (exit 2).

## [0.13.19] — 2026-12-08 — memory index lines exempt from keep-every-trigger

### Changed — the 🧠 knowledge block's trim rule no longer covers memory index lines (user, 2026-12-08)
- `hooks/nudge.sh`: "trigger vocabulary survives trims" now scopes to body/doc trims and names the
  exception: MEMORY.md index lines are hooks for the situation of need — rephrase freely, literal
  triggers live in the memory's description/body. The old blanket wording kept index lines as
  dense trigger lists and the index pinned at its 25,000 B cap.
- `tests/test_memory_primers_20261125.sh` pins the exception ("situation of need"); RED before the
  hook edit, GREEN after.

## [0.13.18] — 2026-11-25

### Added — 🧠 knowledge block in the SessionStart nudge (run-5 §C migration, plan 2026-11-25-memory-plugin-primer Task 2)
- `hooks/nudge.sh` appends a compact knowledge block to the model-only `additionalContext`:
  doc trims are deletion reviews (red/green diff, map every removed paragraph to its new home,
  independent different-family review BEFORE shipping, trigger vocabulary survives,
  word-diff the whole doc; a budget yields to correctness); dumping a config/credential file
  prints key NAMES for all keys and VALUES only on an explicit safe allowlist — a denylist
  regex leaks (`pass$` missed `password`), and on a leak say so, name the credential,
  recommend rotation; verify by OUTCOME, never "no error" (WORKS/PARTIAL/BROKEN/INCONCLUSIVE,
  before→after snapshot, independent read), a NEGATIVE needs a planted positive, and a green
  test never seen red proves nothing — mutation-test it.
- New `tests/test_memory_primers_20261125.sh` pins each line's trigger tokens in the nudge
  output on both lanes (localhost proxy + gateway base URL). RED before the block landed;
  mutation-checked (remove one line → red, restore byte-identical → green).

## [0.13.17] — 2026-11-20

### Added — a closing report step: serve the loose ends, don't ask for them

- `skills/audit-loose-ends/SKILL.md` gains a **Closing report — serve the loose ends** section:
  after the reconciliation the agent serves the user the session's loose ends — deferred minors,
  open tasks and follow-ups, each with its durable home (waypoint / memory / ledger line),
  including anything noticed in passing but deliberately parked — and what it suggests doing next
  for each. An "all loops closed" claim is allowed only with named receipts (tests run, repos
  clean, store reconciled, secrets clean). Asking the user *what* is left is the wrong shape:
  tracking and serving them is the skill's job; the wrap signal is the user's half of the exchange.
- `tests/test_skill.sh`: 5 new assertions pin the section, the serve-not-ask framing, the parked
  findings, and the receipts requirement. Content-only change — skill body 1499/1500 words.

## [0.13.16] — 2026-11-15

### Added — Phase 3 Wave A: committed portable package (COORDINATION C1/C2)

- New `scripts/build-portable.py` (from the reviewed pilot pattern) generates the committed
  `portable/` package: same-name manifest, BOTH skills (audit-loose-ends + harvest-lessons),
  the SessionStart nudge hook, and the scripts/ scanner closure (audit-scan,
  memory-index-audit + its reviewed-stamp data file, observation-log, redact-secret,
  verify-paths, verify-state, waypoint-reconcile) — stdlib-standalone, invoked via
  `${CLAUDE_PLUGIN_ROOT}/scripts/`. install/ (host shims), templates/ and tests/ are
  host-only and stay out. Emits `PORTABLE-BUILD.json` (haiggoh-portable-build/1) and a
  deterministic `dist/audit-loose-ends-portable.zip`.
- `tests/test_portable.py` pins freshness, same-name manifest, no `bin/`, the
  host→portable skill/script set (byte-identical), closure completeness, the C2 schema,
  deterministic side-effect-free zip. The code-file `../` escape ban ignores ellipses
  (".../memory/" contains "../" as a substring).

## [0.13.15] — 2026-11-13 — compound read-only git commands no longer swallow writes/removals

- **Fixed:** a compound command whose git segment is read-only (`git status --porcelain &&
  echo x > ~/Documents/waypoints.json`, `… && rm <record>`) matched `GIT_READONLY` and the
  early return in `_bash()` skipped `_mine_shell_writes` / `_mine_shell_removes` /
  `_mine_heredoc_writes` entirely — the durable write or removal was reported as a
  "read-only git command … changed nothing", and the absence message asserted the FALSE
  "no write or remove command ran either". Mining now runs BEFORE the read-only
  classification; a command whose mining produced a durable finding is not counted as
  read-only git either. Measured end-to-end on a synthetic transcript (desktop-migration
  fleet Phase-1 probe); a pure `git status` still counts as read-only, and a tmp redirect
  now truthfully counts as "a write command ran" in the absence message.
- **Tests:** 5 new checks in `tests/test_audit_scan.py` (write mined, shell-write section
  renders, truthful absence message, removal mined, pure-git + tmp-redirect controls),
  red against the pre-fix code, green after.

## [0.13.14] — 2026-11-12 — unbacked waypoint claims in GAPS, report-is-not-a-fix check

- **Added:** the digest's GAPS section flags an **UNBACKED waypoint claim** — assistant prose
  saying a follow-up is "tracked on waypoints" / "recorded as a 🧭 waypoint" / "parked on the
  waypoint" when the session ran no mutating `waypoints.py add|edit|triage|done|reopen` (a
  read-only `list`/`show` backs nothing). A tracking verb is required in front, so ordinary
  uses of the word never fire. This is the 0.13.13 deferred remainder (obs 0063). Measured on
  the 150 most recent real sessions: 46 contained such a claim, 45 were backed, 1 was not.
  A negated span ("tracked in Jira, not on waypoints") is not a claim, and a global flag or
  quoted path before the subcommand (`waypoints.py --json add`, `"…/waypoints.py" edit`) still
  backs one (independent review findings, each planted as a test and mutation-checked).
- **Fixed:** the WAYPOINTS COMMANDS RUN section now also captures the interpreter form
  `python3 "$HOME/…/waypoints.py" <subcommand>`; it matched only a bare command before.
- **Added:** the reconciliation sweep checks that an incident report or postmortem shipped
  its cheapest enforcement artifact or was captured as a waypoint — a report alone fixes
  nothing (memory `report-is-not-a-fix`).
- **Fixed:** `tests/test_audit_scan.py` is Pyright-clean — the module-attribute monkeypatches
  use `setattr`, and the fake args class annotates `session` (5 pre-existing
  `reportAttributeAccessIssue` errors, no behaviour change).

## [0.13.13] — 2026-11-09 — lessons scanner recall + precision (plan docs/plans/2026-11-09-lessons-scanner-recall.md)

- **Fixed:** the structural lesson classes (`retry-after-fail`, `decision`) read only
  top-level `tool_result` records — a shape real transcripts never contain (af94571f: 0
  top-level vs 171 blocks; a 400-file sweep found 0) — so `--self-test` was green while both
  classes were inert on every real session. The extractor now pairs assistant `tool_use`
  blocks with the `tool_result` blocks inside the following `user` records by `tool_use_id`
  (retry-after-fail = same tool+target with different input within the next 3 tool calls;
  Bash target = first word plus the git subcommand; Edit/Write target = file_path), and reads
  AskUserQuestion `toolUseResult.answers` for decisions. The legacy top-level shape still
  fires (compatibility).
- **Added:** `guard-block` class — hook/permission denials in ERRORED tool results
  (`PreToolUse` / `hook error` / `BLOCKED` / `permission denied` / `denied by rule|hook` /
  `watch-your-step:`) plus `toolDenialKind=permission-rule` records; AskUserQuestion answer
  texts AND annotation `notes` now enter the correction pool (`look again` redirect shape
  included); RECALL GAP under GAPS when lesson-shaped durable writes (memory/observation-log
  *.md, playbook Pitfalls edits) have no candidate within ±50 records; golden recall scenario
  `golden--recall-af94571f.jsonl` asserting ≥4/5 planted lessons fire with the right class and
  both planted false positives stay silent; 0087 partial-agreement correction shapes.
- **Changed:** precision gate `_is_correction_text` — skill-injection bodies, ≥60%
  pasted-output turns, and `re.compile(`/`_LESSON_` harvester self-quotation no longer fire
  CORRECTION (af94571f lines 25/511 now silent); self-correction vocabulary widened (landed on
  the wrong / that's my bug / the cause was / root cause / looks wrong / false positive /
  re-extract / already true before / could not have failed), owned-failure pairing kept so
  neutral prose stays silent.
- Tests: 5 new block-shape/golden scenario fixtures + corpus MUST/MUSTNOT lines, unit tests
  with planted positives and negatives, every new predicate mutation-checked. Full parallel
  suite green; `--self-test` 33 lines/scenarios across 6 classes. Measured on af94571f:
  4 candidates (3 corrections + 1 schema-error, all false-positive-shaped) → 11 (4 retries,
  2 decisions incl. line 830, 2 self-corrections incl. line 1054, 1 guard-block at line 95,
  1 schema-error; lines 25/511 silent). Deferred: waypoint point 0063 (unbacked
  "tracked on waypoints" GAPS flag) — recorded on the waypoint.

## [0.13.12] — 2026-11-03 — memory-index-audit resolves the memory dir from the session, not cwd

- **Fixed:** `scripts/memory-index-audit.py` now derives the default project dir from
  `CLAUDE_CODE_SESSION_ID`'s transcript location (same lookup audit-scan.py uses), with the
  cwd encoding as fallback; a missing derived dir still fails loudly. Previously a foreign or
  drifted cwd resolved the wrong project or none at all (waypoint
  memory-index-audit-cwd-derivation). `MEMORY_AUDIT_PROJECTS_DIR` overrides the projects root
  (tests). `harvest-lessons` Step 5 no longer builds `--dir` from `basename $PWD` — it calls
  the script bare and lets the session identity resolve it.
- Tests: planted transcript fixture, run from a foreign cwd — session-id resolution names the
  transcript-derived dir, cwd fallback kept, `--dir` to a missing dir fails loudly. 11/11;
  mutation-checked (resolver disabled -> red). Full parallel suite green.

## [0.13.11] — 2026-11-03 — test suite no longer prints getcwd noise

- **Fixed:** `tests/test_verify_state.sh` removed temp repos while the shell's cwd was inside
  them, so every later subshell printed `shell-init: ... getcwd ...` (14 lines under the
  parallel gate; waypoint audit-loose-ends-test-suite). The test now `cd /` before each
  `rm -rf` of its cwd tree and captures its own stderr to pin the count at 0
  (`no getcwd shell-init noise`). Mutation-checked: removing all four guards turns the pin
  red with exactly 14 lines. Also: the `SCRIPT=` path is derived from the test's own
  location instead of a hardcoded checkout path. Full suite under the parallel gate: green,
  0 getcwd lines (was 14).

## [0.13.10] — 2026-11-01 — lesson-classifier recall gap closed (obs 0084)

- **Fixed:** `_LESSON_ADVICE` now also catches the advice shapes that were measured missing on
  session 4bc80515 ("can not be ignored", "has/must to be", "must be", "should survive",
  "you should …", "please re-check/verify/reconcile/double-check"). Recall on that session:
  3 → 5 of 7 queued mid-turn messages (the two still missed are a notes-question and a bare
  slash-command, not corrections); no regression on 717b9289 (still 12). Corpus gained one MUST
  per new shape plus a MUSTNOT; `--self-test` fires 20 lines across all 5 classes. Tests pin the
  new shapes via queue-operation fixtures.

## [0.13.9] — 2026-11-01 — independent-review restorations into the trimmed SKILL.md

- Reviewed the 0.13.7 trim with an independent model (gemini-3.8-flash validator) plus a
  scripted cross-reference scan; restored everything that was put there for a reason:
  the `resume-interrupted` cross-reference and the "nothing from the old session enters
  context except the digest" isolation rule in step 0; the run-`resolve`-every-pass rule
  and `triage <id> --tier …` / `--surface-on` commands in step 6; the `--reviewed` file-format
  note in step 1; the `command -v git` soft-dependency probe AND the pre-commit
  `redact-secret.py --scan-only` on record-repo commits in step 8 (the one security-relevant
  loss); the `record-repos` subcommand and `plans-dir-is-local-git-repo` memory pointer.
- ~1460 words — inside the 1500 budget (the user authorized going over if a restoration needed
  it; none did). `test_skill.sh`/`test_nudge.sh` pins all green; full suite green.

## [0.13.8] — 2026-11-01 — restore the first-invocation AskUserQuestion flow the 0.13.7 trim dropped

- **Fixed:** reconciling old vs new SKILL.md line by line found one real functional loss in
  the 0.13.7 budget trim: step 8's "record dir is not a git repo" branch lost the
  first-invocation AskUserQuestion flow (set up now / snooze / never) that a fresh install needs.
  Restored, compressed, in step 8. Everything else the trim removed is either reworded in place
  (all 35 contract phrases verified present) or moved to `docs/skill-history.md`.
- Still 1274 -> ~1330 words, inside the 1500 budget; `test_skill.sh`/`test_nudge.sh` pins green.

## [0.13.7] — 2026-10-31 — SKILL.md back inside the 1500-word budget; pyright ✘ findings fixed

- **Changed:** `skills/audit-loose-ends/SKILL.md` shrunk from 3,649 words (over the 1500-word
  skill budget, check-code SKILL-BUDGET, pre-existing since before 0.13.6) to under budget: the
  imperative procedure stays, incident history and measured rationale moved to the new
  `docs/skill-history.md` with a pointer. The waypoint-integration pseudo-code block was replaced
  by the real `scripts/waypoint-reconcile.py`. harvest-lessons SKILL.md was already in budget.
- **Fixed:** the two pyright ✘ findings in `scripts/audit-scan.py` (`spec`/`loader` Optional at
  the redact-secret import) are now guarded (`spec is None or spec.loader is None` → None), same
  guard in `tests/test_audit_scan.py`; the unused `_LESSON_DECISION_KEYS` constant removed.
  Remaining pyright ★ lines are intentional underscore-prefixed unused locals and deliberate
  test monkeypatching (`A.PROJECTS_DIR = …`) — advisory only, the CLI suite is the gate.
- Tests: full suite green in parallel (rtc-ship.json test_cmd); `test_version_consistency.sh`
  passes at 0.13.7.

## [0.13.6] — 2026-10-31 — the lessons classifier reads mid-turn messages and certifies its zeros

- **Fixed:** `audit-scan.py --lessons` printed 0 candidates for session 717b9289, which held 6 user
  corrections (obs 0083, waypoint audit-loose-ends-sharpen). Three causes, all fixed:
  (1) **records never entered the pool** — mid-turn messages arrive as `queue-operation` enqueue
  records, so user-typed text is now read from `last-prompt`, raw `user` records (text blocks
  only, never their tool results), and `queue-operation` enqueues alike; the remove twin is not
  read. Dedupe is on the whitespace-collapsed 160-char prefix because the harness truncates a
  re-recorded lastPrompt to ~200 chars with an ellipsis, so whole-text keys double-count one
  message.
  (2) **vocabulary** — only contradiction-shaped turns matched; advice-shaped ("we need to make
  sure …", "should not …", "neither … should …") and clarity-shaped ("what exactly are we talking
  about here?") turns now count too. Classification reads the first 400 chars only, so a pasted
  document (a whole SKILL.md as a user text block) no longer fires deep inside itself.
  (3) **the zero was not certified** — `--self-test` fired only 3 of the 5 reported classes. The
  corpus now covers all five: text lines plus record scenarios in
  `tests/fixtures/lessons-scenarios/*.jsonl` run through the SAME extractor (including a
  queue-operation mid-turn scenario planted from the real session). `--self-test` exits non-zero
  unless every reported class fires, and `--lessons` prints UNKNOWN instead of 0 for any class
  the corpus cannot fire.
- Measured acceptance: `--lessons` on 717b9289 went 0 → 12 candidates, including the 4 queued
  mid-turn corrections; mutation check — disabling the queue-operation read turns `--self-test`
  red on the scenario. Tests: fixture records + a corpus-less-copy UNKNOWN e2e in
  `tests/test_audit_scan.py`; full suite green (parallel, per rtc-ship.json).

## [0.13.5] — 2026-10-31

### Changed
- The plugin description (plugin.json, and the marketplace listing it feeds) is rewritten to describe
  the plugin's full current capabilities.

### Fixed
- `scripts/waypoint-reconcile.py` honours the plugin's soft dependency on waypoints. It imported
  `waypoints_core` at load time from one machine's checkout path, so anywhere else it crashed with
  `ModuleNotFoundError` — even on `--help`. It now imports lazily from the installed waypoints (the
  newest cached version; `WAYPOINTS_CORE_DIR` overrides, and a wrong override exits 2), and without
  waypoints or without a store it says "nothing to reconcile" and exits 0.

## [0.13.4] — 2026-10-31 — memory-index-audit measures against the real 25,000-byte cap

- **Fixed:** `scripts/memory-index-audit.py` defaulted `--limit` to 24,400 bytes, so an index between
  24,400 and 25,000 bytes was reported as over the limit when it was not. The harness cap is 25,000
  bytes (it prints that as "24.4KB", which is KiB; 17.1KB is 0.7 x 25,000) plus a 200-line cap.
  The `--help` text and `skills/harvest-lessons/SKILL.md` carried the same stale figure.
- Tests: new `tests/test_memory_index_audit.sh` pins both directions (24,700 bytes passes, 25,100 fails)
  and that an explicit `--limit` still overrides.

## [0.13.3] — 2026-10-30 — ✍️: the credit-moment mark lands on this plugin's surfaces

- The repo's GitHub About emoji (✍️) now leads what the user and model read at the plugin's credit
  moments (plan 2026-10-28, §Wave 2 Task 5): the SessionStart nudge's first token, audit-scan's
  printed report header and --help one-liner, a new ≤3-line Branding section in both SKILL.md
  files, the plugin.json description, and the README h1. Idle surfaces stay unbranded.
- Tests: exact-prefix pins for every branded surface (tests/test_nudge.sh, new
  tests/test_branding.sh, two checks in tests/test_audit_scan.py).

## [0.13.2] — 2026-10-30 — audit-scan's fallback selection no longer trusts mtime alone

- `audit-scan.py` ranks candidate transcripts by the newest record `timestamp` inside each file
  (tail read, mtime only when a file has none) instead of by file mtime. A resumed or rewritten
  transcript gets a fresh mtime with old content, so `--last N` could land on the wrong session.
  When the mtime winner and the content winner differ, a WARNING naming both goes to stderr.
- Unchanged: with `CLAUDE_CODE_SESSION_ID` set and plain `--last 1`, selection is still by identity.

## [0.13.1] — 2026-10-27 — the lessons scanner can prove it can fire

### Added — audit-scan.py --self-test, and the zero-guard line in harvest-lessons

The lessons classifier's zero is bounded by its vocabulary: the 2026-10-26 harvest runs found
zero candidates in a transcript stretch that DID contain self-corrections, because they were
executed as silent fixes matching no shape (observation 0050). Two changes:

- `audit-scan.py --self-test` pushes `tests/fixtures/lessons-corpus.txt` (a must-fire /
  must-not-fire corpus, planted positives for every class) through the same predicates the
  scanner runs, and exits non-zero if any class can no longer fire — pinpointing the line.
  A missing corpus is a loud SKIPPED, failing only under `--no-corpus-skip` (the
  redact-secret.py convention). Mutation-checked: rotting one pattern's vocabulary turns
  the self-test and the suite red.
- `harvest-lessons` states the rule at the point of use: before reading "0 candidates" as
  a finding, prove the scanner can fire.

## [0.13.0] — 2026-10-26 — the entry points resolve per call, so an update needs no re-wiring

### Added — shims, not symlinks, for the two scripts other plugins call

- `install/link-shortcuts.sh` installs `~/.claude/scripts/{redact-secret.py,memory-index-audit.py}`
  as **shims** instead of the symlinks they were. A symlink freezes the version at install
  time, so every plugin update left both entry points running the OLD copy until somebody
  re-ran the wiring by hand — and both are consumed by other plugins' flows, where a stale
  secret-scanner or a stale memory-index sweep is the failure nobody sees.
- The shim body is `install/shim-template.sh`, the same contract cost-tracker's
  wire-statusline.sh established: it resolves per call in one documented order
  (`AUDIT_LOOSE_ENDS_PLUGIN` → the `installPath` that `installed_plugins.json` records →
  the highest cache dir → exit 1), answers `--which` with the target it would exec, and
  forwards every other argument untouched — intercepting `--help` would break any target
  that takes its own.
- The resolution cache is keyed on the registry's **content checksum**, not its mtime: a
  registry rewritten twice inside the same second has an identical mtime on macOS, so a
  mtime-keyed cache serves the stale answer. Measured — it surfaced as a real failure in
  cost-tracker.
- Safety is unchanged from the symlink era and stricter where it matters: anything
  replaced is copied to a timestamped backup with its mode preserved, and a plain file
  this plugin did not write is **refused** (exit 1) unless `--force`.
- `tests/test_link_shortcuts.sh` (new, 27 cases) with three mutation checks — an inert
  registry step, an installer that writes symlinks, and an installer that refuses nothing
  each turn the new assertions red.

### Fixed

- The two entry points were symlinks into a workspace checkout, so a branch switch there
  silently changed what every other plugin's audit ran.


## [0.12.2]

### Added — harvest-lessons: match rule strength to its reader; the promotion ladder

- The disposition step now says the STRENGTH of a promoted rule is decided together with its
  LAYER: a zero-context reader (a fresh session, a successor) earns a blunt, unconditional
  form — nuance is what such a reader cannot be trusted to re-derive — while a reader who
  understands the mechanism can carry a scoped rule without loss.
- And before inventing a layer, the ladder runs: hook → one CLAUDE.md line → the owning
  skill's body → a new lean skill → a playbook; promotion retires the source (a dated
  "historical — canonical is X" header, same day). The ladder's home stays CLAUDE.md
  ("Where rules live"); the skill carries the lean operational pointer, not a restatement.
  (Batch C of the 2026-10-25 playbook plan.)

## [0.12.1]

### Fixed — the lessons classifier no longer mistakes outcome prose for self-corrections

- Measured 2026-10-24 (obs 0038): one session's harvest reported 13/13 "self-corrections" that were
  the agent's routine outcome prose — "★ Insight" markers, "Committed with the corrected trailer",
  "Mutation verified properly" — while the real corrections hid among them, indistinguishable. One
  reversal token alone ("corrected", "turned out") fires on outcome reports.
- `_is_self_correction` now requires BOTH a reversal signal AND an owned failure (my/our/I +
  wrong|mistake|conflat|fell into|misread, in one span); bare "CORRECTED" is dropped — the noisiest
  token, and every genuine use also carries an owned failure.
- Same-session A/B: the installed 0.11.1 flagged 3 candidates (one a pure plan statement); the fixed
  classifier flags 2, both real. "I conflated …" is newly detected — the old token list never
  contained it.

## [0.12.0]

### Fixed — the scanner can no longer report a clean result over paths it never opened

`redact-secret.py` skipped a missing file and skipped a directory, silently. Combined with a
path list built by word-splitting `git status`/`git diff` output, that produced the worst
shape of wrong answer: `0 occurrences across 222 files`, where a split had turned 27
filenames into 222 paths and 195 of them did not exist. The count was in the output the
whole time; nothing checked it.

- **`--require`** makes a missing path or a directory FAIL, naming every offending path and
  pointing at the count as the tell.
- The summary now reports **named** *and* **examined**, and prints `N NOT EXAMINED` when they
  differ — so the tell is visible even without the flag.
- Skips stay VISIBLE in the default mode: hiding one is how the original result read as clean.

### Added — `scripts/verify-paths.sh`, the guard that has a job again

The guard lived in `~/.claude/scripts/`, outside any repo, while the audit procedure needed
exactly this check and three memories pointed at it. It now ships with the plugin and is
tested by `tests/test_verify_paths.sh` (13 assertions, both directions):

    git diff --staged --name-only -z | scripts/verify-paths.sh --null

`--null` reads NUL-delimited paths, so a filename containing a space cannot be split — which
is the failure the guard exists to stop. The skill's step 6 now documents both defences and
explains why the count is the tell.

## [0.11.1] — 2026-10-24

### Added — three secret-handling lessons in step 6

- Committed fixtures hold key TEMPLATES: a fake value with a real vendor shape still trips GitHub push protection.
- Never print a secret and scrub it afterwards: BSD `sed` has no BRE `\|`, so an improvised redaction leaked a
  token while exiting 0. Filter by name before any value is emitted.
- A key found only in a LOCAL transcript is scrubbed, not rotated.
- `rtc-ship.json` declares the full test command, so the shell suites and the framework-free scanner tests
  gate a release too. No behaviour change.

## [0.11.0] — 2026-10-02

### Fixed — writes from INSIDE an interpreter heredoc body are no longer invisible

The last named blind spot of `audit-scan.py`. `python3 - <<'PY'` whose body does `open(p,'w')` names
its target in no shell construct, and the prose-masking strips bodies on purpose, so the path left no
trace. Measured 2026-09-11: session `06885ad1` listed **zero** memory files while
`cost-tracker-project.md` and `MEMORY.md` had both been rewritten; session `abf0127b` named 4 durable
records when 16 had changed, missing `~/.claude/CLAUDE.md` and `MEMORY.md`.

- New `_mine_heredoc_writes()` reads the RAW command, finds interpreter heredocs
  (`python`/`node`/`ruby`/`perl`), and reports a path only when it reaches a **write call** —
  `open(x,'w'|'a'|'x')`, `.write_text/.write_bytes`, `os.replace/rename`, `shutil.copy*/move` —
  directly or through a variable assigned from a path expression (literals, f-strings over known
  names, `Path(...) / ...`, `os.path.join`). Lines split on `;` too, for one-liners.
- **Precision first.** Triple-quoted strings and comments are blanked; a variable rebound to a
  non-path is forgotten; a call on any unknown name (`s.replace(...)`, `cfg.get(...)`) binds nothing;
  `cat > /tmp/x.py <<PY` is a file write, not an interpreter heredoc. Relative literals resolve
  against the cwd in effect at the heredoc opener, reusing the chained-`cd` logic from 0.8.0.
- Results join the existing lower-confidence `WRITTEN BY A SHELL COMMAND` section, tagged
  *(inside a heredoc body)*; a path with a delta record is still reported once.
- **Dogfood on the ground truth:** `06885ad1` now names `cost-tracker-project.md` and `MEMORY.md`
  (plus 11 other genuinely written files); `abf0127b` now names `~/.claude/CLAUDE.md`, `MEMORY.md` and
  the cost-tracker CHANGELOG/ROADMAP/SKILL. Spot-checked hits were all real writes.
- Still blind (documented in SKILL.md): a script written to a file and run later, runtime-computed
  targets. The `ls -lt` cross-check stays prescribed.

Tests: 6 positives, 8 negatives (each mention-only shape the waypoint warned about), 2 render checks.
Mutation-tested 9 properties, 9/9 caught; one negative fixture that let the unknown-name guard
survive was tightened until it failed.

## [0.10.0] — 2026-10-02

### Added — waypoint integration (`scripts/waypoint-reconcile.py`)

- **New `scripts/waypoint-reconcile.py`**: deterministic waypoint reconciliation that outputs a fixed-format action list (release, stale, prune). The wrap-up audit now reconciles the waypoints store with the session's work.
- **Release waiting items**: `promote_landed_waiting()` releases items whose targets have landed (`waypoints.py resolve` equivalent).
- **Detect stale waiting items**: identifies waiting items whose targets no longer exist (renamed/mistyped).
- **Prune done items**: `prune()` moves completed items to archive, keeping live store clean.
- **CLI contract**: `--session`, `--transcript`, `--repo`, `--json`, `--dry-run`, `--apply` flags. Default dry-run; `--apply` executes.
- **`--from-scan` integration**: `--session <id> --from-scan --repo <dir>` runs `audit-scan.py --repos-only --session <id> --all-projects` to discover touched repos + transcript, then runs all checks.

### Added — `audit-scan.py` repo tracking enhancements

- `--repos-only` flag now outputs one absolute repo path per line (consumed by verify-state.py `--from-scan`).
- `--json` output includes `"repos": sorted(s.repos)`.
- Tracks repos from `cd X && git ...` and `git -C X ...` commands in transcript.

### Changed — `verify-state.py` exit code contract

- Exit code 0 = CLEAN (no FAIL), 1 = NOT CLEAN (≥1 FAIL), 2 = usage error. WARN/UNKNOWN never change exit code.
- The model must now relay the `VERDICT:` line verbatim; may not author its own verdict.

### Added — waypoint integration to audit skill

- Skill Step 0 now runs `verify-state.py --from-scan` and relays its `VERDICT:` line verbatim.
- Harvest-lessons runs by default on wrap (opt-out via `AUDIT_HARVEST=0` or "no harvest").

## [0.9.0] — 2026-10-01

### Added — deterministic verdict gate (`scripts/verify-state.py`)

- **New `scripts/verify-state.py`**: deterministic repo state verification that prints a fixed-format `VERDICT:` block with exit code 0/1/2. The wrap-up audit no longer relies on model judgement — it must relay the script's `VERDICT:` line verbatim.
- **Repo checks G1–G7**: conflict markers (G1), dirty working tree (G2), branch status ahead/diverged/no upstream (G3), in-progress rebase/merge/cherry-pick (G4), version agreement plugin.json/VERSION/CHANGELOG (G5), GitHub release for newest tag (G6, UNKNOWN if gh unavailable), remote URL credentials (G7, value hidden).
- **Transcript checks T1 & H1–H4**: T1 checks if test commands' LAST run exited ≠0/was killed/timed out (last run wins). H1: `git add -A`/commit -a (WARN). H2: wrote to `~/.claude/plugins/cache/` (FAIL). H3: force-push/moved pushed tag (FAIL). H4: new untracked files with no `git check-ignore` hit (WARN, covered by G2).
- **no-hidden-changes detection**: reads `installed_plugins.json` + `settings.json` for `no-hidden-changes@` key + `enabledPlugins`; env `AUDIT_NHC=0|1` forces off/on.
- **Harvest by default**: skill Step 0 runs `audit-scan.py --lessons` always; if N>0 runs harvest-lessons (budget 3000 tokens); opt-out via "no harvest" or `AUDIT_HARVEST=0`.
- **Exit code contract**: 0 = no FAIL, 1 = ≥1 FAIL, 2 = usage error; WARN/UNKNOWN don't affect exit code.
- **`--from-scan` integration**: `--session <id> --from-scan --repo <dir>` runs `audit-scan.py --repos-only --session <id> --all-projects` to discover touched repos + transcript, then runs all checks.
- **`audit-scan.py --repos-only`**: new flag prints one absolute repo path per line (consumed by verify-state.py); `--json` adds `"repos": [...]`.
- **`audit-scan.py` repo tracking**: tracks repos from `cd X && git ...` and `git -C X ...` commands in transcript.

### Added — `scripts/verify-state.py` with full test coverage

- **Framework-free test suite** (`tests/test_verify_state.sh`): CLI contract (--help, --bogus, empty audit), read-only discriminant (planted write detection), all G1–G7 repo checks with planted positives (FAIL→PASS), Task 4 transcript checks (T1 killed/failed/rerun, H1–H4 no-hidden-changes traps).
- **Acceptance test**: `verify-state.py --session 13043911 --from-scan --repo /tmp` on the real incident transcript prints `VERDICT: NOT CLEAN`, exit 1 — reproducing the 2026-10-01 incident where model claimed "no loose ends" over conflict markers, unpushed rebase, killed suites.

### Added — `audit-scan.py` repo tracking + `--repos-only` flag

- New `Scan.repos: set[str]` tracks git work-tree roots from `cd X`, `git -C X`, or record `cwd` when git command ran there.
- `--repos-only` prints one absolute path per line (consumed by verify-state.py `--from-scan`).
- `--json` adds `"repos": sorted(s.repos)`.
- Tests: RF1 `git -C X` counts X as touched; non-git command adds no repo.

## [0.8.2] — 2026-09-30

### Fixed — `--lessons` precision, and a portable task-observer log path

- `audit-scan.py --lessons`: a **schema-error** is now only an ERRORED tool result whose text is a
  validation failure (`InputValidationError`, `Expected X, got Y`, `is expected as … but provided`).
  The bare word "schema" anywhere in a record used to match, so hook text, system prompts, prose and
  Edit payloads were flagged — 24/24 noise on a real session (now 0; a real `InputValidationError`
  elsewhere is still caught). The real shape — an `is_error` `tool_result` block inside a `user`
  record — was never examined before.
- `--lessons` **corrections** are deduplicated by prompt text: the harness re-records the latest
  prompt on many later lines, so one correction was listed 5×.
- New `scripts/observation-log.py` resolves where task-observer keeps its log instead of assuming
  one machine's path: `$TASK_OBSERVER_WORKSPACE`, then the user-scope `~/.claude/skill-observations/`
  (task-observer 3.x per-file `observation-log/`), then legacy per-project `log.md`; prints `none`
  when there is no log so the step skips silently, and reports a second legacy log as a shard.
  `--open` lists open entries for both layouts. The audit's step 5 and harvest-lessons step 4 now
  use it and write in the layout they find.
- Tests: 9 new lesson-precision checks (1 real shape counts, 5 mention-only shapes don't, dedupe);
  new `tests/test_observation_log.sh` (19: no log, legacy, per-file, pinned path with a space,
  shard report, `--help`, and a guard against re-hardcoding a path in the skills).

## [0.8.1] — 2026-09-25

### Fixed — plugin cache sync for same-version updates

- The install path is keyed on the version (`~/.claude/plugins/cache/<owner>/<name>/<version>/`), so a same-version push (v0.8.0 at 11c2ee6 → 639e10d with A1-A3 features) had nowhere new to land and left the installed copy stale. Version bump to 0.8.1 unblocks `claude plugin update` / `get-haiggoh apply`.

## [0.8.0] — 2026-09-24

### Fixed — phantom/doubled paths for shell writes after chained `cd`

The `DURABLE RECORDS WRITTEN BY A SHELL COMMAND` section reported paths that never existed:

- `/Users/bra0002h/.claude/local-session-self-identification.md` (really written in `~/.claude/projects/-Users-bra0002h/memory/`)
- `/Users/bra0002h/.claude/permission-classifier-and-allowlist.md` (same)
- `…/memory/projects/-Users-bra0002h/memory/local-llm-plan-project.md` (and 2 more): a **doubled** prefix.

The command shapes that produced them:
- `cd /Users/bra0002h/.claude/projects/-Users-bra0002h/memory && cat > file <<'EOF'` — resolved against the session's dominant cwd (`~/.claude`) instead of the `cd` target, because the heredoc body was masked before the `cd` was applied.
- `cd /Users/bra0002h/.claude && ... && cd projects/-Users-bra0002h/memory && ...` — a relative path was resolved against a cwd that already included the relative segment, which doubled it.

**Fix:** `_cwd_at_position()` now parses the command prefix up to each write/remove match, applying every `cd` in order. Absolute `cd` resets the base; relative `cd` joins it. Semicolon and `&&` separators both chain cwd updates. A known limitation: subshell scope is not tracked (all `cd` in the masked command apply in order).

Tests: planted fixture transcripts for all four shapes (absolute `cd`, chained `cd`, semicolon, semicolon-chained, relative `cd` after absolute, tilde expansion). Mutation-tested every new assertion. Dogfood-verified on the incident transcript `15e51af4` — all listed paths now exist on disk.

### Added — `memory-index-audit.py` generalized and wired into memory step

New standalone script `scripts/memory-index-audit.py` that:
- Derives the memory directory from cwd (`../projects/*/memory/`) rather than a hardcoded path.
- Accepts `--reviewed <file>` to suppress known stale-description exceptions (the file lists one filename per line; inline `# comments` are stripped).
- Exits 1 on orphans/broken links; `--stale-desc` flags a memory whose body announces a correction not reflected in `MEMORY.md`.
- `--help` exits 0 with usage; unknown flag exits 2.
- Writes nothing; read-only.

Wired into the audit skill's memory step (see SKILL.md changes).

### Added — `audit-scan.py --lessons` deterministic lesson candidate mining

New `--lessons` flag that scans transcripts for five deterministic signals, no LLM calls:
- **correction**: user prompt redirects ("no,", "that's wrong", "actually", "instead", "why did you", "I said", "don't")
- **retry-after-fail**: a tool error followed within ≤3 calls by a DIFFERENT command toward the same target (excludes identical retries)
- **decision**: AskUserQuestion answers (the user's choice plus any free-text note)
- **self-correction**: assistant text containing "CORRECTED", "turned out", "was wrong", "disproved", "false negative", "premise had decayed"
- **schema-error**: tool input validation errors (e.g., "Expected array, got str")

Output: `LESSON CANDIDATES (N)` section with line addresses and ≤160-char excerpts, plus a summary line the main skill reads:
`lessons: N candidates (c corrections, r retries, d decisions, s self-corrections, e schema-errors)`

If N>0, the main skill prints one line at end of pass: "N lesson candidates found — run harvest-lessons? (~N×1.5K budgeted)". Never runs automatically.

Tests: planted fixture transcripts for each signal (positive AND negative — identical retries and code-span "no" must NOT count). Mutation-tested every new assertion.

### Added — `skills/harvest-lessons/SKILL.md` opt-in budgeted sub-skill

Consumes `--lessons` output, fetches context with `--quote` (capped at candidates × budget), promotes validated lessons to the correct layer (CLAUDE.md / memory / rule-governing plugin), writes skill-improvement lessons to task-observer log (soft dependency), checks memory headroom before writing. Includes `--budget`, `--dry-run`, `--categories` flags.

### Added — Local record repos commit step (Step F / Step 7)

New general reconciliation step for durable record directories outside project repos (default: `~/.claude/plans/`):
- **If git repo**: `status --porcelain -z`, `redact-secret.py --scan-only` new/changed files, stage **by path** (never `-A`), commit with summary. No remote, no push. Skip files modified <2 min ago.
- **If not a repo, on FIRST invocation**: explain benefit (49 of 51 deleted plans only in git history), ask via AskUserQuestion: (1) set up now (recommended), (2) snooze, (3) never ask again. Durable choice stored in `~/.claude/.audit-loose-ends/record-repos.json` (visible, not hidden).
- Soft and probe-first: absent `git` → skip silently.

### Added — task-observer activation nudge (E1)

Probe-first line in `hooks/nudge.sh`: if task-observer skill exists (standalone or plugin), append "invoke task-observer before your first substantive tool use" to SessionStart nudge. No new hook registration (reuses existing plugin hook). Silent when skill absent. **Once task-observer ships its own hook (E-upstream), this nudge goes SILENT** when that hook is present — detected by checking installed task-observer plugin for `hooks/hooks.json`.

## [0.7.0] — 2026-09-23

### Fixed — "nothing found" and "nothing I could recognise" no longer render identically

`DURABLE RECORDS MODIFIED (0 file(s))` printed one sentence — *"none recorded — the session changed no
tracked file"* — for two completely different facts: that no write happened at all, or that writes
happened and none named a path the scan recognised. The second is a confession of blindness wearing the
costume of a clean bill of health, and **the calmer the output looked, the worse the coverage was.**

Measured on a real session that **deleted** `/Users/…/AGENTS.md`, a 37 KB always-loaded instruction
file, and was told the session changed no tracked file. A deletion of an always-on rule file is
precisely the change an audit exists to catch. The tool already knew which case it was in
(`saw_shell_write_cmd`); it just did not say so in the section where the reader actually looks, only as
a hint in `GAPS` — and a hint is not a finding.

- **Three distinct absence messages** replace the one unconditional sentence: a real modification
  prints none; a scan that saw write/remove commands but recognised no durable path says
  **"no path RECOGNISED"**, states that this is *a gap in THIS scan, not evidence that nothing
  changed*, and prescribes the `ls -lt`/`find -newermt` cross-check; a genuinely quiet session says
  *"none recorded, and no write or remove command ran either"*.

### Added — removals are mined and reported, in their own section

The write-shaped detectors (`>`, heredoc, `sed -i`, `tee`) **cannot** match a removal: `rm <path>` and
`mv <durable> <elsewhere>` name a durable path while redirecting nothing. Narrower root cause than the
heredoc gap, same failure mode, **opposite severity**.

- New `_SHELL_REMOVE_RES` + `_mine_shell_removes()`, tracked in `shell_removes` **separately from**
  `shell_writes`: "this file was deleted" and "this file was edited" call for different follow-up, and
  conflating them would imply an edit where there is now nothing to audit.
- New report section **`DURABLE RECORDS REMOVED OR MOVED AWAY BY A SHELL COMMAND`**, flagged ⚠️ because
  a deleted record cannot be audited later. `GAPS` adds whether those paths are gone *now* — a later
  step may have restored them.
- The surface filter is factored into `_durable_target()` and shared by both miners, so they cannot
  diverge into one reporting scratch files while the other stays quiet.
- **A fourth absence message, found by the pre-merge dogfood itself:** when a removal *was* recognised,
  claiming "no path RECOGNISED" contradicts the REMOVED section printed directly below it and points the
  reader at the wrong worry. That case now reads *"nothing MODIFIED — but see REMOVED below: this
  session's durable change was a deletion, not an edit."* Worth recording because it is the argument for
  dogfooding before merging rather than after: five mutation-tested assertions and five green suites did
  not surface it — running the thing on the real incident did, in one read.

### Added — a credential can land in the TRANSCRIPT, not only in a file

`redact-secret.py` scans files you can name; it cannot reach a secret that was **printed**. So the
skill's step 6 now covers it: an endpoint can hand back the credential — `ttyd`'s `/token` returns the
basic-auth pair **base64-encoded**, so printing that body publishes the password. It leaked exactly
that way once while a public tunnel was live and had to be rotated. Base64 is what makes it survive a
glance: it does not read as a secret, and a shape-based scanner will not flag it either. Treat any
`/token`, `/session`, `/whoami` or `/debug` route as credential-bearing, and **test auth by STATUS,
never by content** (`curl -o /dev/null -w '%{http_code}'`).

### Testing

`tests/test_audit_scan.py` +16 assertions (planted positive **and** rejected negative for each, per
this suite's standing convention); `tests/test_skill.sh` +5. Every new property was
**mutation-tested**: reverting the absence fix, dropping the REMOVED section, disabling the removal
miner, letting removals leak into writes, dropping the `/tmp` surface filter, and collapsing the recognised-removal branch each fail
the suite (6/6 caught); the five skill assertions likewise fail when the guidance is weakened (5/5 caught).
The new tests are inserted **before** the file's summary block, since this suite ends in a
`SystemExit` and anything appended after it would never run while the suite still printed green.

One honest residual, documented in the fixture: a path named only inside a **heredoc body** is
traceless — prose-masking strips the body, so no write construct survives and the scan falls through to
the quiet message. That is why the `ls -lt` cross-check remains prescribed rather than deprecated.

## [0.6.1] — 2026-09-21

### Fixed — waypoints 0.10.0 evidence gate compatibility

The waypoints plugin 0.10.0 introduced an **evidence gate** requiring `--evidence` or `--no-evidence`
when closing an item with `waypoints.py done <id>`. The audit procedure and nudge still taught the
old bare `waypoints.py done <id>` syntax, which now fails with exit code 2.

- Updated the SessionStart hook nudge (`hooks/nudge.sh`) to show the correct syntax:
  `waypoints.py done <id> --evidence "commit <sha>, tests N/N"` or `--no-evidence "superseded by <id>"`
- Updated the audit skill (`skills/audit-loose-ends/SKILL.md`) in two locations
- Updated `README.md` project overview
- Updated `tests/test_nudge.sh` to assert the new syntax
- Fixed a bash command substitution bug in `hooks/nudge.sh` where backticks in the heredoc were
  being interpreted as command substitution; now uses a proper heredoc with resolved paths

### Testing

- All existing tests pass (test_nudge.sh, test_skill.sh, test_redact_secret.sh, test_audit_scan.py)
- waypoints plugin's own evidence gate tests (28 tests) all pass

## [0.6.0] — 2026-09-20

### Fixed — the scan audited the wrong session, and said nothing about it

`audit-scan.py` selected its target with two heuristics that are both wrong for an agent session:

- the project directory came from `os.getcwd()`, but a transcript lives under the directory the session was **launched** in — and cwd drifts as a session moves between repos;
- candidates were then ordered by **file mtime**, so a ten-second nested `claude -p` probe outranked a thousand-record real session.

Measured: `--last 1` selected a 42-record child transcript over the live 1216-record session, reported "changed no tracked file", and would have certified a clean wrap for a session that had just cut three releases. **A clean bill for the wrong subject is worse than no check** — it is indistinguishable from a tidy wrap.

- **The default now identifies this session from `CLAUDE_CODE_SESSION_ID`**, which Claude Code exports into the Bash tool environment, and looks for `<id>.jsonl` across every project dir. That is an identity, not a guess. Self-identification applies only when no target was named: `--file`, `--session`, `--project`, `--all-projects`, `--since`, `--exclude`, and `--last N>1` all behave exactly as before, and the old cwd+mtime path remains the fallback when the variable is absent.
- **Added a wrong-subject warning.** When our own session id is known and is *absent* from the transcript being reported, the digest header says `⚠️ NOT THIS SESSION` with the current id. Selection can still be heuristic, so the remaining risk is made loud instead of silent. Nothing is invented when the id is unknown.

### Changed

- The nudge, `SKILL.md` and `README.md` now teach the bare invocation. They previously taught `--last 1`, which from this version onward *opts out* of self-identification and back into mtime ordering.

### Testing

- 10 new assertions in `tests/test_audit_scan.py`. The fixture deliberately gives the **wrong** transcript the **newer** mtime and puts the right one in a different project dir — a fixture where the correct answer is also the newest would pass against the broken code and prove nothing. Covers id lookup across dirs, the default, each override, the no-env fallback, and the warning firing *and* staying silent.
- Inserted **before** the summary: this suite ends in `SystemExit`, so appended cases would never run while the total still printed `ALL PASS`.
- Mutation-tested, both caught: removing self-identification fails an assertion; removing the warning fails an assertion. `scripts/audit-scan.py` restored to its exact pre-mutation shasum.

## [0.5.7] — 2026-09-18

### Added — skill observations as a reconciliation surface

- The audit procedure now scans `~/.claude/projects/<project>/skill-observations/` for stale OPEN
  entries: action them, or mark them ACTIONED/DECLINED with a date, and archive anything past 90
  days. An observation log is exactly the surface this plugin exists to reconcile — entries
  accumulate as OPEN because nothing ever revisits them. Treated as a SOFT dependency like the
  waypoints store: absent directory means skip the step silently.
- The step is documented as reviewing *proposals*, not authoritative state, so promoting one into
  a durable rule stays approval-gated rather than something the audit does on its own.

### Internal

- `tests/test_version_consistency.sh` asserts the manifest and the CHANGELOG's newest released
  heading agree, and that the heading has at least one bullet — a bump with no entry of its own
  was the specific way this drifted before.

## [0.5.6] — 2026-09-10

### Fixed — the scanner was blind to records written by the shell

MEASURED 2026-09-08: `audit-scan.py --last 1` reported **1** memory file modified for a session that
modified **3**. The two it missed were written by a heredoc and by `sed -i`; the one it caught used
the Write tool. Neither shell form produces a `file-history-delta` or a `Write`/`Edit` record, so
they were invisible — and a short `DURABLE RECORDS` list reads as *"nothing changed"* when it
actually means *"nothing changed through a tool I parse"*.

That inverts this tool's whole premise. The scan is documented as being right about what happened
while recollection is lossy; here recollection was right and the digest was wrong. It also bites
hardest exactly where it is used most: an auto-mode session is *instructed* to prefer `sed`/heredoc
over the Edit tool, so the sessions most likely to be audited this way were the ones it was
blindest on.

- Write targets are now mined from Bash command strings — `>`/`>>`, heredoc redirects, `tee`,
  `sed -i`/`perl -i`, and `mv`/`cp`/`install` onto a path — and reported under
  **`DURABLE RECORDS WRITTEN BY A SHELL COMMAND`**, a deliberately SEPARATE lower-confidence
  section. A path in a command is weaker evidence than a delta record (the command may have failed
  or been a dry run), so merging the two would trade this false negative for a false positive in
  the one section the audit acts on. A file with a real delta record is never double-reported.
- Mined from the prose-MASKED command, so a path quoted inside a commit message is not counted as
  a write, and filtered to durable surfaces — with temp dirs excluded, because `> /tmp/x.txt`
  matches the `docs` glob (`*.txt`) and is the commonest redirect in any session.

### Fixed — GAPS printed a generic disclaimer instead of naming what it saw

Second defect from the same run: GAPS printed *"anything from a file written by a shell redirect"*
**unconditionally**, including on the very session that had three such files. GAPS is the mechanism
that names what the tool cannot know, so it now reports the specific uncertainty — how many
shell-written paths were found and that no delta confirms the write landed — and keeps the generic
line only when no write-shaped command appeared at all.

### Fixed — a relative path resolved against the wrong cwd, inventing a path

Found by DOGFOODING the fix on the session that wrote it: the digest named
`cost-tracker/scripts/audit-scan.py`, a file in neither repo, because relative paths were resolved
against the session's *most common* cwd rather than the one in effect at that record. A session that
moves between repos gets a path that never existed — worse than no path, since it sends the reader
to audit a file that is not there. Now tracked per record.

Tests: 15 new checks (6 planted positives, 6 noise negatives, plus double-reporting, both GAPS
branches, and the cwd case) in the repo's framework-free style, mutation-tested **5/5** — removing
the miner, dropping the redirect pattern, merging the two confidence levels, reverting GAPS to the
unconditional line, and restoring the dominant-cwd resolution are each caught. The skill now
documents both sections, how to read them differently, and the residual blind spot: a path named
only *inside* a heredoc body is still undetected, so `ls -lt` over the records dir remains the
cross-check.

## [0.5.5] — 2026-09-07

### Fixed
- **The match window is now placed BEFORE the subject marker.** `condense()` cuts the stored value at
  that marker, so the window appended after it was never read — 0.5.3 and 0.5.4 both looked applied
  and a real ship one-liner still displayed its head. Both earlier fixtures happened to contain no
  commit, so nothing in the suite exercised the combination; the test now covers a late match *and* a
  commit subject in the same command, which is the shape every ship command in this repo has.

  Worth naming as a pattern rather than a one-off: three consecutive releases fixed a real cause of
  the same visible symptom, and each fix was verified against a fixture that isolated it. Isolating
  the cause is what let the next cause hide. What finally settled it was reproducing the digest's own
  offending line from the transcript and reading the stored value directly, rather than adding one
  more fixture.

## [0.5.4] — 2026-09-07

### Fixed
- **The match is now located BEFORE the command text is flattened.** The anchor accepts a newline as
  a command position, so flattening first removes the very character that makes a match possible.
  That silently undid 0.5.3 for any command whose operative call *began a line* rather than following
  an `&&` — including the shape that motivated 0.5.3 in the first place, a ship one-liner whose
  `claude plugin update` sat on a later line. It was still displaying the head, and the fix looked
  applied because the commands that happened to use `&&` had started rendering correctly.

### Tests
- A newline-anchored fixture, alongside the `&&` one. Mutation-tested: flattening before the search
  is caught. A third candidate fix — stripping a leading newline from the fragment — turned out to be
  dead code, since `split()` already drops it; removed rather than papered over with a test that
  would have passed either way.

## [0.5.3] — 2026-09-07

### Fixed
- **The retained slice of a command is now guaranteed to contain the match.** Third and last facet
  of the truncation defect: 0.5.2 displays a raw-kept command from its match, but a long one-liner
  can push the matching call past the retention cap, and with nothing left to match the display fell
  back to the head — so a `claude plugin update` entry showed the `python3 - <<PY` that opened the
  same line, exactly the misattribution 0.5.2 set out to remove. The head is still kept, because
  that is where the leading `cd` and therefore the repo name come from; a window around the match is
  appended to it.

### Tests
- The first version of this test was padded with a heredoc, and heredoc bodies are stripped *before*
  the cap applies — so the fixture never exceeded it and the test passed without exercising the fix
  at all (the mutation came back NOT CAUGHT and was right to). It now pads with real shell code and
  asserts up front that the match really does land past the cap. 4 assertions, mutation-tested 2/2.

## [0.5.2] — 2026-09-07

### Fixed
- **A raw-kept command is now shown from the MATCH, not from the head of the line.** The sections
  the audit is meant to trust most — plugin installs, automation changes, destructive commands,
  waypoints calls — print the command text itself, and a shell one-liner routinely carries the
  operative call last. So `claude plugin update audit-loose-ends` appeared under the
  `git add … && git commit …` that happened to open the same line, and a destructive entry showed a
  `mktemp` where the reader was looking for the `rm`. Unlike 0.5.1's defects the *entry* was true;
  the evidence printed beneath it belonged to a different command, which is its own way of being
  wrong — a reader checking the digest against the session finds them disagreeing. The fragment is
  marked `… ` so it is visibly mid-command, steps over the operator the anchor matched (otherwise
  every entry reads `… && claude plugin update`), and is still capped.

### Tests
- 6 new assertions, mutation-tested 4/4. The operator step-over needed an exact-equality assertion
  to be caught at all: an `in` check on the command still passed with the `&&` left on the front.

## [0.5.1] — 2026-09-07

### Fixed
Four defects in `audit-scan.py`, all four found by dogfooding 0.5.0 — running the finished scanner
on the very session that built it. Each one **fabricated** a fact rather than missing one, which in
an audit is the worse failure: nothing in the digest tells a reader that an entry was invented.

- **Prose in a quoted argument was read as shell code.** 0.5.0 stripped heredoc bodies, but the same
  prose also arrives as `gh release create --notes "…"`, whose body is a changelog *describing the
  commands being detected*. Because the start of a line counts as a command position, a changelog
  line beginning `claude plugin update …` was reported as a plugin update that ran. `shell_only` now
  also masks multi-line quoted data, quote-aware: `$( )` inside quotes is live code and is followed
  as such, and a data region is blanked segment by segment — the runs between its quotes and any
  substitution inside it — so `--notes "$(cmd "prose")"` loses the prose and keeps the `$(cmd`.
  Same-line arguments are left alone; an unterminated quote treats the remainder as data, which
  under-detects in data rather than over-detecting prose as commands.
- **A long commit message truncated away the commands that followed it.** The *raw* command was
  stored, so a 40-line message consumed the retention budget and the `git push` / `git tag` /
  `gh release` after it were cut off — the digest printed `push` with no target and `tag ?` with no
  version. What is stored is now the shell code, with the subject carried explicitly beside it.
- **`git tag` with no operand is a listing.** `git tag | tail` changes nothing, yet it was reported
  as a tag creation with `|` as the tag name. A tag operand is now required, and the listing is
  counted as read-only git.
- **`cd ~/ClaudeWorkspace;` produced the repo name `ClaudeWorkspace;`** — trailing shell punctuation
  is now stripped.

Found while fixing the above: `GIT_READONLY` carried a trailing `\b` on the whole alternation, so
every alternative ending at `$` or a shell operator could never match — `git tag` and `git branch`
were silently uncounted. Boundary placement, not vocabulary, and invisible in a passing suite
because a read-only tally that is too low looks like a quiet session.

### Tests
- 15 new assertions covering all of the above, and **mutation-tested 11/11** on the new paths. Two
  of those mutations initially came back NOT CAUGHT and both were the tests' fault, not the
  mutations': one asserted `SUBJ_MARK not in output` when the marker begins with a newline, so
  flattening the value passed it trivially; the other exercised only the closing half of a
  two-sided rule. The `$( )` segment split is now tested from **both** sides — prose before the
  substitution and prose after it — because either half alone leaves the false positive intact.

## [0.5.0] — 2026-09-07

### Added
- **`scripts/audit-scan.py` — reconcile a session by scanning its transcript instead of resuming
  it.** The facts this pass needs are a few hundred bytes; the context they normally arrive in is
  megabytes. Reloading a 300k-token session to tidy up has cost several dollars in one go, which is
  more than the work being reconciled — so the audit now starts from a digest read from **outside**
  the transcript, in a fresh cheap session, the way `resume-interrupted` recovers one.
  - Emits, in a few KB: durable records modified **grouped by surface** (memory / plans / waypoints /
    CLAUDE.md / settings / hooks / automation / scripts / skills), the waypoints commands run,
    commits / pushes / tags / releases condensed to repo-plus-subject, automation that was actually
    **changed** rather than merely inspected, the task list's end state, and a **GAPS** section
    naming what it cannot determine.
  - **What makes it cheap:** Claude Code already records every modified file as a tiny
    `file-history-delta` carrying just a path, so the authoritative answer costs one small record
    per file version and the Edit/Write arguments — the largest payloads in the file, and the reason
    a naive scan would cost as much as the thing it replaces — are never read.
  - **`--quote REGEX --budget N`** is the other half: matching records only, with line addresses and
    a hard character cap. The digest is deliberately too terse to answer follow-ups, so without a
    targeted way to go deeper the only option would be loading the session. Paying per question is
    the economy.
  - Reports its **own compression ratio**, so the saving is measured rather than asserted: ~600× on
    a 4.8 MB transcript.
  - Selection: `--last N`, `--session`, `--project`, `--all-projects`, `--since`, and `--exclude` for
    skipping the live session, which has not finished and so cannot be reconciled yet. `--json` for
    the unabridged facts, `--list` to see what would be scanned. Read-only in every mode, asserted
    by a byte-comparison test.
  - Quoted text is scrubbed through the plugin's **own** `redact-secret.py` rather than a
    hand-rolled pattern, and a redactor that fails to load or errors is reported as UNAVAILABLE /
    fails closed — never silently skipped.
- **Step 0 in the skill, and it applies to an ordinary wrap too.** Not only the expensive case: after
  a compaction your own record of the early session is gone while the transcript's is not, and that
  early work is exactly what gets left stale. Recall is also lossy in the direction that matters — it
  favours what was recent and interesting, while the audit needs what was *touched*. The rule: run it
  unless the session is short enough to name every file you changed.
- The skill and README state plainly what the scan does **not** do: it locates drift without judging
  it. A changed memory file is not a correct one; a commit is not a clean tree. Steps 1–6 still do
  the looking. The README also documents why this is not
  [`cc-transcript`](https://github.com/haiggoh/claude-code-transcript-distiller) — measured, not
  assumed: that distiller turns the same 4.8 MB transcript into a 352 KB capsule (~88k tokens), which
  is the right artifact for reading a session and the wrong one for reconciling it.

### Tests
- `tests/test_audit_scan.py` — framework-free, no pytest. Every detector is tested against a
  **planted positive** as well as its negative, because during development three detectors "passed"
  by finding nothing: a heredoc-stripping fix silently removed the real `launchctl` calls along with
  the false ones and the digest looked *cleaner* for it. A detector that cannot be shown to fire is
  indistinguishable from a broken one.
- Mutation-tested **21/21**. The sweep additionally exposed four tests that were asserting nothing:
  a fixture that placed the planted string where an anchor rejected it anyway, a size check that
  passed via a different cap, an assertion that compared a truncation against the very constant that
  produced it, and a fixture helper that ran `json.dumps` over its own deliberately-malformed lines
  and thereby made them valid. All four are fixed and now fail when the behaviour is removed.
- Bugs the tests caught and now pin: `realParentDir` + `trackingPath` were joined into a doubled
  path so no file matched its own tool call; macOS's `/tmp` → `/private/tmp` symlink made one file
  appear as two; `Read` was counted as a file change; `redact-secret`'s `DEFAULT_PATTERN` is raw
  **bytes** and passing it uncompiled made every quoted line come out `[REDACTION FAILED]` — safe,
  silent and useless.

## [0.4.0] — 2026-09-07

### Added
- **Releasing `waiting` waypoints is now part of the routine reconciliation, alongside pruning.**
  The two are the same duty pointed in opposite directions: pruning clears finished work out of the
  live store, releasing clears a *false block* off unfinished work. An item parked in the `waiting`
  tier is presented as nothing-for-you-to-do; once its condition is met that presentation is drift
  of exactly the kind this skill exists to catch, and arguably worse than a stale done-flag because
  it hides work that is ready to start. The pass now runs `waypoints.py resolve` every time — the
  release it performs may have been earned in an earlier session, so it is not conditional on
  having touched a waiting item this session.
- **The two things `resolve` cannot do are now stated as the reader's job.** It keys purely on
  whether the target item is `done`, which leaves two gaps that would otherwise look discharged:
  - *The milestone is descriptive, never evaluated.* `--waiting-on "some-id @ the design doc lands"`
    releases only when `some-id` closes entirely, even if that milestone was reached long ago. The
    pass now reads `waypoints.py list --waiting` and judges each milestone, releasing with
    `waypoints.py triage <id> --clear`. This is the common case for a long-running target with
    several milestones.
  - *Dangling targets are surfaced, not repaired.* `resolve` reports a waiting item pointing at a
    target that no longer exists and deliberately refuses to guess. That report is an orphaned
    record and is now explicitly this pass's to fix — repoint it with
    `triage <id> --waiting-on "<real-id> @ …"` or clear the block.
- Documented ordering: **`done` → `resolve` → `prune`**, with the note that pruning first is not
  wrong (an archived target still counts as landed), only a worse read of the same store.
- `tests/test_skill.sh` — the first content test over `SKILL.md`, pinning the load-bearing
  instructions of the release contract. Both halves are asserted, because prose that keeps
  `resolve` and drops the hand-judgement would leave milestone-met items parked forever with
  nothing in the repo noticing. Mutation-tested 5/5 against `test_nudge.sh`.

### Changed
- The SessionStart nudge now names `resolve` in the sequence and carries the milestone caveat, so
  the always-loaded surface and the skill agree.
- The soft dependency is now **two** probes, not one. `command -v waypoints.py` still gates the
  whole step, but the `waiting` tier and `resolve` shipped later than `done`/`prune`, so a
  waypoints old enough to lack the subcommand is treated as "this store has no waiting tier,
  nothing to release" — skipped silently, never reported as a failure, never emulated.

## [0.3.0] — 2026-09-04

### Added
- **Pruning is now part of the routine reconciliation.** `done` leaves a waypoint in the LIVE
  store — only `prune` moves the closed pile into the archive — so a session that faithfully
  closed its items still left the store growing a permanent tail of finished work. The audit
  pass now sweeps closures and then prunes, in that order, so one pass covers the session.
- **Soft dependency on waypoints, probed rather than assumed.** Step 5 runs only when
  `command -v waypoints.py` finds the CLI. On a machine without waypoints the step is skipped
  silently: nothing is printed, and no `waypoints.py` command is attempted.
- The nudge and the skill now state the rule that the store JSON is **never** hand-edited when
  the CLI is missing — it is one JSON document, so a botched escape makes every item unreadable
  at once, not just the one being touched.

### Fixed
- The command name in the nudge, the skill and the README was `waypoints done <id>`; the CLI on
  the Bash-tool PATH is `waypoints.py` (the extensionless `waypoints` launcher is a different
  entry point). Three tests now assert the corrected name, the prune step and the probe.

## [0.2.0]
- Ship the secret scanner at the step that used to improvise a `grep`.

## [0.1.1]
- Drop bare "wrap" from the triggers; keep "wrap up" / "tidy up" / "audit".

## [0.1.0]
- First release: end-of-task reconciliation of durable records.
