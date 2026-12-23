#!/usr/bin/env python3
"""Framework-free tests for scripts/audit-scan.py.

Run: python3 tests/test_audit_scan.py     (no pytest, matching the rest of this repo)

Every detector here is tested against a PLANTED POSITIVE as well as the negative it is meant to
reject. That is not symmetry for its own sake: while building this scanner, three separate detectors
"passed" by finding nothing at all — a heredoc-stripping fix silently removed the real `launchctl`
calls along with the false ones, and the digest looked cleaner for it. A detector that cannot be
shown to fire is indistinguishable from one that is broken.
"""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "audit-scan.py")

spec = importlib.util.spec_from_file_location("audit_scan", SCRIPT)
assert spec is not None and spec.loader is not None
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)

_fail = 0


def check(ok, label, detail=""):
    global _fail
    if ok:
        print(f"  ok: {label}")
    else:
        print(f"  FAIL: {label}" + (f"\n        {detail}" if detail else ""))
        _fail += 1


def eq(got, want, label):
    check(got == want, label, f"got {got!r}, want {want!r}")


# --------------------------------------------------------------------------- fixtures


def rec_bash(cmd):
    return {"type": "assistant", "timestamp": "2026-09-07T10:00:00Z", "sessionId": "test-sess",
            "cwd": "/Users/x/repo", "gitBranch": "main", "version": "2.1.220",
            "message": {"stop_reason": "tool_use", "content": [
                {"type": "tool_use", "name": "Bash", "input": {"command": cmd}}]}}


def rec_write(path):
    return {"type": "assistant", "timestamp": "2026-09-07T10:00:01Z", "sessionId": "test-sess",
            "message": {"content": [
                {"type": "tool_use", "name": "Write", "input": {"file_path": path}}]}}


def rec_read(path):
    return {"type": "assistant", "timestamp": "2026-09-07T10:00:01Z", "sessionId": "test-sess",
            "message": {"content": [
                {"type": "tool_use", "name": "Read", "input": {"file_path": path}}]}}


def rec_delta(parent, tracking):
    return {"type": "file-history-delta", "trackingPath": tracking,
            "timestamp": "2026-09-07T10:00:02Z",
            "backup": {"realParentDir": parent, "version": 1}}


def scan_records(records):
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as fh:
        for r in records:
            # A str is written VERBATIM so a test can plant a genuinely malformed line. Passing it
            # through json.dumps would encode it as a valid JSON string, which is how an earlier
            # version of this helper made every "invalid" fixture line perfectly valid -- the
            # unparseable-line tests were asserting nothing at all.
            fh.write((r if isinstance(r, str) else json.dumps(r)) + "\n")
        path = fh.name
    try:
        return A.Scan(path).run()
    finally:
        os.unlink(path)


def cmds(records, cat):
    return [A.condense(cat, c) for c in scan_records(records).cmds.get(cat, [])]


def render(records):
    """The rendered DIGEST for a set of records, not the Scan object.

    Some findings exist only in the report layer (which section a path lands in, what GAPS says),
    so asserting on Scan fields alone would let a detector fire while the reader never sees it.
    Goes through the CLI, like the end-to-end tests."""
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as fh:
        for r in records:
            fh.write((r if isinstance(r, str) else json.dumps(r)) + "\n")
        path = fh.name
    try:
        return subprocess.run([sys.executable, SCRIPT, path], capture_output=True, text=True,
                              timeout=60).stdout
    finally:
        os.unlink(path)


# --------------------------------------------------------------------------- path reconstruction

print("== file-history path reconstruction ==")

s = scan_records([rec_delta("/Users/bra0002h/.claude", ".claude/CLAUDE.md")])
eq(sorted(s.files), ["/Users/bra0002h/.claude/CLAUDE.md"],
   "realParentDir + basename, not parent + full relative path")

# The original bug: joining realParentDir with the whole trackingPath doubled the middle of the
# path, so the same file seen via a tool call never matched and was reported as both changed and
# unchanged at once.
check(not any("/.claude/projects" in p and p.count("/memory/") > 1 for p in s.files),
      "no doubled path segments")

MEM = "/Users/bra0002h/.claude/projects/-Users-bra0002h/memory"
s = scan_records([rec_delta(MEM, "memory/MEMORY.md"), rec_delta(MEM, "memory/MEMORY.md")])
eq(s.files[f"{MEM}/MEMORY.md"], 2, "repeat edits raise the version count on ONE path")

print("== macOS /private prefix aliasing ==")
eq(A.canon("/tmp/x/y"), "/private/tmp/x/y", "/tmp is normalised to /private/tmp")
eq(A.canon("/var/folders/z"), "/private/var/folders/z", "/var is normalised")
eq(A.canon("/Users/x/tmp/y"), "/Users/x/tmp/y", "a mid-path 'tmp' is NOT rewritten")
# Without this, a temp file recorded resolved by file-history and unresolved by the tool call
# appeared in BOTH the changed list and the "no change record" list.
s = scan_records([rec_write("/tmp/a.txt"), rec_delta("/private/tmp", "tmp/a.txt")])
eq(len(s.files), 1, "the same file spelled /tmp and /private/tmp is ONE entry")

print("== Read is not a change ==")
s = scan_records([rec_read("/Users/x/never-written.md")])
eq(s.files.get("/Users/x/never-written.md"), None,
   "a Read does not register the file at all")
s = scan_records([rec_write("/Users/x/w.md")])
check("/Users/x/w.md" in s.files, "a Write registers the file")
eq(s.files["/Users/x/w.md"], 0,
   "a Write with no delta record registers at count 0 (cross-check, not a change claim)")

# --------------------------------------------------------------------------- classification

print("== surface classification ==")
for path, want in [
    (f"{MEM}/some-fact.md", "memory"),
    ("/Users/x/.claude/plans/PLAN-thing.md", "plans"),
    ("/Users/x/.claude/waypoints.json", "waypoints"),
    ("/Users/x/.claude/CLAUDE.md", "claude-md"),
    ("/Users/x/.claude/settings.json", "settings"),
    ("/Users/x/repo/hooks/hooks.json", "hooks"),
    ("/Users/x/Library/LaunchAgents/com.thing.plist", "automation"),
    ("/Users/x/repo/skills/foo/SKILL.md", "skills"),
    ("/Users/x/repo/src/main.rs", "other"),
]:
    eq(A.classify(path), want, f"{want:<10} ← {os.path.basename(path)}")

# memory files live UNDER ~/.claude, so an earlier generic rule would swallow them -- this is the
# ordering the SURFACES list exists to guarantee.
check(A.classify(f"{MEM}/x.md") == "memory",
      "a memory file is not captured by a broader ~/.claude rule")

# --------------------------------------------------------------------------- heredoc handling

print("== heredoc bodies are data, not shell code ==")
# The body deliberately puts the tool names at the START of a line -- i.e. at what LOOKS like a
# command position. A body that only mentions them mid-sentence is rejected by the anchor alone, so
# a weaker fixture here passed even with heredoc stripping switched off entirely.
COMMIT = """cd ~/ClaudeWorkspace/thing && git add -A && git commit -q -F - <<'MSG' && git push
Install the LaunchAgent installer

The installer runs:
launchctl bootstrap gui/501 ~/Library/LaunchAgents/x.plist
rm -rf ~/Library/Caches/stale
git push --force is never used here.
MSG"""
so = A.shell_only(COMMIT)
check("launchctl bootstrap" not in so, "a heredoc body is stripped before matching")
check("git commit" in so, "the shell code around the heredoc survives stripping")
eq(cmds([rec_bash(COMMIT)], "automation"), [],
   "prose in a commit message does NOT register as automation")
eq(cmds([rec_bash(COMMIT)], "destructive"), [],
   "prose in a commit message does NOT register as destructive")
eq(cmds([rec_bash(COMMIT)], "git-commit"), ["thing: Install the LaunchAgent installer"],
   "the commit subject is read FROM the heredoc body")

# The subject sits on the line AFTER the marker; the marker's own line continues the pipeline. An
# earlier version flattened first and reported "&& git push" as the subject.
check(A._subject_of(COMMIT) == "Install the LaunchAgent installer",
      "subject comes from the body's first line, not the marker's line")

eq(cmds([rec_bash('cd ~/r && git commit -m "Quoted subject here"')], "git-commit"),
   ["r: Quoted subject here"], "a -m quoted subject is extracted too")

check(A.shell_only("echo plain") == "echo plain", "a command with no heredoc is untouched")
UNTERM = "cat <<'EOF'\nbody line mentioning launchctl bootstrap\n"
check("launchctl" not in A.shell_only(UNTERM),
      "an UNTERMINATED heredoc treats the remainder as body (under-detect in data, safely)")

# --------------------------------------------------------------------------- command detection

print("== planted positives: each detector must actually fire ==")
POSITIVES = [
    ("automation",  "launchctl bootstrap gui/501 ~/Library/LaunchAgents/x.plist"),
    ("automation",  "/bin/launchctl bootout gui/501/com.x",),
    ("automation",  "sudo launchctl enable system/com.x"),
    ("automation",  "crontab mycrontab.txt"),
    ("waypoints",   "waypoints.py done some-item"),
    ("waypoints",   "waypoints resolve"),
    ("git-commit",  'git commit -m "x"'),
    ("git-push",    "git push origin main"),
    ("git-tag",     "git tag -a v1.0.0 -m x"),
    ("release",     "gh release create v1.0.0"),
    ("plugin",      "claude plugin update waypoints"),
    ("destructive", "rm -rf /some/dir"),
    ("destructive", "git push --force origin main"),
    ("destructive", "git reset --hard origin/main"),
    ("destructive", "waypoints.py rm x --delete --confirm"),
]
for cat, cmd in POSITIVES:
    got = scan_records([rec_bash(cmd)]).cmds.get(cat, [])
    check(bool(got), f"{cat:<12} fires on: {cmd[:52]}")

print("== negatives: read-only work must NOT be reported as a change ==")
NEGATIVES = [
    ("automation",  "launchctl print gui/501/com.x"),
    ("automation",  "launchctl list | grep thing"),
    ("automation",  "crontab -l"),
    ("git-commit",  "git status --porcelain"),
    ("git-commit",  "git log --oneline -5"),
    ("git-push",    "git rev-list --count HEAD --not --remotes"),
    ("waypoints",   "waypoints --help"),
    ("destructive", "echo 'rm -rf is dangerous'"),
]
for cat, cmd in NEGATIVES:
    got = scan_records([rec_bash(cmd)]).cmds.get(cat, [])
    eq(got, [], f"{cat:<12} silent on: {cmd[:52]}")

# ...but silence must be COUNTED, or "no automation section" and "automation was only inspected"
# become the same finding.
s = scan_records([rec_bash("launchctl print gui/501/com.x"), rec_bash("crontab -l")])
eq(s.readonly_automation, 2, "read-only automation probes are counted, not discarded")
s = scan_records([rec_bash("git status"), rec_bash("git log")])
eq(s.readonly_git, 2, "read-only git commands are counted, not discarded")

print("== condensing ==")
eq(A.condense("git-push", "cd ~/r && git push --force origin main"),
   "r: push origin main  ⚠️ FORCED", "a forced push is flagged in the condensed line")
eq(A.condense("git-tag", "cd ~/r && git tag -a v0.4.0 -m x"), "r: tag v0.4.0",
   "a tag condenses to repo + tag name")
eq(A.condense("release", "cd ~/r && gh release create v0.4.0 --notes x"),
   "r: gh release create v0.4.0", "a release condenses to repo + verb + tag")
# Compared against a LITERAL, not against A.MAX_CMD: measuring the output against the very
# constant that produced it passes no matter how large the cap becomes.
long_subject = A.condense("git-commit", 'cd ~/r && git commit -m "' + "x" * 900 + '"')
check(len(long_subject) <= 200, f"a condensed commit line stays short (got {len(long_subject)})")
long_raw = A.condense("waypoints", "waypoints.py add \"" + "y" * 900 + "\"")
check(len(long_raw) <= 200, f"a raw-kept command is truncated too (got {len(long_raw)})")

# ------------------------------------------------- prose in a quoted argument (dogfooding fixes)

# Everything in this section was found by running the finished scanner on the session that built
# it. All four defects FABRICATED facts rather than missing them, which in an audit is the worse
# failure: a reader has no way to tell an invented entry from a real one.

print("== multi-line quoted prose is data, not shell code ==")
NOTES = ('cd ~/r && gh release create v0.5.0 --notes "$(python3 -c "\n'
         'print(1)\nclaude plugin update thing\nlaunchctl bootstrap gui/501 x.plist\n'
         '")" && git push origin main')
m = A.mask_prose(NOTES)
check("claude plugin update" not in m, "prose inside a quoted --notes payload is masked")
check("launchctl bootstrap" not in m, "so is automation named in that prose")
check("gh release create v0.5.0" in m and "git push origin main" in m,
      "the real commands around it survive")
# The segment rule is what makes this work: a data frame is blanked BETWEEN its quotes and any
# substitution inside it, so masking the prose does not swallow the `$(python3 -c` that produced it.
check("python3 -c" in m, "a $( ) substitution inside the quotes is code and survives")
# ...and the split has to happen at the OPENING of the substitution, not only at its close: prose
# sitting BEFORE a `$( )` in the same quoted argument is otherwise never blanked, because the data
# segment gets restarted after the substitution and the earlier run is forgotten.
LEADING = ('gh release create v1 --notes "release notes:\n'
           'claude plugin update thing\nbuilt $(date)\nend"')
lm = A.mask_prose(LEADING)
check("claude plugin update" not in lm, "prose BEFORE a substitution is masked too")
check("$(date)" in lm, "and the substitution itself still survives")
eq(cmds([rec_bash(LEADING)], "plugin"), [], "so it does not register as a plugin install")
# The mirror of the same requirement: data has to RESUME after the substitution closes, or prose
# following a `$( )` inside the same argument stays unmasked.
TRAILING = 'gh release create v1 --notes "built $(date)\nlaunchctl bootstrap gui/501 x.plist\nend"'
check("launchctl bootstrap" not in A.mask_prose(TRAILING), "prose AFTER a substitution is masked too")
eq(cmds([rec_bash(TRAILING)], "automation"), [], "so it does not register as an automation change")
eq(cmds([rec_bash(NOTES)], "plugin"), [], "a changelog mentioning `claude plugin update` is not an install")
eq(cmds([rec_bash(NOTES)], "automation"), [], "...nor is one mentioning launchctl an automation change")
check(bool(cmds([rec_bash(NOTES)], "release")), "but the release it actually performed IS reported")

eq(A.mask_prose('git commit -m "short subject"'), 'git commit -m "short subject"',
   "a SAME-LINE quoted argument is left alone")
eq(A.mask_prose("echo hi"), "echo hi", "a command with no quotes is untouched")
check("git tag -a v1" in A.mask_prose('git push origin main &&\n  git tag -a v1 -m "x"'),
      "a command split over several LINES is code, not prose")
check("launchctl bootstrap" not in A.mask_prose('echo "start\nlaunchctl bootstrap x'),
      "an unterminated quote treats the remainder as data (under-detect in data, safely)")

print("== a long commit message cannot truncate the operative commands away ==")
# The original defect: the RAW command was stored, so a 30-line commit message ate the retention
# budget and the `git push`/`git tag`/`gh release` after it were cut off. The digest then reported
# `push` with no target and `tag ?` with no version -- entries that looked like findings.
LONG = ("cd ~/thing && git commit -q -F - <<'MSG'\nShip the thing\n\n"
        + "\n".join("body line %d that pads this message well past the retention cap" % i
                    for i in range(40))
        + "\nMSG\ngit push -q origin HEAD && git tag -a v0.9.0 -m x && gh release create v0.9.0")
check(len(LONG) > A.RAW_CMD_KEEP, f"the fixture really does exceed the cap ({len(LONG)} chars)")
eq(cmds([rec_bash(LONG)], "git-push"), ["thing: push origin HEAD"],
   "the push target survives a message longer than the retention cap")
eq(cmds([rec_bash(LONG)], "git-tag"), ["thing: tag v0.9.0"], "so does the tag name")
eq(cmds([rec_bash(LONG)], "release"), ["thing: gh release create v0.9.0"], "so does the release")
eq(cmds([rec_bash(LONG)], "git-commit"), ["thing: Ship the thing"],
   "and the subject is still recovered, carried explicitly rather than re-parsed")
marked = A.condense("waypoints", "waypoints.py list" + A.SUBJ_MARK + "a subject")
check("audit-scan-subject" not in marked and "a subject" not in marked,
      f"the internal subject marker never reaches the digest (got {marked!r})")

print("== a raw-kept command is shown FROM the match, not from its head ==")
# A shell one-liner routinely carries the operative call last. Dogfooding showed `claude plugin
# update` entries displayed as the `git add && git commit` that opened the same line: the entry was
# true and the evidence printed under it belonged to a different command.
TAIL = ("cd ~/thing && git add -- a b c && " + "echo padding && " * 12
        + "claude plugin update audit-loose-ends")
shown = cmds([rec_bash(TAIL)], "plugin")[0]
check("claude plugin update audit-loose-ends" in shown, f"the matching call is visible (got {shown!r})")
check(shown.startswith("… "), "and the fragment is marked as starting mid-command")
check("git add" not in shown, "the unrelated head of the line is not what gets shown")
# The anchor deliberately matches the OPERATOR before the command, so the fragment has to step over
# it -- otherwise every such entry reads "… && claude plugin update", which looks like a fragment of
# something rather than the command that ran.
eq(shown, "… claude plugin update audit-loose-ends",
   "the fragment starts at the command, not at the operator the anchor matched")
# ...but a command that matches at its START must not gain a spurious leading ellipsis.
eq(cmds([rec_bash("waypoints.py done thing")], "waypoints"), ["waypoints.py done thing"],
   "a command matching at position 0 is shown verbatim")
long_tail = cmds([rec_bash("cd ~/r && " + "echo x && " * 30 + "rm -rf /some/dir " + "y" * 900)],
                 "destructive")[0]
check(len(long_tail) <= A.MAX_CMD + 4, f"the from-the-match fragment is still capped ({len(long_tail)})")
check("rm -rf /some/dir" in long_tail, "and it still contains the destructive call itself")

# Third facet of the same truncation defect: the retained slice must be guaranteed to CONTAIN the
# match, or the display falls back to the head and shows an unrelated command as the evidence.
# The padding must be real shell CODE: heredoc bodies are stripped before the cap is applied, so a
# fixture padded with a heredoc never exceeds it and the test passes without exercising anything.
FAR = "cd ~/thing && " + "echo padding-here && " * 60 + "claude plugin update audit-loose-ends"
check(len(A.shell_only(FAR)) > A.RAW_CMD_KEEP + A.MAX_CMD,
      f"the fixture puts the match well past the cap ({len(A.shell_only(FAR))} chars of code)")
