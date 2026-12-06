# Release Checklist — local rung → published firmware

> **Doc status:** current as of **v3.7.1** · 2026-11-04 <!--@stamp-->

Work top to bottom. Every box is something that has broken a release at least
once when skipped.

`RELEASE-PROCESS.md` explains *why* each step exists; this file is the running
order. Replace `vX.Y.Z` throughout with the version you are cutting.

**The split to keep in your head:** everything in phases 1–6 needs the firmware
source, so it can only happen locally. Everything from phase 8 needs only the
published inputs (`patches/` + `overlays/`), which is why CI can do it. The
sibling port sits firmly in the first group — it needs canon *and* its line's
sibling branches at once, and neither is on GitHub. From v4.0.0 there is one line
(branch `Dev-Uni`, all eight models); it runs this list once per version.

---

## Phase 1 — Preconditions

- [ ] Canon is on its line's branch with **no uncommitted tracked changes** —
      `be96u-only` in `/home/reaper/asuswrt-be96u`, `be96u-102.8` in the worktree
      `/home/reaper/wt-102.8`:
      `git -C <canon> status --short --untracked-files=no`
- [ ] The rung is **already committed on canon**, including the `version.conf`
      bump — `EXTENDNO=Reaper_vX.Y.Z`. `cut_fleet.sh` refuses to run otherwise.
- [ ] The previous rung's sibling commits are **in the hub** (phase 6 of last
      time). If they are not, phase 2 keeps the local tip and prints a NOTE; it
      aborts only if local and hub have diverged.
- [ ] **Documentation claims agree with the repo** —
      `build-scripts/reaper_docs.py --check` (or let `cut_fleet.sh` preflight run
      it). A stale claim aborts the cut before anything is exported; `--fix`
      rewrites the mechanical ones. See [`COMMANDS.md`](COMMANDS.md#keeping-the-docs-honest).
- [ ] `.github/workflows/public-build.yml` is **writable** — a stray Windows
      read-only attribute makes the `EXPECTED_VERSION` pin fail silently.
      `cut_fleet.sh` checks this in preflight.
- [ ] **Nothing else under `.github/workflows/` is about to change.** Land any
      workflow edit — including a *deletion* — **before** the cut or **after** the
      publish, never between. The Actions token can neither create nor update a
      file in that directory, and the `tag` job pushes a tag at the SHA the run was
      *dispatched from*: if main has since gained or lost a workflow file, that
      tag's tree disagrees with main and the push is refused with
      `refusing to allow a GitHub App to create or update workflow …`. Cost is
      the whole publish leg. There is no `permissions:` key that grants this —
      only a human credential can push a workflow change. (Bit v2.4.5:
      `public-build-instrumented.yml` was deleted between the cut and the build.)

---

## Phase 2 — Cut the rung and port the fleet (local, one command)

```bash
wsl -d Ubuntu-20.04 -u reaper -- \
  bash /mnt/c/Users/<user>/AppData/Roaming/VSC/ASUS/asuswrt-merlin.ng/Build_Scripts/cut_fleet.sh \
  --version vX.Y.Z
```

This runs, in the only safe order: `cut_rung.sh` → port the line's siblings
(RT-BE86U, RT-BE88U and GT-BE98 Pro from `be96u-only`; GT-BE98, GT-BE19000, BQ16 and
BQ16 Pro from `be96u-102.8`) → **then** the overlays. Order is not negotiable — regenerating overlays before
the port writes an overlay that *reverts* the rung on every sibling, and it
applies cleanly, so nothing downstream would catch it.

- [ ] Patch count went up by the number of commits in the rung, and the series
      is **gapless**
- [ ] The full-series **replay passed** — `EXTENDNO` matches and the only diff
      vs canon HEAD is `*.md`
- [ ] Every port reports **`post-commit parity: 0 unsynced shared files`**
- [ ] Dicts committed per model and **lockstep** (one line count across all 25)
- [ ] The **overlay identity gate passes** at the end

If the gate fails, it names the file and the offending line. It almost always
means canon moved and a sibling branch did not — re-run the port, do not hand-edit
the overlay.

---

## Phase 3 — Write the prose (local, not automatable)

- [ ] `provenance/manifest.json` → this release's **`summary`** (what changed and
      why, in prose) and **`models_note`** (fleet/port status)
