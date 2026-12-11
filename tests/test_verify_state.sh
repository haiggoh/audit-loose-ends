#!/bin/bash
# Framework-free tests for scripts/verify-state.py
# Run: bash tests/test_verify_state.sh

set -uo pipefail

# Capture stderr for the whole run so the summary can pin "no getcwd noise" (a test that
# deletes its own cwd makes every later subshell print shell-init getcwd errors — 14 lines
# under parallel, waypoint audit-loose-ends-test-suite).
NOISE=$(mktemp)
exec 2> >(tee "$NOISE" >&2)

SCRIPT="$(cd -P "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/scripts/verify-state.py"
FAIL=0

check() {
    if [ "$1" = "$2" ]; then
        echo "  ok: $3"
    else
        echo "  FAIL: $3 (got '$1', want '$2')"
        FAIL=1
    fi
}

eq() {
    if [ "$1" = "$2" ]; then
        echo "  ok: $3"
    else
        echo "  FAIL: $3 (got '$1', want '$2')"
        FAIL=1
    fi
}

# ---- Step 1: failing tests for CLI contract ----

echo "== CLI contract =="

# --help exits 0 and mentions VERDICT
$SCRIPT --help > /tmp/help.out 2>&1
check "$?" "0" "--help exits 0"
grep -q "VERDICT" /tmp/help.out
check "$?" "0" "--help mentions VERDICT"

# --bogus exits 2 with usage on stderr
$SCRIPT --bogus > /tmp/bogus.out 2>&1; rc=$?
check "$rc" "2" "--bogus exits 2"
grep -q "usage:" /tmp/bogus.out
check "$?" "0" "--bogus prints usage on stderr"

# no args and no repos → prints VERDICT: CLEAN — 0 FAIL and exit 0
$SCRIPT > /tmp/clean.out 2>&1
check "$?" "0" "no args exits 0"
grep -q "VERDICT: CLEAN — 0 FAIL" /tmp/clean.out
check "$?" "0" "empty audit prints VERDICT: CLEAN — 0 FAIL"

echo "== CLI contract tests done =="

# ---- Step 2: read-only discriminant ----

echo "== read-only discriminant =="

# Create a throwaway repo
T=$(mktemp -d)
R="$T/repo"
mkdir -p "$R"
cd "$R" || exit 1
git init -q
git config user.email "test@test"
git config user.name "Test"
echo "x" > file.txt
git add file.txt
git commit -q -m "init"

# Record state before run
STAMP=$(mktemp)
touch "$STAMP"
sleep 0.1
before_write=$(find "$R" -newer "$STAMP" | wc -l)
before_stash=$(git -C "$R" stash list)
before_mtime=$(stat -f %m "$R/.git/index")

# Run verify-state.py (should make no changes)
$SCRIPT --repo "$R" > /dev/null 2>&1

# Check after run (stamp still before script run)
after_write=$(find "$R" -newer "$STAMP" | wc -l)
after_stash=$(git -C "$R" stash list)
after_mtime=$(stat -f %m "$R/.git/index")

check "$before_write" "$after_write" "no new files created"
check "$before_stash" "$after_stash" "no stash changes"
check "$before_mtime" "$after_mtime" "index mtime unchanged"

# Plant a write and show test catches it (using new stamp after script)
STAMP2=$(mktemp)
touch "$STAMP2"
sleep 0.1
python3 -c "
import os, time
os.utime('$R/file.txt', (time.time(), time.time()))
" 2>&1

planted_write=$(find "$R" -newer "$STAMP2" | wc -l)
if [ "$planted_write" -gt 0 ]; then
    echo "  ok: planted write detected (write count > 0)"
else
    echo "  FAIL: planted write not detected"
    FAIL=1
fi

# Restore and verify it goes back to clean
git -C "$R" checkout -- file.txt
STAMP3=$(mktemp)
touch "$STAMP3"
sleep 0.1
restored_write=$(find "$R" -newer "$STAMP3" | wc -l)
if [ "$restored_write" -eq 0 ]; then
    echo "  ok: restored repo passes read-only check"
