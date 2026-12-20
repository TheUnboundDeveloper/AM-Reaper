# Building the firmware yourself, in GitHub Actions

> **Doc status:** current as of **v4.2.0** · 2026-12-19 <!--@stamp-->

`.github/workflows/public-build.yml` builds a Reaper firmware image from source
in a clean room, from public inputs only. You can run it in your own fork — you
do not need access to this repository, a Broadcom SDK, or a local Linux box.

It is the same build the maintainer runs locally. The workflow does not
reimplement anything: it recreates the documented build environment and then
calls this repo's own build engine (`build-scripts/_reaper_build_lib.sh`), the
same file that produces the published releases, and runs the same
`reaper_verify.sh` QA gate.

---

## Run it

1. **Fork** this repository.
2. In your fork, open **Actions**. GitHub disables workflows on new forks — click
   the button to enable them.
3. Select **Build firmware from source** → **Run workflow**.
4. Choose a variant:
   - `MCP` — the standard image (includes the read-only Advisor MCP server).
   - `noMCP` — the same firmware with the MCP server compiled out.
   - `both` — builds each in its own job, in parallel.
5. Choose a model. Any one of the eight <!--@modelcount--> — `RT-BE96U` (the default), `RT-BE86U`,
   `RT-BE88U`, `GT-BE98_PRO`, `GT-BE98`, `GT-BE19000`, `BQ16`, `BQ16_PRO` <!--@models--> — or `all`, which
   fans out to every model. `all` with `both` is 16 <!--@fleetjobs--> concurrent jobs.
   *Every model builds from the same 3006.102.10 tree (ASUS GPL 102_40585). The GT-BE19000,
   ZenWiFi BQ16 and ZenWiFi BQ16 Pro keep the model-specific closed components of their own,
   older ASUS GPL (102_39274 / 102_39256): their platform archives carry them, the closed
   components every 3006.102.10 model shares come from this tree, and a compatibility layer
   (`RTCONFIG_REAPER_LEGACY_BLOBS`, set in their `target.mak` blocks) supplies what the newer
   source expects from the older components. The GT-BE98's platform archive carries its
   102_40585 components (its boot loader objects stay at 102_39274), so it builds without
   that layer. The four publish only as prereleases until field testers have run them.*
6. When the run finishes, download the artifacts from the run summary page.

It runs on free GitHub-hosted runners and uses your fork's Actions minutes.

---

## What you get

| Artifact | Contents |
|---|---|
| `firmware-<MODEL>-<variant>` | the flashable `.pkgtb` image |
| `evidence-<MODEL>-<variant>` | full build log, provenance record, SHA-256 sums, staged-filesystem digest |

One pair per model × variant built, so a single-model `both` run uploads two pairs
and an `all` + `both` run uploads eight.

The recovery `_loader.pkgtb` is deliberately not produced as an artifact; it is
not part of a normal upgrade and is not distributed.

### Which channel an image came from is in its filename

A run on `Dev-Uni` is the **beta** channel and a run on `Uni-Main` is **stable**. Since
2026-09-10 that is stamped into the image itself rather than living only in the
tag and the release title:

```
Dev-Uni   ->  RT-BE96U_3006_102.10_Reaper_v4.0.0_BETA_nand_squashfs.pkgtb
Uni-Main  ->  RT-BE96U_3006_102.10_Reaper_v4.0.0_nand_squashfs.pkgtb
```

The marker goes into `EXTENDNO`, which is the one string the filename, the
dashboard version pill, the About page and the provenance record all derive
from — so a flashed router reports the same channel its file was named for.
Users were downloading from both branches and could not tell the two apart once
the file was on disk; the tag and the release title are on the web page, not in
the download.

The workflow passes `REAPER_BETA` into the container and the **build engine**
does the stamping, the same code path a local build uses, so CI and a local
build produce identically named images by construction. `release.yml` refuses
to publish assets whose names contradict the channel its tag publishes on.

### One pipeline: `Dev-Uni` (beta) and `Uni-Main` (stable)

From v4.0.0 all eight models are built from the one 3006.102.10 tree, on two branches:

| Branch | Channel | Tags | Update manifest |
|---|---|---|---|
| `Dev-Uni` | beta: the development line, every publish is a pre-release | `vX.Y.Z-beta-<MODEL>` | the `-beta` lines |
| `Uni-Main` | stable: reached by pull request from `Dev-Uni` | `vX.Y.Z-<MODEL>` | the stable lines |

