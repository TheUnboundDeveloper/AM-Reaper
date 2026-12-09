#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One pipeline, two channels: Dev-Uni is the beta line, Uni-Main is the stable line (v4.0.0, 2026-12).

WHY THIS EXISTS. From v4.0.0 every model is built from one tree and published from two branches. The branch decides
the channel, the channel decides the image name, the tag, the pre-release flag and which lines of the update manifest
move - and the manifest lives on a third branch, `main`, because that address is built into every fielded router.
None of this is visible at build time, and a mistake reaches every router that checks for updates. Four things must
hold together:
  1. only Dev-Uni and Uni-Main can tag, publish or touch the manifest; Dev-Uni = beta (pre-release, "-beta" tags,
     _BETA images, beta manifest lines), Uni-Main = stable;
  2. `main` is only ever written by the manifest job, by one plain push of one commit that holds the update files and
     nothing else: no merge into main, no forced push anywhere, and manifest = preview commits nothing at all;
  3. the test (alpha) channel of the three-line pipeline is gone everywhere: workflows, build scripts, the update
     check, the Firmware page, the language packs;
  4. the firmware still reads the manifest and the notes from `main`, and its help links open the stable branch's
     guide (main's copy of the guide stopped moving at the switch).

WHAT IT DOES.
  - reads the workflows and the build scripts as text for the conditions and the forbidden commands;
  - runs the tag step under bash with a stand-in `gh`: version and tag names per branch, nothing created by
    manifest = write-only;
  - runs the manifest step under bash against a throw-away git remote: preview leaves main untouched and writes the
    preview files; write adds exactly one commit that holds update files only; a stray staged file stops it;
  - with a router source tree (argv[1] or REAPER_ROUTER_SRC): no test-build gate, page code or pack line is left,
    the manifest and notes addresses still name main, no page links main's copy of the guide.
Exit 0 pass, 1 fail (the workflow half always runs)."""
import glob, json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, os.pardir, os.pardir))
fails = []
def check(name, cond, detail=""):
    if cond:
        print("ok   " + name)
    else:
        fails.append(name); print("FAIL " + name + ((" :: " + str(detail)[:600]) if detail else ""))
def read(p):
    return open(p, encoding="utf-8", errors="surrogateescape").read()
def code_lines(text):
    """the text without comment-only lines (workflow comments describe what is forbidden)"""
    return "\n".join(l for l in text.split("\n") if not l.lstrip().startswith("#"))

WF = os.path.join(ROOT, ".github", "workflows")
pb = read(os.path.join(WF, "public-build.yml"))
ry = read(os.path.join(WF, "release.yml"))
hy = read(os.path.join(WF, "repo-hygiene.yml"))
BOTH = "(github.ref == 'refs/heads/Dev-Uni' || github.ref == 'refs/heads/Uni-Main')"

def job_if(name):
    m = re.search(r"\n  %s:\n(?:    .*\n|\n)*?    if: (.*)\n" % re.escape(name), pb)
    return m.group(1) if m else ""
def step_run(text, name):
    i = text.index("      - name: " + name + "\n")
    j = text.index("        run: |\n", i) + len("        run: |\n")
    out = []
    for l in text[j:].split("\n"):
        if l.startswith("          "):
            out.append(l[10:])
        elif l.strip() == "":
            out.append("")
        else:
            break
    return "\n".join(out)

# ---------------------------------------------------------------- 1. who may publish
for job in ("tag", "release", "refresh_manifest"):
    c = job_if(job)
    check("%s: runs for Dev-Uni and Uni-Main only, with publish ticked, never after a failed job" % job,
          BOTH in c and "inputs.publish" in c and "!failure() && !cancelled()" in c
          and sorted(set(re.findall(r"refs/heads/([A-Za-z0-9_.-]+)", c))) == ["Dev-Uni", "Uni-Main"], c)
check("no job of the build workflow names another branch in a condition",
      sorted(set(re.findall(r"github\.ref == 'refs/heads/([A-Za-z0-9_.-]+)'", pb))) == ["Dev-Uni", "Uni-Main"],
      sorted(set(re.findall(r"github\.ref == 'refs/heads/([A-Za-z0-9_.-]+)'", pb))))
check("the build is stamped beta on Dev-Uni and stable everywhere else",
      "-e REAPER_BETA=\"${{ github.ref == 'refs/heads/Dev-Uni' && '1' || '0' }}\" \\" in pb)
check("a Dev-Uni publish is always a pre-release; a Uni-Main publish is not forced to one",
      "      prerelease: ${{ github.ref == 'refs/heads/Dev-Uni' }}\n" in pb)
check("the hygiene checks run on a push to Dev-Uni and to Uni-Main",
      bool(re.search(r"\n  push:\n    branches: \[[^\]]*\bDev-Uni\b[^\]]*\bUni-Main\b[^\]]*\]", hy)))
m = re.search(r"\n      manifest:\n(?:        .*\n)*", pb)
blk = m.group(0) if m else ""
check("the manifest input: write (default), preview, write-only",
      "type: choice" in blk and "default: write\n" in blk and "options: [write, preview, write-only]" in blk, blk)
for job in ("overlays", "toolchain", "build"):
    check("manifest = write-only builds nothing: %s is skipped" % job, job_if(job) == "inputs.manifest != 'write-only'", job_if(job))
check("manifest = write-only publishes nothing: release is skipped", "inputs.manifest != 'write-only'" in job_if("release"))
check("an empty publish list (every selected model held) starts neither the release matrix nor the manifest job",
      "needs.tag.outputs.models != '[]'" in job_if("release") and "needs.tag.outputs.models != '[]'" in job_if("refresh_manifest"))
check("the release matrix and the manifest job take the models from the tag job (selection minus the held ones)",
      "        model: ${{ fromJSON(needs.tag.outputs.models) }}\n" in pb and "          MODELS: ${{ needs.tag.outputs.list }}\n" in pb)

# ---------------------------------------------------------------- 2. main
allwf = {os.path.basename(p): read(p) for p in sorted(glob.glob(os.path.join(WF, "*.yml")))}
pushes = []
bad = []
for n, t in allwf.items():
    for l in code_lines(t).split("\n"):
        s = l.strip()
        if re.match(r"(if )?git push\b", s):
            pushes.append((n, s))
        if re.search(r"git push[^\n]*(--force|--force-with-lease|\s-f\b|\s\+[A-Za-z])", s) or re.match(r"(if )?git merge\b", s) \
           or re.search(r"\bgit (reset --hard|push --mirror|push --delete)\b", s) or re.search(r"gh api[^\n]*(-X|--method)\s*(DELETE|PATCH|PUT)", s):
            bad.append((n, s))
check("the workflows hold exactly one push: the manifest job's plain push to main",
      pushes == [("public-build.yml", "if git push origin HEAD:main; then")], pushes)
check("no workflow merges, force-pushes, hard-resets, deletes or rewrites a ref", not bad, bad)
ri = pb.index("\n  refresh_manifest:\n")
check("the manifest job is the last job of the build workflow and the only place the update files are staged",
      not re.search(r"\n  [a-z_]+:\n", pb[ri + 5:]) and pb.count("git add ") == code_lines(pb).count("git add ")
      and [l.strip() for l in code_lines(pb).split("\n") if l.strip().startswith("git add ")] == ["git add updates/manifest_3006.txt releases/latest.json updates/notes/"])
check("the manifest job checks out main and nothing else writes there",
      pb[ri:].count("          ref: main\n") == 2 and "ref: main" not in pb[:ri])
check("the signature step does not run for a preview",
      "        if: always() && steps.checkout.outcome != 'failure' && inputs.manifest != 'preview'\n" in pb)
check("the preview is uploaded as a run artifact", "          name: manifest-preview\n" in pb and "        if: inputs.manifest == 'preview'\n" in pb)

BASH = shutil.which("bash"); GIT = shutil.which("git")
def sh(script, env=None, cwd=None):
    e = dict(os.environ); e.update(env or {})
    return subprocess.run([BASH, "-c", script], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, env=e, cwd=cwd)

# the tag step, with a stand-in gh
GH = r'''
gh() {
  local a="$*"
  case "$a" in
    *contents/build-scripts/model_holds.txt*) [ "${HOLD_FAIL:-0}" = 1 ] && return 1; cat "$HOLDS_FILE"; return 0 ;;
    *git/ref/tags/*) return 1 ;;
    *git/tags*) echo deadbeef; return 0 ;;
    *git/refs*) for w in "$@"; do case "$w" in ref=refs/tags/*) echo "${w#ref=refs/tags/}" >> "$CALLS";; esac; done; return 0 ;;
  esac
  return 1
}
'''
def run_tag(ref, model="all", mode="write", holds="", hold_fail=False):
    d = tempfile.mkdtemp(prefix="chflow_")
    try:
        body = step_run(pb, "Create per-model tags")
        body = body.replace("${{ github.ref }}", ref).replace("${{ inputs.model }}", model).replace("${{ github.run_id }}", "1")
        if "${{" in body:
            return None
        hf = os.path.join(d, "holds"); open(hf, "w").write(holds)
        out = os.path.join(d, "out"); calls = os.path.join(d, "calls"); open(out, "w").close(); open(calls, "w").close()
        r = sh(GH + body, {"EXPECTED_VERSION": "Reaper_v4.0.0", "GITHUB_REPOSITORY": "o/r", "GITHUB_SHA": "0123456789abcdef0123",
                           "GITHUB_OUTPUT": out, "MANIFEST_MODE": mode, "HOLDS_FILE": hf, "CALLS": calls,
                           "HOLD_FAIL": "1" if hold_fail else "0", "GH_TOKEN": "x"})
        kv = dict(l.split("=", 1) for l in open(out).read().split("\n") if "=" in l)
        return r.returncode, kv, open(calls).read().split(), r.stdout
    finally:
        shutil.rmtree(d, ignore_errors=True)
ALL8 = ["RT-BE96U", "RT-BE86U", "RT-BE88U", "GT-BE98_PRO", "GT-BE98", "GT-BE19000", "BQ16", "BQ16_PRO"]
if not BASH:
    check("bash is available for the step runs", False, "no bash on PATH")
else:
    t = run_tag("refs/heads/Dev-Uni")
    check("the tag step carries no expression this test does not supply", t is not None)
    if t:
        check("Dev-Uni: version v4.0.0-beta, all eight models tagged vX.Y.Z-beta-<MODEL>",
              t[0] == 0 and t[1].get("version") == "v4.0.0-beta" and json.loads(t[1].get("models", "[]")) == ALL8
              and t[1].get("list") == " ".join(ALL8) and t[2] == ["v4.0.0-beta-" + m for m in ALL8], (t[0], t[1], t[2], t[3][-300:]))
        t = run_tag("refs/heads/Uni-Main")
        check("Uni-Main: version v4.0.0 (no channel word), tags vX.Y.Z-<MODEL>",
              t[0] == 0 and t[1].get("version") == "v4.0.0" and t[2] == ["v4.0.0-" + m for m in ALL8], (t[0], t[1], t[2]))
        t = run_tag("refs/heads/Dev-Uni", model="GT-BE19000")
        check("one model selected: one tag", t[0] == 0 and t[1].get("models") == '["GT-BE19000"]' and t[2] == ["v4.0.0-beta-GT-BE19000"], (t[1], t[2]))
        t = run_tag("refs/heads/Dev-Uni", mode="write-only")
        check("manifest = write-only: the version and the models are named, no tag is created",
              t[0] == 0 and t[1].get("version") == "v4.0.0-beta" and json.loads(t[1].get("models", "[]")) == ALL8 and t[2] == [], (t[0], t[1], t[2]))

# the manifest step, against a throw-away remote
STUB = r'''import os, subprocess, sys
V = os.environ["V"]; VNUM = os.environ["VNUM"]
if VNUM.endswith("-beta"):
    VNUM = VNUM[:-5]
beta = V.endswith("-beta")
with open("updates/manifest_3006.txt", "a", newline="\n") as fh:
    for m in os.environ["MODELS"].split():
        fh.write("%s#MCP%s#%s#https://example.invalid/%s#00#1\n" % (m, "-beta" if beta else "", VNUM, m))
os.makedirs("updates/notes", exist_ok=True)
open("updates/notes/Reaper_%s.txt" % V, "w", newline="\n").write("note for %s\n" % V)
if os.environ.get("STRAY") == "1":
    open("README.md", "a").write("stray\n")
    subprocess.check_call(["git", "add", "README.md"])
'''
def manifest_run(mode, ref="refs/heads/Dev-Uni", stray=False):
    d = tempfile.mkdtemp(prefix="chflow_")
    ge = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t",
          "GIT_CONFIG_NOSYSTEM": "1", "HOME": d}
    try:
        seed = os.path.join(d, "seed"); origin = os.path.join(d, "origin.git"); co = os.path.join(d, "co")
        os.makedirs(os.path.join(seed, "updates")); os.makedirs(os.path.join(seed, "releases")); os.makedirs(os.path.join(seed, "build-scripts")); os.makedirs(os.path.join(seed, "docs"))
        open(os.path.join(seed, "updates", "manifest_3006.txt"), "w", newline="\n").write("# header\nRT-BE96U#MCP#3.8.3#u#s#1\n")
        open(os.path.join(seed, "releases", "latest.json"), "w", newline="\n").write("{}\n")
        open(os.path.join(seed, "build-scripts", "refresh_manifest.py"), "w", newline="\n").write("import sys\nsys.exit('the copy on main must not run')\n")
        open(os.path.join(seed, "docs", "CHANGELOG.md"), "w", newline="\n").write("# changelog\n")
        open(os.path.join(seed, "README.md"), "w", newline="\n").write("readme\n")
        setup = ("set -e\ngit init -q . && git symbolic-ref HEAD refs/heads/main && git add -A && git commit -q -m seed\n"
                 "for b in Dev-Uni Uni-Main; do git checkout -q -b $b main && cp \"$STUBF\" build-scripts/refresh_manifest.py && git commit -q -am \"$b\"; done\n"
                 "git checkout -q main\ngit init -q --bare \"$ORIGIN\"\ngit push -q \"$ORIGIN\" main Dev-Uni Uni-Main\n"
                 "git clone -q \"file://$ORIGIN\" \"$CO\" && cd \"$CO\" && git checkout -q main\n")
        stubf = os.path.join(d, "stub.py"); open(stubf, "w", newline="\n").write(STUB)
        e = dict(ge); e.update({"STUBF": stubf, "ORIGIN": origin, "CO": co})
        r = sh(setup, e, cwd=seed)
        if r.returncode != 0:
            return {"setup": r.stdout}
        def rev(x):
            return sh("git --git-dir=\"%s\" rev-parse %s" % (origin, x), ge).stdout.strip()
        before = {b: rev(b) for b in ("main", "Dev-Uni", "Uni-Main")}
        body = step_run(pb, "Regenerate manifest, latest.json and notes from the published releases")
        if "${{" in body:
            return {"setup": "the manifest step holds an inline expression"}
        rt = os.path.join(d, "rt"); os.makedirs(rt); summ = os.path.join(d, "summary")
        e = dict(ge); e.update({"V": "v4.0.0-beta" if ref.endswith("Dev-Uni") else "v4.0.0", "MODELS": "RT-BE96U GT-BE98", "SRC_REF": ref,
                                "MANIFEST_MODE": mode, "RUNNER_TEMP": rt, "GITHUB_STEP_SUMMARY": summ, "GITHUB_REPOSITORY": "o/r",
                                "GH_TOKEN": "x", "STRAY": "1" if stray else "0"})
        r = sh(body, e, cwd=co)
        after = {b: rev(b) for b in ("main", "Dev-Uni", "Uni-Main")}
        res = {"rc": r.returncode, "out": r.stdout, "before": before, "after": after,
               "pv": sorted(os.path.relpath(os.path.join(a, f), rt).replace(os.sep, "/") for a, _, fs in os.walk(rt) for f in fs),
               "summary": read(summ) if os.path.exists(summ) else ""}
        pd = os.path.join(rt, "manifest-preview", "manifest.diff")
        res["diff"] = read(pd) if os.path.exists(pd) else ""
        if after["main"] != before["main"]:
            res["count"] = sh("git --git-dir=\"%s\" rev-list --count %s..%s" % (origin, before["main"], after["main"]), ge).stdout.strip()
            res["parent"] = rev(after["main"] + "^")
            res["files"] = sh("git --git-dir=\"%s\" diff --name-only %s %s" % (origin, before["main"], after["main"]), ge).stdout.split()
            res["subject"] = sh("git --git-dir=\"%s\" log -1 --format=%%s %s" % (origin, after["main"]), ge).stdout.strip()
        return res
    finally:
        shutil.rmtree(d, ignore_errors=True)
if BASH and GIT:
    r = manifest_run("preview")
    check("the manifest step runs against the throw-away remote", "setup" not in r, r.get("setup", ""))
    if "setup" not in r:
        check("preview: main is left exactly as it was, and so are the other branches",
              r["rc"] == 0 and r["after"] == r["before"] and "nothing committed, nothing pushed" in r["out"], (r["rc"], r["out"][-400:]))
        check("preview: the would-be manifest, its difference and the note are written for the artifact",
              "manifest-preview/manifest.diff" in r["pv"] and "manifest-preview/updates/manifest_3006.txt" in r["pv"]
              and "manifest-preview/updates/notes/Reaper_v4.0.0-beta.txt" in r["pv"] and "manifest-preview/README.txt" in r["pv"]
              and "+RT-BE96U#MCP-beta#4.0.0#" in r["diff"] and "+GT-BE98#MCP-beta#4.0.0#" in r["diff"], (r["pv"], r["diff"][:300]))
        check("preview: the job summary names the lines that would change and how to write them",
              "+RT-BE96U#MCP-beta#4.0.0" in r["summary"] and "manifest = write-only" in r["summary"] and "nothing was committed to main" in r["summary"], r["summary"][:400])
        w = manifest_run("write")
        check("write (Dev-Uni): main gains exactly one commit on top of what it was, holding update files only",
              w["rc"] == 0 and w.get("count") == "1" and w.get("parent") == w["before"]["main"]
              and sorted(w.get("files", [])) == ["updates/manifest_3006.txt", "updates/notes/Reaper_v4.0.0-beta.txt"]
              and w["after"]["Dev-Uni"] == w["before"]["Dev-Uni"] and w["after"]["Uni-Main"] == w["before"]["Uni-Main"],
              (w["rc"], w.get("count"), w.get("files"), w["out"][-300:]))
        check("write (Dev-Uni): the commit says beta line", "on the beta line of the firmware update manifest" in w.get("subject", ""), w.get("subject"))
        w2 = manifest_run("write-only", ref="refs/heads/Uni-Main")
        check("write-only (Uni-Main): one commit, update files only, a stable subject",
              w2["rc"] == 0 and w2.get("count") == "1" and sorted(w2.get("files", [])) == ["updates/manifest_3006.txt", "updates/notes/Reaper_v4.0.0.txt"]
              and "beta line" not in w2.get("subject", "x beta line") and "in the firmware update manifest" in w2.get("subject", ""), (w2["rc"], w2.get("files"), w2.get("subject")))
        s = manifest_run("write", stray=True)
        check("a file staged outside the update files stops the job before anything reaches main",
              s["rc"] != 0 and s["after"] == s["before"] and "outside the update files" in s["out"], (s["rc"], s["out"][-300:]))
        s = manifest_run("preview", stray=True)
        check("...and stops a preview too", s["rc"] != 0 and s["after"] == s["before"], (s["rc"], s["out"][-200:]))
else:
    check("bash and git are available for the manifest step runs", False, "bash=%s git=%s" % (BASH, GIT))

# ---------------------------------------------------------------- 3. no test (alpha) channel
ALPHA = re.compile(r"alpha", re.I)
bs = os.path.join(ROOT, "build-scripts")
for rel in ([os.path.join(WF, n) for n in sorted(allwf)] + [os.path.join(bs, "_reaper_build_lib.sh"), os.path.join(bs, "ci", "container_build.sh"),
            os.path.join(bs, "ci", "build_one.sh"), os.path.join(bs, "refresh_manifest.py")]):
    hits = [l.strip()[:120] for l in read(rel).split("\n") if ALPHA.search(l)]
    check("no test-channel word in %s" % os.path.relpath(rel, ROOT).replace(os.sep, "/"), not hits, hits[:3])
check("the build workflow has no test-build input and passes no channel name", "test_build" not in pb and "REAPER_CHANNEL" not in pb)
check("release.yml forces a pre-release for no model but the retired RT-BE92U (a held model is not published at all)",
      re.findall(r'case "\$M" in ([A-Za-z0-9_|-]+)\) pre="--prerelease" ;; esac', ry) == ["RT-BE92U"],
      re.findall(r'case "\$M" in ([A-Za-z0-9_|-]+)\) pre="--prerelease" ;; esac', ry))
rmf = read(os.path.join(bs, "refresh_manifest.py"))
check("the beta note links the Dev-Uni changelog, the stable note the Uni-Main one",
      '% (REPO, "Dev-Uni" if BETA else "Uni-Main"))' in rmf)

# ---------------------------------------------------------------- 4. the firmware
SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
scr = os.path.join(SRC, "rom", "webs_scripts", "reaper_webs_update.sh") if SRC else ""
if not SRC or not os.path.isfile(scr):
    print("note: no router source tree given - the firmware half is not run here (the workflow half ran)")
else:
    s = read(scr)
    check("update check: no test-build gate, the version string decides nothing but the number",
          "_ALPHA" not in s and not ALPHA.search(s) and "webs_state_channel=alpha" not in s)
    check("update check: the manifest is still read from main (the address in every fielded router)",
          "https://raw.githubusercontent.com/TheUnboundDeveloper/AM-Reaper/main/updates/manifest_3006.txt" in s)
    nt = read(os.path.join(SRC, "rom", "webs_scripts", "reaper_webs_note.sh"))
    check("release notes: still read from main/updates/notes, and the fallback text names no branch",
          "https://raw.githubusercontent.com/TheUnboundDeveloper/AM-Reaper/main/updates/notes" in nt and "Dev branch" not in nt)
    pg = read(os.path.join(SRC, "www", "Reaper_Firmware.asp"))
    check("Firmware page: no test-build code, badge or text", "IS_ALPHA" not in pg and "RFWU_62" not in pg and not ALPHA.search(pg))
    packs = sorted(glob.glob(os.path.join(SRC, "www", "??.dict")))
    left = [os.path.basename(d) for d in packs if b"RFWU_62=" in open(d, "rb").read()]
    check("the test-build text is out of all %d language packs" % len(packs), len(packs) == 25 and not left, left)
    old, new = [], 0
    for p in sorted(glob.glob(os.path.join(SRC, "www", "*.asp")) + glob.glob(os.path.join(SRC, "www", "*.js")) + glob.glob(os.path.join(SRC, "www", "*.htm"))):
        t = open(p, "rb").read()
        if b"AM-Reaper/blob/main/" in t or b"AM-Reaper/tree/main/" in t:
            old.append(os.path.basename(p))
        new += t.count(b"https://github.com/TheUnboundDeveloper/AM-Reaper/blob/Uni-Main/docs/REAPER-GUIDE.md")
    check("no page links main's copy of the documents (it stopped moving at the switch)", not old, old[:8])
    check("the help links open the stable branch's guide (%d links)" % new, new >= 40, new)

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
