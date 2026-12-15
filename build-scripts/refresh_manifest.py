#!/usr/bin/env python3
"""Refresh the on-router firmware update discovery files from the PUBLISHED
GitHub releases of one version.

The router's update check (rom/webs_scripts/reaper_webs_update.sh) greps
updates/manifest_3006.txt for PRODUCTID#VARIANT#, and the notes viewer
(reaper_webs_note.sh) fetches updates/notes/Reaper_v<X.Y.Z>.txt. Both were only
ever written by the maintainer's stage_release.ps1 (private tooling outside this repo; the local ship
flow), so a version published through the CI hand-off shipped as GitHub
releases while the manifest still advertised the previous version and the
on-router check reported "up to date". This script closes that gap: it is run
once, after the per-model release matrix finishes, and rebuilds the three
discovery files from the release assets that were just published -- taking the
authoritative sha256 (from each release's SHA256SUMS asset) and byte size (from
the asset metadata), so the numbers always match what users actually download.

Per-model MERGE: only the models passed in are rewritten; any other model's
existing manifest line is preserved, so a single-model release never drops the
rest of the fleet.

Env in: GH_TOKEN, GITHUB_REPOSITORY, V (e.g. v2.3.2), VNUM (2.3.2),
        MODELS (space list of productids), DATE (YYYY-MM-DD),
        CHANGELOG (optional path; default docs/CHANGELOG.md).
Writes:  updates/manifest_3006.txt, releases/latest.json,
         updates/notes/Reaper_<V>.txt  (relative to CWD = repo root).

BETA CHANNEL (v3.1.0). A Dev-branch publish tags releases vX.Y.Z-beta-<MODEL>;
the workflow passes that V. For it this script writes a SECOND manifest line per
model and variant, MODEL#VARIANT-beta#X.Y.Z#url#sha#size, leaves the stable line
and releases/latest.json untouched, and writes the note as Reaper_vX.Y.Z-beta.txt.
Firmware before v3.1.0 anchors its grep on "VARIANT#" and never sees the beta
line; v3.1.0+ reads it only when the admin opted in, and offers it only to a box
already on the newest stable and only when the beta number is higher than the
stable's. The manifest enforces the second half too: a beta line is dropped
when the stable line reaches (or passes) its number, and never written below it.

FLOOR LINE (2026-10-18). The router reports "check failed" when its
MODEL#VARIANT# stable line is missing, and it stops there before it reads any
beta line, whatever the Beta Channel switch says. A model ported after the
newest stable publish (BQ16 and BQ16_PRO joined at v3.3.x, the stable was
v3.2.3) therefore had only beta lines and every check on it failed. Whenever a
beta line has no stable line beside it, this script writes a floor stable line
MODEL#VARIANT#0.0.0#<releases page>: no build is numbered at or below 0.0.0, so
it is never offered, the beta-on box falls through to the beta line and the
beta-off box reports up to date. The model's first real stable replaces it.
"""
import os
import re
import json
import sys
import urllib.error
import urllib.request

TOK = os.environ.get("GH_TOKEN", "")
REPO = os.environ["GITHUB_REPOSITORY"]
V = os.environ["V"]            # tag version, with the leading v (v2.3.2, or v2.3.2-beta)
VNUM = os.environ["VNUM"]      # numeric X.Y.Z the manifest compares (2.3.2)
DATE = os.environ["DATE"]
MODELS = os.environ["MODELS"].split()
CHANGELOG = os.environ.get("CHANGELOG", "docs/CHANGELOG.md")
BETA = V.endswith("-beta")
VPLAIN = V[:-5] if BETA else V          # v2.3.2 - the CHANGELOG heading
if VNUM.endswith("-beta"):
    VNUM = VNUM[:-5]
if not re.fullmatch(r"\d+\.\d+\.\d+", VNUM):
    sys.exit("VNUM must be X.Y.Z (got %r) - the router rejects anything else" % VNUM)


def vnum(s):
    """X.Y.Z -> comparable tuple; anything else sorts lowest."""
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", s or "")
    return tuple(int(x) for x in m.groups()) if m else (-1, -1, -1)