far = cmds([rec_bash(FAR)], "plugin")[0]
check("claude plugin update audit-loose-ends" in far,
      f"a match beyond the retention cap is still what gets shown (got {far!r})")
check("padding-here" not in far, "and the retained head is not shown instead")
# The anchor accepts a NEWLINE as a command position, so a call that begins its own line must be
# found too -- and it is only findable before the text is flattened. This is the shape the digest
# actually produced: a ship one-liner whose `claude plugin update` sat on a later line.
NL = "cd ~/thing &&\n" + "echo padding-here\n" * 60 + "claude plugin update audit-loose-ends"
nl = cmds([rec_bash(NL)], "plugin")[0]
check("claude plugin update audit-loose-ends" in nl,
      f"a match anchored on a NEWLINE past the cap is shown (got {nl!r})")
check("padding-here" not in nl, "and not the head of the command")
eq(A.condense("git-commit", "cd ~/thing && x" + " " * A.RAW_CMD_KEEP + 'git commit -m "Late subject"'),
   "thing: Late subject", "the repo name still comes from the retained head")

# ...and it must survive alongside a COMMIT SUBJECT. condense() cuts the stored value at the subject
# marker, so a match window appended after that marker is invisible. Both earlier fixtures happened
# to contain no commit, which is why a real ship one-liner still displayed its head after the fix.
BOTH = ("cd ~/thing && git commit -q -F - <<'MSG'\nShip it\nMSG\n" + "echo padding-here && " * 60
        + "claude plugin update audit-loose-ends")
both = cmds([rec_bash(BOTH)], "plugin")[0]
check("claude plugin update audit-loose-ends" in both,
      f"a late match survives alongside a commit subject (got {both!r})")
eq(cmds([rec_bash(BOTH)], "git-commit"), ["thing: Ship it"], "and the subject is still recovered")

print("== `git tag` with no operand LISTS tags ==")
for cmd in ("git tag", "git tag | tail -3", "cd ~/r; git tag | head", "git tag -l 'v*'"):
    eq(cmds([rec_bash(cmd)], "git-tag"), [], f"a listing is not a tag creation: {cmd}")
s_ro = scan_records([rec_bash("cd ~/r; git tag | head")])
eq(s_ro.readonly_git, 1, "and the listing is counted as read-only git rather than dropped")
# Boundary placement, not vocabulary: with a trailing `\b` on the whole alternation, every
# alternative ending at `$` or a shell operator can never match, because there is no word
# character to bound against. `git tag` and `git branch` were silently uncounted.
for cmd in ("git tag", "git branch", "git tag -l 'v*'"):
    eq(scan_records([rec_bash(cmd)]).readonly_git, 1, f"counted read-only: {cmd}")
for cmd in ("git tag -a v1 -m x", "git branch -D old"):
    eq(scan_records([rec_bash(cmd)]).readonly_git, 0, f"NOT read-only: {cmd}")
check(bool(cmds([rec_bash("git tag -a v1.0.0 -m x")], "git-tag")),
      "an actual tag creation still fires")

eq(A.condense("git-tag", "cd ~/ClaudeWorkspace/r; git tag -a v1 -m x"), "r: tag v1",
   "trailing shell punctuation is not part of the repo name")

# --------------------------------------------------------------------------- redaction

print("== redaction ==")
check(A._RED is not None and A._RED_PATTERN is not None,
      "redact-secret loaded AND its bytes pattern compiled")
# The pattern in redact-secret is raw BYTES, not compiled. Passing it through uncompiled raises
# AttributeError, which the fail-closed path turns into "[REDACTION FAILED]" on EVERY line --
# safe, but silently useless, and it shipped that way once.
secret = "sk-" + "a1b2c3d4e5f6g7h8i9j0"
red = A.redact(f"export TOKEN={secret} && echo done")
check(secret not in red, "a real token is removed", red)
check("[REDACTED]" in red, "the removal is marked", red)
check("REDACTION FAILED" not in red, "redaction does not fail closed on valid input", red)
check("echo done" in red, "surrounding text survives redaction", red)
eq(A.redact("just some ordinary prose"), "just some ordinary prose",
   "prose with no secret is returned unchanged")
# A secret in a command must not survive into the digest.
out = "\n".join(A.report([scan_records([rec_bash(f"curl -H 'Authorization: Bearer {secret}'")])],
                         None).splitlines())
check(secret not in out, "a secret in a command never reaches the digest")

# --------------------------------------------------------------------------- robustness

print("== robustness ==")
s = scan_records([rec_bash("git status"), "NOT JSON AT ALL", "{unclosed", "[]",
                  rec_write("/x/y.md")])
eq(s.bad_lines, 2, "each line that fails to PARSE is counted as unparseable")
eq(s.odd_records, 1, "valid JSON that is not a record is counted SEPARATELY (`[]`)")
eq(s.lines, 5, "and none of them aborts the scan")
check(s.files.get("/x/y.md") == 0, "a record after both kinds of bad line still lands")
check("/x/y.md" in s.files, "records after a bad line are still processed")

s = scan_records([{"type": "assistant", "message": {"content": "a plain string, not a list"}}])
eq(s.bad_lines, 0, "an unexpected content shape is not an error")

s = scan_records([{"type": "file-history-delta", "trackingPath": "x.md", "backup": {}}])
eq(sorted(s.files), ["x.md"], "a delta with no realParentDir and no cwd still records the path")

# --------------------------------------------------------------------------- the digest contract

print("== the digest stays small, and says what it cannot know ==")
big = []
for i in range(400):
    big.append(rec_delta("/Users/x/repo/src", f"src/file{i}.rs"))
    big.append(rec_bash(f'cd ~/repo && git commit -m "change {i}"'))
body = A.report([scan_records(big)], None)
check(len(body) < 12000, f"400 files + 400 commits still digest to <12 KB (got {len(body)})")
# The collapse must be asserted by what it REPLACES, not by total size: with 40-per-section capping
# also in play, a size check alone passes whether or not the collapse happens.
check("/Users/x/repo/src/  — 400 file(s)" in body,
      "a large same-directory set collapses to one per-directory count line")
check("file137.rs" not in body,
      "and the individual filenames are NOT spelled out in the digest")
multi = ([rec_delta("/Users/x/repo/a", f"a/f{i}.rs") for i in range(12)]
         + [rec_delta("/Users/x/repo/b", f"b/g{i}.rs") for i in range(9)])
mbody = A.report([scan_records(multi)], None)
check("/Users/x/repo/a/  — 12 file(s)" in mbody and "/Users/x/repo/b/  — 9 file(s)" in mbody,
      "the collapse is per-directory, so which repo areas were touched is still visible")
# The `other` surface collapses per-directory, so it never exercises the per-section cap. A
# durable surface like `memory` is listed file-by-file ON PURPOSE -- naming which memories changed
# is the point -- which makes it the section that MUST still be capped, or one runaway session
# reproduces its own file listing in full.
many_mem = [rec_delta(MEM, f"memory/fact-{i}.md") for i in range(400)]
mem_body = A.report([scan_records(many_mem)], None)
check(mem_body.count("fact-") <= A.MAX_PER_SECTION + 1,
      f"an uncollapsed surface is still capped per section (listed {mem_body.count('fact-')})")
check("more (--json for all)" in mem_body,
      "and the digest says how many entries it withheld rather than truncating silently")
check(len(mem_body) < 8000, f"so the digest stays small (got {len(mem_body)})")

check("GAPS" in body, "the digest states what it cannot determine")
check("git status" in body, "the gaps name the check the scan cannot substitute for")
check("ECONOMY" in body, "the digest reports its own compression, so the claim is measured")

# --------------------------------------------------------------------------- cli, end to end

print("== cli ==")
with tempfile.TemporaryDirectory() as td:
    tf = os.path.join(td, "sess.jsonl")
    with open(tf, "w") as fh:
        for r in [rec_bash("waypoints.py done thing"), rec_delta(MEM, "memory/x.md"),
                  rec_bash("launchctl bootstrap gui/501 x.plist")]:
            fh.write(json.dumps(r) + "\n")

    r = subprocess.run([sys.executable, SCRIPT, tf], capture_output=True, text=True, timeout=60)
    check(r.returncode == 0, "exits 0 on a valid transcript", r.stderr[:300])
    # Credit-moment mark (plan 2026-10-28): the printed report header leads with ✍️ audit-scan,
    # and the --help one-liner carries it too. Reader-facing output; nothing parses it (R1).
    _lines = r.stdout.splitlines()
    check(len(_lines) > 1 and _lines[1].startswith("✍️ audit-scan: SESSION "),
          "the report header leads with the ✍️ audit-scan mark",
          _lines[1][:90] if len(_lines) > 1 else "(empty output)")
    rh = subprocess.run([sys.executable, SCRIPT, "--help"], capture_output=True, text=True, timeout=60)
    check("✍️ Extract audit-relevant facts" in rh.stdout,
          "--help one-liner carries the ✍️ mark")
    check("waypoints.py done thing" in r.stdout, "the waypoints command reaches the digest")
    check("launchctl bootstrap" in r.stdout, "the automation command reaches the digest")
    check("memory" in r.stdout, "the memory surface is named")

    r = subprocess.run([sys.executable, SCRIPT, tf, "--json"], capture_output=True, text=True,
                       timeout=60)
    payload = json.loads(r.stdout)
    check(isinstance(payload, list) and payload, "--json emits a parseable list")
    check("commands" in payload[0] and "files" in payload[0], "--json carries the structured facts")
    check(payload[0]["redaction"].startswith("active"), "--json reports redaction status")

    r = subprocess.run([sys.executable, SCRIPT, tf, "--quote", "launchctl"],
                       capture_output=True, text=True, timeout=60)
    check("launchctl" in r.stdout, "--quote finds a matching record")
    check(":" in r.stdout, "--quote prints a line address")

    r = subprocess.run([sys.executable, SCRIPT, tf, "--quote", "zzz-no-such-thing"],
                       capture_output=True, text=True, timeout=60)
    check("no record matched" in r.stdout, "--quote says so when nothing matched")
    check("is a RESULT" in r.stdout,
          "--quote frames an empty result as a finding, not a failure")

    r = subprocess.run([sys.executable, SCRIPT, tf, "--quote", ".", "--budget", "200"],
                       capture_output=True, text=True, timeout=60)
    check("budget" in r.stdout.lower(), "--quote enforces its character budget")
    check(len(r.stdout) < 1200, f"--quote output respects the budget (got {len(r.stdout)})")

    r = subprocess.run([sys.executable, SCRIPT, tf, "--list"], capture_output=True, text=True,
                       timeout=60)
    check("sess.jsonl" in r.stdout, "--list names the selected transcript")

    # read-only guarantee: the transcript must be byte-identical after every mode above
    before = open(tf, "rb").read()
    for extra in ([], ["--json"], ["--quote", "."], ["--list"]):
        subprocess.run([sys.executable, SCRIPT, tf] + extra, capture_output=True, timeout=60)
    check(open(tf, "rb").read() == before, "the scanner never modifies the transcript")

    r = subprocess.run([sys.executable, SCRIPT, "--project", "no-such-project-xyz"],
                       capture_output=True, text=True, timeout=60)
    check(r.returncode == 1, "an empty selection exits non-zero rather than pretending success")

# ------------------------------------------------- shell-written durable records (the 09-08 miss)

print("== shell-written durable records: the scan's own blind spot ==")
# MEASURED 2026-09-08: a session modified three memory files and the digest reported ONE. The two
# it missed were written by a heredoc and by `sed -i` — neither produces a file-history delta nor a
# Write/Edit record. An auto-mode session is instructed to prefer exactly those, so the sessions
# most likely to be audited this way were the ones it was blindest on.
MEM = "/Users/bra0002h/.claude/projects/-Users-bra0002h/memory"
SHELL_WRITE_POSITIVES = [
    (f"cat >> {MEM}/a-fact.md <<'EOF'\nbody\nEOF",        f"{MEM}/a-fact.md",  "heredoc append"),
    (f"cat > {MEM}/b-fact.md <<'EOF'\nbody\nEOF",         f"{MEM}/b-fact.md",  "heredoc create"),
    (f"sed -i '' 's/x/y/' {MEM}/MEMORY.md",                f"{MEM}/MEMORY.md",  "sed -i in place"),
    (f"echo hi | tee -a {MEM}/c-fact.md",                  f"{MEM}/c-fact.md",  "tee -a"),
    (f"cp /tmp/draft.md {MEM}/d-fact.md",                  f"{MEM}/d-fact.md",  "cp onto a record"),
    ("printf x > ~/.claude/settings.json",     "/Users/bra0002h/.claude/settings.json", "settings"),
]
for cmd, want, label in SHELL_WRITE_POSITIVES:
    got = scan_records([rec_bash(cmd)]).shell_writes
    check(any(os.path.normpath(want) == k for k in got),
          f"shell-write fires: {label}", f"cmd={cmd[:40]!r} got={list(got)}")

print("== shell-write negatives: noise must NOT be reported as a durable change ==")
SHELL_WRITE_NEGATIVES = [
    ("echo x > /tmp/scratch.txt",                    "a temp file is not a durable record"),
    ("ls -l > /dev/null 2>&1",                       "/dev/null and 2>&1 are not paths"),
    ("python3 script.py 2>&1 | tail -5",             "a stderr dup is not a redirect target"),
    (f"cat {MEM}/a-fact.md",                         "READING a record is not writing it"),
    (f"grep -c foo {MEM}/MEMORY.md",                 "grepping a record is not writing it"),
    ("git commit -m 'update MEMORY.md and memory/x.md'",
     "a path inside a COMMIT MESSAGE is not a write"),
]
for cmd, label in SHELL_WRITE_NEGATIVES:
    got = scan_records([rec_bash(cmd)]).shell_writes
    check(not got, f"shell-write quiet: {label}", f"cmd={cmd[:46]!r} got={list(got)}")

# The stronger evidence must WIN: a file with a real delta record must not also be listed as a
# lower-confidence shell write, or one change reads as two.
_out = render([rec_bash(f"cat >> {MEM}/both.md <<'EOF'\nx\nEOF"),
               rec_delta(MEM, "both.md")])
check(_out.count(f"{MEM}/both.md") == 1,
      "a file with a delta record is not double-reported as a shell write")

# GAPS must name the SPECIFIC uncertainty. The old line fired unconditionally and was printed on
# the very session that had three shell-written memory files, telling the reader nothing.
_g = render([rec_bash(f"cat >> {MEM}/e-fact.md <<'EOF'\nx\nEOF")])
check("were really MODIFIED" in _g, "GAPS names the shell-written paths it actually saw")
_g2 = render([rec_bash("git status --porcelain")])
check("shell redirect with no tool record" in _g2,
      "GAPS keeps the generic line when no shell write was seen")

# 0063: a report claiming an item is "tracked on waypoints" when the session never ran a
# waypoints add/edit is an UNBACKED claim — the reader believes a follow-up exists that does not.
def rec_say(text):
    return {"type": "assistant", "timestamp": "2026-09-07T10:00:03Z", "sessionId": "test-sess",
            "message": {"stop_reason": "end_turn", "content": [{"type": "text", "text": text}]}}

_UNBACKED = "UNBACKED waypoint claim"
check(_UNBACKED in render([rec_say("The flake is tracked on waypoints for a later session.")]),
      "GAPS flags a 'tracked on waypoints' claim with no waypoints add/edit")
check(_UNBACKED in render([rec_say("I recorded it as a 🧭 waypoint so it is not lost.")]),
      "GAPS flags a 'recorded as a waypoint' claim with no waypoints add/edit")
check(_UNBACKED in render([rec_say("Left this on waypoints."),
                           rec_bash("waypoints.py list --open")]),
      "a read-only waypoints list does not back a tracked-on claim")
check(_UNBACKED not in render([rec_say("The flake is tracked on waypoints."),
                               rec_bash('waypoints.py add "brief-agents flake" --point x')]),
      "a claim backed by waypoints add stays silent")
check(_UNBACKED not in render([rec_say("Done — noted on the waypoint."),
                               rec_bash("waypoints.py edit foo --point 'more'")]),
      "a claim backed by waypoints edit stays silent")
check(_UNBACKED not in render([rec_say("The route passes three waypoints before the summit.")]),
      "an ordinary use of the word waypoints is not a tracking claim")
check(_UNBACKED not in render([rec_say("The docs on waypoints explain the four tiers.")]),
      "'on waypoints' without a tracking verb is not a tracking claim")
check(_UNBACKED not in render([rec_say("Nothing to record this session.")]),
      "no claim, no flag")
# Review findings (Le Chonk, 2026-11-12): a NEGATED claim is not a claim, and a mutating command
# with a flag or a quoted path before the subcommand still backs one.
check(_UNBACKED not in render([rec_say("It is tracked in Jira, not on waypoints.")]),
      "a negated claim ('not on waypoints') is not a tracking claim")
check(_UNBACKED not in render([rec_say("The flake is tracked on waypoints."),
                               rec_bash('waypoints.py --json add "flake"')]),
      "a flag between waypoints.py and add still backs the claim")
check(_UNBACKED not in render([rec_say("The flake is tracked on waypoints."),
                               rec_bash('python3 "$HOME/bin/waypoints.py" edit foo --point x')]),
      "a quoted script path before edit still backs the claim")

# 2026-12-16 (session 66e72e66): a waypoint call sharing ONE command with a read-only git
# segment (`git status --porcelain | head; waypoints.py add ...`) was swallowed by the
# readonly-git early return — the digest lost the add and the UNBACKED gap fired on a TRUE claim.
_MIXED = "git status --porcelain | head -1; waypoints.py add \"the t\" --point p"
check("waypoints.py add" in render([rec_bash(_MIXED)]),
      "a waypoints add sharing its command with a read-only git segment reaches the digest")
check(_UNBACKED not in render([rec_say("Recorded as a 🧭 waypoint for the next pass."),
                               rec_bash(_MIXED)]),
      "a claim backed by an add that shares its command with read-only git stays silent")

# A relative path must resolve against the cwd IN EFFECT, not the session's most common one.
# Found by dogfooding: the digest named cost-tracker/scripts/audit-scan.py, a file in neither
# repo, because the session's dominant cwd was the other project. Inventing a path is worse than
# omitting one — it sends the reader to audit something that does not exist.
_r1 = dict(rec_bash("sed -i '' s/a/b/ scripts/audit-scan.py"))
_r1["cwd"] = "/Users/bra0002h/ClaudeWorkspace/audit-loose-ends"
_r2, _r3 = dict(rec_bash("echo 1")), dict(rec_bash("echo 2"))
_r2["cwd"] = _r3["cwd"] = "/Users/bra0002h/ClaudeWorkspace/cost-tracker"   # the DOMINANT cwd
_got = list(scan_records([_r2, _r1, _r3]).shell_writes)
check(_got == ["/Users/bra0002h/ClaudeWorkspace/audit-loose-ends/scripts/audit-scan.py"],
      "a relative path resolves against the cwd in effect, not the dominant one",
      f"got={_got}")

