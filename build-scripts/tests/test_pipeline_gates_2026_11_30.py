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
# v4.2.0a (2026-12-21): four shared files ride the BQ16 and BQ16 Pro overlays until the next cut takes them into the tree
V420A = ("BQ16", "BQ16_PRO")
# v4.2.0b (2026-12-22): eight more, same rule
# v4.2.0c (2026-12-27): rc/watchdog.c, the two BQ16s
check("F-2 model-scoped files: the GT-BE98 channel-list shim, and the v4.2.0a / v4.2.0b files of the two BQ16s",
      ov.IDENTITY_TEXT_MODELS == {"release/src/router/rc/reaper_chanlist_shim.c": ("GT-BE98",),
                                  "release/src/router/rc/reaper_legacy_blobs_shim.c": V420A, "release/src/router/rc/Makefile": V420A,
                                  "release/src/router/www/Reaper_Network.asp": V420A, "release/src-rt/version.conf": V420A,
                                  "release/src/router/rc/reaper_meshchan.c": V420A, "release/src/router/rc/services.c": V420A,
                                  "release/src/router/rc/lan.c": V420A, "release/src/router/rc/rc.h": V420A,
                                  "release/src/router/shared/defaults.c": V420A, "release/src/router/www/Reaper_MLO.asp": V420A,
                                  "release/src/router/www/Reaper_WPS.asp": V420A, "release/src/router/www/Reaper_AiMesh.asp": V420A,
                                  "release/src/router/rc/watchdog.c": V420A},
      ov.IDENTITY_TEXT_MODELS)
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
    mk = hunk("release/src/router/rc/Makefile", "x:")
    check("v4.2.0a a model-scoped file in a BQ16 Pro overlay is not reported", not any("rc/Makefile" in p for p in probs("BQ16_PRO", mk)), probs("BQ16_PRO", mk))
    check("v4.2.0a the same file in another model's overlay is reported", any("rc/Makefile" in p and "BQ16" in p for p in probs("GT-BE98", mk)), probs("GT-BE98", mk))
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
      '"$ROUTER_TREE" "$SRC_RT_TREE" "$PLAT_TREE" "${REAPER_PUBLISH:-0}" "$MODEL" "$MODEL_TREE" "$MODEL_TREE_SRC_RT" "$MODEL_TREE_PLAT" <<\'PY\'' in cb
      and 'extra = {"release/src-rt": sys.argv[4], "release/src-rt-5.04behnd.4916": sys.argv[5]}' in cb
      and '(r.get("source_tree_from_series") or {}).get(key)' in cb and "source tree MISMATCH for {r['version']} in {key}" in cb)
check("F-3 the platform tree is computed and written to the evidence",
      'PLAT_TREE="$(git rev-parse "HEAD:release/src-rt-5.04behnd.4916" 2>/dev/null || echo none)"' in cb and "SOURCE_TREE_PLATFORM=$PLAT_TREE" in cb)
check("F-6 the cached toolchain's tracked files are compared with its commit (after the commit id check)",
      0 < cb.find("toolchain commit mismatch") < cb.find("git -C /opt/am-toolchains status --porcelain --untracked-files=no"))
check("F-6 (2026-12-06) a toolchain cache that differs from its commit, or cannot be read, stops the build",
      '::error::toolchain cache: $TC_DIRTY tracked file(s) differ' in cb and "::warning::toolchain cache" not in cb
      and cb.count("exit 1", cb.find("if ! TC_STAT="), cb.find('echo "   tracked files match the commit"')) == 2)
