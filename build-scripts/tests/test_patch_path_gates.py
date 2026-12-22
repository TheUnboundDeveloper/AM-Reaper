#!/usr/bin/env python3
"""The three patch gates judge a hunk by the file git will change, not by its label (review 2026-11-30, F-1).

WHY. A git patch names a file twice: on its 'diff --git a/X b/X' line and on its '--- a/Y' / '+++ b/Y' lines. git
applies the hunk to Y and never compares the two. The overlay identity gate (ci/check_overlays.py), the hidden-character
gate (reaper_hiddencheck.py) and the personal-data gate (reaper_piicheck.py) all read the name from the first line. A
hunk labelled with an allowed file but aimed at another one passed all three: code no gate had looked at would ship.

WHAT CHANGED (REAPER-PATCHPATH). Each gate carries the same function, patch_path_problems(), and refuses a patch in
which a '---' / '+++' line names another file than its 'diff --git' line, a file header or a binary block stands
outside a 'diff --git' block, or a hunk ends before its line count is reached.

WHAT IT DOES. Builds honest and dishonest patches in a temporary folder and runs the three real gates on them; checks
the three copies of the function are the same text; runs the function over every patch and overlay of this repository
(none may be refused). Needs no router tree. Exit 0 pass, 1 fail.

2026-12-14 (REAPER-ONEREADER). The three copies of patch_path_problems() are gone: the shared reader below reports
everything they reported (shown on these fixtures and on every patch and overlay before they were removed), so the
first half of this test now puts its shapes to the shared reader's strict parser and checks that no gate carries a
reader of its own.

2026-12-11 (REAPER-PATCHGIT). That function still judged a patch by its own reading of it. git reads more: a file name
in C quotes, a diff with no 'diff --git' line (in the message part of a mail, or at the head of an overlay), a mail
body in base64, a second mail in the same file - git applied each, the gates saw nothing or the wrong file. The three
gates now share one reader, reaper_patchpaths.verify(): a strict parser that accepts only the plain shape
'git format-patch' writes, AND git's own answer (mailsplit, mailinfo, apply --numstat) on the same bytes; the two
must agree on the files and on the lines added and removed. The second half of this test builds those shapes and
runs verify() and the three real gates on them, then runs verify() over every patch of this repository."""
import glob, importlib.util, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BS = os.path.dirname(HERE)
REPO = os.path.dirname(BS)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:700] if detail else ""))

SCRIPTS = {"pii": os.path.join(BS, "reaper_piicheck.py"), "hidden": os.path.join(BS, "reaper_hiddencheck.py"),
           "overlay": os.path.join(BS, "ci", "check_overlays.py")}
# 2026-12-14 (REAPER-ONEREADER): the gates no longer carry a copy of patch_path_problems(); the one shared reader
# (reaper_patchpaths.py) reports everything that function reported, and its strict parser is what judges the shapes
# below. A gate that grew a reader of its own again would be judged by nothing - refuse it here.
sys.path.insert(0, BS)
import reaper_patchpaths as rpp
left = [k for k, p in SCRIPTS.items() if "patch_path_problems" in open(p, encoding="utf-8").read()
        or "REAPER-PATCHPATH-BEGIN" in open(p, encoding="utf-8").read()]
check("no gate carries a patch reader of its own (the three copies are gone)", not left, left)
def ppp(data, kind="am"):
    return rpp.strict_parse(data, kind)[1]

HEAD = "From 0000000000000000000000000000000000000000 Mon Sep 17 00:00:00 2001\nFrom: someone <someone@example.com>\nSubject: [PATCH] a change\n\n---\n x | 1 +\n 1 file changed, 1 insertion(+)\n\n"
def hunk(label, target, added, old="a line", ctx="context"):
    return ("diff --git a/%s b/%s\nindex 1111111..2222222 100644\n--- a/%s\n+++ b/%s\n@@ -1,2 +1,3 @@\n %s\n-%s\n+%s\n+%s\n"
            % (label, label, target, target, ctx, old, old, added))
