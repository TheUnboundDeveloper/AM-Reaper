#!/bin/bash
# ============================================================================
# reaper_verify.sh  --  deep post-build QA gate for Reaper firmware
# ----------------------------------------------------------------------------
# Inspects the STAGED rootfs + the packed image and fails loudly on the classes
# of defect that shipped undetected in v1.8.6 (Samba flag miss, mispackaged /
# stale www, missing shared libs, wrong-model identity, MCP/noMCP leakage).
#
# Usage:  reaper_verify.sh MODEL VARIANT VERSION [FS_DIR] [IMAGE]
#   MODEL    e.g. RT-BE86U | RT-BE96U | RT-BE88U | GT-BE98 | GT-BE98_PRO
#   VARIANT  MCP | noMCP
#   VERSION  e.g. Reaper_v1.8.6
#   FS_DIR   staged rootfs (default: targets/96813GW/fs)
#   IMAGE    packed pkgtb   (default: derived nand main image in target dir)
#
# Exit: 0 = all checks PASS (WARN allowed), non-zero = one or more FAIL.
# Prints one line per check: [PASS]/[FAIL]/[WARN] <check> -- <detail>
# ============================================================================

case "${1:-}" in
  -h|--help) sed -n "2,18 p" "$0" | sed "s/^# \?//"; exit 0 ;;
esac
set -u
MODEL="${1:?MODEL}"; VARIANT="${2:?VARIANT}"; VERSION="${3:?VERSION}"
# REAPER_TREE / REAPER_TDIR let a sibling that builds in a worktree and/or to a
# different target profile be verified in place. Defaults keep the 5 canon-tree
# models (96813GW) unchanged; RT-BE92U sets REAPER_TREE=/home/reaper/port/rt-be92u
# and REAPER_TDIR=.../targets/96765GW (build_be92u.sh exports both).
R=${REAPER_TREE:-/home/reaper/asuswrt-be96u}
P=$R/release/src-rt-5.04behnd.4916
TDIR=${REAPER_TDIR:-$P/targets/96813GW}
FS="${4:-$TDIR/fs}"
tag=""; [ "$VARIANT" = "noMCP" ] && tag="_noMCP"
# the firmware series in the image name comes from the tree (SERIALNO 102.10 -> 3006_102.10)
FWSER="3006_$(sed -n 's/^SERIALNO=//p' "$R/release/src-rt/version.conf" 2>/dev/null | head -1)"
IMAGE="${5:-$TDIR/${MODEL}_${FWSER}_${VERSION}${tag}_nand_squashfs.pkgtb}"
RCONF="$R/release/src/router/.config"

FAILN=0; WARNN=0; PASSN=0
pass(){ echo "[PASS] $1 -- $2"; PASSN=$((PASSN+1)); }
warn(){ echo "[WARN] $1 -- $2"; WARNN=$((WARNN+1)); }
fail(){ echo "[FAIL] $1 -- $2"; FAILN=$((FAILN+1)); }

echo "================ reaper_verify: $MODEL $VARIANT $VERSION ================"
echo "fs=$FS"
echo "image=$IMAGE"
[ -d "$FS" ] || { fail "staged-fs" "missing dir $FS"; echo "ABORT"; exit 2; }

READELF=$(command -v readelf || echo readelf)

# ---- 1. core binaries present + non-empty + ARM ELF ------------------------
check_elf(){ # $1 path-in-fs  $2 label  $3 required(1/0)
  local f="$FS/$1"
  if [ ! -e "$f" ]; then
    [ "$3" = 1 ] && fail "bin:$2" "MISSING $1" || warn "bin:$2" "absent $1"
    return
  fi
  [ -s "$f" ] || { fail "bin:$2" "zero-size $1"; return; }
  local m; m=$($READELF -h "$f" 2>/dev/null | awk -F: '/Machine:/{print $2}' | xargs)
  case "$m" in
    *ARM*) pass "bin:$2" "$1 ($(stat -c%s "$f")B, $m)";;
    "")    warn "bin:$2" "not ELF? $1";;
    *)     fail "bin:$2" "wrong arch $m for $1";;
  esac
}
check_elf usr/sbin/httpd httpd 1
check_elf usr/sbin/smbd  smbd  1
check_elf usr/sbin/nmbd  nmbd  1
check_elf usr/sbin/wl     wl    0

# ---- 2. httpd shared-lib link closure (every NEEDED .so exists in rootfs) --
if [ -e "$FS/usr/sbin/httpd" ]; then
  miss=""
  for so in $($READELF -d "$FS/usr/sbin/httpd" 2>/dev/null | awk -F'[][]' '/NEEDED/{print $2}'); do
    found=$(find "$FS"/lib "$FS"/usr/lib -name "$so" 2>/dev/null | head -1)
    [ -z "$found" ] && miss="$miss $so"
  done
  if [ -n "$miss" ]; then fail "httpd-link" "missing NEEDED libs:$miss"
  else pass "httpd-link" "all NEEDED libs resolve in rootfs"; fi
fi

# ---- 3. Samba flag <-> staged binaries consistency -------------------------
CFG_S4=$(grep -c '^RTCONFIG_SAMBA4=y' "$RCONF" 2>/dev/null)
CFG_S36=$(grep -c '^RTCONFIG_SAMBA36X=y' "$RCONF" 2>/dev/null)
S4LIBS=$(find "$FS"/usr/lib/samba -name '*-samba4.so' 2>/dev/null | head -1)
ICONV=$(find "$FS"/usr/lib -name 'libiconv*' 2>/dev/null | head -1)
if [ "${CFG_S4:-0}" -ge 1 ]; then
  [ -n "$S4LIBS" ] && pass "samba" "SAMBA4 config + samba4 libs staged" || fail "samba" "SAMBA4 in .config but NO *-samba4.so staged"
  [ -z "$ICONV" ] && pass "samba-iconv" "no libiconv (correct for SAMBA4)" || warn "samba-iconv" "libiconv present under SAMBA4: $ICONV"
elif [ "${CFG_S36:-0}" -ge 1 ]; then
  fail "samba" "built SAMBA36X (old Samba 3.6.x) -- expected SAMBA4 for Reaper parity"
else
  warn "samba" "neither SAMBA4 nor SAMBA36X set in .config (check)"
fi

# ---- 3b. smbd link closure -- catches the v2.0.0 bug: samba4 private libs live
#          in /usr/lib/samba (non-default path) and smbd carries no RUNPATH, so they
#          are only reachable because reaper adds /usr/lib/samba to /etc/ld.so.conf.
#          Verify BOTH that every NEEDED lib is staged AND that the dir is registered.
if [ -e "$FS/usr/sbin/smbd" ]; then
  miss=""
  for so in $($READELF -d "$FS/usr/sbin/smbd" 2>/dev/null | awk -F'[][]' '/NEEDED/{print $2}'); do
    found=$(find "$FS"/lib "$FS"/usr/lib "$FS"/usr/lib/samba -name "$so" 2>/dev/null | head -1)
    [ -z "$found" ] && miss="$miss $so"
  done
  reg=0; grep -qx '/usr/lib/samba' "$FS"/rom/etc/ld.so.conf 2>/dev/null && reg=1
  if [ -n "$miss" ]; then fail "smbd-link" "missing NEEDED libs:$miss"
  elif [ "$reg" != 1 ]; then fail "smbd-link" "libs staged but /usr/lib/samba NOT in ld.so.conf -- smbd cannot load them at runtime (v2.0.0 regression)"
  else pass "smbd-link" "all NEEDED libs resolve + /usr/lib/samba registered in ld.so.conf"; fi
fi

