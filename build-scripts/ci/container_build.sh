#!/usr/bin/env bash
# ============================================================================
# container_build.sh -- clean-room Reaper build, run INSIDE an ubuntu:20.04
#                       container on a GitHub-hosted runner.
# ----------------------------------------------------------------------------
# Reproduces the documented local build environment (build-scripts/README.md,
# memory build-sop) exactly:
#
#   /home/reaper/asuswrt-be96u   pinned upstream base + the published patches
#   /home/reaper/reaper_build    this repo's build-scripts/ verbatim
#   /opt/toolchains              pinned am-toolchains crosstools (gcc-10.3)
#   user reaper, uid 1001        Broadcom prebuild_checks rejects root builds
#   /bin/sh -> bash, python2     Merlin's documented Focal requirements
#
# It then runs THE PROJECT'S OWN build engine (_reaper_build_lib.sh via
# ci/build_one.sh) -- it does not reimplement the build.
#
# Runs first as root (environment prep), then re-execs itself as `reaper`.
#
# Required env: UPSTREAM_REPO BASE_COMMIT BASE_TAG TOOLCHAIN_COMMIT
#               MODEL VARIANT REPO_DIR OUT_DIR SRC_DIR
#               (BUILD_BRANCH is DERIVED from MODEL below -- do not pass it in)
# ============================================================================
set -euo pipefail

: "${UPSTREAM_REPO:?}" "${BASE_COMMIT:?}" "${BASE_TAG:?}" "${TOOLCHAIN_COMMIT:?}"
: "${MODEL:?}" "${VARIANT:?}"
: "${REPO_DIR:?}" "${OUT_DIR:?}" "${SRC_DIR:?}"

# The build branch must match what ci/build_one.sh expects for this model --
# _reaper_build_lib.sh refuses to build unless HEAD is on the model's branch.
#
# MODEL is the ONLY source of truth. This used to honour an inherited
# BUILD_BRANCH, and public-build.yml carried a leftover single-model pin
# (BUILD_BRANCH: be96u-only) that therefore won for every sibling -- all four
# aborted with rc=8 "on branch 'be96u-only' but this launcher builds '<model>'"
# before a single object was compiled. An inherited value is now REFUSED rather
# than obeyed: a caller that disagrees with the model is a caller with a bug.
case "$MODEL" in
  RT-BE96U)    _WANT_BRANCH=be96u-only;;
  RT-BE86U)    _WANT_BRANCH=rt-be86u;;
  RT-BE88U)    _WANT_BRANCH=rt-be88u;;
  GT-BE98)     _WANT_BRANCH=gt-be98;;
  GT-BE98_PRO) _WANT_BRANCH=gt-be98-pro;;
  GT-BE19000)  _WANT_BRANCH=gt-be19000;;
  BQ16)        _WANT_BRANCH=bq16;;
  BQ16_PRO)    _WANT_BRANCH=bq16-pro;;
  RT-BE92U)    _WANT_BRANCH=rt-be92u;;
  *) echo "ERROR: unknown MODEL '$MODEL'"; exit 2;;
esac
if [ -n "${BUILD_BRANCH:-}" ] && [ "$BUILD_BRANCH" != "$_WANT_BRANCH" ]; then
  echo "::error::BUILD_BRANCH='$BUILD_BRANCH' was inherited but MODEL='$MODEL' requires '$_WANT_BRANCH'."
  echo "          Unset BUILD_BRANCH in the caller -- it is derived from MODEL here."
  exit 2
fi
BUILD_BRANCH="$_WANT_BRANCH"
export BUILD_BRANCH
echo "build branch for $MODEL: $BUILD_BRANCH"

# Target PROFILE selects the targets/<PROFILE> output dir. The five BCM4916
# models share 96813GW; RT-BE92U (BCM6765) builds to 96765GW. Derived here (runs
# in both the root and re-exec'd-reaper halves, so PART 2's collect step sees it)
# and passed to ci/build_one.sh via REAPER_TDIR, which the build engine honours.
case "$MODEL" in
  RT-BE92U) PROFILE=96765GW;;
  *)        PROFILE=96813GW;;
esac
export PROFILE

REAPER_HOME=/home/reaper
BUILD_SCRIPTS="$REAPER_HOME/reaper_build"

hr() { echo "============================================================"; }

# ============================================================================
# PHASE TIMING (plan item C0) -- OPT-IN, and inert unless asked for.
# ----------------------------------------------------------------------------
# 96.8% of a build job is this one script: 4629s of a 4782s job (run #26,
# RT-BE96U MCP). The runner prologue is fully measured -- disk reclaim 96s,
# checkout 10s, toolchain restore 12s, binfmt 15s -- and everything inside here
# is a single opaque block. Every CI optimisation proposal (ccache, caching the
# base clone, caching apt archives, merging variants) is guesswork until that
# block is broken down, which is why this lands before any of them.
#
# GATED ON PURPOSE. With REAPER_CI_TIMING unset every function below is a no-op
# and this file behaves exactly as it did before, so public-build.yml -- the
# release path -- is provably unaffected. public-build-instrumented.yml sets the
# flag. That is the rollback story: stop dispatching the instrumented workflow.
#
# Timings also go to a file so they ride the evidence artifact and can be diffed
# between runs, rather than living only in a job log that expires.
_PH_FILE="${OUT_DIR:-/tmp}/ci-phase-timings-${MODEL:-unknown}-${VARIANT:-unknown}.txt"
_PH_CUR=""
_PH_T0=0
# Part 1 runs as root and re-execs as reaper. runuser --preserve-environment
# carries these across, so the wall-clock total spans both halves rather than
# restarting at the re-exec. The file itself survives regardless (it is on disk
# inside OUT_DIR, which part 1 chowns to reaper before handing over).
: "${_PH_RUN0:=$(date +%s)}"
export _PH_RUN0 _PH_FILE

_ph() {   # $1 = phase to open; closes the one before it. _ph "" closes the last.
  [ "${REAPER_CI_TIMING:-0}" = "1" ] || return 0
  local now; now=$(date +%s)
  if [ -n "$_PH_CUR" ]; then
    local d=$(( now - _PH_T0 ))
    printf '[ci-timing] phase=%-22s seconds=%s\n' "$_PH_CUR" "$d"
    printf '%s\t%s\n' "$_PH_CUR" "$d" >> "$_PH_FILE" 2>/dev/null || true
  fi
  _PH_CUR="${1:-}"
  _PH_T0=$now
  [ -n "$_PH_CUR" ] && echo "[ci-timing] --> $_PH_CUR"
  return 0
}

_ph_summary() {
  [ "${REAPER_CI_TIMING:-0}" = "1" ] || return 0
  _ph ""                                   # close whatever is open
  local total=$(( $(date +%s) - _PH_RUN0 ))
  hr; echo " Phase timings -- $MODEL / $VARIANT"; hr
  if [ -s "$_PH_FILE" ]; then
    awk -F'\t' -v tot="$total" '
      { t[NR]=$1; s[NR]=$2; sum+=$2 }
      END {
        for (i=1;i<=NR;i++)
          printf("  %-24s %5ds  %5.1f%%  %s\n", t[i], s[i], (tot?100*s[i]/tot:0),
                 substr("########################################", 1, int((tot?40*s[i]/tot:0))+1))
        printf("  %-24s %5ds\n", "MEASURED", sum)
        printf("  %-24s %5ds\n", "TOTAL (script wall)", tot)
        printf("  %-24s %5ds  <- gap = work outside any named phase\n", "UNATTRIBUTED", tot-sum)
      }' "$_PH_FILE"
    printf 'TOTAL\t%s\n' "$total" >> "$_PH_FILE"
  else
    echo "  (no phases recorded)"
  fi
  hr
}