- [ ] `docs/CHANGELOG.md` → a `## vX.Y.Z — <headline>` section

> **Release notes are extracted from the changelog.** A missing section ships a
> release with no notes, and the router's "what's new" box falls back to a bare
> link. Bullets must be `- **Headline.** body` — that shape is what the on-router
> note builder parses.

- [ ] If you edit `manifest.json` with a script, write it in **binary mode with
      LF**. Windows text mode flips the whole file to CRLF and turns a 7-line
      edit into a 961-line diff.

---

## Phase 4 — Review

- [ ] `git diff` and `git status` in the lean repo — expect: new `patches/`,
      `provenance/manifest.json`, `docs/CHANGELOG.md`, and `public-build.yml`
      only if the version pin moved
- [ ] Overlays: **unchanged is the normal, correct outcome.** After a port,
      `diff(canon, sibling)` is back to pure identity. `cut_fleet.sh` skips a
      rewrite when only `index` blob-hash lines differ — CI applies overlays
      without `--3way`, so those hashes are never read, and rewriting would add
      megabytes of blobs for no behavioural change.

---

## Phase 5 — Commit the lean repo

- [ ] Commit. Keep the five coupled artifacts **in one commit**: `patches/`,
      `EXPECTED_VERSION`, `provenance/manifest.json`, `overlays/*` (if they
      genuinely changed), `.github/pii-allowlist.txt` (paths are position-matched,
      so any renumber invalidates it).

---

## Phase 6 — Push the hub (local, easy to forget)

```bash
git -C /home/reaper/asuswrt-be96u push hub \
  be96u-only be96u-102.8 rt-be86u rt-be88u gt-be98 gt-be98-pro gt-be19000 bq16 bq16-pro
```

- [ ] Both canon branches **and every ported branch** are in the bare hub

> Do not skip it. `cut_fleet.sh` moves each local sibling ref onto `hub/<branch>`
> when the local is behind. If this rung's sibling commits never reach the hub,
> next time the local is *ahead*: the script keeps the local tip and prints a
> NOTE, so nothing is lost, but the hub is no longer the source of truth. If the
> two have *diverged* (neither contains the other) it stops with "resolve by
> hand".

---

## Phase 7 — Push the lean repo

- [ ] **Push `Dev-Uni`** (the beta line) — runs **only `repo-hygiene`**. The two
      series checks, `patch-apply-check` and `verify-provenance`, are pull-request gated
      on `patches/**` and `provenance/manifest.json`: dispatch them by hand for a
      rung touching `patches/`.
- [ ] **For a stable release: a PR from `Dev-Uni` into `Uni-Main`** — this is where
      both series checks run by themselves. Nothing is pushed to `main`; it holds the
      update manifest, which the manifest job writes.

- [ ] The push is green

---

## Phase 8 — Build (remote)

**Actions → Build firmware from source → Run workflow**

- [ ] `model` = the model, or `all` for the fleet (`all` × `both` = 16 <!--@fleetjobs--> jobs,
      ~1.5 h each — all eight models build from this branch)
- [ ] `variant` = `both`
- [ ] `version` = **blank** — blank uses the pin. Fill it only to override
      deliberately; the pin is where the version lives.
- [ ] `publish` = **unchecked** for this first run

Publishing needs **two** gates: the branch must be `Dev-Uni` **or** `Uni-Main`,
**and** `publish` must be ticked. So a dispatch with the box clear builds and verifies
without shipping anything.

**The branch also chooses the channel, and the channel is in the filename.**
`Dev-Uni` builds are stamped `_BETA` (`..._Reaper_v4.0.0_BETA_nand_squashfs.pkgtb`)
and published as a pre-release; `Uni-Main` builds carry no marker. Nothing to tick —
it follows the branch. `release.yml` refuses to publish an image whose name
disagrees with its tag's channel, so a mislabelled asset cannot reach users.

Watch for:

- [ ] **Overlay identity gate** passes (seconds, before the matrix — it gates the
      build, so a bad overlay costs seconds instead of a full matrix × 1.5 h)
