# Waypoints — the follow-up store (SOFT DEPENDENCY)

**Read this file only when `command -v waypoints.py` succeeds.** If it does not, stop here and use
the memory route in the skill body instead: there is no store to reconcile, and every command below
would name a CLI the machine does not have. This file is the single home of the waypoints commands;
the skill body deliberately does not repeat them, because a skill body is loaded whole into context
on every machine whether or not waypoints is installed.

Never hand-edit `~/.claude/waypoints.json`: one JSON document, one bad escape loses every item.

## The commands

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

## Closing an item that the store holds

```sh
waypoints.py done <id> --evidence "commit <sha>, tests N/N"
waypoints.py done <id> --no-evidence "superseded by <id>"
```

The evidence is required by the store's own gate, and it is what keeps the archive readable as a
resolution record rather than a tidy-up. Never close a substantive item with `rm`: an archive entry
is consumed as a resolution, so closing without a verdict manufactures history that outlives the
session that made it.

## Recording a next-session suggestion

```sh
waypoints.py add "<the suggestion>" --detail "why it matters; the session that raised it"
```

Only after the user accepts the offer. An offered-but-declined suggestion is written to no store.