# --- SELF-IDENTIFICATION: the default must audit THIS session, not the newest file ------
# Both halves of the old selection were wrong for an agent session: the project dir came from
# os.getcwd() (a transcript lives under the LAUNCH dir, and cwd drifts), and candidates were
# then ranked by MTIME. Measured 2026-09-20: `--last 1` picked a 42-record nested `claude -p`
# probe over the live 1000-record session and reported "changed no tracked file" — a clean bill
# for the wrong subject, which reads exactly like a tidy wrap.
#
# The fixture deliberately gives the WRONG transcript the NEWER mtime. A fixture where the
# right answer is also the newest would pass against the broken code and prove nothing.
_sess_tmp = tempfile.mkdtemp()
_own_id, _other_id = "aaaaaaaa-1111-2222-3333-444444444444", "bbbbbbbb-5555-6666-7777-888888888888"
_proj_a = os.path.join(_sess_tmp, "-Users-someone")                      # launch dir
_proj_b = os.path.join(_sess_tmp, "-Users-someone-ClaudeWorkspace-repo")  # drifted cwd
os.makedirs(_proj_a); os.makedirs(_proj_b)
_own = os.path.join(_proj_a, f"{_own_id}.jsonl")
_other = os.path.join(_proj_b, f"{_other_id}.jsonl")
with open(_own, "w") as fh:
    fh.write(json.dumps({"sessionId": _own_id, "type": "user",
                         "message": {"role": "user", "content": "real work"}}) + "\n")
with open(_other, "w") as fh:
    fh.write(json.dumps({"sessionId": _other_id, "type": "user",
                         "message": {"role": "user", "content": "probe"}}) + "\n")
os.utime(_own, (1_600_000_000, 1_600_000_000))     # OLDER
os.utime(_other, (1_700_000_000, 1_700_000_000))   # NEWER -> wins on mtime

_saved_projects, _saved_env = A.PROJECTS_DIR, os.environ.get("CLAUDE_CODE_SESSION_ID")
try:
    setattr(A, "PROJECTS_DIR", _sess_tmp)   # setattr: pyright-clean module monkeypatch
    os.environ["CLAUDE_CODE_SESSION_ID"] = _own_id

    check(A.current_session_transcript() == _own,
          "the session's own transcript is found by id across project dirs")

    class _Args:
        file = None; project = None; all_projects = False
        session: "str | None" = None
        last = 1; since = None; exclude = []
    check(A.find_transcripts(_Args()) == [_own],
          "the DEFAULT selection is this session, not the newer unrelated transcript")

    # An explicitly named target must still win over self-identification. --session filters the
    # candidate list, which is built from the cwd-derived project dir, so point --project at the
    # sandbox root to make both transcripts candidates.
    _a2 = _Args(); _a2.session = _other_id; _a2.all_projects = True
    check(A.find_transcripts(_a2) == [_other],
          "--session still selects the named session, overriding self-identification")
    _a3 = _Args(); _a3.last = 2; _a3.all_projects = True
    check(sorted(A.find_transcripts(_a3)) == sorted([_own, _other]),
          "--last 2 still returns a range instead of self-identifying")

    # Without the env var it must fall back to the old behaviour rather than failing.
    del os.environ["CLAUDE_CODE_SESSION_ID"]
    check(A.current_session_transcript() is None,
          "no session id in the environment yields no self-identification")

    # The wrong-subject warning must FIRE on a foreign transcript and stay SILENT on our own.
    # Through the CLI, because the warning only exists in the report layer — asserting on Scan
    # fields would let it "work" while the reader never sees it.
    def _digest(path, sid):
        env = dict(os.environ, CLAUDE_CODE_SESSION_ID=sid)
        return subprocess.run([sys.executable, SCRIPT, path], capture_output=True,
                              text=True, timeout=60, env=env).stdout

    _warn = "NOT THIS SESSION"
    check(_warn in _digest(_other, _own_id),
          "a foreign transcript is flagged NOT THIS SESSION")
    check(_warn not in _digest(_own, _own_id),
          "our own transcript is not flagged")
    # And the flag must not appear when we cannot know our own identity.
    _no_env = dict(os.environ); _no_env.pop("CLAUDE_CODE_SESSION_ID", None)
    check(_warn not in subprocess.run([sys.executable, SCRIPT, _other], capture_output=True,
                                      text=True, timeout=60, env=_no_env).stdout,
          "no warning is invented when the environment has no session id")
finally:
    setattr(A, "PROJECTS_DIR", _saved_projects)   # setattr: pyright-clean module monkeypatch
    if _saved_env is None:
        os.environ.pop("CLAUDE_CODE_SESSION_ID", None)
    else:
        os.environ["CLAUDE_CODE_SESSION_ID"] = _saved_env
    import shutil; shutil.rmtree(_sess_tmp, ignore_errors=True)


# --- the HEURISTIC fallback must not trust mtime alone -----------------------------------------
# With no CLAUDE_CODE_SESSION_ID (or with --last N / --project), selection falls back to ranking
# candidates. A resumed or rewritten transcript gets a fresh MTIME while its CONTENT stays old, and
# a session that really is the latest can have the older mtime. The fixture gives the stale-content
# file the NEWER mtime: a fixture where mtime and content agree would pass against the broken code.
print("== selection by content timestamp, not mtime ==")
_ct_tmp = tempfile.mkdtemp()
_ct_proj = os.path.join(_ct_tmp, "-Users-someone")
os.makedirs(_ct_proj)
_stale = os.path.join(_ct_proj, "cccccccc-0000-0000-0000-000000000001.jsonl")
_fresh = os.path.join(_ct_proj, "dddddddd-0000-0000-0000-000000000002.jsonl")
_no_ts = os.path.join(_ct_proj, "eeeeeeee-0000-0000-0000-000000000003.jsonl")
for _p, _ts in ((_stale, "2026-10-01T10:00:00.000Z"), (_fresh, "2026-10-29T10:00:00.000Z")):
    with open(_p, "w") as fh:
        fh.write(json.dumps({"type": "user", "timestamp": "2026-09-01T00:00:00.000Z",
                             "message": {"role": "user", "content": "early"}}) + "\n")
        fh.write(json.dumps({"type": "user", "timestamp": _ts,
                             "message": {"role": "user", "content": "late"}}) + "\n")
with open(_no_ts, "w") as fh:
    fh.write(json.dumps({"type": "user", "message": {"role": "user", "content": "x"}}) + "\n")
os.utime(_fresh, (1_600_000_000, 1_600_000_000))   # newest CONTENT, OLDEST mtime
os.utime(_stale, (1_700_000_000, 1_700_000_000))   # oldest content, NEWEST mtime
os.utime(_no_ts, (1_650_000_000, 1_650_000_000))

check(A._last_content_ts(_fresh) > A._last_content_ts(_stale),
      "the last content timestamp is read from the transcript tail")
check(A._last_content_ts(_no_ts) is None,
      "a transcript with no timestamp yields None, never a made-up value")

_saved_projects, _saved_env = A.PROJECTS_DIR, os.environ.pop("CLAUDE_CODE_SESSION_ID", None)
try:
    setattr(A, "PROJECTS_DIR", _ct_tmp)   # setattr: pyright-clean module monkeypatch
    class _CtArgs:
        file = None; project = None; all_projects = True; session = None
        last = 1; since = None; exclude = []
    import contextlib, io
    _err = io.StringIO()
    with contextlib.redirect_stderr(_err):
        _picked = A.find_transcripts(_CtArgs())
    check(_picked == [_fresh],
          "--last 1 picks the newest by CONTENT timestamp, not the newest mtime",
          f"picked={[os.path.basename(x) for x in _picked]}")
    check("MTIME" in _err.getvalue() and os.path.basename(_stale)[:8] in _err.getvalue()
          and os.path.basename(_fresh)[:8] in _err.getvalue(),
          "the disagreement is announced on stderr, naming both sessions")

    # Planted negative: when mtime and content agree there is nothing to warn about.
    os.utime(_fresh, (1_800_000_000, 1_800_000_000))
    _err = io.StringIO()
    with contextlib.redirect_stderr(_err):
        _picked = A.find_transcripts(_CtArgs())
    check(_picked == [_fresh] and _err.getvalue() == "",
          "no warning when mtime order and content order agree", _err.getvalue())
finally:
    setattr(A, "PROJECTS_DIR", _saved_projects)   # setattr: pyright-clean module monkeypatch
    if _saved_env is not None:
        os.environ["CLAUDE_CODE_SESSION_ID"] = _saved_env
    import shutil; shutil.rmtree(_ct_tmp, ignore_errors=True)


# --------------------------------------------------------------------- removals, and ABSENCE
# Two claims that used to render identically: "nothing changed" and "nothing I could recognise".
# The second is a confession of blindness, and it used to read as a clean bill of health — measured
# on a real session that DELETED a 37 KB always-loaded instruction file and was told the session
# changed no tracked file. Each assertion below has a planted positive AND the negative it rejects,
# per this file's own convention.
print("== removals and the absence message ==")

_MEM = "/Users/x/.claude/projects/-Users-x/memory/some-rule.md"

# PLANTED POSITIVE: an `rm` of a durable record is detected and named as a REMOVAL.
_rm = scan_records([rec_bash(f"rm {_MEM}")])
check(_MEM in _rm.shell_removes, "an rm of a durable record is mined as a removal")
check(_MEM not in _rm.shell_writes, "a removal is NOT reported as a write")
_rm_out = render([rec_bash(f"rm {_MEM}")])
check("REMOVED OR MOVED AWAY" in _rm_out, "the removal reaches the reader in its own section")
check(_MEM in _rm_out, "the removed path itself is printed")

# NEGATIVE: a scratch path is not worth auditing, and must not create noise in that section.
_tmp = scan_records([rec_bash("rm /tmp/scratch.md")])
check(not _tmp.shell_removes, "a /tmp path is not reported as a durable removal")
check(_tmp.saw_shell_remove_cmd, "...but the command was still SEEN (so absence can be explained)")

# `mv <durable> <elsewhere>` leaves nothing behind, so the SOURCE is a removal.
_mv = scan_records([rec_bash(f"mv {_MEM} /tmp/elsewhere.md")])
check(_MEM in _mv.shell_removes, "mv away from a durable path is mined as a removal")

# ★ THE ABSENCE MESSAGE — three distinct states, each asserted against the other two.
# `> /tmp/note.md` is write-SHAPED and names a path, but /tmp is not a durable surface — so the
# scan knows a write happened AND knows it recognised nothing. That is exactly the blind case.
# (A path named only inside a heredoc BODY is traceless: the masking strips the body, so no write
# construct survives at all and the scan honestly falls through to the quiet message. That
# residual gap is documented in the skill, and is why the `ls -lt` cross-check is still required.)
_blind = render([rec_bash("cat > /tmp/note.md <<'EOF'\nhi\nEOF")])
_quiet = render([rec_read(_MEM)])
_rm_blind = render([rec_bash("rm /tmp/scratch.md")])

check("no path RECOGNISED" in _blind,
      "a write command naming nothing durable says NO PATH RECOGNISED, not 'nothing changed'")
check("gap in THIS scan" in _blind,
      "...and names itself as a gap in the scan rather than a fact about the session")
check("no path RECOGNISED" in _rm_blind,
      "a REMOVE command naming nothing durable also says NO PATH RECOGNISED")
check("no write or remove command ran either" in _quiet,
      "a genuinely quiet session gets the OTHER message")
check("no path RECOGNISED" not in _quiet,
      "...and is never mislabelled as a blind scan")
check("changed no tracked file" not in _blind,
      "the old unconditional 'changed no tracked file' wording is gone from the blind case")

# Found by the pre-merge dogfood: when a removal WAS recognised, the modified-section message must
# not claim the opposite — a self-contradicting digest points the reader at the wrong worry.
_rm_found = render([rec_bash(f"rm {_MEM}")])
check("nothing MODIFIED" in _rm_found,
      "a recognised removal yields 'nothing MODIFIED' rather than 'no path RECOGNISED'")
check("no path RECOGNISED" not in _rm_found,
      "...and does not contradict the REMOVED section printed right below it")

# A real modification must still suppress both empty messages entirely.
_real = render([rec_delta("/Users/x/.claude/projects/-Users-x/memory", "/t/some-rule.md")])
check("no path RECOGNISED" not in _real and "none recorded" not in _real,
      "a session with a real delta prints no absence message at all")

# --------------------------------------------------------------------------- memory-index-audit.py

print("== memory-index-audit.py ==")

MIDX = os.path.join(HERE, "..", "scripts", "memory-index-audit.py")

def run_midx(args, cwd=None):
    cmd = [sys.executable, MIDX] + args
    return subprocess.run(cmd, capture_output=True, text=True, timeout=30, cwd=cwd)

# --help exits 0 and prints usage
r = run_midx(["--help"])
eq(r.returncode, 0, "--help exits 0")
check("Usage:" in r.stdout, "--help prints usage")

# Unknown flag exits non-zero
r = run_midx(["--no-such-flag"])
eq(r.returncode, 2, "unknown flag exits 2")

# Test with a temp memory directory
import tempfile
import shutil

with tempfile.TemporaryDirectory() as td:
    mem_dir = os.path.join(td, "memory")
    os.makedirs(mem_dir)

    # Write a MEMORY.md with some entries
    idx = os.path.join(mem_dir, "MEMORY.md")
    with open(idx, "w") as f:
        f.write("- [Fact one](fact-one.md)\n")
        f.write("- [Fact two](fact-two.md)\n")
        f.write("- [Project item](project-item.md)\n")

    # Create the memory files
    for name in ["fact-one.md", "fact-two.md", "project-item.md"]:
        with open(os.path.join(mem_dir, name), "w") as f:
            f.write("---\n")
            f.write("type: reference\n")
            f.write("description: A test fact\n")
            f.write("---\n")
            f.write("Body\n")

    # Basic run
    r = run_midx(["--dir", mem_dir])
    eq(r.returncode, 0, "basic run exits 0")
    check("MEMORY.md" in r.stdout, "output mentions index")
    check("headroom" in r.stdout, "output shows headroom")

    # --json output
    r = run_midx(["--dir", mem_dir, "--json"])
    eq(r.returncode, 0, "--json exits 0")
    payload = json.loads(r.stdout)
    check("bytes" in payload, "json has bytes")
    check("entries" in payload, "json has entries")
    eq(payload["entries"], 3, "json counts 3 entries")
    check("orphans" in payload, "json has orphans")
    check("broken" in payload, "json has broken")

    # --stale-desc with a memory that has correction in body but not description
    with open(os.path.join(mem_dir, "fact-one.md"), "w") as f:
        f.write("---\n")
        f.write("type: reference\n")
        f.write("description: A test fact\n")
        f.write("---\n")
        f.write("CORRECTED: this was wrong\n")

    r = run_midx(["--dir", mem_dir, "--stale-desc"])
    eq(r.returncode, 0, "--stale-desc exits 0")
    check("fact-one.md" in r.stdout, "stale-desc flags the corrected memory")

    # --reviewed file suppresses the flag
    reviewed = os.path.join(td, "reviewed.txt")
    with open(reviewed, "w") as f:
        f.write("fact-one.md\n")

    r = run_midx(["--dir", mem_dir, "--stale-desc", "--reviewed", reviewed])
    eq(r.returncode, 0, "--reviewed exits 0")
    # The stale-desc flag should NOT appear in output (no ⚠ BODY ANNOUNCES warning)
    check("⚠ BODY ANNOUNCES" not in r.stdout, "reviewed file suppresses stale-desc flag")

    # frontmatter stale_desc_reviewed suppresses the flag (no --reviewed file needed)
    # First, RESET fact-one.md so it doesn't have CORRECTED anymore (otherwise it would still flag)
    with open(os.path.join(mem_dir, "fact-one.md"), "w") as f:
        f.write("---\n")
        f.write("type: reference\n")
        f.write("description: A test fact\n")
        f.write("---\n")
        f.write("Body\n")

    with open(os.path.join(mem_dir, "fact-two.md"), "w") as f:
        f.write("---\n")
        f.write("type: reference\n")
        f.write("description: A test fact\n")
        f.write("metadata:\n")
        f.write("  stale_desc_reviewed: reason here\n")
        f.write("---\n")
        f.write("CORRECTED: this was wrong\n")

    r = run_midx(["--dir", mem_dir, "--stale-desc"])
    eq(r.returncode, 0, "frontmatter stale_desc_reviewed exits 0")
    # The file WILL be in stdout (as a normal indexed entry), but the WARNING should not be
    check("⚠ BODY ANNOUNCES" not in r.stdout,
          "frontmatter stale_desc_reviewed suppresses stale-desc warning")

    # Orphan detection: file on disk but not in index
    with open(os.path.join(mem_dir, "orphan.md"), "w") as f:
        f.write("---\n")
        f.write("type: project\n")
        f.write("description: Orphan\n")
        f.write("---\n")

    r = run_midx(["--dir", mem_dir])
    eq(r.returncode, 1, "orphan makes exit 1")
    check("orphan.md" in r.stdout, "orphan is reported")

    # Broken link: in index but not on disk
    with open(idx, "a") as f:
        f.write("- [Broken](missing.md)\n")

    r = run_midx(["--dir", mem_dir])
    eq(r.returncode, 1, "broken link makes exit 1")
    check("missing.md" in r.stdout, "broken link is reported")

# --------------------------------------------------------------------------- chained cd resolution (the 09-24 fix)

print("== chained cd resolution ==")

# Shape 1: cd target && write (absolute cd, then relative write)
MEM = "/Users/bra0002h/.claude/projects/-Users-bra0002h/memory"
s = scan_records([rec_bash(f'cd {MEM} && cat > permission-classifier-and-allowlist.md <<"EOF"\nbody\nEOF')])
eq(s.shell_writes.get(f"{MEM}/permission-classifier-and-allowlist.md"), 1,
   "absolute cd then relative write resolves against cd target")

# Shape 2: cd a && cd b && write (chained absolute cds, then relative write)
s = scan_records([rec_bash(
    f'cd /Users/bra0002h/.claude && cp -p projects/-Users-bra0002h/memory/X ref && '
    f'cd projects/-Users-bra0002h/memory && cat > local-llm-plan-project.md <<"EOF"\nbody\nEOF'
)])
eq(s.shell_writes.get(f"{MEM}/local-llm-plan-project.md"), 1,
   "chained cds update base in order before resolving relative write")
# The bug was: this resolved against a cwd that already had the relative segment,
# producing a doubled path like /Users/bra0002h/.claude/projects/.../memory/projects/.../memory/...
check(not any(p.count("memory") > 2 for p in s.shell_writes),
      "no doubled path segments from chained cd")

