#!/usr/bin/env python3
"""Assert that overlays/<MODEL>.patch contains ONLY per-model identity.

Why this exists
---------------
`git apply` is not a correctness check. On 2026-08-10 the sibling overlays had
been generated from stale branch tips; they applied *cleanly* and silently
reverted 7 files per model to v2.1.4-era content -- including reintroducing the
first-boot login loop that had already been fixed. A clean apply proved nothing,
because a stale overlay is still a well-formed patch.

The invariant that WOULD have caught it: an overlay is a model's identity, not a
place where shared code differs. Concretely, for the seven files that reference
the banner, every changed line must be a banner-filename swap. Anything else in
those files means canon moved and the sibling branch did not -- i.e. the overlay
is about to revert shared work.

This needs only overlays/, so it runs in seconds with no base clone and no patch
replay. It complements, and does not replace, the `git apply` the build already
does with the real tree.

Usage:  check_overlays.py <overlays-dir> [MODEL ...]           (default: every model)
        check_overlays.py --repin <overlays-dir> [MODEL ...]   re-pin identity content, print what changed
"""
import os
import re
import sys
# REAPER-PATCHGIT (review 2026-12-10 F-1): the one reader of patch files all three gates share. It must sit one
# folder up (build-scripts/reaper_patchpaths.py); without it the gate stops - a gate that cannot check is not a pass.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import reaper_patchpaths as rpp

# Canon's own banner. A sibling overlay always removes this pair and adds its own.
CANON_BANNER = "RT-96U"

# model -> the banner basename that model's overlay must install
MODEL_BANNER = {
    "RT-BE86U":    "RT-BE86U",
    "RT-BE88U":    "RT-BE88U",
    "GT-BE98":     "GT-BE98",
    "GT-BE98_PRO": "GT-BE98P",
    "GT-BE19000":  "GT-BE19000",
    "BQ16":        "BE25000",      # the ZenWiFi BQ16 banner is named by its class (GT-BE98P precedent)
    "BQ16_PRO":    "BE30000",      # the ZenWiFi BQ16 Pro, by its class; placeholder art until the owner's lands
    "RT-BE92U":    "RT-BE92U",
}

# The files that embed the banner filename. port_sibling_v2.sh re-points exactly
# these after syncing them from canon, so in the overlay they must differ ONLY by
# that filename. This is the set the 2026-08-10 regression damaged.
BANNER_REF_FILES = {
    "release/src/router/www/Logout.asp",
    "release/src/router/www/Main_Login.asp",
    "release/src/router/www/Main_Password.asp",
    "release/src/router/www/Main_ReaperDash.asp",
    "release/src/router/www/reaper_shell.asp",
    "release/src/router/www/state.js",
    # Added 2026-09-10. This page arrived with v3.1.0's first-boot Wi-Fi flow
    # and was never added here or to port_sibling_v2's list, so every sibling
    # overlay left it naming canon's RT-96U animated header - a file the same
    # overlay removes. This gate runs with only overlays/ checked out and
    # cannot derive the list from canon the way the port tool now does, so it
    # stays a list; rule (4) below now says so in words when a new banner page
    # turns up here unlisted.
    "release/src/router/www/Reaper_WiFiSetup.asp",
    # Added 2026-11-27 (v3.8.5): native-UI cutover stage 4b made the block, error and node-message pages
    # self-contained, each with the sign-in banner.
    "release/src/router/www/blocking.asp",
    "release/src/router/www/error_page.htm",
    "release/src/router/www/message.htm",
}

# Text files that legitimately carry a model CAPABILITY difference rather than a
# banner reference. Keep this list short and explicit: every entry is a standing
# claim that the file genuinely differs per model.
IDENTITY_TEXT = {
    "release/src-rt/target.mak",                              # model block, BUILD_NAME, SAMBA4
}
# review 2026-11-30 (F-2): an entry above is accepted with ANY content, so the list holds only what an overlay uses
# today. Gone, because no overlay of any line carries them: release/src-rt/version.conf, www/Tools_Sysinfo.asp,
# www/Main_WStatus_Content.asp (both pages left the image with the native interface) and router-sysdep/.dummy.
# A file that is model identity for some models only is listed here with those models; elsewhere it is rule (4).
IDENTITY_TEXT_MODELS = {
    "release/src/router/rc/reaper_chanlist_shim.c": ("GT-BE98",),
    # v4.5.0: the thirteen shared files that rode the BQ16 and BQ16 Pro overlays for v4.2.0a to v4.2.0c are in the
    # shared tree (patch series), so those overlays are identity only again and no BQ16 entry is left here.
}