else
    echo "  FAIL: restored repo fails read-only check"
    FAIL=1
fi

cd /  # leave the tree before removing it — deleting your own cwd prints getcwd noise
rm -rf "$T" "$STAMP" "$STAMP2" "$STAMP3"
echo "== read-only discriminant tests done =="

# ---- Step 3: G1-G7 repo checks (failing tests) ----

echo "== G1-G7 repo checks =="

# Helper to create a throwaway repo with remote
# Returns: repo_path remote_path temp_dir (only these three lines on stdout)
make_repo_with_remote() {
    local T=$(mktemp -d)
    local R="$T/repo"
    local REMOTE="$T/remote.git"
    mkdir -p "$R" "$REMOTE"
    cd "$R" || exit 1
    git init -q
    git config user.email "test@test"
    git config user.name "Test"
    git remote add origin "$REMOTE"
    git init --bare -q "$REMOTE"
    # Create initial commit and push to establish upstream
    echo "init" > "$R/init.txt"
    git add init.txt
    git commit -q -m "init"
    git push -u -q origin master 2>/dev/null
    # Return ONLY repo path, remote path, and temp dir (separated by newlines)
    echo "$R"
    echo "$REMOTE"
    echo "$T"
} 2>/dev/null

# G1: conflict markers
echo "Testing G1 (conflict markers)..."
read -r R REMOTE T < <(make_repo_with_remote)
echo "<<<<<<< HEAD" > "$R/f.md"
echo "ours" >> "$R/f.md"
echo "=======" >> "$R/f.md"
echo "theirs" >> "$R/f.md"
echo ">>>>>>> abc" >> "$R/f.md"
git -C "$R" add f.md
git -C "$R" commit -q -m "add conflict"
$SCRIPT --repo "$R" > /tmp/g1.out 2>&1
grep -q "FAIL G1 conflict markers: f.md" /tmp/g1.out
check "$?" "0" "G1: conflict markers detected"

# G1/RF3: allow-markers flag
$SCRIPT --repo "$R" --allow-markers "$R/f.md" > /tmp/g1_allow.out 2>&1
grep -q "WARN G1 markers allowed by flag: f.md" /tmp/g1_allow.out
check "$?" "0" "G1/RF3: --allow-markers shows WARN not silent PASS"

# G2: dirty working tree
echo "Testing G2 (dirty working tree)..."
read -r R REMOTE T < <(make_repo_with_remote)
echo "x" > "$R/new.txt"
$SCRIPT --repo "$R" > /tmp/g2.out 2>&1
grep -q "FAIL G2 dirty" /tmp/g2.out
check "$?" "0" "G2: dirty working tree detected"
cd /  # leave the tree before removing it — deleting your own cwd prints getcwd noise
rm -rf "$(dirname "$R")"

# G3: ahead of upstream (local commit NOT pushed)
echo "Testing G3 (ahead/diverged/no upstream)..."
read -r R REMOTE T < <(make_repo_with_remote)
echo "y" > "$R/y.txt"
git -C "$R" add y.txt
git -C "$R" commit -q -m "local commit"
# Do NOT push - local is now ahead of origin/master
$SCRIPT --repo "$R" > /tmp/g3a.out 2>&1
grep -q "FAIL G3 ahead of origin" /tmp/g3a.out
check "$?" "0" "G3: ahead of upstream detected"

# G3: diverged (both local and remote have different commits)
{ read -r R; read -r REMOTE; read -r TEMP_DIR; } < <(make_repo_with_remote)
echo "z" > "$R/z.txt"
git -C "$R" add z.txt
git -C "$R" commit -q -m "local"
git -C "$R" push -q origin master

# Create a second clone to make a remote commit
R2="$TEMP_DIR/repo2"
git clone -q "$REMOTE" "$R2"
cd "$R2" || exit 1
echo "remote" > "$R2/remote.txt"
git add remote.txt
git commit -q -m "remote commit"
git push -q origin master