# Shape 3: semicolon separator also chains cwd
s = scan_records([rec_bash(f'cd {MEM}; cat > semicolon-test.md <<"EOF"\nbody\nEOF')])
eq(s.shell_writes.get(f"{MEM}/semicolon-test.md"), 1,
   "semicolon separator chains cwd like &&")

# Shape 4: multiple cds with semicolon
s = scan_records([rec_bash(
    f'cd /Users/bra0002h/.claude; cd projects/-Users-bra0002h/memory; '
    f'cat > semicolon-chained.md <<"EOF"\nbody\nEOF'
)])
eq(s.shell_writes.get(f"{MEM}/semicolon-chained.md"), 1,
   "chained semicolon cds update base in order")

# Shape 5: relative cd after absolute cd
s = scan_records([rec_bash(
    f'cd /Users/bra0002h/.claude && cd projects/-Users-bra0002h/memory && '
    f'cat > relative-cd.md <<"EOF"\nbody\nEOF'
)])
eq(s.shell_writes.get(f"{MEM}/relative-cd.md"), 1,
   "relative cd after absolute cd joins the base")

# Shape 6: cd with tilde
s = scan_records([rec_bash('cd ~/repo && cat > tilde-test.md <<"EOF"\nbody\nEOF')])
# The base should expand ~ to the home dir
home = os.path.expanduser("~")
eq(s.shell_writes.get(f"{home}/repo/tilde-test.md"), 1,
   "cd with tilde expands correctly")

# Shape 7: cd in subshell — we don't track subshell scope, so inner cd affects resolution
# This is a known limitation (not worth the complexity to track parens). The test documents
# current behavior: all cd commands in the probe are applied in order.
# Use a durable path (not /tmp or /var) so it passes _durable_target filter.
# The session's dominant cwd is /Users/x/repo, so the first cd /Users/bra0002h/.claude
# resets the base, then the relative cd joins it.
s = scan_records([rec_bash('cd /Users/bra0002h/.claude && (cd projects/-Users-bra0002h/memory && cat > subshell.md <<"EOF"\nbody\nEOF')])
# The probe sees both cds, so the write resolves against the inner cd target
eq(s.shell_writes.get(f"{MEM}/subshell.md"), 1,
   "all cd commands apply in order; subshell scope not tracked (known limitation)")

# --------------------------------------------------------------------------- lessons mining (--lessons)

print("== lessons mining ==")

# Test fixture with lesson signals
lesson_transcript = []
lesson_transcript.append(rec_bash('echo "start"'))

# 1. User prompt correction (last-prompt)
lesson_transcript.append({"type": "last-prompt", "timestamp": "2026-09-07T10:00:00Z",
                          "sessionId": "test-sess", "lastPrompt": "no, that's wrong, use the other approach"})

# 2. Self-correction in assistant text
lesson_transcript.append({"type": "assistant", "timestamp": "2026-09-07T10:00:01Z",
                          "sessionId": "test-sess",
                          "message": {"content": [{"type": "text", "text": "Actually, I was wrong. The correct fix is..."}]}})

# 3. Schema error
lesson_transcript.append({"type": "tool_result", "timestamp": "2026-09-07T10:00:02Z",
                          "sessionId": "test-sess",
                          "tool": "AskUserQuestion", "isError": True,
                          "error": "Expected array, got str"})

# 4. AskUserQuestion decision
lesson_transcript.append({"type": "tool_result", "timestamp": "2026-09-07T10:00:03Z",
                          "sessionId": "test-sess",
                          "tool": "AskUserQuestion",
                          "answers": {"choice": "Option A", "question": "Which approach?"}})

# 5. Retry after fail - tool_result with error then different command
lesson_transcript.append({"type": "tool_result", "timestamp": "2026-09-07T10:00:04Z",
                          "sessionId": "test-sess", "tool": "Bash", "isError": True,
                          "input": {"command": "cat file.txt"}})
lesson_transcript.append({"type": "assistant", "timestamp": "2026-09-07T10:00:05Z",
                          "sessionId": "test-sess",
                          "message": {"content": [{"type": "tool_use", "name": "Bash",
                                                  "input": {"command": "cat /path/to/file.txt"}}]}})

# 6. Negative: identical retry should NOT count
lesson_transcript.append({"type": "tool_result", "timestamp": "2026-09-07T10:00:06Z",
                          "sessionId": "test-sess", "tool": "Bash", "isError": True,
                          "input": {"command": "rm file.txt"}})
lesson_transcript.append({"type": "assistant", "timestamp": "2026-09-07T10:00:07Z",
                          "sessionId": "test-sess",
                          "message": {"content": [{"type": "tool_use", "name": "Bash",
                                                  "input": {"command": "rm file.txt"}}]}})

# 7. Negative: user prompt with "no" inside code span should NOT count
lesson_transcript.append({"type": "last-prompt", "timestamp": "2026-09-07T10:00:08Z",
                          "sessionId": "test-sess",
                          "lastPrompt": "the code says `no` in the condition"})

# 8. 0.8.2 precision: the real schema-error shape (an errored tool_result block inside a user
# record) must count; everything else that merely MENTIONS "schema" must not. Each negative is a
# false-positive shape measured on a real session (24/24 schema-errors were noise, 2026-09-30).
lesson_transcript.append({"type": "user", "timestamp": "2026-09-07T10:00:09Z", "sessionId": "test-sess",
    "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "is_error": True,
        "content": "<tool_use_error>InputValidationError: Read failed due to the following issue:\n"
                   "The parameter `offset` type is expected as `number` but provided as `unknown`</tool_use_error>"}]}})
lesson_transcript.append({"type": "attachment", "timestamp": "2026-09-07T10:00:10Z", "sessionId": "test-sess",
    "attachment": {"type": "hook_success", "content": "NEG-HOOK tool-schema discipline reminder"}})
lesson_transcript.append({"type": "assistant", "timestamp": "2026-09-07T10:00:11Z", "sessionId": "test-sess",
    "message": {"content": [{"type": "text", "text": "NEG-PROSE the schema-error hits are false positives"}]}})
lesson_transcript.append({"type": "assistant", "timestamp": "2026-09-07T10:00:12Z", "sessionId": "test-sess",
    "message": {"content": [{"type": "tool_use", "name": "Edit",
        "input": {"file_path": "/tmp/x.md", "old_string": "NEG-EDIT schema", "new_string": "y"}}]}})
lesson_transcript.append({"type": "user", "timestamp": "2026-09-07T10:00:13Z", "sessionId": "test-sess",
    "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t2", "is_error": True,
        "content": "Exit code 1\nNEG-EXIT description: the schema of the index"}]}})
lesson_transcript.append({"type": "user", "timestamp": "2026-09-07T10:00:14Z", "sessionId": "test-sess",
    "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t3",
        "content": "NEG-OK a file that discusses schema validation error handling"}]}})
# 13. 0.17.x (obs 0130 instance): built-in tool schema violations — "Invalid <param> parameter:"
#     (Read pages=) and "`a` and `b` are required when" (ScheduleWakeup) — must count; an
#     application usage error that merely SAYS "required when" must not.
lesson_transcript.append({"type": "user", "timestamp": "2026-12-20T12:00:00Z", "sessionId": "test-sess",
    "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t4", "is_error": True,
        "content": "Invalid pages parameter: \"false\". Give one page (\"3\") or one range (\"1-5\"), not a list."}]}})
lesson_transcript.append({"type": "user", "timestamp": "2026-12-20T12:00:01Z", "sessionId": "test-sess",
    "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t5", "is_error": True,
        "content": "`delaySeconds` and `reason` are required when `stop` is not true."}]}})
lesson_transcript.append({"type": "user", "timestamp": "2026-12-20T12:00:02Z", "sessionId": "test-sess",
    "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t6", "is_error": True,
        "content": "Exit code 2\nNEG-USAGE option --budget is required when --dry-run is set"}]}})
# 9. The same prompt re-recorded by several later last-prompt lines is ONE correction.
for i in range(3):
    lesson_transcript.append({"type": "last-prompt", "timestamp": f"2026-09-07T10:00:2{i}Z",
                              "sessionId": "test-sess", "lastPrompt": "DUP-PROMPT actually, try a middle road"})
# 10. 0.13.6 (obs 0083): a mid-turn queue-operation ENQUEUE is a user turn; its remove twin
#     carries the same content and must NOT double-count.
lesson_transcript.append({"type": "queue-operation", "operation": "enqueue",
    "timestamp": "2026-09-07T10:01:00Z", "sessionId": "test-sess",
    "content": "QOP-ADVICE check-code should not rely on users knowing the verb lint in its description"})
lesson_transcript.append({"type": "queue-operation", "operation": "remove",
    "timestamp": "2026-09-07T10:01:01Z", "sessionId": "test-sess",
    "content": "QOP-ADVICE check-code should not rely on users knowing the verb lint in its description",
    "reason": "absorbed_mid_turn"})
# 11. 0.13.6: a raw user record AND its truncated last-prompt twin are ONE correction — the
#     harness re-records lastPrompt cut to ~200 chars with an ellipsis, so the dedupe key is
#     the 160-char prefix, not the whole text.
_user_clarity = ("USER-CLARITY I'm sorry what exactly are we talking about here? please inform me. "
                 "this padding pushes the message past the harness's re-recorded truncation point, "
                 "so the twin below really is a prefix of this text and not a separate message")
lesson_transcript.append({"type": "user", "timestamp": "2026-09-07T10:01:02Z", "sessionId": "test-sess",
    "message": {"role": "user", "content": _user_clarity}})
lesson_transcript.append({"type": "last-prompt", "timestamp": "2026-09-07T10:01:03Z",
    "sessionId": "test-sess", "lastPrompt": _user_clarity[:200] + "…"})
# 12. 0.13.10 (obs 0084): the advice shapes that were MISSED on session 4bc80515
lesson_transcript.append({"type": "queue-operation", "operation": "enqueue",
    "timestamp": "2026-09-07T10:02:00Z", "sessionId": "test-sess",
    "content": "QOP-IGNORE any pre-existing test failure can not be ignored — it has to be resolved before the release"})
lesson_transcript.append({"type": "queue-operation", "operation": "enqueue",
    "timestamp": "2026-09-07T10:02:01Z", "sessionId": "test-sess",
    "content": "QOP-SURVIVE cross-references we put there for a reason should survive"})

# unit: the pool reads exactly three record shapes, and only the text blocks of a user record
eq(A._record_user_text({"type": "queue-operation", "operation": "enqueue", "content": "x"}), "x",
   "_record_user_text reads a queue-operation enqueue")
eq(A._record_user_text({"type": "queue-operation", "operation": "remove", "content": "x"}), "",
   "_record_user_text ignores the queue-operation remove twin")
eq(A._record_user_text({"type": "user", "message": {"content": [
    {"type": "tool_result", "is_error": True, "content": "boom"},
    {"type": "text", "text": "hello"}]}}), "hello",
   "_record_user_text reads only the text blocks of a user record, not its tool results")

r = run_midx(["--dir", "/nonexistent"])  # Just to have MIDX defined, not actually used
MIDX = os.path.join(HERE, "..", "scripts", "audit-scan.py")

def run_audit(args):
    cmd = [sys.executable, MIDX] + args
    return subprocess.run(cmd, capture_output=True, text=True, timeout=30)

with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as fh:
    for r in lesson_transcript:
        fh.write(json.dumps(r) + "\n")
    lesson_path = fh.name

try:
    r = run_audit([lesson_path, "--lessons"])
    eq(r.returncode, 0, "--lessons exits 0")
    check("LESSON CANDIDATES" in r.stdout, "output has LESSON CANDIDATES header")
    check("correction" in r.stdout.lower(), "shows corrections")
    check("self-correction" in r.stdout.lower(), "shows self-corrections")
    check("schema-error" in r.stdout.lower(), "shows schema errors")
    check("decision" in r.stdout.lower(), "shows decisions")
    check("retry-after-fail" in r.stdout.lower(), "shows retry-after-fail")
    # Check summary line format
    check("lessons:" in r.stdout, "has summary line with 'lessons:'")
    # Check identical retry NOT counted (6th test - should not appear as retry)
    # Check code-span "no" NOT counted as correction (7th test)
    check("the code says `no`" not in r.stdout, "code-span 'no' not flagged as correction")
    check("InputValidationError" in r.stdout, "real InputValidationError tool_result counts as schema-error")
    for neg in ("NEG-HOOK", "NEG-PROSE", "NEG-EDIT", "NEG-EXIT", "NEG-OK", "NEG-USAGE"):
        check(neg not in r.stdout, f"{neg}: a mere mention of 'schema' is not a schema-error")
    eq(r.stdout.count("DUP-PROMPT"), 1, "a prompt re-recorded 3x is listed once")
    check("4 schema-errors" in r.stdout, "exactly the 4 genuine schema errors are counted (2 harness built-in-tool shapes added)")
    check("QOP-ADVICE" in r.stdout, "0.13.6: a mid-turn queue-operation enqueue is read as a user turn")
    eq(r.stdout.count("QOP-ADVICE"), 1, "0.13.6: the queue-operation remove twin does not double-count")
    eq(r.stdout.count("USER-CLARITY"), 1, "0.13.6: a user record and its truncated last-prompt twin count once")
    check("3 corrections" in r.stdout and "3 queued-prompt" in r.stdout,
          "obs 0102: 6 prompts = 3 corrections + 3 queued-prompt (queue-op bucketed, not counted)")
    check("QOP-IGNORE" in r.stdout, "0.13.10 (obs 0084): 'can not be ignored / has to be resolved' fires")
    check("QOP-SURVIVE" in r.stdout, "0.13.10 (obs 0084): 'should survive' fires")
finally:
    os.unlink(lesson_path)

# --------------------------------------------------------------------------- 0.16.3 durable-write class
print("== 0.16.3: durable-surface writes become lesson candidates (recall-gap fix, session 98312927) ==")
dw_transcript = [
    {"type": "assistant", "timestamp": "2026-12-14T20:00:00Z", "sessionId": "dw-sess",
     "message": {"content": [{"type": "tool_use", "id": "d1", "name": "Edit",
         "input": {"file_path": "/home/fixture/.claude/projects/p/memory/probe-memory.md",
                   "old_string": "old body", "new_string": "DW-MEM lesson text"}}]}},
    {"type": "assistant", "timestamp": "2026-12-14T20:00:01Z", "sessionId": "dw-sess",
     "message": {"content": [{"type": "tool_use", "id": "d2", "name": "Bash",
         "input": {"command": "waypoints.py add \"DW-WP title\" --point \"pt\""}}]}},
    {"type": "assistant", "timestamp": "2026-12-14T20:00:02Z", "sessionId": "dw-sess",
     "message": {"content": [{"type": "tool_use", "id": "d3", "name": "Read",
         "input": {"file_path": "/home/fixture/.claude/projects/p/memory/probe-memory.md"}}]}},
    {"type": "assistant", "timestamp": "2026-12-14T20:00:03Z", "sessionId": "dw-sess",
     "message": {"content": [{"type": "tool_use", "id": "d4", "name": "Bash",
         "input": {"command": "waypoints.py list --waiting"}}]}},
]
with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as fh:
    for r in dw_transcript:
        fh.write(json.dumps(r) + "\n")
    dw_path = fh.name
try:
    r = run_audit([dw_path, "--lessons"])
    eq(r.returncode, 0, "durable-write transcript --lessons exits 0")
    check("[DURABLE-WRITE]" in r.stdout, "durable writes print a [DURABLE-WRITE] section")
    check("DW-MEM" in r.stdout, "the memory Edit surfaces as a candidate excerpt")
    check("DW-WP" in r.stdout, "the waypoints.py add Bash call surfaces as a candidate excerpt")
    check("2 durable-writes" in r.stdout, "exactly the 2 writes are counted as durable-write")
    check("list --waiting" not in r.stdout, "a read-only waypoints.py subcommand is not a write")
    check("RECALL GAP" not in r.stdout, "writes that became candidates no longer raise a recall gap")
finally:
    os.unlink(dw_path)

# 0.16.4: the excerpt carries the WRITTEN text for every write tool (Write=content,
# MultiEdit=edits[].new_string), so a harvester can tell "already recorded" without --quote.
print("== 0.16.4: durable-write excerpts carry the written text (Write, MultiEdit) ==")
_mem = "/home/fixture/.claude/projects/p/memory/"
dw2 = [
    {"type": "assistant", "timestamp": "2026-12-14T20:00:00Z", "sessionId": "dw2",
     "message": {"content": [{"type": "tool_use", "id": "w1", "name": "Write",
         "input": {"file_path": _mem + "write-probe.md", "content": "DW-WRITE-BODY lesson"}}]}},
    {"type": "assistant", "timestamp": "2026-12-14T20:00:01Z", "sessionId": "dw2",
     "message": {"content": [{"type": "tool_use", "id": "w2", "name": "MultiEdit",
         "input": {"file_path": _mem + "multi-probe.md",
                   "edits": [{"old_string": "a", "new_string": "DW-MULTI-ONE"},
                             {"old_string": "b", "new_string": "DW-MULTI-TWO"}]}}]}},
]
with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as fh:
    for r_ in dw2:
        fh.write(json.dumps(r_) + "\n")
    dw2_path = fh.name
try:
    r = run_audit([dw2_path, "--lessons"])
    check("DW-WRITE-BODY" in r.stdout, "a Write's content appears in the durable-write excerpt")
    check("DW-MULTI-ONE" in r.stdout and "DW-MULTI-TWO" in r.stdout,
          "a MultiEdit's new_strings appear in the durable-write excerpt")
    check("2 durable-writes" in r.stdout, "both writes are counted")
finally:
    os.unlink(dw2_path)

# --------------------------------------------------------------------------- 0.12.1 precision (obs 0038)
print("== 0.12.1: a self-correction needs an OWNED failure + a reversal, not one token ==")
# MEASURED 2026-10-24 (obs 0038): 13/13 "self-corrections" in one session were the agent's
# routine outcome prose — "★ Insight" markers, "Committed with the corrected trailer",
# "Mutation verified properly" — while the real corrections hid among them, indistinguishable.
# One reversal token alone ("corrected", "turned out") fires on outcome reports; require an
# OWNED failure (my/our/I + wrong|mistake|conflat|fell into|misread, in one span) AND a
# reversal signal in the same text. Precision over recall: the harvest reads anchors by hand,
# so a missed odd phrasing costs one glance, while a false positive costs a category's trust.
SC_PATH_TMP = None
sc_transcript = []
sc_transcript.append({"type": "assistant", "timestamp": "2026-09-07T11:00:00Z", "sessionId": "sc-sess",
    "message": {"content": [{"type": "text",
        "text": "POS-OWNED But my 'no ledger write' reasoning was wrong: the local gate runs "
                "before the cost-null guard, so the write guard passed."}]}})