wf = open(os.path.join(os.path.dirname(BS), ".github", "workflows", "public-build.yml"), encoding="utf-8").read()
pull = wf[wf.find("- name: Pull the clean-room image"):]
pull = pull[:pull.find("\n      - name:", 10)]
check("F-6 (2026-12-06) the clean-room image is pulled by digest from both registries, and the digest is checked",
      re.search(r"IMG_DIGEST=sha256:[0-9a-f]{64}\n", pull) is not None and 'SRC="ubuntu@$IMG_DIGEST"' in pull
      and 'MIRROR="public.ecr.aws/docker/library/ubuntu@$IMG_DIGEST"' in pull and 'docker pull -q "$IMG"' not in pull
      and 'grep -q "@$IMG_DIGEST\\$"' in pull, pull[:400])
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
        def run(rec, router, srcrt, plat, publish="0"):
            json.dump({"releases": [rec]}, open(man, "w"))
            r = subprocess.run([sys.executable, prog, man, "7", router, srcrt, plat, publish], capture_output=True, text=True)
            return r.returncode, r.stdout + r.stderr
        # 2026-12-06 (F-3, second half): no record for the series = a warning for a test build, an error when publishing
        other = {"version": "vX", "patch_count": 6, "source_tree": {"release/src/router": "aa", "release/src-rt": "zz"}}
        rc_, o = run(other, "aa", "cc", "pp", "0")
        check("F-3 no record for the series, test build: a warning, the build goes on", rc_ == 0 and "::warning::no recorded provenance" in o, o)
        rc_, o = run(other, "aa", "cc", "pp", "1")
        check("F-3 no record for the series, publishing build: an error, the build stops", rc_ == 1 and "::error::no recorded provenance" in o, o)
        json.dump({"releases": [other]}, open(man, "w"))
        r6 = subprocess.run([sys.executable, prog, man, "7", "aa", "cc", "pp"], capture_output=True, text=True)
        check("F-3 called without the publish argument (verify-provenance.yml): a warning, as before", r6.returncode == 0 and "::warning::" in r6.stdout, r6.stdout)
        cbx = open(os.path.join(BS, "ci", "container_build.sh"), encoding="utf-8").read()
        check("F-3 the workflow tells the build whether it publishes", 'REAPER_PUBLISH="${{ inputs.publish && \'1\' || \'0\' }}"' in
              open(os.path.join(REPO, ".github", "workflows", "public-build.yml"), encoding="utf-8").read()
              and '"$PLAT_TREE" "${REAPER_PUBLISH:-0}" "$MODEL" ' in cbx)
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
        # 2026-12-11 (REAPER-MODELTREE): the trees above are taken before the platform archive and the overlay; a
        # record of what is COMPILED for a model (model_trees) is compared when the cut wrote one
        def runm(rec, model, mt, publish="0"):
            json.dump({"releases": [rec]}, open(man, "w"))
            r = subprocess.run([sys.executable, prog, man, "7", "aa", "cc", "pp", publish, model] + mt, capture_output=True, text=True)
            return r.returncode, r.stdout + r.stderr
        mrec = {"version": "vM", "patch_count": 7, "source_tree": {"release/src/router": "aa", "release/src-rt": "zz"},
                "model_trees": {"GT-BE98": {"release/src/router": "m1", "release/src-rt": "m2", "release/src-rt-5.04behnd.4916": "m3"}}}
        rc_, o = runm(mrec, "GT-BE98", ["m1", "m2", "m3"], "1")
        check("F-8 the compiled trees of a model match their record: pass", rc_ == 0 and o.count("compiled release/") == 3, o)
        # 2026-12-14 (REAPER-MODELTREE-STAGE): the record is written at the cut without a checkout; until the clean
        # room has shown the same ids once, a difference is reported and the build goes on ("warn", or no gate named);
        # a release marked "enforce" stops on it, and a publishing build then needs a record for its model
        rc_, o = runm(mrec, "GT-BE98", ["m1", "m2", "XX"], "1")
        check("F-8 no gate named: a different compiled tree is a warning with both ids, the build goes on",
              rc_ == 0 and "::warning::compiled tree MISMATCH for GT-BE98" in o and "expected m3" in o and "got      XX" in o
              and o.count("[MATCH]") >= 2, o)
        rc_, o = runm(dict(mrec, model_trees_gate="warn"), "GT-BE98", ["XX", "m2", "m3"], "1")
        check("F-8 gate warn: the same", rc_ == 0 and "::warning::compiled tree MISMATCH" in o and "::error::" not in o, o)
        enf = dict(mrec, model_trees_gate="enforce")
        rc_, o = runm(enf, "GT-BE98", ["m1", "m2", "XX"], "0")
        check("F-8 gate enforce: a different compiled tree fails the build", rc_ == 1 and "::error::compiled tree MISMATCH for GT-BE98" in o, o)
        rc_, o = runm(enf, "GT-BE98", ["m1", "m2", "m3"], "1")
        check("F-8 gate enforce: matching trees pass", rc_ == 0 and o.count("compiled release/") == 3, o)
        rc_, o = runm(mrec, "BQ16", ["b1", "b2", "b3"], "1")
        check("F-8 a model with no record, no gate named: a warning that prints this build's trees, in a publishing build too",
              rc_ == 0 and "::warning::no recorded post-overlay trees for BQ16" in o and "b3" in o, o)
        rc_, o = runm(enf, "BQ16", ["b1", "b2", "b3"], "1")
        check("F-8 gate enforce: a publishing build of a model with no record stops", rc_ == 1 and "::error::no recorded post-overlay trees for BQ16" in o, o)
        rc_, o = runm(enf, "BQ16", ["b1", "b2", "b3"], "0")
        check("F-8 gate enforce: a test build of a model with no record goes on with a warning", rc_ == 0 and "::warning::no recorded post-overlay trees" in o, o)
        check("F-8 the compiled trees go into the evidence",
              "MODEL_TREE_SRC_RT=$MODEL_TREE_SRC_RT" in cbx and "MODEL_TREE_PLATFORM=$MODEL_TREE_PLAT" in cbx
              and "git add -A -f >/dev/null 2>&1" in cbx)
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
# 2026-12-11 (REAPER-RUNID): the run is asked for by its number and judged on six facts - the workflow FILE (the old
# test compared the workflow's name, which any workflow file can carry), started by hand, a release branch, this
# repository, finished green, and built from the very commit the tag names.
check("F-5 a run id typed by hand: a number, and the run itself is asked",
      'case "$SRC_RUN" in *[!0-9]*)' in wf and 'gh api "repos/$GITHUB_REPOSITORY/actions/runs/$SRC_RUN"' in wf
      and "[.path, .event, .head_branch, .head_sha, .status, .conclusion, .head_repository.full_name]" in wf
      and "--json workflowName,event,headBranch" not in wf and "want_wf" not in wf
      and wf.find('SRC_RUN="$INPUT_RUN_ID"') < wf.find("gh api \"repos/$GITHUB_REPOSITORY/actions/runs/$SRC_RUN\"") < wf.find('gh run download "$SRC_RUN"'))