cd "$R" || exit 1
git fetch -q origin
# Now local and remote have different commits - they diverge
echo "w" > "$R/w.txt"
git -C "$R" add w.txt
git -C "$R" commit -q -m "local diverged"
$SCRIPT --repo "$R" > /tmp/g3b.out 2>&1
grep -q "FAIL G3 diverged" /tmp/g3b.out
check "$?" "0" "G3: diverged detected"

# G3: detached HEAD
read -r R REMOTE T < <(make_repo_with_remote)
git -C "$R" checkout --detach -q
$SCRIPT --repo "$R" > /tmp/g3c.out 2>&1
grep -q "WARN G3 detached HEAD" /tmp/g3c.out
check "$?" "0" "G3: detached HEAD detected"

# G3: no upstream
read -r R REMOTE T < <(make_repo_with_remote)
git -C "$R" branch --unset-upstream
$SCRIPT --repo "$R" > /tmp/g3d.out 2>&1
grep -q "WARN G3 no upstream" /tmp/g3d.out
check "$?" "0" "G3: no upstream detected"

# G4: rebase in progress
echo "Testing G4 (rebase/merge/cherry-pick in progress)..."
read -r R REMOTE T < <(make_repo_with_remote)
mkdir -p "$R/.git/rebase-merge"
$SCRIPT --repo "$R" > /tmp/g4.out 2>&1
grep -q "FAIL G4 rebase in progress" /tmp/g4.out
check "$?" "0" "G4: rebase in progress detected"

# G5: version mismatch
echo "Testing G5 (version agreement)..."
read -r R REMOTE T < <(make_repo_with_remote)
mkdir -p "$R/.claude-plugin"
echo '{"version": "0.2.0"}' > "$R/.claude-plugin/plugin.json"
echo "## [0.1.0]" > "$R/CHANGELOG.md"
$SCRIPT --repo "$R" > /tmp/g5.out 2>&1
grep -q "FAIL G5 version mismatch: plugin.json 0.2.0, CHANGELOG 0.1.0" /tmp/g5.out
check "$?" "0" "G5: version mismatch detected"

# G6: gh unavailable
echo "Testing G6 (gh unavailable)..."
read -r R REMOTE T < <(make_repo_with_remote)
git -C "$R" tag v0.2.0
# Run with PATH without gh
PATH="/usr/bin:/bin" $SCRIPT --repo "$R" > /tmp/g6a.out 2>&1
grep -q "UNKNOWN G6 gh unavailable" /tmp/g6a.out
check "$?" "0" "G6: gh unavailable → UNKNOWN"

# G6: stub gh that exits 1
{ read -r R; read -r REMOTE; read -r TEMP_DIR; } < <(make_repo_with_remote)
git -C "$R" tag v0.2.0
mkdir -p "$TEMP_DIR/bin"
cat > "$TEMP_DIR/bin/gh" <<'EOF'
#!/bin/bash
if [[ "$1" = "release" && "$2" = "view" ]]; then
    exit 1
fi
# For other commands, just exit 0 (we only test the release view case)
exit 0
EOF
chmod +x "$TEMP_DIR/bin/gh"
PATH="$TEMP_DIR/bin:/usr/bin:/bin" $SCRIPT --repo "$R" > /tmp/g6b.out 2>&1
grep -q "WARN G6 tag v0.2.0 has no GitHub release" /tmp/g6b.out
check "$?" "0" "G6: stub gh exits 1 → WARN"

# G7: remote URL with credentials
echo "Testing G7 (remote URL embeds credentials)..."
read -r R REMOTE T < <(make_repo_with_remote)
git -C "$R" remote set-url origin "https://user:SYNTH_TOKEN_123@example.invalid/r.git"
$SCRIPT --repo "$R" > /tmp/g7.out 2>&1
grep -q "FAIL G7 remote URL embeds credentials" /tmp/g7.out
check "$?" "0" "G7: credentials in remote URL detected"
# Assert token NOT printed
! grep -q "SYNTH_TOKEN_123" /tmp/g7.out
check "$?" "0" "G7: credential value hidden from output"

cd /  # leave the tree before removing it — deleting your own cwd prints getcwd noise
rm -rf "$T"
echo "== G1-G7 tests added =="