# ---- 4. MCP / noMCP correctness --------------------------------------------
RMCPD=$(find "$FS" -name rmcpd 2>/dev/null | head -1)
ADV=$(find "$FS"/www -name 'Reaper_Advisor.asp' 2>/dev/null | head -1)
if [ "$VARIANT" = "noMCP" ]; then
  { [ -z "$RMCPD" ] && [ -z "$ADV" ]; } && pass "mcp" "noMCP: no rmcpd / Reaper_Advisor.asp (clean)" \
    || fail "mcp" "noMCP but MCP artifacts present: ${RMCPD:-} ${ADV:-}"
else
  { [ -n "$RMCPD" ] && [ -n "$ADV" ]; } && pass "mcp" "MCP: rmcpd + Reaper_Advisor.asp present" \
    || warn "mcp" "MCP but missing rmcpd/Advisor: rmcpd=${RMCPD:-none} adv=${ADV:-none}"
fi

# ---- 5. www presence + integrity (build transforms www; no source-sha) -----
# NOTE: the build post-processes .asp during packing (packed != git source),
# so a source sha-compare gives false positives. Check presence, non-trivial
# size, and expected content markers (survive the transform) instead.
# 2026-10-24 (page review): Advanced_VPNStatus.asp no longer ships (Reaper_VPNStatus.asp replaces it)
# 2026-11-26 (REAPER-CUT8, stage 5): index.asp no longer ships; the shell takes its place in the list
critical="reaper_shell.asp Main_ReaperDash.asp Reaper_VPNStatus.asp Reaper_Warden.asp"
missp=""; smallp=""
for w in $critical; do
  f="$FS/www/$w"
  [ -e "$f" ] || { missp="$missp $w"; continue; }
  [ "$(stat -c%s "$f" 2>/dev/null || echo 0)" -lt 200 ] && smallp="$smallp $w"
done
[ -z "$missp" ] && pass "www-present" "critical pages present" || fail "www-present" "missing:$missp"
[ -z "$smallp" ] && pass "www-size" "critical pages non-trivial size" || fail "www-size" "truncated/empty:$smallp"
if grep -qa "VPN" "$FS/www/Reaper_VPNStatus.asp" 2>/dev/null && grep -qai "warden" "$FS/www/Reaper_Warden.asp" 2>/dev/null; then
  pass "www-marker" "key pages contain expected content"
else warn "www-marker" "expected content markers missing (inspect pages)"; fi

# ---- 6. i18n dict lockstep (token counts equal across languages) -----------
DDIR=""
for d in "$FS/www/dict" "$FS/www"; do [ -d "$d" ] && ls "$d"/*.dict >/dev/null 2>&1 && { DDIR="$d"; break; }; done
if [ -n "$DDIR" ]; then
  counts=$(for f in "$DDIR"/*.dict; do wc -l < "$f" 2>/dev/null; done | sort -un | tr '\n' ' ')
  n=$(echo "$counts" | wc -w)
  [ "$n" -le 1 ] && pass "i18n-dict" "all dicts lockstep ($counts lines)" || warn "i18n-dict" "dict LINE counts DIFFER across langs: $counts"
else
  warn "i18n-dict" "no *.dict found under www (mechanism may differ)"
fi

# ---- 7. model identity in the packed image ---------------------------------
if [ -f "$IMAGE" ]; then
  # authoritative identity = the FIT description (u-boot image tree), not raw
  # strings (the shared CLM board-table + model.c enum list every model).
  fitmodel=$(dumpimage -l "$IMAGE" 2>/dev/null | grep -iE 'FIT description' | head -1 | sed -E 's/.*:[[:space:]]*//' | xargs)
  if [ -n "$fitmodel" ]; then
    [ "$fitmodel" = "$MODEL" ] && pass "model-id" "FIT description=$fitmodel matches target" \
      || fail "model-id" "FIT description=$fitmodel != target $MODEL (WRONG-MODEL BUILD)"
  else warn "model-id" "could not read FIT description from image"; fi
else
  warn "image" "packed image not found: $IMAGE"
fi

# ---- 8. model-branded header banner (model-UNIQUE filename) matches model ---
# Post-v1.8.6: each model has its own banner filename (clobber-proof). Verify
# the right file, right content, and NO stale REAPER1.png / foreign banner.
case "$MODEL" in
  RT-BE96U)    want_ban=15323d929359dea616802a5fa078f916f0f917e04ee0599a1dd214592edaf19b; ban_file=RT-96U_REAPER_Header.webp;;
  RT-BE86U)    want_ban=d9759e7076710ebe4a73f5c49c4252763767283faad563020a3b5850de186612; ban_file=RT-BE86U_REAPER_Header.webp;;
  RT-BE88U)    want_ban=fe25ef15f13a380144c30ece332433f98f898faecfe304cfd7478d22c2ed96de; ban_file=RT-BE88U_REAPER_Header.webp;;
  GT-BE98)     want_ban=7686cf255d5afb5e0555a5b1a3138cd9c7a2c9435569f005ded86f3b543f5442; ban_file=GT-BE98_REAPER_Header.webp;;
  GT-BE98_PRO) want_ban=2dc8e92d1e784d9245a22f9b9a6acc95f48dcba8168cc6747127385dfd9ac3c4; ban_file=GT-BE98P_REAPER_Header.webp;;
  RT-BE92U)    want_ban=d93c4c446a211813496423703a2e1ee0c4c793f00c529a64ee408d4b626028c7; ban_file=RT-BE92U_REAPER_Header.webp;;
  GT-BE19000)  want_ban=958786b2aa6c69dd7e6dc152a7febadd4ba95d10b1f1eb549565b70c72888e24; ban_file=GT-BE19000_REAPER_Header.webp;;
  BQ16)        want_ban=787c16dd53be58891bd0cd5685a7214f79094b1c1dcb8d0151ba5d391bb3c9e6; ban_file=BE25000_REAPER_Header.webp;;   # the ZenWiFi BQ16's art is named by its class, BE25000 (owner, 2026-10-01)
  BQ16_PRO)    want_ban=787c16dd53be58891bd0cd5685a7214f79094b1c1dcb8d0151ba5d391bb3c9e6; ban_file=BE30000_REAPER_Header.webp;;   # PLACEHOLDER = the BQ16's art under the Pro's stem (2026-10-04); re-checksum when the owner's Pro art lands
  *)           want_ban=""; ban_file="";;
esac
BAN="$FS/www/images/$ban_file"
if [ -n "$want_ban" ] && [ -f "$BAN" ]; then
  got_ban=$(sha256sum "$BAN" 2>/dev/null | cut -d' ' -f1)
  [ "$got_ban" = "$want_ban" ] && pass "header-banner" "$ban_file = correct $MODEL banner" \
    || fail "header-banner" "WRONG banner content for $MODEL ($ban_file got ${got_ban:0:12}, want ${want_ban:0:12})"
