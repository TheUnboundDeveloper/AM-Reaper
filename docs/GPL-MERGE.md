# Merging a new ASUS/Merlin GPL drop into the Reaper fork

> **Doc status:** current as of **v4.5.0** · 2026-12-29 <!--@stamp-->

A step-by-step developer guide for bringing a new upstream Asuswrt-Merlin (or raw
ASUS GPL) source drop into the RT-BE96U "reaper" fork with the least pain.

It assumes the **mergeability refactor** (2026-07-05) is in place: the Reaper theme
is applied at serve time from one httpd hook, so the stock pages are pristine and
fast-forward cleanly. If you are reading this on a fork that still has the theme
inlined into 165 pages, do that refactor first (see "Appendix B").

- **Branch:** `be96u-only` (local only, **never pushed** upstream)
- **Build clone (authoritative):** `/home/reaper/asuswrt-be96u` on WSL `Ubuntu-20.04`, user `reaper`
- **Upstream base of the current stack:** `ca72a61f8bc` (Asuswrt-Merlin 3006.102.10, ASUS GPL 102_40585; everything after it is reaper work; before v3.6.0 the base was `a7ebfa133a`, 3006.102.8-beta2)
- **Models:** RT-BE96U (primary), RT-BE86U, RT-BE88U and GT-BE98 Pro with the 3006.102.10 tree's own closed objects; GT-BE98, GT-BE19000, ZenWiFi BQ16 and BQ16 Pro on the same tree with the model-specific closed objects of their older GPL drops (section 14; until then they built from a separate 3006.102.8 line) (all BCM4916, `release/src-rt-5.04behnd.4916`; targets `make rt-be96u` / `rt-be86u` / `rt-be88u` / `gt-be98_pro` / `gt-be98` / `gt-be19000` / `bq16` / `bq16_pro`)

---

## 1. Mental model: what the fork actually changes

A merge is only as hard as your footprint on files upstream also edits. After the
refactor the reaper footprint is four layers, listed from cheapest to most costly
to merge:

