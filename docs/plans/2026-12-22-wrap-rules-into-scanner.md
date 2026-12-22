# audit-loose-ends 0.18.0 — wrap rules move from skill prose into the scanner — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Playbooks:** `Playbook-milestone-qc-offload-test-proof.md` (milestone QC, mandatory) and
`Workflow — Feature Branches, Git Checkpoints, and Safe Work Preservation.md`. Found with
`ls ~/.claude/plans/_PLAYBOOKS/` + `grep -il -E 'scanner|audit-scan|skill.*(prose|body|budget)|deterministic'`
(only other hit, `Playbook-classify-memory-index.md`, matched "deterministic" and does not apply).

**Goal:** `audit-scan.py` decides the deterministic parts of a wrap (which mode, what still runs,
who the peers are, which lesson candidates an earlier harvest already saw, a session-verdict
prefill) and prints them as verdict lines, so the skill body only says "read line X" instead of
explaining the rule.

**Architecture:** Same pattern as the existing `follow-up store:` verdict (`_followup_store()`):
one pure-ish helper per rule in `scripts/audit-scan.py`, its result printed by `report()` as a
section and emitted under a key in `--json`, then the matching SKILL.md prose is replaced by a
pointer to that line. No new files except test fixtures.

**Tech Stack:** Python 3 stdlib only (the scanner's existing constraint); bash tests; the repo's
`tests/test_audit_scan.py` harness (`check`/`eq` helpers, subprocess runs of the script).

**Spec:** the user's request, 2026-12-22 (this session, bcb8b177): *"regarding prose length, we
don't have to enforce the 1500 limit now, I don't want to loose functionality. but consider if
some of that could be written in deterministic code, making some of the lenghthy prose
explanations superfluous because the script already has the rules baked in."* — approved as
"Yes, after 0.17.5". Behavioural spec for the wrap itself:
`~/.claude/plans/extend wrap command for better coverage with peer coordination.md`, as shipped
in 0.17.3 + 0.17.5. Plus the user's harvest rule (2026-12-22): **no hard cap on lesson
candidates; control cost through precision (fewer false positives), never by dropping.**

## Global Constraints

- **No functionality lost:** every rule removed from SKILL.md prose must be enforced by a scanner
  line the prose now points at, and pinned by a test. A rule needing judgement stays prose.
- **Skill word budget is NOT enforced this release** (user, 2026-12-22); report the before/after
  count in the CHANGELOG, do not trim judgement prose to hit 1500.
- **Never drop a lesson candidate.** Re-detections are MARKED, still printed, still counted.
- **The skill body must never name the follow-up store or another plugin** (existing rule,
  `test_skill.sh` "never names waypoints"); the scanner may probe, the body may not name.
- Stdlib only; `#!/usr/bin/env python3`; `--help` lists every new section/flag.
- An env override that is SET but invalid aborts with a message naming it (user CLAUDE.md).
- Fixtures are built from MEASURED record shapes (below), never invented ones — the 0.17.x
  `_unread_background_results` bug came from a fixture modelling a shape that never occurs.
- Version 0.18.0 everywhere (`.claude-plugin/plugin.json`, CHANGELOG, `portable/` rebuild).

### Measured record shapes (session bcb8b177, 2026-12-22)

- **Background launch:** assistant `tool_use` `{"name":"Bash","input":{"run_in_background":true,…}}`;
  its `tool_result` content starts `Command running in background with ID: <id>. Output is being written to: <path>`.
- **Completion:** `{"type":"queue-operation","operation":"enqueue","content":"<task-notification>\n<task-id><id></task-id>\n<tool-use-id>…</tool-use-id>\n<output-file><path></output-file>\n<status>completed|failed</status>\n<summary>…</summary>\n</task-notification>"}`,
  often repeated as a `user` record with the same XML as string content. De-duplicate by task id.
- **Quoted notifications:** the same XML also appears INSIDE other tool_results (e.g. a grep of a
  transcript, bcb8b177 line 160). Only a `queue-operation` content string or a `user` record whose
  whole content is the notification counts.
- **User prompts:** `last-prompt` records (`Scan.prompts`); skill injections start with
  `_SKILL_INJECTION_PREFIX`.
- **Peers:** `~/.claude/sessions/<pid>.json` with keys `pid, sessionId, cwd, name, status,
  procStart, updatedAt, kind`. Live = pid exists AND `ps -o lstart= -p <pid>` equals `procStart`
  (pids recycle).
- **Cross-session messages:** sent = `tool_use` name `SendMessage` (`input.to`); received = user
  text containing `<cross-session-message from="…" from-session="…" from-name="…">`.

## Review Focus

1. **Scanning ANOTHER session** (`--session X` from a fresh audit session): MODE must not report
   that session's last prompt as this wrap's mode → print `MODE: unknown (scanned session is not
   this one)` unless the transcript's id equals `CLAUDE_CODE_SESSION_ID`. Test in Task 1.
2. **Quoted notification text** inside a tool_result must not mark a task complete or running.
   Test in Task 2 (fixture: a grep output tool_result containing a `<task-notification>` block).
3. **A background task launched in an earlier session segment and completed after a compaction**
   — the completion record exists, the launch result is far earlier: still matched by id. Test in
   Task 2 (launch at line 2, completion at line 400 of a fixture).
4. **The current wrap's own `--lessons` run** must not count as an "earlier harvest" (it sits
   after the last user prompt). Test in Task 4.