elif [ -n "$ban_file" ]; then fail "header-banner" "model banner $ban_file NOT staged"
else warn "header-banner" "no expected banner registered for $MODEL"; fi
# guard: no legacy shared-name file, no foreign model banner
if [ -f "$FS/www/images/REAPER1.png" ]; then fail "banner-stale" "legacy REAPER1.png still staged (rename regression)"; fi
# 2026-11-17: the headers are WebP; a header of either format under another name is foreign, and so is this
# model's own old .png (it would ship beside the new file)
foreign=$(ls "$FS"/www/images/*_REAPER_Header.png "$FS"/www/images/*_REAPER_Header.webp 2>/dev/null | grep -v "/${ban_file}\$")
if [ -n "$foreign" ]; then fail "banner-foreign" "foreign banner staged: $(echo "$foreign" | xargs -n1 basename 2>/dev/null | tr '\n' ' ')"
else pass "banner-solo" "only $MODEL banner present (no foreign/legacy)"; fi

# ---- 8b. every banner a page REFERENCES is actually staged ------------------
# The identity checks above ask "is the right banner file here, and no other?"
# They never asked "does every page point at a file that exists?". Those are
# different questions, and the gap shipped: Reaper_WiFiSetup.asp (the v3.1.0
# first-boot Wi-Fi page) was never added to the port tool's or the overlay
# gate's list of banner-referencing pages, so on every sibling it kept naming
# canon's RT-96U animated header - a file the sibling overlay deliberately
# removes. A dangling <img> on the first screen a new owner sees, on five
# models, across v3.1.0 to v3.1.2, and every gate green. Found 2026-09-10
# while onboarding the GT-BE19000. This check needs no list: it reads the
# references out of the staged pages themselves, so a new page cannot be
# missed the way the seventh one was.
_brefs=$(grep -rhoE '[A-Za-z0-9-]+_REAPER_Header(_anim)?\.(png|webp)' "$FS"/www/*.asp "$FS"/www/*.js 2>/dev/null | sort -u)
_bmiss=""
for _b in $_brefs; do [ -f "$FS/www/images/$_b" ] || _bmiss="$_bmiss $_b"; done
if [ -z "$_brefs" ]; then warn "banner-refs" "no staged page references a banner file - unexpected, check the www staging"
elif [ -n "$_bmiss" ]; then fail "banner-refs" "page(s) reference banner file(s) that are NOT staged:$_bmiss (dangling header image - the v3.1.0 sibling first-boot regression)"
else pass "banner-refs" "$(printf '%s\n' "$_brefs" | wc -l) referenced banner file(s), all staged"; fi

# ---- 8c. dongle firmware is actually in the image, per model -----------------
# The build copies dongle/sysdeps/$(BUILD_NAME)/<chip>/rtecdc.bin into place
# inside `if [ -f ]` and installs it inside `ifneq ($(wildcard ...),)` - both
# silent when the file is absent. A model with no sysdeps dir therefore builds
# to completion and ships with NO radio firmware and no error; on a warm canon
# tree the leftover RT-BE96U copies in dongle/bin/ mask it, so the clean room
# is where it would first show, as dead 5/6 GHz on a box nobody can reach.
# Found 2026-09-10 onboarding the GT-BE19000, whose GPL drop (like every ASUS
# drop) ships none. The expected chip set is per model, read from the pinned
# base's own sysdeps/ layout; a model not listed here gets a WARN, not a pass.
#
# Where the chip set comes from (2026-11-18, review 2026-11-17 phase 7): the
# BOARD FILES, not the folders a vendor image happens to carry. The router loads
# /rom/etc/wlan/nvram/<boardid>.nvm, and that file lists every radio with its
# device id (N:devid=); bcmdevs.h maps 0x6025-27 to BCM6717 (dongle 6717a0) and
# 0x602c-e to BCM6726 (6726b0). Read that way:
#   RT-BE96U   RT-BE96U.nvm = 3 x BCM6717 (early units), RT-BE96U_B0.nvm =
#              3 x BCM6726 (B0 units) -> BOTH folders, always.
#   GT-BE98 / GT-BE98_PRO / BQ16 / BQ16_PRO (4 radios each) and GT-BE19000
#              (3 radios): every radio of every board file is a BCM6726 ->
#              6726b0 only. src-rt/Makefile (REAPER-NO-6717A0) no longer
#              installs their 6717a0; an image that still carries it FAILS here.
#   RT-BE86U   BCM6726 5 GHz + BCM6711 2.4 GHz (run by wl.ko, no firmware file)
#   RT-BE88U   2 x BCM6726 -> 6726b0.
# History: ASUS ships 6717a0 in most vendor images, so reading folders said
# "both" for five models that have no BCM6717. On 2026-09-12 the GT-BE19000
# non-AI image's two folders against the AI image's one were read as two radio
# designs; the board files of both SKUs name the same three BCM6726 radios. The
# rule that holds: read the chip set off the EXACT SKU's board files, and never
# take a folder away from a model whose board files name its chip.
case "$MODEL" in
  RT-BE96U)                                       want_dhd="6717a0 6726b0"; nowant_dhd="";;
  GT-BE98|GT-BE98_PRO|GT-BE19000|BQ16|BQ16_PRO)   want_dhd="6726b0"; nowant_dhd="6717a0";;
  RT-BE86U|RT-BE88U)                              want_dhd="6726b0"; nowant_dhd="";;
  *)                                              want_dhd=""; nowant_dhd="";;
esac
for _c in $nowant_dhd; do
  if [ -e "$FS/rom/etc/wlan/dhd/$_c" ]; then
    fail "dongle-fw-unused" "rom/etc/wlan/dhd/$_c is staged for $MODEL, whose board files name no radio of that chip (REAPER-NO-6717A0 in src-rt/Makefile not applied, or a stale dongle/bin/$_c)"
  else
    pass "dongle-fw-unused" "no $_c firmware staged for $MODEL (its board files name no radio of that chip)"
  fi
done
if [ -n "$want_dhd" ]; then
  _dmiss=""
  for _c in $want_dhd; do
    [ -s "$FS/rom/etc/wlan/dhd/$_c/release/rtecdc.bin" ] || _dmiss="$_dmiss $_c"
  done
  [ -z "$_dmiss" ] && pass "dongle-fw" "rtecdc.bin staged for every expected chip ($want_dhd)" \
    || fail "dongle-fw" "NO dongle firmware staged for chip(s):$_dmiss - the radios on those chips will not come up (missing dongle/sysdeps/$MODEL/?)"
else
  warn "dongle-fw" "no expected dongle chip set registered for $MODEL - add it to reaper_verify 8c"
fi

# ---- 8d. every dongle blob names the model it is being installed into -------
# 8c only proves a file is present; it said PASS on the GT-BE19000 image whose
# 6726b0 came from the GT-BE19000AI tree - a blob that answers "GT-BE19000AI".
# Presence is not identity, and the wrong radio firmware is not a dead radio
# but a locked-out router (ASUS: recovery tool or manual reflash). Owner's
# rule 2026-09-12: the wifi drivers must always express the model they are
# being installed in. EVERY staged rtecdc.bin is judged, not only the chips 8c
# expects, so a stray blob for a chip this model does not have is caught too.
# The model->name table (GT-BE98 Pro says "GT-BE98 PRO") lives in
# reaper_dongle_id.sh, shared with the two pre-build gates.
_did="$(dirname "${BASH_SOURCE[0]}")/reaper_dongle_id.sh"
_dblobs=$(ls "$FS"/rom/etc/wlan/dhd/*/release/rtecdc.bin 2>/dev/null)
if [ ! -f "$_did" ]; then
  fail "dongle-model" "reaper_dongle_id.sh not deployed next to reaper_verify - identity unchecked"
elif [ -z "$_dblobs" ]; then
  fail "dongle-model" "no rtecdc.bin staged anywhere under rom/etc/wlan/dhd/ - the image has no radio firmware"
else
  _dout=$(bash "$_did" "$MODEL" $_dblobs 2>&1); _drc=$?
  echo "$_dout" | sed 's/^/    /'
  if [ "$_drc" -eq 0 ]; then
    pass "dongle-model" "every staged dongle blob names this model ($(echo "$_dblobs" | wc -l) blob(s))"
  else
    fail "dongle-model" "dongle firmware built for ANOTHER model is staged - see [dongle-id] lines; the wrong radio firmware locks the router out"
  fi
fi

# ---- 8e. Broadcom's radio power-cycle helper is NOT in the image (2026-12-11) ----
# wifi_dsps.sh is in no published image (REAPER-WIFI-DSPS). It runs, as root, files it finds under
# fixed names in /tmp, and it is started before any radio operation once two such files exist: a
# process that is not root became root at the next Wi-Fi restart. The crash recovery it was installed for never
# used it (after a crash it is handed a wrong radio name; the driver reload recovers the radio as before).
# The owner's decision of 2026-12-11: not shipped, on every model. A staged copy = the install block is back, or a
# platform archive brought the file.
if [ -e "$FS/usr/sbin/wifi_dsps.sh" ] || [ -e "$FS/sbin/wifi_dsps.sh" ] || [ -e "$FS/bin/wifi_dsps.sh" ]; then
  fail "dsps-helper" "wifi_dsps.sh is staged - Broadcom's radio power-cycle helper must not ship (it runs files from /tmp as root; targets/buildFS REAPER-WIFI-DSPS-OUT)"