check("F-5 the run must be the build workflow's file, started by hand, on a release branch of this repository",
      'case "$run_path" in .github/workflows/public-build.yml|.github/workflows/public-build.yml@*) ;;' in wf
      and '[ "$run_ev" = "workflow_dispatch" ] ||' in wf and 'case "$run_br" in Dev-Uni|Uni-Main) ;;' in wf
      and '[ "$run_repo" = "$GITHUB_REPOSITORY" ] ||' in wf)
# 2026-12-13 (surface review): "green" was the whole run's conclusion, which a failed publish leg turns red - the
# very case a typed run id is for. Over, and either green or with every build job of THIS model successful.
check("F-5 the run must be over, green or with this model's build jobs all successful, and have built the commit the tag names",
      '[ "$run_st" = "completed" ] || bad=' in wf and 'if [ "$run_st" = "completed" ] && [ "$run_res" != "success" ]; then' in wf
      and 'actions/runs/$SRC_RUN/jobs?per_page=100' in wf and wf.count('$1 == m " MCP" || $1 == m " noMCP"') == 2
      and '{ [ "$run_st" = "completed" ] && [ "$run_res" = "success" ]; } ||' not in wf
      and 'tag_sha=$(git rev-parse HEAD)' in wf and '{ [ -n "$run_sha" ] && [ "$run_sha" = "$tag_sha" ]; } ||' in wf
      and 'echo "::error::run $SRC_RUN is not published: $bad"' in wf)
