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
(none may be refused). Needs no router tree. Exit 0 pass, 1 fail."""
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
texts = {}
for k, p in SCRIPTS.items():
    s = open(p, encoding="utf-8").read()
    a = s.find("# REAPER-PATCHPATH-BEGIN"); b = s.find("# REAPER-PATCHPATH-END")
    texts[k] = s[a:b] if 0 <= a < b else ""
check("each gate carries the function", all(texts.values()))
check("the three copies are the same text", len(set(texts.values())) == 1)

spec = importlib.util.spec_from_file_location("pii_mod", SCRIPTS["pii"]); pii = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pii)
ppp = pii.patch_path_problems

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
                   ("a binary file followed by a text hunk", binary), ("a quoted (non-ASCII) file name", quoted)):
    r = ppp(text.encode())
    check("accepted: " + name, r == [], r)
for name, text in (("a hunk labelled with one file and aimed at another", lying),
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
        if ppp(open(f, "rb").read()):
            bad += 1
            if bad <= 5: print("   refused: " + os.path.basename(f))
check("every patch and overlay of this repository passes (%d file(s))" % n, n > 0 and bad == 0, bad)

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
