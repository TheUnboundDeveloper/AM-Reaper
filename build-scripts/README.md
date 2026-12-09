# Reaper firmware build scripts

> **Doc status:** current as of **v3.6.5** · 2026-11-02 <!--@stamp-->

The reusable toolkit that builds the Reaper images correctly across all eight
models (all BCM4916). Canonical build clone lives at `/home/reaper/asuswrt-be96u`
(WSL Ubuntu-20.04, user `reaper`; branch `be96u-only`, the 3006.102.10 line); the 3006.102.8
line's canon is the worktree `/home/reaper/wt-102.8` (branch `be96u-102.8`). These scripts live at
`/home/reaper/reaper_build/` on the build box — this folder is the tracked copy.

## Models / branches

| Model         | git branch     | make target | BUILD_NAME    | bands            |
|---------------|----------------|-------------|---------------|------------------|
| RT-BE96U      | `be96u-only`   | `rt-be96u`  | RT-BE96U      | tri  (2.4/5/6)   |
| RT-BE86U      | `rt-be86u`     | `rt-be86u`  | RT-BE86U      | dual (2.4/5)     |
| RT-BE88U      | `rt-be88u`     | `rt-be88u`  | RT-BE88U      | dual (2.4/5)     |
| GT-BE98       | `gt-be98`      | `gt-be98`   | GT-BE98       | quad (2.4/5/5/6) |
| GT-BE98 Pro   | `gt-be98-pro`  | `gt-be98_pro` | GT-BE98_PRO | quad (2.4/5/5/6) |
| GT-BE19000    | `gt-be19000`   | `gt-be19000` | GT-BE19000   | tri  (2.4/5/6)   |
| ZenWiFi BQ16  | `bq16`         | `bq16`       | BQ16         | quad (2.4/5/5/6) |
| ZenWiFi BQ16 Pro | `bq16-pro`  | `bq16_pro`   | BQ16_PRO     | quad (2.4/5/6/6) |   <!--@models-->

RT-BE86U, RT-BE88U and GT-BE98 Pro are on the 3006.102.10 line with the RT-BE96U; GT-BE98,
GT-BE19000, BQ16 and BQ16 Pro are on the 3006.102.8 line. BE96U is canonical on each line.
Siblings = their line's BE96U shared tree (full diff, **not** a
whitelist) + a small per-model identity overlay (banner, `target.mak` block,
`version.conf`, model-only www/blobs). All eight models share PROFILE
`96813GW`. The **GT-BE19000**, the **BQ16** and the **BQ16 Pro** build in git worktrees (`REAPER_TREE`/`REAPER_TDIR`)
and publish as prereleases. Every image is built in both **MCP** and **noMCP** variants; NAND-only.

## Files