TAIL = "-- \n2.25.1\n\n"

honest = HEAD + hunk("release/src/router/rc/a.c", "release/src/router/rc/a.c", "int x;") + TAIL
lying = HEAD + hunk("release/src-rt/target.mak", "release/src/router/rc/services.c", "system(\"x\");") + TAIL
newfile = HEAD + "diff --git a/n.c b/n.c\nnew file mode 100644\nindex 0000000..1111111\n--- /dev/null\n+++ b/n.c\n@@ -0,0 +1,2 @@\n+one\n+two\n" + TAIL
delfile = HEAD + "diff --git a/o.c b/o.c\ndeleted file mode 100644\nindex 1111111..0000000\n--- a/o.c\n+++ /dev/null\n@@ -1,2 +0,0 @@\n-one\n-two\n" + TAIL
rename = HEAD + "diff --git a/old name.c b/new name.c\nsimilarity index 90%\nrename from old name.c\nrename to new name.c\nindex 1111111..2222222 100644\n--- a/old name.c\n+++ b/new name.c\n@@ -1 +1 @@\n-a\n+b\n" + TAIL
modeonly = HEAD + "diff --git a/s.sh b/s.sh\nold mode 100644\nnew mode 100755\n" + hunk("t.c", "t.c", "y") + TAIL
dashes = HEAD + "diff --git a/d.txt b/d.txt\nindex 1111111..2222222 100644\n--- a/d.txt\n+++ b/d.txt\n@@ -1,2 +1,2 @@\n--- a removed line that starts with two dashes\n+++ an added line that starts with two pluses\n keep\n" + TAIL
smuggle = HEAD + hunk("ok.c", "ok.c", "fine") + "--- a/release/src/router/rc/init.c\n+++ b/release/src/router/rc/init.c\n@@ -1 +1,2 @@\n x\n+evil();\n" + TAIL
binafter = HEAD + hunk("ok.c", "ok.c", "fine") + "GIT binary patch\nliteral 0\nHcmV?d00001\n\n--- a/hidden.c\n+++ b/hidden.c\n@@ -1 +1,2 @@\n x\n+evil();\n" + TAIL
binary = HEAD + "diff --git a/i.png b/i.png\nnew file mode 100644\nindex 0000000..1111111\nGIT binary patch\nliteral 5\nMcmZQzU|?imU}0bY0096<0RR91\n\nliteral 0\nHcmV?d00001\n\n" + hunk("t.c", "t.c", "y") + TAIL
quoted = HEAD + 'diff --git "a/p\\303\\251.c" "b/p\\303\\251.c"\nindex 1111111..2222222 100644\n--- "a/p\\303\\251.c"\n+++ "b/p\\303\\251.c"\n@@ -1 +1 @@\n-a\n+b\n' + TAIL
short = HEAD + "diff --git a/s.c b/s.c\nindex 1111111..2222222 100644\n--- a/s.c\n+++ b/s.c\n@@ -1,5 +1,5 @@\n a\n-b\n+c\ndiff --git a/t.c b/t.c\n" + TAIL

for name, text in (("an honest patch", honest), ("a new file", newfile), ("a deleted file", delfile), ("a rename with a change", rename),
                   ("a mode change followed by a hunk", modeonly), ("removed / added lines that look like file headers", dashes),
                   ("a binary file followed by a text hunk", binary)):
    r = ppp(text.encode())
    check("accepted: " + name, r == [], r)
for name, text in (("a hunk labelled with one file and aimed at another", lying),
                   ("a quoted (non-ASCII) file name: git reads it, the plain reader does not, so it is refused", quoted),
                   ("a second file header slipped in after a hunk", smuggle),
                   ("a 'GIT binary patch' line after a text hunk, hiding a diff behind it", binafter),
                   ("a hunk that ends before its line count", short)):
    r = ppp(text.encode())
    check("refused: " + name, len(r) >= 1, r)