5. **Stale peer registry files** (pid dead, or pid recycled with a different `procStart`) must not
   be listed as live peers. Test in Task 3 with `AUDIT_SESSIONS_DIR` fixtures using this test
   process's own pid (live) and an impossible pid (dead) and a wrong `procStart` (recycled).

---

### Task 1: MODE line — keyword wrap vs audit — `free:session`

**Files:** Modify `scripts/audit-scan.py` (new helper near `_followup_store`, ~L1133; `report()`
prints it first, right after the header; `--json` key `mode`). Test: `tests/test_audit_scan.py`.

**Interfaces:**
- Produces: `_wrap_mode(prompts: list[str], is_self: bool) -> tuple[str, str]` returning
  `(mode, prompt)` where mode ∈ `{"keyword-wrap", "audit", "unknown"}` and prompt is the deciding
  prompt (truncated 80). `report()` line: `MODE: keyword-wrap  (last prompt: "ok, wrap")`.

- [ ] **Step 1: Write the failing tests** — a table test over `_wrap_mode([p], True)` (import the
  script via `importlib.util.spec_from_file_location`):
  keyword-wrap: `"wrap"`, `"Wrap."`, `"wrap up"`, `"wrap it up!"`, `"let's wrap"`, `"ok, wrap"`,
  `"continue then wrap"`, `"thanks, let's wrap it up"`;
  audit: `"wrap this line in a div"`, `"wrap the function in try/except"`, `"/audit-loose-ends"`,
  `"audit"`, `"tidy up"`, `"/audit-loose-ends:audit-loose-ends wrap"` (explicit invocation wins —
  spec: "unless I specifically invoke only /audit-loose-ends"), a 400-char prompt that ends in "wrap";
  unknown: any prompt with `is_self=False`; `[]` → `("audit", "")`.
  Plus an end-to-end check: a fixture transcript whose last `last-prompt` is `"wrap"`, run with
  `CLAUDE_CODE_SESSION_ID` set to its id → stdout contains `MODE: keyword-wrap`; same fixture with
  a different id → `MODE: unknown`.
- [ ] **Step 2: Run — expect FAIL** `python3 tests/test_audit_scan.py` → the new checks fail (`_wrap_mode` undefined).
- [ ] **Step 3: Implement.** Rule: the LAST prompt, stripped; explicit `/audit-loose-ends` anywhere
  → audit; else keyword-wrap iff ≤ 80 chars and it ENDS in `wrap`, `wrap up`, `wrap it up` or
  `let's wrap` (optional `it up`), followed only by `.`/`!` — the closing-clause test is what
  separates "ok, wrap" from "wrap this line".
- [ ] **Step 4: Run — expect PASS**, then the full `python3 tests/test_audit_scan.py`.
- [ ] **Step 5: Commit** `feat(scan): MODE line decides keyword wrap vs audit`.

### Task 2: STILL RUNNING + UNREAD from the real record shapes — `free:session`

**Files:** Modify `scripts/audit-scan.py` — REPLACE `_unread_background_results` (L2184) with
`_background_tasks`; update its two callers (`report()` ~L1173, `--json` ~L2488). Replace the
fake-shape fixture at `tests/test_audit_scan.py:~1849` with measured shapes.

