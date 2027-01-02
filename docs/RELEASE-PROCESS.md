# Release Process — from source rung to published firmware

> **Doc status:** current as of **v4.5.1** · 2027-01-01 <!--@stamp-->

End-to-end path for a Reaper release, and what each workflow checks along the
way. **Read "Cutting a rung" first** — every release problem we have actually
hit came from that step being done by hand and missing a piece.

> **Doing a release right now?** Use [`RELEASE-CHECKLIST.md`](RELEASE-CHECKLIST.md)
> — the tick-box running order from local rung to published firmware. This file
> is the reference that explains *why* each step is there.

## Two build paths

| | Where | Used for |
|---|---|---|
| **CI clean-room** (`public-build.yml`) | GitHub runners, container, from `patches/` only | **The release path.** Builds every model × variant from the published series, so what ships is provably what the repo describes. |
| **Local** (`build-scripts/build_be96u.sh`) | WSL Ubuntu 20.04, canon clone | Fast iteration, metal validation before a fleet run, and the decomposed image diff (CI vs local) that catches container-only defects. Not the release path. |

The buildable tree (Asuswrt-Merlin base + proprietary Broadcom/ASUS prebuilts)
is not in this repository — CI reconstructs the *source* from `patches/` and
pulls the pinned toolchain/prebuilts at build time.

### Channel: every build says whether it is a beta

Added 2026-09-10, because people downloading a beta and a stable image could
not tell the two apart once the file was on disk.

```
build_be96u.sh ship            ->  ..._Reaper_v3.1.2_BETA_nand_squashfs.pkgtb
build_be96u.sh ship stable     ->  ..._Reaper_v3.1.2_nand_squashfs.pkgtb
```

**Beta is the default.** Under the flow below, an image only becomes stable once
`Dev-Uni` is PR-merged into `Uni-Main`, so every local build and every `Dev-Uni` build
genuinely *is* a pre-release — beta is the honest default, not just the cautious
one. It is also the only arrangement in which forgetting the word cannot hurt:
forget it on a `Dev-Uni` build and the image is still labelled correctly; forget it
on a PROD cut and you get a `_BETA` name you notice at once. An opt-*in* marker
fails the other way round, silently.

The marker is stamped into `EXTENDNO`, which is what the image filename, the
dashboard version pill, the About page, the Firmware page and the
provenance record all derive from — so there is no second place to keep in step.
It is uppercase on purpose: it exists to be spotted in a directory listing by
someone who is not going to open anything, and `_BETA` is the only uppercase run
in an otherwise mixed-case name.

`_BETA` and not `-BETA`: `reaper_webs_update.sh` derives the running version
with `sed 's/_.*//'`, so an underscore-separated suffix is already stripped by
shipped machinery — the same way `_noMCP` is — while a hyphen would land inside
the number it parses. The update *manifest's* own beta channel keeps its
`-beta` spelling; that is a different field.

`REAPER_BETA=0` in the environment is the same as passing `stable`.

## Cutting a rung

A "rung" is one source release: the patches plus the four artifacts that keep
the series, the CI, and the provenance record in agreement. **All five belong in
the same commit.** Miss one and the failure shows up late and confusingly — a
build that aborts on a version assertion, siblings that fail to apply overlays,
or a release with no reproducible provenance.

| # | Artifact | Why it fails if you skip it |
|---|---|---|
| 1 | `patches/` | The build *is* the series. A missing rung silently builds the previous version. |
| 2 | `EXPECTED_VERSION` in `public-build.yml` | Asserted after the series is applied; a mismatch aborts the run by design. |
| 3 | `provenance/manifest.json` | `patch_count` is the key CI matches on; without an entry the build warns and the release is not self-verifying. |
| 4 | `overlays/*.patch` | Only if the rung touches a file a per-model overlay also patches — then sibling builds conflict. After any regeneration run `ci/check_overlays.py --repin overlays`, review each printed change and commit `overlays/identity-pins.txt` with them. |
| 5 | `.github/pii-allowlist.txt` | Path-matched, so any renumber invalidates it. |

One command does all five, plus the sibling fan-out:

```bash
../asuswrt-merlin.ng/Build_Scripts/cut_fleet.sh --version v2.3.4   # maintainer tooling, outside this repo
```