# the block itself, run with a stand-in for gh and git: one good run, and each fact wrong in turn
_blk = wf[wf.find('info=$(gh api "repos/$GITHUB_REPOSITORY/actions/runs/$SRC_RUN"'):]
_blk = _blk[:_blk.find("\n            fi\n")]
_bash = shutil.which("bash")
if _bash and _blk:
    import textwrap
    _blk = textwrap.dedent(_blk)
    with tempfile.TemporaryDirectory() as td:
        def run_id(path=".github/workflows/public-build.yml", ev="workflow_dispatch", br="Dev-Uni", sha="abc123",
                   st="completed", res="success", repo="o/r", tag_sha="abc123", jobs=""):
            # 2026-12-13: gh answers two questions now - the run, and (for a run that did not end green) its jobs
            sh = ("gh() { case \"$*\" in *'/jobs?'*) printf '%s' \"$JOBS\" ;; *) printf '%s\\t%s\\t%s\\t%s\\t%s\\t%s\\t%s' '"
                  + "' '".join([path, ev, br, sha, st, res, repo]) + "' ;; esac; }\n"
                  "git() { echo '" + tag_sha + "'; }\nset -euo pipefail\nGITHUB_REPOSITORY=o/r; SRC_RUN=7; M=RT-TEST\n" + _blk + "\necho PUBLISHED\n")
            f = os.path.join(td, "b.sh"); open(f, "w", encoding="utf-8", newline="\n").write(sh)
            r = subprocess.run([_bash, f], capture_output=True, text=True, env=dict(os.environ, JOBS=jobs))
            return r.returncode, r.stdout + r.stderr
        rc_, o = run_id()
        check("F-5 run: the green build of the tagged commit on a release branch is published", rc_ == 0 and "PUBLISHED" in o, o)
        for what, kw, word in (("another workflow file", {"path": ".github/workflows/other.yml"}, "not a run of"),
                               ("a run a push started", {"ev": "push"}, "not by hand"),
                               ("a side branch", {"br": "feature"}, "not a release branch"),
                               ("a run of a fork", {"repo": "someone/r"}, "another repository"),
                               ("a failed run", {"res": "failure"}, "did not finish green"),
                               ("a run still in progress", {"st": "in_progress", "res": ""}, "has not finished"),
                               ("a failed run in which one build job of this model failed",
                                {"res": "failure", "jobs": "RT-TEST MCP\tsuccess\nRT-TEST noMCP\tfailure\n"}, "not every RT-TEST build job"),
                               ("a failed run that built another model only (a longer name that starts the same)",
                                {"res": "failure", "jobs": "RT-TEST_PRO MCP\tsuccess\nRT-TEST_PRO noMCP\tsuccess\n"}, "(0 of 0)"),
                               ("a failed run whose jobs of this model were skipped",
                                {"res": "failure", "jobs": "RT-TEST MCP\tskipped\nRT-TEST noMCP\tskipped\n"}, "(0 of 2)"),
                               ("a green run of another commit", {"sha": "def456"}, "the tag names")):
            rc_, o = run_id(**kw)
            check("F-5 run: %s is refused" % what, rc_ == 1 and word in o and "PUBLISHED" not in o, o)
        for what, kw in (("both builds of this model succeeded, another model and the publish leg failed",
                          {"res": "failure", "jobs": "RT-TEST MCP\tsuccess\nRT-TEST noMCP\tsuccess\nGT-OTHER MCP\tfailure\nPublish / RT-TEST\tfailure\n"}),
                         ("one variant was built and it succeeded", {"res": "failure", "jobs": "RT-TEST noMCP\tsuccess\nTag for release\tsuccess\n"}),
                         ("the run was cancelled after this model's builds succeeded", {"res": "cancelled", "jobs": "RT-TEST MCP\tsuccess\nRT-TEST noMCP\tsuccess\n"})):
            rc_, o = run_id(**kw)
            check("F-5 run: a run that did not end green is published when %s" % what, rc_ == 0 and "PUBLISHED" in o and "its artifacts are taken" in o, o)