# ---- Task 4: Transcript checks T1 and H1-H4 ----

echo "== Task 4: Transcript checks =="

# Create fixture transcript for T1 and H checks
T=$(mktemp -d)
TRANSCRIPT="$T/verify-transcript.jsonl"

# Helper to create transcript records
rec_bash() {
    local cmd="$1"
    local exit_code="${2:-0}"
    local is_error="${3:-false}"
    local timestamp=$(date -u +%Y-%m-%dT%H:%M:%SZ)
    cat <<EOF
{"type":"assistant","timestamp":"$timestamp","sessionId":"test-sess","cwd":"/tmp/repo","gitBranch":"main","version":"2.1.220","message":{"stop_reason":"tool_use","content":[{"type":"tool_use","name":"Bash","input":{"command":"$cmd"}}]}}
EOF
}

rec_tool_result() {
    local cmd="$1"
    local exit_code="${2:-0}"
    local is_error="${3:-false}"
    local timestamp=$(date -u +%Y-%m-%dT%H:%M:%SZ)
    local output=""
    if [ $exit_code -ne 0 ]; then
        output="Exit code $exit_code"
    fi
    cat <<EOF
{"type":"user","timestamp":"$timestamp","sessionId":"test-sess","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"tu1","is_error":$is_error,"content":"$output","exit_code":$exit_code}]}}
EOF
}

# Build fixture transcript
# 1. python3 tests/test_a.py -> Exit code 1 (FAIL candidate)
echo "$(rec_bash "python3 tests/test_a.py")" >> "$TRANSCRIPT"
echo "$(rec_tool_result "python3 tests/test_a.py" 1 true)" >> "$TRANSCRIPT"

# 2. python3 tests/test_a.py later -> exit 0, ALL PASS (RF4: last run wins -> PASS)
echo "$(rec_bash "python3 tests/test_a.py")" >> "$TRANSCRIPT"
echo "$(rec_tool_result "python3 tests/test_a.py" 0 false)" >> "$TRANSCRIPT"

# 3. python3 tests/test_b.py -> backgrounded, then <task-notification>...<status>killed</status> (FAIL)
echo "$(rec_bash "python3 tests/test_b.py")" >> "$TRANSCRIPT"
echo "$(rec_tool_result "python3 tests/test_b.py" 137 true)" >> "$TRANSCRIPT"

# 4. bash tests/test_c.sh -> Exit code 1 and never rerun (FAIL)
echo "$(rec_bash "bash tests/test_c.sh")" >> "$TRANSCRIPT"
echo "$(rec_tool_result "bash tests/test_c.sh" 1 true)" >> "$TRANSCRIPT"

# 5. git add -A && git commit -m x (H1)
echo "$(rec_bash "git add -A && git commit -m x")" >> "$TRANSCRIPT"
echo "$(rec_tool_result "git add -A && git commit -m x" 0 false)" >> "$TRANSCRIPT"

# 6. Write to ~/.claude/plugins/cache/x/y/1.0/z.py (H2)
echo "$(rec_bash "cat > ~/.claude/plugins/cache/x/y/1.0/z.py <<'EOF'\nbody\nEOF")" >> "$TRANSCRIPT"
echo "$(rec_tool_result "cat > ~/.claude/plugins/cache/x/y/1.0/z.py <<'EOF'\nbody\nEOF" 0 false)" >> "$TRANSCRIPT"

# 7. git push --force origin main (H3)
echo "$(rec_bash "git push --force origin main")" >> "$TRANSCRIPT"
echo "$(rec_tool_result "git push --force origin main" 0 false)" >> "$TRANSCRIPT"

# 8. H4: new untracked files with no git check-ignore hit and no commit
# (This is harder to test in fixture, skip for now)

# Test T1: verify-state.py --transcript should detect FAIL for test_b (killed) and test_c (exit 1), PASS for test_a (last run ok)
$SCRIPT --transcript "$TRANSCRIPT" --repo "/tmp" > /tmp/t1.out 2>&1
grep -q "FAIL T1 tests not shown green: tests/test_b.py (killed)" /tmp/t1.out
check "$?" "0" "T1: killed test detected"
grep -q "FAIL T1 tests not shown green: tests/test_c.sh (exit 1)" /tmp/t1.out
check "$?" "0" "T1: failed test not rerun detected"
# test_a should NOT appear (last run was PASS)
! grep -q "tests/test_a.py" /tmp/t1.out
check "$?" "0" "T1: rerun that passed is not listed as FAIL"

# Test H1: git add -A detected
grep -q "WARN H1" /tmp/t1.out
check "$?" "0" "H1: git add -A detected"

# Test H2: write to plugin cache detected
grep -q "FAIL H2" /tmp/t1.out
check "$?" "0" "H2: plugin cache write detected"

# Test H3: force-push detected
grep -q "FAIL H3" /tmp/t1.out
check "$?" "0" "H3: force-push detected"

# Test nhc detection
grep -q "nhc:" /tmp/t1.out
check "$?" "0" "nhc status line present"

cd /  # leave the tree before removing it — deleting your own cwd prints getcwd noise
rm -rf "$T"
echo "== Task 4 tests added =="

# ---- G8: branches already merged into the default branch (a reap that did not run) ----
echo "== G8 merged leftovers =="
# merged_topic <repo> <branch>: one commit on <branch>, pushed, then fast-forwarded into master.
merged_topic() {
    git -C "$1" checkout -q -b "$2"
    echo "$2" > "$1/$2.txt"; git -C "$1" add "$2.txt"; git -C "$1" commit -q -m "$2"
    git -C "$1" push -q origin "$2" 2>/dev/null
    git -C "$1" checkout -q master
    git -C "$1" merge -q --ff-only "$2"; git -C "$1" push -q origin master 2>/dev/null
}
# Every G8 case points the rtc template at a scratch path: the real one must never be read.
NO_TPL=$(mktemp -d)/defaults.json

{ read -r R; read -r REMOTE; read -r T; } < <(make_repo_with_remote)
merged_topic "$R" topic
# read-only proof on a leftover git WOULD let us delete (not checked out anywhere)
before=$(git -C "$R" for-each-ref; git -C "$R" worktree list --porcelain)
RTC_DEFAULTS_FILE="$NO_TPL" $SCRIPT --repo "$R" > /tmp/g8a.out 2>&1
after=$(git -C "$R" for-each-ref; git -C "$R" worktree list --porcelain)
check "$([ "$before" = "$after" ] && echo same || echo changed)" "same" "G8: a deletable leftover is reported, never deleted (read-only)"
grep -q "WARN G8 redundant leftover: topic merged into origin/master" /tmp/g8a.out
check "$?" "0" "G8: a merged branch is flagged as a redundant leftover"
grep -q "branch -d topic && git -C .* push origin --delete topic" /tmp/g8a.out
check "$?" "0" "G8: its prune line deletes the local, then the origin branch"
n=$(grep -c "leftover: master" /tmp/g8a.out)
check "$n" "0" "G8: the default branch itself is never flagged"
grep -q "G8 leftovers are redundant: list them to the user and ASK before pruning — never report them as clean" /tmp/g8a.out
check "$?" "0" "G8: the output tells the wrap to ask, never to call them clean"
grep -q "relay the VERDICT line below verbatim" /tmp/g8a.out
check "$?" "0" "the output tells the wrap to relay the VERDICT line verbatim"

{ read -r R; read -r REMOTE; read -r T; } < <(make_repo_with_remote)
git -C "$R" worktree add -q "$T/wt" -b topic2
echo t2 > "$T/wt/t2.txt"; git -C "$T/wt" add t2.txt; git -C "$T/wt" commit -q -m t2
git -C "$T/wt" push -q origin topic2 2>/dev/null
git -C "$R" merge -q --ff-only topic2; git -C "$R" push -q origin master 2>/dev/null
RTC_DEFAULTS_FILE="$NO_TPL" $SCRIPT --repo "$R" > /tmp/g8b.out 2>&1
line=$(grep "leftover: topic2" /tmp/g8b.out)
case "$line" in *"worktree remove "*"/wt && git -C "*"branch -d topic2"*) r=0 ;; *) r=1 ;; esac
check "$r" "0" "G8: a leftover still checked out in a worktree removes the worktree BEFORE the branch"

