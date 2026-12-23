---
name: harvest-lessons
description: Opt-in sub-skill that consumes audit-scan.py --lessons output and promotes validated lessons to the correct layer (CLAUDE.md, memory, or a rule-governing plugin). Budgeted to prevent cost overruns.
---

# harvest-lessons — promote lesson candidates to durable rules

**Opt-in, budgeted sub-skill.** Runs when the user explicitly invokes it, answers "yes" to the main `audit-loose-ends` skill's one-line offer: "N lesson candidates found — run harvest-lessons? (~N×1.5K budgeted)" — or automatically on every **keyword wrap** ("wrap", "wrap up", "wrap it up", "let's wrap", `/wrap`), as a step of the `wrap` skill, under the same stated budget.

**Trigger:** User says "run harvest-lessons" / "harvest lessons" / "yes" to the offer, or invokes directly. A keyword wrap runs it by default — no yes needed.

## Procedure

### 1. Run the scanner for lesson candidates

```sh
"$CLAUDE_PLUGIN_ROOT/scripts/audit-scan.py" --lessons [--project ...] [--last N] [--all-projects]
```

This emits a `LESSON CANDIDATES` section and a summary line:
```
lessons: N candidates (c corrections, r retries, d decisions, s self-corrections, e schema-errors)
```

**A zero is a claim the scanner must be able to fail first** (obs 0050). The classifier's zero
is bounded by its vocabulary — before reading "0 candidates" as "no lessons happened", run
`"$CLAUDE_PLUGIN_ROOT/scripts/audit-scan.py" --self-test`: it pushes a planted-positive corpus
through the same predicates and exits non-zero if any class can no longer fire. A scanner
that cannot fire certifies nothing. Since 0.13.6 (obs 0083) the corpus covers all reported
classes — text lines plus the record scenarios in `tests/fixtures/lessons-scenarios/`, run
through the same extractor, including a mid-turn `queue-operation` example — and `--self-test`
fails unless every one of them fires. Since 0.13.13 there were six reported classes
(guard-block added, plus a golden recall scenario); since 0.16.3 there are **seven**:
`durable-write` covers writes to lesson-shaped durable surfaces (memory/observation-log
`*.md`, playbook Pitfalls edits, store-mutating follow-up-store commands) which previously
surfaced only as a RECALL GAP line. The corpus covers all seven. In `--lessons` output, a
zero in a class the corpus cannot fire prints UNKNOWN, not 0.

### 2. For each candidate, fetch context with --quote (budgeted)

The total cost is capped by `candidates × budget`, not by session length.

```sh
"$CLAUDE_PLUGIN_ROOT/scripts/audit-scan.py" --quote '<anchor from candidate>' --budget 1500
```