# ============================================================================
# PART 1 -- root: environment preparation
# ============================================================================
if [ "$(id -u)" = 0 ]; then
  export DEBIAN_FRONTEND=noninteractive

  hr; echo " Reaper clean-room build -- $MODEL / $VARIANT"; hr

  # --- host packages ------------------------------------------------------
  # Bulk install first; on failure fall back to one-by-one so a single
  # unavailable package reports itself instead of killing a 3-hour job.
  _ph apt-install
  # apt resolves through the CONTAINER's resolver, which is not the runner's.
  # 2026-10-14 (run 38578920955, BQ16 MCP, 1 job of 18): the runner had just
  # installed qemu-user-static, then every fetch here died with "Could not
  # resolve 'archive.ubuntu.com'" and a 1.5 h slot was gone in 9 s. The
  # workflow now runs this container with --network host (the runner's own
  # resolver); this probe is the bounded fallback for any other way the
  # container can come up without a working resolver: retry briefly, then
  # fail naming the cause instead of six "Unable to locate package" lines.
  for i in 1 2 3 4 5 6; do
    getent hosts archive.ubuntu.com >/dev/null 2>&1 && break
    if [ "$i" -eq 6 ]; then
      echo "::error::the build container cannot resolve archive.ubuntu.com after 6 tries; its /etc/resolv.conf follows"
      sed 's/^/   /' /etc/resolv.conf 2>/dev/null || echo "   (no /etc/resolv.conf)"
      exit 3
    fi
    echo "   resolver not ready ($i/6); retrying in $((i * 10)) s"
    sleep $((i * 10))
  done
  # 2026-11-19 (run 44529567993, BQ16_PRO MCP, 1 job of 16): security.ubuntu.com
  # answered HTTP 520 for focal-security InRelease, apt-get update exited 100 and
  # the job ended 25 s into the container. A mirror outage is transient: retry the
  # index fetch a few times (about 3.5 min at most), then fail naming the cause.
  apt_update(){
    local i
    for i in 1 2 3 4 5; do
      apt-get -o Acquire::Retries=3 update -qq && return 0
      if [ "$i" -eq 5 ]; then
        echo "::error::apt-get update failed 5 times (Ubuntu mirror outage?); see the E: lines above"
        return 1
      fi
      echo "   apt-get update failed ($i/5); retrying in $((i * 20)) s"
      sleep $((i * 20))
    done
  }
  apt_update
  apt-get install -y -qq software-properties-common ca-certificates \
                         git curl wget sudo >/dev/null
  add-apt-repository -y universe >/dev/null 2>&1
  dpkg --add-architecture i386
  apt_update

  PKGS="build-essential bison flex gawk gettext libreadline-dev libssl-dev
        autogen autoconf automake libtool gtk-doc-tools u-boot-tools
        python2 python2-dev python3 python3-distutils python3-dev
        cmake liblzo2-dev uuid-dev xxd patch gdisk bc lzop lz4 zstd kmod
        libelf-dev libncurses5-dev pkg-config binutils file rsync perl
        qemu-user-static binfmt-support libparse-yapp-perl autopoint unzip
        gengetopt texinfo gperf libtool-bin m4 bzip2 dos2unix zlib1g-dev
        libexpat1-dev libxml-parser-perl libxml2-dev intltool libglib2.0-dev
        autoconf-archive xsltproc libltdl-dev shtool gcc-multilib g++-multilib
        lib32ncurses-dev lib32z1-dev lib32stdc++6 libelf-dev:i386 libelf1:i386
        mtd-utils lzip patchelf execstack libproxy-dev groff-base libslang2
        subversion cvs libncurses5 libvorbis-dev xutils-dev
        libc6:i386 libstdc++6:i386 libncurses5:i386 zlib1g:i386"

  echo "-- installing build dependencies"
  if ! apt-get install -y -qq $PKGS >/dev/null 2>&1; then
    echo "   bulk install failed; retrying package-by-package"
    missing=""
    for p in $PKGS; do
      apt-get install -y -qq "$p" >/dev/null 2>&1 || missing="$missing $p"
    done
    [ -n "$missing" ] && echo "::warning::packages unavailable:$missing"
  fi

  _ph env-locale
  # Documented Merlin build requirements.
  ln -sf bash /bin/sh
  update-alternatives --install /usr/bin/python python /usr/bin/python2 1 >/dev/null

  # UTF-8 LOCALE -- REQUIRED, not cosmetic. The 25 www/*.dict language files are
  # UTF-8, and the build runs them through the PREBUILT tool
  # router/tools/Lnx_ToolHelp/LnxHtmlEnumDict. A bare ubuntu:20.04 container has
  # no locale set and no `locales` package, i.e. POSIX/C with no multibyte
  # support -- under which that tool SEGFAULTS (6 times, seen in every run so
  # far) and emits ASCII-only dictionaries. The 2026-08-09 CI-vs-local image
  # diff caught it: TH.dict went from 5,579 lines containing non-ASCII down to
  # 14, i.e. every Thai/Cyrillic/CJK string silently deleted, while the line
  # count stayed lockstep at 6142 so the verify gate never noticed.
  # The maintainer's WSL builds under LANG=C.UTF-8 -- match it exactly.
  apt-get install -y -qq locales >/dev/null 2>&1 || true
  export LANG=C.UTF-8 LANGUAGE=
  # NOTE: LANG only. Do NOT export LC_ALL -- the staged-fs digest below relies on
  # inline `LC_ALL=C sort` for deterministic ordering, and a global LC_ALL would
  # be harder to reason about. C.UTF-8 is built into glibc on Focal, so this
  # needs no locale-gen.

  echo "-- build environment"
  grep PRETTY_NAME /etc/os-release
  echo "   sh   -> $(readlink -f /bin/sh)"
  echo "   LANG -> ${LANG:-<unset>}  (multibyte: $(printf 'ä' | wc -m) char for a 2-byte sequence -- must be 1)"
  echo "   $(python --version 2>&1)"
  echo "   $(gcc --version | head -1)"

  # --- non-root build user (uid 1001 == the runner's uid, so the bind-mounted
  #     home and workspace are already owned correctly) ----------------------
  if ! id reaper >/dev/null 2>&1; then
    useradd -u 1001 -d "$REAPER_HOME" -s /bin/bash reaper 2>/dev/null \
      || useradd -d "$REAPER_HOME" -s /bin/bash reaper
  fi
  mkdir -p "$REAPER_HOME" "$BUILD_SCRIPTS" "$OUT_DIR" "$SRC_DIR"

  # --- pinned toolchains --------------------------------------------------
  _ph toolchain-setup
  hr; echo " Pinned Asuswrt-Merlin toolchains"; hr
  [ -d /opt/am-toolchains/.git ] || { echo "ERROR: toolchain cache not mounted at /opt/am-toolchains"; exit 1; }
  # Bind-mounted from the host, so git's ownership check needs an exemption.
  git config --system --add safe.directory /opt/am-toolchains
  ACTUAL_TC="$(git -C /opt/am-toolchains rev-parse HEAD)"
  echo "   expected $TOOLCHAIN_COMMIT"
  echo "   actual   $ACTUAL_TC"
  [ "$ACTUAL_TC" = "$TOOLCHAIN_COMMIT" ] || { echo "ERROR: toolchain commit mismatch"; exit 1; }
  # review 2026-11-30 (F-6): the commit id is the label of the cached toolchain, not its content. Count the tracked
  # files that differ from that commit. An ERROR since 2026-12-06: the first one-pipeline run (v4.0.0) printed
  # "tracked files match the commit" in all 16 jobs, so a difference now means the cache is not what it claims to be.
  # A status that cannot be read stops the build too (it used to count as "no difference").
  if ! TC_STAT="$(git -C /opt/am-toolchains status --porcelain --untracked-files=no 2>&1)"; then
    echo "::error::toolchain cache: git status failed - the cache cannot be compared with commit $TOOLCHAIN_COMMIT"
    printf '%s\n' "$TC_STAT" | head -n 5
    exit 1
  fi
  TC_DIRTY="$(printf '%s' "$TC_STAT" | grep -c . || true)"
  if [ "${TC_DIRTY:-0}" != 0 ]; then
    echo "::error::toolchain cache: $TC_DIRTY tracked file(s) differ from commit $TOOLCHAIN_COMMIT"
    printf '%s\n' "$TC_STAT" | head -n 20
    exit 1
  fi
  echo "   tracked files match the commit"
  rm -f /opt/toolchains
  ln -s /opt/am-toolchains/brcm-arm-hnd /opt/toolchains

  # Linker-development symlinks: the crosstools sysroot ships libX.so.1 without
  # the unversioned libX.so that -lnsl / -lcrypt etc. resolve through. No-op if
  # the toolchain already carries them.
  SYSROOT_LIB="$(find /opt/toolchains/crosstools-arm-gcc-10.3-linux-4.19-glibc-2.32-binutils-2.36.1 \
                   -type d -path '*/arm-buildroot-linux-gnueabi/sysroot/lib' -print -quit 2>/dev/null || true)"
  if [ -n "$SYSROOT_LIB" ]; then
    for lib in nsl util resolv crypt anl; do
      [ -e "$SYSROOT_LIB/lib${lib}.so.1" ] && ln -sf "lib${lib}.so.1" "$SYSROOT_LIB/lib${lib}.so"
    done
    echo "   arm sysroot: $SYSROOT_LIB"
  else
    echo "ERROR: ARM sysroot not found under /opt/toolchains"; exit 1
  fi

  # --- this repo's build scripts, verbatim --------------------------------
  _ph stage-build-scripts
  cp -a "$REPO_DIR/build-scripts/." "$BUILD_SCRIPTS/"
  chmod +x "$BUILD_SCRIPTS"/*.sh "$BUILD_SCRIPTS"/ci/*.sh 2>/dev/null || true
  chown -R reaper:reaper "$REAPER_HOME" "$OUT_DIR" "$SRC_DIR" 2>/dev/null || true
  echo "-- build-scripts staged to $BUILD_SCRIPTS"
  [ -f "$BUILD_SCRIPTS/verify_markers.txt" ] \
    && echo "   verify_markers.txt present (patch-marker check armed)" \
    || echo "::warning::verify_markers.txt absent -- reaper_verify will WARN instead of checking rung markers"

  hr; echo " Dropping to user reaper (uid $(id -u reaper)) for the build"; hr
  exec runuser -u reaper --preserve-environment -- bash "$0" --as-reaper
fi

# ============================================================================
# PART 2 -- reaper: fetch, patch, prove provenance, build
# ============================================================================
[ "${1:-}" = "--as-reaper" ] || { echo "ERROR: part 2 reached without re-exec"; exit 1; }
export HOME="$REAPER_HOME"
cd "$SRC_DIR"

# --- pinned upstream base ---------------------------------------------------
_ph base-clone
hr; echo " Fetching pinned Asuswrt-Merlin base ($BASE_TAG)"; hr
git init -q
git remote add origin "$UPSTREAM_REPO"
git fetch --depth 1 -q origin "$BASE_COMMIT"
git checkout -q -b "$BUILD_BRANCH" FETCH_HEAD
ACTUAL_BASE="$(git rev-parse HEAD)"
echo "   expected $BASE_COMMIT"
echo "   actual   $ACTUAL_BASE"
[ "$ACTUAL_BASE" = "$BASE_COMMIT" ] || { echo "ERROR: upstream base mismatch"; exit 1; }
git config user.name  "Reaper CI"
git config user.email "ci@localhost"
df -h "$SRC_DIR" | tail -1

# --- the published patch series --------------------------------------------
# --keep-cr is REQUIRED: several third-party files (lltdc) are CRLF and the
# series fails at qospktio.c without it.
_ph patch-replay
hr; echo " Applying the published Reaper patch series"; hr
mapfile -t PATCHES < <(ls "$REPO_DIR"/patches/[0-9]*.patch | sort)
PATCH_COUNT="${#PATCHES[@]}"
[ "$PATCH_COUNT" -gt 0 ] || { echo "ERROR: no patches found in $REPO_DIR/patches"; exit 1; }
echo "   patch count: $PATCH_COUNT"
if ! git am --keep-cr "${PATCHES[@]}"; then
  echo "::error::patch application FAILED"
  echo "--- failing patch (head) ---"
  git am --show-current-patch=raw 2>/dev/null | head -40 || true
  echo "--- version.conf ---"; sed -n '1,15p' release/src-rt/version.conf || true
  echo "--- status ---"; git status --short | head -20 || true
  exit 1
fi
# --- the OpenSSL 3.5 source overlay -----------------------------------------
# The 3.5 source tree (5,767 files) is too large to publish as a patch, so the
# series carries only the integration diff + the compat shim, and the source
# ships as a hash-pinned archive (same rule as the GT-BE98 platform tree). It is
# committed here so the tree id below is the one cut_rung.sh recorded.
OSSL_TGZ="$REPO_DIR/overlays/openssl-3.5-source.tar.gz"
if [ -f "$OSSL_TGZ" ]; then
  OSSL_SUM="$REPO_DIR/overlays/openssl-3.5-source.sha256"
  [ -f "$OSSL_SUM" ] || { echo "::error::$OSSL_TGZ has no recorded sha256 -- refusing to unpack an unverified archive"; exit 1; }
  want=$(awk '{print $1}' "$OSSL_SUM" | head -1); got=$(sha256sum "$OSSL_TGZ" | cut -d' ' -f1)
  echo "   source overlay sha256 $got"
  [ "$want" = "$got" ] || { echo "::error::openssl-3.5 source archive hash mismatch"; echo "   expected $want"; echo "   got      $got"; exit 1; }
  # REAPER-ARCHLIST (2026-12-14): the archive's own hash says it is the archive that was committed, not what is in
  # it. Before a byte is unpacked every member is compared with the per-file list beside the archive (path, mode,
  # sha256) and must lie under release/src/router/openssl-3.5/ - only that folder is staged and recorded below, so
  # a member written anywhere else would be compiled without being recorded.
  OSSL_LIST="$REPO_DIR/overlays/openssl-3.5-source.list"
  [ -f "$OSSL_LIST" ] || { echo "::error::$OSSL_TGZ has no per-file list ($OSSL_LIST) -- refusing to unpack it"; exit 1; }
  python3 "$REPO_DIR/build-scripts/ci/check_platform_archive.py" --kind openssl openssl-3.5 "$OSSL_TGZ" "$OSSL_LIST" || exit 1
  tar -xzf "$OSSL_TGZ" || { echo "::error::openssl-3.5 source archive failed to unpack"; exit 1; }
  git add -A -- release/src/router/openssl-3.5
  # From the 3006.102.10 base upstream ships the identical tree itself, so the
  # unpack changes nothing and there is nothing to commit.
  if git diff --cached --quiet; then
    echo "   [MATCH] the base already carries this openssl-3.5 tree ($(git rev-parse HEAD:release/src/router/openssl-3.5)) - nothing to commit"
  else
    git commit -q -m 'overlay: openssl-3.5 source (overlays/openssl-3.5-source.tar.gz)' || { echo "::error::openssl-3.5 overlay commit failed"; exit 1; }
    echo "   [MATCH] unpacked $(git ls-tree -r --name-only HEAD release/src/router/openssl-3.5 | wc -l) openssl-3.5 files, committed"
  fi
elif grep -q '^RTCONFIG_OPENSSL35=y' release/src/router/config_base 2>/dev/null; then
  echo "::error::the series selects OpenSSL 3.5 but overlays/openssl-3.5-source.tar.gz is missing"; exit 1
fi
SOURCE_COMMIT="$(git rev-parse HEAD)"
ROUTER_TREE="$(git rev-parse "HEAD:release/src/router")"
SRC_RT_TREE="$(git rev-parse "HEAD:release/src-rt")"
# review 2026-11-30 (F-3): the platform tree (kernel, drivers, vendor objects, bootloaders) is recorded as evidence too
PLAT_TREE="$(git rev-parse "HEAD:release/src-rt-5.04behnd.4916" 2>/dev/null || echo none)"
echo "   applied cleanly -> $SOURCE_COMMIT"

# --- per-model identity overlay ---------------------------------------------
# The series reproduces the RT-BE96U canon. A sibling is that tree plus its
# published overlay. GT-BE98 additionally needs the platform tree that the
# pinned upstream does not carry (its ASUS GPL drop is a different release);
# that ships here as a hash-pinned archive so no external download is needed.
_ph overlay-and-blobs
if [ "$MODEL" != "RT-BE96U" ]; then
  hr; echo " Applying the $MODEL identity overlay"; hr

  PLAT="$REPO_DIR/overlays/${MODEL}-platform.tar.gz"
  if [ -f "$PLAT" ]; then
    SUMS="$REPO_DIR/overlays/${MODEL}-platform.sha256"
    if [ -f "$SUMS" ]; then
      want=$(awk '{print $1}' "$SUMS" | head -1)
      got=$(sha256sum "$PLAT" | cut -d' ' -f1)
      echo "   platform archive sha256 $got"
      if [ "$want" != "$got" ]; then
        echo "::error::$MODEL platform archive hash mismatch"
        echo "   expected $want"; echo "   got      $got"; exit 1
      fi
      echo "   [MATCH] platform archive matches its recorded hash"
    else
      echo "::error::$PLAT has no recorded sha256 -- refusing to unpack an unverified archive"; exit 1
    fi
    # review 2026-12-10 (F-8) REAPER-PLATLIST: the archive's own hash says it is the archive that was committed; it
    # does not say what is in it, and tar unpacked any path over the patched tree. Before a byte is unpacked every
    # member is compared with the per-file list beside the archive (path, type, mode, sha256): only the folders a
    # platform archive may write, and a file that takes the place of one the tree tracks only where the list says so.
    LIST="$REPO_DIR/overlays/${MODEL}-platform.list"
    [ -f "$LIST" ] || { echo "::error::$PLAT has no per-file list ($LIST) -- refusing to unpack it"; exit 1; }
    git ls-files > "$OUT_DIR/.tracked-$MODEL"
    python3 "$REPO_DIR/build-scripts/ci/check_platform_archive.py" "$MODEL" "$PLAT" "$LIST" --tracked "$OUT_DIR/.tracked-$MODEL" || exit 1
    rm -f "$OUT_DIR/.tracked-$MODEL"
    tar -xzf "$PLAT"
    # the count of files is the list's (the checker has just shown archive == list): no third read of the archive
    echo "   unpacked $(grep -c '^[0-9a-f-]' "$LIST") platform files"
  fi

  OV="$REPO_DIR/overlays/${MODEL}.patch"
  [ -f "$OV" ] || { echo "::error::no overlay for $MODEL at overlays/${MODEL}.patch"; exit 1; }
  if ! git apply --binary --whitespace=nowarn "$OV"; then
    echo "::error::$MODEL overlay failed to apply"
    git apply --binary --check -v "$OV" 2>&1 | head -20
    exit 1
  fi
  # Deterministic tree id for the post-overlay source, so a sibling build is as
  # traceable as a canon one. The overlay is intentionally uncommitted, so stage
  # it briefly to let git compute the tree, then restore the working state.
  # review 2026-12-10 (F-8): -f, because the tree's own .gitignore files hide *.o and friends - most of what a
  # platform archive brings - and a tree id that leaves them out records nothing about them. The three ids below
  # are what is COMPILED for this model: after the archive and after the overlay.
  git add -A -f >/dev/null 2>&1
  echo "   overlay applied: $(git diff --cached --name-only | wc -l) files staged"
  _MROOT="$(git write-tree)"
  MODEL_TREE="$(git rev-parse "${_MROOT}:release/src/router")"
  MODEL_TREE_SRC_RT="$(git rev-parse "${_MROOT}:release/src-rt")"
  MODEL_TREE_PLAT="$(git rev-parse "${_MROOT}:release/src-rt-5.04behnd.4916" 2>/dev/null || echo none)"
  git reset --mixed HEAD >/dev/null 2>&1
else
  MODEL_TREE="$ROUTER_TREE"
  MODEL_TREE_SRC_RT="$SRC_RT_TREE"
  MODEL_TREE_PLAT="$PLAT_TREE"
fi

# --- vendor WLCSM blobs: the pair this model's own libshared can run ---------
# The WLCSM netlink socket leak ("stuck nvram") is fixed by the vendor in two
# closed blobs and nowhere in source: libnvram.so and libwlcsm.so. From the
# 3006.102.10 / GPL 40585 base the fix arrives WITH the base: every
# router-sysdep.* it carries (RT-BE96U/86U/88U, GT-BE98_PRO) ships the 40585
# pair. That libnvram.so calls check_allow_nvram_caller(), which only the 40585
# spwenc.o in shared/prebuild/<MODEL>/ defines. The models whose platform tree
# comes from an older GPL archive (GT-BE98, GT-BE19000, BQ16, BQ16_PRO) carry an
# spwenc.o without it and a pre-fix pair, so they take the 42015 pair (the same
# fix, no caller check) from the hash-pinned archive. The model's own spwenc.o
# decides, so an archive that later gains the 40585 objects moves to the base
# pair by itself. Either way the model's OWN tree must end up with a verified
# pair - a model whose platform tree never arrived is an error, not a skip.
_ph vendor-blobs
W40585_NVRAM=0309f85bdd72c4b26522ccbf274438ebe1de77d7e5c991dc6a4e3b127747a171
W40585_WLCSM=f028d8244980496009825dc2af137e96e833129cc206d4498286d09bfa61b743
_SYSDEP="release/src-rt-5.04behnd.4916/router-sysdep.$(echo "$MODEL" | tr 'A-Z' 'a-z')"
_SPW="release/src/router/shared/prebuild/$MODEL/spwenc.o"
[ -f "$_SPW" ] || { echo "::error::$MODEL has no $_SPW (platform tree missing?)"; exit 1; }
for _pair in "wlan/nvram/prebuilt/libnvram.so" "wlcsm/prebuilt/libwlcsm.so"; do
  [ -f "$_SYSDEP/$_pair" ] || { echo "::error::$MODEL: $_SYSDEP/$_pair is missing (platform tree missing?)"; exit 1; }
done
if grep -aq 'check_allow_nvram_caller' "$_SPW"; then
  hr; echo " Vendor WLCSM blobs for $MODEL: the base's 40585 pair (its spwenc.o has the caller check)"; hr
  _n=$(sha256sum "$_SYSDEP/wlan/nvram/prebuilt/libnvram.so" | cut -d' ' -f1)
  _w=$(sha256sum "$_SYSDEP/wlcsm/prebuilt/libwlcsm.so" | cut -d' ' -f1)
  [ "$_n" = "$W40585_NVRAM" ] || { echo "::error::$MODEL: libnvram.so is $_n, not the pinned 40585 build"; exit 1; }
  [ "$_w" = "$W40585_WLCSM" ] || { echo "::error::$MODEL: libwlcsm.so is $_w, not the pinned 40585 build"; exit 1; }
  echo "   [MATCH] $_SYSDEP carries the 40585 pair"
else
  BLOB_TGZ="$REPO_DIR/overlays/wlcsm-42015-blobs.tar.gz"
  [ -f "$BLOB_TGZ" ] || { echo "::error::overlays/wlcsm-42015-blobs.tar.gz is missing -- the WLCSM fix would not reach $MODEL"; exit 1; }
  hr; echo " Vendor WLCSM blobs for $MODEL: the stock 42015 pair (its spwenc.o predates the caller check)"; hr
  BLOB_SUM="$REPO_DIR/overlays/wlcsm-42015-blobs.sha256"
  [ -f "$BLOB_SUM" ] || { echo "::error::$BLOB_TGZ has no recorded sha256 -- refusing to unpack an unverified archive"; exit 1; }
  want=$(awk '{print $1}' "$BLOB_SUM" | head -1); got=$(sha256sum "$BLOB_TGZ" | cut -d' ' -f1)
  echo "   blob archive sha256 $got"
  [ "$want" = "$got" ] || { echo "::error::wlcsm-42015 blob archive hash mismatch"; echo "   expected $want"; echo "   got      $got"; exit 1; }
  # REAPER-ARCHLIST (2026-12-14): the two libraries copied below are pinned one by one in the per-file list
  BLOB_LIST="$REPO_DIR/overlays/wlcsm-42015-blobs.list"
  [ -f "$BLOB_LIST" ] || { echo "::error::$BLOB_TGZ has no per-file list ($BLOB_LIST) -- refusing to unpack it"; exit 1; }
  python3 "$REPO_DIR/build-scripts/ci/check_platform_archive.py" --kind wlcsm wlcsm-42015 "$BLOB_TGZ" "$BLOB_LIST" || exit 1
  _BLOB_DIR=$(mktemp -d)
  tar -xzf "$BLOB_TGZ" -C "$_BLOB_DIR" || { echo "::error::wlcsm-42015 blob archive failed to unpack"; exit 1; }
  for _pair in "wlan/nvram/prebuilt/libnvram.so" "wlcsm/prebuilt/libwlcsm.so"; do
    _src="$_BLOB_DIR/wlcsm-42015/${_pair##*/}"
    [ -f "$_src" ] || { echo "::error::wlcsm-42015 archive carries no ${_pair##*/}"; exit 1; }
    cp -f "$_src" "$_SYSDEP/$_pair"
    cmp -s "$_src" "$_SYSDEP/$_pair" || { echo "::error::$MODEL: $_SYSDEP/$_pair is not the vendor blob after the swap"; exit 1; }
    echo "   $_SYSDEP/$_pair <- $(sha256sum "$_src" | cut -c1-16)"
  done
  rm -rf "$_BLOB_DIR"
  echo "   [MATCH] $_SYSDEP carries the 42015 pair"
