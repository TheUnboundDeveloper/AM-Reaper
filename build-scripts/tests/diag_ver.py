"""One source for the diagnostics version (maintainer tooling item 14, owner 2026-12-08).

The version lives in ONE place: the `VER="REAPER-DIAG vX.Y.Z"` line of release/src/router/others/reaper_diag. The
Diagnostics page shows the same text (www/Reaper_Diag.asp, kept equal by test_diag_version_single_source.py). Tests
used to carry the literal version - the v1.3.63 bump of 2026-12-08 edited 13 of them plus the marker file. They now
ask this module for the line the script itself carries, so a bump edits the script and the page and nothing here.

Not a test (no test_ prefix): imported by the tests beside it (their own folder is first on sys.path).
"""
import re

VER_RE = re.compile(r'^VER="(REAPER-DIAG v\d+\.\d+\.\d+)"$', re.M)


def version(diag_text):
    """'REAPER-DIAG vX.Y.Z' from the script text, or None when it has no well-formed VER line."""
    m = VER_RE.search(diag_text or "")
    return m.group(1) if m else None


def ver_line(diag_text):
    """The script's own VER line - `ver_line(d) in d` is true exactly when the script has a well-formed one."""
    v = version(diag_text)
    return 'VER="%s"' % v if v else "\0(no VER line in reaper_diag)"


def page_span(diag_text):
    """What the Diagnostics page must show for this script's version."""
    v = version(diag_text)
    return "%s</span>" % v if v else "\0(no VER line in reaper_diag)"