- **`main` holds the update manifest.** Every fielded router reads
  `updates/manifest_3006.txt` and `updates/notes/` from `main`, so those files
  stay there. The manifest job is their only writer: one commit per publish,
  holding the update files and nothing else. No workflow merges into `main` or
  force-pushes anything. Nothing is built from `main`.
- **Previewing the manifest.** The dispatch input *manifest* is `write`
  (default), `preview` or `write-only`. `preview` builds and publishes but
  commits nothing to `main`: the manifest the run would write, and its
  difference from `main`'s, are in the job summary and in the run artifact
  `manifest-preview`. `write-only` builds nothing and writes the manifest from
  the releases already published for the pinned version; it is the second half
  of a preview.
- **Holding a model back.** A model named in `build-scripts/model_holds.txt` is
  built and verified, but gets no tag, no release and no change to its manifest
  lines.
- **The earlier branches.** Up to v3.9.0 the project ran three lines: `Dev` and
  `main` (3006.102.10: RT-BE96U, RT-BE86U, RT-BE88U, GT-BE98 Pro), `Dev-102.8`
  and `main-102.8` (3006.102.8: GT-BE98, GT-BE19000, ZenWiFi BQ16, ZenWiFi BQ16
  Pro), and test builds of this tree on `Dev-Uni`, stamped `_ALPHA`. `Dev`,
  `Dev-102.8` and `main-102.8` are kept as they were at v3.9.0 (tags
  `archive/*`), and their releases stay published. A router running an
  `_ALPHA` image does not look for updates: install v4.0.0 or later on it by
  hand once, from the Releases page.

---

## What the run proves

**1. The source is the published source.** After applying the patch series, the
workflow computes the Git tree hash of `release/src/router` and checks it against
`provenance/manifest.json`. When the manifest has an entry for that patch count,
a mismatch **fails the build** — the tree hash is timestamp-free, so this is an
exact proof that the source being compiled is the source the published firmware
came from. When there is no recorded entry yet, the computed hash is printed as
a warning so it can be recorded.

**2. The image passes the project's QA gate.** `reaper_verify.sh` runs after the
compile and blocks on failure: ARM ELF checks on core binaries, `httpd` and
`smbd` shared-library link closure, Samba flag/binary consistency, MCP-vs-noMCP
purity, critical page presence, i18n dictionary lockstep and quote safety, FIT
model identity read out of the packed image, per-model banner SHA-256, the
rung-critical patch markers in `build-scripts/verify_markers.txt`, and the
provenance stamp behind the About page's "Patches applied" figure (which must be
numeric, current, and equal to what the tree would export).

**3. Whether it reproduces the published release.** The run compares its image
SHA-256 against the published `SHA256SUMS` carried in `releases/`. Read that
result carefully:

- A **`.pkgtb` hash mismatch is expected and is not a defect.** SquashFS embeds
  build timestamps, so two builds of identical source produce different image
  hashes.
- The meaningful comparison is the **staged-filesystem digest**, printed in the
  provenance record and backed by the `stagedfs-*` files in the evidence
  artifact. It hashes the staged rootfs — every path, mode, symlink target and
  file content — and is free of timestamps. Two builds of the same source should
  produce the same staged-fs digest. Comparing a CI digest against a local
  build's digest is the real reproducibility test.

---

## The sibling models

The published `patches/` series reproduces one branch: the RT-BE96U canon
(`be96u-only`; `be96u-102.8` on the 3006.102.8 line). The other models are separate branches, normally generated by
`port_sibling_v2.sh` (maintainer tooling, outside this repo) — which computes `git diff be96u-only <branch>`
and therefore needs a clone holding every branch at once. A clean-room checkout has
one.

Three things had to be solved before CI could build a sibling at all; all three are
now in place.

**1. Identity overlays, published in-repo.** `overlays/<MODEL>.patch` carries each
model's `target.mak` block, `version.conf`, per-model source and banner art. Each
overlay is defined as the delta between *the tree CI actually builds* (pinned base
+ the full patch series) and the real sibling branch — measured, not guessed at.

Each was then verified by **replay**: applied to a second, independently rebuilt
CI tree and compared path-by-path against the sibling branch.

