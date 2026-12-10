# Wrap closing report Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (native; user asked this session to plan AND execute). Steps use checkbox (`- [ ]`) syntax.

**Goal:** The wrap ends with a fixed, concise three-answer closing report, and harvest-lessons reports as a compact table.

**Architecture:** Prose-only change to two skill bodies, pinned by the existing framework-free content test `tests/test_skill.sh`; the portable bundle is regenerated from source by `scripts/build-portable.py`.

**Tech Stack:** Markdown skills, bash content tests, rtc-ship release.

**Spec:** `docs/superpowers/specs/2026-12-10-wrap-closing-report.md` (R1–R8, I1–I4).

## Global Constraints

- Exact all-clear strings: `No loose ends remain open from this session.` / `All loose ends tied.`
- Keep every phrase the current test pins: `closing report`, `not asking`, `deliberately parked`, `receipts`.
- Skill body stays lean (house rule: rationale goes to `docs/skill-history.md`).
- Version bump only through rtc-ship `--bump-versions`; never sed the manifest.

## Review Focus

1. Another live session owns an open item → the report must not claim it (R2) — pinned by a `concurrent session` assertion.
2. A background task already exited but its output was never read → counts as running (I3) — pinned by `never read`.
3. Nothing open, but a natural next step exists → all-clear still allowed (I1) — pinned by the all-clear text naming the next-step line.
4. Agent prints the three questions as headings → forbidden (R5) — pinned by `never print the questions`.
5. Sendoff guesses the hour → must read the clock (R6) — pinned by `read the clock`.

## Routing

`free:dispatch` = Task 3 (out-of-family QC of the new prose against the spec). Tasks 1–2, 4 are `cloud:spec` — the deliverable IS the wording decision (<60 lines), so a free draft would need the same review it saves; expires if the change grows beyond the two sections.

### Task 1: RED — pin the new contract (`cloud:spec`)

**Files:** Modify `tests/test_skill.sh` (after the closing-report block, ~line 75).

- [ ] Add `has`/`grep -qi` checks on SKILL.md for: `No loose ends remain open from this session.`, `All loose ends tied.`, `concurrent session`, `still running`, `safe to close`, `natural continuation`, `never print the questions`, `Simplified Technical English`, `read the clock`, `never read`, `last block`; and on harvest-lessons SKILL.md: `| Candidate | Verdict | Where |`, `Simplified Technical English`.
- [ ] Run `bash tests/test_skill.sh` → expect FAIL on exactly the new checks.

### Task 2: GREEN — rewrite the two sections (`cloud:spec`)

**Files:** `skills/audit-loose-ends/SKILL.md` § "Closing report"; `skills/harvest-lessons/SKILL.md` § "6. Report".

- [ ] Replace the closing-report section: R1–R7 as three labelled blocks + all-clear form + style rules + a short markdown template.
- [ ] Replace harvest § 6 with the table format, one row per candidate, noise counted in one line.
- [ ] `bash tests/test_skill.sh` → PASS; `python3 scripts/build-portable.py` → regenerate; full suite (`rtc-ship.json` `test_cmd`) → all green.
- [ ] Commit by path.

### Task 3: Milestone QC (`free:dispatch`, out-of-family)

- [ ] Dispatch spec + both new sections + test diff via `free-agent-tool.py`, brief per `Playbook-milestone-qc-offload-test-proof.md`; ask: every R/I covered? any requirement only declared? wording robotic or wordy?
- [ ] Fix or rebut each finding with evidence. Mutation: delete the all-clear sentence → `test_skill.sh` RED.

### Task 4: Ship + dogfood (`cloud:spec` — release authority is this session's)

- [ ] CHANGELOG entry; `rtc-ship.sh <worktree> 0.13.20 "<title>" --bump-versions`; confirm tag visible.
- [ ] Dogfood: installed cache SKILL.md contains the new section; this session's own final wrap uses the new format.
