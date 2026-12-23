---
name: audit-loose-ends
description: Use to reconcile durable records at the end of a task or session so nothing is left stale — invoke when the user signals a tidy-up ("audit", "tidy up", "close out"), or whenever a session has created or changed durable records (memories, project notes, reminders/crons, the task list, or a follow-up store) and you're about to stop. Scans those surfaces for anything redundant, orphaned, or falsely still-flagged as to-do when it's actually done, and fixes it. A wrap keyword ("wrap", "wrap up", "wrap it up", "let's wrap") belongs to the wrap skill, which runs this procedure as a checkpoint — lessons harvested, state delivered, then it asks whether it is a wrap.
---

# audit — reconcile durable records so nothing goes stale

The recurring **end-of-task reconciliation**: after work happens its *records* drift — a finished
task still flagged "pending", a shipped plan still described as open. (Distinct from
**no-hidden-changes**, a one-time first-run rule audit.)

## When it applies

Trigger when **either**: the user signals a wrap-up ("wrap up", "audit", "tidy up", "close out"),
**or** this session created/changed durable records (memories, project notes, reminders, task list,
follow-up store) — especially work that completed something a record still flags as pending.
NOT length-based; tie-breaker: *"did this change persistent state or finish something a record
calls open?"*

## Two modes: keyword wrap vs explicit audit

The scanner's **MODE line** decides the mode — `MODE: keyword-wrap` (the last prompt is a standalone
wrap keyword or `/wrap`), `MODE: audit` (anything else), or `unknown` (the scan is of another
session; decide nothing from its prompts). A **keyword wrap** belongs to the **wrap** skill — load
it: this procedure with its wrap-only defaults, as a checkpoint that stops nothing unless the user
says to close out. Any other trigger keeps the conservative defaults: offer, propose, leave the
user as the messenger.
A "walled" session is one parked behind a budget or rate wall, still holding unfinished state. A
declined item is still written nowhere — default means act unasked, never against a stated no.

## Step 0: scan the transcript, don't resume the session

```sh
"$CLAUDE_PLUGIN_ROOT/scripts/audit-scan.py"                        # THIS session (self-identifying)
"$CLAUDE_PLUGIN_ROOT/scripts/audit-scan.py" --exclude "$CUR" --last 3
"$CLAUDE_PLUGIN_ROOT/scripts/audit-scan.py" --all-projects --since 2026-09-01
```

It reads the raw JSONL from outside and prints a few KB: durable records by surface, follow-up-store
commands, commits/tags/releases, automation actually *changed*, and GAPS. **It tells you WHERE, never WHETHER** — it reports which files changed, never whether
the change is correct. It is not a substitute for the surface checks: Steps 1–8 are still the looking.

Read `DURABLE RECORDS MODIFIED` (backed by a change record) with more confidence than
`DURABLE RECORDS WRITTEN BY A SHELL COMMAND` (a `>`/heredoc/`sed -i`/`tee` that may have failed —
confirm before acting).

**Lesson candidates.** The scanner prints a `lessons: N candidates (…)` summary line; if N>0, offer
harvest-lessons once (~N×1.5K budgeted) — on a keyword wrap run it instead of offering. UNKNOWN in a class is not a zero; `--self-test` must fire
all seven classes (0.16.3 added `durable-write`: writes to lesson-shaped durable surfaces —
memory/observation-log files, playbook Pitfalls edits, follow-up-store commands).

**Heredoc bodies.** A write CALL inside an interpreter heredoc is listed, tagged *(inside a heredoc
body)*; a path merely NAMED there is not. Still blind: a script written to a file and run later, a
runtime-computed target, non-Python bodies — cross-check with `ls -lt` over the records dir, bounded
by the printed session span.

Run the scan on an ordinary wrap too: after a compaction your record of the early session is gone,
the transcript's is not. Audit a big session from a FRESH session reading only the digest — on
disagreement it is right about *what happened*, you about *what it meant*.

When the digest raises a question, quote just the thread:

