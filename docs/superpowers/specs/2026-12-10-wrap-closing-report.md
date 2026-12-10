# Spec: the wrap's closing report (audit-loose-ends 0.13.20)

Status: approved by the user 2026-12-10 (session start, 01:17 CET). Owner: `skills/audit-loose-ends/SKILL.md`
§ "Closing report"; the style rule also binds `skills/harvest-lessons/SKILL.md` § "Report".

## The user's words (verbatim, 2026-12-10)

> audit-loose-ends is still not clear enough on presenting the loose ends, so I'd like to amend the
> skill's prose to present these questions answered at the very end of a wrap:
>
> 1. Anything left open from this session that no other known concurrent session is already handling?
> 2. Anything still running in the background of this session (and it it worth to wait for it to
>    finish or can it be safely closed)?
> 3. Suggested followup steps for a new session (if any. Has to be a natural continuation or
>    extension of the work from this session).
>
> Only if the work is truly finished and there are no loose ends should the answer be: „No loose ends
> remain open from this session." Or alternatively „All loose ends tied" - followed by a friendly
> sendoff (can optionally be based in reference to wall clock time of day).
>
> […] these questions should not be repeated back to the user verbatim, they can be rephrased or left
> out since the answer matters more than the question to the user.
>
> Overall standing rule for the wrap: it has to stay concise and precise. You can take inspiration from
> Simplified Technical English (STE) if appropriate, but make sure to not come off as too robotic in
> doing so. […] currently the audit-loose-ends output sometimes writes whole prose paragraphs that
> don't look well-structured and especially the harvest-lesson report is sometimes a bit too wordy as
> well. You are encouraged to make use of markdown formatting to structure the wrap clearly and neatly
> arranged.

## Requirements

| # | Requirement | Source |
|---|-------------|--------|
| R1 | The closing report is the LAST block of the wrap (after any harvest-lessons report). | "at the very end of a wrap" |
| R2 | It answers Q1: open items from this session that no known concurrent session already handles. Check for concurrent sessions before listing; never list another live session's work as ours. | Q1 |
| R3 | It answers Q2: what this session still has running in the background, each with a verdict — worth waiting for (why, ~how long) or safe to close (how). | Q2 |
| R4 | It answers Q3: follow-up steps for a NEW session, only those that naturally continue or extend this session's work — never generic backlog. Omitted when none. | Q3 |
| R5 | The questions are context for the agent, not output: never print them verbatim; use short labels or drop an empty block. | "should not be repeated back" |
| R6 | All-clear ONLY when the work is truly finished and Q1 + Q2 are empty: then exactly "No loose ends remain open from this session." or "All loose ends tied." followed by a friendly sendoff, optionally referencing the local time of day (read the clock, never guess). | all-clear paragraph |
| R7 | Standing style rule for the whole wrap: concise and precise; STE-inspired (short sentences, one idea each, active voice, plain words) but not robotic; markdown structure (labels, bullets, tables) instead of prose paragraphs. | style paragraph |
| R8 | The harvest-lessons report follows R7 and gets less wordy. | "harvest-lesson report … too wordy" |

## Interpretations (flag to the user; correct here if wrong)

- **I1 (R4 vs R6):** a natural next step does not make finished work unfinished. So the all-clear may
  carry one "next session" line before the sendoff. Q1/Q2 items always block the all-clear.
- **I2 (R2):** "known concurrent session" = a session the agent can actually see: the harness's
  live-session registry, cross-session messages, or the user having said so. An item another session
  owns is either omitted or named in one line with the owner — never silently dropped when unsure.
- **I3 (R3):** "running" includes a finished background task whose result this session never read
  (task-observer obs 0214): its verdict is "read it first".
- **I4 (R6):** the existing receipts rule stays — an all-clear names its receipts in one line.

## User review of I1–I4 (2026-12-10, 01:36 CET — all four confirmed, two refined; verbatim)

> on 1: yes it can, but it's optional. if it's a natural next step, but not a deferred planned step
> that's previously been discussed or mentioned, that difference must be clear and obvious. on 2:
> scanning all concurrent sessions isn't mandatory, but for example free-agent takeovers have
> knowledge about their lineage and can switch the driver back and forth so in that case they should
> know who owns the remaining work if a concurrent session is assumed to handle it they should know
> and be able to tell the user.

Resulting requirements (0.13.21):

- **R9 (from I1):** "Next session" holds only NEW suggestions that naturally continue the work. A step
  already discussed, planned or deferred is an **Open** item (it blocks the all-clear), never a
  next-session suggestion. The output makes the difference obvious.
- **R10 (from I2):** scanning every concurrent session is optional. But an item may be left out as
  "handled elsewhere" only when the agent knows WHICH session owns it (a takeover lineage knows its
  current driver) and names that session to the user. Not known → list it as Open.
- **R11 (user, same review):** trim the skill body back inside the 1500-word budget now, as a deletion
  review: every removed passage mapped to its new home, independent different-family review before
  shipping.