else
  pass "dsps-helper" "no wifi_dsps.sh staged (the radio power-cycle helper is not shipped)"
fi

# ---- 9. shared-code parity vs canon (the /sysdep/ lesson, 2026-08-05) ------
# Every SHARED file must match canon (be96u-only) at build time; per-model
# overlay files are skipped and the four banner-ref pages compare with the
# model banner filename normalized. Classifier = _port_protect.sh (the SAME
# rules the port uses -- if they disagree, gaps ship silently).
if [ -f /home/reaper/reaper_build/_port_protect.sh ]; then
  . /home/reaper/reaper_build/_port_protect.sh
  # canon ref overridable (a build from a feature branch of canon, e.g. be96u-unify, checks against it)
  CANON_REF=${REAPER_CANON_REF:-be96u-only}
  if git -C "$R" rev-parse --verify -q "$CANON_REF" >/dev/null 2>&1; then
    HEADB=$(git -C "$R" rev-parse --abbrev-ref HEAD 2>/dev/null)
    if [ "$HEADB" = "$CANON_REF" ]; then
      pass "shared-parity" "build branch IS canon ($CANON_REF)"
    else
      plist=$(cd "$R" && pp_parity_check "$CANON_REF" HEAD)
      if [ -z "$plist" ]; then
        pass "shared-parity" "0 unsynced shared files vs canon $(git -C "$R" rev-parse --short "$CANON_REF")"
      else
        echo "$plist" | sed 's/^/    /'
        fail "shared-parity" "shared files differ from canon (PORT GAP) -- see list"
      fi
    fi
  else warn "shared-parity" "no local canon ref $CANON_REF"; fi
else warn "shared-parity" "_port_protect.sh not deployed -- parity unchecked"; fi

# ---- 10. rung-critical patch markers in the STAGED image -------------------
# verify_markers.txt lines: <staged-path>|<literal>|<min>  or  <staged-path>|!<literal>
# with an optional 4th field naming the only variant the line applies to
# (<staged-path>|<literal>|<min>|MCP) - an MCP-only artifact is absent from noMCP by design,
# and an optional 5th field naming the build flag the line needs
# (<staged-path>|<literal>|<min>||RTCONFIG_COOVACHILLI) - the line is checked only when the
# build .config has that flag =y. A model whose stock target.mak leaves a feature out (BQ16 and
# BQ16 Pro have no CAPTIVE_PORTAL) has no binary or code to check (v3.7.6 CI, 2026-11-12).
# One line per field-critical fix -> every model/variant image PROVES it ships.
MARKF=/home/reaper/reaper_build/verify_markers.txt
if [ -f "$MARKF" ]; then
  mfail=0; mnum=0; mskip=0
  while IFS='|' read -r mpath mpat mmin mvar mcfg; do
    case "$mpath" in ''|'#'*) continue;; esac
    case "$mvar" in
      ''|"$VARIANT") ;;
      MCP|noMCP) continue;;
      *) fail "patch-marker" "$mpath: unknown variant field '$mvar'"; mfail=1; continue;;
    esac
    case "$mcfg" in
      '') ;;
      RTCONFIG_*[!A-Z0-9_]*|RTCONFIG_)
         fail "patch-marker" "$mpath: bad build-flag field '$mcfg'"; mfail=1; continue;;
      RTCONFIG_*)
         if [ ! -r "$RCONF" ]; then
           fail "patch-marker" "$mpath: needs $mcfg but the build config $RCONF is unreadable"; mfail=1; continue
         fi
         grep -q "^$mcfg=y\$" "$RCONF" || { mskip=$((mskip+1)); continue; };;
      *) fail "patch-marker" "$mpath: bad build-flag field '$mcfg'"; mfail=1; continue;;
    esac
    mnum=$((mnum+1))
    tgt="$FS/$mpath"
    if [ ! -f "$tgt" ]; then fail "patch-marker" "$mpath MISSING from staged fs"; mfail=1; continue; fi
    case "$mpat" in
      '!'*) c=$(grep -aFc -- "${mpat#!}" "$tgt" 2>/dev/null); c=${c:-0}
            [ "$c" -eq 0 ] || { fail "patch-marker" "$mpath: FORBIDDEN '${mpat#!}' present x$c"; mfail=1; };;
      *)    c=$(grep -aFc -- "$mpat" "$tgt" 2>/dev/null); c=${c:-0}
            [ "$c" -ge "${mmin:-1}" ] || { fail "patch-marker" "$mpath: '$mpat' x$c < ${mmin:-1}"; mfail=1; };;
    esac
  done < "$MARKF"
  [ "$mfail" = 0 ] && pass "patch-markers" "$mnum marker rules hold in the staged fs ($mskip not built for this model)"
else
  warn "patch-markers" "verify_markers.txt missing -- no rung markers checked"
fi

# ---- 17. de-cloud: no ASUS-CDN REQUEST may ship (backlog [P3], 2026-08-11) --
# The v2.3.3 sweep removed every browser->ASUS request from the files that ship
# on this model. What it could not do is stop a FUTURE model from reintroducing
# them: www/Makefile copies sysdep/FUNCTION/{ROG_UI,TUF_UI,UI4,GS_UI} over the
# staged www whenever the matching RTCONFIG flag is y, and those overlays still
# carry ~133 ASUS URLs. No model in this tree sets those flags today - so rather
# than sweep dead source, this gate FAILS THE BUILD the moment such a reference
# reaches the staged www in a request-shaped position.
# Deliberately NOT flagged: plain href / openLink / window.open links to ASUS
# support pages. Those are user-initiated navigation, not a silent callback, and
# the shipped stock pages carry ~170 of them.
decloud_hits=$(grep -rlnE \
  "(fetch\(|XMLHttpRequest|\.ajax\(|getJSON\(|new Image\(|\.src[[:space:]]*=|<script[^>]+src=|<img[^>]+src=|<link[^>]+href=).*https?://[a-z0-9.-]*(asus|dlcdnet)" \
  "$FS/www" 2>/dev/null | head -20)
if [ -n "$decloud_hits" ]; then
  echo "$decloud_hits" | sed 's/^/    /'
  fail "de-cloud" "staged www makes an ASUS-CDN request (files above)"
else
  pass "de-cloud" "no ASUS-CDN request in the staged www"
fi

# ---- summary ---------------------------------------------------------------
echo "------------------------------------------------------------"
# ---- 16. i18n quote-context safety (reaper-ui rule 29) ---------------------
if out=$(python3 /home/reaper/reaper_build/reaper_langcheck.py "$FS/www" 2>&1); then
  pass "i18n-quote" "no language can break a JS string in reaper www ($(echo "$out" | tail -1))"
else
  echo "$out" | sed 's/^/    /'
  fail "i18n-quote" "dict token embedded in a breakable JS string context (see above)"
fi

# ---- 16b. dictionary tokens resolve (REAPER-CUT8-DICT, 2026-11-27) ----------
# The www install drops from the staged packs the keys only removed stock pages named (router/tools/
# reaper_dict_prune.py, list reaper_dict_prune.txt). This re-checks the finished image: the 25 packs are lockstep
# and every <#token#> a shipped page, script or stylesheet names resolves to a non-empty string in every language pack - on the named
# (102.10) and the renumbered, line-indexed (102.8) packs alike. A token that resolves to nothing prints nothing.
_DSDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DICTCHK="$_DSDIR/reaper_dictcheck.py"
[ -f "$DICTCHK" ] || DICTCHK=/home/reaper/reaper_build/reaper_dictcheck.py
if [ ! -f "$DICTCHK" ]; then
  warn "dict-tokens" "reaper_dictcheck.py not found - check skipped"