**Interfaces:**
- Produces: `_background_tasks(path: str) -> list[dict]`, each
  `{"id": str, "line": int, "desc": str, "output_file": str, "status": "running"|"completed"|"failed"|str, "read": bool}`;
  `read` = a later `Read`/`Bash` names the id or output file. `report()` prints
  `STILL RUNNING (no completion notice)` for `status=="running"` and
  `UNREAD BACKGROUND RESULTS` for finished-but-unread. `--json`: `background` (all) and
  `unread_background` (kept, same meaning, for compatibility).

- [ ] **Step 1: Failing tests** with a fixture built from the measured shapes: task A launched,
  notified `completed`, output Read later → not listed; B launched, notified `failed`, never read →
  UNREAD with status failed; C launched, no notice → STILL RUNNING; D's notification appears only
  QUOTED inside a tool_result (Review Focus 2) → D is STILL RUNNING; E launched at line 2, notified
  at line 400 (Review Focus 3) → completed. Also assert the notice repeated as queue-operation +
  user record yields one entry.
- [ ] **Step 2: Run — expect FAIL.**
- [ ] **Step 3: Implement** — map `tool_use_id → id` from the launch tool_result text
  (`Command running in background with ID: (\S+?)\.`), statuses from standalone notification
  records only (regex on `<task-id>(.+?)</task-id>` and `<status>(.+?)</status>`).
- [ ] **Step 4: PASS** + full `tests/test_audit_scan.py`; then run on THIS session's real
  transcript (`--session bcb8b177`) and confirm the tasks this session launched appear as
  completed (receipt in the commit body).
- [ ] **Step 5: Commit** `fix(scan): background tasks read from the real record shapes`.

**Milestone QC 1 (after Task 2):** run `Playbook-milestone-qc-offload-test-proof.md` — `free:dispatch`
out-of-family review of Tasks 1–2's diff; mutate (a) the closing-clause regex, (b) the
standalone-record filter, (c) the id de-dup → each must turn a test RED.

### Task 3: PEERS section — `free:session`

**Files:** Modify `scripts/audit-scan.py` (helpers `_peers`, `_cross_session_messages`; `report()`
section; `--json` key `peers`). Test: `tests/test_audit_scan.py`.

**Interfaces:**
- Produces: `_peers(self_id: str, sessions_dir: str) -> list[dict]` (`name, session_id, cwd,
  status, kind`), live only, self excluded; `sessions_dir` = env `AUDIT_SESSIONS_DIR` else
  `~/.claude/sessions` (set but missing → exit 2 naming the variable).
  `_cross_session_messages(path: str) -> dict` `{"sent": [{"to", "line"}], "received": [{"from_session", "from_name", "line"}]}`.
  `report()` prints `PEERS (live sessions; Deliver goes to these)` rows
  `<name> · <session_id[:8]> · <cwd> · <status> · sent N / received M`, then
  `HANDOFF RECORDS NAMED` = transcript paths matching `handoff[^/\s]*\.md`.

- [ ] **Step 1: Failing tests** — `AUDIT_SESSIONS_DIR` fixture dir with: this test process
  (`os.getpid()`, real `procStart` from `ps`) → listed; pid 999999 → not listed; own pid with a
  wrong `procStart` → not listed (Review Focus 5); a file whose `sessionId` equals the scanned id →
  not listed (self). Message fixture: one SendMessage, one received block → counts 1/1.
  `AUDIT_SESSIONS_DIR=/nonexistent` → exit code 2, stderr names `AUDIT_SESSIONS_DIR`.
- [ ] **Step 2: FAIL.** **Step 3: Implement.** **Step 4: PASS** + full suite.
- [ ] **Step 5: Commit** `feat(scan): PEERS section lists live peers and messages exchanged`.

### Task 4: Harvest re-detections are marked, never dropped — `free:session`

**Files:** Modify `scripts/audit-scan.py` `lessons()` (L2297) and its candidate printing. Test:
`tests/test_audit_scan.py` lessons block.

**Interfaces:**
- Consumes: candidate dicts (`type, line, excerpt, transcript`).
- Produces: `_prior_harvest_lines(path: str, last_prompt_line: int) -> list[int]` = lines of Bash
  `tool_use` whose command contains `audit-scan.py` and `--lessons`, strictly before the last
  user prompt's line. Each candidate with `line < max(prior)` gets `seen_at = <that line>`.
  Printing: unseen first, then seen, suffix ` [seen by harvest @L<line>]`; summary line gains
  `, K already seen by an earlier harvest` — `total` and per-class counts are UNCHANGED.