`cut_fleet.sh` is the entry point. Its preflight checks the documentation's
marked claims against the repo and aborts on a mismatch — milliseconds, and it
runs before anything is exported, so a stale doc is a five-second fix rather than
something noticed after the rung is pinned. It then runs `cut_rung.sh` (the five
artifacts above), then ports the rung onto the seven sibling branches from `be96u-only`,
then handles the
overlays — **in that order.** Regenerating an overlay before the port produces a
patch that *reverts* the rung on every sibling, and it applies cleanly, so
nothing downstream catches it. That is the 2026-08-10 regression, and the order
here is what prevents it. Run `cut_rung.sh` directly only for a canon-only
change you are deliberately not fanning out.

It refuses to run unless the canon clone is on the right branch, has no
uncommitted tracked changes, and already carries the version bump. Then it
exports the new patches (doc hunks excluded), normalizes the `From:` identity
and scrubs the build-host strings, **scans the added lines for anything a
reviewer cannot see** and stops before installing if it finds one, replays the
**whole** series onto the pinned base to capture `source_tree_from_series` and
prove the version and the tree, writes the provenance entry, checks the rung
against every overlay, moves the CI pin, and re-runs the PII rules. It never
commits and never pushes.

The hidden-character scan (`build-scripts/reaper_hiddencheck.py`) is the
project's basic supply-chain filter. Fatal: bidirectional overrides (the
"Trojan Source" class), zero-width and other format characters, control bytes,
invalid UTF-8, and letters from look-alike scripts inside identifiers in code.
Reported but not fatal: no-break and other odd spaces, `eval`/`atob`/escape-run
shapes in JavaScript, lines over 2000 characters. `.github/hidden-allowlist.txt`
downgrades vendored third-party paths; a hit in Reaper code is fixed in the
source commit, never by editing the allowlist. `cut_fleet.sh` runs the same scan
on the regenerated overlays, and `repo-hygiene.yml` repeats it over the whole
series on every push.

Two things it deliberately leaves to you: the provenance `summary` prose (it
writes a `TODO`) and the `docs/CHANGELOG.md` section (release notes are
extracted from it).

### One tree, one cut (from v4.0.0)

Every model is cut from one tree and one branch, `Dev-Uni`: one patch series, one set of
overlays, one `provenance/manifest.json`, one `EXPECTED_VERSION` pin and one
`docs/CHANGELOG.md`. The GT-BE98, GT-BE19000, BQ16 and BQ16 Pro keep the closed objects of
their own ASUS GPL release in `overlays/<MODEL>-platform.tar.gz` (`docs/GPL-MERGE.md`).
From v3.6.0 to v3.9.0 every rung was cut twice, on `Dev` (Asuswrt-Merlin 3006.102.10) and on
`Dev-102.8` (3006.102.8, those four models); both branches are archived at v3.9.0.

### Why the replay matters

Two source-tree hashes are recorded per release, and they are not the same:

- `source_tree` — the tree of the build commit on the model branch.
- `source_tree_from_series` — what `git am --keep-cr patches/[0-9]*.patch` (then unpacking
  `overlays/openssl-3.5-source.tar.gz`, as `cut_rung.sh` step 5 and CI both do) onto
  the pinned base yields. **This is what CI computes and compares**, so this is
  the one that must be right. (The vendor WLCSM blob pair in
  `overlays/wlcsm-42015-blobs.tar.gz` lives under `release/src-rt-5.04behnd.4916`,
  outside both hashed trees; CI would copy it over the platform copy of a model whose
  `spwenc.o` predates the 40585 caller check. None does on this branch: every model keeps
  the base's 40585 pair, and CI asserts the model's own tree carries both files.)

They differ only by `*.md` files of vendored packages that the series' doc-hunk exclusion
strips: five up to v4.5.0, 709 from v4.5.1 (701 of them curl's, whose update brought new
ones). A package whose build reads its `.md` files must be told not to: curl is configured
with `--disable-docs` (`tests/test_series_without_md.py`). `cut_rung.sh` asserts that nothing else differs — if
a source file shows up in that diff, the series does not reproduce the build and
the rung is not shippable.

## Publishing

