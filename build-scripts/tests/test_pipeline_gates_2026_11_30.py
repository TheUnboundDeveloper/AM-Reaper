#!/usr/bin/env python3
"""Release pipeline hardening from the review of 2026-11-30 (F-2 .. F-6).

F-4  reaper_piicheck.py   a file the generic detectors do not read as text (a binary type, over 32 MiB, binary
                          content) was skipped whole - the deny-list too, and silently. The deny-list now searches
                          every such file as bytes (and inside gzip / xz), and the summary counts and names them.
F-2  ci/check_overlays.py the "any content" allow list holds only what an overlay uses today; a file that is model
                          identity for one model is refused in another model's overlay.
F-3  ci/container_build.sh  the provenance check also compares the release/src-rt and platform trees when the
                          record carries them; the platform tree goes into the evidence.
F-6  ci/container_build.sh  tracked files of the cached toolchain are compared with its commit (a warning for
                          now); the versions of the installed build tools go into the evidence.
F-5  release.yml          the tag and the run id reach the scripts through the environment; the model part of a
                          tag is letters, digits, '-' and '_' only; a run id typed by hand must be a build run not
                          started by a pull request; an image committed in the tagged tree is not published.

Runs the two Python gates for real; checks the shell and workflow files by reading them (and bash -n / a YAML parse
when the host has them). Needs no router tree. Exit 0 pass, 1 fail."""
import gzip, importlib.util, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BS = os.path.dirname(HERE)
REPO = os.path.dirname(BS)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:800] if detail else ""))

# ------------------------------------------------------------------ F-4
PII = os.path.join(BS, "reaper_piicheck.py")
SECRET = "zebra-quartz-not-a-real-value"
with tempfile.TemporaryDirectory() as td:
    dl = os.path.join(td, "deny.txt"); open(dl, "w").write("# test entry\n" + SECRET + "\n")
    w = os.path.join(td, "w"); os.mkdir(w)
    open(os.path.join(w, "small.txt"), "w").write("a line\n" + SECRET + "\n")
    with open(os.path.join(w, "big.txt"), "wb") as f:           # over the 32 MiB limit of the generic detectors
        f.write(b"x" * (33 * 1024 * 1024)); f.write(b"\nZEBRA-Quartz-Not-A-Real-Value\n")
    open(os.path.join(w, "nul.txt"), "wb").write(b"\0\0header\n" + SECRET.encode() + b"\n")
    open(os.path.join(w, "blob.bin"), "wb").write(b"\x7fELF" + SECRET.encode())
    with gzip.open(os.path.join(w, "packed.tar.gz"), "wb") as f: f.write(b"member text\n" + SECRET.encode() + b"\n")
    open(os.path.join(w, "clean.bin"), "wb").write(b"\x7fELF nothing here")
    r = subprocess.run([sys.executable, PII, "--root", w, "--denylist", dl, "--denylist-env", "NO_SUCH_ENV",
                        "--allowlist", os.path.join(td, "none"), w], capture_output=True, text=True)
    out = r.stdout + r.stderr
    check("F-4 the gate fails and never prints the entry", r.returncode == 1 and SECRET not in out and SECRET.upper() not in out.upper(), out[-600:])
    for name, why in (("small.txt", "a text file, as before"), ("big.txt", "a file over the size limit (other letter case)"),
                      ("nul.txt", "a file with binary content"), ("blob.bin", "a binary type"), ("packed.tar.gz", "inside a gzip file")):
        check("F-4 deny-list entry found in " + why, re.search(r"^\s+%s:\d+\s+deny-list entry #1" % re.escape(name), out, re.M) is not None, out[-900:])
    check("F-4 a clean binary file is not reported", "clean.bin:" not in out)
    check("F-4 the summary says how many files were not read as text, and names the non-binary-type ones",
          re.search(r"not read as text by the generic detectors: 5 file\(s\)", out) is not None
          and "big.txt (over 32 MiB)" in out and "nul.txt (binary content)" in out, out[:700])
    os.remove(os.path.join(w, "small.txt")); os.remove(os.path.join(w, "big.txt")); os.remove(os.path.join(w, "nul.txt"))
    os.remove(os.path.join(w, "blob.bin")); os.remove(os.path.join(w, "packed.tar.gz"))
    r = subprocess.run([sys.executable, PII, "--root", w, "--denylist", dl, "--denylist-env", "NO_SUCH_ENV",
                        "--allowlist", os.path.join(td, "none"), w], capture_output=True, text=True)
    check("F-4 a tree with only a clean binary passes", r.returncode == 0 and "OK: no personal data found" in r.stdout, r.stdout + r.stderr)