# Non-source blobs and build byproducts committed on the sibling branches. Not
# ideal that they are in the tree at all, but they are model-specific and inert.
IDENTITY_BLOB_RE = [
    re.compile(r"^release/src/router/www/images/[A-Za-z0-9_-]*_REAPER_Header(_anim)?\.(png|webp)$"),
    re.compile(r"^release/src-rt-5\.04behnd\.4916/bcmdrivers/.*\.(o|so[0-9.]*)$"),
    re.compile(r"^release/src-rt-5\.04behnd\.4916/bootloaders/.*$"),
    re.compile(r"^release/src/router/rc/prebuild/.*\.o$"),
    # (the airiq prebuilt binaries and the bdmf_*.h headers stood here until 2026-12-21: both are refused now as
    # build output - BUILD_WRITTEN below)
]

# REAPER-OVL-BUILDOUT (review 2026-12-20 G-B3, BA8 2026-12-21): tracked files a BUILD writes, so a branch committed
# from a warm tree carries the build's copy and its overlay hands that to the next build. The RT-BE88U and GT-BE98 Pro
# overlays carried all of these until 2026-12-21 (the identity rules above accepted them as closed objects): those
# branches had ASUS's copies as Merlin's tree has them, while canon has had a build's copies since 580669b10f9
# (2026-07-27, a commit from a warm tree) - another pktrunner.o (a re-link of the same code), three airiq binaries,
# bcmmcast.o's mode, the bootloader bundle script, two bdmf headers as links. None of it is model identity: each is
# rewritten by the build or built on no model, so the image is the same either way, and the overlay now leaves canon's
# copy in place. Refused before any identity rule, with the reason. Keep in step with BUILD_WRITTEN in
# Build_Scripts/ci/check_commit_shape.py (the same paths, checked on canon commits).
BUILD_WRITTEN = [
    (re.compile(r"^release/src-rt-5\.04behnd\.4916/bcmdrivers/broadcom/char/pktrunner/impl2/pktrunner\.o$"),
     "the build copies it to pktrunner_dep.o once and then writes its own link output over it (impl2/Makefile); "
     "a model that needs its own runner object carries it in its platform archive, named in its list"),
    (re.compile(r"^release/src-rt-5\.04behnd\.4916/bootloaders/build/work/generate_bundle_itb$"),
     "the build copies generate_bundle_itb_base over it at every run (release/src-rt/Makefile)"),
    (re.compile(r"^release/src-rt-5\.04behnd\.4916/rdp/projects/[^/]+/target/bdmf/framework/bdmf_\w+\.h$"),
     "canon tracks it as a symbolic link and the build makes the link again; a regular file here was copied out "
     "of a build tree"),
    (re.compile(r"^release/src-rt-5\.04behnd\.4916/bcmdrivers/opensource/.*\.(o|ko)$"),
     "it is compiled from the open source beside it"),
    (re.compile(r"^release/src-rt-5\.04behnd\.4916/bcmdrivers/.*/airiq/prebuilt/"),
     "the Air-IQ app is built on no model (RTCONFIG_AIRIQ is set nowhere), so it only adds weight"),
]


def build_written(path):
    """the reason a build writes this path, or None"""
    for rx, why in BUILD_WRITTEN:
        if rx.match(path):
            return why
    return None

BANNER_RE = re.compile(r"[A-Za-z0-9_-]*_REAPER_Header(_anim)?\.(png|webp)")