# manifest productid -> latest.json short model key
SHORT = {"RT-BE96U": "BE96U", "RT-BE86U": "BE86U", "RT-BE88U": "BE88U",
         "GT-BE98": "BE98", "GT-BE98_PRO": "BE98Pro",
         "GT-BE19000": "BE19000", "BQ16": "BQ16", "BQ16_PRO": "BQ16Pro"}


def api(url, octet=False):
    req = urllib.request.Request(url)
    # Authenticate only when a token is actually present. This repository is
    # public, so a local recovery run -- refreshing the manifest by hand after a
    # manual publish -- needs no PAT; an unconditional "Bearer " header 401s
    # instead of falling back to anonymous. CI always sets GH_TOKEN, so the
    # workflow path is unchanged. Anonymous is rate-limited to 60 requests/hour
    # per IP; this script makes roughly one per model plus one listing.
    if TOK:
        req.add_header("Authorization", "Bearer " + TOK)
    req.add_header("Accept", "application/octet-stream" if octet
                   else "application/vnd.github+json")
    return urllib.request.urlopen(req, timeout=60).read()


def sha_map(assets):
    """Download a release's SHA256SUMS asset and map filename -> hash."""
    out = {}
    named = [n for n in assets if n.startswith("SHA256SUMS-")]
    if not named:
        return out
    body = api("https://api.github.com/repos/%s/releases/assets/%s"
               % (REPO, assets[named[0]]["id"]), octet=True).decode()
    for line in body.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        h, _, f = line.partition("  ")      # sha256sum: two spaces
        if not f:
            h, _, f = line.partition(" ")
        out[f.strip().lstrip("*")] = h.strip()   # strip binary-mode marker
    return out


def gather():
    """Return (manifest_lines dict, latest entries dict) for the given models."""
    lines = {}      # (productid, variant) -> manifest line
    latest = {}     # short model key -> [entry, ...]
    for prod in MODELS:
        tag = "%s-%s" % (V, prod)
        try:
            rel = json.loads(api("https://api.github.com/repos/%s/releases/tags/%s"
                                 % (REPO, tag)))
        except urllib.error.HTTPError as e:
            # 2026-12-06: a manifest-only run started while the build was still running (v4.0.0) ended in a bare
            # "HTTP Error 404" traceback. Name the release and say what to do; nothing has been written yet.
            if e.code == 404:
                sys.exit("release %s is not published - the manifest is written from the PUBLISHED releases of %s. "
                         "Wait for the build run to publish them (its Publish job), then start this again. "
                         "Nothing was written." % (tag, V))
            raise
        assets = {a["name"]: a for a in rel["assets"]}
        shas = sha_map(assets)
        entries = []
        for name, a in sorted(assets.items()):
            if not name.endswith(".pkgtb"):
                continue
            variant = "noMCP" if "noMCP" in name else "MCP"
            url = "https://github.com/%s/releases/download/%s/%s" % (REPO, tag, name)
            key_variant = variant + "-beta" if BETA else variant
            lines[(prod, key_variant)] = "%s#%s#%s#%s#%s#%s" % (
                prod, key_variant, VNUM, url, shas.get(name, ""), a["size"])
            entries.append({"file": name, "sha256": shas.get(name, ""),
                            "size": a["size"], "url": url})
        if not entries:
            sys.exit("no .pkgtb assets on release %s" % tag)
        latest[SHORT.get(prod, prod)] = entries
    return lines, latest