fi

# --- networkmap prebuilt: one client-table layout for every model --------------
# networkmap is closed. ASUS's build of it (40585 from the 3006.102.10 base) ships byte-identical on
# RT-BE96U/86U/88U, GT-BE98/Pro and BQ16/Pro, and httpd (built from source at
# that level) reads its shared-memory CLIENT_DETAIL_INFO_TABLE. A model whose
# platform archive carries an OLDER networkmap (GT-BE19000: the GPL 39274 build,
# whose table predates mlo_links/is_re) makes httpd read a garbage entry count -
# an empty client list on every page but Devices (the GT-BE98 v1.5.9 defect,
# fixed there by the same swap on its branch). The overlay cannot carry the swap
# (an add vs canon conflicts with the unpacked archive), so copy canon's
# reference binary over the model's dir here and prove it by hash. The reference
# is pinned: a canon change to that blob must update NMP_REF_SHA on purpose.
_ph networkmap-prebuilt
NMP_REF_SHA=522a0896d5e9381929a46f58be9ab100fddb5f1670a32c093602903282f330b7
NMP_REF="release/src/router/networkmap/prebuild/RT-BE96U/networkmap"
NMP_DST="release/src/router/networkmap/prebuild/${MODEL}/networkmap"
hr; echo " networkmap prebuilt for $MODEL = the reference build (one client-table layout)"; hr
[ -f "$NMP_REF" ] || { echo "::error::reference networkmap $NMP_REF is missing from the tree"; exit 1; }
_got=$(sha256sum "$NMP_REF" | cut -d' ' -f1)
[ "$_got" = "$NMP_REF_SHA" ] || { echo "::error::reference networkmap sha256 is $_got, not the pinned $NMP_REF_SHA - update NMP_REF_SHA deliberately"; exit 1; }
[ -f "$NMP_DST" ] || { echo "::error::$MODEL has no $NMP_DST (platform tree missing?)"; exit 1; }
if cmp -s "$NMP_REF" "$NMP_DST"; then
  echo "   [MATCH] $NMP_DST is already the reference build"