# ---- (6) identity pins (review 2026-11-30 F-2, built 2026-12-08) ---------------------------------------------
# Rules (2)-(5) are strict for shared text, but an identity file - a closed object, a bootloader file, target.mak's
# build flags - passed with ANY content: a regenerated overlay could swap pktrunner.o for another build, revert a
# bootloader change or drop a flag (the GT-BE98 Pro branch still says FW_CHK_BOARDID=n; an overlay regenerated from it
# would undo the 2026-12-07 upload check) and this gate said "identity only". Now each such file's content is pinned
# in overlays/identity-pins.txt, one line per model and path: a binary file by git's own blob ids from its `index`
# line, a text file by the sha256 of its changed lines, a mode change by its modes. A changed, new or vanished pinned
# file fails the gate; a real change is made with --repin, which prints every difference for review, and the pins are
# committed with the overlay. The pins live in the same repository, so they make a change visible and deliberate - they
# do not stop someone who edits both (the review's own caveat). Banner images are pinned as well since 2026-12-20
# (REAPER-OVL-PINIMG).
PINS_FILE = "identity-pins.txt"


def is_banner_image(path):
    return path.startswith("release/src/router/www/images/") and bool(BANNER_RE.search(path))


def pinnable(model, path):
    """an overlay file this gate accepts on identity grounds, whose content is therefore pinned"""
    # REAPER-OVL-PINIMG (review 2026-12-20, F-5): banner images are pinned too (they were left out: "rules 3 and 5
    # own them" - those rules look at names, never at what the file holds)
    return is_identity_blob(path) or path in IDENTITY_TEXT or path in IDENTITY_TEXT_MODELS


def signatures(patch_path):
    """{path: signature} for every file of a patch. Binary: 'blob OLD..NEW' (git's own blob ids); text: 'lines
    sha256:<hex>' of the changed lines in order; plus 'mode A->B', 'new file M', 'deleted file M'. A path in two
    blocks (a symlink <-> file type change) joins both with ' + '."""
    import hashlib
    hdr = re.compile(r"^diff --git a/(.*) b/(.*)$")
    recs, cur = [], None
    for line in open(patch_path, encoding="utf-8", errors="replace"):
        line = line.rstrip("\n")
        m = hdr.match(line)
        if m:
            cur = {"path": m.group(2) if m.group(1) == m.group(2) else m.group(2), "idx": "", "modes": [],
                   "binary": False, "lines": [], "hunk": False}
            recs.append(cur)
            continue
        if cur is None:
            continue
        if not cur["hunk"] and not cur["binary"]:
            if line.startswith("index "):
                cur["idx"] = line.split()[1]
                continue
            for k in ("old mode ", "new mode ", "new file mode ", "deleted file mode "):
                if line.startswith(k):
                    cur["modes"].append(k.strip() + " " + line[len(k):].strip())
            if line.startswith("GIT binary patch"):
                cur["binary"] = True
                continue
            if line.startswith("@@"):
                cur["hunk"] = True
                continue
            continue
        if cur["hunk"] and line[:1] in ("+", "-") and not line.startswith(("+++ ", "--- ")):
            cur["lines"].append(line)
    out = {}
    for r in recs:
        parts = []
        if r["binary"]:
            parts.append("blob " + r["idx"])
        elif r["lines"]:
            parts.append("lines sha256:" + hashlib.sha256("\n".join(r["lines"]).encode("utf-8")).hexdigest()[:32])
        parts.extend(r["modes"])
        sig = "; ".join(parts) or "empty"
        out[r["path"]] = (out[r["path"]] + " + " + sig) if r["path"] in out else sig
    return out


def load_pins(overlays_dir):
    """{(model, path): signature}, or None when the pin file is missing"""
    p = os.path.join(overlays_dir, PINS_FILE)
    if not os.path.exists(p):
        return None
    pins = {}
    for line in open(p, encoding="utf-8"):
        line = line.rstrip("\n")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        f = line.split("\t")
        if len(f) == 3:
            pins[(f[0], f[1])] = f[2]
    return pins


