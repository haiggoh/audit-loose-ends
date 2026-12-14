"""obs 0141 / D19: --session is a PREFIX of the transcript filename and a no-match exits
loudly (never a silent unfiltered list); --title selects by the LAST customTitle record per
transcript (single match selects, several list-and-fail, none fails)."""
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "audit-scan.py"
spec = importlib.util.spec_from_file_location("ale_d19", SCRIPT)
A = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(A)

_TMP = tempfile.mkdtemp(prefix="ale-d19-")
_PROJ = Path(_TMP) / "proj-x"
_PROJ.mkdir(parents=True)
_ID_A, _ID_B, _ID_C = "aaaa1111", "bbbb2222", "cccc3333"


def _write(sid, title=None):
    p = _PROJ / f"{sid}.jsonl"
    with open(p, "w") as fh:
        fh.write(json.dumps({"sessionId": sid, "type": "user",
                             "message": {"role": "user", "content": "hi"}}) + "\n")
        if title:
            fh.write(json.dumps({"sessionId": sid, "customTitle": title}) + "\n")
    return str(p)


_FA = _write(_ID_A, "📡 Mistral Large 4 (Le Chonk) · 3c")
_FB = _write(_ID_B, "🧭 waypoints work · 9z")
_FC = _write(_ID_C)  # no title
# 0.16.1: a session never given a custom title shows its LAST aiTitle as the window name
_ID_E, _ID_F = "eeee5555", "ffff6666"
_FE = str(_PROJ / f"{_ID_E}.jsonl")
with open(_FE, "w") as _fh:
    for _t in ("early-ai-title-sss", "late-ai-title-ttt"):
        _fh.write(json.dumps({"type": "ai-title", "sessionId": _ID_E, "aiTitle": _t}) + "\n")
# a custom title outranks any aiTitle, even one written after it
_FF = _write(_ID_F, "custom-wins-uuu")
with open(_FF, "a") as _fh:
    _fh.write(json.dumps({"type": "ai-title", "sessionId": _ID_F, "aiTitle": "ai-loses-vvv"}) + "\n")
# retitled session: an OLD customTitle matches, the LAST one does not -> must not select
_ID_D = "dddd4444"
_FD = _write(_ID_D, "retired-title-qqq")
with open(_FD, "a") as _fh:
    _fh.write(json.dumps({"sessionId": _ID_D, "customTitle": "current-title-rrr"}) + "\n")


class _Args:
    file = None; project = None; all_projects = True
    session = None; title = None
    last = 1; since = None; exclude = []


def _find(**kw):
    a = _Args()
    for k, v in kw.items():
        setattr(a, k, v)
    return A.find_transcripts(a)


def test_d19_session_prefix_and_title():
    _saved = A.PROJECTS_DIR
    try:
        setattr(A, "PROJECTS_DIR", _TMP)

        # --session is a prefix of the filename, not a substring anywhere (a 2-hex '3c' used to
        # substring-match dozens of random ids and print an unfiltered list)
        assert _find(session=_ID_B) == [_FB]
        # "1111" is INSIDE aaaa1111 but not its prefix: a substring filter would select it
        try:
            _find(session="1111")
            raise AssertionError("a mid-id fragment must not select (prefix only), and must exit")
        except SystemExit as e:
            assert "no session id starts with '1111'" in str(e), str(e)

        # --title: single match selects by the LAST customTitle record
        assert _find(title="Le Chonk) · 3c") == [_FA]
        # only the LAST customTitle counts: a retired title selects nothing, the current one does
        assert _find(title="current-title-rrr") == [_FD]
        try:
            _find(title="retired-title-qqq")
            raise AssertionError("a retired (non-last) customTitle must not select")
        except SystemExit as e:
            assert "no transcript" in str(e), str(e)
        # aiTitle fallback (0.16.1): the LAST aiTitle names an un-customised window
        assert _find(title="late-ai-title-ttt") == [_FE]
        for gone in ("early-ai-title-sss", "ai-loses-vvv"):
            try:
                _find(title=gone)
                raise AssertionError(f"{gone!r} is not the window title and must not select")
            except SystemExit as e:
                assert "no transcript" in str(e), str(e)
        assert _find(title="custom-wins-uuu") == [_FF]
        # several matches: listed on stderr, non-zero
        err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err):
                _find(title="·")
            raise AssertionError("multi-match --title must exit non-zero")
        except SystemExit as e:
            assert "matched 2 transcripts" in str(e), str(e)
        assert f"candidate {_ID_A}.jsonl" in err.getvalue() and f"candidate {_ID_B}.jsonl" in err.getvalue(), \
            "each candidate is listed on stderr"
        # a later empty customTitle (title cleared) is the LAST record: the old title is gone
        assert _find(title="current-title-rrr") == [_FD]
        with open(_FD, "a") as fh:
            fh.write(json.dumps({"sessionId": _ID_D, "customTitle": ""}) + "\n")
            fh.write(json.dumps(["customTitle", "not a dict"]) + "\n")   # must not crash
        try:
            _find(title="current-title-rrr")
            raise AssertionError("a cleared (empty last) customTitle must not select")
        except SystemExit as e:
            assert "no transcript" in str(e), str(e)
        # no match: non-zero
        try:
            _find(title="no-such-title-xyz")
            raise AssertionError("no-match --title must exit non-zero")
        except SystemExit as e:
            assert "no transcript" in str(e), str(e)
    finally:
        setattr(A, "PROJECTS_DIR", _saved)