- [ ] `EXPECTED_VERSION` assertion passes after the series applies
- [ ] Series tree matches `provenance/manifest.json`
- [ ] Packaging/verify gate passes for every model × variant — including the
      provenance-stamp check, which fails a build whose About-page patch count is
      empty, non-numeric, stale, or disagrees with what the tree would export
      (`build-scripts/patch_count.sh` is the single source of truth for that number).
      From v3.1.0 the line reads one higher than `patches/` holds and says so
      inline — the OpenSSL 3.5 source drop is a commit that ships as an
      `overlays/` archive and emits no `.patch`

---

## Phase 9 — Metal (nothing above proves a router boots)

- [ ] Flash **one** image on the primary model before fanning out
- [ ] Boot, sign in, dashboard renders
- [ ] Factory-reset path if the rung touched first-boot, QIS, or nvram defaults
- [ ] Anything the rung specifically changed

---

## Phase 10 — Publish

- [ ] Re-dispatch `public-build.yml` from `Dev-Uni` (beta) or `Uni-Main` (stable) with **`publish` ticked**.
      To see the update manifest before it is written, choose `manifest` = `preview`, read the
      difference in the run summary, then dispatch again with `manifest` = `write-only`

  *or*, to ship a build you already have green without rebuilding:

- [ ] Dispatch `release.yml` with **Use workflow from = the release's branch**, the tag as an
      input, and the green build's **`run_id`** (artifacts are kept 30 days)

> **Trap:** a manual `release.yml` dispatch does **not** trigger
> `refresh_manifest`. The Release exists, but routers keep seeing the old version
> on their update check until you dispatch `public-build.yml` with `publish` ticked and
> `manifest` = `write-only`, or run `build-scripts/refresh_manifest.py`. This
> shipped v2.3.2 while the manifest still advertised v2.3.1.

> **Trap:** GitHub's *re-run* buttons replay the workflow file from the run's
> original commit, so a workflow fix will not apply. Use a fresh
> `workflow_dispatch` from the branch that carries the fix.

---

## Phase 11 — Verify the published result

- [ ] One Release per model, assets attached, checksums present
- [ ] `updates/manifest_3006.txt` advertises the new version
- [ ] A release asset actually downloads (that is the router's update path)
- [ ] Router → Firmware Upgrade → Check sees it
      (the on-router note is cached in `/tmp/release_note0.txt` and Check does
      not force a re-fetch — `rm -f` it and reload)

---

## If it goes wrong

| Symptom | Cause / fix |
|---|---|
| Overlay gate fails naming a `www` file | Canon moved, sibling did not. Re-run the port, then re-run `cut_fleet.sh`. Never hand-edit the overlay. |
| Phase 2 prints "AHEAD of hub … keeping the local tip" | Phase 6 was skipped last time. Harmless, but push the branches to the hub. |
| Phase 2 aborts "have DIVERGED" | Local and hub each hold commits the other lacks — reconcile that branch by hand. |
| Build aborts on the version assertion | The pin and the series disagree. The series sets `EXTENDNO`; fix the pin, not the series. |
| `repo-hygiene` PII hit inside `patches/` | Fix the **source commit message** and re-export. Do not add the path to the allowlist. |
| `tag` job fails: *refusing to allow a GitHub App to create or update workflow …* | A `.github/workflows/**` file changed on main after the run was dispatched, so the tag's tree disagrees with main in that directory. The Actions token can never push a workflow change. **Do not re-run** — the SHA is baked in. Either create the tag yourself (`git tag -a vX.Y.Z-<MODEL> <main-sha> -m …; git push origin <tag>`, one per model) and then dispatch `release.yml` with the green run's `run_id` to publish without rebuilding, or re-dispatch `public-build.yml` from current main and pay for the rebuild. Prevent it with the phase-1 precondition. |
| Wrong firmware published | Cut a point release (`vX.Y.Za`). Moving a tag works but point releases are safer. |
| Assets missing from a Release | Re-dispatch `release.yml` with the tag — it re-uploads with `--clobber`. |

---

## What is deliberately *not* automated

- **The port** — needs canon and the sibling branches simultaneously; neither is
  on GitHub, so CI can never do it.
- **The prose** — summary, `models_note`, changelog.
- **Metal validation.**
- **The decompose-and-diff cross-check** (CI image vs local image). It is the
  only check that has ever caught container-only divergence; a passing
  `reaper_verify` missed both the dictionary damage and the strongswan defect.