elif out=$(python3 "$DICTCHK" "$FS/www" 2>&1); then
  pass "dict-tokens" "$(echo "$out" | tail -1)"
else
  echo "$out" | sed 's/^/    /'
  fail "dict-tokens" "a page names a dictionary key the staged packs do not carry, or the packs are not lockstep (see above)"
fi

# ---- 19. CSRF gate <-> caller coherence (reaper_csrfcheck.py) --------------
# The v2.8.3 defect this was written for: reaper_conn.cgi gained an http_id gate
# in a security rung, Reaper_Conn.asp's poll was never updated, and the Flow
# Explorer showed "no active flows" forever. A green build cannot see it - both
# halves are correct on their own, only the pairing is wrong. Reads which
# handlers gate (and which actions they exempt) straight out of web.c, so the
# allowlist cannot drift from the C.
# Locate the checker next to THIS script, so a lean/CI checkout runs its own
# copy rather than reaching into /home/reaper (which does not exist there).
_SDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CSRFCHK="$_SDIR/reaper_csrfcheck.py"
[ -f "$CSRFCHK" ] || CSRFCHK=/home/reaper/reaper_build/reaper_csrfcheck.py
WEBC="$R/release/src/router/httpd/web.c"
if [ ! -f "$CSRFCHK" ]; then
  warn "csrf-callers" "reaper_csrfcheck.py not found - check skipped"
elif [ ! -f "$WEBC" ]; then
  warn "csrf-callers" "no web.c at $WEBC - check skipped"
elif out=$(python3 "$CSRFCHK" "$FS/www" "$WEBC" 2>&1); then
  pass "csrf-callers" "every gated Reaper CGI has callers that send the token ($(echo "$out" | tail -1))"
else
  echo "$out" | sed 's/^/    /'
  fail "csrf-callers" "a www page calls a CSRF-gated Reaper CGI without http_id (see above)"
fi

# ---- 18. provenance stamp: the About page's patch count must be REAL -------
# Stamping is deliberately non-fatal, and for three releases nothing downstream
# ever looked at the result - so a stale 465 shipped through v2.5.8, a dash in
# v2.7.6, and a wrong figure again in v2.7.7. This is that look. It catches an
# empty/non-numeric count, a count that disagrees with the tree being built, and
# a provenance file left over from an earlier rung (it is gitignored, so it
# survives in the tree and would otherwise ship a previous version's figures).
PROV="$FS/www/reaper_provenance.js"
if [ ! -f "$PROV" ]; then
  fail "provenance-stamp" "no www/reaper_provenance.js in the staged fs"
else
  # staged www is minified - read values by regex, never by line shape
  _pv=$(tr -d '\r' < "$PROV" | grep -oE 'patches:[[:space:]]*"[^"]*"' | sed 's/.*"\(.*\)"/\1/')
  _vv=$(tr -d '\r' < "$PROV" | grep -oE 'version:[[:space:]]*"[^"]*"' | sed 's/.*"\(.*\)"/\1/')
  _want_v="${VERSION#Reaper_}"
  _pcs="$(dirname "${BASH_SOURCE[0]}")/patch_count.sh"
  if ! printf '%s' "$_pv" | grep -qE '^[0-9]+$'; then
    fail "provenance-stamp" "patch count is '${_pv:-<empty>}' -- About page shows a dash"
  elif [ "$_vv" != "$_want_v" ]; then
    fail "provenance-stamp" "stamped version '$_vv' != build version '$_want_v' (stale provenance file)"
  elif [ -f "$_pcs" ]; then
    _tc=$(bash "$_pcs" "$R" 2>/dev/null)
    if [ -n "$_tc" ] && [ "$_tc" != "$_pv" ]; then
      fail "provenance-stamp" "stamped $_pv patches, tree has $_tc"
    else
      # From v3.1.0 this figure is legitimately ONE higher than the published
      # series: the OpenSSL 3.5 source drop is a real commit that ships as
      # overlays/openssl-3.5-source.tar.gz and so emits no .patch file. Two
      # numbers with no explanation get re-questioned every time someone reads
      # the log against patches/, so state the arithmetic here. --exported is
      # absent on an older synced engine copy, which just falls back to the
      # plain line.
      _xc=$(bash "$_pcs" "$R" --exported 2>/dev/null)
      if printf '%s' "$_xc" | grep -qE '^[0-9]+$' && [ "$_xc" -ne "$_pv" ] 2>/dev/null; then
        pass "provenance-stamp" "$_pv patches, version $_vv ($_xc in the published series + $((_pv - _xc)) shipping as an overlays/ archive)"
      else
        pass "provenance-stamp" "$_pv patches, version $_vv"
      fi
    fi
  else
    warn "provenance-stamp" "$_pv patches, version $_vv (patch_count.sh absent, count not cross-checked)"
  fi
fi

# ---- 21. dynamic symbol resolution (check_symbols.sh) ----------------------
# httpd-link (check 5) asks "do the NEEDED libraries exist?". It does NOT ask
# "do the symbols inside them exist?". v3.0.3 shipped because of that gap: the
# OpenSSL 1.1 SONAME was replaced by a 143-symbol compat shim under a hostapd
# that needs 338, so 6 GHz WPA3-SAE called a missing EC function and hostapd
# restart-looped 41 times. Every library resolved; the gate passed.
_cks="$(dirname "${BASH_SOURCE[0]}")/check_symbols.sh"
if [ -f "$_cks" ]; then
  if _cksout=$(bash "$_cks" "$FS" 2>&1); then
    pass "check-symbols" "$(echo "$_cksout" | tail -1)"
  else
    echo "$_cksout" | sed 's/^/        /'
    fail "check-symbols" "unresolved dynamic symbols in the staged fs"
  fi
else
  warn "check-symbols" "check_symbols.sh absent -- symbol resolution not checked"
fi

# ---- 22. who may still link the OpenSSL 1.1 SONAME (check_ossl_consumers.sh) -
# check 21 proves every consumer RESOLVES. It cannot see a consumer that was
# never relinked after a library swap: with a compat shim of the old name
# present, the stale binary resolves through the shim and 21 is satisfied.
# That was the v3.0.3 hostapd exactly (compiled 2026-07-27, never relinked).
# This check names the only binaries allowed to depend on the 1.1 SONAME in an
# OpenSSL 3.x image -- closed prebuilts and their hosts, per
# openssl11-consumers.txt -- and fails on anything else; hostapd and the other
# must3 entries must name libcrypto.so.3 outright. Inert on a 1.1 image.
_cko="$(dirname "${BASH_SOURCE[0]}")/check_ossl_consumers.sh"
_ckl="$(dirname "${BASH_SOURCE[0]}")/openssl11-consumers.txt"
if [ -f "$_cko" ]; then
  if _ckoout=$(bash "$_cko" "$FS" "$_ckl" 2>&1); then
    pass "ossl-consumers" "$(echo "$_ckoout" | tail -1)"
  else
    echo "$_ckoout" | sed 's/^/        /'
    fail "ossl-consumers" "a binary depends on the OpenSSL 1.1 SONAME that must not (stale link) -- see above"
  fi
else
  warn "ossl-consumers" "check_ossl_consumers.sh absent -- 1.1-SONAME consumers not checked"
fi