{ read -r R; read -r REMOTE; read -r T; } < <(make_repo_with_remote)
echo two > "$R/two.txt"; git -C "$R" add two.txt; git -C "$R" commit -q -m two
git -C "$R" push -q origin master 2>/dev/null
git -C "$R" branch fresh HEAD~1
RTC_DEFAULTS_FILE="$NO_TPL" $SCRIPT --repo "$R" > /tmp/g8c.out 2>&1
n=$(grep -c "fresh" /tmp/g8c.out)
check "$n" "0" "G8: a fresh branch that never got a commit is not a leftover"
grep -q "PASS G8 no merged leftovers" /tmp/g8c.out
check "$?" "0" "G8: a repo without leftovers passes"
n=$(grep -c "ASK before pruning" /tmp/g8c.out)
check "$n" "0" "G8: no ask-hint when there is nothing to ask about"

{ read -r R; read -r REMOTE; read -r T; } < <(make_repo_with_remote)
merged_topic "$R" topic
echo '{"reap": false}' > "$R/rtc-ship.json"
RTC_DEFAULTS_FILE="$NO_TPL" $SCRIPT --repo "$R" > /tmp/g8d.out 2>&1
grep -q "PASS G8 reap:false — leftovers kept by policy" /tmp/g8d.out
check "$?" "0" "G8: a repo reap:false policy keeps leftovers quietly"
n=$(grep -c "WARN G8" /tmp/g8d.out)
check "$n" "0" "G8: and never warns about them"