# ------------------------------------------------------------------ F-2
spec = importlib.util.spec_from_file_location("ov_mod", os.path.join(BS, "ci", "check_overlays.py")); ov = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ov)
check("F-2 the any-content list is down to the build flags file", ov.IDENTITY_TEXT == {"release/src-rt/target.mak"}, ov.IDENTITY_TEXT)
check("F-2 the channel-list shim is identity for GT-BE98 only", ov.IDENTITY_TEXT_MODELS == {"release/src/router/rc/reaper_chanlist_shim.c": ("GT-BE98",)})
HEAD = "From 0000000000000000000000000000000000000000 Mon Sep 17 00:00:00 2001\nSubject: [PATCH] x\n\n---\n"
def hunk(path, added):
    return "diff --git a/%s b/%s\nindex 1111111..2222222 100644\n--- a/%s\n+++ b/%s\n@@ -1 +1,2 @@\n keep\n+%s\n" % (path, path, path, path, added)
with tempfile.TemporaryDirectory() as td:
    def probs(model, body):
        p = os.path.join(td, "%s.patch" % model); open(p, "w", newline="\n").write(HEAD + body); return ov.check(model, p)
    other = [m for m in sorted(ov.MODEL_BANNER) if m != "GT-BE98"][0]
    shim = hunk("release/src/router/rc/reaper_chanlist_shim.c", "int x;")
    check("F-2 the shim in the GT-BE98 overlay is not reported", not any("reaper_chanlist_shim.c" in p for p in probs("GT-BE98", shim)))
    check("F-2 the shim in another model's overlay is reported", any("reaper_chanlist_shim.c" in p and "GT-BE98 only" in p for p in probs(other, shim)), probs(other, shim))
    gone = hunk("release/src/router/www/Tools_Sysinfo.asp", "<script>x()</script>")
    check("F-2 a page that left the allow list is an unexpected file again", any("Tools_Sysinfo.asp: unexpected file" in p for p in probs(other, gone)), probs(other, gone))
n = bad = 0
for model in sorted(ov.MODEL_BANNER):
    p = os.path.join(REPO, "overlays", "%s.patch" % model)
    if os.path.exists(p):
        n += 1; pr = ov.check(model, p)
        if pr: bad += 1; print("   %s: %s" % (model, pr[:2]))
check("F-2 every overlay of this repository still passes (%d)" % n, n > 0 and bad == 0)

# ------------------------------------------------------------------ F-3 / F-6
cb = open(os.path.join(BS, "ci", "container_build.sh"), encoding="utf-8").read()
check("F-3 the build and platform trees are compared when the record made from the series carries them",
      '"$ROUTER_TREE" "$SRC_RT_TREE" "$PLAT_TREE" <<\'PY\'' in cb
      and 'extra = {"release/src-rt": sys.argv[4], "release/src-rt-5.04behnd.4916": sys.argv[5]}' in cb
      and '(r.get("source_tree_from_series") or {}).get(key)' in cb and "source tree MISMATCH for {r['version']} in {key}" in cb)
check("F-3 the platform tree is computed and written to the evidence",
      'PLAT_TREE="$(git rev-parse "HEAD:release/src-rt-5.04behnd.4916" 2>/dev/null || echo none)"' in cb and "SOURCE_TREE_PLATFORM=$PLAT_TREE" in cb)
check("F-6 the cached toolchain's tracked files are compared with its commit (after the commit id check)",
      0 < cb.find("toolchain commit mismatch") < cb.find("git -C /opt/am-toolchains status --porcelain --untracked-files=no"))
check("F-6 the installed build-tool versions go into the evidence (a .log, which the build uploads)",
      "dpkg-query -W -f='${Package} ${Version}\\n' > \"$OUT_DIR/apt-versions-${MODEL}-${VARIANT}.log\"" in cb)
bash = shutil.which("bash")
if bash:
    r = subprocess.run([bash, "-n", os.path.join(BS, "ci", "container_build.sh")], capture_output=True, text=True)
    check("container_build.sh parses (bash -n)", r.returncode == 0, r.stderr[:500])