```sh
"$CLAUDE_PLUGIN_ROOT/scripts/audit-scan.py" --quote 'done --evidence' --budget 3000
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
   Review each OPEN entry — action it or resolve it (per-file layout: edit only that file's
   frontmatter `status`/`resolved`/`resolution`; legacy `log.md`: mark ACTIONED/DECLINED with the
   date; a `shard` line = two logs observe the same skills — report it). Entries are PROPOSALS,
   never authoritative state: promoting one into a durable rule is approval-gated.
6. **Follow-up store** (SOFT DEPENDENCY): Step 0's digest prints a `follow-up store:` line. When it
   names a store, it also names the file that documents that store's commands — read it and follow
   it. When it prints `none`, skip silently: there is no store to reconcile, and the memory route in
   the Closing report covers anything new. **Never name a store in this body.** A skill body is
   loaded whole into context on every machine, so naming the CLI here leaks it to machines that do
   not have it — which is why the scanner, not the prose, decides.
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
   survives a glance): test auth by STATUS (`curl -o /dev/null -w '%{http_code}'`), never by content. A key found only in a LOCAL transcript was not leaked: say so once, then drop it; rotate only on PUBLIC exposure (a repo, a website, a shared doc). Committed fixtures hold key TEMPLATES, never literals; filter by NAME before emitting any value.
8. **Local record repos** (`$RECORD_REPOS`, default `~/.claude/plans/`) — SOFT DEPENDENCY: probe
   `command -v git` first; absent → skip silently. If a git repo, at wrap-up run
   `redact-secret.py --scan-only` on the changed files FIRST, then commit by path (NUL-delimited);
   never add a remote, never push; skip files modified in the last ~2 minutes and name them
   (another session may be writing). If NOT a repo, on FIRST invocation ask via
   **AskUserQuestion**: (1) set up now — `git init`, commit by path, no remote (recommended);
   (2) snooze; (3) never ask again (durable). The choice must be VISIBLE, not hidden state
   (`~/.claude/.audit-loose-ends/record-repos.json`, schema in `docs/skill-history.md`). A declined
   step prints nothing and never nags.

While reconciling, sweep memories/notes for pending markers (⏳, REMAINING, TODO) not yet tracked in
the follow-up store and add them — here, never in a startup hook. A session that shipped an incident
report must also have shipped its cheapest enforcement artifact (a guard, a validation, a test) or an
explicit follow-up naming the enforcement work — "report committed" never counts as "problem
addressed" (memory: report-is-not-a-fix).

## Finishing an item

Mark it done **in whichever surface holds it** — flip the memory's flag, tick the note, and close
the store's item with its evidence (see the reference file Step 0 named, when a store is installed).
Never leave the same completion recorded as open in one place and done in another.

## Closing report — serve the loose ends

The **last block** of every wrap, after any harvest-lessons report — serving the loose ends,
not asking for them. Answer four questions under bold labels; **never print the questions**; drop
an empty block.

1. **Open** — what this session left open that no known **concurrent session** already handles,
   including anything already discussed, planned or deferred in this session and still open, and
   anything deliberately parked. You need not scan every session, but leave an item out only when you
   know which session owns it (a takeover lineage knows its driver; cross-session messages) — then
   name that session: "handled by <session>", one line. Unsure → keep it in Open.
   Per item: what · home (follow-up store / memory / ledger line) · next action. At a keyword wrap
   the next action is NOW: an item this session can close within its existing authorization
   (small, in scope, not parked or deferred by the user, no new push/release/spend) —
   finish it now and report it done; for the rest,
   record the item in its home durably (the store Step 0 named, a memory, the owning session) and
   say where.
2. **Deliver** — before closing, deliver to concurrent peers and walled parents what their work
   depends on, and corrections to what they believe that is no longer true. The scanner's **PEERS**
   line names the live peers (related sessions only; the rest are a count) and the handoff records
   it found. Walled parents are found in the handoff or lineage record that launched this session or
   that it launched, since a walled session is not live. Send now through the channel that reaches
   them — cross-session message, their inbox, the handoff note; the user is never the message bus.
   Refresh or retract earlier messages whose facts moved. Waiting on something a peer still runs?
   Say so — or stop depending on it.
3. **Still running** — read the scanner's **STILL RUNNING** and **UNREAD BACKGROUND RESULTS** lines:
   background tasks without a completion notice, and finished results never read — read those first.
   The scanner cannot see watchers, servers or subagents this session started — check those yourself —
   nor background work a walled parent started, or work a peer runs, that this session's work waits
   on. Verdict each: **worth waiting** (why, ~how long) or **safe to close** (how) — stopping it
   is the user's call, never a side effect of the audit.
4. **Next session** — only NEW suggestions, a natural continuation of this work;
   never generic backlog. A step already agreed or deferred belongs in Open, never here.
   **Record each one** at a keyword wrap — an item in the store Step 0 named, otherwise a `project`
   memory in that project's memory directory (`~/.claude/projects/<project>/memory/`) carrying the
   suggestion and the session that raised it — and say where each landed. On other triggers, offer
   to record instead: **Nothing is saved until the user accepts** — a declined suggestion is
   written to no store. Closing one later needs `--evidence` or a stated verdict, never
   a bare `rm` (memory: report-is-not-a-fix).

**Session verdict** — after the blocks, read the scanner's **SESSION VERDICT (prefill)** line: it
prefills **keep going** from background state (running or unread work) or **it's a wrap?** when it
sees neither; confirm or override. It is a recommendation the user decides on, never an order to
stand down. **It's a wrap** still requires every open item handled elsewhere or recorded, knowledge
saved or delivered, no peer waiting on this session, nothing worth waiting on; **keep going** states
its why (a peer waits on it, it drives a lineage, holds a watcher or queue slot, owns unrecorded WIP).

**All-clear** only when the work is finished, blocks 1–3 are empty and the verdict is **it's a wrap**:
one line of receipts (tests, repos clean, store reconciled, secrets clean), an optional next-session line (new suggestions only), the verdict line,
then exactly `No loose ends remain open from this session.` or `All loose ends tied.` and a friendly sendoff. On **keep going**, end with
the verdict and its reason instead. For the time of day, read the clock — never guess.

**Style, whole wrap:** concise and precise. Borrow from Simplified Technical English — short active
sentences, plain words — but sound human. Markdown labels, bullets, tables; no prose paragraphs; each
fact once. Record anything the user adds here.

## Branding (✍️)

Lead the first substantive reply after `/audit-loose-ends` (or `/harvest-lessons`) with
"✍️ audit-loose-ends:" so the user can see which plugin just became active. A wrap leads with the
wrap skill's 🎬 instead — never ⚡️, which resume-interrupted owns.

Incident history and measured anecdotes live in `docs/skill-history.md` — the skill body stays
lean; read that file when a rule's rationale matters.