| Model | Files | Size | Paths compared | Result |
|---|---|---|---|---|
| RT-BE86U | 17 | 4.17 MB | 485,480 | PASS |
| RT-BE88U | 25 | 4.43 MB | 485,468 | PASS |
| GT-BE98 | 22 | 4.23 MB | 485,658 | PASS |
| GT-BE98_PRO | 29 | 4.50 MB | 485,470 | PASS |

Zero content mismatches. Every overlay is regenerated whenever a
rung touches a per-model file (v2.7.7 touched `state.js` in every sibling, so every
overlay was regenerated) and all of them are covered by the same identity gate.

That gate is the `Overlay identity gate` job — `build-scripts/ci/check_overlays.py`,
seconds long, run before anything expensive and gating the whole build matrix. It
exists because a clean `git apply` is not a correctness check: on 2026-08-10 the
overlays had been generated from stale branch tips, applied perfectly, and silently
reverted seven files per model to v2.1.4-era content — reintroducing an
already-fixed first-boot login loop. The gate asserts the invariant instead. An
overlay is per-model *identity*, so in the banner-referencing files every changed
line must be a banner-filename swap; a shared-code line there means canon moved and
the sibling branch did not, and the fix is to port the rung and regenerate rather
than to ship the overlay. It runs even on an RT-BE96U-only build — canon uses no
overlay, but a broken one committed alongside a canon-only rung is worth catching
then rather than on the next fleet run.

Since v4.1.0 the gate also pins **identity content** (review 2026-11-30 F-2). The files an overlay may carry on
identity grounds - closed objects, bootloader files, `target.mak`'s build flags - used to pass with any content, so a
regeneration from a stale branch could swap a driver blob or drop a flag without a word. `overlays/identity-pins.txt`
now holds each such file's content per model (git's blob ids for a binary, a hash of the changed lines for text, the
file modes). A changed, new or vanished pinned file fails the job; a real change is made with
`python3 build-scripts/ci/check_overlays.py --repin overlays [MODEL ...]`, which prints every difference, and the pin
file is committed with the overlay. The pins sit in the same repository, so they make a change deliberate and
reviewable; they do not stop someone who edits both.

The banner art comes from [`reaper-mockups/`](../reaper-mockups/)
and is **not** interchangeable — `reaper_verify.sh` pins the SHA-256 of each
model's banner, and `ci/build_one.sh` fails the build if the expected banner is
missing *or* a foreign one is present. That gate exists because of the v1.8.6
fan-out, where every sibling shipped branded RT-BE96U and took four corrective
rungs to unwind. Recreating the art to make a check pass defeats the point.

**2. A port path that works from one branch.** Solved by the overlays above: they
apply to the canon tree, so no multi-branch clone is needed.

**3. GT-BE98's platform tree.** GT-BE98 needs `router-sysdep.gt-be98`, which the
pinned upstream base genuinely does not carry. It is vendored here as
`overlays/GT-BE98-platform.tar.gz` — 1,321 files, ~48 MB, SHA-256 pinned in
`overlays/GT-BE98-platform.sha256`, built from a clean worktree of the `gt-be98`
branch. The GT-BE19000, ZenWiFi BQ16 and ZenWiFi BQ16 Pro, which joined later from
their own ASUS GPL releases, carry the same kind of archive
(`overlays/<MODEL>-platform.tar.gz`, each with its `.sha256`); the other models get
their platform tree from the pinned base and need no archive.

The originally proposed source (`github.com/ExtremeFiretop/AM-Reaper/releases`)
was **not** used — it returned HTTP 404, so it could not be inspected or hashed.
Re-hosting it here and pinning by hash satisfies the rule that matters: a
distributable firmware image must never depend on a third party's release URL,
which can change or vanish, and an unverifiable blob inside a security-hardened
image defeats the whole pipeline.

**What a green build does and does not prove.** As of 2026-08-10 all five BCM4916
models then on the roster build green in the clean room; the GT-BE19000 joined the
matrix at v3.1.4, the ZenWiFi BQ16 at v3.3.2 and the BQ16 Pro at v3.3.4. That is not the same as being
shippable, and the distinction is worth keeping:

- Reproducing a tree exactly is not the same as building it — RT-BE86U proved
  that by dying inside u-boot on a prebuilt blob that exists in no git ref.