else
  echo "   $NMP_DST <- reference (was $(sha256sum "$NMP_DST" | cut -c1-16))"
  cp -f "$NMP_REF" "$NMP_DST"; chmod 0755 "$NMP_DST"
  cmp -s "$NMP_REF" "$NMP_DST" || { echo "::error::$NMP_DST is not the reference build after the copy"; exit 1; }
fi

# --- shared closed objects of the models built with an older GPL drop -----------
# GT-BE98, GT-BE19000, BQ16 and BQ16_PRO keep the model-specific closed objects of
# their own ASUS GPL drop (102_39274 / 102_39442) but take every closed object the
# 3006.102.10 models share from canon; their platform archives were generated that
# way. This phase proves it on the unpacked tree, so a stale archive (one cut from a
# branch before the swap) fails here in seconds instead of linking a mixed set that
# only breaks at run time. Assertion only: nothing is copied.
_ph common-blobs
case "$MODEL" in
  GT-BE98|GT-BE19000|BQ16|BQ16_PRO)
    CBL="$REPO_DIR/overlays/common-blobs.list"
    [ -f "$CBL" ] || { echo "::error::overlays/common-blobs.list is missing"; exit 1; }
    hr; echo " Shared closed objects for $MODEL = canon's copies ($(grep -c '^[a-z]' "$CBL") entries)"; hr
    _msys="router-sysdep.$(echo "$MODEL" | tr 'A-Z' 'a-z')"
    _ok=0; _kept=0; _bad=0
    while read -r _kind _path _rest; do
      case "$_kind" in prebuild|sysdep) ;; *) continue;; esac
      if echo " $_rest " | grep -q -- " -$MODEL "; then _kept=$((_kept+1)); continue; fi
      if [ "$_kind" = prebuild ]; then
        _ref="release/src/router/${_path//MODEL/RT-BE96U}"; _dst="release/src/router/${_path//MODEL/$MODEL}"
      else
        _ref="release/src-rt-5.04behnd.4916/router-sysdep.rt-be96u/$_path"
        _dst="release/src-rt-5.04behnd.4916/$_msys/$_path"
      fi
      if [ ! -e "$_ref" ] || [ ! -e "$_dst" ]; then
        echo "::error::$MODEL: missing $([ -e "$_ref" ] || echo "$_ref ")$([ -e "$_dst" ] || echo "$_dst")"; _bad=$((_bad+1))
      elif cmp -s "$_ref" "$_dst"; then _ok=$((_ok+1))
      else echo "::error::$MODEL: $_dst differs from canon's $_ref"; _bad=$((_bad+1)); fi
    done < "$CBL"
    echo "   $_ok identical to canon, $_kept kept by this model, $_bad wrong"
    [ "$_bad" = 0 ] || { echo "::error::$MODEL platform archive does not carry the shared closed objects (regenerate it from the model branch)"; exit 1; }
    echo "   [MATCH] every shared closed object is canon's"
    ;;
  *) echo "   $MODEL builds with this tree's own closed objects - nothing to assert";;
