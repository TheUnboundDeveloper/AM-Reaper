#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The firmware installer never leaves a unit half stopped or waiting for good (REAPER-FWUPD-FAILSAFE, 2026-12-06).

WHY THIS EXISTS. A mesh-wide upgrade reaches each unit as "stop_upgrade;start_webs_upgrade 1": rc stops the watchdog,
SSH, cron, the WAN address client and Reaper's firewall layers and blocks settings saves BEFORE the installer starts
(it writes /tmp/upgrade when it does). The installer then downloads and verifies only. Three gaps were found by
running the real script through fault cases:
  1. download or verification fails after that teardown - nothing started the services again and no flash followed;
     the unit stayed half stopped until someone power-cycled it;
  2. the script is stopped by a signal - webs_state_upgrade stayed 0, which the page polls for 30 minutes and the
     mesh waits on without limit;
  3. webs_state_size holds something that is not a number - the shell arithmetic ended the script with no state
     written at all.

WHAT IT DOES. Runs the real reaper_webs_upgrade.sh under sh against stand-ins (the method of test_aimesh_interop.py)
and checks: a failed mesh run after the teardown restarts the unit, and ONLY then (not without the teardown mark,
not for the page's own install, not when the mesh run succeeds); a signal during the download ends as a failed run
and never flashes; a non-numeric size is ignored and the image is still verified by its hash.

Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC - or not Linux).
"""
import hashlib, os, shutil, signal, subprocess, sys, tempfile, time

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isdir(os.path.join(SRC, "rc")):
    print("SKIP: no router source tree (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)"); sys.exit(77)
SH = shutil.which("dash") or shutil.which("sh")
if not SH or not sys.platform.startswith("linux"):
    print("SKIP: no POSIX sh on a Linux host"); sys.exit(77)

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + ((" - " + str(detail)[:700]) if detail else ""))

with open(os.path.join(SRC, "rom/webs_scripts/reaper_webs_upgrade.sh"), encoding="utf-8") as f:
    upg = f.read()
with open(os.path.join(SRC, "rc/services.c"), encoding="utf-8", errors="replace") as f:
    services = f.read()

PAYLOAD = b"REAPER-TEST-IMAGE" * 4096
SHA = hashlib.sha256(PAYLOAD).hexdigest()
URL = ("https://github.com/TheUnboundDeveloper/AM-Reaper/releases/download/v9.9.9/"
       "RT-BE96U_3006_102.10_Reaper_v9.9.9_noMCP_nand_squashfs.pkgtb")

STUBS = {
    "nvram": r'''#!/bin/sh
DB="$T/nv"; touch "$DB"
case "$1" in
get) grep "^$2=" "$DB" | tail -1 | cut -d= -f2- ;;
set) k="${2%%=*}"; grep -v "^$k=" "$DB" > "$DB.n"; echo "$2" >> "$DB.n"; mv "$DB.n" "$DB" ;;
unset) grep -v "^$2=" "$DB" > "$DB.n"; mv "$DB.n" "$DB" ;;
esac
''',
    "wget": r'''#!/bin/sh
out=""
while [ $# -gt 0 ]; do [ "$1" = "-O" ] && { out="$2"; shift; }; shift; done
echo "wget" >> "$T/calls.log"
case "$WGET_MODE" in
fail) exit 4 ;;
hang) exec /bin/sleep 30 ;;
esac
cp "$T/payload" "$out"
''',
    "firmware_check": '#!/bin/sh\n[ -s "$1" ] && nvram set firmware_check=1\n',
    "rc": '#!/bin/sh\necho "rc $*" >> "$T/calls.log"\n',
    "logger": '#!/bin/sh\nexit 0\n',
    "reboot": '#!/bin/sh\necho "REBOOT" >> "$T/calls.log"\n',
    "reaper_usb_release": '#!/bin/sh\necho "reaper_usb_release" >> "$T/calls.log"\n',
    "ejusb": '#!/bin/sh\necho "ejusb" >> "$T/calls.log"\n',
    "sleep": '#!/bin/sh\nexit 0\n',          # the script's own waits (1 s settle, 60 s before the restart) return at once
}
SUBS = (("/usr/sbin/wget", "wget"), ("/sbin/reaper_usb_release", "reaper_usb_release"), ("/sbin/ejusb", "ejusb"),
        ("LOG=/tmp/webs_upgrade.log", "LOG=$T/upg.log"), ("FW=/tmp/linux.trx", "FW=$T/linux.trx"),
        ("DL=/tmp/reaper/webs_fw.trx", "DL=$T/webs_fw.trx"), ("WGET_LOG=/tmp/fwget_log", "WGET_LOG=$T/fwget"),
        ("( umask 077; mkdir -p /tmp/reaper )", ":"), ("df -k /tmp", "df -k $T"),
        ("UPG_MARK=/tmp/upgrade", "UPG_MARK=$T/upgrade"))
OWNER = "[ \"$(echo \"$fw_ls\" | awk '{print $3}')\" = \"0\" ]"

def run(arg, torn=False, wget="", size=None, term=False):
    T = tempfile.mkdtemp(prefix="fwupd_fs_")
    try:
        b = os.path.join(T, "bin"); os.mkdir(b)
        for n, body in STUBS.items():
            with open(os.path.join(b, n), "w") as f:
                f.write(body)
            os.chmod(os.path.join(b, n), 0o755)
        with open(os.path.join(T, "payload"), "wb") as f:
            f.write(PAYLOAD)
        with open(os.path.join(T, "nv"), "w") as f:
            f.write("productid=RT-BE96U\nwebs_state_flag=1\nwebs_state_url=%s\nwebs_state_sha256=%s\nwebs_state_size=%s\n"
                    % (URL, SHA, size if size is not None else len(PAYLOAD)))
        if torn:
            open(os.path.join(T, "upgrade"), "w").write("1")
        s = upg
        for a, z in SUBS:
            if a not in s:
                print("FAIL: reaper_webs_upgrade.sh: expected text not found for the harness: %s" % a); sys.exit(1)
            s = s.replace(a, z)
        if OWNER not in s:
            print("FAIL: reaper_webs_upgrade.sh: root-owner check changed shape (harness needs updating)"); sys.exit(1)
        s = s.replace(OWNER, "[ \"$(echo \"$fw_ls\" | awk '{print $3}')\" = \"$(id -u)\" ]")
        sp = os.path.join(T, "upg.sh")
        with open(sp, "w") as f:
            f.write(s)
        env = dict(os.environ, T=T, WGET_MODE=wget, PATH=b + ":" + os.environ.get("PATH", "/usr/bin:/bin"))
        calls_p = os.path.join(T, "calls.log")
        p = subprocess.Popen([SH, sp] + ([arg] if arg else []), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, start_new_session=True)
        if term:
            for _ in range(100):                       # until the download has started
                if os.path.exists(calls_p) and "wget" in open(calls_p).read():
                    break
                time.sleep(0.05)
            os.killpg(p.pid, signal.SIGTERM)           # what rc's stop_fw_check does: the script and every wget
        try:
            out, _ = p.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL); out, _ = p.communicate()
        time.sleep(0.6)                                # the restart is started in the background
        nv = dict(l.split("=", 1) for l in open(os.path.join(T, "nv")).read().splitlines() if "=" in l)
        calls = open(calls_p).read().splitlines() if os.path.exists(calls_p) else []
        return nv, calls, out
    finally:
        shutil.rmtree(T, ignore_errors=True)

def state(nv):
    return (nv.get("webs_state_upgrade"), nv.get("webs_state_error"))

# 1. the mesh's order, the teardown has happened, the download fails
nv, calls, out = run("1", torn=True, wget="fail")
check("mesh run fails after the teardown: ends as a failed run AND restarts the unit",
      state(nv) == ("1", "1") and "REBOOT" in calls and not any("restart_upgrade" in c for c in calls), (nv, calls, out))
nv, calls, out = run("1", torn=True, size="5")		# REAPER-FWUPD-CAP (2026-12-22): more than the named size = the download itself fails
check("mesh run, more arrives than the manifest names: a failed download, restarts the unit", state(nv) == ("1", "1") and "REBOOT" in calls, (nv, calls, out))
nv, calls, out = run("1", torn=True, size="9999999")
check("mesh run, the image fails verification after the teardown: restarts the unit", state(nv) == ("1", "3") and "REBOOT" in calls, (nv, calls, out))

# 2. ... and only then
nv, calls, out = run("1", torn=False, wget="fail")
check("mesh run fails but nothing was stopped (no mark): no restart", state(nv) == ("1", "1") and "REBOOT" not in calls, (nv, calls))
nv, calls, out = run(None, torn=True, wget="fail")
check("the page's own install fails: no restart (nothing is stopped before the image is verified)",
      state(nv) == ("1", "1") and "REBOOT" not in calls, (nv, calls))
nv, calls, out = run("1", torn=True)
check("mesh run succeeds: verified, waits for the mesh's flash step, no restart, no flash of its own",
      state(nv) == ("1", "0") and nv.get("fwpath") == "2" and "REBOOT" not in calls and not any("restart_upgrade" in c for c in calls), (nv, calls, out))

# 3. a signal during the download
nv, calls, out = run(None, wget="hang", term=True)
check("stopped by a signal during the download: ends as a failed run, nothing flashed",
      state(nv) == ("1", "1") and not any("restart_upgrade" in c for c in calls) and "REBOOT" not in calls, (nv, calls, out))
nv, calls, out = run("1", torn=True, wget="hang", term=True)
check("stopped by a signal during a mesh download after the teardown: failed run and the unit restarts",
      state(nv) == ("1", "1") and "REBOOT" in calls, (nv, calls, out))

# 4. the size setting
for bad in ("12ab", "9" * 40, "-1", "1;reboot"):
    nv, calls, out = run(None, size=bad)
    check("size setting %r: ignored, the image is verified by its hash and flashed" % bad[:12],
          state(nv) == ("2", "0") and any("restart_upgrade" in c for c in calls) and "REBOOT" not in calls, (nv, calls, out))

# 5. the contract with rc, and the order inside the script
check("rc still writes the mark the installer looks for when it stops the services",
      'f_write_string("/tmp/upgrade", "1", 0, 0)' in services and "UPG_MARK=/tmp/upgrade" in upg)
i_ver, i_trap, i_flash = upg.find('logger -p user.info -t REAPER_UPGRADE "sha256 verified"'), upg.find("\ntrap : TERM INT HUP\n"), upg.find("rc rc_service restart_upgrade")
check("once the image is verified a signal no longer removes it (handler replaced before the flash)", 0 < i_ver < i_trap < i_flash, (i_ver, i_trap, i_flash))
check("the handler is a do-nothing handler, not 'ignore' (an ignored signal is inherited by every program started)",
      "trap '' TERM" not in upg and 'trap "" TERM' not in upg)

print("\n%d failing" % len(fails) if fails else "\nall checks passed")
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