- Building it is not the same as shipping it. **No CI-built sibling image has yet
  been diffed against a published one.** Until one has, treat sibling artifacts
  as pipeline-proof, not shipping-proof.
- A verification that only asks "is everything the sibling branch has reproduced
  correctly?" never asks the reverse, and will pass over a stale branch tip. An
  earlier overlay generation did exactly that and carried v2.1.4-era content for
  seven files per model.

---

## Reading the build log — noise that is not a problem

A firmware build is loud. The log contains thousands of lines, and several of
them look alarming but are normal and appear in **every** build, including the
ones whose images ship. This section exists so you don't chase them. Counts
below are from the real RT-BE96U v2.3.1 build (105,012 lines, both variants).

**Only two things determine success:** `MAKE_EXIT=0` for the variant, and
`reaper_verify` ending in `VERIFY OK`. The workflow enforces both — the job
fails if either is missing, so a green run means they held.

### From GitHub Actions itself (before the build starts)

| Message | Why |
|---|---|
| `DeprecationWarning: The 'punycode' module is deprecated` (DEP0040) | Emitted by a dependency bundled inside a JavaScript action (checkout / cache / upload-artifact), not by this project. |
| `DeprecationWarning: url.parse() behavior is not standardized` (DEP0169) | Same origin. The mention of CVEs is generic Node wording about `url.parse()` in general — it is not a report of a vulnerability in this build. |

Neither can affect the firmware: every JS action does is check out files, restore
a cache, and upload artifacts. The compile runs inside a Docker container where
no Node is present. Note that these are **runtime deprecations, not removals** —
they persist on Node 24, so they disappear when the action's own bundle stops
calling those APIs, not when the runtime moves forward.

### From the firmware build (inside the container)

| Message | Count | Why |
|---|---|---|
| `cp: cannot stat '.../prebuilt/...'` | ~190 (152 under `hnd_extra/prebuilt`) | The vendor tree copies optional prebuilt headers behind `if [ -f ]` guards. Files like `ivi_map.h` belong to the older AX SDK trees and legitimately do not exist for `src-rt-5.04behnd.4916`. Non-fatal by construction. |
| `... (ignored)` on make lines | ~34 | Vendor recipes prefixed with `-`, so make continues. Normal for the www-install and `image_linux_fit` steps. |
| `strip: ... Permission denied` | ~16 | The build strips staged binaries, some of which are already mode `0500` read-only. They ship correctly stripped or not at all; neither breaks the image. |
| `/bin/sh: repo: command not found` | ~12 | The Android `repo` tool is not installed, deliberately — the local build environment doesn't have it either, and the build does not need it. Installing it would make CI differ from the validated local flow. |
| `LnxHtmlEnumDict` + `Segmentation fault` | 6 each | **NOT noise — this was a real defect, fixed 2026-08-09.** See below. |
| `warning: N lines add whitespace errors` / `squelched N whitespace errors` | many | From `git am` applying the patch series. Cosmetic whitespace in patch context; the applied content is byte-exact, which the source-tree hash assertion proves. |

### The one that was misclassified: `LnxHtmlEnumDict`

This table originally listed the `LnxHtmlEnumDict` segfaults as benign, on the
reasoning that dictionary **line counts** stayed lockstep and `reaper_verify`
checks exactly that. Comparing a CI image against a locally built one on
2026-08-09 proved that wrong:

```
TH.dict   local:  908,347 bytes   5,579 lines containing non-ASCII
          CI:     152,470 bytes       14 lines containing non-ASCII
```

Every line was present and the count was identical at 6142 — but the Thai,
Cyrillic, CJK and other multibyte text *inside* those lines had been deleted.
All 25 dictionaries were affected. A user flashing that image and selecting one
of those languages would have got a GUI of blank labels.

**Cause:** `www/*.dict` are UTF-8 and the build runs them through the prebuilt
`router/tools/Lnx_ToolHelp/LnxHtmlEnumDict`. A bare `ubuntu:20.04` container
sets no locale and ships no `locales` package, so it runs under POSIX/C with no
multibyte support — the tool segfaults and emits ASCII-only output. The
maintainer's WSL builds under `LANG=C.UTF-8`, which is why local images were
always correct.

**Fix:** the container installs `locales` and exports `LANG=C.UTF-8`, matching
the validated local environment, and `ci/build_one.sh` now gates on dictionary
*content* — a non-Latin dictionary with fewer than 500 non-ASCII lines fails the
build. Line-count lockstep alone cannot detect this class of damage.