- [ ] **Step 1: Failing tests** — fixture: candidates at lines 10 and 50, a `--lessons` run at
  line 30 before a user prompt at 40, and the current wrap's `--lessons` run at line 60 after it
  (Review Focus 4) → line-10 candidate marked `@L30`, line-50 not marked; `lessons: 2 candidates`
  still says 2; `1 already seen` appears.
- [ ] **Step 2: FAIL.** **Step 3: Implement.** **Step 4: PASS**, plus `--self-test` still 45/45,
  plus run `--lessons` on e565947e and record how many of its 24 are marked (expect the 17
  re-detections the 2026-12-21 pass named).
- [ ] **Step 5: Commit** `feat(lessons): mark candidates an earlier harvest already saw`.

### Task 5: SESSION VERDICT prefill — `free:session`

**Files:** `scripts/audit-scan.py` (helper + last section of `report()`; `--json` key `verdict_prefill`).

**Interfaces:**
- Consumes: Task 2's `_background_tasks` output.
- Produces: `_verdict_prefill(bg: list[dict]) -> tuple[str, list[str]]` → `("keep open", reasons)`
  when any task is running or unread, else `("close?", [])`. Line:
  `SESSION VERDICT (prefill): keep open — 1 background task without completion notice` or
  `SESSION VERDICT (prefill): close? — no running or unread background work; Open and Deliver still need judgement`.

- [ ] **Step 1–5** as above: tests for both branches, FAIL, implement, PASS, commit
  `feat(scan): session-verdict prefill from background state`.

**Milestone QC 2 (after Task 5):** same playbook; mutations: (a) drop the `procStart` comparison,
(b) count the current `--lessons` run as prior, (c) prefill ignores unread → each RED.

### Task 6: Skill prose points at the scanner lines — `cloud:spec-holder`

`cloud:` reason (checkable, expires when this session closes): the wording decisions and review
findings that justify each sentence live in session bcb8b177, not in the repo; a deletion review
of shipped safety prose needs them. Expires the moment those are written into this plan's Task 6
notes.

**Files:** `skills/audit-loose-ends/SKILL.md` (Two modes, Closing report blocks 2–3, verdict),
`skills/harvest-lessons/SKILL.md` (noise-first paragraph), `hooks/nudge.sh` (unchanged unless a
pinned phrase moves), `tests/test_skill.sh`.

- [ ] **Step 1: Re-point pins first** — for each prose rule being replaced, change its pin to
  assert the POINTER (`MODE line`, `STILL RUNNING`, `PEERS`, `seen by harvest`, `SESSION VERDICT
  (prefill)`) and add a test in `tests/test_audit_scan.py` that the scanner prints that section.
  Run → pointer pins FAIL.
- [ ] **Step 2: Rewrite** each block to: what to read, and the judgement that remains (e.g. Deliver
  keeps "what their work depends on / corrections"; only the peer-discovery sentence goes). Keep
  every behavioural rule that is not computed.
- [ ] **Step 3: Deletion review** — red/green diff; map every removed sentence to the scanner line
  or the kept sentence that now carries it (table in the commit body). Word count before/after.
- [ ] **Step 4: PASS** `bash tests/test_skill.sh`, `bash tests/test_nudge.sh`.
- [ ] **Step 5: Commit** `docs(skill): wrap rules read from scanner verdict lines`.

### Task 7: Release 0.18.0 — `cloud:ship-authority`

`cloud:` reason: the ship loop's mode question and publish step need the user present in this
session (checkable: AskUserQuestion answer; expires once answered).

- [ ] `rtc-ship.sh --bump-versions <worktree> 0.18.0 "<title>"`, write CHANGELOG body (sections,
  measured receipts, word count before/after, the `_unread_background_results` fix), rebuild
  `portable/` (`python3 scripts/build-portable.py`, then `--check`).
- [ ] Full suite via `rtc-ship.json` `test_cmd` → exit 0; `--self-test` 45+/45+.
- [ ] **Final milestone QC** (playbook) on the whole branch diff.
- [ ] Ship via `/ship-it` (mode asked), dogfood: run the INSTALLED scanner on this session and
  confirm MODE / STILL RUNNING / PEERS / verdict lines print real values.
- [ ] Close waypoint `audit-scan-py-unread` with the release evidence.

**Local-step distribution:** Tasks 1–5 are tagged `free:session` (self-contained code+test units
over a measured fixture spec; output checkable by the suite), QC passes are `free:dispatch`;
Tasks 6–7 stay on cloud for the stated, expiring reasons.