| # | Layer | Files | Conflicts when... |
|---|---|---|---|
| 1 | **Theme injection** | `httpd/reaper_inject.c` + `.h` (new), one call in `httpd/httpd.c`, one `OBJS` line in `httpd/Makefile` | Almost never. New files never conflict; the hook is a 1-line change at the stable `do_ej` output site |
| 2 | **Theme styling** | `www/reaper/*` (additive), `www/reaper_shell.asp`, `www/Main_ReaperDash.asp` | Never (reaper-owned files upstream doesn't ship) |
| 3 | **SPA-bundle recolor** (deferred) | `www/sysdep/FUNCTION/RWD_UI/rwd_component.css`, `.../SDN/SDN/sdn.css`, `.../SDN/SDN/mlo.css` | Only if upstream edits those 3 files (recolor-only, easy to redo) |
| 4 | **C hardening** | ~46 `.c`/`.h` under `httpd/ rc/ shared/ libovpn/ libcodb/ ...` | The **real merge work** - genuine logic edits (see section 7 + Appendix A) |
| 5 | **Package CVE backports** | bundled third-party pkgs, e.g. avahi (`avahi-core/rr.c`, `avahi-common/{domain,alternative}.c`) | Almost never - these packages are ASUS-frozen; conflicts only if a drop re-imports the package tarball, then re-check each backport vs the new version (same double-fix audit as section 7). See `REAPER-FIXES.md` -> "Package CVE backports" |

Plus one special commit:

- **Model strip** - a mechanical ~5,700-file deletion of the non-BE96U sibling
  models; since the 2026-10-27 rebase it is the `lean:` commit near the **top** of the
  stack (it was `48b0698465`, the first commit, before). Treat it as **regenerable**
  (section 13), not something to hand-merge. It never enters the published series.

The whole point of the refactor: layers 1-2 are conflict-free, so a merge is
"rebase the ~75-commit stack and resolve the ~46 C files + maybe 3 CSS files."

---

## 2. How the theme injection works (so you can re-apply the 1 hook)

`httpd/httpd.c` serves every `text/html` document through `do_ej()`. The refactor
swaps the single output call (currently near `httpd.c:1826`):

```c
// was: handler->output(file, conn_fp);
reaper_output(handler, file, conn_fp);   // + #include "reaper_inject.h" near the top
```

`reaper_output()` (in `reaper_inject.c`) wraps the connection stream with a
`fopencookie()` streaming filter that inserts, exactly once, before the first
`</head>`:

```html
<link rel="stylesheet" type="text/css" href="/reaper/reaper_content.css">
<script>if(self===top){var rp=location.pathname.split("/").pop()||"index.asp";location.replace(rp==="index.asp"?"/Main_ReaperDash.asp":"/reaper_shell.asp#"+rp+location.search);}</script>
```

Properties you rely on when re-applying the hook after a merge:

- **Fail-open** - if `fopencookie` returns NULL the original output path runs unchanged.
- **`text/html` only** - `state.js`, JSON, XML, CSS, appcache are never touched (gated on `handler->mime_type`).
- **Basename skip-list** - the reaper-owned + login/captive pages are excluded (`Main_ReaperDash.asp`, `reaper_shell.asp`, `Main_Login.asp`, `Nologin.asp`, `Captive_Portal.asp`, `Captive_Portal_Advanced.asp`).
- **Fragment-boundary-safe `</head>` matcher** - byte-wise state machine, persistent hold across writes; a document with no `</head>` passes through byte-identical.
- **Runtime kill-switch (up to v3.8.4)** - `nvram set reaper_inject=0; restart_httpd` served the stock UI with no reflash. v3.8.5 removed the stock skin and this switch: every page is a Reaper page.

Because the hook sits at `do_ej`, it reaches every iframe depth including the deep
SDN/MLO SPA docs (`SDN/sdn.html`, `mlo.html`, both `**.htm*`). The `Makefile`
change is a single line (near line 150): `OBJS += reaper_inject.o`.

---

## 3. Prerequisites and environment

- Work in **WSL `Ubuntu-20.04`** as user **`reaper`** (uid 1001). The default WSL
  user is root, which the build's `prebuild_checks` rejects.
- Two clones exist (see the repo-topology memory):
  - **Windows mirror** `.../asuswrt-merlin.ng` - `origin` points at upstream RMerl; this is where a new drop is fetched.
  - **WSL build clone** `/home/reaper/asuswrt-be96u` - its `origin` is the local Windows mirror (`file:///mnt/c/.../asuswrt-merlin.ng/.git`). This is where you rebase and build.
- **Never push** either full tree (`origin` is upstream). Only the separate lean
  repo (`TheUnboundDeveloper/AM-Reaper`) is pushable.
- Run multi-step git/build commands from a **scratchpad `.sh` file** invoked as
  `wsl -d Ubuntu-20.04 -u reaper bash /mnt/c/.../script.sh` - inline
  `VAR=...; cmd $VAR` in `wsl bash -c` arrives with the variable **empty**.
- Take a safety tag before you start: `git tag premerge-$(cat /some/date)` (or any
  fixed label) so `git reset --hard <tag>` restores the known-good stack.

---

## 4. Step 0 - inventory your current footprint

Before merging, snapshot exactly what you carry so you can verify nothing is lost:

```sh
cd /home/reaper/asuswrt-be96u
BASE=ca72a61f8bc
# the reaper stack (should be ~75 commits, oldest first)
git log --oneline --reverse ${BASE}..HEAD
# the C/H hardening surface (the real merge work - ~46 files)
git diff --name-only ${BASE}..HEAD -- release/src/router | grep -E '\.(c|h)$' | sort -u
# confirm the stock theme surface is pristine (should print nothing but reaper-owned)
grep -rl 'reaper_content.css\|reaper_shell.asp' release/src/router/www \
  | grep -vE 'reaper/|reaper_shell.asp|Main_ReaperDash.asp'
```

---

## 5. Step 1 - import the new upstream drop

The drop enters through the Windows mirror, then the WSL clone fetches it:

```sh
# In the Windows mirror (origin = upstream RMerl):
#   git -C /mnt/c/Users/.../asuswrt-merlin.ng fetch origin
#   git -C .../asuswrt-merlin.ng branch import/<ver> <new-upstream-tag-or-sha>
# Then in the WSL build clone:
cd /home/reaper/asuswrt-be96u
git fetch origin
git branch import/<ver> origin/import/<ver>     # a pristine, reaper-free base
```

`import/<ver>` must have **no reaper commits** on it - it is the new pristine base
you rebase onto. Sanity-check that `ca72a61f8bc` is an ancestor of it (same
lineage); if ASUS re-based their history, find the new equivalent base commit and
use that as `BASE` everywhere below.

---

## 6. Step 2 - rebase the reaper stack (and drop the model strip in one command)

Since the 2026-10-27 rebase the strip is the `lean:` commit near the top of the stack:
leave it out of the pick list and regenerate it after the replay (section 13). The
rest of this section describes the original layout, where the model strip
(`48b0698465`) was the **first** reaper commit - a mechanical
5,650-file deletion of the non-BE96U sibling models
(every non-BE96U `router-sysdep.*` directory + sibling
dongle firmware and bootloader configs). It is **fully independent** of the reaper
work (it touches zero `release/src/router` shared source; nothing later depends on
it) and it is **not required to build** rt-be96u - the sibling dirs are dead
weight, not build inputs. So never *replay* it: replaying a mass-deletion just
invites modify/delete conflicts against upstream churn, for no benefit.

Because it is the first commit, you drop it **and** rebase all the real work onto
the pristine base in a single command - start the rebase from the strip's own sha
instead of the base:

```sh
git checkout be96u-only
git rebase --onto import/<ver> 48b0698465 be96u-only
```

This replays only the hardening + UI + refactor commits (which touch
`release/src/router` shared source present in both trees) onto full pristine
upstream, and simply omits the strip. Expect conflicts **only** in the layer 3-4
files (section 7); layers 1-2 and the 165 stock pages / 4 reverted CSS carry zero
reaper edits and never conflict.

### Re-strip (optional cleanup)

Re-stripping is **optional** - the build works with the sibling dirs present. If
you want the lean tree back, re-apply the deletion as a fresh **tip** commit
(keeping it trivially droppable next time):

```sh
# authoritative list of what the original strip removed:
git show 48b0698465 --diff-filter=D --name-only | grep '^release/' > /tmp/strip.txt
xargs -a /tmp/strip.txt rm -f 2>/dev/null
git add -A && git commit -m "strip non-BE96U sibling models (regenerated)"
```

If a new drop adds sibling-model files under new paths, extend the deletion to the
new `router-sysdep.<model>` dirs plus the sibling entries under
`bcmdrivers/.../dongle/sysdeps/<MODEL>` and `bootloaders/build/configs`.

---

## 7. Step 3 - resolve the C hardening conflicts

This is the actual work. The ~46 `.c`/`.h` files (full list in Appendix A) carry
security logic that upstream also edits. For each conflict:

1. **Keep the reaper fix's intent**, re-expressed against the new upstream code.
   The fixes are bounds checks, `strlcpy`/`snprintf` conversions, format-string
   `"%s"` guards, command-injection argv conversions, and charset guards.
   `REAPER-FIXES.md` is the index: every fix has an ID (C1..C8, H*, M*, L*, N*,
   R4-*) and a one-line description of what it does and why.
2. **Cross-check against `REAPER-FIXES.md`** - if upstream already fixed the same
   issue (Merlin back-ports silently), drop the reaper hunk and note it.
3. **Watch the config-gated files.** `rc/multi_wan.c`, `multi_wan_ipv6.c` and the
   TR069 opt-125 path are **not compiled** on BE96U (fixed defensively). Conflicts
   there are low-stakes but still resolve them to keep the source consistent.
4. **Never introduce non-ASCII** into any `www` file - the packaging minifier
   strips non-ASCII bytes. (C files are fine.)

Resolve, `git add`, `git rebase --continue`. Do the C files in small batches and
build between batches if a conflict looked risky.

### Post-rebase: audit for silent double-fixes

A rebase conflict only fires when reaper's fix and an upstream fix touch the
**same lines**. When upstream fixed the same vulnerability in a *different* spot,
git applies both cleanly and says nothing - leaving a silent **double-fix**:
redundant at best; a compounded off-by-one, a double-validation that rejects valid
input, or a now-dead branch at worst. git cannot detect this - you must, with
`REAPER-FIXES.md` as the checklist. Run this **after the whole rebase completes,
before building**:

```sh
NEW=import/<ver>
# Net reaper delta vs the NEW upstream, C/H only. Every hunk here should be a fix
# upstream does NOT already have; a hunk that duplicates protection already present
# in $NEW is a double-fix.
git diff $NEW..HEAD -- '*.c' '*.h'
# Which reaper commits still land on each co-edited file:
for f in $(git diff --name-only $NEW..HEAD -- '*.c' '*.h'); do
  echo "== $f =="; git log --oneline $NEW..HEAD -- "$f"
done
```

Then walk every `REAPER-FIXES.md` ID and open its target function in the merged
tree; confirm the vulnerability is closed **exactly once**:

- upstream now closes it **and** reaper adds a second guard -> **drop reaper's
  hunk** (edit it out / amend the commit) and note it in `REAPER-FIXES.md`;
- only reaper closes it -> keep it;
- both close it partially -> reconcile into **one** guard, never stack two.

Tell-tale double-fixes to look for: two adjacent length clamps on the same buffer,
the same nvram value sanitized twice, a reaper `strlcpy` sitting next to an
upstream `strlcpy`/`snprintf` of the same field, or a validation branch that is now
unreachable. `git blame` the region to separate the two solutions - reaper hunks
carry the reaper author, upstream hunks carry the ASUS/Merlin author.

This audit plus the build + boot + security retest (section 9) is what turns "git
did not complain" into assurance that each vulnerability is fixed exactly once.

---

## 8. Step 4 - re-assert pristineness and re-apply the theme hook

After the rebase completes, prove the stock surface is still pristine and the one
hook survived:

```sh
cd /home/reaper/asuswrt-be96u
NEW=import/<ver>
# 1) no reaper markers in any stock page (only reaper-owned should match)
grep -rl 'reaper_content.css\|reaper_shell.asp' release/src/router/www \
  | grep -vE 'reaper/|reaper_shell.asp|Main_ReaperDash.asp'      # -> empty
# 2) the 4 de-inlined CSS files are byte-identical to the new upstream
for f in www/form_style.css www/index_style.css \
         www/device-map/clientlist.css www/device-map/device-map.css; do
  echo -n "$f: "; git diff $NEW -- release/src/router/$f | wc -l   # -> 0
done
# 3) the theme hook is present
grep -n 'reaper_output' release/src/router/httpd/httpd.c            # -> the do_ej call
grep -n 'reaper_inject.o' release/src/router/httpd/Makefile         # -> OBJS line
```

If upstream moved the `do_ej` output call, re-apply the 1-line `reaper_output(...)`
swap at its new location and re-add `#include "reaper_inject.h"`.

---

## 9. Step 5 - rebuild and validate

Follow the BUILD SOP (see the build-SOP memory / `docs/DEV-SETUP.md`). Summary:

```sh
# pre-flight (as needed): /bin/sh -> bash; chown any root-owned files back to
# reaper (UNC edits flip ownership); restore the WL router symlink; add the
# gcc-10.3 toolchain bins to PATH.
cd release/src-rt-5.04behnd.4916 && nice make rt-be96u -j1     # ~25-30 min full build
```

Success criteria (verify all): log has `Done! Image 96813GW has been built`,
`MAKE_EXIT=0`, `reaper_inject.o` links into httpd, and the fresh
`RT-BE96U_3006_102.10_Reaper_v<version>_nand_squashfs.pkgtb` mtime is newer than the build
start. Then verify the staged rootfs (`targets/96813GW/fs/www` is **minified** -
grep, do not diff):

```sh
FS=targets/96813GW/fs/www
grep -rl 'reaper_content.css' $FS | grep -vE 'reaper/|reaper_shell|Main_ReaperDash' | wc -l  # 0
grep -c 'Phase-B migration' $FS/reaper/reaper_content.css                                     # 2
```

**On-device (flash the squashfs, not the loader):** theme present at every depth
incl. the SDN/MLO SPA and the device-map View List; top-level pages bounce into the
shell; login/logout/reboot behave; HW QoS + CAKE still activate; and the
(up to v3.8.4, while the stock skin shipped) the **kill-switch** worked: `nvram set reaper_inject=0; restart_httpd` -> clean stock UI,
`=1` -> theme returns. A local **mock router** (`/home/reaper/mock_router.py`,
serves the staged fs on :8188 and reimplements the injection) validates the
renderable pages off-device, but cannot render the auth-gated SPA - that needs the
router.

---

## 10. Step 6 - update the records

- `REAPER-FIXES.md` - if you dropped any hunk because upstream fixed it, mark that
  row. Add a note for the new base version.
- `GPL-MERGE.md` (this file) - update `BASE` and any moved hook line.
- Bump the version string if the base version changed (`release/src-rt/version.conf`
  via `EXTENDNO=Reaper_v<X>`; see the build-SOP memory).
- Sync the lean repo (`REAPER-FIXES.md`, `patches/` = `git format-patch` of the
  hardening commits, and this guide), then push **the lean repo only**.

**Patch-series regeneration recipe (the series is now at 1136 <!--@patchcount--> patches, through v4.5.0 <!--@treever-->,
appended + full-replay verified — `git am --keep-cr` of the series onto a fresh
worktree of the base returned `AM_EXIT=0` and reproduced `release/src/router` with the
only differences being vendored `*.md` files the pathspec
deliberately excludes. **Cutting a rung is now one command — `cut_rung.sh` (maintainer tooling, kept outside this repo)** — which does the export, identity normalization, gapless check, full-series replay, provenance update, overlay-overlap check, CI pin and PII scan in order; the manual recipe below is what it automates, kept for when something needs doing by hand.
It was 535 at v2.7.6; 528 at v2.7.3; 424 at v2.4.1; 406 at v2.3.7; 379 at v2.3.3; 374 at v2.3.1, repaired + replay-verified 2026-08-09; 325 at v2.1.5 (322 under the pre-repair numbering);
it was 215 at v1.7.7, and the 190-patch v1.6.6 run on 2026-07-19 was validated
`git am --keep-cr` clean onto a fresh `a7ebfa133a` worktree with a matching
`release/src/router` tree hash — as were the 181-patch v1.6.0, 178-patch v1.5.9 and
150-patch v1.5.0a runs. NOTE: every patch since `0211` (`0212`–`0271`, v1.7.5–v2.0.0)
was **appended** per-version to the existing series, not produced by a full regeneration, to avoid
re-introducing an old absolute build-path reference that a full regen would pull back in
from an unscrubbed commit message. The `0262`–`0271` (v1.9.8–v2.0.0) append was cut from
`2f84abb9..<v2.0.0-tip>` (v1.9.7 tip → v2.0.0 tip) with `--start-number 262`, author already normalized,
and validated `git am --keep-cr` clean onto a fresh worktree at the v1.9.7 tip (zero
`release/src/router` diff vs the v2.0.0 tip). When you do run a full regeneration, expect gapless
renumbering to `0271` and re-apply the message scrub below. NOTE the v1.6.0 sync also
cherry-picked the `radio-count` dashboard + the v1.6.0 commit onto `be96u-only` — they
had been built on the `rt-be86u` branch; always confirm `git branch --show-current` is
`be96u-only` before an RT-BE96U build/commit.) One extra step since the 2026-07-13
compliance scrub: after
regenerating from the (unscrubbed) build clone, re-apply the message-level scrub
`s|/home/builder|/home/builder|g; s|ASUS-Merlin-Reaper|AM-Reaper|g` to the patch
files — commit messages in the clone still carry the pre-scrub strings (patch 0038
is the known instance) and must not re-enter the public series:**

```bash
BASE=ca72a61f8bc                     # the upstream base (3006.102.10; a7ebfa133a before v3.6.0)
STRIP=$(git log --format=%H --grep='^lean: re-apply the be96u-only tree removals' $BASE..HEAD)   # the model strip (excluded)

# 1. format-patch with a pathspec that EXCLUDES docs/meta -> doc hunks are stripped
#    from mixed commits (e.g. a version bump that also edits REAPER-FIXES.md) and
#    pure-doc commits are skipped automatically.
git format-patch $BASE..HEAD -o /tmp/stage -N --no-cover-letter -- \
  . ':(exclude)*.md' ':(exclude)docs' ':(exclude).mailmap' \
  ':(exclude).gitattributes' ':(exclude).gitignore'

# 2. drop the model-strip commit's patch (first line "From <hash> …"), renumber
#    survivors 0001.. with no gaps, and normalize the author line:
#    sed 's/^From: .*/From: reaper <theunbounddeveloper@outlook.com>/'

# 3. VALIDATE (do not skip): apply onto a fresh BASE worktree with --keep-cr and
#    confirm zero source diff vs HEAD.
git worktree add --detach /tmp/wt $BASE
cd /tmp/wt && git am --keep-cr /tmp/final/*.patch
git --git-dir=<clone>/.git --work-tree=/tmp/wt diff --name-only HEAD -- release/src/router   # must be empty
```

`--keep-cr` is mandatory when applying (some third-party files — `lltdc` — are
CRLF; without it the CR is stripped and the series fails at `qospktio.c`).

---

## 11. The durable exit: upstream the hardening

Layer 4 (the ~46 C files) is the only recurring cost. Every fix accepted into
Asuswrt-Merlin leaves the fork permanently. Maintain the fixes as a patch queue
(`git format-patch ca72a61f8bc..HEAD -- <hardening files>`) and submit them as a
PR series; `REAPER-FIXES.md` is written to double as the submission changelog. As
fixes land upstream, delete them from the stack - a merge then gets cheaper every
release.

> Author identity: the historical hardening commits carry an early personal email
> as their raw author. The repo `.mailmap` fixes *display* only, and
> `git format-patch` emits the raw author regardless. So after **regenerating**
> patches, normalize the `From:` lines to `reaper <theunbounddeveloper@outlook.com>`
> before committing them to the lean repo (the current `patches/` are already
> normalized) - otherwise the personal email re-appears in the public series.

---

## 12. Rollback

- **Runtime (no reflash):** none since v3.8.5 (the `reaper_inject` switch and the stock skin are removed).
- **Build:** the pre-merge tag - `git reset --hard <premerge-tag>` restores the
  known-good stack; or `git checkout <tag> -- httpd/ www/` for just the theme layer.
- **A bad flash:** ASUS Firmware Restoration + rescue mode (the `_loader.pkgtb` is
  recovery-only; never the flash target).

---

## 13. The 2026-10-27 rebase onto 3006.102.10 (`ca72a61f8bc`)

What was done, so the next drop can reuse it. The stack was replayed from a
worktree with `git rebase -i --onto ca72a61f8bc 48b0698465 gm-40585` and a hand-made
pick list: 27 commits that were patch-id-identical to upstream (OpenSSL 3.5 shim,
tzdata, tor, openvpn, miniupnpd and CA-bundle bumps, the wanduck CLOEXEC fix, ...)
were left out, 4 picks became empty on the new base, 866 commits landed, 64
conflicts were resolved by hand. A driver resolved the mechanical classes and
stopped on the rest.

Automatic classes, in this order:

- **DELETED** - the path is absent from the pre-rebase tip: our deletion stands.
- **TRIVIAL** - both sides identical once comments and whitespace are stripped:
  upstream's text.
- **VENDORED** - `openvpn/`, `dropbear/` (except `localoptions.h`): upstream's copy.
- **DELETED-BYPRODUCT** - a tracked `prebuild/*.o` copy upstream no longer has: deleted.
- **NETZERO** - our final tree equals the old base for the file: upstream's copy.
- **UNSHIPPED** - a stock page a Reaper page replaces: upstream's copy.
- **FINAL=UPSTREAM** - our final tree equals upstream for the file: upstream's copy.
- **ADDITIVE** - ours is the base plus an edit: the edit is re-applied onto
  upstream's text by normalized, unique anchors; refused when upstream changed the
  anchored lines or already carries the inserted line (a double fix).
- **Dictionaries** - rule D4 below. **tor** - ours (newer).

Rules for the hand-resolved stops:

- **D1** a double fix goes to upstream's text unless ours closes something
  upstream's does not (then both, or ours).
- **D2** mechanical differences follow upstream.
- **D3** nothing is dropped silently: every stop is logged in `MERGE-NOTES-102.10.md` (in the maintainer's tree, not in this repository).
- **D4** dictionaries: upstream's translation wins; ours where upstream still carries
  the English string; keys only we have are appended; keys upstream removed go.

After the replay, as separate commits: the model strip regenerated by set
difference (paths in the old base and the new tree but not in the pre-rebase tip,
plus upstream's new files inside directories the strip had removed whole); the
unshipped / net-zero / final=upstream sweep; the fixup commits folded with
`--autosquash`; the audit of section 7.

Now upstream's text (ours dropped under D1): the wanduck line-switch hold-off, its
nine defects and the fail-back counter reset (Merlin `7e156018afa`); the watchdog
once-per-minute latches and the removal of the USB factory-test hook; the
3006.102.10 carries (httpd `strstr` guards, the `/proc/mounts` `getline()` parser,
IPsec `lan_netmask`, LLMNR, Time Machine, libdisk, minidlna); miniupnpd
`--disable-pppconn`; the BCM6813 WAN PHY bounce; the `register_app_cnonce.cgi`
removal; the AiMesh cfg-event MAC validation; the no-shell smbpasswd enrollment;
the ookla argv builder; the ETag rework.

Kept with upstream's (D1 exceptions): `wgs_client.png` stays no-cache; the httpd
cache bust rides on upstream's ETag rework (build stamp in every ETag, no-cache for
stylesheets and our scripts, no ETag for a rendered response whose text is not the
file); our validation gates stay in front of upstream's closed `safe_do_system` /
`safe_fork_do_system` helpers; both Hardware
QoS implementations beside upstream's HW AQM (dormant: not for the BE models); the Samba enrollment failure
log on upstream's `waitpid` status.

Adopted as **v3.6.0** the same evening:

- **libnvram / libwlcsm: the 40585 pair.** It is the 42015 pair (the netlink leak fix) plus a
  caller check in `nvram_set()` that needs `check_allow_nvram_caller()` from the 40585
  `spwenc.o`. Models whose platform archive carries an older `spwenc.o` (GT-BE98, GT-BE19000,
  BQ16, BQ16 Pro) keep the 42015 pair: `ci/container_build.sh` decides from the model's own
  `spwenc.o`.
- **Fixups folded.** The four fixup commits were folded with `--autosquash`; three targets came out
  empty and were dropped (C6 `asus_openssl_crypt`, H6/M2 IPsec profile parsing, the miniupnpd
  2.3.10 carry - upstream carries all three). The tree was asserted identical before and after.
- **A full regeneration reads all history.** The hidden-character scan of the regenerated series
  found a zero-width space the dictionary merge had carried back from the old base into
  `MS.dict` for 105 commits; the blob was rewritten in each (`filter-branch --index-filter`),
  tree identical. A history rewrite changes the strip commit's hash: `build-scripts/patch_count.sh`
  pins it and falls back to its subject (`lean: re-apply the be96u-only tree removals`).
- **The series** is regenerated by the maintainer's `cut_rung.sh --rebase`: everything from
  `BASE`, the strip commit left out, numbered from `0001` (857 patches for v3.6.0), replayed onto
  a fresh `ca72a61f8bc` and asserted equal to the build commit.
- **A warm build tree after a rebase.** `reaper_stale_configure.sh` compares committer dates, which
  a rebase moves to the rebase day, so every configured package is flagged; it now skips a tracked
  `config.status` (LPRng ships configured) and removes a generated `configure` with the Makefile
  (libcap-ng's rule is keyed on it).
- **Overlays** are re-proven against the new tree with `git apply --check` rather than regenerated
  from the sibling branches, which stay on the old base until their next port: GT-BE98 Pro lost
  three top-level `rc/prebuild/*.o` hunks (40585 stages `rc/prebuild/<MODEL>/` at build time),
  RT-BE88U's `target.mak` hunk was regenerated onto upstream's new block.

## 14. One tree for every model: the four with older closed objects (2026-11-04)

GT-BE98 and GT-BE19000 (ASUS GPL 102_39274) and BQ16 and BQ16 Pro (102_39256) left the
3006.102.10 tree at v3.6.0 because the 40585 open source did not link against their closed
objects. They are back on it, each keeping the closed objects that belong to the model and
taking the ones every 3006.102.10 model shares. Nothing was applied wholesale; every piece was
checked against the older objects.

Which closed object follows which drop:

- **Model-specific objects stay with the model's drop.** A per-package object
  (`release/src/router/*/prebuil[dt]/<MODEL>/`) counts as shared when RT-BE96U, RT-BE86U,
  RT-BE88U and GT-BE98 Pro carry one identical blob for it, otherwise as model-specific. Of 154
  such objects, 117 are shared; board bring-up (`broadcom.o`, `private.o`, `ate*.o`), AiMesh
  control (`cfg_server`, `cfg_client`, `amas_apg.o` ...), the httpd hooks and Wi-Fi event
  daemons are model-specific.
- **Shared objects take this tree's bytes**, listed in `overlays/common-blobs.list` and asserted
  by `ci/container_build.sh` (phase `common-blobs`) after the platform archive is unpacked. One
  exception per drop, found by the closure test below: the BQ16s keep their own
  `libamas-utils.so` / `amas-utils-cli`, which export functions their closed AiMesh objects use
  and the newer library does not. The GT-BE98 alpha keeps 19 objects of its own (see the
  2026-11-18 note at the end of this section). GT-BE19000, BQ16 and BQ16 Pro keep their own
  `conn_diag-sql.o` (the 2026-11-25 note).
- **The Wi-Fi driver and dataplane set stays with the drop as a unit**: `hnd_extra/prebuilt/*.o`
  (including the objects that happen to be shared), `wl.o`, `dhd.o`, the radio firmware,
  `wlconf`, `eapd`, `bp3` and the bootloader objects. The shared, non-dataplane parts of
  `router-sysdep.<model>` (the Wi-Fi start-up scripts, the nvram library pair, `urlfilterd`)
  take this tree's copies.

The compatibility layer (`RTCONFIG_REAPER_LEGACY_BLOBS`, declared in `config/config.in`, set by
the four models' `target.mak` blocks, off for everyone else). The four blocks sit after the
RT-BE92U block, clear of the RT-BE96U, GT-BE98 Pro, RT-BE88U and RT-BE86U blocks: the identity
overlays of those models carry `target.mak` hunks that must still find canon's layout there.

- `rc/reaper_legacy_blobs_shim.c` and `httpd/reaper_legacy_blobs_httpd.c`: weak definitions of
  the functions the newer open source calls that only the newer model-specific objects carry
  (the Wi-Fi generation reported to AiMesh nodes, the raw-WDS test of the guest-SDN WDS fix, the
  LAN-only rule for `telnetd_enable`, an unused ASP status function, and three helpers that used
  to live in a per-tree `reaper_chanlist_shim.c`). Weak, so a later drop that brings the real
  function wins at link time.
- `rc/usb.c`: a one-argument `find_dms_dbdir_candidate()` for objects compiled against the older
  form of that function, bounded at the media-server path size.
- `httpd/web.c`: `upload_config_sync.cgi` is not served on these models (CVE-2026-19386; the older
  objects carry the unfixed handler).
- BQ16 and BQ16 Pro keep their firmware's switch-init timing (`init_switch_pre()` after
  `start_services()`), without the LAN port power-cycle this tree does at switch init (at that
  late point it would drop LAN and wired-backhaul links), and their stock Broadcom licence set
  (`targets/pakl/legacy-39256`).

How it is proven, before any hardware:

- `build-scripts/tests/test_blob_matrix.py`: every symbol a model's closed objects import that
  only some closed object provides is defined inside the model's own set (or by the shim); the
  networkmap binary opens the OUI file this tree installs; on a built tree, the staged rootfs is
  dynamically closed (every undefined dynamic symbol is exported somewhere in it). A BQ16 rootfs
  given the newer `libamas-utils.so` fails the last check with six unresolved symbols.
- The overlay and platform archive of each model are generated from its branch and proven to
  reproduce it exactly: canon + overlay + archive equals the model branch's tree.
- `verify_markers.txt`: a marker for a feature a model's stock `target.mak` leaves out takes the
  build flag it needs as a fifth field (`||RTCONFIG_CAPTIVE_PORTAL`) and is checked only where the
  build `.config` sets it; BQ16 and BQ16 Pro have no captive portal, so no lighttpd and no Coova.
- Local builds of all four linked with the switch on (2026-11-04, v3.7.1 source); RT-BE96U with
  the switch off differs from the plain build only in stamps.
- 2026-11-14: the branches were moved onto v3.7.7. The layer replayed unchanged apart from the
  two items above (block position, LAN power-cycle); no closed object changed in canon in
  between, and none of the functions added since is one the older objects lack.

Removal: when ASUS publishes a GPL for one of the four at this tree's level, re-import its closed
objects and drop `REAPER_LEGACY_BLOBS=y` from its block; the shim, the guards and its
`common-blobs` exceptions go with it.

2026-11-16: done for the GT-BE98. Its closed objects were re-imported at 102_40585 - the GT-BE98
files published in the Asuswrt-Merlin gnuton tree
(github.com/Asuswrt-Merlin/asuswrt-merlin.ng-gnuton,
release 3006.102.9_1-gnuton1), 56 files, each
checked against that tree's hash - and its `target.mak` block no longer sets the token. Its boot
loader objects and build-host tools stay at 102_39274. GT-BE19000, BQ16 and BQ16 Pro are unchanged.
Thanks to gnuton for publishing the set.

2026-11-18 (alpha line only): the GT-BE98 takes 20 router objects from ASUS GPL 102_39448 for
their `nvram_safe_get` newline guard; each has the same global interface as the 40585 copy it
replaces. 19 of them are on `overlays/common-blobs.list`, so they carry a `-GT-BE98` exception
there.

2026-11-25 (alpha line only): GT-BE19000, BQ16 and BQ16 Pro keep their own
`rc/prebuild/<MODEL>/conn_diag-sql.o` (each from the same ASUS drop as the model's `conn_diag.o`; the BQ16 Pro's
from GPL 102_39442). The two objects share the station record of the AiMesh diagnostics, and this tree's pair
has one more field in it. With this tree's `conn_diag-sql.o` beside an older `conn_diag.o`, conn_diag on an
AiMesh router restarted about every 94 seconds; the link itself showed nothing. The three lines carry
`-GT-BE19000 -BQ16 -BQ16_PRO`; the GT-BE98's 40585 objects are of this tree's generation and take the shared
copy. Rule for the list: an object goes on it only when every closed object that needs its exports is of the
same generation (`build-scripts/tests/test_common_blobs_pairs.py` pins this pair).

2026-12-01 (alpha line only): the BQ16 moved to the closed objects of its own ASUS GPL 102_39442, published
that day; the BQ16 Pro had moved to its 102_39442 on 2026-11-18. 38 files: the Wi-Fi driver set with its radio
firmware, the data-plane modules, the Wi-Fi controllers and services, and the model's rc / shared / httpd /
webapi / AiMesh configuration objects, each checked against the archive's hash; the `conn_diag` pair is the
39442 pair. With it both BQ16s have left what this section kept for their 102_39256 objects: switch init runs
at the usual point with the LAN port power-cycle, `upload_config_sync.cgi` is served (the 39442 objects carry
the fixed handler), and the image carries the licence set of the 39442 stock firmware. Both keep the
compatibility layer: five of its functions are still absent from 39442. GT-BE19000 is unchanged.

2026-12-05: the BQ16 and BQ16 Pro keep their own `rc/prebuild/<MODEL>/obd_eth.o` and their own `nvram`
program (both from ASUS GPL 102_39442). The two models are built with pre-link (`MSSID_PRELINK`); the copies
shared with the four 3006.102.10 models are builds without it. On a BQ16 they linked, and never called the
pre-link functions the model's own `obd.o`, `amas_prelink.o` and `libamas-utils.so` and the open shared code
provide: the Ethernet onboarding lock and bundle-key check in `obd_eth.o`, and the pre-link settings filter in
the `nvram` program. `libnvram.so` stays the shared copy. The two lines of `overlays/common-blobs.list` carry
`-BQ16 -BQ16_PRO`. Rule added to the list: the same bytes on every 3006.102.10 model do not make an object
shared for a model built with a feature those models lack; compare the imports of the model's own copy with
those of the shared copy (`build-scripts/tests/test_common_blobs_pairs.py` pins both objects). Images
published from this tree for the two models before v4.0.0 (test builds) carried the shared copies.


---

## Appendix A - the C hardening surface (~46 files)

These are the files that carry inline security logic and are the merge work each
drop. Grouped by area; `REAPER-FIXES.md` maps each to its fix IDs and commits.

- **httpd:** `httpd.c` (also the theme hook), `web.c`, `reaper_inject.c/.h` (theme)
- **rc:** `rc_ipsec.c`, `snmpd.c`, `usb.c`, `usb_devices.c`, `udhcpc.c`, `ntp.c`,
  `firewall.c`, `firewall_sdn.c`, `init.c`, `common.c`, `services.c`, `qos.c`,
  `rc.h`, `sysdeps/init-broadcom.c`, `multi_wan.c`*, `multi_wan_ipv6.c`* (*config-gated off)
- **shared:** `misc.c`, `nvparse.c`, `shutils.c/.h`, `shared.h`, `common_utils.c`,
  `mtlan_utils.c`, `wlif_utils.c`, `wlif_utils_ax.c`, `defaults.c`
- **daemons/libs:** `libovpn/*` (openvpn_{config,control,options,setup}.c,
  amvpn_routing.c), `libcodb/{codb_utils,cosql_utils}.c`, `libdisk/write_smb_conf.c`,
  `infosvr/common.c`, `lanauth/lanauth.c`, `rstats/rstats.c`, `urlfilterd/filter.c`,
  `wsdd2/{wsd,llmnr}.c`, `snooper/igmp.c`, `lltdc/src/qospktio.c`

## Appendix B - the reaper commit stack (shape)

75 commits on top of `a7ebfa133a`, in three bands:

1. **Model strip** (`48b0698465`) - mechanical, regenerable (section 6).
2. **Hardening rounds 1-4** (~24 commits) - the C fixes catalogued in `REAPER-FIXES.md`.
3. **Reaper UI + Hardware QoS + the mergeability refactor** (~50 commits) - theme,
   dashboard/shell, QoS feature, then the de-inline refactor (theme->httpd,
   CSS->reaper_content.css, the 4 quick code fixes, and this guide).

If you are porting the fork to a build that still inlines the theme, apply the
refactor before your first merge: move the per-page `</head>` block into
`reaper_inject.c`, add the httpd hook, strip the 165 pages
(`grep -rl 'href="/reaper/reaper_content.css"' www`, delete the reaper `<link>` +
bounce `<script>`, restore any severed symlinks), and consolidate stock-CSS
recolors into `reaper_content.css`. That is what turns a 165-file merge into a
1-hook merge.