sc_transcript.append({"type": "assistant", "timestamp": "2026-09-07T11:00:01Z", "sessionId": "sc-sess",
    "message": {"content": [{"type": "text",
        "text": "POS-CONFLAT I conflated the two stores — the balance lives on the order, "
                "not the customer."}]}})
sc_transcript.append({"type": "assistant", "timestamp": "2026-09-07T11:00:02Z", "sessionId": "sc-sess",
    "message": {"content": [{"type": "text",
        "text": "POS-EXPECT my expectation was wrong; the fixture already includes the catch-all."}]}})
sc_transcript.append({"type": "assistant", "timestamp": "2026-09-07T11:00:03Z", "sessionId": "sc-sess",
    "message": {"content": [{"type": "text",
        "text": "NEG-TRAILER Committed with the corrected trailer and pushed."}]}})
sc_transcript.append({"type": "assistant", "timestamp": "2026-09-07T11:00:04Z", "sessionId": "sc-sess",
    "message": {"content": [{"type": "text",
        "text": "NEG-TURNEDOUT It turned out the deploy was already live."}]}})
sc_transcript.append({"type": "assistant", "timestamp": "2026-09-07T11:00:05Z", "sessionId": "sc-sess",
    "message": {"content": [{"type": "text",
        "text": "NEG-VERIFIED Mutation verified properly; the cmp check confirmed it applied."}]}})
sc_transcript.append({"type": "assistant", "timestamp": "2026-09-07T11:00:06Z", "sessionId": "sc-sess",
    "message": {"content": [{"type": "text",
        "text": "NEG-RECONCILES Everything reconciles now — the store is clean."}]}})

with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as fh:
    for r in sc_transcript:
        fh.write(json.dumps(r) + "\n")
    sc_path = fh.name

try:
    r = run_audit([sc_path, "--lessons"])
    eq(r.returncode, 0, "0.12.1 --lessons exits 0")
    for pos in ("POS-OWNED", "POS-CONFLAT", "POS-EXPECT"):
        check(pos in r.stdout, f"{pos}: an owned failure + reversal still counts as self-correction")
    for neg in ("NEG-TRAILER", "NEG-TURNEDOUT", "NEG-VERIFIED", "NEG-RECONCILES"):
        check(neg not in r.stdout, f"{neg}: outcome prose with one reversal token is not a self-correction")
finally:
    os.unlink(sc_path)

# --------------------------------------------------------------------------- repo tracking (Task 1: --repos-only)
print("== repo tracking (cd, git -C) ==")

# RF1: git -C counts the target repo
s = scan_records([
    rec_bash("cd /tmp/rf-a && git commit -m x"),
    rec_bash("git -C /tmp/rf-b status"),
    rec_bash("echo hi"),
])
# Repos are tracked in s.repos (not s.files which is for file-history deltas)
# canon handles /private/tmp on macOS
check(any("/rf-a" in p for p in s.repos), "cd X && git … counts X as touched")
check(any("/rf-b" in p for p in s.repos), "RF1: git -C X counts X as touched")
eq(len([p for p in s.repos if "/rf-" in p]), 2, "a non-git command adds no repo")

# Verify repos are tracked via the new mechanism
# The scan should record repos from cd and git -C commands
print("== repo tracking tests added ==")

# ------------------------------------------- writes from INSIDE an interpreter heredoc body (0.11.0)
print("== heredoc-body writes: python3 - <<PY whose body writes a durable file ==")
# MEASURED 2026-09-11: one session reported 4 durable records of 16 changed, another listed zero
# memory files while two had been rewritten — every miss was a write CALL inside a heredoc body.
HD_POS = [
    (f"cd {MEM} && python3 - <<'PY'\np='cost-tracker-project.md'\ns=open(p).read()\n"
     f"open(p,'w').write(s)\nPY", f"{MEM}/cost-tracker-project.md", "open(var,'w') after cd"),
    ("cd /Users/x/repo && python3 - <<'PY'\nimport pathlib\np = pathlib.Path(\"CHANGELOG.md\")"
     "; s = p.read_text()\np.write_text(s)\nPY", "/Users/x/repo/CHANGELOG.md", "Path().write_text"),
    ("cd ~ && python3 - <<'PY'\np=\".claude/CLAUDE.md\"; s=open(p).read()\n"
     "open(p,\"w\").write(s)\nPY", os.path.expanduser("~/.claude/CLAUDE.md"),
     "semicolon one-liner, relative to cd ~"),
    (f"python3 - <<'PY'\nimport pathlib\nM = '{MEM}'\nmp = pathlib.Path(M) / 'MEMORY.md'\n"
     "mp.write_text('x')\nPY", f"{MEM}/MEMORY.md", "Path(var) / literal"),
    (f"python3 <<'EOF'\nopen('{MEM}/z.md', 'a').write('x')\nEOF", f"{MEM}/z.md",
     "open(literal,'a')"),
    (f"python3 - <<'PY'\nimport os\nos.replace('/tmp/t', '{MEM}/r.md')\nPY", f"{MEM}/r.md",
     "os.replace onto a record"),
]
for cmd, want, label in HD_POS:
    got = scan_records([rec_bash(cmd)]).heredoc_writes
    check(os.path.normpath(want) in got, f"heredoc write fires: {label}", f"got={list(got)}")

print("== heredoc-body negatives: a body that only NAMES a path must stay quiet ==")
HD_NEG = [
    (f"python3 - <<'PY'\nprint(open('{MEM}/a.md').read())\nPY", "a READ is not a write"),
    (f"python3 - <<'PY'\np='{MEM}/a.md'\ns=open(p).read()\nprint(len(s))\nPY",
     "a path bound to a variable but never written"),
    (f"python3 - <<'PY'\nimport json\nrecs = [\"cat > {MEM}/x.md\"]\n"
     "open('/tmp/fx.jsonl','w').write(json.dumps(recs))\nPY",
     "a durable path inside FIXTURE data, while the real write goes to /tmp"),
    (f"python3 - <<'PY'\ns = '''\nopen('{MEM}/q.md','w')\n'''\nprint(s)\nPY",
     "a write call quoted inside a triple-quoted string"),
    (f"python3 - <<'PY'\n# open('{MEM}/c.md','w')\nprint(1)\nPY", "a write call in a comment"),
    (f"python3 - <<'PY'\np='{MEM}/a.md'\np = 'other'\nopen(p,'w')\nPY",
     "a rebound variable no longer points at the record"),
    (f"python3 - <<'PY'\nout = cfg.get('{MEM}/a.md')\nopen(out,'w')\nPY",
     "a call on an unknown name (cfg.get) does not bind its result to a path"),
    (f"cat > /tmp/patch.py <<'PY'\nopen('{MEM}/a.md','w')\nPY",
     "a script WRITTEN to /tmp is not run — not an interpreter heredoc"),
]
for cmd, label in HD_NEG:
    got = scan_records([rec_bash(cmd)]).heredoc_writes
    check(not got, f"heredoc write quiet: {label}", f"got={list(got)}")

_hd = render([rec_bash(f"python3 - <<'PY'\nopen('{MEM}/hd.md','w').write('x')\nPY")])
check(f"{MEM}/hd.md" in _hd and "inside a heredoc body" in _hd,
      "the digest lists a heredoc-body write, tagged as such")
_hd_both = render([rec_bash(f"python3 - <<'PY'\nopen('{MEM}/both2.md','w')\nPY"),
                   rec_delta(MEM, "both2.md")])
check(_hd_both.count(f"{MEM}/both2.md") == 1,
      "a heredoc write with a delta record is not double-reported")

# --------------------------------------------------------------------------- self-test (obs 0050)

r = subprocess.run([sys.executable, SCRIPT, "--self-test"],
                   capture_output=True, text=True, timeout=120)
eq(r.returncode, 0, "--self-test exits 0")
check("self-test" in (r.stdout + r.stderr).lower(), "the self-test output names itself",
      (r.stdout + r.stderr)[-300:])
# 0.13.6 (obs 0083): the corpus must fire ALL reported classes — text lines plus the
# lessons-scenarios/*.jsonl record scenarios — or a zero in an uncovered class would print
# as a real 0 in --lessons. 0.13.13: six classes (guard-block added); 0.16.3: seven (durable-write).
check("7 classes" in (r.stdout + r.stderr), "--self-test fires across all 7 reported classes",
      (r.stdout + r.stderr)[-300:])
for cls in ("correction", "retry-after-fail", "decision", "self-correction", "schema-error",
            "guard-block", "durable-write"):
    check(cls in (r.stdout + r.stderr), f"--self-test names the certified {cls} class",
          (r.stdout + r.stderr)[-300:])

# --------------------------------------------------------------------------- 0.13.6 UNKNOWN zeros (obs 0083/0050)
print("== 0.13.6: a zero in a class the self-test corpus cannot fire prints UNKNOWN, not 0 ==")
with tempfile.TemporaryDirectory() as td:
    bare = os.path.join(td, "scripts", "audit-scan.py")   # no tests/fixtures beside it
    os.makedirs(os.path.dirname(bare))
    shutil.copy(SCRIPT, bare)
    mini = os.path.join(td, "mini.jsonl")
    with open(mini, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"type": "last-prompt", "timestamp": "2026-09-07T12:00:00Z",
                             "sessionId": "s",
                             "lastPrompt": "no, that is wrong, use the other flag"}) + "\n")
    r = subprocess.run([sys.executable, bare, mini, "--lessons"],
                       capture_output=True, text=True, timeout=30)
    eq(r.returncode, 0, "a corpus-less copy of the scanner still runs --lessons")
    check("UNKNOWN retries" in r.stdout and "UNKNOWN schema-errors" in r.stdout,
          "with no corpus beside it, zero classes print UNKNOWN", r.stdout[-300:])
    r = run_audit([mini, "--lessons"])
    check("0 retries" in r.stdout and "UNKNOWN" not in r.stdout,
          "with the corpus present the same zeros are certified real zeros", r.stdout[-300:])

# --------------------------------------------------------------------------- 0.13.13 Task 1: REAL record shape
print("== 0.13.13 Task 1: tool_result BLOCKS inside user records (real transcripts have 0 top-level tool_result records) ==")

def tu(tid, name, inp, n):
    return {"type": "assistant", "timestamp": f"2026-11-09T03:00:{n:02d}Z", "sessionId": "t1",
            "message": {"content": [{"type": "tool_use", "id": tid, "name": name, "input": inp}]}}

def tr_block(tid, content, err=False, n=0):
    blk = {"type": "tool_result", "tool_use_id": tid, "content": content}
    if err:
        blk["is_error"] = True
    return {"type": "user", "timestamp": f"2026-11-09T03:01:{n:02d}Z", "sessionId": "t1",
            "message": {"role": "user", "content": [blk]}}

def cands(recs):
    # _extract_lesson_candidates re-reads scan.path, so the temp file must outlive the Scan —
    # scan_records() unlinks too early for this use.
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as fh:
        for r in recs:
            fh.write(json.dumps(r) + "\n")
        path = fh.name
    try:
        return A._extract_lesson_candidates(A.Scan(path).run())
    finally:
        os.unlink(path)

# POS: errored block result paired to its tool_use, then a DIFFERENT command on the same
# git subcommand target within the next 3 tool calls -> retry-after-fail at the retry's line
recs = [tu("a", "Bash", {"command": "git commit -m wip"}, 0),
        tr_block("a", "Exit code 1\nnothing staged for commit", True, 0),
        tu("b", "Bash", {"command": "git commit -m wip -- src/x.py"}, 1)]
c = cands(recs)
check("retry-after-fail" in [x["type"] for x in c],
      "block-shape: failed tool_result + different command on same git subcommand fires retry-after-fail",
      f"got={[x['type'] for x in c]}")
eq([x["line"] for x in c if x["type"] == "retry-after-fail"], [3],
   "the retry candidate points at the RETRYING call's line, not the failure's")

# NEG: failed call followed by an UNRELATED target stays silent
recs = [tu("a", "Bash", {"command": "git commit -m wip"}, 0),
        tr_block("a", "Exit code 1\nnothing staged", True, 0),
        tu("b", "Bash", {"command": "ls -la"}, 1)]
check("retry-after-fail" not in [x["type"] for x in cands(recs)],
      "block-shape MUSTNOT: a failed call followed by an unrelated call stays silent")

# NEG: the SAME command repeated is not a retry
recs = [tu("a", "Bash", {"command": "git commit -m wip"}, 0),
        tr_block("a", "Exit code 1\nnothing staged", True, 0),
        tu("b", "Bash", {"command": "git commit -m wip"}, 1)]
check("retry-after-fail" not in [x["type"] for x in cands(recs)],
      "block-shape MUSTNOT: an identical repeated command is not a retry")

# window: the retry must land within the next 3 tool calls (3rd call fires, 4th does not)
recs = [tu("a", "Bash", {"command": "git commit -m wip"}, 0),
        tr_block("a", "Exit code 1", True, 0),
        tu("b", "Bash", {"command": "ls"}, 1), tu("c", "Bash", {"command": "pwd"}, 2),
        tu("d", "Bash", {"command": "git commit -m wip -- src/y.py"}, 3)]
check("retry-after-fail" in [x["type"] for x in cands(recs)],
      "block-shape: a retry on the 3rd following tool call still fires")
recs = [tu("a", "Bash", {"command": "git commit -m wip"}, 0),
        tr_block("a", "Exit code 1", True, 0),
        tu("b", "Bash", {"command": "ls"}, 1), tu("c", "Bash", {"command": "pwd"}, 2),
        tu("d", "Bash", {"command": "cat f"}, 3),
        tu("e", "Bash", {"command": "git commit -m wip -- src/y.py"}, 4)]
check("retry-after-fail" not in [x["type"] for x in cands(recs)],
      "block-shape MUSTNOT: a retry on the 4th following tool call is outside the window")

# POS: an answered AskUserQuestion in the REAL shape (user record's toolUseResult) -> decision
recs = [tu("q1", "AskUserQuestion", {"questions": [{"question": "Which approach?",
                                                      "options": [{"label": "Option A"}, {"label": "Option B"}]}]}, 0),
        {"type": "user", "timestamp": "2026-11-09T03:02:00Z", "sessionId": "t1",
         "message": {"role": "user", "content": [
             {"type": "tool_result", "tool_use_id": "q1", "content": "Your questions have been answered."}]},
         "toolUseResult": {"questions": [{"question": "Which approach?"}],
                           "answers": {"Which approach?": "Option A"}, "annotations": {}}}]
c = cands(recs)
check("decision" in [x["type"] for x in c],
      "block-shape: toolUseResult.answers on the user record fire decision",
      f"got={[x['type'] for x in c]}")
check(any("Option A" in x["excerpt"] for x in c if x["type"] == "decision"),
      "the decision excerpt names the chosen answer")

# NEG: an errored block whose tool_use_id is unknown must not crash or fire
recs = [tr_block("ghost", "boom", True, 0)]
c = cands(recs)
check(c == [], "an errored tool_result block with no matching tool_use is ignored, not a crash",
      f"got={c}")

# --------------------------------------------------------------------------- 0.13.13 Task 2: answers + notes are user text
print("== 0.13.13 Task 2: AskUserQuestion answers AND annotation notes enter the correction pool ==")

def tr_answers(tid, answers, annotations, n=0):
    return {"type": "user", "timestamp": f"2026-11-09T03:02:{n:02d}Z", "sessionId": "t2",
            "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": tid, "content": "Your questions have been answered."}]},
            "toolUseResult": {"questions": [{"question": "Q?"}], "answers": answers,
                              "annotations": annotations}}

# unit: _answer_texts shape handling
eq(A._answer_texts({"toolUseResult": {"answers": {"Q?": "Option A"},
                                       "annotations": {"Q?": {"notes": "note text", "preview": "UI"}}}}),
   ["Option A", "note text"], "_answer_texts reads answers values + annotation notes (not preview)")
eq(A._answer_texts({"toolUseResult": {"answers": ["Option A"], "annotations": {"Q?": "bare string"}}}),
   ["Option A", "bare string"], "_answer_texts handles list answers and bare-string annotations")
eq(A._answer_texts({"toolUseResult": {"answers": {}, "annotations": {}}}), [],
   "_answer_texts: empty answers/annotations -> []")
eq(A._answer_texts({"type": "user", "message": {"content": "hi"}}), [],
   "_answer_texts: no toolUseResult -> []")

# POS: a correction living in an answer's NOTES fires correction (and the decision fires too)
recs = [tu("q1", "AskUserQuestion", {"questions": [{"question": "Do those have menus?"}]}, 0),
        tr_answers("q1", {"Do those have menus?": "No"},
                   {"Do those have menus?": {"notes": "look again, several of those do have interactive menus"}})]
c = cands(recs)
check(any(x["type"] == "correction" and x["category"] == "answer-note" for x in c),
      "Task 2: a correction in an answer's notes fires a correction candidate",
      f"got={[(x['type'], x['category']) for x in c]}")
check(any(x["type"] == "decision" for x in c), "Task 2: the same record still fires the decision")

# NEG: a plain option pick is a decision only, never a correction
recs = [tu("q2", "AskUserQuestion", {"questions": [{"question": "Q?"}]}, 0),
        tr_answers("q2", {"Q?": "Option A"}, {})]
c = cands(recs)
check(any(x["type"] == "decision" for x in c), "Task 2 MUST: plain pick fires decision")
check(not any(x["type"] == "correction" for x in c),
      "Task 2 MUSTNOT: a plain option pick fires NO correction", f"got={[x['type'] for x in c]}")

# NEG: a neutral note fires nothing
recs = [tu("q3", "AskUserQuestion", {"questions": [{"question": "Q?"}]}, 0),
        tr_answers("q3", {"Q?": "Option A"}, {"Q?": {"notes": "fine, go ahead with that"}})]
c = cands(recs)
check(not any(x["type"] == "correction" for x in c),
      "Task 2 MUSTNOT: a neutral note fires no correction", f"got={[x['type'] for x in c]}")

# --------------------------------------------------------------------------- 0.13.13 Task 3: precision
print("== 0.13.13 Task 3: skill bodies, pasted output, self-quotation (0070), partial agreement (0087) ==")

def lp(text, n=0):
    return {"type": "last-prompt", "timestamp": f"2026-11-09T03:03:{n:02d}Z", "sessionId": "t3",
            "lastPrompt": text}

def qop(text, n=0):
    return {"type": "queue-operation", "operation": "enqueue",
            "timestamp": f"2026-11-09T03:04:{n:02d}Z", "sessionId": "t3", "content": text}