def write_pins(overlays_dir, pins):
    p = os.path.join(overlays_dir, PINS_FILE)
    head = ("# Identity pins for check_overlays.py rule (6) (review 2026-11-30 F-2). One line per model and overlay file the\n"
            "# gate accepts on identity grounds: <MODEL> TAB <path> TAB <signature>. Do not edit by hand: run\n"
            "#   python3 build-scripts/ci/check_overlays.py --repin overlays [MODEL ...]\n"
            "# after regenerating an overlay, read every change it prints, and commit this file with the overlay.\n")
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(head)
        for (m, path) in sorted(pins):
            f.write("%s\t%s\t%s\n" % (m, path, pins[(m, path)]))


def repin(overlays_dir, models):
    old = load_pins(overlays_dir) or {}
    new = {k: v for k, v in old.items() if k[0] not in models}
    for model in models:
        pp = os.path.join(overlays_dir, "%s.patch" % model)
        if not os.path.exists(pp):
            print("::error::missing overlay %s" % pp)
            return 1
        for path, sig in signatures(pp).items():
            if pinnable(model, path):
                new[(model, path)] = sig
    changes = 0
    for k in sorted(set(old) | set(new)):
        if k[0] not in models or old.get(k) == new.get(k):
            continue
        changes += 1
        if k not in old:
            print("  NEW      %s %s\n           %s" % (k[0], k[1], new[k]))
        elif k not in new:
            print("  REMOVED  %s %s\n           was %s" % (k[0], k[1], old[k]))
        else:
            print("  CHANGED  %s %s\n           was %s\n           now %s" % (k[0], k[1], old[k], new[k]))
    write_pins(overlays_dir, new)
    print("\nidentity pins: %d change(s) for %s - review each one above, then commit %s with the overlay(s)"
          % (changes, ", ".join(models), PINS_FILE))
    return 0


def is_identity_blob(path):
    return any(rx.match(path) for rx in IDENTITY_BLOB_RE)


def parse(patch_path):
    """-> {path: {"binary": bool, "changed": [lines]}}"""
    files, cur, old_name = {}, None, None
    hdr = re.compile(r"^diff --git a/(.*) b/(.*)$")
    for line in open(patch_path, encoding="utf-8", errors="replace"):
        line = line.rstrip("\n")
        m = hdr.match(line)
        if m:
            a, b = m.group(1), m.group(2)
            # A path may appear twice (the symlink->file type change above);
            # merge rather than overwrite so nothing is silently dropped.
            cur = files.setdefault(a if a == b else b, {"binary": False, "changed": [], "modes": []})
            # REAPER-OVL-RENAME (2026-12-14): a rename or a copy names two paths, and git changes both. The file
            # is judged under its NEW name like any other; the old name is listed too (git's own file list holds
            # it - with only the new name here, the gate reported "the files ... differ" for every rename), and a
            # rename marks it as taken away, so the rules below judge that as well: taking a shared file away is
            # not identity, and a pinned identity file that was renamed away is reported by its pin.
            old_name = a if a != b else None
            if old_name:
                files.setdefault(old_name, {"binary": False, "changed": [], "modes": []})
            continue
        if cur is None:
            continue
        if old_name and line == "rename from " + old_name:
            files[old_name]["changed"].append("-(the whole file: renamed to another name)")
            continue
        # REAPER-OVL-MODES (review 2026-12-20, F-5): the mode lines of the file header (a hunk line never starts
        # with one of these words: it starts with a blank, + or -)
        for k in ("old mode ", "new mode ", "new file mode ", "deleted file mode "):
            if line.startswith(k):
                cur.setdefault("modes", []).append(k.strip() + " " + line[len(k):].strip())
        if line.startswith("GIT binary patch"):
            cur["binary"] = True
        elif line.startswith(("+++", "---")):
            continue
        elif line[:1] in ("+", "-") and not cur["binary"]:
            cur["changed"].append(line)
    return files