# ---- 22b. every program names the OpenSSL release the image ships (2026-11-14) ---
# REAPER-OSSL-TEXT-BEGIN
# A program compiled under one OpenSSL 3 release and never recompiled after the tree moved to the next still
# carries the old release text (wpa_supplicant said 3.5.8 in local images for six weeks after the tree went to
# 3.5.9: its makefiles do not depend on the OpenSSL headers, and a clean CI tree never shows it). Each staged file
# that carries an "OpenSSL 3.x.y <date>" text must carry the one libcrypto.so.3 does. FAIL for the programs this
# tree compiles itself; WARN for anything else (a closed object built elsewhere may legitimately differ).
_olc="$FS/usr/lib/libcrypto.so.3"
if [ -f "$_olc" ]; then
  _ore='OpenSSL 3\.[0-9]+\.[0-9]+ [0-9]+ [A-Z][a-z]{2} [0-9]{4}'
  _owant=$(grep -a -o -E "$_ore" "$_olc" 2>/dev/null | sort -u | head -1)
  if [ -z "$_owant" ]; then
    warn "ossl-version-text" "libcrypto.so.3 carries no release text -- not checked"
  else
    _on=0; _obad=""; _oodd=""
    for _of in $(grep -rl -a -E "$_ore" "$FS/bin" "$FS/sbin" "$FS/usr/bin" "$FS/usr/sbin" "$FS/usr/lib" "$FS/lib" 2>/dev/null); do
      _on=$((_on+1))
      _ot=$(grep -a -o -E "$_ore" "$_of" | sort -u | grep -vxF -- "$_owant" | head -1)
      [ -z "$_ot" ] && continue
      case "${_of##*/}" in
        wpa_supplicant*|wpa_cli*|hostapd*|Tor|openssl|openvpn|stubby|curl|wget|lighttpd|httpd|rc|libssl.so*|libcrypto.so*)
          _obad="$_obad ${_of#$FS/}($_ot)";;
        *) _oodd="$_oodd ${_of#$FS/}($_ot)";;
      esac
    done
    if [ -n "$_obad" ]; then
      fail "ossl-version-text" "compiled under another OpenSSL release than the image ships ($_owant):$_obad -- stale objects, rebuild them"
    elif [ -n "$_oodd" ]; then
      warn "ossl-version-text" "$_on staged file(s) name an OpenSSL 3 release; not $_owant:$_oodd"
    else
      pass "ossl-version-text" "$_on staged file(s) name an OpenSSL 3 release, all $_owant"
    fi
  fi
fi
# REAPER-OSSL-TEXT-END

# ---- 23. the OpenVPN PKI chain on the staged binaries (check_ovpn_pki.sh) ---
# Two silent breaks after the OpenSSL 3.5 move, both found on routers: the
# [server] extensions on a CSR (v3.1.4) and RANDFILE=$HOME/.rnd with HOME=/
# (v3.1.5, review R16). Compile, link and symbol checks all passed both times -
# what fails is the protocol between pkitool, the config and openssl. This runs
# it: the staged pkitool + config + ARM openssl under qemu-user, with the exact
# environment libovpn's generated script exports, and requires a CA, a server
# and a client certificate that verify. Skips (WARN) where qemu-arm is absent.
_ckp="$(dirname "${BASH_SOURCE[0]}")/check_ovpn_pki.sh"
if [ -f "$_ckp" ]; then
  _ckpout=$(bash "$_ckp" "$FS" 2>&1); _ckprc=$?
  if [ "$_ckprc" = 0 ]; then
    pass "ovpn-pki" "$(echo "$_ckpout" | tail -1)"
  elif [ "$_ckprc" = 77 ]; then
    warn "ovpn-pki" "$(echo "$_ckpout" | tail -1)"
  else
    echo "$_ckpout" | sed 's/^/        /'
    fail "ovpn-pki" "the firmware's own certificate chain does not complete on the staged openssl -- see above"
  fi
else
  warn "ovpn-pki" "check_ovpn_pki.sh absent -- the OpenVPN PKI chain not exercised"
fi

# ---- 24. the port-forward emitter, executed (check_vts_emitter.py) ---------
# write_port_forwarding() in rc/firewall.c carries Reaper's charset gate and
# space-normalisation, and a field report (review R15) blamed a release for
# every forward going dark with no way to test the claim short of a router.
# The function is extracted from the real source, compiled with an nvram stub
# and run against known rule lists (the reporter's included); the DNAT lines
# must come out exactly. Source-tree check, like 20.
_cke="$(dirname "${BASH_SOURCE[0]}")/check_vts_emitter.py"
if [ ! -f "$_cke" ]; then
  warn "vts-emitter" "check_vts_emitter.py absent -- port-forward emitter not exercised"
elif [ ! -d "$R/release/src/router" ]; then
  warn "vts-emitter" "no source tree -- port-forward emitter not exercised"
else
  _ckeout=$(python3 "$_cke" "$R/release/src/router" 2>&1); _ckerc=$?
  if [ "$_ckerc" = 0 ]; then
    pass "vts-emitter" "$(echo "$_ckeout" | tail -1)"
  elif [ "$_ckerc" = 77 ]; then
    warn "vts-emitter" "$(echo "$_ckeout" | tail -1)"
  else
    echo "$_ckeout" | sed 's/^/        /'
    fail "vts-emitter" "write_port_forwarding() no longer emits the expected DNAT lines -- see above"
  fi
fi

# ---- 25. netfilter parity: what the firewall can ask for, the kernel provides -
# RT-BE88U field report (2026-09-14): the whole filter table refused at COMMIT
# over the closed blob's `-m string` / `-m u32` rules. That kernel HAD both
# built in (read out of the CI image's IKCONFIG), so the report's diagnosis was
# wrong - but the class it named is real: a kernel-config drift that drops one
# match the firewall emits refuses the table on every box, iptables-restore
# being atomic, and no build gate would have said a word. This one reads the
# match/target NAMES out of the staged binaries and scripts (the blob is linked
# into rc, so it is covered), resolves each to the kernel's own Kconfig symbols
# and requires =y or a staged .ko. Needs the kernel .config the image was built
# from, which a post-build run has; WARN, not FAIL, when it is not there.
_cknf="$(dirname "${BASH_SOURCE[0]}")/check_nf_parity.sh"
_kconf="$P/kernel/linux-4.19/.config"; _ksrc="$P/kernel/linux-4.19"
if [ ! -f "$_cknf" ]; then
  warn "nf-parity" "check_nf_parity.sh absent -- netfilter match/target parity not checked"
elif [ ! -f "$_kconf" ]; then
  warn "nf-parity" "no kernel .config at $_kconf -- netfilter match/target parity not checked"
else
  _cknfout=$(bash "$_cknf" "$FS" "$_kconf" "$_ksrc" 2>&1); _cknfrc=$?
  if [ "$_cknfrc" = 0 ]; then
    echo "$_cknfout" | grep '^  note:' | sed 's/^/        /'
    pass "nf-parity" "$(echo "$_cknfout" | tail -1)"
  else
    echo "$_cknfout" | sed 's/^/        /'
    fail "nf-parity" "the shipped firewall names a netfilter match/target the shipped kernel does not provide -- the filter table would be refused whole (see above)"
  fi
fi

# ---- 26. the firewall table walker is staged with its witness file ---------
# v3.1.7: reaper_fwsim runs at the end of every firewall apply and from rwatch
# 3g, feeds diag 14g, the Rule Status tab and the MCP. An image without the
# binary or without usr/share/reaper/witness.static loses all of that silently
# (rc's kick checks for the binary and simply does nothing). Both must be
# staged, the binary must be a target-arch ELF, and the static file must hold
# the core rows.
check_elf usr/bin/reaper_fwsim reaper_fwsim 1

# ---- host-arch: nothing built for the build host may ship in the image --------
# reaper 2026-10-05 (r11 first-boot image read): the stock router Makefile copied the
# TOOLCHAIN's own x86-64 libexpat.so into /lib of every image (197 KB no ARM process
# could load). The install line is gone; this keeps any host-architecture ELF out.
# (`file` pads the column after the colon when given many names, so the ELF word is matched past any run of blanks)
_hostelf="$(find "$FS" -type f -size +1k -exec file {} + 2>/dev/null | grep -E ':[[:space:]]*ELF' | grep -v -E 'ARM|aarch64' | sed "s|^$FS/||; s|:.*||" | head -5 | tr '\n' ' ')"
if [ -z "$_hostelf" ]; then
  pass "host-arch" "no host-architecture ELF in the staged fs"