# the assertion itself, run with a record: cut the python out of the shell file and feed it
m = re.search(r'python3 - "\$REPO_DIR/provenance/manifest.json" [^\n]*<<\'PY\'\n(.*?)\nPY\n', cb, re.S)
check("F-3 the assertion program can be cut out", m is not None)
if m:
    import json
    with tempfile.TemporaryDirectory() as td:
        prog = os.path.join(td, "a.py"); open(prog, "w").write(m.group(1))
        man = os.path.join(td, "m.json")
        def run(rec, router, srcrt, plat):
            json.dump({"releases": [rec]}, open(man, "w"))
            r = subprocess.run([sys.executable, prog, man, "7", router, srcrt, plat], capture_output=True, text=True)
            return r.returncode, r.stdout + r.stderr
        full = {"version": "vT", "patch_count": 7, "source_tree": {"release/src/router": "bb", "release/src-rt": "zz"},
                "source_tree_from_series": {"release/src/router": "aa", "release/src-rt": "cc"}}
        rc_, o = run(full, "aa", "cc", "pp")
        check("F-3 all recorded trees match: pass, and the unrecorded platform tree is only printed", rc_ == 0 and o.count("[MATCH]") == 2 and "no recorded release/src-rt-5.04behnd.4916" in o, o)
        rc_, o = run(full, "aa", "XX", "pp")
        check("F-3 a different build tree fails the build", rc_ == 1 and "MISMATCH" in o and "release/src-rt" in o, o)
        rc_, o = run(full, "XX", "cc", "pp")
        check("F-3 a different router tree fails the build (as before)", rc_ == 1 and "MISMATCH" in o, o)
        full["source_tree_from_series"]["release/src-rt-5.04behnd.4916"] = "pp"
        rc_, o = run(full, "aa", "cc", "QQ")
        check("F-3 a recorded platform tree is enforced too", rc_ == 1 and "release/src-rt-5.04behnd.4916" in o, o)
        old = {"version": "vO", "patch_count": 7, "source_tree": {"release/src/router": "aa", "release/src-rt": "zz"}}
        rc_, o = run(old, "aa", "anything", "pp")
        check("F-3 an old record without series trees still passes on the router tree alone", rc_ == 0 and o.count("[MATCH]") == 1, o)

# ------------------------------------------------------------------ F-5
wf = open(os.path.join(REPO, ".github", "workflows", "release.yml"), encoding="utf-8").read()
check("F-5 the tag and the run id reach the scripts through the environment",
      "INPUT_TAG: ${{ inputs.tag }}" in wf and 'TAG="$INPUT_TAG"' in wf and "INPUT_RUN_ID: ${{ inputs.run_id }}" in wf
      and 'SRC_RUN="$INPUT_RUN_ID"' in wf and 'TAG="${{ inputs.tag }}"' not in wf and 'SRC_RUN="${{ inputs.run_id }}"' not in wf)
a = wf.find('MODEL="${TAG#${VERSION}-}"'); b = wf.find("*[!A-Za-z0-9_-]*) echo"); c = wf.find('echo "tag=$TAG"')
check("F-5 the model part of the tag is checked before anything is handed to later steps", 0 < a < b < c, (a, b, c))
check("F-5 a run id typed by hand: a number, a run of the build workflow, not started by a pull request",
      'case "$SRC_RUN" in *[!0-9]*)' in wf and "--json workflowName,event,headBranch" in wf
      and '[ "$run_wf" != "$want_wf" ] || [ "$run_ev" = "pull_request" ] || [ "$run_ev" = "pull_request_target" ]' in wf
      and wf.find('SRC_RUN="$INPUT_RUN_ID"') < wf.find("gh run view") < wf.find('gh run download "$SRC_RUN"'))
check("F-5 an image committed in the tagged tree is refused unless the repository variable allows it",
      "ALLOW_IN_TREE: ${{ vars.REAPER_ALLOW_IN_TREE_RELEASE }}" in wf
      and wf.find('[ ${#imgs[@]} -gt 0 ] && [ "$ALLOW_IN_TREE" != "true" ]') < wf.find('echo "== in-tree assets: $d ($M)"'))
pb = os.path.join(REPO, ".github", "workflows", "public-build.yml")
check("F-5 the build workflow has a name line the run check can read", re.search(r"^name: \S", open(pb, encoding="utf-8").read(), re.M) is not None)
try:
    import yaml
    doc = yaml.safe_load(wf)
    steps = doc["jobs"]["publish"]["steps"]
    check("release.yml parses as YAML (%d steps)" % len(steps), len(steps) >= 4)
    if bash:
        badrun = []
        for i, st in enumerate(steps):
            if "run" in st:
                script = re.sub(r"\$\{\{[^}]*\}\}", "X", st["run"])
                r = subprocess.run([bash, "-n"], input=script, capture_output=True, text=True)
                if r.returncode: badrun.append((st.get("name", i), r.stderr[:200]))
        check("every run block of release.yml parses (bash -n)", not badrun, badrun)
except ImportError:
    print("note: no PyYAML on this host - release.yml was not parsed")

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