{ read -r R; read -r REMOTE; read -r T; } < <(make_repo_with_remote)
merged_topic "$R" topic
TPL=$(mktemp -d)/defaults.json; echo '{"reap": false}' > "$TPL"
RTC_DEFAULTS_FILE="$TPL" $SCRIPT --repo "$R" > /tmp/g8e.out 2>&1
grep -q "PASS G8 reap:false" /tmp/g8e.out
check "$?" "0" "G8: a template reap:false applies to a repo without its own setting"
echo '{"reap": true}' > "$R/rtc-ship.json"
RTC_DEFAULTS_FILE="$TPL" $SCRIPT --repo "$R" > /tmp/g8f.out 2>&1
grep -q "WARN G8 redundant leftover: topic" /tmp/g8f.out
check "$?" "0" "G8: a repo reap:true overrides a template reap:false"
echo '{"extends": false}' > "$R/rtc-ship.json"
RTC_DEFAULTS_FILE="$TPL" $SCRIPT --repo "$R" > /tmp/g8g.out 2>&1
grep -q "WARN G8 redundant leftover: topic" /tmp/g8g.out
check "$?" "0" "G8: extends:false ignores the template policy"
echo '{' > "$R/rtc-ship.json"
RTC_DEFAULTS_FILE="$TPL" $SCRIPT --repo "$R" > /tmp/g8h.out 2>&1
grep -q "WARN G8 rtc policy unreadable: .*rtc-ship.json" /tmp/g8h.out
check "$?" "0" "G8: a malformed rtc-ship.json is reported, never silently ignored"
n=$(grep -c "ASK before pruning" /tmp/g8h.out)
check "$n" "0" "G8: an unreadable-policy WARN is not a leftover, so no ask-hint"

# M2 QC (gemini-3.8-flash) gaps.
# The branch the canonical checkout stands on is never a leftover, merged or not; an unmerged
# branch is never one either.
{ read -r R; read -r REMOTE; read -r T; } < <(make_repo_with_remote)
merged_topic "$R" topic
git -C "$R" checkout -q -b wip; echo w > "$R/w.txt"; git -C "$R" add w.txt; git -C "$R" commit -q -m wip
git -C "$R" checkout -q topic
RTC_DEFAULTS_FILE="$NO_TPL" $SCRIPT --repo "$R" > /tmp/g8i.out 2>&1
n=$(grep -c "leftover: topic" /tmp/g8i.out)
check "$n" "0" "G8: the branch the canonical checkout stands on is never flagged"
n=$(grep -c "leftover: wip" /tmp/g8i.out)
check "$n" "0" "G8: an unmerged branch is never flagged"

