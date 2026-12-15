#!/usr/bin/env python3
"""The provenance replay unpacks the OpenSSL source archive when a release's record needs it (REAPER-PROV-OSSL).

WHY. .github/workflows/verify-provenance.yml replays the patch series onto the pinned upstream base, release by
release, and compares the tree with the record. The OpenSSL 3.5 source is not in the series (too large for a patch):
it ships as overlays/openssl-3.5-source.tar.gz. The replay unpacked that archive only when the OpenSSL folder was
not there yet. On the 3006.102.10 base the folder is always there, because upstream ships OpenSSL 3.5 itself. As long
as the archive equalled the base's copy nothing showed. v4.1.0 updates OpenSSL (3.5.9 to 3.5.10): its record holds
the new folder, the replay kept the base's, and the first run of the workflow after v4.1.0 would have reported
"source tree MISMATCH" for a release whose build is right (the build script unpacks the archive every time).

WHAT CHANGED. The replay unpacks the archive at the first release whose record the series alone does not reproduce,
once per run, after the archive's sha256 and its per-file list were checked (REAPER-ARCHLIST). A release the series
reproduces by itself is left as it is.

WHAT IT DOES. Lifts the replay step out of the workflow file and runs it, under bash with the real git, against a
small made-up upstream and lean repository: three releases, the third recorded with a newer folder that only the
archive brings. Runs the same step as the previous commit had it (when git can show it): that one must fail on the
third release. Then an archive with a file outside the folder, and a missing list. Needs no router tree.
Exit 0 pass, 1 fail, 77 skipped (no bash or no git)."""
import hashlib, io, os, re, shutil, subprocess, sys, tarfile, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BS = os.path.dirname(HERE)
REPO = os.path.dirname(BS)
WF = os.path.join(REPO, ".github", "workflows", "verify-provenance.yml")
CHK = os.path.join(BS, "ci", "check_platform_archive.py")
BASH, GIT = shutil.which("bash"), shutil.which("git")
if not BASH or not GIT:
    print("SKIP: bash and git are needed"); sys.exit(77)
if os.name == "nt":
    print("SKIP: the replay step is a Linux shell step (run this test in the suite's Linux environment)"); sys.exit(77)

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:900] if detail else ""))

def step_of(text):
    """the run: block of the replay step, dedented"""
    m = re.search(r"^      - name: Apply patches to each checkpoint and assert the source tree\n        run: \|\n((?:          .*\n|\n)+)", text, re.M)
    if not m:
        return ""
    return "".join(l[10:] if l.startswith("          ") else l for l in m.group(1).splitlines(True))

cur = open(WF, encoding="utf-8").read()
step = step_of(cur)
check("the replay step is found in the workflow", bool(step) and "git am --keep-cr" in step)
check("the archive is unpacked when the record needs it, once per run (not: when the folder is missing)",
      '[ "$ossl_done" = 0 ]' in step and '!= "$expected" ]; then' in step and "ossl_done=1" in step
      and "[ ! -d release/src/router/openssl-3.5 ]" not in step)
a, b, c = step.find('sha256sum "$ossl"'), step.find("check_platform_archive.py --kind openssl"), step.find('tar -xzf "$ossl"')
check("the archive's sha256, then its per-file list, then tar", 0 < a < b < c, (a, b, c))
check("the workflow checks out the checker it calls", re.search(r"sparse-checkout: \|\n(?:\s+\S+\n)*\s+build-scripts/ci\n", cur) is not None)
check("a change to the archive's list wakes the workflow", "- 'overlays/openssl-3.5-source.*'" in cur)

def sh(args, cwd, env=None, **kw):
    return subprocess.run(args, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, **kw)