else
  fail "host-arch" "host-architecture ELF in the image: $_hostelf"
fi

# ---- symshadow: a C-library function replaced by a vendor library ----------
# 2026-11-11 (test image _r14): libshared.so exports its own timer_create()/timer_settime(), which every program
# that loads libshared first gets instead of the C library's; that timer_create() exits on CLOCK_MONOTONIC, so httpd
# quit on its first connection. Host tests cannot see this (they link the real C library). reaper_symshadow.py
# resolves each program's imports in load order and lists every C-library name another library answers first.
# Known stock cases are in reaper_symshadow.allow. FAIL for the timer family (the _r14 class); WARN for anything else
# new, so a stock overlap first seen on a sibling model is looked at before it can block a build.
_ssdir="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
if [ -f "$_ssdir/reaper_symshadow.py" ] && command -v python3 >/dev/null 2>&1; then
  _ssout="$(REAPER_READELF="$READELF" python3 "$_ssdir/reaper_symshadow.py" "$FS" --allow "$_ssdir/reaper_symshadow.allow" 2>&1)"
  _ssnew="$(printf '%s\n' "$_ssout" | grep '^NEW ' | sed 's/  */ /g')"
  _sssum="$(printf '%s\n' "$_ssout" | tail -1)"
  if [ -z "$_ssnew" ]; then
    pass "symshadow" "$_sssum"
  elif printf '%s\n' "$_ssnew" | grep -qE '^NEW (timer_[a-z]+|clock_[a-z]+|setitimer|alarm) '; then
    printf '%s\n' "$_ssnew" | sed 's/^/          /'
    fail "symshadow" "a program calls a timer function that a vendor library replaces (see above; the _r14 httpd failure)"
  else
    printf '%s\n' "$_ssnew" | sed 's/^/          /'
    warn "symshadow" "new C-library name answered by a vendor library (see above) - check it, then add it to reaper_symshadow.allow if it is stock"
  fi
else
  warn "symshadow" "reaper_symshadow.py or python3 missing - check skipped"
fi

# ---- httpd-smoke: the image's own web server serves and survives connections ----
# 2026-11-11: _r14's httpd exited on its first connection and only the router showed it. reaper_httpd_smoke.sh runs
# the STAGED httpd with the staged libraries under qemu-user (private namespace, the staged fs as root, an in-memory
# nvram) and requests the login page, an empty connection and 5 requests in a row. Proven: _r14's httpd fails it
# (exit status 1), _r15's passes. Hosts without qemu-arm binfmt or user namespaces skip it (WARN).
if [ -f "$_ssdir/reaper_httpd_smoke.sh" ]; then
  _hsout="$(bash "$_ssdir/reaper_httpd_smoke.sh" "$FS" 2>&1)"; _hsrc=$?
  case $_hsrc in
    0)  pass "httpd-smoke" "staged httpd under qemu: login page 200, survives an empty connection and 5 requests" ;;
    77) warn "httpd-smoke" "skipped on this host: $(printf '%s\n' "$_hsout" | grep '^SKIP' | head -1)" ;;
    *)  printf '%s\n' "$_hsout" | grep -E '^(FAIL|ok  |     )' | sed 's/^/          /'
        fail "httpd-smoke" "the staged httpd does not serve or does not survive a connection (see above)" ;;
  esac
else
  warn "httpd-smoke" "reaper_httpd_smoke.sh missing - check skipped"
fi
if [ -s "$FS/usr/share/reaper/witness.static" ]; then
  _nw=$(grep -c '^[A-Z][A-Za-z0-9]*|' "$FS/usr/share/reaper/witness.static")
  if [ "$_nw" -ge 12 ] && grep -q '^A1|' "$FS/usr/share/reaper/witness.static" && grep -q '^A4|' "$FS/usr/share/reaper/witness.static"; then
    pass "fwsim" "witness.static staged with $_nw rows (A1/A4 present)"
  else
    fail "fwsim" "usr/share/reaper/witness.static is staged but incomplete ($_nw rows, A1/A4 expected)"
  fi
else
  fail "fwsim" "usr/share/reaper/witness.static missing from the staged fs -- the walker would generate no core rows"
fi

# ---- 27. the Diagnostics page and the diag script agree on the version ----
# v3.1.7 (backlog "nothing stops the Diagnostics page's version drifting from
# the script again"). The page carries a SECOND copy of the version as a plain
# literal, because it runs the diag only on click and streams the report to a
# download - there is no report text on screen at load to derive it from. That
# copy has desynced twice: v1.0.1 against a v1.3.16 script, then v1.3.18 against
# v1.3.19. The symptom is a page and the report it just generated contradicting
# each other on the same screen, which makes a user distrust both. Deriving it
# at runtime needs a new web.c action; a gate is cheaper and catches the same
# fault, so this compares the two STAGED copies - what actually ships.
_dgs=$(grep -oE 'REAPER-DIAG v[0-9]+\.[0-9]+\.[0-9]+' "$FS/usr/sbin/reaper_diag" 2>/dev/null | head -1)
_dgp=$(grep -oE 'REAPER-DIAG v[0-9]+\.[0-9]+\.[0-9]+' "$FS/www/Reaper_Diag.asp" 2>/dev/null | head -1)
if [ -z "$_dgs" ] || [ -z "$_dgp" ]; then
  fail "diag-version" "could not read the version from the staged reaper_diag (${_dgs:-missing}) or Reaper_Diag.asp (${_dgp:-missing})"
elif [ "$_dgs" = "$_dgp" ]; then
  pass "diag-version" "Diagnostics page and script agree ($_dgs)"
else
  fail "diag-version" "the Diagnostics page says '$_dgp' but the script it runs is '$_dgs' -- the page and its own report would contradict each other; re-pin the literal in www/Reaper_Diag.asp"
fi

# ---- 28b. the kernel banner names no build machine (review 2026-11-03, E-10) ----
# /proc/version and the first dmesg line read "Linux version X (user@host)" from KBUILD_BUILD_USER/HOST; unset,
# the kernel takes the build host's own user and machine name. The build library exports reaper@reaper; this
# checks the vmlinux built in this pass. The banner itself is never printed here.
_kbv="$P/kernel/linux-4.19/vmlinux"
if [ ! -f "$_kbv" ]; then
  warn "kernel-banner" "no vmlinux at $_kbv -- the kernel banner could not be checked"
else
  _kb=$(grep -ao 'Linux version [^ ]* ([^)]*)' "$_kbv" | head -1)
  case "$_kb" in
    *"(reaper@reaper)") pass "kernel-banner" "vmlinux banner names reaper@reaper (no build machine)" ;;
    *) fail "kernel-banner" "vmlinux banner does not name reaper@reaper -- KBUILD_BUILD_USER/HOST did not reach the kernel build (banner not printed)" ;;
  esac
fi

# ---- 28. the Runner 4-frag transmit cap is in the kernel that was built ----
# 2026-10-14: the Runner's CPU-TX path drops a non-GSO skb with more than 4 page
# frags (closed bdmf; GT-BE98 field 2026-10-14, IPv6 DoT through a 6in4 tunnel,
# "skb->nr_frags N exceed max_sg_array 4" 1:1 with eth1 tx_dropped). The fix is
# a kernel hunk in netif_skb_features() with its sysctl net.core.reaper_tx_sg_max;
# the kernel is not in the staged rootfs, so verify_markers.txt cannot see it.
# The sysctl name is a literal in vmlinux, built in the same pass as the image.
_vml="$P/kernel/linux-4.19/vmlinux"
if [ -f "$P/kernel/linux-4.19/.config" ] && ! grep -q '^CONFIG_BCM_XRDP=y' "$P/kernel/linux-4.19/.config"; then
  pass "kernel-sg-cap" "n/a -- this kernel is not a Runner (XRDP) build; the cap is compiled out"