```
1. CUT                cut_fleet.sh --version vX.Y.Z
                      (rung → sibling ports → overlays, in that order)

2. PROSE              provenance summary + models_note, CHANGELOG section
                      (release notes are extracted from the changelog)

3. COMMIT + HUB       commit the lean repo; push canon AND the ported
                      branches to the bare hub -- skipped, the next cut keeps
                      the unpushed local tips (with a NOTE) and the hub lags

4. PUSH               push Dev-Uni, the beta line (runs repo-hygiene ONLY);
                      a stable release goes by PR from Dev-Uni into Uni-Main
                      (runs patch-apply-check + verify-provenance)

5. BUILD              Actions → Build firmware from source → Run workflow
                      model=all, both variants, version BLANK, publish UNTICKED
                      (the overlay identity gate runs first and gates the matrix)

6. TEST               flash one image on metal before fanning out

7. PUBLISH            re-dispatch with publish ticked, or dispatch release.yml
                      with the green run's run_id to publish without rebuilding
                      → one GitHub Release per model, "Reaper vX.Y.Z — <MODEL>"

8. MANIFEST           the refresh_manifest job rewrites updates/manifest_3006.txt,
                      latest.json and the release note from the PUBLISHED assets
                      (always on main; a Dev-Uni publish writes only the model's
                      MODEL#VARIANT-beta# line + a -beta note; manifest=preview
                      shows the change and writes nothing, manifest=write-only
                      then writes it without building again)

9. SIGN               CURRENTLY SHELVED (owner, 2026-08-23): while
                      build-scripts/signing.conf says MANIFEST_SIGNING=off,
                      every flow skips signing and no box enforces it - this
                      step is a no-op. WHEN RE-ENABLED (signing.conf=on +
                      REAPER_SIG_ENFORCE=1 in reaper_webs_update.sh + rebuild):
                      pull, run build-scripts/sign_manifest.sh (private key
                      from offline media, REAPER_MANIFEST_KEY to override),
                      commit updates/manifest_3006.txt.sig, push. Enforcing
                      routers verify against the baked-in public key and
                      REFUSE an unsigned/stale-signed manifest (fail closed) -
                      a publish is then not finished until this step runs.
                      The key is deliberately NOT in the repo or CI secrets;
                      rotation = ship firmware with the new public key first.
```

Publishing is gated **twice**: the branch must be `Dev-Uni` (beta) or `Uni-Main`
(stable), matched on `github.ref`,
*and* the `publish` input must be ticked; it defaults to off. A dispatch with the box clear
builds and verifies without shipping, on either branch.

### What a push to `Dev-Uni` runs

Only `repo-hygiene`: it runs on a push to `Dev-Uni`, `Uni-Main` or `main` and on a PR
targeting one of them. `patch-apply-check` and `verify-provenance` have **no push trigger** —
they are `pull_request`-only, path-filtered on `patches/**` (plus
`provenance/manifest.json` and the OpenSSL overlay for provenance).
`public-build.yml` is `workflow_dispatch`-only and never fires by itself.

So the two series checks come from **opening a PR from `Dev-Uni` into `Uni-Main`**, not
from the push. That is the whole reason the checklist prefers the PR route for
any rung touching `patches/`: a push skips both of them
silently.

Nothing promotes `Dev-Uni` to `Uni-Main`, and nothing builds on merge. The build is
always a deliberate dispatch. A dispatch **from `Dev-Uni`** with `publish` unticked
is the safe dry run — `overlays`, `toolchain` and `build` run and nothing is
published. With `publish` ticked, a `Dev-Uni` dispatch IS the beta channel: `-beta`
tags, pre-releases, and the manifest's beta line (see Notes); the stable
update-manifest line is written only by a `Uni-Main` publish. Nothing is built from
`main`: it holds the update manifest, which the manifest job writes for both channels.

Releases are **per-model** so models can version independently (e.g. RT-BE96U at
v2.4.1 while the siblings catch up on the fan-out).

### Traps that have actually bitten

- **A manual per-model publish does not run `refresh_manifest`.** The release
  exists but routers keep seeing the old version on their update check. Run
  `build-scripts/refresh_manifest.py` yourself, or publish via the full path.
- **GitHub's re-run buttons replay the workflow file from the old commit.** To
  pick up a workflow fix you must `workflow_dispatch` from the branch that carries it and
  pass the tag as an input.
- **The on-router release note is cached** in `/tmp/release_note0.txt` and
  "Check for update" does not force a re-fetch. `rm -f` it and reload.
- **A sibling build leaves the clone on that model's branch.** Verify with
  `git branch --show-current` before any RT-BE96U build or commit; `cut_rung.sh`
  asserts this for you.

## The workflows

