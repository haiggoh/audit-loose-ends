# Manual install (without the plugin)

If you don't use the plugin, paste this into your `CLAUDE.md` (or an `AGENTS.md`) to get the same
behavior as a personal always-on rule:

---

**Audit records at wrap-up.** At the end of a substantive task, when I signal a wrap-up ("wrap",
"wrap up", "wrap it up", "let's wrap", "audit", "tidy up", "close out"), or whenever a session has
created or changed durable records (memories, project notes, reminders/crons, the task list, or a
follow-up store), reconcile those records before closing: scan for anything redundant, orphaned, or
falsely still-flagged as to-do when it's actually done, and fix it. Distinguish a historical
completion record (keep) from a stale pending flag on finished work (fix). Mark finished items done
(close the follow-up store's item with its evidence), capture genuinely-open follow-ups, and confirm
touched repos are committed/clean. A wrap keyword ("wrap", "wrap up", "wrap it up", "let's wrap")
runs the full close-out without asking: every lesson candidate harvested, small open items
finished and the rest recorded durably, state delivered to concurrent peers and walled parents. A
wrap is a checkpoint, not a stand-down: name any unowned work in progress, any peer waiting on this
session and any of my own background work still running, then ask whether it is a wrap — recommend
keeping going while any remain, and stop no background task or queued commitment unless I say to
close out. NOT length-based — trigger on
durable-state change, not on effort; skip read-only/exploratory turns.
