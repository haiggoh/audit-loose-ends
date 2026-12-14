---
name: audit-loose-ends
description: Use to reconcile durable records at the end of a task or session so nothing is left stale — invoke when the user signals a wrap-up ("wrap up", "audit", "tidy up", "close out"), or whenever a session has created or changed durable records (memories, project notes, reminders/crons, the task list, or the waypoints store) and you're about to stop. Scans those surfaces for anything redundant, orphaned, or falsely still-flagged as to-do when it's actually done, and fixes it.
---

# audit — reconcile durable records so nothing goes stale

The recurring **end-of-task reconciliation** that keeps records honest: after work happens, its
*records* drift — a finished task still flagged "pending", a note describing a shipped plan, a
follow-up nobody tracked. (Distinct from **no-hidden-changes**, a one-time first-run rule audit.)

## When it applies

Trigger when **either**: the user signals a wrap-up ("wrap up", "audit", "tidy up", "close out"),
**or** this session created/changed durable records (memories, project notes, reminders, task list,
waypoints store) — especially work that completed something a record still flags as pending.
NOT length-based; tie-breaker: *"did this change persistent state or finish something a record
calls open?"*

## Step 0: scan the transcript, don't resume the session

```sh
"$CLAUDE_PLUGIN_ROOT/scripts/audit-scan.py"                        # THIS session (self-identifying)
"$CLAUDE_PLUGIN_ROOT/scripts/audit-scan.py" --exclude "$CUR" --last 3
"$CLAUDE_PLUGIN_ROOT/scripts/audit-scan.py" --all-projects --since 2026-09-01
```

It reads the raw JSONL from outside and prints a few KB: durable records by surface, waypoints
commands, commits/tags/releases, automation actually *changed*, and GAPS. **It tells you WHERE, never WHETHER** — it reports which files changed, never whether
the change is correct. It is not a substitute for the surface checks: Steps 1–8 are still the looking.

Read `DURABLE RECORDS MODIFIED` (backed by a change record) with more confidence than
`DURABLE RECORDS WRITTEN BY A SHELL COMMAND` (inferred from a `>`/heredoc/`sed -i`/`tee` command
that may have failed or only named the path — confirm before acting).

**Lesson candidates.** The scanner prints a `lessons: N candidates (…)` summary line; if N>0, offer
harvest-lessons once (~N×1.5K budgeted). UNKNOWN in a class is not a zero; `--self-test` must fire
all seven classes (0.16.3 added `durable-write`: writes to lesson-shaped durable surfaces —
memory/observation-log files, playbook Pitfalls edits, `waypoints.py` store commands).

**Heredoc bodies.** A write CALL inside an interpreter heredoc is listed, tagged *(inside a heredoc
body)*; a path merely NAMED there is not. Still blind: a script written to a file and run later, a
runtime-computed target, non-Python bodies — cross-check with `ls -lt` over the records dir, bounded
by the printed session span.

Run the scan on an ordinary wrap too: after a compaction your record of the early session is gone,
the transcript's is not. Audit a big session from a FRESH session reading only the digest. On a
disagreement the digest is right about *what happened*, you about *what it meant*.

When the digest raises a question, quote just the thread:

```sh
"$CLAUDE_PLUGIN_ROOT/scripts/audit-scan.py" --quote 'waypoints.*done' --budget 3000
```

For *reasoning*, not *changes*, use `cc-transcript`.

## The procedure

1. **Memory** (`~/.claude/.../memory/`): every file indexed (no orphans)? Any entry describing
   finished work as pending/⏳/REMAINING/TODO? **Distinguish a historical completion record (keep)
   from a stale pending flag on finished work (fix).** Run the index auditor before and after edits:
   ```sh
   "$CLAUDE_PLUGIN_ROOT/scripts/memory-index-audit.py" --stale-desc [--reviewed "$CLAUDE_PLUGIN_ROOT/scripts/memory-index-reviewed.txt"]
   ```
   (read-only; exits 1 on orphans/broken links; flags in `--help`.)
2. **Project notes** (e.g. `PROJECT-NOTES.md`): do "remaining"/"next" lists still list done work?
3. **Reminders / scheduled tasks**: still needed, or fired-and-forgotten?
4. **Task list**: anything stuck pending/in-progress that's actually done?
5. **Skill observations** (SOFT DEPENDENCY — probe, never assume the path; prints `none` when there
   is no log, then skip silently):
   ```sh
   "$CLAUDE_PLUGIN_ROOT/scripts/observation-log.py" --open
   ```
   Review each OPEN entry — action it or resolve it. In the per-file layout edit only that one
   file's frontmatter (`status`, `resolved`, `resolution`); in a legacy `log.md` mark it
   ACTIONED/DECLINED with the date. A `shard` line means two logs observe the same skills — report
   it. Entries are PROPOSALS, never authoritative state: promoting one into a durable rule is
   approval-gated.