# NEG 0098: a skill-injection body is not a correction even with advice words inside
recs = [lp("Base directory for this skill: /x/skills/foo\nwe need to make sure the test fires first")]
check(not any(x["type"] == "correction" for x in cands(recs)),
      "Task 3 MUSTNOT (0098): a skill body ('Base directory for this skill:') is never a correction",
      f"got={[x['type'] for x in cands(recs)]}")

# NEG 0098: a mostly-pasted turn (>=60% indented/box-drawn non-empty lines) is not a correction
pasted = "no, that output was wrong\n  ⏺ Edit a.py\n  ✻ Compiling\n  ─────────\n  ❯ done\nplain line"
recs = [lp(pasted)]
check(not any(x["type"] == "correction" for x in cands(recs)),
      "Task 3 MUSTNOT (0098): a turn that is >=60% pasted harness output is not a correction")
# control: the SAME leading correction in a mostly-plain turn still fires
recs = [lp("no, that output was wrong\nplain one\nplain two\nplain three\nplain four")]
check(any(x["type"] == "correction" for x in cands(recs)),
      "Task 3 control: the same correction word in a mostly-plain turn still fires")

# NEG 0070: harvester self-quotation (re.compile( or a _LESSON_ identifier) is not a correction
recs = [lp("no wait, the _LESSON_ADVICE pattern is built with re.compile( inside the harvester")]
check(not any(x["type"] == "correction" for x in cands(recs)),
      "Task 3 MUSTNOT (0070): a record naming re.compile( or _LESSON_* is not a correction")

# POS 0087: partial-agreement shapes fire
for i, text in enumerate(["I agree with everything except the retention window",
                          "except for the changelog, the release notes are ready",
                          "I'd much rather we kept the old flag name"]):
    check(any(x["type"] == "correction" for x in cands([qop(text, i)])),
          f"Task 3 (0087): partial agreement fires: {text[:45]!r}")

# unit: the gate helpers
eq(A._is_pasted_output("no, wrong\n  ⏺ a\n  ✻ b\n  ─ c"), True, "pasted: 3/4 box/indented lines -> True")
eq(A._is_pasted_output("no, wrong\nplain\nplain\nplain"), False, "pasted: 0/4 -> False")
eq(A._is_pasted_output(""), False, "pasted: empty -> False")
eq(A._is_skill_injection("Base directory for this skill: /x"), True, "skill-injection prefix detected")
eq(A._is_skill_injection("the base directory for this skill is documented"), False,
   "no false skill-injection on prose")

# --------------------------------------------------------------------------- 0.13.13 Task 4: guard-block
print("== 0.13.13 Task 4: hook/permission denials surface as guard-block candidates ==")

# POS: a PreToolUse hook BLOCK inside a tool_result block (real shape, af94571f line 95)
recs = [tu("g1", "Bash", {"command": "git branch -D unmerged"}, 0),
        {"type": "user", "timestamp": "2026-11-09T03:05:00Z", "sessionId": "t4",
         "toolDenialKind": "permission-rule",
         "message": {"role": "user", "content": [
             {"type": "tool_result", "tool_use_id": "g1", "is_error": True,
              "content": "PreToolUse:Bash hook error: watch-your-step: BLOCKED — this branch deletion would leave commits unreachable"}]}}]
c = cands(recs)
check([x["type"] for x in c].count("guard-block") == 1,
      "Task 4: a hook BLOCK in a tool_result block fires guard-block exactly once (text + field dedupe)",
      f"got={[x['type'] for x in c]}")

# POS: a permission-rule denial record whose result text does not match the patterns
recs = [{"type": "user", "timestamp": "2026-11-09T03:05:01Z", "sessionId": "t4",
         "toolDenialKind": "permission-rule", "toolName": "Bash",
         "message": {"role": "user", "content": [
             {"type": "tool_result", "tool_use_id": "zz", "is_error": True, "content": "denied"}]}}]
c = cands(recs)
check(any(x["type"] == "guard-block" for x in c),
      "Task 4: a permission-rule denial record fires guard-block even without pattern text")

# NEG: user-rejected is the user's own choice, not a guard lesson
recs = [{"type": "user", "timestamp": "2026-11-09T03:05:02Z", "sessionId": "t4",
         "toolDenialKind": "user-rejected",
         "message": {"role": "user", "content": [
             {"type": "tool_result", "tool_use_id": "zz2", "is_error": True, "content": "denied"}]}}]
check(not any(x["type"] == "guard-block" for x in cands(recs)),
      "Task 4 MUSTNOT: user-rejected is not a guard-block")

# NEG: the word BLOCKED in ASSISTANT PROSE is not a guard-block (only tool results are scanned)
recs = [{"type": "assistant", "timestamp": "2026-11-09T03:05:03Z", "sessionId": "t4",
         "message": {"content": [{"type": "text", "text": "the command was BLOCKED by the hook"}]}}]
check(not any(x["type"] == "guard-block" for x in cands(recs)),
      "Task 4 MUSTNOT: BLOCKED in assistant prose is not a guard-block")

# NEG: an ordinary successful tool result is not a guard-block
recs = [tu("ok1", "Bash", {"command": "ls"}, 1),
        tr_block("ok1", "file1\nfile2", False, 1)]
check(not any(x["type"] == "guard-block" for x in cands(recs)),
      "Task 4 MUSTNOT: a clean tool_result is not a guard-block")

# NEG: a NON-errored result that merely quotes denial wording (a Read of a playbook
# documenting the BLOCKED word — af94571f lines 124/331) is not a guard-block
recs = [tu("rd1", "Read", {"file_path": "/x/playbook.md"}, 2),
        tr_block("rd1", "the watch-your-step hook prints BLOCKED when it stops a command", False, 2)]
check(not any(x["type"] == "guard-block" for x in cands(recs)),
      "Task 4 MUSTNOT: a non-errored result quoting 'BLOCKED' is not a guard-block")

# POS legacy: a flat top-level tool_result whose text is a permission denial
recs = [{"type": "tool_result", "timestamp": "2026-11-09T03:05:04Z", "sessionId": "t4",
         "tool": "Bash", "isError": True, "error": "permission denied by rule"}]
check(any(x["type"] == "guard-block" for x in cands(recs)),
      "Task 4: legacy top-level tool_result with denial text fires guard-block")

# --------------------------------------------------------------------------- 0.13.13 Task 5: wider self-corrections
print("== 0.13.13 Task 5: widened self-correction phrases (0098 leads + obs 0100), MUSTNOT twins silent ==")

def atext(text, n=0):
    return {"type": "assistant", "timestamp": f"2026-11-09T03:06:{n:02d}Z", "sessionId": "t5",
            "message": {"content": [{"type": "text", "text": text}]}}

T5_POS = [
    "That landed on the wrong waypoint. The search returned the wrong item first.",
    "that's my bug: the cause was the stale cache",
    "our earlier result was a false positive, re-extract with the fixed parser",
    "it looks wrong — the check could not have failed, the port was already true before launch",
]
for i, t in enumerate(T5_POS):
    check(any(x["type"] == "self-correction" for x in cands([atext(t, i)])),
          f"Task 5 POS: fires: {t[:55]!r}")

T5_NEG = [
    "see the root cause analysis section of the README for background",
    "the nightly build re-extracts the table from the warehouse",
    "It turned out the deploy was already live.",
]
for i, t in enumerate(T5_NEG):
    check(not any(x["type"] == "self-correction" for x in cands([atext(t, i + 10)])),
          f"Task 5 MUSTNOT twin stays silent: {t[:55]!r}")

# --------------------------------------------------------------------------- 0.13.13 Task 6: RECALL GAP (retired in 0.16.3 — writes are now durable-write candidates)
print("== 0.13.13 Task 6 / 0.16.3: lesson-shaped writes are candidates; RECALL GAP superseded ==")

def run_lessons(recs):
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as fh:
        for r in recs:
            fh.write(json.dumps(r) + "\n")
        path = fh.name
    try:
        r = subprocess.run([sys.executable, SCRIPT, path, "--lessons"],
                           capture_output=True, text=True, timeout=30)
        return r.stdout
    finally:
        os.unlink(path)

def mem_edit(n):
    return {"type": "assistant", "timestamp": f"2026-11-09T03:07:{n:02d}Z", "sessionId": "t6",
            "message": {"content": [{"type": "tool_use", "id": f"m{n}", "name": "Edit",
                                     "input": {"file_path": "/home/x/.claude/projects/p/memory/foo.md",
                                               "old_string": "a", "new_string": "b"}}]}}

filler = [{"type": "assistant", "timestamp": f"2026-11-09T03:08:{i:02d}Z", "sessionId": "t6",
           "message": {"content": [{"type": "text", "text": f"filler {i}"}]}} for i in range(60)]

# 0.16.3 POS: a lesson-shaped memory write 60+ records away from any OTHER candidate still
# surfaces as its own durable-write candidate, and the retired RECALL GAP stays silent.
out = run_lessons([lp("no, that's wrong, use the other flag", 0)] + filler + [mem_edit(99)])
check("[DURABLE-WRITE]" in out and "RECALL GAP" not in out,
      "0.16.3: a lesson-shaped write is a durable-write candidate even 60+ records from others; "
      "RECALL GAP (0.13.13 Task 6) is superseded and stays silent", out[-300:])

# NEG: the same write but a candidate WITHIN 50 records -> no RECALL GAP
out = run_lessons([lp("no, that's wrong, use the other flag", 0), mem_edit(1)] + filler[:40])
check("RECALL GAP" not in out,
      "Task 6: a candidate within ±50 records of the write suppresses RECALL GAP", out[-200:])

# NEG: no lesson-shaped writes at all -> never a gap, even with candidates
out = run_lessons([lp("no, that's wrong, use the other flag", 0)] + filler[:5])
check("RECALL GAP" not in out, "Task 6: no lesson-shaped writes -> no RECALL GAP")

# NEG: a Read of a memory file is not a write and not a candidate
recs = [lp("no, that's wrong, use the other flag", 0)] + filler + [
    {"type": "assistant", "timestamp": "2026-11-09T03:09:00Z", "sessionId": "t6",
     "message": {"content": [{"type": "tool_use", "id": "rd", "name": "Read",
                              "input": {"file_path": "/home/x/.claude/projects/p/memory/foo.md"}}]}}]
_out6 = run_lessons(recs)
check("RECALL GAP" not in _out6 and "[DURABLE-WRITE]" not in _out6,
      "Task 6: a Read of a memory file is neither a lesson-shaped write nor a durable-write candidate")

# 0.16.3 hardening (out-of-family validator findings): four false-positive shapes.
def dw_rec(kind, tid, **extra):
    return {"type": "assistant", "timestamp": "2026-12-14T20:00:00Z", "sessionId": "dw-sess",
            "message": {"content": [{"type": "tool_use", "id": tid, "name": kind,
                                     "input": dict(extra)}]}}

def dw_result(tid, is_error=False):
    return {"type": "user", "timestamp": "2026-12-14T20:00:01Z", "sessionId": "dw-sess",
            "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": tid,
                                                     "is_error": is_error, "content": "ok"}]}}

# a) an ERRORED write call wrote nothing -> no candidate
_outa = run_lessons([dw_rec("Edit", "e1",
                            file_path="/home/fixture/.claude/projects/p/memory/probe-memory.md",
                            old_string="a", new_string="b"), dw_result("e1", True)])
check("[DURABLE-WRITE]" not in _outa, "an errored Edit is not a durable write (nothing was written)")

# b) waypoints.py add --help reads the CLI docs, it writes nothing
_outb = run_lessons([dw_rec("Bash", "b1", command='waypoints.py add "t" --point "p" --help')])
check("[DURABLE-WRITE]" not in _outb, "waypoints.py <write-subcommand> --help is not a store write")

# c) a successful Edit plus its file-history-delta receipt is ONE candidate
_outc = run_lessons([dw_rec("Edit", "e2",
                            file_path="/home/fixture/.claude/projects/p/memory/probe-memory.md",
                            old_string="a", new_string="DW-DELTA body"), dw_result("e2"),
                    {"type": "file-history-delta", "trackingPath": "probe-memory.md",
                     "backup": {"realParentDir": "/home/fixture/.claude/projects/p/memory"}}])
check("[DURABLE-WRITE]" in _outc and "1 durable-writes" in _outc,
      "a write and its delta receipt are one candidate, not two")
# 0.16.5: the surviving candidate is the tool_use (it carries the text), not the path-only receipt,
# in BOTH record orders (real transcripts: delta after the Write, or before it).
check("DW-DELTA body" in _outc, "the write's text survives dedupe against its delta receipt")
_rcpt = {"type": "file-history-delta", "trackingPath": "probe-memory.md",
         "backup": {"realParentDir": "/home/fixture/.claude/projects/p/memory"}}
_outc2 = run_lessons([_rcpt, dw_rec("Write", "e3",
                                    file_path="/home/fixture/.claude/projects/p/memory/probe-memory.md",
                                    content="DW-DELTA-FIRST body"), dw_result("e3")])
check("DW-DELTA-FIRST" in _outc2 and "1 durable-writes" in _outc2,
      "receipt BEFORE its Write: still one candidate, and it carries the text")
_outc3 = run_lessons([_rcpt])
check("1 durable-writes" in _outc3, "a receipt with no tool_use (e.g. a Bash write) still counts")

# d) the Pitfalls branch is scoped to playbooks, not every markdown file
_outd = run_lessons([dw_rec("Edit", "p1", file_path="/x/README.md",
                            old_string="## Pitfalls", new_string="## Pitfalls\n- new")])
check("[DURABLE-WRITE]" not in _outd, "a Pitfalls mention in a non-playbook md is not a durable write")
_oute = run_lessons([dw_rec("Edit", "p2", file_path="/x/docs/plans/Playbook-a.md",
                            old_string="## Pitfalls", new_string="## Pitfalls\n- new")])
check("[DURABLE-WRITE]" in _oute, "a playbook Pitfalls edit still fires")

# unit: write-line detection covers observation-log and playbook Pitfalls edits
eq(A._lesson_shaped_write_lines.__name__, "_lesson_shaped_write_lines", "helper exists")
with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as fh:
    fh.write(json.dumps({"type": "file-history-delta", "trackingPath": "observation-log/0101-x.md",
                         "backup": {"realParentDir": "/home/x/.claude/skill-observations"}}) + "\n")
    fh.write(json.dumps(mem_edit(1)) + "\n")
    fh.write(json.dumps({"type": "assistant", "message": {"content": [
        {"type": "tool_use", "name": "Edit", "input": {"file_path": "/x/docs/plans/Playbook-a.md",
         "old_string": "## Pitfalls", "new_string": "## Pitfalls\n- new"}}]}}) + "\n")
    p6 = fh.name
eq(A._lesson_shaped_write_lines(p6), [1, 2, 3],
   "lesson-shaped writes: observation-log delta + memory Edit + playbook Pitfalls edit")
os.unlink(p6)

# == compound read-only git commands: writes and removals must still be mined ==
# A compound like `git status --porcelain && echo x > <durable>/waypoints.json` matches
# GIT_READONLY on its git segment; the early return used to swallow write/remove mining,
# so the durable write was reported as "changed nothing" and the absence message asserted
# a FALSE "no write or remove command ran either" (desktop-migration fleet probe 2026-11-13).
# Shell writes render in their own lower-confidence section, not DURABLE RECORDS MODIFIED.
_durable = os.path.expanduser("~/Documents/dm-audit-probe/waypoints.json")
_r = render([
    {"type": "assistant", "timestamp": "2026-11-13T08:00:01Z", "sessionId": "s",
     "message": {"content": [{"type": "tool_use", "name": "Bash",
                              "input": {"command": "git status --porcelain && echo x > " + _durable}}]}},
])
check("waypoints.json" in _r, "compound: a write after git status is still mined")
check("WRITTEN BY A SHELL COMMAND" in _r, "compound: the shell-write section renders")
check("no write or remove command ran either" not in _r,
      "compound: the absence message does not lie about writes")
_r2 = render([
    {"type": "assistant", "timestamp": "2026-11-13T08:00:02Z", "sessionId": "s",
     "message": {"content": [{"type": "tool_use", "name": "Bash",
                              "input": {"command": "git status --porcelain && rm " + _durable}}]}},
])
check("REMOVED" in _r2 and "waypoints.json" in _r2.split("REMOVED", 1)[1][:400],
      "compound: a removal after git status is still mined")
_r3 = render([
    {"type": "assistant", "timestamp": "2026-11-13T08:00:03Z", "sessionId": "s",
     "message": {"content": [{"type": "tool_use", "name": "Bash",
                              "input": {"command": "git status --porcelain"}}]}},
])
check("read-only git" in _r3 and "waypoints.json" not in _r3,
      "control: a pure read-only git command stays read-only")
_r4 = render([
    {"type": "assistant", "timestamp": "2026-11-13T08:00:04Z", "sessionId": "s",
     "message": {"content": [{"type": "tool_use", "name": "Bash",
                              "input": {"command": "git status --porcelain && echo scratch > /tmp/o.txt"}}]}},
])
check("no write or remove command ran either" not in _r4 and "read-only git" in _r4,
      "compound: a tmp redirect still counts as a command that ran a write")



# ---- wave 6 (2026-12-10): obs 0102 / 0165 / 0183 / 0214 / 0215 ------------------------

def _write(path, recs):
    with open(path, "w") as fh:
        for r in recs:
            fh.write(json.dumps(r) + "\n")
    return path


# 0.18.0 Task 2: MEASURED record shapes (session bcb8b177, 2026-12-22). The pre-0.18 fixture modelled a
# tool NAMED run_in_background and a top-level task-id record -- neither occurs, so the detector never
# fired on a real transcript while this test stayed green.
def _bg_launch(use_id, task_id, desc):
    out = f"/tmp/x/tasks/{task_id}.output"
    return [
        {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": use_id, "name": "Bash",
             "input": {"command": "sleep 1", "description": desc, "run_in_background": True}}]}},
        {"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": use_id,
             "content": f"Command running in background with ID: {task_id}. Output is being "
                        f"written to: {out}. You will be notified when it completes."}]}},
    ]


def _bg_notice_xml(task_id, status):
    return (f"<task-notification>\n<task-id>{task_id}</task-id>\n<tool-use-id>x</tool-use-id>\n"
            f"<output-file>/tmp/x/tasks/{task_id}.output</output-file>\n<status>{status}</status>\n"
            f"<summary>Background command \"t\" {status}</summary>\n</task-notification>")


def _bg_notice(task_id, status):
    # the harness writes the notice twice: a queue-operation enqueue and a user record
    return [{"type": "queue-operation", "operation": "enqueue", "content": _bg_notice_xml(task_id, status)},
            {"type": "user", "message": {"role": "user", "content": _bg_notice_xml(task_id, status)}}]


def _bg_read(path):
    return [{"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": "rd-" + path[-12:], "name": "Read", "input": {"file_path": path}}]}}]