# 2026-12-13 (surface review): the overlays job checks out two folders only; the gate it runs must find every module
# it imports from this repository there. check_overlays.py gained "import reaper_patchpaths" (one folder up) and the
# job's list did not: every build stopped at the gate, before any model compiled.
_pbt = open(os.path.join(REPO, ".github", "workflows", "public-build.yml"), encoding="utf-8").read()
_job = _pbt[_pbt.index("\n  overlays:\n"):_pbt.index("\n  toolchain:\n")]
_lists = [re.findall(r"^\s+(/\S+)\s*$", m, re.M) for m in re.findall(r"sparse-checkout: \|\n((?:\s+/\S+\n)+)", _job)]
def _repo_imports(path, seen):
    for mod in re.findall(r"^(?:import|from)\s+([A-Za-z_][A-Za-z0-9_]*)", open(path, encoding="utf-8").read(), re.M):
        for rel in ("build-scripts/ci/%s.py" % mod, "build-scripts/%s.py" % mod):
            p = os.path.join(REPO, *rel.split("/"))
            if os.path.isfile(p) and rel not in seen:
                seen.add(rel); _repo_imports(p, seen)
    return seen
_need = sorted(_repo_imports(os.path.join(REPO, "build-scripts", "ci", "check_overlays.py"), {"build-scripts/ci/check_overlays.py"}))
_miss = [(i, n) for i, l in enumerate(_lists) for n in _need if not any(("/" + n) == e or (e.endswith("/") and ("/" + n).startswith(e)) for e in l)]
check("overlays job: both checkout lists hold every file of this repository the gate imports (%s)" % ", ".join(_need),
      len(_lists) == 2 and "build-scripts/reaper_patchpaths.py" in _need and not _miss, (_lists, _miss))
# 2026-12-13 (surface review): a tag that exists must name this run's commit - read for every model before one is made
_tag = _pbt[_pbt.index("\n  tag:\n"):_pbt.index("\n  release:\n")]
check("tag job: an existing tag that names another commit stops the run before any tag is created",
      'have=$(gh api "repos/$GITHUB_REPOSITORY/commits/$T" --jq .sha 2>/dev/null || true)' in _tag
      and '[ "$have" = "$GITHUB_SHA" ] || stale=' in _tag and 'if [ -n "$stale" ]; then' in _tag
      and _tag.index('if [ -n "$stale" ]; then') < _tag.index('OBJ=$(gh api "repos/$GITHUB_REPOSITORY/git/tags"'))
_tb = _tag[_tag.index('          stale=""\n'):_tag.index("          for M in $MODELS; do\n            T=\"$V-$M\"\n            # Idempotent by design")]
if _bash:
    import textwrap as _tw
    with tempfile.TemporaryDirectory() as td:
        def tags(existing):     # {tag: commit}; gh fails for a tag that does not exist
            sh = ("gh() { case \"$2\" in */git/ref/tags/*) grep -q \"^${2##*/} \" \"$TAGS\" ;; */commits/*) sed -n \"s/^${2##*/} //p\" \"$TAGS\" ;; esac; }\n"
                  "set -euo pipefail\nGITHUB_REPOSITORY=o/r; GITHUB_SHA=abc123; V=v9.9.9; MODELS='RT-A RT-B'\n" + _tw.dedent(_tb) + "\necho TAGGING\n")
            f = os.path.join(td, "t.sh"); open(f, "w", encoding="utf-8", newline="\n").write(sh)
            tf = os.path.join(td, "tags"); open(tf, "w", encoding="utf-8", newline="\n").write("".join("%s %s\n" % kv for kv in existing.items()))
            r = subprocess.run([_bash, f], capture_output=True, text=True, env=dict(os.environ, TAGS=tf))
            return r.returncode, r.stdout + r.stderr
        rc_, o = tags({})
        check("tag job run: no tag exists yet - the run goes on to create them", rc_ == 0 and "TAGGING" in o, o)
        rc_, o = tags({"v9.9.9-RT-A": "abc123", "v9.9.9-RT-B": "abc123"})
        check("tag job run: both tags exist at this commit - a repeat run goes on (and skips them)", rc_ == 0 and "TAGGING" in o, o)
        rc_, o = tags({"v9.9.9-RT-B": "0ld999"})
        check("tag job run: one tag names another commit - stopped, with the tag and its commit named",
              rc_ == 1 and "TAGGING" not in o and "v9.9.9-RT-B(0ld999)" in o and "abc123" in o, o)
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