6. **Waypoints store** (SOFT DEPENDENCY — `command -v waypoints.py` first; absent → skip silently.
   Never hand-edit `~/.claude/waypoints.json`: one JSON document, one bad escape loses every item):
   ```sh
   waypoints.py done <id> --evidence "…"   # finished items
   waypoints.py add "…" [--surface-on YYYY-MM-DD]   # genuine follow-ups, optionally deferred
   waypoints.py resolve                    # release waiting items whose targets landed
   waypoints.py list --waiting             # what is still parked, and on what
   waypoints.py prune                      # move done items to the archive
   waypoints.py archive list               # the paper trail (`reopen <id>` restores one)
   ```
   Ordering: **`done` → `resolve` → `prune`**. Run `resolve` every pass; a release may date from an
   earlier session. A falsely-parked `waiting` item is the same defect pointed the other way: it hides
   work that is ready. `resolve` keys only on the target's done flag;
   the milestone is descriptive, not evaluated by the CLI — read each `list --waiting` milestone
   yourself and release a landed one with `waypoints.py triage <id> --clear`, saying why. Never
   leave a dangling target: repoint with `triage <id> --waiting-on "<real-id> @ …"`. An
   unrecognised-command error from `resolve` means
   waypoints is too old for the waiting tier — skip to prune. Released items return untriaged:
   `waypoints.py triage <id> --tier …`.
   Residual-scope check: if an item's remainder is a subset of a sibling's full scope, close it with
   its outcome and transfer priority. `scripts/waypoint-reconcile.py` does this deterministically
   when waypoints is installed.
7. **Repos touched this session**: committed and clean? Run the shipped secret scanner (never a
   hand-rolled grep) on the files you touched:
   ```sh
   "$CLAUDE_PLUGIN_ROOT/scripts/verify-state.py" --from-scan
   "$CLAUDE_PLUGIN_ROOT/scripts/verify-paths.sh" --null
   "$CLAUDE_PLUGIN_ROOT/scripts/redact-secret.py" --scan-only --require --fail-on-hit FILE... && git add -- <paths> && git commit
   ```
   `--explain-filtered` shows near-misses; `--self-test` proves no false negatives;
   `password=`/`token=` hits are report-only without `--include-assignments`. A printed response
   body can leak a credential too (a ttyd `/token` route returns base64 user:pass — base64
   survives a glance) — test auth by STATUS (`curl -o /dev/null -w '%{http_code}'`), never by content. A key found only in a LOCAL transcript (or the inference gateway the session already
   talks to) was not leaked: say so once, then drop it; rotate only on PUBLIC exposure (a repo, a website,
   a shared doc). Committed fixtures hold key TEMPLATES, never literals. Never print a secret then scrub
   it — filter by NAME before emitting any value.
8. **Local record repos** (`$RECORD_REPOS`, default `~/.claude/plans/`) — SOFT DEPENDENCY: probe
   `command -v git` first; absent → skip silently. If a git repo, at wrap-up run
   `redact-secret.py --scan-only` on the changed files FIRST, then commit by path (NUL-delimited),
   never add a remote, never push; skip files modified in the
   last ~2 minutes and name them (another session may be writing). If the dir
   is NOT a repo, on FIRST invocation explain the benefit in 2–3 lines and ask via
   **AskUserQuestion**: (1) set up now — `git init`, commit by path, no remote (recommended);
   (2) snooze; (3) never ask again (durable).
   The choice must be VISIBLE, not hidden state: store it in a documented file
   (`~/.claude/.audit-loose-ends/record-repos.json`, schema in `docs/skill-history.md`). A declined
   step prints nothing and never nags.

While reconciling, sweep memories/notes for pending markers (⏳, REMAINING, TODO) not yet tracked as
waypoints and add them — here in the audit pass, never in a startup hook. When a session shipped an
incident report or postmortem, check it shipped at least its cheapest enforcement artifact (a guard, a
validation, a test) or an explicit waypoint naming the enforcement work — "report committed" never
counts as "problem addressed" (memory: report-is-not-a-fix).

## Finishing an item

Mark it done **in whichever surface holds it** — flip the memory's flag, tick the note, and
`waypoints.py done <id> --evidence "commit <sha>, tests N/N"` (or `--no-evidence "superseded by <id>"`).
Never leave the same completion recorded as open in one place and done in another.

## Closing report — serve the loose ends

The **last block** of every wrap, after any harvest-lessons report — serving the loose ends,
not asking for them. Answer three questions under bold labels; **never print the questions**; drop
an empty block.

1. **Open** — what this session left open that no known **concurrent session** already handles,
   including anything already discussed, planned or deferred in this session and still open, and
   anything deliberately parked. You need not scan every session, but leave an item out only when you
   know which session owns it (a takeover lineage knows its driver; `~/.claude/sessions/*.json`;
   cross-session messages) — then name that session: "handled by <session>", one line. Unsure → keep it in Open.
   Per item: what · home (waypoint / memory / ledger line) · next action.
2. **Still running** — background tasks, watchers, servers or subagents this session started, plus
   any result you never read (read it first). Verdict each: **worth waiting** (why, ~how long) or
   **safe to close** (how).
3. **Next session** — only NEW suggestions, a natural continuation of this work;
   never generic backlog. A step already agreed or deferred belongs in Open, never here.

**All-clear** only when the work is finished and blocks 1–2 are empty: one line of receipts (tests,
repos clean, store reconciled, secrets clean), an optional next-session line (new suggestions only),
then exactly `No loose ends remain open from this session.` or `All loose ends tied.` and a friendly
sendoff. For the time of day, read the clock — never guess.

**Style, whole wrap:** concise and precise. Borrow from Simplified Technical English — short active
sentences, plain words — but sound human. Markdown labels, bullets, tables; no prose paragraphs; each
fact once. Record anything the user adds here.

## Branding (✍️)

Lead the first substantive reply after `/audit-loose-ends` (or `/harvest-lessons`) with
"✍️ audit-loose-ends:" so the user can see which plugin just became active.

Incident history and measured anecdotes live in `docs/skill-history.md` — the skill body stays
lean; read that file when a rule's rationale matters.