| Workflow | Trigger | What it does |
|---|---|---|
| `public-build.yml` | manual dispatch | Clean-room build, model × variant matrix. Applies `patches/`, asserts `EXPECTED_VERSION`, compares the series tree against `provenance/manifest.json`, runs the packaging gate, uploads artifacts, optionally hands off to `release.yml` |
| ↳ `overlays` job | first, gates the matrix | Asserts each `overlays/<MODEL>.patch` carries **identity only** — in the seven banner-referencing files every changed line must be a banner swap, the banner must be that model's, and no `.dict` may appear. Seconds, no base clone. `git apply` cannot catch a stale overlay: one that reverts shared code still applies cleanly, which is how a fixed first-boot login loop was silently reintroduced in Aug 2026 |
| `release.yml` | per-model tag `v*-*`, dispatch, or called | Parses `v<version>-<MODEL>`, verifies checksums, extracts CHANGELOG notes, creates/updates the per-model Release. Accepts a `run_id` to publish an existing green build with no rebuild |
| `repo-hygiene.yml` | push to `Dev-Uni`, `Uni-Main` or `main`, a PR targeting one of them, or dispatch | Series gapless; no disallowed `From:` identity; PII scan against `.github/pii-allowlist.txt`; hidden-character scan of patches, overlays and scripts against `.github/hidden-allowlist.txt`; no file at GitHub's 100 MB limit; staged checksums verify |
| `verify-provenance.yml` | dispatch, or PR touching `patches/`/manifest | Lints the manifest and reproduces `verifiable` entries from the pinned base |
| `patch-apply-check.yml` | manual, or PR touching `patches/` | Applies the whole series with `git am --keep-cr` — mechanical proof the corresponding source is complete |

## Fixing a release

- **Bad or missing assets:** re-run "Publish release" via dispatch with the tag
  name — it re-uploads with `--clobber` and refreshes the notes.
- **Wrong firmware published:** cut a point release (`vX.Y.Za`). Moving a tag
  works but point releases are the safer default.
- **Hygiene failure on push:** the annotation names the file. A PII hit inside
  `patches/` means fixing the source commit message and re-exporting — do not
  just add the path to the allowlist.

## Release retention

GitHub Releases is a download store, not the archive. The archive is the git
tag: the patch series, the pinned base and `provenance/manifest.json`'s build
commit for that version all live there, so the source correspondence for any
version ever published survives the deletion of its release page. Releases are
kept by this rule and nothing else:

1. **Every release the live update manifest references** —
   `updates/manifest_3006.txt` on `main`: the stable line and the advertised
   beta line. A fielded router downloads from exactly these tags; deleting one
   breaks that model's update until the next publish.
2. **The previous stable line**, as the rollback target.
3. Betas are disposable the moment the next beta or their stable ships.

`prune_releases.sh` (maintainer tooling, outside this repo) derives the keep-set from the live manifest,
prints the plan, and deletes only with `--yes`, one release at a time and
**never with `--cleanup-tag`** — tags are never deleted. It needs `gh auth login`
as the repository owner. First applied 2026-09-12: 166 releases (28 versions,
~26 GB of assets, most of them the daily rungs of August) trimmed to 18.

## Notes

- **Loaders** (`*_loader.pkgtb`, recovery-only) are not distributed; available
  on request.
- `updates/manifest_3006.txt` is what the router's update check reads (one line
  per model/variant: `MODEL#VARIANT#X.Y.Z#url#sha#size`); `releases/latest.json`
  is the machine-readable mirror. Since v3.1.0 a beta publish (`Dev-Uni`; `Dev` up to v3.9.0) adds a second line,
  `MODEL#VARIANT-beta#X.Y.Z#url#sha#size`, that only v3.1.0+ firmware reads,
  only behind the Firmware page's Beta Channel switch, and only when the beta's
  number is higher than the stable line's; the refresh retires a beta line the
  moment the stable line reaches its number. `latest.json` never records a beta.
- The base pin moves only at a deliberate rebase onto a new upstream release
  (`docs/GPL-MERGE.md`), whose cut regenerates the whole series: v3.6.0 moved the
  3006.102.10 line from `a7ebfa133a` to `ca72a61f8bc` (Asuswrt-Merlin 3006.102.10); the
  3006.102.8 line stayed on `a7ebfa133a` (3006.102.8-beta2) until it was archived at v3.9.0. Between rebases upstream
  carry-forwards are cherry-picked and the recipe stays stable.