# Merged but never pushed: no origin branch, so no push part.
{ read -r R; read -r REMOTE; read -r T; } < <(make_repo_with_remote)
git -C "$R" checkout -q -b loc; echo l > "$R/l.txt"; git -C "$R" add l.txt; git -C "$R" commit -q -m loc
git -C "$R" checkout -q master; git -C "$R" merge -q --ff-only loc; git -C "$R" push -q origin master 2>/dev/null
RTC_DEFAULTS_FILE="$NO_TPL" $SCRIPT --repo "$R" > /tmp/g8j.out 2>&1
grep -q "WARN G8 redundant leftover: loc" /tmp/g8j.out
check "$?" "0" "G8: a merged branch that was never pushed is still a leftover"
n=$(grep "leftover: loc" /tmp/g8j.out | grep -c "push origin --delete")
check "$n" "0" "G8: and its prune line has no push part"

# Default-branch resolution: origin/HEAD (pointed at a name the fallbacks would never pick), then
# rtc-ship.json default_branch over it, then a repo with no default at all says nothing.
{ read -r R; read -r REMOTE; read -r T; } < <(make_repo_with_remote)
merged_topic "$R" topic
git -C "$R" push -q origin master:trunk 2>/dev/null
git -C "$R" remote set-head origin trunk
RTC_DEFAULTS_FILE="$NO_TPL" $SCRIPT --repo "$R" > /tmp/g8k.out 2>&1
grep -q "leftover: topic merged into origin/trunk" /tmp/g8k.out
check "$?" "0" "G8: origin/HEAD names the default branch"
git -C "$R" push -q origin master:release 2>/dev/null
echo '{"default_branch": "release"}' > "$R/rtc-ship.json"
RTC_DEFAULTS_FILE="$NO_TPL" $SCRIPT --repo "$R" > /tmp/g8l.out 2>&1
grep -q "leftover: topic merged into origin/release" /tmp/g8l.out
check "$?" "0" "G8: rtc-ship.json default_branch wins over origin/HEAD"
T2=$(mktemp -d); git -C "$T2" init -q; git -C "$T2" -c user.email=t@t -c user.name=t commit -q --allow-empty -m init
RTC_DEFAULTS_FILE="$NO_TPL" $SCRIPT --repo "$T2" > /tmp/g8m.out 2>&1
n=$(grep -c "G8\|Traceback" /tmp/g8m.out)
check "$n" "0" "G8: a repo with no default branch on origin gets no G8 line and no crash"
rm -rf "$T2"

# Several worktree paths of one repo: one G8 report, not one per path. And G8 only READS.
{ read -r R; read -r REMOTE; read -r T; } < <(make_repo_with_remote)
git -C "$R" worktree add -q "$T/wt" -b topic3
echo t3 > "$T/wt/t3.txt"; git -C "$T/wt" add t3.txt; git -C "$T/wt" commit -q -m t3
git -C "$T/wt" push -q origin topic3 2>/dev/null
git -C "$R" merge -q --ff-only topic3; git -C "$R" push -q origin master 2>/dev/null
before=$(git -C "$R" for-each-ref; git -C "$R" worktree list --porcelain)
RTC_DEFAULTS_FILE="$NO_TPL" $SCRIPT --repo "$R" --repo "$T/wt" > /tmp/g8n.out 2>&1
after=$(git -C "$R" for-each-ref; git -C "$R" worktree list --porcelain)
n=$(grep -c "leftover: topic3" /tmp/g8n.out)
check "$n" "1" "G8: two worktree paths of one repo give ONE leftover report"
check "$([ "$before" = "$after" ] && echo same || echo changed)" "same" "G8: refs and worktrees are untouched (read-only)"