elif [ ! -f "$_vml" ]; then
  warn "kernel-sg-cap" "no vmlinux at $_vml -- the Runner 4-frag cap could not be checked"
elif grep -qa 'reaper_tx_sg_max' "$_vml" && grep -qa 'reaper_tx_sg_linearized' "$_vml"; then
  pass "kernel-sg-cap" "vmlinux carries net.core.reaper_tx_sg_max + reaper_tx_sg_linearized"
else
  fail "kernel-sg-cap" "vmlinux has no reaper_tx_sg_max/reaper_tx_sg_linearized -- the image ships without the Runner 4-frag cap (packets with >4 frags are dropped on Runner ports)"
fi

# ---- 29. no private key may ship in the image (check_no_private_keys.py) ---
# 2026-10-17: vendored source trees carry key files, and a model profile can copy
# one into /rom, where every unit of that model then shares it. No Reaper image
# carries one (the keys a box uses are generated on the box); this asserts it on
# every build and every port, over the whole staged rootfs. A binary that only
# quotes the PEM header (a key converter, a PEM parser) has no body and passes.
# key-allowlist.txt names the PUBLIC self-test vectors some libraries compile in
# (GnuTLS), by exact block hash and path; anything else is a FAIL.
NOKEYS="$_SDIR/check_no_private_keys.py"
[ -f "$NOKEYS" ] || NOKEYS=/home/reaper/reaper_build/check_no_private_keys.py
KEYALLOW="$(dirname "$NOKEYS")/key-allowlist.txt"
if [ ! -f "$NOKEYS" ]; then
  warn "no-private-keys" "check_no_private_keys.py not found - check skipped"
elif out=$(python3 "$NOKEYS" ${KEYALLOW:+--allowlist "$KEYALLOW"} "$FS" 2>&1); then
  pass "no-private-keys" "$(echo "$out" | tail -1)"
else
  echo "$out" | sed 's/^/    /'
  fail "no-private-keys" "private-key material in the staged rootfs (see above) -- a key baked into the image is shared by every unit"
fi

# ---- 20. static source checks (reaper_static_checks.py) --------------------
# Promotes this session's by-hand static checks into one gate: (1) *.dict line
# lockstep, (2) ASCII-only Reaper www pages (the minify step silently strips
# non-ASCII), (3) forbidden control-byte scan of the Reaper www + all *.dict,
# (4) brace/paren/bracket parity of the inline JS in each Reaper page, and
# (5) #define comment-continuation integrity in httpd/reaper_inject.c. Unlike
# most checks here it runs on the SOURCE tree ($R/release/src/router), not the
# staged fs, because it is guarding what the build transforms. Located next to
# THIS script (via _SDIR, set above) so a lean/CI checkout runs its own copy.
STATICCHK="$_SDIR/reaper_static_checks.py"
[ -f "$STATICCHK" ] || STATICCHK=/home/reaper/reaper_build/reaper_static_checks.py
RSRC="$R/release/src/router"
if [ ! -f "$STATICCHK" ]; then
  warn "static-checks" "reaper_static_checks.py not found - check skipped"
elif [ ! -d "$RSRC" ]; then
  warn "static-checks" "no source tree at $RSRC - check skipped"
elif out=$(python3 "$STATICCHK" "$RSRC" 2>&1); then
  pass "static-checks" "$(echo "$out" | tail -1)"
else
  echo "$out" | sed 's/^/    /'
  fail "static-checks" "a static source check failed (see above)"
fi

# ---- 30. stray files: editor/backup copies must never ship (2026-10-21) ----
# The www install copies the whole tree; 31 *.bak.pre-* copies (dicts + pages, 18 MB raw) rode into
# _r8.._r10 and grew the rootfs past the flash slot - the upgrade then failed with no message.
_stray=$(find "$FS" \( -name '*.bak*' -o -name '*.orig' -o -name '*.rej' -o -name '*~' -o -name '*.pre-*' -o -name '*.swp' -o -name '.#*' -o -name '*.new' \) 2>/dev/null | head -5)
if [ -z "$_stray" ]; then
  pass "stray-files" "no backup/editor copies in the staged fs"
else
  fail "stray-files" "backup/editor copies in the image (move them out of the tree): $(echo "$_stray" | sed "s#$FS/##" | tr '\n' ' ')"
fi

# ---- 31. the rootfs must fit the flash slot (2026-10-21) --------------------
# RT-BE96U UBI: rootfs volumes of 547 LEBs x 126976 B = 69,455,872 B each, 12 LEBs spare in all;
# the flasher recreates the inactive slot at the new size and cannot grow it beyond that. _r7 (68.44 MB)
# flashed; _r10 (73.34 MB) could not. The ceiling is the existing volume size - an image that fits it
# needs no growth. Other models: warn only (their layout is not measured).
if [ -f "$IMAGE" ] && command -v dtc >/dev/null 2>&1; then
  _rfs=$(dtc -I dtb -O dts -q "$IMAGE" 2>/dev/null | awk '/nand_squashfs/ {n=1} n && /data-size/ {gsub(/[<>;]/,"",$3); print strtonum($3); exit}')
  _cap=69455872
  if [ -z "$_rfs" ]; then
    warn "rootfs-size" "could not read the rootfs size from the FIT header"
  elif [ "$_rfs" -gt "$_cap" ]; then
    if [ "$MODEL" = RT-BE96U ]; then
      fail "rootfs-size" "rootfs $_rfs B exceeds the RT-BE96U flash slot ($_cap B): the upgrade would fail silently"
    else
      warn "rootfs-size" "rootfs $_rfs B exceeds the RT-BE96U slot size ($_cap B); this model's slot is not measured"
    fi
  elif [ "$_rfs" -gt 67000000 ]; then
    warn "rootfs-size" "rootfs $_rfs B is within $((_cap - _rfs)) B of the flash slot ($_cap B)"
  else
    pass "rootfs-size" "rootfs $_rfs B fits the flash slot ($_cap B, $((_cap - _rfs)) B to spare)"
  fi
else
  warn "rootfs-size" "image or dtc missing - rootfs size not checked"
fi

# ---- 32. the upload board-id window (2026-12-07, check_boardid_window.py) ----
# Stock firmware built with the board-id check (GT-BE98, GT-BE98 Pro, BQ16 Pro today) accepts an uploaded image
# only when "fdt_<the unit's board id>" starts within its first 16384 bytes. The names are the device-tree
# entries of the boot image list; it grows with every device tree the image carries (26 today, last name at
# 14712). Past the window a unit on stock firmware refuses the image, and no other check would notice.
_cbw="$(dirname "${BASH_SOURCE[0]}")/check_boardid_window.py"
if [ ! -f "$_cbw" ]; then
  warn "boardid-window" "check_boardid_window.py absent -- the upload board-id window was not checked"
elif [ ! -f "$IMAGE" ]; then
  warn "boardid-window" "no image -- the upload board-id window was not checked"
else
  _cbwout=$(python3 "$_cbw" "$IMAGE" "$MODEL" 2>&1); _cbwrc=$?
  case "$_cbwrc" in
    0) pass "boardid-window" "$(echo "$_cbwout" | tail -1)" ;;
    3) warn "boardid-window" "$(echo "$_cbwout" | tail -1)" ;;
    *) echo "$_cbwout" | sed 's/^/        /'
       fail "boardid-window" "stock firmware with the board-id check would refuse this image -- see above" ;;
  esac
fi

echo "reaper_verify: $PASSN pass, $WARNN warn, $FAILN FAIL  ($MODEL $VARIANT)"
[ "$FAILN" -gt 0 ] && { echo "== VERIFY FAILED =="; exit 1; }
echo "== VERIFY OK =="; exit 0