def _bg_fixture():
    recs = []
    recs += _bg_launch("uE", "tE", "late completion")             # E: completes ~400 records later
    recs += _bg_launch("uA", "tA", "done and read")
    recs += _bg_notice("tA", "completed") + _bg_read("/tmp/x/tasks/tA.output")
    recs += _bg_launch("uB", "tB", "failed, never read")
    recs += _bg_notice("tB", "failed")
    recs += _bg_launch("uC", "tC", "no notice yet")
    recs += _bg_launch("uD", "tD", "notice only quoted")
    recs.append({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "g1",
                 "content": "grep hit:\n" + _bg_notice_xml("tD", "completed")}]}})
    recs += [{"type": "user", "message": {"content": "filler"}}] * 395
    recs += _bg_notice("tE", "completed") + _bg_read("/tmp/x/tasks/tE.output")
    # F: a FOREGROUND call auto-moved to the background at the 120 s tool timeout (measured
    # bcb8b177, task b2vl96dmv) -- no run_in_background flag on the tool_use.
    recs += [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "uF", "name": "Bash",
              "input": {"command": "pytest > /tmp/x/suite.txt 2>&1", "description": "slow suite"}}]}},
             {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "uF",
              "content": "Command did not complete within its 120s timeout and was moved to the background "
                         "(ID: tF). Output is being written to: /tmp/x/tasks/tF.output. You will be notified."}]}}]
    # G: the result was read through the launch command's own redirect target, not the output file
    # (measured: brtjnqr3t wrote > /tmp/ale175-review.json, which was then read) -- that IS a read.
    recs += [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "uG", "name": "Bash",
              "input": {"command": "dispatch < p.json > /tmp/x/review.json 2> /tmp/x/review.err",
                        "description": "review via redirect", "run_in_background": True}}]}},
             {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "uG",
              "content": "Command running in background with ID: tG. Output is being written to: "
                         "/tmp/x/tasks/tG.output. You will be notified when it completes."}]}}]
    recs += _bg_notice("tG", "completed") + _bg_read("/tmp/x/review.json")
    # H (QC1 review): a cd path / input file in the launch command is not an output -- naming it
    # later is not reading the result.
    recs += [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "uH", "name": "Bash",
              "input": {"command": "cd /w/proj && jq . /w/in.json > /tmp/x/h.txt", "description": "cd-path task",
                        "run_in_background": True}}]}},
             {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "uH",
              "content": "Command running in background with ID: tH. Output is being written to: "
                         "/tmp/x/tasks/tH.output. You will be notified when it completes."}]}}]
    recs += _bg_notice("tH", "completed")
    recs += [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "uH2", "name": "Bash",
              "input": {"command": "cd /w/proj && git status; cat /w/in.json"}}]}}]
    # J/K/L (QC1 BUG1, fixed pre-ship 2026-12-23): launch text QUOTED in ordinary output is data, not
    # a launch. J = QC1's grep of a transcript; K = an auto-move sentence not at a line start; L = a
    # cat whose output STARTS with explicit-launch text but whose tool_use set no run_in_background.
    for uid, tid, out in (("uJ", "tJ", "/h/p/s.jsonl:41:Command running in background with ID: tJ. "
                                         "Output is being written to: /tmp/tJ.output."),
                          ("uK", "tK", "log: Command did not complete within its 120s timeout and was "
                                         "moved to the background (ID: tK). Output is being written to: /tmp/tK.output."),
                          ("uL", "tL", "Command running in background with ID: tL. Output is being "
                                         "written to: /tmp/tL.output.")):
        recs += [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": uid, "name": "Bash",
                  "input": {"command": "grep -rn launch ~/.claude/projects", "description": "quoted " + tid}}]}},
                 {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": uid,
                  "content": out}]}}]
    # M/N (pre-ship review M2): the harness records a launch in toolUseResult.backgroundTaskId
    # (measured 2026-12-23 on both shapes) -- when the record carries a toolUseResult dict, that field
    # decides. M = a raw echo putting the auto-move sentence at a line start (no id: not a launch);
    # N = an id with no recognisable text (a launch).
    recs += [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "uM", "name": "Bash",
              "input": {"command": "jq -r .content other.jsonl", "description": "echo M"}}]}},
             {"type": "user", "toolUseResult": {"stdout": "x", "interrupted": False},
              "message": {"content": [{"type": "tool_result", "tool_use_id": "uM",
              "content": "partial\nCommand did not complete within its 120s timeout and was moved to the "
                         "background (ID: tM). Output is being written to: /tmp/tM.output."}]}},
             {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "uN", "name": "Bash",
              "input": {"command": "make", "description": "id-only N"}}]}},
             {"type": "user", "toolUseResult": {"backgroundTaskId": "tN", "backgroundOutputPath": "/tmp/tN.output"},
              "message": {"content": [{"type": "tool_result", "tool_use_id": "uN", "content": "moved"}]}}]
    # V/W (pre-ship review H1): a VAR=/path assignment is an output only when $VAR is a redirect
    # target. V = TMPDIR=/tmp (a later `ls /tmp/...` is NOT a read); W = L=/p; cmd > "$L" (it is).
    for uid, tid, cmd, later in (("uV", "tV", "TMPDIR=/tmp ./build.sh", "ls /tmp/x/tasks"),
                                 ("uW", "tW", 'L=/tmp/x/w.log; run > "$L" 2>&1', "tail /tmp/x/w.log")):
        recs += [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": uid, "name": "Bash",
                  "input": {"command": cmd, "description": "assign " + tid, "run_in_background": True}}]}},
                 {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": uid,
                  "content": f"Command running in background with ID: {tid}. Output is being written to: "
                             f"/tmp/x/tasks/{tid}.output."}]}}]
        recs += _bg_notice(tid, "completed")
        recs += [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": uid + "r", "name": "Bash",
                  "input": {"command": later}}]}}]
    # I (QC1 review): a tool_use whose input is not a dict must not crash the scan
    recs += [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "uI", "name": "Bash",
              "input": ["sleep 1"]}]}}]
    return recs


def test_obs0214_unread_background_results(tmp=None):
    d = tempfile.mkdtemp()
    path = _write(os.path.join(d, "bg.jsonl"), _bg_fixture())
    tasks = {t["id"]: t for t in A._background_tasks(path)}
    assert sorted(tasks) == ["tA", "tB", "tC", "tD", "tE", "tF", "tG", "tH", "tN", "tV", "tW"], sorted(tasks)  # one per task despite 2 notices
    assert not tasks["tV"]["read"] and tasks["tW"]["read"], (tasks["tV"], tasks["tW"])
    assert tasks["tN"]["output_file"] == "/tmp/tN.output", tasks["tN"]
    assert not tasks["tH"]["read"], "a cd path or input file named later is not a read of the output"
    assert tasks["tF"]["status"] == "running" and tasks["tF"]["desc"] == "slow suite", tasks["tF"]
    assert tasks["tG"]["read"], "reading the launch command's redirect target is a read"
    assert tasks["tA"]["status"] == "completed" and tasks["tA"]["read"], tasks["tA"]
    assert tasks["tB"]["status"] == "failed" and not tasks["tB"]["read"], tasks["tB"]
    assert tasks["tC"]["status"] == "running", tasks["tC"]
    assert tasks["tD"]["status"] == "running", "a QUOTED notice is not a completion"
    assert tasks["tE"]["status"] == "completed" and tasks["tE"]["read"], tasks["tE"]
    assert tasks["tC"]["desc"] == "no notice yet" and tasks["tA"]["output_file"] == "/tmp/x/tasks/tA.output"
    assert [b["id"] for b in A._unread_background_results(path)] == ["tB", "tH", "tV"]
    # pre-ship review M1: one record whose content is not a list or string must not kill the scan
    odd = _write(os.path.join(d, "odd.jsonl"), [{"type": "user", "sessionId": "odd-1", "message": {"content": 7}}])
    r = subprocess.run([sys.executable, SCRIPT, odd], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and "Traceback" not in r.stderr, r.stderr[-400:]
    digest = subprocess.run([sys.executable, SCRIPT, path], capture_output=True, text=True,
                            timeout=30).stdout
    assert "STILL RUNNING" in digest and "no notice yet" in digest, digest[-800:]
    assert "UNREAD BACKGROUND RESULTS" in digest and "failed, never read" in digest


def test_obs0183_forks_detected_by_shared_uuids():
    d = tempfile.mkdtemp()
    shared = [{"type": "user", "uuid": "s%d" % i, "message": {"content": "hi"}} for i in range(5)]
    main = _write(os.path.join(d, "main.jsonl"), shared + [{"type": "user", "uuid": "m1"}])
    fork = _write(os.path.join(d, "fork.jsonl"), shared + [{"type": "user", "uuid": "f1"},
                                                           {"type": "user", "uuid": "f2"}])
    forks = A._find_forks(main)
    assert len(forks) == 1 and forks[0]["file"] == "fork.jsonl"
    assert forks[0]["shared"] == 5 and forks[0]["unique_tail"] == 2
    assert A._find_forks(fork) == [] or A._find_forks(fork)[0]["file"] == "main.jsonl"


def test_obs0165_exec_denial_is_not_guard_block():
    d = tempfile.mkdtemp()
    p = _write(os.path.join(d, "s.jsonl"), [
        {"type": "assistant", "uuid": "a1", "message": {"content": [
            {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "./x.sh"}}]}},
        {"type": "user", "uuid": "a2", "message": {"content": [
            {"type": "tool_result", "tool_use_id": "t1", "is_error": True,
             "content": "(eval):1: permission denied: ./x.sh\nExit code 126"}]}},
    ])
    got = A._extract_lesson_candidates(A.Scan(p).run())
    assert "guard-block" not in {c["type"] for c in got}


def test_obs0102_queued_command_is_not_a_correction():
    d = tempfile.mkdtemp()
    p = _write(os.path.join(d, "s.jsonl"), [
        {"type": "queue-operation", "operation": "enqueue", "queuedCommand": True,
         "content": "actually no — stop, why did you pick the other one"},
        {"type": "queue-operation", "operation": "enqueue",
         "content": "actually, don't do that — why did you pick X"},
    ])
    got = A._extract_lesson_candidates(A.Scan(p).run())
    corr = [c for c in got if c["type"] == "correction"]
    assert len(corr) == 1 and corr[0]["category"] == "queued-prompt"


def test_obs0215_fail_on_hit_exits_1_on_hits():
    d = tempfile.mkdtemp()
    dirty = os.path.join(d, "dirty.txt")
    with open(dirty, "w") as fh:
        fh.write("key sk-abcdef0123456789abcdef0123456789abcdef\n")
    clean = os.path.join(d, "clean.txt")
    with open(clean, "w") as fh:
        fh.write("nothing here\n")
    rs = os.path.join(HERE, "..", "scripts", "redact-secret.py")
    r_hit = subprocess.run([sys.executable, rs, "--scan-only", "--fail-on-hit", dirty],
                           capture_output=True, text=True)
    r_clean = subprocess.run([sys.executable, rs, "--scan-only", "--fail-on-hit", clean],
                             capture_output=True, text=True)
    assert r_hit.returncode == 1, r_hit.stdout + r_hit.stderr
    assert r_clean.returncode == 0, r_clean.stdout + r_clean.stderr


def _uprompt(text, n):
    return {"type": "user", "timestamp": f"2026-12-11T04:00:{n:02d}Z", "sessionId": "bq",
            "message": {"content": [{"type": "text", "text": text}]}}


def _qprompt(text, n):
    return {"type": "queue-operation", "operation": "enqueue",
            "timestamp": f"2026-12-11T04:01:{n:02d}Z", "sessionId": "bq", "content": text}


def test_budget_line_excludes_queued_prompt():
    # 0.15.1 QC: queued-prompt records are bucketed separately (obs 0102), so the final
    # budget line's total (x1.5K) must exclude them: 4 real + 2 queued -> "4 ... ~6K".
    recs = ([_uprompt(f"no, that's wrong, use flag {c}", i) for i, c in enumerate("ABCD")]
            + [_qprompt(f"no, that's wrong, use queued {c}", i) for i, c in enumerate("XY")])
    out = run_lessons(recs)
    line = [ln for ln in out.splitlines() if "budgeted" in ln]
    assert len(line) == 1 and line[0].startswith("4 lesson candidates found") \
        and "~6K budgeted" in line[0], out[-400:]