esac

# --- radio firmware identity, BEFORE the build --------------------------------
# Every rtecdc.bin the build will install for this model must name this model.
# Broadcom stamps the model into each blob; the wrong one (a sibling's, or the
# other SKU's - the GT-BE19000AI tree's blob was staged for the non-AI board on
# 2026-09-12 and passed every gate then in place) does not degrade a radio, it
# locks the router out until the ASUS recovery tool or a manual reflash. The
# same script judges the staged image after the build (reaper_verify 8d); this
# copy runs first so the clean room fails in seconds, not after a full build.
# The glob is deliberately unquoted: no match passes the literal pattern and
# the script reports a MISSING blob, which is the silent-skip class 8c exists
# for - a model whose sysdeps/<MODEL>/ never arrived.
_ph dongle-identity
hr; echo " Radio firmware identity for $MODEL (pre-build)"; hr
_DONGLE_DIR="$SRC_DIR/release/src-rt-5.04behnd.4916/bcmdrivers/broadcom/net/wl/impl103/sys/src/dongle/sysdeps/$MODEL"
if ! "$BUILD_SCRIPTS/reaper_dongle_id.sh" "$MODEL" "$_DONGLE_DIR"/*/rtecdc.bin; then
  echo "::error::$MODEL: radio firmware under sysdeps/$MODEL/ is missing or belongs to another model - refusing to build (wrong radio firmware bricks the router)"
  exit 1
fi

# --- u-boot rtl8372 prebuilt -------------------------------------------------
# RTL_OBJS.o is the Realtek RTL8372 switch blob. It ships in the ASUS bootloader
# drop and is UNTRACKED IN EVERY GIT REF -- it has only ever existed on the
# maintainer's disk, so the clean room could never get it. That is why RT-BE86U
# died in u-boot the first time a sibling actually compiled (2026-08-10):
#   cp: cannot stat '.../u-boot-2019.07/drivers/net/bcmbca/rtl8372/RTL_OBJS.o'
# RT-BE96U and RT-BE88U never noticed because neither enables rtl8372.
#
# Which models need it is DERIVED from the (possibly overlay-patched) Makefile
# rather than hardcoded: rt-be86u's overlay adds $(RTBE86U) to the enable list,
# while GTBE98/GTBE98_PRO are in it already upstream.
UB_DIR=release/src-rt-5.04behnd.4916/bootloaders/u-boot-2019.07/drivers/net/bcmbca
case "$MODEL" in
  RT-BE96U) UB_SYM=RTBE96U;;  RT-BE86U) UB_SYM=RTBE86U;;  RT-BE88U) UB_SYM=RTBE88U;;
  GT-BE98)  UB_SYM=GTBE98;;   GT-BE98_PRO) UB_SYM=GTBE98_PRO;;
  GT-BE19000) UB_SYM=GTBE19000;;
  # BQ16 (2026-10-01): Broadcom PHYs + a BCM53134 switch, NO RTL8372. The Makefile
  # gate below does not list $(BQ16), so the derivation stages no switch blob.
  BQ16) UB_SYM=BQ16;;
  BQ16_PRO) UB_SYM=BQ16_PRO;;   # same board family as the BQ16: no RTL8372
  RT-BE92U) UB_SYM=RTBE92U;;
  *) UB_SYM="";;
esac
# The literal "$(SYM)" including the closing paren, so GTBE98 never matches
# GTBE98_PRO.
if [ -n "$UB_SYM" ] && grep -B4 'obj-y += rtl8372/' "$UB_DIR/Makefile" 2>/dev/null \
     | grep -q -F "\$($UB_SYM)"; then
  hr; echo " $MODEL enables rtl8372 -- staging the RTL_OBJS.o prebuilt"; hr
  # GT-BE98's blob differs from every other model's (its GPL drop is a different
  # release), exactly as with its platform tree.
  case "$MODEL" in
    GT-BE98) RTL_NAME=uboot-rtl8372-GT-BE98;;
    # The GT-BE19000's blob differs from BOTH the default and GT-BE98's
    # (8,393,712 B vs 8,395,256 / 8,395,264), so it carries its own archive.
    GT-BE19000) RTL_NAME=uboot-rtl8372-GT-BE19000;;
    *)       RTL_NAME=uboot-rtl8372-default;;
  esac
  RTL_TGZ="$REPO_DIR/overlays/$RTL_NAME.tar.gz"
  RTL_SUM="$REPO_DIR/overlays/$RTL_NAME.sha256"
  [ -f "$RTL_TGZ" ] || { echo "::error::$MODEL needs rtl8372 but $RTL_NAME.tar.gz is missing"; exit 1; }
  [ -f "$RTL_SUM" ] || { echo "::error::$RTL_NAME.tar.gz has no recorded sha256 -- refusing to unpack an unverified archive"; exit 1; }
  _want=$(awk '{print $1}' "$RTL_SUM" | head -1)
  _got=$(sha256sum "$RTL_TGZ" | cut -d' ' -f1)
  echo "   archive sha256 $_got"
  [ "$_want" = "$_got" ] || { echo "::error::$RTL_NAME.tar.gz hash mismatch"; echo "   expected $_want"; echo "   got      $_got"; exit 1; }
  echo "   [MATCH] archive matches its recorded hash"
  # REAPER-ARCHLIST (2026-12-14): one member, at the one path, with the hash the per-file list records. This
  # object is staged after the model's tree ids are taken, so the list is what records which object was linked.
  RTL_LIST="$REPO_DIR/overlays/$RTL_NAME.list"
  [ -f "$RTL_LIST" ] || { echo "::error::$RTL_NAME.tar.gz has no per-file list ($RTL_LIST) -- refusing to unpack it"; exit 1; }
  python3 "$REPO_DIR/build-scripts/ci/check_platform_archive.py" --kind rtl8372 "$RTL_NAME" "$RTL_TGZ" "$RTL_LIST" || exit 1
  tar -xzf "$RTL_TGZ"
  # Fail loudly here rather than 40 minutes later inside u-boot.
  [ -f "$UB_DIR/rtl8372/RTL_OBJS.o" ] \
    || { echo "::error::RTL_OBJS.o still absent after unpacking $RTL_NAME.tar.gz"; exit 1; }
  echo "   staged $UB_DIR/rtl8372/RTL_OBJS.o ($(stat -c%s "$UB_DIR/rtl8372/RTL_OBJS.o") bytes)"
else
  echo "rtl8372 not enabled for $MODEL -- RTL_OBJS.o not needed"
fi

VER="$(grep -oE 'Reaper_v[0-9]+\.[0-9]+(\.[0-9]+)?[a-z]?' release/src-rt/version.conf | head -1)"
[ -n "$VER" ] || { echo "ERROR: cannot read Reaper version from version.conf"; exit 1; }
SHORT_VER="${VER#Reaper_}"

# The patch series carries its own EXTENDNO. Assert it produced the version the
# workflow declares, so a stale or partially-extracted series can never ship an
# image labelled as something it is not.
if [ -n "${EXPECTED_VERSION:-}" ] && [ "$VER" != "$EXPECTED_VERSION" ]; then
  echo "::error::version mismatch after applying $PATCH_COUNT patches"
  echo "   workflow expects $EXPECTED_VERSION"
  echo "   series produced  $VER"
  echo "   Either the series is missing the newest rung's patches, or"
  echo "   EXPECTED_VERSION in the workflow needs bumping."
  exit 1
fi
echo "   version: $VER (matches EXPECTED_VERSION)"

# --- channel marker (2026-09-10) ---------------------------------------------
# The patch series carries the BARE version (Reaper_v3.1.2) and cannot know
# which channel a given run publishes on. The branch knows: a Dev-Uni publish is the
# beta channel, Uni-Main is stable. Stamp it HERE, after the assertion above has
# confirmed the series produced the version the workflow declares -- so the
# marker can never mask a version mismatch, which is the one thing that
# assertion exists to catch.
#
# WHY THE FILENAME AND NOT JUST THE TAG: the tag and the release title live on
# the web page. The .pkgtb ends up in somebody's downloads folder, and until now
# nothing in it said which channel it came from -- which is precisely what users
# reported. EXTENDNO is the single string the image name, the dashboard version
# pill, the About page and the provenance record all derive from, so stamping it
# once covers every surface at the same time.
#
# DO NOT stamp version.conf here. reaper_build() in _reaper_build_lib.sh already
# does it, per variant, and it has to: version.conf is `git checkout`-ed back
# between the MCP and noMCP passes, so a stamp applied once from out here would
# be reverted before the second image was built. Export the channel instead and
# let the ONE implementation do the work -- CI and a local build then produce
# byte-identically named images by construction rather than by two pieces of
# code agreeing.
#
# EXPORT IT EXPLICITLY, 0 OR 1, NEVER UNSET. The library defaults to BETA when
# REAPER_BETA is absent (that default is deliberate and correct for a human at a
# keyboard). Leaving it unset here would silently mark every clean-room build on
# main as a pre-release, which is the failure this comment exists to prevent.
export REAPER_BETA="${REAPER_BETA:-0}"
if [ "$REAPER_BETA" = "1" ]; then
  VER="${VER}_BETA"
  SHORT_VER="${VER#Reaper_}"
  echo "   channel: BETA (pre-release) -- images and the GUI will read $VER"
else
  echo "   channel: STABLE (release) -- images keep the unmarked name $VER"
fi

# --- source-level reproducibility gate --------------------------------------
# provenance/manifest.json records the release/src/router tree hash produced by
# a given patch count. When the series length matches a recorded release, the
# hash MUST match -- that is an exact, timestamp-free proof that this CI source
# is the same source the published firmware was built from.
_ph provenance
hr; echo " Source provenance"; hr
python3 - "$REPO_DIR/provenance/manifest.json" "$PATCH_COUNT" "$ROUTER_TREE" "$SRC_RT_TREE" "$PLAT_TREE" "${REAPER_PUBLISH:-0}" "$MODEL" "$MODEL_TREE" "$MODEL_TREE_SRC_RT" "$MODEL_TREE_PLAT" <<'PY'
import json, sys
path, count, got = sys.argv[1], int(sys.argv[2]), sys.argv[3]
extra = {"release/src-rt": sys.argv[4], "release/src-rt-5.04behnd.4916": sys.argv[5]}
# review 2026-11-30 (F-3), 2026-12-06: a build that PUBLISHES must prove its source against a record. Since v4.0.0
# (one pipeline) every published series is a cut, and every cut writes its record, so a missing record now means
# the series is not the one that was cut. A test build (publish off) still only warns.
publish = len(sys.argv) > 6 and sys.argv[6] == "1"
level = "error" if publish else "warning"
try:
    m = json.load(open(path))
except Exception as e:
    print(f"::{level}::cannot read provenance manifest ({e}) -- source assertion skipped")
    raise SystemExit(1 if publish else 0)
hit = [r for r in m.get("releases", []) if r.get("patch_count") == count]
if not hit:
    counts = sorted(r["patch_count"] for r in m.get("releases", []) if r.get("patch_count"))
    print(f"   no manifest entry for a {count}-patch series "
          f"(recorded: {counts[-5:] if counts else 'none'})")
    print(f"   computed release/src/router tree = {got}")
    if publish:
        print(f"::error::no recorded provenance for {count} patches -- a publishing build must match the record "
              f"its cut wrote in provenance/manifest.json; nothing is published")
        raise SystemExit(1)
    print(f"::warning::no recorded provenance for {count} patches -- "
          f"record tree {got} in provenance/manifest.json to make this build self-verifying")
    raise SystemExit(0)
r = hit[0]
# source_tree_from_series is what applying the published patches from the pinned
# base yields; source_tree is the build commit's tree on the branch. They differ
# only by vendored openssh-sftp *.md files the doc-hunk exclusion strips.
want = (r.get("source_tree_from_series") or r["source_tree"])["release/src/router"]
if want == got:
    print(f"   [MATCH] {r['version']}: release/src/router = {got}")
else:
    print(f"::error::source tree MISMATCH for {r['version']}")
    print(f"   expected {want}")
    print(f"   got      {got}")
    raise SystemExit(1)
# review 2026-11-30 (F-3): release/src/router is not the whole source. Where the record carries them, the build tree
# (release/src-rt) and the platform tree must match as well. Only the trees recorded FROM THE REPLAYED SERIES are
# used for this: a branch tree may differ by files the series does not carry.
for key, have in extra.items():
    w = (r.get("source_tree_from_series") or {}).get(key)
    if not w:
        print(f"   (no recorded {key} tree for {r['version']}; this build's is {have})")
    elif w == have:
        print(f"   [MATCH] {r['version']}: {key} = {have}")
    else:
        print(f"::error::source tree MISMATCH for {r['version']} in {key}")
        print(f"   expected {w}")
        print(f"   got      {have}")
        raise SystemExit(1)
# review 2026-12-10 (F-8) REAPER-MODELTREE: the three trees above are taken BEFORE the platform archive and the
# overlay are applied - for seven of the eight models they are not what is compiled. The cut records, per model,
# the three tree ids AFTER both steps (model_trees: {MODEL: {path: tree}}) and a build compares its own with them
# (how strictly: REAPER-MODELTREE-STAGE below). The ids are taken after the platform archive and the overlay; the
# vendor library pair, the networkmap copy and the rtl8372 object come later and are pinned one by one (a sha256 in
# this script or a per-file list, REAPER-ARCHLIST). A caller that passes no model (verify-provenance.yml) skips the
# comparison.
if len(sys.argv) < 11:
    raise SystemExit(0)
model, mtrees = sys.argv[7], {"release/src/router": sys.argv[8], "release/src-rt": sys.argv[9],
                              "release/src-rt-5.04behnd.4916": sys.argv[10]}
# REAPER-MODELTREE-STAGE (2026-12-14): the record is written at the cut from the model branches, without a checkout
# (the series trees + the paths of the model's one commit); the clean room computes the same ids from an unpacked
# archive and an applied patch. The two ways have to be shown equal once before a difference may stop a release:
#   model_trees_gate "enforce"  a difference is an error, and a publishing build needs a record for its model;
#   anything else ("warn", or a record with no gate named)  a difference is a warning that prints both ids.
# A release cut before the gate existed names none and keeps the rule it was cut under.
rec = (r.get("model_trees") or {}).get(model)
enforce = r.get("model_trees_gate") == "enforce"
if not rec:
    if enforce and publish:
        print(f"::error::no recorded post-overlay trees for {model} in {r['version']} (model_trees) -- a publishing "
              f"build must match the record its cut wrote; this build's are {mtrees}")
        raise SystemExit(1)
    print(f"::warning::no recorded post-overlay trees for {model} in {r['version']} (model_trees) -- this build's are {mtrees}")
else:
    bad = 0
    for key, have in mtrees.items():
        if rec.get(key) == have:
            print(f"   [MATCH] {r['version']} {model}: compiled {key} = {have}")
        else:
            bad = 1
            print(f"::{'error' if enforce else 'warning'}::compiled tree MISMATCH for {model} {r['version']} in {key}"
                  f"{'' if enforce else ' (model_trees_gate is not enforce: reported, the build goes on)'}")
            print(f"   expected {rec.get(key)}")
            print(f"   got      {have}")
    if bad and enforce:
        raise SystemExit(1)
PY

# review 2026-11-30 (F-6): the build tools are installed at whatever version the distribution serves that day;
# the versions that built this image go into the evidence
dpkg-query -W -f='${Package} ${Version}\n' > "$OUT_DIR/apt-versions-${MODEL}-${VARIANT}.log" 2>/dev/null || true
cat > "$OUT_DIR/source-${MODEL}-${VARIANT}.env" <<EOF
MODEL=$MODEL
VARIANT=$VARIANT
VERSION=$VER
BASE_TAG=$BASE_TAG
BASE_COMMIT=$ACTUAL_BASE
PATCH_REPO_COMMIT=$(git -C "$REPO_DIR" rev-parse HEAD 2>/dev/null || echo unknown)
PATCH_COUNT=$PATCH_COUNT
SOURCE_COMMIT=$SOURCE_COMMIT
SOURCE_TREE_ROUTER=$ROUTER_TREE
MODEL_TREE_ROUTER=$MODEL_TREE
MODEL_TREE_SRC_RT=$MODEL_TREE_SRC_RT
MODEL_TREE_PLATFORM=$MODEL_TREE_PLAT
SOURCE_TREE_SRC_RT=$SRC_RT_TREE
SOURCE_TREE_PLATFORM=$PLAT_TREE
TOOLCHAIN_COMMIT=$TOOLCHAIN_COMMIT
EOF
cat "$OUT_DIR/source-${MODEL}-${VARIANT}.env" | sed 's/^/   /'

# --- doc files a package Makefile names but the series does not carry ----------
# The published series leaves out *.md hunks (docs are not source). A vendored
# package can still list one of its own .md files as a make prerequisite:
# OpenVPN 2.7.9 moved its changelog to Changes.md and names it in Makefile.am
# (dist_doc_DATA), so `make` stops with "No rule to make target 'Changes.md'"
# when the file is absent (run 46327214229, 2026-11-30: every leg, ~50 min in).
# The file is never installed into the image, so a placeholder satisfies make
# without changing a byte of the firmware. This runs AFTER the source tree hash
# was taken and asserted above; the placeholder is untracked and is not part of
# that proof. Only a file that is really named and really missing is created.
_ph doc-stubs
for _mk in "$SRC_DIR"/release/src/router/*/Makefile.am; do
  [ -f "$_mk" ] || continue
  _pd="$(dirname "$_mk")"
  for _doc in $(grep -oE '^[[:space:]]+[A-Za-z0-9_.-]+\.md\b' "$_mk" | tr -d ' \t' | sort -u); do
    [ -e "$_pd/$_doc" ] && continue
    printf 'This file is not carried in the published patch series (docs are left out).\nSee the upstream project for its contents.\n' > "$_pd/$_doc"
    echo "   doc stub: ${_pd##*/}/$_doc (named in Makefile.am, not in the series)"
  done