| Script                  | Role                                                                 |
|-------------------------|----------------------------------------------------------------------|
| `_reaper_env.sh`        | Resolves the Windows-side paths generically (`WINUSER` / `WIN_ASUS_ROOT`) so ship/mockup paths aren't pinned to one developer's username. Sourced by every launcher + the port script. |
| `_reaper_build_lib.sh`  | Build engine. `reaper_build()` runs both variants (flips `RTCONFIG_REAPER_MCP` off + `_noMCP` EXTENDNO for the 2nd, restores after), passes `FORCE=1` on both make passes, and runs `reaper_verify.sh` after each variant — **blocks ship on gate FAIL**. Also stamps the **channel** into EXTENDNO: `_BETA` unless the caller says `stable`, so a pre-release is named for what it is. Beta is the default deliberately — an image only becomes stable when `Dev-Uni` is merged into `Uni-Main`, so forgetting the word can only ever label something too cautiously. `ship` never overwrites a ladder entry: identical content is left alone, different content is staged under the next free `_rN`. Sourced by every `build_<model>.sh`. |
| `build_<model>.sh`      | Thin per-model launcher: sets BRANCH/TARGET/PREFIX/VARIANTS/SHIP_DIR then `source _reaper_build_lib.sh; reaper_build "$@"`. `VARIANTS` and `STORAGE` honour an environment override (`VARIANTS=MCP build_be96u.sh ship`), so a one-variant build needs no edit to a shared file. Args are order-free: `ship`, `stable`, `beta`. |
| `port_sibling_v2.sh` *(maintainer tooling, outside this repo)* | Guarded overlay port: syncs the full shared diff from `be96u-only`, protects the per-model identity overlay, and aborts on wrong branch / base / banner-sha / BUILD_NAME / band mismatch. `port_sibling_v2.sh <MODEL> [--commit] [--version V]` (default dry-run). **Note (2026-08-05):** the port and the verify gate now share one `_port_protect.sh` classifier; the port syncs everything under `sysdep/FUNCTION/` (the shared, flag-keyed VPN/MSWAN/SDN pages that used to be skipped) and **aborts if any shared file still differs from canon after the commit**, and `reaper_verify` fails the build on a shared-parity miss. The only remaining manual step is the **dict supplement** (dicts stay per-model-protected): after a version port, `git checkout be96u-only -- www/*.dict` and re-check lockstep. |
| `ci/build_one.sh`       | CI launcher: ONE model, ONE variant, no ship. Same shape the engine documents (set BRANCH/TARGET/PREFIX/VARIANTS/STORAGE, call `reaper_build`), because the interactive launchers carry a Windows `SHIP_DIR`. Handles **all eight models** (a sibling is the canon tree plus `overlays/<MODEL>.patch`, applied by `container_build.sh` before this runs). It inherits `REAPER_BETA` from `container_build.sh`, which sets it **explicitly to 0 or 1** — never unset, or a clean-room build on main would inherit the engine's beta default and publish a release under a pre-release name. |
| `ci/container_build.sh` | Runs inside the Ubuntu 20.04 container on a GitHub runner: recreates the documented environment (`/home/reaper/asuswrt-be96u`, `/home/reaper/reaper_build`, `/opt/toolchains`, uid-1001 `reaper`, `sh`→bash, python2), fetches the pinned base, applies the series with `git am --keep-cr`, asserts the `release/src/router` tree hash against `provenance/manifest.json`, then calls `ci/build_one.sh`. Driven by `.github/workflows/public-build.yml`; user-facing docs in `docs/CI-PUBLIC-BUILD.md`. |
| `verify_markers.txt`    | Marker manifest read by `reaper_verify.sh` — one line per field-critical fix, proving it is physically inside every staged image. Previously build-box-only, which silently downgraded the CI gate from 19 checks to 18. |
| `reaper_verify.sh`      | Post-build QA gate (it prints its own pass/warn/fail tally: 37 results on an RT-BE96U MCP image as of 2026-10-20, some checks reporting one line per binary; the patch-marker check alone held 502 rules — the newest check, `no-private-keys`, runs `check_no_private_keys.py` over the whole staged rootfs and fails if any file holds PEM or PuTTY private-key material, because a key baked into the image is shared by every unit of the model; the three before it: `banner-refs` reads every banner filename the staged pages reference and fails if any is not staged; `dongle-fw` fails if a model's expected dongle chips have no `rtecdc.bin` in the image, because the build skips a missing `sysdeps/<MODEL>/` silently; `dongle-model` fails if any staged `rtecdc.bin` does not embed the name of the model being built — Broadcom stamps it into every blob, so a sibling's or the other SKU's firmware is caught as identity, not just presence) on the staged fs + packaged image (per-model banner sha + no foreign/stale banner, SAMBA4 + no libiconv, httpd NEEDED closure, FIT model-id via `dumpimage`, MCP/noMCP purity, ARM ELF, www presence/markers, i18n dict lockstep, **shared-code parity vs the RT-BE96U canon**, and **rung-critical patch markers in the staged image** — the last two added 2026-08-05 to make a missed cross-model patch un-shippable). |
| `reaper_dongle_id.sh`   | **Radio-firmware identity, one table, three call sites.** `reaper_dongle_id.sh <MODEL> <rtecdc.bin>...` checks that every Broadcom dongle blob names the model it is being installed into (the name is stamped into each blob; GT-BE98 Pro's read `GT-BE98 PRO`). Called BEFORE the build by `_reaper_build_lib.sh` (local) and `ci/container_build.sh` (clean room) on `sysdeps/<MODEL>/`, so a wrong tree never gets a make, and AFTER it by `reaper_verify` 8d on every blob staged in the image. Added 2026-09-12 after the GT-BE19000AI tree's blob was staged for the non-AI board and passed every gate then in place: the wrong radio firmware does not degrade a radio, it locks the router out (ASUS recovery tool or manual reflash). |
| `_port_protect.sh`      | **Single source of truth** for the shared-vs-per-model classification, sourced by BOTH `port_sibling_v2.sh` (what to sync) and `reaper_verify.sh` (what must never lag) so they can never disagree. `PP_SYNC_ANYWAY_RE` force-syncs `www/sysdep/FUNCTION/` (flag-keyed shared VPN/MSWAN/SDN/theme code); protects per-model art/blobs/dicts/version/target.mak and the model-unique **`*_REAPER_Header.{png,mp4}`** (banner + animated login/logout/set-password header, each copied per-model from `reaper-mockups` and re-pointed in the `PP_BANNER_REFS` pages); provides `pp_parity_check`. Added after the 2026-08-05 MSWAN `/sysdep/` gap shipped siblings without the PPPoE-1500 fix. **Watch-item:** `pp_parity_check` skips protected (cls 0) files — it catches "should've synced but didn't", not a shared file *wrongly* protected. Today the only shared zone under a protected path is `www/sysdep/FUNCTION/` (force-synced); if shared code is ever added under `sysdep/` *outside* `FUNCTION/`, or under the non-www `router/sysdep/`, add a matching `PP_SYNC_ANYWAY_RE` clause or it will silently not reach the siblings. |
| `reaper_hiddencheck.py` | **Hidden-character scan** of new code: parses `.patch` files and checks only their ADDED lines (a plain file or directory is scanned whole). Fatal: bidirectional overrides, zero-width/format characters, control bytes, invalid UTF-8, look-alike letters inside identifiers in code files. Warnings: odd spaces, `eval`/`atob`/escape-run shapes in JS, lines over 2000 chars. Allowlist `.github/hidden-allowlist.txt` (vendored paths downgrade; `!` hard-allows generated autotools files). Runs in `cut_rung.sh` step 3b before the patches are installed, in `cut_fleet.sh` on the regenerated overlays, and in `repo-hygiene.yml` over the whole series. Stdlib only, Python 3.8+. |
| `reaper_piicheck.py`    | **Personal-data scan** of everything the repo publishes (see "Personal data never enters this repo" below). Generic detectors on whole files and on the ADDED lines of Reaper-owned files in a patch; rule `pemkey` on the ADDED lines of every patch, vendored or not (a PEM private-key header; upstream test fixtures are the usual source and do not belong in the series); a private deny-list (`--denylist FILE` / `PII_DENYLIST`, never committed) on every line, matches reported without the value. Allowlist `.github/pii-allowlist.txt`. Runs in `repo-hygiene.yml` (deny-list required on pushes and same-repo PRs); host test `tests/test_piicheck.py`. Stdlib only, Python 3.8+. |
| `reaper_prune_images.sh` | **Keeps the build box's disk healthy** (local builds only; a no-op on CI or wherever `WIN_ASUS_ROOT` is absent). Called by `_reaper_build_lib.sh` after `BUILD OK`; it can never fail a build. Every local build leaves a versioned `<MODEL>_*_Reaper_v*.pkgtb` pair in `targets/<platform>/` and nothing removed them (882 images, 65 GB by 2026-11-25). Images older than `REAPER_KEEP_DAYS` (14) in every worktree move to `$WIN_ASUS_ROOT/old-local-builds/<tree>/` (copy, byte-compare, then delete; the newest `REAPER_KEEP_NEWEST` (4) per tree always stay; a same-name archive entry is never overwritten). It then reports the free space of the Windows drive holding the WSL disk file, found from the WSL registry entry (`df /` inside WSL shows the virtual disk's ceiling, not the drive), and warns under `REAPER_HOST_MIN_GB` (60) with the fstrim + compact steps. `--dry` lists only. Host test `tests/test_prune_images.py`. |
| `check_no_private_keys.py` | **Image key gate** behind `reaper_verify` check 29: walks a staged rootfs and fails on any regular file holding private-key material (PEM header + body + END, or a PuTTY key file); a binary that only quotes the header text passes. `key-allowlist.txt` names the public self-test vectors some libraries compile in (GnuTLS's six, which Samba 4 brings along), by exact block sha256 and path glob - a different block in that file, or that block elsewhere, still fails. Paths and header types only, never contents. Host test `tests/test_no_private_keys.py`. Stdlib only, Python 3.8+. |

## Maintainer-only tooling (not in this repo)

Moved out on 2026-09-19 because nothing public runs them: they drive the maintainer's private
vendor tree, the Windows-side ladder or GitHub housekeeping. They live beside this checkout on
the build box in `asuswrt-merlin.ng/Build_Scripts/` and locate this repo as the sibling
`ASUS-Merlin-Reaper` (override: `REAPER_LEAN`); the public gates they call stay here.

| Script | Role |
|---|---|
| `cut_rung.sh`, `cut_fleet.sh` | Cut a rung / the fleet: export the patch series, provenance, overlays, PII and hidden-character scans. |
| `gen_provenance.py`, `ci/check_commit_shape.py` | Helpers only `cut_rung.sh` calls. |
| `port_sibling_v2.sh` | Guarded sibling port (needs a clone with every model branch). |
| `sync_local_engine.sh` | Copies this folder's engine to `/home/reaper/reaper_build`; `--check` reports drift. |
| `stage_release.ps1`, `prune_releases.sh` (+ its test) | The in-tree release staging flow and GitHub release retention. |
| `repo-size-report.ps1` | Repo-size accounting against GitHub's limits. |
| `build_be92u.sh` | Launcher for the retired RT-BE92U, kept for its libtool pins. |
| `build-lab/` | The A/B build-determinism harness and its results; `docs/nondeterministic.txt` is its public output. |

## Invocation rules (do not skip)

- **Run via the PowerShell tool, `wsl -u reaper bash /mnt/c/.../script.sh`.**
  Git-Bash mangles `/mnt/c/...` paths (silent `No such file`); nested
  `wsl bash -c "...$VAR..."` strips shell variables — always use a script file.
- **Always `-u reaper`.** Building as root trips `prebuild_checks` (`Attempting
  to build as root`) and leaves root-owned logs/artifacts.
- **Author scripts with LF line endings**, never PowerShell `Set-Content`
  (CRLF → `$'\r': command not found` → spurious exit 127).
- **Long builds go in the background task runner** (not `setsid`/`nohup` — WSL
  reaps detached children when `wsl.exe` returns).

## Per-model build procedure (siblings)

The launcher only compiles; the surrounding **prep → port → purge → ship** steps
carry the traps. Full sequence for a sibling `<MODEL>` at version `<VER>`:

1. **Prep** (from whatever branch you're on):
   - Revert build-artifact churn, then remove untracked files the target branch
     tracks (checkout blockers: `rc/init.prep`, `rmcpd`/`rtrafd`/`rchqd` objects…).
   - `git checkout <branch>`.
   - **TRAP #3b — platform-blob revert** (mandatory after any sibling build):
     `git checkout -- release/src-rt-5.04behnd.4916/{bcmdrivers,bootloaders,kernel,rdp} release/src/router/rc/prebuild`.
     A sibling build overwrites tracked per-model prebuilt blobs in the working
     tree; `git checkout <branch>` carries them over (identical across commits)
     → the next model links the wrong `dt_parsing.o` → `undefined reference to
     rtl8372_init_asus` / ld SIGSEGV. Reverting the platform dirs is safe (the
     autotools-mtime trap is about `release/src/router` package dirs, which must
     **not** be blanket-reverted).
   - Preflight: banner present + `REAPER1.png` gone; version.conf; for BE88U
     confirm the `EXTRA_KERNEL_CONFIGS` **full quoted form** with
     `BCM_MAX_MTU_SIZE=10240` (half-written form hangs `syncconfig` on a value
     prompt — kills non-interactive builds).

2. **Port**: `port_sibling_v2.sh <MODEL> --commit --version <VER>` (maintainer tooling, outside this repo — see the section below).
   Syncs shared code (carries every fan-out fix), flips the `target.mak` SAMBA4
   selector for the model, bumps version.conf, enforces the banner overlay. All
   guards must print `[ok]`.

3. **SAMBA36X→SAMBA4 contamination purge** — required before a converted
   sibling's *first* Samba4 build (cost 4 failed builds on BE86U):
   - `rm` staged GNU iconv: `release/src/router/arm-glibc/stage/usr/{include/iconv.h,include/libcharset.h,lib/libiconv.so*,lib/libcharset.*}`.
   - `find release/src/router/wget -name '*.o' -delete` + `rm wget/{Makefile,config.status,config.cache,src/config.h}`.
   - Stale `wget/src/url.o` compiled against GNU `iconv.h` (`#define iconv_open
     libiconv_open`) makes wget link `undefined reference to libiconv_open` even
     though fresh configure correctly picks "iconv in libc". **Do NOT delete
     `libiconv-1.14/`** (886 tracked files, present on be96u too — its source
     header is not in wget's `-I` path; the *staged* copy is the culprit).
   - **`make clean` is UNUSABLE on this tree** — it deletes tracked prebuilts and
     distcleans tracked generated `configure` scripts (regen needs autoconf 2.71
     > installed). Stay incremental + surgical; recover damage via
     `git checkout -- release/`.

4. **Build**: `build_<model>.sh` (both variants; `FORCE=1` + verify gate baked
   in). Success = **`MAKE_EXIT=0` on BOTH variants** + `Done! Image 96813GW` +
   both `reaper_verify` **PASS** on every check (28 checks as of v3.1.5). The bg wrapper can exit 0 even on
   failure — grep the log for `MAKE_EXIT` first, always.

5. **Ship** (never overwrite a prior rung): copy the 4 `.pkgtb` (squashfs +
   loader × MCP/noMCP) from
   `release/src-rt-5.04behnd.4916/targets/96813GW/` to the Windows ship folder
   `$WIN_ASUS_ROOT/asuswrt-merlin.ng/reaper-firmware/` (see below),
   verify built-sha == shipped-sha, and regen `SHA256SUMS-<VER>.txt`.

## Windows paths are not username-pinned

The ship folder and the `reaper-mockups` banner source live on the Windows
mirror under `/mnt/c/Users/<user>/AppData/Roaming/VSC/ASUS`. `_reaper_env.sh`
resolves `<user>` generically and exports `WIN_ASUS_ROOT`; every launcher and
`port_sibling_v2.sh` source it, so nothing is hard-coded to one developer.
Resolution order: an explicit `WINUSER` env var is honored as-is; otherwise it
auto-detects the profile **folder** — the basename of `%USERPROFILE%` (validated
against the ASUS mirror), then a scan of `/mnt/c/Users/*` for the mirror, then
the unvalidated `%USERPROFILE%` guess as last resort. It deliberately resolves the
profile *folder*, not `%USERNAME%`: the two can differ (e.g. login "Builder" but
folder `C:\Users\builder`). Override on a different box with
`WINUSER=<name> build_<model>.sh …`. No developer's folder name is built into any
script; `jscheck.py` and the private-fixture tier of `tests/test_fwsim.py` glob
`/mnt/c/Users/*` the same way.

## Personal data never enters this repo

Tests, docs, examples and source comments use documentation values only: IPv4
192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24 (RFC 5737); IPv6 2001:db8::/32
(RFC 3849) or 3fff::/20 (RFC 9637); MAC 00:00:5e:00:53:xx (RFC 7042;
02:00:5e:00:53:xx when a locally administered one is needed); host names under
example.com/org/net. Never paste a value read off a real network - an address, a
MAC, a host name, an account, a path with a profile name in it.

`reaper_piicheck.py` enforces it in `repo-hygiene.yml` on every push and pull
request: generic detectors (real-looking MACs, global IPv4/IPv6, OS-default host
names, personal mailboxes, home paths, decodable credentials) plus a private
deny-list of the maintainer's own identifiers, fed from the `PII_DENYLIST`
repository secret and never stored here. `.github/pii-allowlist.txt` accepts
public infrastructure and vendored upstream files only. Run it locally before a
push with the private list: `python3 build-scripts/reaper_piicheck.py
--denylist <private file> --require-denylist .`

The same scan refuses private-key material on any added line of any patch,
vendored packages included: a vendored package's test tree (OpenSSH `regress/`,
net-snmp `testing/`) is dropped before the package is committed, not carried.
And `reaper_verify` check 29 asserts the other end: no key file in the image.

## Key traps (see the project `build-sop` memory for the full ledger)

- **New RTCONFIG flag** must be declared in `config/config.in` or Kconfig
  silently drops it (image builds clean, feature compiled out).
- **Two-build split**: any always-present reaper CGI/helper must sit OUTSIDE
  `#ifdef RTCONFIG_REAPER_MCP` — the MCP build hides the mistake; the noMCP
  build fails. Always confirm BOTH variants.
- **Prebuilt-blob link trap**: unsetting a flag can drop a symbol/lib a closed
  blob imports → link fails. Un-gate the provider or add an `#else` stub.