def test_obs0165_bash_line_numbered_denial_is_not_guard_block():
    # 0.15.1 QC: "bash: line N: <script>: Permission denied" is the shell's own exec error,
    # not a guard block — the _SHELL_EXEC_DENIAL exclusion must cover the numbered form.
    d = tempfile.mkdtemp()
    p = _write(os.path.join(d, "s.jsonl"), [
        {"type": "assistant", "uuid": "a1", "message": {"content": [
            {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "bash run.sh"}}]}},
        {"type": "user", "uuid": "a2", "message": {"content": [
            {"type": "tool_result", "tool_use_id": "t1", "is_error": True,
             "content": "bash: line 3: ./run.sh: Permission denied"}]}},
    ])
    got = A._extract_lesson_candidates(A.Scan(p).run())
    assert "guard-block" not in {c["type"] for c in got}
    # any line number, not just the planted 3 (QC 2026-12-11: a (?:line 3: )? mutant
    # would stay green on a single hardcoded number)
    for n in (3, 17, 240):
        assert A._SHELL_EXEC_DENIAL.search(f"bash: line {n}: ./run.sh: Permission denied"), n
    # end-to-end: the planted silent scenario must fire in --self-test with no miss
    r = subprocess.run([sys.executable, SCRIPT, "--self-test"],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "bash-line-denied" not in (r.stdout + r.stderr), \
        (r.stdout + r.stderr)[-300:]


for _fn in (test_obs0214_unread_background_results, test_obs0183_forks_detected_by_shared_uuids,
            test_obs0165_exec_denial_is_not_guard_block, test_obs0102_queued_command_is_not_a_correction,
            test_obs0215_fail_on_hit_exits_1_on_hits,
            test_budget_line_excludes_queued_prompt,
            test_obs0165_bash_line_numbered_denial_is_not_guard_block):
    try:
        _fn()
        print("  PASS:", _fn.__name__)
    except AssertionError as e:
        _fail += 1
        print("  FAIL:", _fn.__name__, e)


# ---- waypoints as a SOFT dependency: the scanner decides, the prose never names a store ----
# A skill body is loaded whole into context on every machine, so it cannot probe for a CLI it
# must not name. The scanner prints the verdict instead, and step 6 reads it. Both halves are
# pinned: the store's NAME when one is installed, and `none` when it is not.


def test_followup_store_verdict_none_when_absent():
    scrubbed = dict(os.environ, PATH="/usr/bin:/bin")
    # planted positive: the scrub must actually remove the CLI, or "none" proves nothing
    check(shutil.which("waypoints.py", path=scrubbed["PATH"]) is None,
          "scrub removes the store CLI (else the absent verdict is vacuous)")
    recs = [rec_bash("git status --porcelain"),
            rec_delta("/tmp/scan-fixture", "/tmp/scan-fixture/PLAN.md")]
    path = _write("absent-store.jsonl", recs)
    try:
        r = subprocess.run([sys.executable, SCRIPT, path], capture_output=True, text=True,
                           timeout=60, env=scrubbed)
        out = r.stdout
        check("follow-up store: none" in out, "verdict reads none when no store is installed",
              out[:400])
        # The scanner's own LABELS are the contract, not the whole digest: the digest
        # legitimately prints the transcript's path and branch, and this worktree and branch
        # both contain the word ("ale-waypoints", "feat/waypoints-optional"). Asserting on
        # the whole digest would make the test depend on where the repo happens to live.
        check("WAYPOINTS COMMANDS RUN" not in out,
              "absent lane emits no store-command section", out[:400])
    finally:
        os.unlink(path)


def test_followup_store_verdict_names_it_when_present():
    if shutil.which("waypoints.py") is None:
        check(False, "present lane is real: the store CLI resolves on PATH "
                     "(without it this assertion is vacuous)")
        return
    recs = [rec_bash("waypoints.py done abcd1234 --evidence \"commit 1, tests 2\""),
            rec_delta("/tmp/scan-fixture", "/tmp/scan-fixture/PLAN.md")]
    path = _write("present-store.jsonl", recs)
    try:
        r = subprocess.run([sys.executable, SCRIPT, path], capture_output=True, text=True,
                           timeout=60)
        out = r.stdout
        check("follow-up store: waypoints" in out, "verdict names the installed store", out[:400])
        check("WAYPOINTS COMMANDS RUN" in out,
              "the command report still fires when the store is in use", out[:600])
    finally:
        os.unlink(path)


def test_project_slug_encodes_spaces_like_claude_code():
    # planted positive reproducing the 2026-12-21 incident: Claude Code encodes the SPACE in a
    # cwd like '/Users/x/Library/Application Support/Claude-3p' as a dash in its project dir
    # name, but project_slug() replaced only slashes — the PWD-derived --session lookup then
    # searched a directory that does not exist and blamed the session id for the miss.
    got = A.project_slug("/Users/x/Library/Application Support/Claude-3p")
    check(got == "-Users-x-Library-Application-Support-Claude-3p", "a space-cwd slugifies with dashes, like Claude Code's own dir", got)
    check("/" not in got and " " not in got, "no separator survives the slug", got)


def test_session_lookup_finds_space_cwd_project():
    # end-to-end planted positive: with the cwd containing a space, --session must find a
    # transcript filed under the dash-encoded project dir (pre-fix it exited 1 blaming the id).
    import argparse
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        proj = os.path.join(tmp, "projects")
        # The fixture dir is the name CLAUDE CODE creates for that cwd — dash-encoded, spelled
        # literally, NOT via project_slug(): building it with the function under test would be
        # circular (the buggy slug on both sides finds itself).
        d = os.path.join(proj, "-some-path-Application-Support-w")
        os.makedirs(d)
        with open(os.path.join(d, "abc12345-foo.jsonl"), "w") as fh:
            fh.write("")
        saved = A.PROJECTS_DIR
        A.PROJECTS_DIR = proj
        try:
            ns = argparse.Namespace(session="abc12345", file=None, project=None,
                                    all_projects=False, since=None, exclude=None, last=1,
                                    title=None)
            with mock.patch("os.getcwd", return_value="/some/path/Application Support/w"):
                try:
                    files = A.find_transcripts(ns)
                except SystemExit:
                    files = []   # pre-fix: the miss raises; the check below must see it, not the interpreter
        finally:
            A.PROJECTS_DIR = saved
    check(len(files) == 1 and files[0].endswith("abc12345-foo.jsonl"),
          "a space-cwd --session resolves to the dash-encoded project dir", files)


def test_session_miss_names_the_searched_dirs():
    # the pre-fix error blamed the session id ('no session id starts with X') while the real
    # cause was project resolution — the miss must name the dir(s) it searched.
    import argparse
    from unittest import mock
    with tempfile.TemporaryDirectory() as tmp:
        saved = A.PROJECTS_DIR
        A.PROJECTS_DIR = os.path.join(tmp, "projects")
        try:
            ns = argparse.Namespace(session="zzzzzz", file=None, project=None,
                                    all_projects=False, since=None, exclude=None, last=1,
                                    title=None)
            with mock.patch("os.getcwd", return_value="/some/path/Application Support/w"):
                try:
                    A.find_transcripts(ns)
                    raised = None
                except SystemExit as e:
                    raised = str(e)
        finally:
            A.PROJECTS_DIR = saved
    check(raised is not None, "a --session miss exits loudly")
    check(raised is not None and "searched project dir(s)" in raised,
          "the miss names the dir(s) it searched", raised)


for _fn in (test_followup_store_verdict_none_when_absent,
            test_followup_store_verdict_names_it_when_present,
            test_project_slug_encodes_spaces_like_claude_code,
            test_session_lookup_finds_space_cwd_project,
            test_session_miss_names_the_searched_dirs):
    try:
        _fn()
        print("  PASS:", _fn.__name__)
    except AssertionError as e:
        _fail += 1
        print("  FAIL:", _fn.__name__, e)

# --- 0.18.0 Task 1: the MODE line decides keyword wrap vs audit (the skill reads it) ---
print("== 0.18.0 Task 1: MODE line ==")
_wm = getattr(A, "_wrap_mode", None)
check(_wm is not None, "_wrap_mode exists")
if _wm:
    for p in ("wrap", "Wrap.", "wrap up", "wrap it up!", "let's wrap", "ok, wrap",
              "continue then wrap", "thanks, let's wrap it up", "let\u2019s wrap",
              "/wrap", "/audit-loose-ends:wrap", "/wrap but keep the watcher"):
        eq(_wm([p], True)[0], "keyword-wrap", f"keyword wrap: {p!r}")
    for p in ("wrap this line in a div", "wrap the function in try/except", "/audit-loose-ends",
              "wrap it", "ok, wrap it",  # QC1 BUG6: "wrap it" is the ordinary verb; only "wrap it up" closes
              "audit", "tidy up", "/audit-loose-ends:audit-loose-ends wrap", "/wrapper",
              "x" * 396 + " wrap"):
        eq(_wm([p], True)[0], "audit", f"not a keyword wrap: {p[:40]!r}")
    eq(_wm(["wrap"], False)[0], "unknown", "another session's prompt decides nothing")
    eq(_wm([], True), ("audit", ""), "no prompt -> audit")
    eq(_wm(["fix the bug", "wrap"], True)[0], "keyword-wrap", "the LAST prompt decides")


def _mode_run(own_sid):
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as fh:
        fh.write(json.dumps({"type": "last-prompt", "timestamp": "2026-12-22T10:00:00Z",
                             "sessionId": "modesess-0001", "lastPrompt": "wrap"}) + "\n")
        path = fh.name
    try:
        env = dict(os.environ, CLAUDE_CODE_SESSION_ID=own_sid)
        return subprocess.run([sys.executable, SCRIPT, path], capture_output=True, text=True,
                              timeout=30, env=env).stdout
    finally:
        os.unlink(path)


check("MODE: keyword-wrap" in _mode_run("modesess-0001"), "self scan prints MODE: keyword-wrap")
check("MODE: unknown" in _mode_run("someone-else"), "a different session prints MODE: unknown")

# --- 0.18.0 Task 3: PEERS — live sessions from the registry, and messages exchanged ---
# Measured 2026-12-22: the registry's procStart is UTC ("Tue Dec 22 12:13:55 2026") while
# `ps -o lstart=` prints LOCAL time ("Tue Dec 22 13:13:55 2026") -- a string compare rejects every
# live peer, so the fixture writes procStart exactly as the registry does: UTC.
print("== 0.18.0 Task 3: PEERS ==")
def _own_procstart_utc(pid=None):
    import time as _time
    lst = " ".join(subprocess.run(["ps", "-o", "lstart=", "-p", str(pid or os.getpid())],
                                  capture_output=True, text=True,
                                  env=dict(os.environ, LC_ALL="C")).stdout.split())  # locale pin (see Task 3 locale test)
    epoch = _time.mktime(_time.strptime(lst, "%a %b %d %H:%M:%S %Y"))
    return _time.strftime("%a %b %d %H:%M:%S %Y", _time.gmtime(epoch))


def _reg(d, name, pid, proc, sid):
    with open(os.path.join(d, f"{name}.json"), "w") as fh:
        json.dump({"pid": pid, "sessionId": sid, "cwd": "/w/" + name, "name": name, "status": "idle",
                   "procStart": proc, "kind": "interactive"}, fh)


_peers_fn = getattr(A, "_peers", None)
_msgs_fn = getattr(A, "_cross_session_messages", None)
check(_peers_fn is not None and _msgs_fn is not None, "_peers and _cross_session_messages exist")
_sd = tempfile.mkdtemp()
_reg(_sd, "live-peer", os.getpid(), _own_procstart_utc(), "peer-live-0001")
_reg(_sd, "dead-peer", 999999, "Mon Jan 01 00:00:00 2001", "peer-dead-0001")
_reg(_sd, "recycled-pid", os.getpid(), "Mon Jan 01 00:00:00 2001", "peer-recy-0001")
_reg(_sd, "myself", os.getpid(), _own_procstart_utc(), "selfsess-0001")
_reg(_sd, "bystander", os.getppid(), _own_procstart_utc(os.getppid()), "peer-byst-0001")  # live, unrelated
if _peers_fn:
    names = sorted(p["name"] for p in _peers_fn("selfsess-0001", _sd))
    eq(names, ["bystander", "live-peer"], "live peers only: dead pid, recycled pid and self are excluded")
_mt = os.path.join(_sd, "t.jsonl")
_write(_mt, [
    {"type": "user", "sessionId": "selfsess-0001", "message": {"role": "user", "content":
        '<cross-session-message from="uds:/tmp/x.sock" from-session="local_peer-live-0001" '
        'from-name="live-peer">state moved</cross-session-message>'}},
    {"type": "assistant", "sessionId": "selfsess-0001", "message": {"content": [
        {"type": "tool_use", "id": "sm1", "name": "SendMessage",
         "input": {"to": "local_peer-live-0001", "message": "ack"}}]}},
    {"type": "assistant", "sessionId": "selfsess-0001", "message": {"content": [
        {"type": "tool_use", "id": "rh1", "name": "Read",
         "input": {"file_path": "/s/takeovers/tk-1/handoff.md"}}]}},
])
if _msgs_fn:
    m = _msgs_fn(_mt)
    eq((len(m["sent"]), len(m["received"])), (1, 1), "one message sent, one received")
    eq(m["received"][0]["from_name"], "live-peer", "the sender's name is kept")
_pr = subprocess.run([sys.executable, SCRIPT, _mt], capture_output=True, text=True, timeout=30,
                     env=dict(os.environ, AUDIT_SESSIONS_DIR=_sd, CLAUDE_CODE_SESSION_ID="selfsess-0001"))
check("PEERS" in _pr.stdout and "live-peer" in _pr.stdout and "dead-peer" not in _pr.stdout,
      "the digest lists live peers", _pr.stdout[-600:])
# precision (ruling 2026-12-22, 43 live sessions on the real machine): only RELATED peers are named --
# messaged with this session, or working inside a repo it touched; the rest are a count.
check("bystander" not in _pr.stdout and "1 other live session" in _pr.stdout,
      "an unrelated live session is counted, not named", _pr.stdout[-600:])
check("handoff.md" in _pr.stdout, "the digest names handoff records the session touched")
_bad = subprocess.run([sys.executable, SCRIPT, _mt], capture_output=True, text=True, timeout=30,
                      env=dict(os.environ, AUDIT_SESSIONS_DIR="/nonexistent-dir"))
check(_bad.returncode == 2 and "AUDIT_SESSIONS_DIR" in _bad.stderr,
      "a set-but-missing AUDIT_SESSIONS_DIR fails loudly", f"rc={_bad.returncode} {_bad.stderr[-200:]}")

# --- 0.18.0 Task 4: candidates an earlier harvest already saw are MARKED, never dropped ---
# Measured 2026-12-22: last-prompt records are re-written many times (same text, later lines), so
# the prompt's position is the genuine user record (promptId, non-harness text), not last-prompt.
print("== 0.18.0 Task 4: harvest re-detections ==")


def _h_prompt(text):
    return {"type": "user", "promptId": "p-" + text, "message": {"role": "user", "content": text}}


def _h_err(tid, label):
    return {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result",
            "tool_use_id": tid, "is_error": True, "content": f"InputValidationError: {label} Expected array, got str"}]}}


def _h_lessons_run(tid):
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": tid, "name": "Bash",
            "input": {"command": "~/x/scripts/audit-scan.py --lessons"}}]}}


# "Seen" means the earlier harvest's OWN OUTPUT listed it -- not merely that it happened before:
# a classifier upgrade (0.17.4 schema shapes) surfaces old events no earlier run ever reported.
def _h_lessons_out(tid, listed):
    return {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": tid,
            "content": "LESSON CANDIDATES (1)\n  [SCHEMA-ERROR]\n" + "".join(f"    {x}  ...\n" for x in listed)}]}}


_hrecs = [_h_prompt("start work"), _h_err("e1", "OLD-EVENT"), _h_err("e0", "UNREPORTED-OLD"),
          _h_lessons_run("h1"), _h_lessons_out("h1", ["h.jsonl:2"]),
          _h_prompt("wrap"), _h_err("e2", "NEW-EVENT"), _h_lessons_run("h2"),
          {"type": "last-prompt", "lastPrompt": "wrap"}]   # a late re-record must not move the prompt
_hp = _write(os.path.join(tempfile.mkdtemp(), "h.jsonl"), _hrecs)
_hr = run_audit([_hp, "--lessons"])
_old = [ln for ln in _hr.stdout.splitlines() if "OLD-EVENT" in ln]
_new = [ln for ln in _hr.stdout.splitlines() if "NEW-EVENT" in ln]
check(len(_old) == 1 and "[seen by harvest @L4]" in _old[0], "a candidate an earlier harvest listed is marked", _old)
_unrep = [ln for ln in _hr.stdout.splitlines() if "UNREPORTED-OLD" in ln]
check(len(_unrep) == 1 and "seen by harvest" not in _unrep[0],
      "an old event the earlier harvest never listed is NOT marked", _unrep)
check(len(_new) == 1 and "seen by harvest" not in _new[0], "a candidate after it is not marked", _new)
check("3 schema-errors" in _hr.stdout, "marked candidates still count (never dropped)", _hr.stdout[-400:])
check("1 already seen by an earlier harvest" in _hr.stdout, "the summary names how many were seen")
_hr2 = run_audit([_write(os.path.join(tempfile.mkdtemp(), "h2.jsonl"), _hrecs[5:]), "--lessons"])
check("seen by harvest" not in _hr2.stdout, "the current wrap's own --lessons run is not an earlier harvest")

# --- 0.18.0 Task 5: SESSION VERDICT prefill from background state ---
print("== 0.18.0 Task 5: verdict prefill ==")
_vp = getattr(A, "_verdict_prefill", None)
check(_vp is not None, "_verdict_prefill exists")
if _vp:
    v, why = _vp([{"id": "t1", "status": "running", "read": False, "desc": "x"}])
    check(v == "keep going" and any("without completion notice" in w for w in why), "a running task -> keep going", why)
    v, why = _vp([{"id": "t2", "status": "completed", "read": False, "desc": "x"}])
    check(v == "keep going" and any("unread" in w for w in why), "an unread result -> keep going", why)
    eq(_vp([{"id": "t3", "status": "completed", "read": True, "desc": "x"}]), ("it's a wrap?", []),
       "nothing running or unread -> it's a wrap? (a question; judgement still owed)")
_vd = run_audit([_write(os.path.join(tempfile.mkdtemp(), "v.jsonl"), _bg_launch("uV", "tV", "still going"))]).stdout
check("SESSION VERDICT (prefill): keep going" in _vd, "the digest prints the keep-going prefill", _vd[-500:])
check("ask the user whether it is safe to close" in _vd and "say it is safe to close" not in _vd,
      "STILL RUNNING leaves closing to the user (0.19 review L8)", _vd[-500:])
_vc = run_audit([_write(os.path.join(tempfile.mkdtemp(), "c.jsonl"), [_h_prompt("hi")])]).stdout
check("SESSION VERDICT (prefill): it's a wrap?" in _vc, "the digest prints the it's-a-wrap? prefill", _vc[-500:])

# --- locale pin (found 2026-12-22): `ps -o lstart=` obeys LC_TIME; a de_DE shell makes it print
# "Di. 22 Dez. ..." which a C-locale strptime rejects, so _proc_alive rejected every live peer.
# The scanner must pin LC_ALL=C on its ps call (the registry's procStart is English C-locale).
print("== locale pin: peer liveness must not depend on the shell's locale ==")
_loc_c = " ".join(subprocess.run(["ps", "-o", "lstart=", "-p", str(os.getpid())], capture_output=True,
                                 text=True, env=dict(os.environ, LC_ALL="C")).stdout.split())
_loc_de = " ".join(subprocess.run(["ps", "-o", "lstart=", "-p", str(os.getpid())], capture_output=True,
                                  text=True, env=dict(os.environ, LC_ALL="de_DE.UTF-8")).stdout.split())
if _loc_c and _loc_de != _loc_c:
    _lsd = tempfile.mkdtemp()
    _reg(_lsd, "loc-peer", os.getpid(), _own_procstart_utc(), "loc-peer-0001")
    _lr = subprocess.run([sys.executable, SCRIPT, _write(os.path.join(tempfile.mkdtemp(), "loc.jsonl"),
                          [_h_prompt("hi")])], capture_output=True, text=True, timeout=30,
                         env=dict(os.environ, AUDIT_SESSIONS_DIR=_lsd, LC_ALL="de_DE.UTF-8",
                                  CLAUDE_CODE_SESSION_ID="someone-else"))
    check("1 other live session" in _lr.stdout,
          "a live peer is still counted when the shell's locale is de_DE (liveness; an unrelated peer is counted, not named)",
          f"rc={_lr.returncode} peers-lines={[ln for ln in _lr.stdout.splitlines() if 'PEER' in ln or 'live' in ln.lower()]!r} err={_lr.stderr[-200:]!r}")
else:
    print("  skip: de_DE.UTF-8 has no effect on ps lstart here")

# --- final-QC review fixes (out-of-family dispatch, Gemini 3.8 Flash, 2026-12-22) ---
# Six verified findings; each test was watched RED before its fix.
print("== final QC review fixes ==")
# F1: a launch pair with missing ids must not KeyError the scan (was: uses[str(None)])
_fx = [{"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash",
        "input": {"command": "sleep 1", "run_in_background": True}}]}},
       {"type": "user", "message": {"content": [{"type": "tool_result",
        "content": "Command running in background with ID: fx9. Output is being written to: /tmp/x/fx9.output."}]}}]
_fxp = _write(os.path.join(tempfile.mkdtemp(), "fx.jsonl"), _fx)
eq([t["id"] for t in A._background_tasks(_fxp)], ["fx9"], "a launch pair with missing ids still yields the task")
_fxrc = subprocess.run([sys.executable, SCRIPT, _fxp], capture_output=True, text=True, timeout=30)
eq(_fxrc.returncode, 0, "the digest does not crash on a tool pair with missing ids")
# F2: the same shape in the lessons path (was: runs[str(None)])
_fxr = [{"type": "user", "promptId": "p1", "message": {"role": "user", "content": "start"}},
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash",
          "input": {"command": "~/x/audit-scan.py --lessons"}}]}},
        {"type": "user", "message": {"content": [{"type": "tool_result",
          "content": "LESSON CANDIDATES (1)\n  [DECISION]\n    fxr.jsonl:1  example\n"}]}},
        {"type": "user", "promptId": "p2", "message": {"role": "user", "content": "wrap"}}]
eq(sorted(A._prior_harvest_listed(_write(os.path.join(tempfile.mkdtemp(), "fxr.jsonl"), _fxr), 4)),
   ["fxr.jsonl:1"], "a lessons pair with missing ids still lists the candidate")
# F3: cross-session attribute order must not matter
_fxt = os.path.join(tempfile.mkdtemp(), "fxm.jsonl")
_write(_fxt, [{"type": "user", "sessionId": "s1", "message": {"role": "user", "content":
    '<cross-session-message from-name="peer-a" from-session="sess-a">state moved</cross-session-message>'}}])
eq(A._cross_session_messages(_fxt)["received"],
   [{"from_session": "sess-a", "from_name": "peer-a", "line": 1}],
   "attribute order in the tag does not matter")
# F4: a RELATIVE handoff path is named (the plan's regex has no leading /)
_fxh = os.path.join(tempfile.mkdtemp(), "fxh.jsonl")
_write(_fxh, [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "r1",
    "name": "Read", "input": {"file_path": "docs/handoff-notes.md"}}]}}])
eq(A._cross_session_messages(_fxh)["handoffs"], ["docs/handoff-notes.md"], "a relative handoff path is named")
# F5: --json excludes the scanned session from peers even without CLAUDE_CODE_SESSION_ID
_fxs = tempfile.mkdtemp()
_reg(_fxs, "selfrow", os.getpid(), _own_procstart_utc(), "selfsess-json")
_fxj = subprocess.run([sys.executable, SCRIPT, "--json",
                       _write(os.path.join(tempfile.mkdtemp(), "fxs.jsonl"),
                              [{"type": "user", "sessionId": "selfsess-json", "promptId": "p1",
                                "message": {"role": "user", "content": "hi"}}])],
                      capture_output=True, text=True, timeout=30,
                      env={k: v for k, v in os.environ.items() if k != "CLAUDE_CODE_SESSION_ID"}
                          | {"AUDIT_SESSIONS_DIR": _fxs})
_fxpeers = json.loads(_fxj.stdout)[0]["peers"]
check(all(p["session_id"] != "selfsess-json" for p in _fxpeers),
      "--json never lists the scanned session as its own peer (no CLAUDE_CODE_SESSION_ID)",
      f"peers={_fxpeers!r} rc={_fxj.returncode} err={_fxj.stderr[-200:]!r}")
# F6: --help names every new section (plan Global Constraint)
_fxhelp = subprocess.run([sys.executable, SCRIPT, "--help"], capture_output=True, text=True, timeout=30).stdout
for _sec in ("MODE", "STILL RUNNING", "PEERS", "SESSION VERDICT (prefill)"):
    check(_sec in _fxhelp, f"--help names the {_sec} section")

print()
if _fail:
    print(f"FAILURES: {_fail}")
    raise SystemExit(1)
print("ALL PASS")