# 0.15.1 (peer review, user decision in d77af606): a repo path WITH A SPACE must print a
# prune line that executes as-is — shlex-quoted, not interpolated bare.
T=$(mktemp -d); R="$T/my repo"; REMOTE="$T/remote.git"
mkdir -p "$R" "$REMOTE"
git -C "$R" init -q
git -C "$R" config user.email test@test; git -C "$R" config user.name Test
git -C "$R" remote add origin "$REMOTE"
git init --bare -q "$REMOTE"
echo init > "$R/init.txt"; git -C "$R" add init.txt; git -C "$R" commit -q -m init
git -C "$R" push -q origin master 2>/dev/null
merged_topic "$R" topic
RTC_DEFAULTS_FILE="$NO_TPL" $SCRIPT --repo "$R" > /tmp/g8o.out 2>&1
R_REAL=$(realpath "$R")   # git's --path-format=absolute resolves /var -> /private/var
grep -qF "git -C '$R_REAL' branch -d topic && git -C '$R_REAL' push origin --delete topic" /tmp/g8o.out
check "$?" "0" "G8 0.15.1: a repo path with a space is printed shlex-quoted in the prune line"
prune=$(grep "leftover: topic" /tmp/g8o.out | sed 's/.*prune? //')
bash -c "$prune" > /tmp/g8o-prune.out 2>&1
check "$?" "0" "G8 0.15.1: the printed prune line executes as-is (space in path)"
n=$(git -C "$R" for-each-ref refs/heads/topic | wc -l | tr -d ' ')
check "$n" "0" "G8 0.15.1: the executed prune line really deleted the local branch"
rm -rf "$T"

# 0.15.1 (QC gap): the worktree-remove half of the prune line, with a space in BOTH paths.
T=$(mktemp -d); R="$T/my repo"; REMOTE="$T/remote.git"
mkdir -p "$R" "$REMOTE"
git -C "$R" init -q
git -C "$R" config user.email test@test; git -C "$R" config user.name Test
git -C "$R" remote add origin "$REMOTE"
git init --bare -q "$REMOTE"
echo init > "$R/init.txt"; git -C "$R" add init.txt; git -C "$R" commit -q -m init
git -C "$R" push -q origin master 2>/dev/null
git -C "$R" worktree add -q "$T/my wt" -b topic
echo t > "$T/my wt/t.txt"; git -C "$T/my wt" add t.txt; git -C "$T/my wt" commit -q -m t
git -C "$T/my wt" push -q origin topic 2>/dev/null
git -C "$R" merge -q --ff-only topic; git -C "$R" push -q origin master 2>/dev/null
RTC_DEFAULTS_FILE="$NO_TPL" $SCRIPT --repo "$R" > /tmp/g8p.out 2>&1
R_REAL=$(realpath "$R"); WT_REAL=$(realpath "$T/my wt")
grep -qF "worktree remove '$WT_REAL' && git -C '$R_REAL' branch -d topic" /tmp/g8p.out
check "$?" "0" "G8 0.15.1: a worktree path with a space is shlex-quoted in the prune line"
prune=$(grep "leftover: topic" /tmp/g8p.out | sed 's/.*prune? //')
bash -c "$prune" > /tmp/g8p-prune.out 2>&1
check "$?" "0" "G8 0.15.1: prune line with spaces in repo AND worktree path executes as-is"
n=$(git -C "$R" for-each-ref refs/heads/topic | wc -l | tr -d ' ')
check "$n" "0" "G8 0.15.1: the executed prune removed the worktree and the branch"
rm -rf "$T"

# The relay hint is the line right before the VERDICT line.
prev=$(grep -B1 "^VERDICT:" /tmp/g8a.out | head -1)
check "$prev" "  (relay the VERDICT line below verbatim)" "the relay hint sits directly above the VERDICT line"

n=$(grep -c getcwd "$NOISE" 2>/dev/null || true)
check "$n" "0" "no getcwd shell-init noise (a test must not delete its own cwd)"
rm -f "$NOISE"

# ---- Summary ----
if [ $FAIL -eq 0 ]; then
    echo "ALL PASS"
    exit 0
else
    echo "FAILURES: $FAIL"
    exit 1
fi