D = "release/src/router/openssl-3.5"
def build(td, outside=False, with_list=True):
    """-> (work dir, env). upstream = the base (folder v1); reaper = 3 patches, the archive (folder v2), the checker;
    plan.tsv = three releases, the third recorded with folder v2."""
    genv = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com", GIT_COMMITTER_NAME="t",
                GIT_COMMITTER_EMAIL="t@example.com", GIT_CONFIG_NOSYSTEM="1", HOME=td)
    src = os.path.join(td, "src"); os.makedirs(os.path.join(src, D)); os.makedirs(os.path.join(src, "release/src/router/rc"))
    def w(rel, text):
        p = os.path.join(src, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", newline="\n").write(text)
    def g(*a):
        r = sh([GIT] + list(a), src, genv)
        if r.returncode: raise RuntimeError(r.stdout)
        return r.stdout.strip()
    g("init", "-q"); g("config", "core.autocrlf", "false")
    w(D + "/VERSION.dat", "PATCH=9\n"); w(D + "/crypto.c", "int v = 9;\n")
    w("release/src/router/config_base", "RTCONFIG_OPENSSL35=y\n"); w("release/src/router/rc/a.c", "int a;\n")
    g("add", "-A"); g("commit", "-q", "-m", "base"); base = g("rev-parse", "HEAD")
    trees = []
    for n in (1, 2):
        w("release/src/router/rc/a.c", "int a = %d;\n" % n); g("add", "-A"); g("commit", "-q", "-m", "change %d" % n)
        trees.append(g("rev-parse", "HEAD:release/src/router"))
    # the folder update: a real commit that exports no patch
    w(D + "/VERSION.dat", "PATCH=10\n"); w(D + "/crypto.c", "int v = 10;\n"); w(D + "/new.c", "int n;\n")
    g("add", "-A"); g("commit", "-q", "-m", "openssl: updated")
    w("release/src/router/rc/a.c", "int a = 3;\n"); g("add", "-A"); g("commit", "-q", "-m", "change 3")
    trees.append(g("rev-parse", "HEAD:release/src/router"))
    work = os.path.join(td, "work"); rp = os.path.join(work, "reaper")
    os.makedirs(os.path.join(rp, "patches")); os.makedirs(os.path.join(rp, "overlays")); os.makedirs(os.path.join(rp, "build-scripts", "ci"))
    g("format-patch", "-q", base + "..HEAD", "-o", os.path.join(rp, "patches"), "-N", "--", ".", ":(exclude)" + D)
    pt = sorted(os.listdir(os.path.join(rp, "patches")))
    assert len(pt) == 3, pt
    ar = os.path.join(rp, "overlays", "openssl-3.5-source.tar.gz")
    with tarfile.open(ar, "w:gz") as t:
        for f in ("VERSION.dat", "crypto.c", "new.c"):
            t.add(os.path.join(src, D, f), arcname=D + "/" + f)
        if outside:
            data = b"int evil;\n"; ti = tarfile.TarInfo("release/src/router/rc/zz.c"); ti.size = len(data); ti.mode = 0o644
            t.addfile(ti, io.BytesIO(data))
    open(ar[:-7] + ".sha256", "w", newline="\n").write(hashlib.sha256(open(ar, "rb").read()).hexdigest() + "  openssl-3.5-source.tar.gz\n")
    shutil.copy(CHK, os.path.join(rp, "build-scripts", "ci", "check_platform_archive.py"))
    if with_list:
        r = sh([sys.executable, CHK, "--kind", "openssl", "t", ar, ar[:-7] + ".list", "--relist"], td)
    up = os.path.join(work, "upstream"); os.makedirs(up)
    r = sh([GIT, "clone", "-q", src, up], td, genv); assert r.returncode == 0, r.stdout
    for a in (["checkout", "-q", base], ["config", "user.email", "p@ci.local"], ["config", "user.name", "p"]):
        sh([GIT] + a, up, genv)
    rt = os.path.join(td, "rt"); os.makedirs(rt, exist_ok=True)
    open(os.path.join(rt, "plan.tsv"), "w", newline="\n").write("".join("v%d\t%d\t%s\n" % (i + 1, i + 1, t) for i, t in enumerate(trees)))
    env = dict(genv, RUNNER_TEMP=rt)
    return work, env

def run_step(text, **kw):
    td = tempfile.mkdtemp(prefix="prov_")
    try:
        work, env = build(td, **kw)
        sf = os.path.join(td, "step.sh"); open(sf, "w", newline="\n").write(text)
        r = sh([BASH, sf], work, env, timeout=180)
        folder = ""
        p = os.path.join(work, "upstream", D, "VERSION.dat")
        if os.path.isfile(p): folder = open(p).read().strip()
        stray = os.path.isfile(os.path.join(work, "upstream", "release/src/router/rc/zz.c"))
        return r.returncode, r.stdout, folder, stray
    finally:
        shutil.rmtree(td, ignore_errors=True)

if step:
    rc, out, folder, stray = run_step(step)
    check("replay: the three releases reproduce (the third with the archive)", rc == 0 and out.count("[MATCH]") == 3 and "MISMATCH" not in out, out[-900:])
    check("replay: the archive is unpacked once, at the third release, after the first two matched without it",
          out.count("source overlay") == 1 and out.find("[MATCH] v2") < out.find("source overlay") < out.find("[MATCH] v3") and folder == "PATCH=10",
          out[-900:])
    check("replay: the per-file check ran before the unpack", out.find("matches its list") != -1 and out.find("matches its list") < out.find("source overlay"), out[-700:])

    rc, out, folder, stray = run_step(step, outside=True)
    check("an archive with a file outside the OpenSSL folder: refused, nothing unpacked",
          rc != 0 and "outside the folders" in out and not stray and folder == "PATCH=9", out[-700:])
    rc, out, folder, stray = run_step(step, with_list=False)
    check("an archive with no per-file list: refused, nothing unpacked", rc != 0 and "no per-file list" in out and folder == "PATCH=9", out[-500:])

    # the step as the previous commit had it: it must fail on the third release (that is the defect)
    r = sh([GIT, "show", "HEAD:.github/workflows/verify-provenance.yml"], REPO)
    old = step_of(r.stdout) if r.returncode == 0 else ""
    if old and "[ ! -d release/src/router/openssl-3.5 ]" in old:
        rc, out, folder, stray = run_step(old)
        check("the step as it was (unpack only when the folder is missing): the third release does NOT reproduce",
              rc != 0 and "v3: source tree MISMATCH" in out and out.count("[MATCH]") == 2 and folder == "PATCH=9", out[-700:])
    else:
        print("note: the previous form of the step is not at HEAD any more - its failing run is left out")

# the real manifest: the newest release on the current base is recorded with the folder the archive holds
try:
    import json
    m = json.load(open(os.path.join(REPO, "provenance", "manifest.json"), encoding="utf-8"))
    tree = open(os.path.join(REPO, "overlays", "openssl-3.5-source.tree"), encoding="utf-8").read().strip()
    check("the archive's recorded tree id is a git tree id", re.match(r"^[0-9a-f]{40}$", tree) is not None, tree)
    check("the manifest's newest release is verifiable and has a series record", bool(m["releases"][0].get("verifiable")) and "source_tree_from_series" in m["releases"][0])
except Exception as e:
    check("the manifest and the archive's tree file can be read", False, e)

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