done

# --- stamp the build's own provenance into the web UI ------------------------
# Must run BEFORE the build: the vendor www install copies release/src/router/www
# into the image, so the file has to exist by then. Everything it needs is
# already resolved above - PATCH_COUNT from the applied series, BASE_COMMIT from
# the pinned env, the version from version.conf. Output is gitignored.
_ph provenance-stamp
"$BUILD_SCRIPTS/gen_provenance.sh" "$SRC_DIR" "$PATCH_COUNT" "$BASE_COMMIT"

# --- the build ---------------------------------------------------------------
_ph BUILD
hr; echo " Building $MODEL $VER ($VARIANT)"; hr
echo "   started $(date -u +%FT%TZ)"
BUILD_RC=0
"$BUILD_SCRIPTS/ci/build_one.sh" "$MODEL" "$VARIANT" || BUILD_RC=$?
echo "   finished $(date -u +%FT%TZ) (reaper_build rc=$BUILD_RC)"
[ "$BUILD_RC" -eq 0 ] || { echo "::error::build/verify failed (rc=$BUILD_RC)"; exit "$BUILD_RC"; }

# --- collect -----------------------------------------------------------------
_ph collect-artifacts
hr; echo " Collecting artifacts"; hr
TARGET_DIR="$SRC_DIR/release/src-rt-5.04behnd.4916/targets/${PROFILE:-96813GW}"
tag=""; [ "$VARIANT" = "noMCP" ] && tag="_noMCP"
FWSER="3006_$(sed -n 's/^SERIALNO=//p' "$SRC_DIR/release/src-rt/version.conf" | head -1)"
IMG="$TARGET_DIR/${MODEL}_${FWSER}_${VER}${tag}_nand_squashfs.pkgtb"
[ -f "$IMG" ] || { echo "::error::expected image not found: $IMG"; ls -la "$TARGET_DIR" | head -30; exit 1; }
cp -v "$IMG" "$OUT_DIR/"
IMG_NAME="$(basename "$IMG")"
IMG_SHA="$(sha256sum "$OUT_DIR/$IMG_NAME" | cut -d' ' -f1)"
echo "$IMG_SHA  $IMG_NAME" > "$OUT_DIR/SHA256SUMS-${MODEL}-${VER}${tag}.txt"