def write_manifest(new_lines):
    # keep this header byte-identical to the maintainer's stage_release.ps1 so the
    # two writers (local ship / CI publish refresh) never churn each other.
    hdr = ("# Reaper firmware update manifest (3006 line) - generated by stage_release.ps1\n"
           "# format: PRODUCTID#VARIANT#VERSION#DOWNLOAD_URL#SHA256#SIZE\n"
           "# (sha256+size consumed by reaper_webs_upgrade.sh Phase 2 in-GUI install;\n"
           "#  Phase 1 firmware ignores the extra fields)\n"
           "# PRODUCTID#VARIANT-beta#... = the beta (branch Dev-Uni) for that model/variant (v3.1.0+\n"
           "#  firmware, opt-in; offered only above the stable line's number)\n")
    merged, order = {}, []
    if os.path.exists("updates/manifest_3006.txt"):
        for line in open("updates/manifest_3006.txt"):
            if line.startswith("#") or not line.strip():
                continue
            p = line.rstrip("\n").split("#")
            if len(p) < 2:
                continue
            key = (p[0], p[1])
            merged[key] = line.rstrip("\n")
            order.append(key)
    for key, line in new_lines.items():
        prod, variant = key
        ver = line.split("#")[2]
        if variant.endswith("-beta"):
            stable = merged.get((prod, variant[:-5]))
            if stable and vnum(stable.split("#")[2]) >= vnum(ver):
                print("beta %s for %s#%s not written: the stable line is already at %s"
                      % (ver, prod, variant[:-5], stable.split("#")[2]))
                continue
        else:
            beta_key = (prod, variant + "-beta")
            beta = merged.get(beta_key)
            if beta and vnum(beta.split("#")[2]) <= vnum(ver):
                print("beta line %s#%s (%s) retired: the stable line reaches %s"
                      % (prod, beta_key[1], beta.split("#")[2], ver))
                del merged[beta_key]
                order.remove(beta_key)
        if key not in merged:
            order.append(key)
        merged[key] = line
    # a beta with no stable line beside it is unreachable (see FLOOR LINE above)
    for prod, variant in list(order):
        floor_key = (prod, variant[:-5])
        if variant.endswith("-beta") and floor_key not in merged:
            merged[floor_key] = "%s#%s#0.0.0#https://github.com/%s/releases" % (
                prod, floor_key[1], REPO)
            order.append(floor_key)
            print("floor stable line written for %s#%s: no stable release yet"
                  % floor_key)
    # stable lines first, then the beta lines: firmware before v3.1.0 takes the
    # first line whose prefix matches, and its prefix never matches "-beta#",
    # but the order keeps the file readable and the diffs small.
    order = [k for k in order if not k[1].endswith("-beta")] + \
            [k for k in order if k[1].endswith("-beta")]
    with open("updates/manifest_3006.txt", "w", newline="\n") as fh:
        fh.write(hdr + "\n".join(merged[k] for k in order) + "\n")


def write_latest(new_latest):
    if BETA:
        print("beta publish: releases/latest.json (the stable record) left unchanged")
        return
    latest = {"models": {}}
    if os.path.exists("releases/latest.json"):
        latest = json.load(open("releases/latest.json"))
    latest["version"] = V
    latest["date"] = DATE
    latest.setdefault("models", {})
    for short, entries in new_latest.items():
        latest["models"][short] = entries
    # releases/ no longer holds the images (they are GitHub release assets), so
    # the directory's existence must not be load-bearing: a checkout that has
    # never had one would otherwise fail here and take the publish workflow -
    # and with it the router's update manifest - down with it.
    os.makedirs("releases", exist_ok=True)
    with open("releases/latest.json", "w", newline="\n") as fh:
        json.dump(latest, fh, indent=2)
        fh.write("\n")


def demark(s):
    """Strip markdown emphasis/code markers for the plain-text viewer."""
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    return s.replace("*", "").replace("`", "").strip()


def write_note():
    """On-router 'what's new' = the CHANGELOG section for this version, formatted
    for the .notebox viewer (white-space:pre-wrap monospace). Each changelog
    bullet '- **Headline.** body' becomes a marked headline line, a blank line,
    then the body, with a blank line between items so it scans instead of reading
    as a wall of text. Falls back to a generic pointer when no section exists."""
    os.makedirs("updates/notes", exist_ok=True)
    raw, on = [], False
    if os.path.exists(CHANGELOG):
        for line in open(CHANGELOG, encoding="utf-8"):
            if line.startswith("## " + VPLAIN + " ") or line.rstrip() == "## " + VPLAIN:
                on = True
                continue
            if on and line.startswith("## "):
                break
            if on:
                raw.append(line.rstrip("\n"))

    out, items = ["Reaper %s" % VPLAIN, ""], 0
    if BETA:
        out = ["Reaper %s - BETA" % VPLAIN, "",
               "A beta release: it has had less testing than a stable release.",
               "The previous firmware stays in the standby partition.", ""]
    for line in raw:
        s = line.strip()
        if not s:
            continue
        m = re.match(r"^-\s+\*\*(.+?)\*\*[.:]?\s*(.*)$", s)   # "- **Headline.** body"
        if m:
            head, body = demark(m.group(1)).rstrip("."), demark(m.group(2))
            out.append("> " + head)
            if body:
                out += ["", body]
            out.append("")
            items += 1
        elif s.startswith("- "):                              # bullet without a bold lead
            out += ["> " + demark(s[2:]), ""]
            items += 1
        else:                                                 # lead paragraph, if any
            out += [demark(s), ""]

    if items == 0:
        note = ("Reaper %s is available.\n\nRelease notes: "
                "https://github.com/%s/releases\n" % (V, REPO))
    else:
        out.append("Full changelog: "
                   "https://github.com/%s/blob/%s/docs/CHANGELOG.md" % (REPO, "Dev-Uni" if BETA else "Uni-Main"))
        note = "\n".join(out).rstrip() + "\n"
    with open("updates/notes/Reaper_%s.txt" % V, "w", newline="\n", encoding="utf-8") as fh:
        fh.write(note)


