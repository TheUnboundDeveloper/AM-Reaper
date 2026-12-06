#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A held model is built but not published (build-scripts/model_holds.txt, v4.0.0).

WHY THIS EXISTS. From v4.0.0 every model is published from one tree in one run. When one model turns out bad, the
way to pull it must be one line in one file - not an edit of the workflow under pressure. A model named in
build-scripts/model_holds.txt still builds and is verified, but the run creates no tag and no release for it and
leaves its lines in the update manifest as they are. Two ways this can go wrong without anything failing:
  - the hold file is not read (a typo in its path, a failed request), and the held model is published anyway;
  - the held model is dropped from the tags but not from the release matrix or the manifest list.

WHAT IT DOES. Runs the workflow's tag step under bash with a stand-in `gh`:
  - a held model gets no tag and is in neither published list; the others are untouched;
  - comments, blank lines, trailing comments, CRLF line ends and a name that is not on the roster are harmless;
  - every selected model held -> an empty list (the jobs that follow are skipped by their conditions);
  - a hold file that cannot be read stops the run before any tag is created;
  - the release matrix and the manifest job both take their models from this step;
  - the shipped hold file parses, and names only roster models.
Exit 0 pass, 1 fail."""
import json, os, re, shutil, subprocess, sys, tempfile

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

pb = read(os.path.join(ROOT, ".github", "workflows", "public-build.yml"))
ALL8 = ["RT-BE96U", "RT-BE86U", "RT-BE88U", "GT-BE98_PRO", "GT-BE98", "GT-BE19000", "BQ16", "BQ16_PRO"]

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
BASH = shutil.which("bash")
def run_tag(holds, model="all", hold_fail=False, ref="refs/heads/Dev-Uni"):
    d = tempfile.mkdtemp(prefix="holds_")
    try:
        body = step_run(pb, "Create per-model tags")
        body = body.replace("${{ github.ref }}", ref).replace("${{ inputs.model }}", model).replace("${{ github.run_id }}", "1")
        hf = os.path.join(d, "holds"); open(hf, "wb").write(holds.encode())
        out = os.path.join(d, "out"); calls = os.path.join(d, "calls"); open(out, "w").close(); open(calls, "w").close()
        e = dict(os.environ)
        e.update({"EXPECTED_VERSION": "Reaper_v4.0.0", "GITHUB_REPOSITORY": "o/r", "GITHUB_SHA": "0123456789abcdef0123",
                  "GITHUB_OUTPUT": out, "MANIFEST_MODE": "write", "HOLDS_FILE": hf, "CALLS": calls,
                  "HOLD_FAIL": "1" if hold_fail else "0", "GH_TOKEN": "x"})
        r = subprocess.run([BASH, "-c", GH + body], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, env=e)
        kv = dict(l.split("=", 1) for l in open(out).read().split("\n") if "=" in l)
        return r.returncode, kv, open(calls).read().split(), r.stdout
    finally:
        shutil.rmtree(d, ignore_errors=True)

check("the hold file is read at the dispatched commit, through the API, and a failed read is fatal",
      'contents/build-scripts/model_holds.txt?ref=$GITHUB_SHA"); then' in pb and "cannot read build-scripts/model_holds.txt" in pb)
check("the release matrix takes the models from the tag step", "        model: ${{ fromJSON(needs.tag.outputs.models) }}\n" in pb)
check("the manifest job takes the models from the tag step", "          MODELS: ${{ needs.tag.outputs.list }}\n" in pb)
check("no job rebuilds the model list from the dispatch input after the tag step",
      pb.count('MODELS="RT-BE96U RT-BE86U RT-BE88U GT-BE98_PRO GT-BE98 GT-BE19000 BQ16 BQ16_PRO"') == 1)

if not BASH:
    check("bash is available for the step runs", False)
else:
    rc, kv, tags, out = run_tag("")
    check("nothing held: all eight are tagged and listed",
          rc == 0 and json.loads(kv.get("models", "[]")) == ALL8 and tags == ["v4.0.0-beta-" + m for m in ALL8], (rc, kv, out[-300:]))
    rc, kv, tags, out = run_tag("BQ16\n")
    rest = [m for m in ALL8 if m != "BQ16"]
    check("BQ16 held: no tag for it, not in the release list, not in the manifest list; BQ16_PRO is not caught by the name",
          rc == 0 and json.loads(kv.get("models", "[]")) == rest and kv.get("list") == " ".join(rest)
          and tags == ["v4.0.0-beta-" + m for m in rest] and "BQ16 is held" in out, (rc, kv, tags))
    rc, kv, tags, out = run_tag("# pulled 2026-12-10\r\n\r\nGT-BE98   # field report\r\nBQ16_PRO\r\n  \r\nNOT-A-MODEL\r\n")
    rest = [m for m in ALL8 if m not in ("GT-BE98", "BQ16_PRO")]
    check("comments, blank lines, trailing comments, CRLF and an unknown name: exactly the two named roster models are held",
          rc == 0 and json.loads(kv.get("models", "[]")) == rest and tags == ["v4.0.0-beta-" + m for m in rest], (rc, kv, tags))
    rc, kv, tags, out = run_tag("GT-BE19000\n", model="GT-BE19000")
    check("the only selected model is held: an empty list, no tag (the release and manifest jobs skip on '[]')",
          rc == 0 and kv.get("models") == "[]" and kv.get("list", "x") == "" and tags == [], (rc, kv, tags))
    rc, kv, tags, out = run_tag("GT-BE19000\n", model="RT-BE96U")
    check("a held model that was not selected changes nothing", rc == 0 and kv.get("models") == '["RT-BE96U"]' and tags == ["v4.0.0-beta-RT-BE96U"], (rc, kv, tags))
    rc, kv, tags, out = run_tag("", hold_fail=True)
    check("the hold file cannot be read: the run stops, no tag is created, no list is given",
          rc != 0 and tags == [] and "models" not in kv and "nothing is published" in out, (rc, kv, tags, out[-200:]))
    rc, kv, tags, out = run_tag("BQ16\n", ref="refs/heads/Uni-Main")
    rest = [m for m in ALL8 if m != "BQ16"]
    check("a hold applies to a stable publish the same way", rc == 0 and tags == ["v4.0.0-" + m for m in rest], (rc, tags))

hp = os.path.join(ROOT, "build-scripts", "model_holds.txt")
check("build-scripts/model_holds.txt is in the repository (a missing file would stop every publish)", os.path.isfile(hp))
if os.path.isfile(hp):
    names = [re.sub(r"#.*", "", l).strip() for l in read(hp).split("\n")]
    names = [n for n in names if n]
    check("the hold file names only roster models (%s)" % (", ".join(names) or "none held"), all(n in ALL8 for n in names), names)

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
