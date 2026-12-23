---
name: wrap
description: "Use when the user says a standalone \"wrap\", \"wrap up\", \"wrap it up\" or \"let's wrap\", or runs /wrap — a checkpoint that asks whether it is a wrap, never a stand-down order. Runs the full audit-loose-ends reconciliation and harvest-lessons on every candidate, records open items, delivers state to peers, then names unowned work in progress, peers waiting on this session and its own running background work, and recommends keeping going while any remain. Stops no background task and abandons no work or queued commitment unless the user explicitly says to close out the session."
---

# 🎬 wrap — is it a wrap?

On a film set, "It's a wrap" is called once the last shot of the day is in, so the crew can start
tidying the set. Here it is a **question first**: tidy the records now, then ask — is it a wrap
already, or does the session still have to reach its natural end?

## A wrap is a checkpoint, not a stand-down

The user often wraps mid-session only to tidy up. Do the whole tidy-up, then keep going. Unless the
user says in words to close out the session ("wrap and close", "we're done, end it", "shut it
down"), a wrap:

- stops **no** background task, watcher, monitor, server or subagent;
- abandons **no** in-progress task and gives up **no** queued commitment (a release-queue slot, a
  baton, an armed watcher, a promised delivery) — when your turn comes, deliver;
- hands off nothing this session still owns.

A peer waiting on this session's work is the strongest reason to keep going.

## Procedure

1. Lead the reply with `🎬 It's a wrap?` — then check.
2. Run the **audit-loose-ends** procedure in full (load that skill): Step 0 scan — its MODE line
   reads `keyword-wrap` — Steps 1–8, and Finishing an item.
3. Run **harvest-lessons** on every candidate — always, without offering: no category question,
   nothing dropped to a cap, cost stated. A zero still gets `--self-test`. Only a stated "no
   harvest" (or `AUDIT_HARVEST=0`) skips it.
4. Write audit-loose-ends' **Closing report** with the keyword-wrap defaults: finish now what this
   session can within its existing authorization, record the rest durably in its home, deliver
   to peers and walled parents now, record each next-session suggestion.
5. **Always name these three**, each with `none` when empty, so the user can decide:
   - **Unowned work in progress** — WIP no other session owns.
   - **Peers waiting on this session** — who, and for what (PEERS line, handoff records,
     messages, a queue slot this session holds).
   - **Own background work being waited on** — STILL RUNNING and UNREAD BACKGROUND RESULTS, plus
     the watchers, servers and subagents the scanner cannot see.
6. **Verdict — a question, never an order:**
   - Any of the three non-empty → recommend **keep going**: what is left, what ties it off, the
     rough wait. Stay resident and stop nothing. Ask whether the user wants to close out anyway.
   - All three `none` and the close conditions hold → say `🎬 It's a wrap.` literally, then the
     All-clear lines.
7. **Explicit close-out** (the user said so, or answered yes): first record or hand off every item
   in the three lists, then stop what must stop, and name each thing you stopped.

## Branding (🎬)

The film slate is the wrap's mark — never ⚡️, which resume-interrupted owns. Lead with
`🎬 It's a wrap?`; a close verdict says `🎬 It's a wrap.` The plugin's other surfaces keep ✍️.