# Build log (the lib tees it here).
BLOG="$REAPER_HOME/build_$(echo "$MODEL" | tr 'A-Z' 'a-z')_${VER}.log"
[ -f "$BLOG" ] || BLOG="$(find "$REAPER_HOME" -maxdepth 1 -type f -name 'build_*.log' -print -quit)"
[ -n "${BLOG:-}" ] && [ -f "$BLOG" ] && cp -v "$BLOG" "$OUT_DIR/build-${MODEL}-${VARIANT}-${VER}.log"

# --- staged-filesystem digest ------------------------------------------------
# The .pkgtb embeds squashfs build timestamps, so raw image hashes cannot match
# across builds even when the CONTENT is identical. This digest hashes the
# staged rootfs instead (path, type, mode, symlink target, file content) and is
# the artifact to compare between a CI build and a local build. Deterministic.
_ph stagedfs-digest
FS="$TARGET_DIR/fs"
if [ -d "$FS" ]; then
  ( cd "$FS" && find . \( -type f -o -type l -o -type d \) -printf '%y %m %p %l\n' | LC_ALL=C sort ) \
      > "$OUT_DIR/stagedfs-inventory-${MODEL}-${VARIANT}.txt"
  ( cd "$FS" && find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum ) \
      > "$OUT_DIR/stagedfs-hashes-${MODEL}-${VARIANT}.txt"
  FS_DIGEST="$(cat "$OUT_DIR/stagedfs-inventory-${MODEL}-${VARIANT}.txt" \
                   "$OUT_DIR/stagedfs-hashes-${MODEL}-${VARIANT}.txt" | sha256sum | cut -d' ' -f1)"
  echo "   staged-fs digest: $FS_DIGEST"
  echo "STAGED_FS_DIGEST=$FS_DIGEST" >> "$OUT_DIR/source-${MODEL}-${VARIANT}.env"