**The general lesson:** "the build completed and the gate passed" is not the
same as "the output is correct." This defect was invisible to a 19/19
`reaper_verify` pass and was only caught by diffing the produced image against a
known-good one. That comparison is worth doing whenever the build environment
changes.

### What is *not* noise

If you see any of these, something is genuinely wrong and the job will fail:

- `Attempting to build as root` — the build user was not set up correctly.
- `patch does not apply` / `Patch failed at` — the patch series did not replay.
- `version mismatch after applying N patches` — the series produced a different
  version than the workflow expects.
- `source tree MISMATCH` — the patched source does not match recorded provenance.
- `[FAIL]` lines from `reaper_verify`, or `VERIFY FAILED`.
- `MAKE_EXIT` set to anything but `0`.

## Expectations and limits

- **Runtime.** A hosted runner has 4 vCPUs; the maintainer's box has 14. Expect
  hours, not the ~25–30 minutes a local build takes. Each variant is its own job
  to stay inside the 6-hour per-job ceiling, which means each pays a full compile
  rather than sharing a warm tree the way the local two-variant flow does.
- **Disk is the main risk.** The Broadcom tree plus toolchains is large and
  hosted runners are tight. The workflow reclaims space aggressively and puts the
  build tree on whichever volume has more room. If a run dies on disk, that is
  the reason.
- **No releases, unless you explicitly ask for one.** Publishing is opt-in: the
  dispatch carries a `publish` checkbox that defaults to **off**, and it takes
  effect only on `Uni-Main` (stable) or `Dev-Uni` (the development branch, which
  publishes a pre-release).
  Left alone — which is every run in a fork, on any other branch, or on one of
  those branches without ticking it — the workflow builds, verifies,
  uploads its artifacts and stops. No tag, no release, nothing user-facing.
  `release.yml` carries a second, independent guard: it refuses to overwrite an
  existing release unless `allow_republish` is set, so even a ticked box cannot
  silently replace live assets. Artifacts are unsigned outputs of a pipeline not
  yet validated against a published image; those releases remain authoritative.
- **Flashing is at your own risk.** This is third-party firmware for hardware you
  own. Read the install and rollback notes before flashing anything.

---

## Pins

| Input | Value |
|---|---|
| Upstream base | `Asuswrt-Merlin/asuswrt-merlin.ng` commit `ca72a61f8bc5ef920e29d63d53d9864262208f0c` (Asuswrt-Merlin 3006.102.10, untagged upstream) |
| Toolchains | `Asuswrt-Merlin/am-toolchains` commit `d1af80e6b6686a4edc680386c09a8361453dd5c1` (crosstools gcc-10.3) |
| Build OS | Ubuntu 20.04 container, non-root user `reaper` (uid 1001) |
| GitHub Actions | every `uses:` is pinned to a full commit SHA with a `# vN.N.N` comment (`actions/checkout`, `actions/cache`, `actions/cache/restore`, `actions/upload-artifact`); `build-scripts/tests/test_workflow_pins.py` fails the hygiene run on a tag pin, and `.github/dependabot.yml` proposes bumps as pull requests. A major tag is a moving pointer that runs new code in the build job unseen - security review 2026-10-20, F-5. |
| Reaper version built | `Reaper_v4.2.0` <!--@treever--> (patch series `0001`–`1117` <!--@patchcount-->) — the pinned `EXPECTED_VERSION` in `public-build.yml`. A blank-version dispatch builds exactly this; the pin and the series move together, so if a newer rung has been exported without bumping the pin, a blank dispatch still builds the pinned one and a mismatched override fails the assertion. |

The version is not something you choose — the patch series sets `EXTENDNO`
itself. The workflow declares the version it expects (`EXPECTED_VERSION`) and
**fails the run** if applying the series produces anything else, so a stale or
partially extracted series can never produce an image labelled as something it
is not. Adding a rung means committing its patches and bumping
`EXPECTED_VERSION` in the same commit.

The dispatch form has an optional **version** field that overrides the pinned
`EXPECTED_VERSION` for that run (blank uses the pin; `2.3.2`, `v2.3.2` and
`Reaper_v2.3.2` are all accepted). It is still an assertion — a value that does
not match what the series builds fails the run — so it cannot mislabel an
image; it only saves editing the workflow file when dispatching a rung whose
pin has not been bumped yet.