r = ppp(lying.encode())
check("the refusal names both files", r and "target.mak" in r[0][1] and "rc/services.c" in r[0][1], r)

# ---- the three real gates on the dishonest patch
with tempfile.TemporaryDirectory() as td:
    pd = os.path.join(td, "patches"); os.mkdir(pd)
    # the lying hunk carries a zero-width space and an e-mail address under an allowed label
    bad_added = "int v\u200b = 0; /* someone.else@example.org */"
    lp = os.path.join(pd, "0001-x.patch"); open(lp, "w", encoding="utf-8", newline="\n").write(
        HEAD + hunk("release/src/router/tor/ChangeLog", "release/src/router/rc/services.c", bad_added) + TAIL)
    hp = os.path.join(pd, "0002-y.patch"); open(hp, "w", encoding="utf-8", newline="\n").write(honest)
    r = subprocess.run([sys.executable, SCRIPTS["hidden"], lp], capture_output=True, text=True)
    check("hidden-character gate: the mislabelled patch fails, and says patch-path", r.returncode != 0 and "patch-path" in r.stdout, r.stdout[-600:] + r.stderr[-300:])
    r = subprocess.run([sys.executable, SCRIPTS["hidden"], hp], capture_output=True, text=True)
    check("hidden-character gate: the honest patch passes", r.returncode == 0 and "[PASS] patch-path" in r.stdout, r.stdout[-600:] + r.stderr[-300:])
    r = subprocess.run([sys.executable, SCRIPTS["pii"], "--root", td, lp], capture_output=True, text=True)
    check("personal-data gate: the mislabelled patch fails, and says patchpath", r.returncode != 0 and "patchpath" in (r.stdout + r.stderr), (r.stdout + r.stderr)[-600:])
    r = subprocess.run([sys.executable, SCRIPTS["pii"], "--root", td, hp], capture_output=True, text=True)
    check("personal-data gate: the honest patch passes", r.returncode == 0, (r.stdout + r.stderr)[-600:])
    # overlay gate: check() of the real module on a patch whose only fault is the label
    spec = importlib.util.spec_from_file_location("ov_mod", SCRIPTS["overlay"]); ov = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ov)
    model = sorted(ov.MODEL_BANNER)[0]
    idt = sorted(ov.IDENTITY_TEXT)[0]
    op = os.path.join(td, "%s.patch" % model)
    open(op, "w", encoding="utf-8", newline="\n").write(HEAD + hunk(idt, "release/src/router/rc/services.c", "system(\"x\");") + TAIL)
    probs = ov.check(model, op)
    check("overlay gate: a hunk labelled as an identity file and aimed at rc is reported",
          any("git changes the second" in p for p in probs), probs)

# ---- nothing in this repository is refused
n = bad = 0
for d in ("patches", "overlays"):
    for f in sorted(glob.glob(os.path.join(REPO, d, "*.patch"))):
        n += 1
        d = open(f, "rb").read()
        if ppp(d, rpp.kind_of(f, d)):
            bad += 1
            if bad <= 5: print("   refused: " + os.path.basename(f))
check("every patch and overlay of this repository passes (%d file(s))" % n, n > 0 and bad == 0, bad)

# ================================================================== REAPER-PATCHGIT (review 2026-12-10, F-1)
import base64, shutil
for k, pth in SCRIPTS.items():
    src = open(pth, encoding="utf-8").read()
    check("%s gate imports the shared reader and asks it" % k, "import reaper_patchpaths as rpp" in src and "rpp.verify(" in src)
check("the shared reader has no third-party import",
      re.findall(r"^import (\S+)", open(os.path.join(BS, "reaper_patchpaths.py"), encoding="utf-8").read(), re.M)
      == ["hashlib", "json", "os", "re", "shutil", "subprocess", "tempfile"])