def check(model, patch_path, pins="load"):
    problems = []
    files = parse(patch_path)
    if pins == "load":
        pins = load_pins(os.path.dirname(os.path.abspath(patch_path)))
    if not files:
        return ["overlay parsed to zero files - wrong format or empty"]
    # REAPER-PATCHGIT: every file name judged below comes from a 'diff --git' line; the one shared reader refuses a
    # patch whose '---' / '+++' lines (the names git applies) say something else, and the files judged below must be
    # exactly the files git changes when it applies the overlay (REAPER-ONEREADER: the copy of the older check
    # that stood in this file is gone)
    git_files, git_problems = rpp.verify(open(patch_path, "rb").read(), "apply")
    for ln, why in git_problems:
        problems.append("line %d: %s" % (ln, why))
    if not git_problems and set(git_files) != set(files):
        problems.append("the files this gate read and the files git changes differ: %s"
                        % ", ".join(sorted(set(git_files) ^ set(files))[:6]))

    mine = MODEL_BANNER[model]
    for path, info in sorted(files.items()):
        # (1) dictionaries must never ride in an overlay: CI siblings take their
        # translations from the patch series, which is what keeps all 25 packs in
        # lockstep across the fleet. An overlay dict would pin a sibling to a
        # stale language set that no lockstep check would notice.
        if path.endswith(".dict"):
            problems.append("%s: dictionaries must never appear in an overlay" % path)
            continue

        # (5b) REAPER-OVL-BANNERIMG (review 2026-12-20, F-5): a path named like a banner image used to pass with any
        # name, any content and any mode. A symbolic link of that name passed too - and the web server hands out
        # banner images without a login, so the link's target (any file root can read) was served to anybody on
        # the LAN. An overlay installs its model's two images and takes the canon's two away: nothing else, each
        # as a binary block of a regular file. Their content is pinned (rule 6).
        if is_banner_image(path):
            name = path.rsplit("/", 1)[1]
            modes = info.get("modes", [])
            stem = re.sub(r"_REAPER_Header(_anim)?\.(png|webp)$", "", name)
            if any(m.split()[-1] == "120000" for m in modes):
                problems.append("%s: a symbolic link named like a banner image - banner images are served without a "
                                "login, so the file the link points to would be too" % path)
            elif not info["binary"]:
                problems.append("%s: named like a banner image but changed as text, not as a binary file" % path)
            elif stem == mine:
                if not (len(modes) == 1 and re.match(r"^new file mode 100(644|755)$", modes[0])):
                    problems.append("%s: this model's banner image must come as a new regular file (it is: %s)"
                                    % (path, "; ".join(modes) or "a change to a file that is already there"))
            elif stem == CANON_BANNER:
                if not (len(modes) == 1 and re.match(r"^deleted file mode 100(644|755)$", modes[0])):
                    problems.append("%s: the canon's banner image can only be taken away (it is: %s)"
                                    % (path, "; ".join(modes) or "a change to the file"))
            else:
                problems.append("%s: a banner image that is neither %s's own (%s) nor the canon's - an overlay "
                                "installs its model's two images and takes the canon's two away, nothing else"
                                % (path, model, mine))
            continue
        # (1b) REAPER-OVL-BUILDOUT: a file the build writes is never model identity
        why = build_written(path)
        if why:
            problems.append("%s: build output, not model identity - %s. Take canon's copy on the model branch and "
                            "regenerate the overlay" % (path, why))
            continue
        if is_identity_blob(path):
            continue
        if path in IDENTITY_TEXT:
            continue
        if path in IDENTITY_TEXT_MODELS:
            if model not in IDENTITY_TEXT_MODELS[path]:
                problems.append("%s: model identity for %s only - it has no business in the %s overlay"
                                % (path, ", ".join(IDENTITY_TEXT_MODELS[path]), model))
            continue

        if path in BANNER_REF_FILES:
            # (2) THE CORE GATE: banner-filename swaps only.
            offending = [l for l in info["changed"] if not BANNER_RE.search(l)]
            if offending:
                problems.append(
                    "%s: %d changed line(s) are NOT banner references - the overlay is "
                    "reverting shared code (port the rung to the sibling branch first, "
                    "then regenerate). First: %s"
                    % (path, len(offending), offending[0][:120])
                )
            # (2b) REAPER-OVL-SWAP (review 2026-12-20, F-5 / F-B3): "contains a banner name" is not "is a banner
            # swap". Any added line passed when a banner file name stood somewhere in it (a comment is enough) -
            # script on the sign-in page, for one. The removed lines and the added lines must be the same lines
            # once the banner file name is taken out of both, in the same order.
            if not offending:
                minus = [BANNER_RE.sub("<banner>", l[1:]) for l in info["changed"] if l.startswith("-")]
                plus = [BANNER_RE.sub("<banner>", l[1:]) for l in info["changed"] if l.startswith("+")]
                if minus != plus:
                    odd = next((p for p in plus if p not in minus), None) or next((m for m in minus if m not in plus), "")
                    problems.append(
                        "%s: its changed lines are not a pure banner-name swap (%d removed, %d added; with the banner "
                        "name taken out they must be the same lines). First that has no partner: %s"
                        % (path, len(minus), len(plus), odd[:120]))
            # (3) and the swap must install THIS model's banner, not another's.
            #     This is the v1.8.6 clobber class: a wholesale copy from canon
            #     left every sibling showing "RT-BE96U" in its own header.
            added = {n for l in info["changed"] if l.startswith("+")
                     for n in re.findall(r"([A-Za-z0-9_-]*)_REAPER_Header", l)}
            if added and added != {mine}:
                problems.append(
                    "%s: installs banner(s) %s but %s must install %s (foreign-banner clobber)"
                    % (path, sorted(added), model, mine)
                )
            continue

        # (4) anything else is a shared file that has no business being here.
        problems.append(
            "%s: unexpected file in the overlay. Either it is genuine model identity - "
            "add it to IDENTITY_TEXT/IDENTITY_BLOB_RE with a reason - or canon and the "
            "sibling branch have drifted and the rung needs porting." % path
        )

    # (6) identity pins: every file accepted above on identity grounds carries exactly the pinned content
    sigs = signatures(patch_path)
    want = [p for p in files if pinnable(model, p)]
    if want and pins is None:
        problems.append("%s is missing next to the overlay - %d identity file(s) of %s are unpinned (run --repin "
                        "and commit the file)" % (PINS_FILE, len(want), model))
    elif pins is not None:
        for path in sorted(want):
            have, pin = sigs.get(path, "?"), pins.get((model, path))
            if pin is None:
                problems.append("%s: identity file not pinned - its content was never reviewed (%s). If it belongs "
                                "here: --repin %s, then commit %s" % (path, have, model, PINS_FILE))
            elif pin != have:
                problems.append("%s: identity content CHANGED from its pin - was %s, now %s. A closed object, "
                                "bootloader file or build flag is not what was reviewed (a stale regeneration?). If the "
                                "change is intended: --repin %s and commit %s with the overlay" % (path, pin, have, model, PINS_FILE))
        for (m, path) in sorted(pins):
            if m == model and path not in files:
                problems.append("%s: pinned identity file is no longer in the %s overlay - a model difference "
                                "vanished (canon content will ship). If intended: --repin %s" % (path, model, model))

    # (5) the canon banner pair must be removed, or the image ships two banners
    # and reaper_verify's identity check fails late instead of here.
    imgs = [p for p in files if "_REAPER_Header" in p]
    if not any(CANON_BANNER in p for p in imgs):
        problems.append("overlay never removes canon's %s banner pair" % CANON_BANNER)
    if not any(mine in p for p in imgs):
        problems.append("overlay never installs %s's own banner pair" % mine)
    return problems


def main():
    args = sys.argv[1:]
    if args and args[0] == "--repin":
        d = args[1] if len(args) > 1 else "overlays"
        return repin(d, args[2:] or sorted(MODEL_BANNER))
    d = sys.argv[1] if len(sys.argv) > 1 else "overlays"
    models = sys.argv[2:] or sorted(MODEL_BANNER)
    rc = 0
    for model in models:
        p = os.path.join(d, "%s.patch" % model)
        if not os.path.exists(p):
            print("::error::missing overlay %s" % p)
            rc = 1
            continue
        problems = check(model, p)
        if problems:
            rc = 1
            print("  %s: %d problem(s)" % (model, len(problems)))
            for msg in problems:
                print("::error title=%s overlay::%s" % (model, msg))
        else:
            n = len(parse(p))
            print("  %s: OK - %d file(s), identity only" % (model, n))
    print("\noverlay shape gate: %s" % ("FAIL" if rc else "pass"))
    return rc


if __name__ == "__main__":
    sys.exit(main())