The base pin moves only at a deliberate rebase onto a new upstream release (v3.6.0
moved the 3006.102.10 line from `a7ebfa133a` to `ca72a61f8bc` and regenerated its
series; the separate 3006.102.8 line for GT-BE98, GT-BE19000, BQ16 and BQ16 Pro stayed on
`a7ebfa133a` until those four joined the 3006.102.10 tree). Between rebases upstream
carry-forwards are cherry-picked into the series, so this reproduction recipe stays
stable across releases.

> **Releasing a new Reaper version? This pipeline is part of the release.**
> A rung that lands without updating CI leaves a workflow that fails on its first
> run — see [Keeping it current](#keeping-it-current) below.

---

## Keeping it current

The workflow is pinned deliberately, which means **it does not follow a new
release on its own**. Every new Reaper version needs these updated in the same
commit as the rung, or the next run fails immediately:

| What | Where | Why |
|---|---|---|
| Patch series | `patches/` | The build *is* the series. A missing rung builds the previous version. |
| `EXPECTED_VERSION` | `.github/workflows/public-build.yml` | Asserted after the series applies; a mismatch **fails the run** by design. |
| Provenance entry | `provenance/manifest.json` | Patch count + `source_tree` hash for the new version; CI asserts the tree hash. |
| Sibling overlays | `overlays/*.patch` + `overlays/identity-pins.txt` | Regenerate if a rung touched per-model files, or the overlay will not apply; then `check_overlays.py --repin overlays`, read what it prints, commit the pins with the overlays. |
| `.github/pii-allowlist.txt` | if patches were renumbered | Entries are path-matched — a renumber invalidates them and repo-hygiene fails. |

`EXPECTED_VERSION` is an assertion, not a setting: its whole job is to refuse
to produce an image labelled as something it is not. The dispatch form's
optional version field overrides the pin for a single run but is asserted the
same way — it does not replace bumping the pin when a rung lands.

---

## Implementation record

What exists, and what it cost to get working. Kept because three of these were
non-obvious failures that would otherwise be rediscovered.

**Created**

| Component | Purpose |
|---|---|
| `.github/workflows/public-build.yml` | The workflow. `workflow_dispatch`, model × variant matrix, `fail-fast: false`, pinned toolchain cache, ARM binfmt registration, artifact + evidence upload. |
| `build-scripts/ci/build_one.sh` | One model, one variant, no ship. Model→branch/target mapping, identity assertion, dict-integrity gate, pass-1 excerpt capture. |
| `build-scripts/ci/container_build.sh` | Runs inside `ubuntu:20.04`: packages, locale, non-root `reaper` user, toolchain restore, series replay, overlay + platform archive, provenance, staged-fs digest, reproducibility comparison. |
| `build-scripts/ci/check_overlays.py` | The overlay identity gate — asserts each overlay changes identity only, so a stale branch tip cannot ride in as a well-formed patch. |
| `build-scripts/reaper_stale_configure.sh` | Detects (and clears) packages whose configure flags changed after they were last configured. |
| `overlays/` | The sibling identity overlays (RT-BE86U, RT-BE88U, GT-BE98, GT-BE98_PRO, GT-BE19000, BQ16, BQ16_PRO), the GT-BE98, GT-BE19000, BQ16 and BQ16_PRO platform archives (the pinned upstream carries none of those models' `router-sysdep`), the three u-boot rtl8372 archives, the OpenSSL 3.5 source archive (`openssl-3.5-source.tar.gz`, 53 MB, unpacked for every model after the series), and from v3.1.8 the vendor WLCSM blob pair (`wlcsm-42015-blobs.tar.gz`, 37 KB: `libnvram.so` + `libwlcsm.so` from ASUS stock 9.0.0.6.102_42015, copied over the `router-sysdep.*` copies of a model whose platform tree predates ASUS's 40585 pair — every 3006.102.8 model; the 3006.102.10 base carries the 40585 pair itself), and on the 3006.102.8 line `hndnvram-40585.sh` (v3.6.3, swapped in over the known older copy of that script) — each with its SHA-256. |

**Fixed — three environment defects, all the same shape**

Each was a tool behaving differently in the container than on the maintainer's
machine, and **failing silently rather than erroring**. That pattern is the
lesson worth keeping.

1. **libtool emitted no link command** (`2c697b0`). `with_gnu_ld="no"` left
   `archive_cmds` empty; link mode ran zero commands, returned success, and
   symlinked a `.so` it never built — surfacing four runs later as
   `cannot stat '.libs/libgmp.so.10.4.1'`. Fixed by pinning `lt_cv_path_LD` and
   `lt_cv_prog_gnu_ld`. Four other theories were refuted first; what actually
   found it was `c1ea4c8` capturing pass 1, which had been going to `/dev/null`
   even though the crypto chain builds there.
2. **Every translation was stripped** (`e41e423`). No `locales` package and no
   `LANG` meant POSIX/C, under which `LnxHtmlEnumDict` segfaults and emits
   ASCII-only dictionaries — TH.dict went from 5,579 non-ASCII lines to 14 while
   the line count stayed lockstep at 6142, so the verify gate saw nothing wrong.
   Fixed with `LANG=C.UTF-8` plus a content-based dict gate.
3. **A stale package configure** (`3736c70`). Not a CI bug — a *local* one CI
   exposed. Tarball `configure` scripts carry epoch mtimes, so
   `<pkg>/Makefile: <pkg>/configure` never re-fires on a warm tree and a flag
   change stays inert. strongswan shipped without `ipsec`/`starter`/`stroke`
   across the whole release history because of it.

**Fixed — three fleet-enablement defects, all single-model leftovers**

None could show up until the first `model: all` run, because for RT-BE96U each was
accidentally correct. The first two failed all four siblings before a single object
was compiled.

4. **`overlays/` was missing from the checkout** (`613260b`). The job uses a
   sparse checkout listing exactly what the build needs, and `/overlays/` had
   never been added to it — so every sibling reached the overlay step with no
   overlay to apply.
5. **A hardcoded `BUILD_BRANCH`** (this commit). `public-build.yml` carried
   `BUILD_BRANCH: be96u-only` from the single-model era.
   `ci/container_build.sh` derives the branch per model, but only when it
   arrives *unset*, so the stale pin won every time — and since
   `_reaper_build_lib.sh` refuses to build unless HEAD is on the model's own
   branch, all four siblings aborted with rc=8
   (`on branch 'be96u-only' but this launcher builds 'gt-be98'`). The guard was
   right; the input was wrong. `MODEL` is now the only source of truth, and an
   inherited `BUILD_BRANCH` that disagrees is refused rather than obeyed.

6. **A build input that exists on no branch** (this commit). `RTL_OBJS.o`, the
   Realtek RTL8372 switch blob, ships in the ASUS bootloader drop and is
   **untracked in every git ref** — it had only ever existed on the maintainer's
   disk. The first time a sibling actually compiled, RT-BE86U died inside u-boot
   on `cp: cannot stat '.../rtl8372/RTL_OBJS.o'`. RT-BE96U never noticed because
   it does not enable rtl8372. Shipped now as two hash-pinned archives (GT-BE98's
   blob differs from everyone else's, as with its platform tree), staged only for
   models whose — possibly overlay-patched — u-boot Makefile actually enables
   rtl8372, and asserted present before the build starts rather than 40 minutes
   in. Affects RT-BE86U, GT-BE98, GT-BE98_PRO and GT-BE19000; RT-BE88U does not
   enable it. GT-BE98 and GT-BE19000 each carry their own archive because their
   blobs differ from the default and from each other.

**Modified**

- `build-scripts/_reaper_build_lib.sh` — `REAPER_PASS1_LOG` capture,
  `_rb_crypto_postmortem`, always-reporting cold-tree guard, stale-configure
  guard. Local behaviour is unchanged when the new env vars are unset.
- `patches/` — repaired from 371 to 374; three commits had never been extracted,
  so the series had been un-appliable since v1.8.6a.
- `provenance/manifest.json` — patch counts reconciled, `source_tree_from_series`
  added, v2.3.1 entry.
- `README.md`, this document.

**What it caught.** The pipeline's first green build produced an image that
differed from the local one — which is how the dictionary damage and the stale
strongswan configure were both found. Neither was visible to a passing 19/19
`reaper_verify`. That is the argument for the clean room: not that CI builds
better images, but that a second independent build makes divergence visible.