def sign_manifest():
    """v2.7.3: routers verify updates/manifest_3006.txt.sig against the pubkey
    baked into the firmware and REFUSE an unsigned manifest (fail closed) - so
    a refreshed manifest is not publishable until it is re-signed.

    The private key is deliberately OFFLINE-ONLY (never in the repo, never in
    CI secrets - the signature exists precisely so a compromised repository or
    account cannot mint a valid manifest). So: sign here when a key is
    reachable (a LOCAL run - REAPER_MANIFEST_KEY, or the reaper-keys folder
    next to the repos), and otherwise print the loud reminder (a CI run - the
    workflow's signature-status step and repo-hygiene both enforce it).

    Gated by build-scripts/signing.conf (owner shelved enforcement
    2026-08-23): while MANIFEST_SIGNING=off this is a silent no-op."""
    import subprocess
    try:
        with open("build-scripts/signing.conf") as fh:
            if not any(l.strip() == "MANIFEST_SIGNING=on" for l in fh):
                print("manifest signing: disabled (build-scripts/signing.conf) - skipped")
                return
    except OSError:
        print("manifest signing: no signing.conf - skipped")
        return
    key = os.environ.get("REAPER_MANIFEST_KEY", "")
    if not key:
        for cand in ("../reaper-keys/manifest_rsa4096.pem",
                     os.path.expanduser("~/reaper-keys/manifest_rsa4096.pem")):
            if os.path.isfile(cand):
                key = cand
                break
    pub = "build-scripts/manifest_pub.pem"
    man = "updates/manifest_3006.txt"
    sig = man + ".sig"
    if key and os.path.isfile(key) and os.path.isfile(pub):
        raw = subprocess.run(["openssl", "dgst", "-sha256", "-sign", key, man],
                             capture_output=True)
        if raw.returncode == 0:
            import tempfile
            b64 = subprocess.run(["openssl", "base64", "-A"], input=raw.stdout,
                                 capture_output=True)
            with open(sig, "wb") as fh:
                fh.write(b64.stdout + b"\n")
            tf = tempfile.NamedTemporaryFile(delete=False)
            tf.write(raw.stdout)
            tf.close()
            ver = subprocess.run(["openssl", "dgst", "-sha256", "-verify", pub,
                                  "-signature", tf.name, man],
                                 capture_output=True)
            os.unlink(tf.name)
            if ver.returncode == 0:
                print("signed %s (self-verified against %s)" % (sig, pub))
                return
            os.unlink(sig)
            print("ERROR: signature did not verify against %s - key/pubkey "
                  "mismatch; sig removed" % pub)
            sys.exit(1)
        print("ERROR: openssl signing failed: %s"
              % raw.stderr.decode(errors="replace").strip())
        sys.exit(1)
    print("NOTE: no signing key reachable - %s is now STALE. Run "
          "build-scripts/sign_manifest.sh (offline key) and commit the .sig, "
          "or every fielded >=v2.7.3 router reports 'check failed'." % sig)


def main():
    new_lines, new_latest = gather()
    write_manifest(new_lines)
    write_latest(new_latest)
    write_note()
    sign_manifest()
    print("refreshed manifest / %s / notes for %s (models: %s)"
          % ("latest.json" if not BETA else "beta lines", V, " ".join(MODELS)))


if __name__ == "__main__":
    main()