**State the cap before starting.** If there are more than ~15 candidates, ask which categories to take (corrections, retries, decisions, self-corrections, schema-errors). On a keyword wrap, never stop to ask which categories and never drop candidates to fit a total: a long session can hold many real lessons. Spend on precision instead — the scanner already marks the re-detections: a candidate suffixed `[seen by harvest @L…]` was listed by an earlier harvest this session (the current wrap's own run never marks). Dismiss marked candidates, and any other plain noise (a guard that fired correctly and was obeyed), from the candidate line alone, and fetch `--quote` context only for the rest.

### 3. For each candidate, decide its disposition

| Disposition | Action |
|-------------|--------|
| **General rule** | Promote to the layer that owns it: CLAUDE.md (always-on), memory (situational), or a rule-governing plugin (testable, free of always-on bytes). See "Where rules live" memory. |
| **Instance of existing rule** | Update that rule's body ONLY if the instance adds something not already covered. **Verify every "already covered" claim against the cited text** — both CLAUDE.md and memory. |
| **Already recorded** (`durable-write` candidates) | The write IS the record — the session already wrote it. Its excerpt carries the written text: confirm it states a lesson, then verdict **recorded**, no new write. Promote further only if a more general layer is still missing (CLAUDE.md / hook), never by copying the same text again. |
| **Noise / not actionable** | Skip. No record kept. |

**Promote the GENERAL principle wherever one applies** (standing instruction 2026-09-24). An observation often arrives as one domain's case of a rule that holds everywhere — closing it as "covered" because the instance is recorded leaves the general rule unwritten.

**Match the rule's strength to its reader** — decide it together with the layer, not after. A rule aimed at a zero-context reader (a fresh session, a successor with none of this conversation) earns a blunt, unconditional form ("never do X"): nuance is exactly what such a reader cannot be trusted to re-derive. The same lesson for a reader who understands the mechanism can be scoped ("don't X unless Y, because Z") without loss. A blunt rule placed in a scoped context breeds exceptions; a scoped rule placed where zero-context readers land is silently over-trusted.

**Before inventing a layer, run the ladder** (CLAUDE.md "Where rules live" owns it): hook (mechanically checkable ⇒ a barrier beats prose and costs no context until it fires) → one terse CLAUDE.md line → the body of the EXISTING skill that owns the task → a new lean skill (`disable-model-invocation: true` when only the user triggers it) → a playbook (detailed workflows, worked examples, incident history). Promotion retires the source: a playbook promoted into a skill gets a dated "historical — canonical is X" header the same day, and later edits go to the canonical layer only.

### 4. Skill-improvement lessons → task-observer log (soft dependency)

Locate the log — never assume a path (it is user-scope in task-observer 3.x, per-project before):

```sh
"$CLAUDE_PLUGIN_ROOT/scripts/observation-log.py"   # "per-file\t<dir>", "legacy\t<log.md>", or "none"
```

- `per-file`: create ONE new observation file the way task-observer itself does — its
  `scripts/new-observation.sh <slug>` where it exists (it derives the id), with `status: open`.
  Before creating, check the open titles (`--open`) and extend a matching entry instead.
- `legacy`: append an OPEN `### Observation N:` entry to that `log.md`.
- `none`: no task-observer log — write to memory (or CLAUDE.md if always-on).

### 5. Check memory headroom before writing

The `MEMORY.md` index is silently truncated past 25,000 bytes (the harness shows that as "24.4KB", which is KiB). Run:

```sh
"$CLAUDE_PLUGIN_ROOT/scripts/memory-index-audit.py"   # resolves the memory dir from this session's transcript (CLAUDE_CODE_SESSION_ID), not cwd
```

If over limit or no headroom, report and do not write.

### 6. Report

One table, one row per candidate that led to an action; no other prose than one noise-count line
under it. Verdict is **promoted**, **reinforced**, **recorded** or **skipped**; Where is the file or rule touched
(or the skip reason in a few words). Same style rule as
the audit-loose-ends closing report: Simplified Technical English cues, short and plain, not robotic.

| Candidate | Verdict | Where |
|-----------|---------|-------|
| Retried a Write after a schema error | reinforced | memory `capture-corrected-approaches` |

*Skipped as noise: 4.*

---

## Branding (✍️)

When you begin working under this skill, lead your first substantive reply after `/harvest-lessons` with "✍️ audit-loose-ends:" so the user can see which plugin just became active.

## Flags

- `--budget N` — max tokens to spend (default 3000 ≈ 2 candidates at 1.5K each)
- `--dry-run` — show what would be done without writing
- `--categories CORRECTIONS,RETRIES,...` — limit to specific types

---

## Integration with audit-loose-ends

The main skill (Step 0) runs `audit-scan.py --lessons` and, if N>0, prints one line:
```
N lesson candidates found (c corrections, r retries, d decisions, s self-corrections) — run harvest-lessons? (~N×1.5K budgeted)
```

On any trigger other than a keyword wrap, the main skill never runs harvest-lessons automatically — it only offers. A keyword wrap (the `wrap` skill) always runs it in full, budget stated.