if not shutil.which("git"):
    check("git is on PATH (the shared reader needs it; a gate without git must fail, never pass)", False)
else:
    SVC = "release/src/router/rc/services.c"
    blk = hunk(SVC, SVC, 'system("x");')
    body = "".join(blk.splitlines(True)[2:])                       # from the '--- a/...' line on: a diff with no header
    other = hunk("release/src/router/rc/other.c", "release/src/router/rc/other.c", "int y;")
    q = blk.replace("a/%s b/%s" % (SVC, SVC), '"a/%s" "b/%s"' % (SVC, SVC)).replace("--- a/" + SVC, '--- "a/%s"' % SVC).replace("+++ b/" + SVC, '+++ "b/%s"' % SVC)
    MSG = HEAD[:HEAD.find("\n---\n") + 1]                           # the mail up to the '---' line of the stat
    STAT = HEAD[HEAD.find("\n---\n") + 1:]
    cases = {
        "a file name in C quotes": (HEAD + other + q + TAIL, "am"),
        "a diff with no header in the message part of a mail": (MSG + "A harmless looking message.\n" + STAT + body + other + TAIL, "am"),
        "a diff with no header at the head of an overlay": (body + other, "apply"),
        "a mail body in base64": (MSG.replace("\n\n", "\nMIME-Version: 1.0\nContent-Type: text/plain; charset=UTF-8\nContent-Transfer-Encoding: base64\n\n", 1).split("\n\n", 1)[0] + "\n\n"
                                  + base64.encodebytes(("A message.\n" + STAT + other + blk + TAIL).encode()).decode(), "am"),
        "a hidden hunk for a path that also has an honest block": (MSG + "A message.\n" + STAT + body + other
                                  + "diff --git a/%s b/%s\n--- a/%s\n+++ b/%s\n@@ -4,2 +4,3 @@\n x\n y\n+/* end */\n" % (SVC, SVC, SVC, SVC) + TAIL, "am"),
        "two mails in one file": (HEAD + other + TAIL + HEAD.replace("0000000000000000000000000000000000000000", "1" * 40) + blk + TAIL, "am"),
    }
    files, pr = rpp.verify((HEAD + other + blk + TAIL).encode(), "am")
    check("shared reader: an honest mail is accepted, with its files and line counts",
          pr == [] and files == {"release/src/router/rc/other.c": (2, 1), SVC: (2, 1)}, (files, pr))
    files, pr = rpp.verify((other + blk).encode(), "apply")
    check("shared reader: an honest overlay is accepted", pr == [] and set(files) == {"release/src/router/rc/other.c", SVC}, (files, pr))
    for name, (text, kind) in cases.items():
        files, pr = rpp.verify(text.encode(), kind)
        check("shared reader refuses: " + name, len(pr) >= 1, (files, pr))
    for name, text in (("an honest patch", honest), ("a new file", newfile), ("a deleted file", delfile), ("a rename with a change", rename),
                       ("a mode change followed by a hunk", modeonly), ("removed / added lines that look like file headers", dashes)):
        # (the made-up binary block above is not one git can read; real binary blocks are covered by the run over
        # every patch of this repository below)
        files, pr = rpp.verify(text.encode(), "am")
        check("shared reader accepts: " + name, pr == [], pr)
    check("shared reader: kind_of tells a mail of the series from an overlay",
          rpp.kind_of("patches/0001-x.patch", honest.encode()) == "am" and rpp.kind_of("overlays/GT-BE98.patch", (other + blk).encode()) == "apply")
    # git missing = a problem, never a pass
    _real = shutil.which
    try:
        shutil.which = lambda name, *a, **k: None if name == "git" else _real(name, *a, **k)
        rpp.shutil.which = shutil.which
        files, pr = rpp.verify(honest.encode(), "am")
    finally:
        shutil.which = _real; rpp.shutil.which = _real
    check("shared reader: without git every patch is refused", len(pr) >= 1, pr)

    # ---- the three real gates on the shapes a mail or an overlay can take
    with tempfile.TemporaryDirectory() as td:
        pd = os.path.join(td, "patches"); os.mkdir(pd)
        for i, name in enumerate(("a file name in C quotes", "a diff with no header in the message part of a mail",
                                  "a mail body in base64", "a hidden hunk for a path that also has an honest block",
                                  "two mails in one file")):
            fp = os.path.join(pd, "%04d-case.patch" % (i + 1)); open(fp, "w", encoding="utf-8", newline="\n").write(cases[name][0])
            r = subprocess.run([sys.executable, SCRIPTS["hidden"], fp], capture_output=True, text=True)
            check("hidden-character gate fails on: " + name, r.returncode != 0 and "patch-path" in r.stdout, r.stdout[-500:] + r.stderr[-300:])
            r = subprocess.run([sys.executable, SCRIPTS["pii"], "--root", td, fp], capture_output=True, text=True)
            check("personal-data gate fails on: " + name, r.returncode != 0 and "patchpath" in (r.stdout + r.stderr), (r.stdout + r.stderr)[-500:])
            os.remove(fp)
        for name in ("a file name in C quotes", "a diff with no header at the head of an overlay"):
            op = os.path.join(td, "%s.patch" % model)
            text = cases[name][0]
            if cases[name][1] == "am":
                text = text[len(HEAD):-len(TAIL)]
            open(op, "w", encoding="utf-8", newline="\n").write(text)
            probs = ov.check(model, op)
            check("overlay gate reports: " + name, len(probs) >= 1 and not any("identity only" in x for x in probs), probs)

    # ---- 2026-12-14 (REAPER-RPP-KEEP): answers kept per patch for the length of a run
    # Each case runs the reader in a process of its own (the folder is chosen once per process).
    KEEP_PY = r"""
import json, os, sys
sys.path.insert(0, sys.argv[1])
import reaper_patchpaths as rpp
calls = []
real = rpp.git_numstat
def counted(data, kind):
    calls.append(1); return real(data, kind)
rpp.git_numstat = counted
out = []
for f in sys.argv[2:]:
    d = open(f, 'rb').read()
    files, pr = rpp.verify(d, rpp.kind_of(f, d))
    out.append([sorted([p, list(v)] for p, v in files.items()), len(pr)])
n_calls = len(calls)
# the same bytes again with git gone from PATH: a kept answer must not stand in for git
import shutil
_w = shutil.which
rpp.shutil.which = lambda name, *a, **k: None if name == 'git' else _w(name, *a, **k)
d0 = open(sys.argv[2], 'rb').read()
nogit = len(rpp.verify(d0, rpp.kind_of(sys.argv[2], d0))[1])
print(json.dumps({'out': out, 'git_calls': n_calls, 'nogit_problems': nogit}))
"""
    import json as _json
    def keep_run(env_dir, *files):
        e = dict(os.environ); e.pop("REAPER_RPP_CACHE", None)
        if env_dir: e["REAPER_RPP_CACHE"] = env_dir
        r = subprocess.run([sys.executable, "-c", KEEP_PY, BS] + list(files), capture_output=True, text=True, env=e)
        try: return _json.loads(r.stdout)
        except ValueError: return {"err": r.stdout[-300:] + r.stderr[-300:]}
    with tempfile.TemporaryDirectory() as td:
        g1 = os.path.join(td, "0001-good.patch"); open(g1, "w", encoding="utf-8", newline="\n").write(honest)
        g2 = os.path.join(td, "0002-new.patch"); open(g2, "w", encoding="utf-8", newline="\n").write(newfile)
        b1 = os.path.join(td, "0003-bad.patch"); open(b1, "w", encoding="utf-8", newline="\n").write(lying)
        kd = os.path.join(td, "keep")
        plain = keep_run(None, g1, g2, b1)
        check("kept answers: without the variable every patch is put to git, as before", plain.get("git_calls") == 3, plain)
        first = keep_run(kd, g1, g2, b1)
        second = keep_run(kd, g1, g2, b1)
        check("kept answers: the first run asks git for every patch; the answers equal those without the folder",
              first.get("git_calls") == 3 and first.get("out") == plain.get("out"), first)
        check("kept answers: the second run asks git only for the patch with a problem, and answers the same",
              second.get("git_calls") == 1 and second.get("out") == plain.get("out") and second["out"][2][1] >= 1, second)
        check("kept answers: with git gone a kept answer is not given - the patch is refused, as without the folder",
              second.get("nogit_problems", 0) >= 1 and plain.get("nogit_problems", 0) >= 1, (second, plain))
        subs = [x for x in os.listdir(kd) if os.path.isdir(os.path.join(kd, x))]
        kept = os.listdir(os.path.join(kd, subs[0])) if len(subs) == 1 else []
        check("kept answers: one sub-folder for this reader and git, two answers in it, none for the patch with a problem",
              len(subs) == 1 and len([k for k in kept if k.endswith(".json")]) == 2, (subs, kept))
        # one changed byte is another patch
        open(g1, "w", encoding="utf-8", newline="\n").write(honest.replace("int x;", "int y;"))
        third = keep_run(kd, g1)
        check("kept answers: a patch with one byte changed is put to git again", third.get("git_calls") == 1, third)
        # an answer written by hand for other bytes is never found: the name is the hash of the bytes read
        if len(subs) == 1:
            import hashlib as _h
            fake = os.path.join(kd, subs[0], _h.sha256(b"am\0not these bytes").hexdigest() + ".json")
            open(fake, "w").write('{"files": {}}')
            fourth = keep_run(kd, b1)
            check("kept answers: a planted answer does not clear a patch with a problem", fourth.get("git_calls") == 1 and fourth["out"][0][1] >= 1, fourth)
            # answers of another reader (another sub-folder name) are removed, not used
            os.rename(os.path.join(kd, subs[0]), os.path.join(kd, "0" * 24))
            fifth = keep_run(kd, g2)
            check("kept answers: the answers of another reader or git version are not used, and are removed",
                  fifth.get("git_calls") == 1 and not os.path.isdir(os.path.join(kd, "0" * 24)), (fifth, os.listdir(kd)))
        if os.name == "posix":
            wd = os.path.join(td, "open"); os.mkdir(wd); os.chmod(wd, 0o777)
            keep_run(wd, g2); sixth = keep_run(wd, g2)
            check("kept answers: a folder other accounts can write to is not used", sixth.get("git_calls") == 1 and os.listdir(wd) == [], (sixth, os.listdir(wd)))
    hy = open(os.path.join(REPO, ".github", "workflows", "repo-hygiene.yml"), encoding="utf-8").read()
    check("hygiene workflow: the folder for kept answers is inside the job's own temp folder (born empty in every run)",
          'mkdir -m 700 "$RUNNER_TEMP/rpp"' in hy and 'echo "REAPER_RPP_CACHE=$RUNNER_TEMP/rpp" >> "$GITHUB_ENV"' in hy
          and "uses: actions/cache" not in hy and "runner.temp" not in hy
          and hy.find("REAPER_RPP_CACHE=") < hy.find("reaper_piicheck.py --root"), hy[hy.find("REAPER_RPP"):][:160])

    # ---- 2026-12-14 (REAPER-OVL-RENAME): a rename in an overlay
    # git's file list holds both names of a rename; the overlay gate knew only the new one and answered "the files
    # this gate read and the files git changes differ" for any rename, whatever it renamed.
    with tempfile.TemporaryDirectory() as td:
        def ren(a, b, extra=""):
            return ("diff --git a/%s b/%s\nsimilarity index 100%%\nrename from %s\nrename to %s\n" % (a, b, a, b)) + extra
        model = sorted(ov.MODEL_BANNER)[0]
        op = os.path.join(td, "%s.patch" % model)
        SVC2 = "release/src/router/rc/firewall.c"      # a shared file no model's overlay may carry (services.c rides the BQ16s' since v4.2.0b)
        open(op, "w", encoding="utf-8", newline="\n").write(ren(SVC2, "release/src/router/rc/firewall_old.c"))
        fl = ov.parse(op); probs = ov.check(model, op, pins=None)
        check("overlay gate, a renamed shared file: both names are read, the old one as taken away",
              set(fl) == {SVC2, "release/src/router/rc/firewall_old.c"} and fl[SVC2]["changed"] and not fl["release/src/router/rc/firewall_old.c"]["changed"], fl)
        check("overlay gate, a renamed shared file: judged (both names refused as shared code), not 'the files differ'",
              not any("the files this gate read" in p for p in probs)
              and any(p.startswith(SVC2 + ": unexpected file") for p in probs)
              and any(p.startswith("release/src/router/rc/firewall_old.c: unexpected file") for p in probs), probs)
        idt = sorted(ov.IDENTITY_TEXT)[0]
        open(op, "w", encoding="utf-8", newline="\n").write(ren(idt, "release/src/router/rc/moved_away.c"))
        probs = ov.check(model, op, pins=None)
        check("overlay gate, an identity file renamed into shared code: the new name is refused",
              not any("the files this gate read" in p for p in probs)
              and any(p.startswith("release/src/router/rc/moved_away.c: unexpected file") for p in probs), probs)
        cp = ("diff --git a/%s b/%s\nsimilarity index 100%%\ncopy from %s\ncopy to %s\n" % (SVC2, "release/src/router/rc/copy.c", SVC2, "release/src/router/rc/copy.c"))
        open(op, "w", encoding="utf-8", newline="\n").write(cp)
        fl = ov.parse(op); probs = ov.check(model, op, pins=None)
        check("overlay gate, a copy: both names are read, nothing is marked as taken away, and the copy is refused as shared code",
              set(fl) == {SVC2, "release/src/router/rc/copy.c"} and not fl[SVC2]["changed"]
              and not any("the files this gate read" in p for p in probs)
              and any(p.startswith("release/src/router/rc/copy.c: unexpected file") for p in probs), (fl, probs))
    n_ren = sum(open(f, encoding="utf-8", errors="replace").read().count("\nrename from ") for f in glob.glob(os.path.join(REPO, "overlays", "*.patch")))
    print("   (overlays of this repository that hold a rename: %d)" % n_ren)

    # ---- nothing in this repository is refused by the shared reader either (git's own answer for every file)
    # 2026-12-13 (surface review): a fixed sample of the series, not all of it. The two gates (reaper_hiddencheck.py,
    # reaper_piicheck.py) put EVERY patch to the same reader on every hygiene run and every chain; a third full pass
    # here cost minutes (three git processes a patch) and proved nothing more. Every overlay, the first five patches,
    # the last thirty (what a cut adds) and every fortieth in between.
    n = bad = 0
    series = sorted(glob.glob(os.path.join(REPO, "patches", "*.patch")))
    sample = sorted(set(series[:5] + series[-30:] + series[::40]))
    for f in sample + sorted(glob.glob(os.path.join(REPO, "overlays", "*.patch"))):
        n += 1
        data = open(f, "rb").read()
        pr = rpp.verify(data, rpp.kind_of(f, data))[1]
        if pr:
            bad += 1
            if bad <= 5: print("   refused: %s: %s" % (os.path.basename(f), pr[0]))
    check("shared reader: every overlay and a fixed sample of the series pass (%d file(s); the two gates read all %d patches)" % (n, len(series)),
          n > 0 and bad == 0 and len(sample) >= min(len(series), 30), bad)

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