else
  echo "::warning::staged rootfs not found at $FS -- no staged-fs digest"
  FS_DIGEST="(unavailable)"
fi

# --- binary reproducibility comparison vs the published release --------------
# Informational, NOT a gate: a raw .pkgtb hash match would mean bit-identical
# reproduction (squashfs timestamps make that unlikely); a mismatch alone proves
# nothing. The staged-fs digest above is the meaningful comparison.
_ph repro-compare
hr; echo " Reproducibility comparison"; hr
# releases/ uses short model dirs: BE96U, BE86U, BE88U, BE98, BE98Pro
REL_DIR="$REPO_DIR/releases/$(echo "$MODEL" | sed 's/^GT-BE98_PRO$/BE98Pro/; s/^BQ16_PRO$/BQ16Pro/; s/^RT-//; s/^GT-//')"
REF="$REL_DIR/$(basename "$REL_DIR")-REAPER-${SHORT_VER}/SHA256SUMS-${MODEL}-${VER}.txt"
REPRO="not-compared"
if [ -f "$REF" ]; then
  WANT="$(awk -v f="$IMG_NAME" '$2==f {print $1}' "$REF")"
  if [ -z "$WANT" ]; then
    echo "   published sums exist for $SHORT_VER but list no $IMG_NAME"
    REPRO="no-reference-entry"
  elif [ "$WANT" = "$IMG_SHA" ]; then
    echo "   [BIT-IDENTICAL] $IMG_NAME matches the published $SHORT_VER release"
    REPRO="bit-identical"
  else
    echo "   [DIFFERS] $IMG_NAME"
    echo "     published $WANT"
    echo "     this build $IMG_SHA"
    echo "     Expected: .pkgtb squashfs embeds build timestamps. Compare the"
    echo "     staged-fs digest against a local build to check CONTENT equality."
    REPRO="differs-from-published"
  fi
else
  echo "   no published SHA256SUMS for $SHORT_VER at $REF -- nothing to compare"
  REPRO="no-published-release"
fi
echo "REPRODUCIBILITY=$REPRO" >> "$OUT_DIR/source-${MODEL}-${VARIANT}.env"

# --- human-readable provenance ----------------------------------------------
{
  echo "Reaper firmware -- GitHub Actions clean-room build"
  echo
  echo "Model:              $MODEL"
  echo "Variant:            $VARIANT"
  echo "Reaper version:     $VER"
  echo
  echo "Upstream repo:      $UPSTREAM_REPO"
  echo "Upstream tag:       $BASE_TAG"
  echo "Upstream commit:    $ACTUAL_BASE"
  echo "Patch repo commit:  $(git -C "$REPO_DIR" rev-parse HEAD 2>/dev/null || echo unknown)"
  echo "Patches applied:    $PATCH_COUNT"
  echo "Patched HEAD:       $SOURCE_COMMIT"
  echo "release/src/router: $ROUTER_TREE"
  echo "post-overlay router: $MODEL_TREE"
  echo "release/src-rt:     $SRC_RT_TREE"
  echo "Toolchain commit:   $TOOLCHAIN_COMMIT"
  echo "Build environment:  Ubuntu 20.04 container, user reaper (uid 1001)"
  echo
  echo "Image SHA-256:"
  echo "  $IMG_SHA  $IMG_NAME"
  echo "Staged-fs digest:   $FS_DIGEST"
  echo "Vs published:       $REPRO"
} > "$OUT_DIR/build-provenance-${MODEL}-${VARIANT}.txt"
cat "$OUT_DIR/build-provenance-${MODEL}-${VARIANT}.txt"

_ph_summary
hr; echo " Done"; hr
ls -lh "$OUT_DIR"
