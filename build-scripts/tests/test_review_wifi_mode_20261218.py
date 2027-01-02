#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Security Review: one row per radio with the Wi-Fi security mode of every enabled network (REAPER-REVIEW-WIFI, 2026-12-18).

WHY THIS EXISTS. The review watched access to the router, services, DNS and Reaper's own switches, but not the one
change an administrator most wants to hear about on a Wi-Fi router: a network switched to open, or to a weaker mode
(notes security-review-coverage.md, "LEFT OPEN"). rc/rwatch.c now writes four setting rows, wifi_wl0 .. wifi_wl3,
each holding the enabled networks of that radio, by interface, and the mode in force: "wl0=psk2sae wl0.1=psk2sae".

WHAT IT DOES. Takes the awk program and the key list out of the C source as the router's script carries them and runs
them under awk and, when it is there, BusyBox awk: the router's own reading of 2026-12-18, a network opened, a network
added, WEP, an odd value, no radio at all. Pins what makes the rows safe: mode words only (no key that holds a
passphrase or a network name is read), and a FIXED set of row names - a setting row that is new is adopted unasked,
so a row that appeared with a new network would be adopted instead of reported.
Exit 0 pass, 1 fail, 77 skipped (no router tree: argv[1] or REAPER_ROUTER_SRC = .../release/src/router).
"""
import codecs, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "rwatch.c")):
    print("SKIP: no router source tree"); sys.exit(77)
rw = open(os.path.join(SRC, "rc", "rwatch.c"), encoding="utf-8", errors="replace").read()

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:400]) if detail and not cond else ""))
    if not cond: fails.append(name)

def cstr(line):
    m = re.match(r'^\s*"(.*)"\s*(/\*.*\*/)?\s*$', line)
    return codecs.decode(m.group(1), "unicode_escape") if m else None
lines = rw.split("\n")
ia = next((i for i, l in enumerate(lines) if "awk -F'\\\\t' '$1 ~ /^wl[0-9]" in l), -1)
prog = ""
if ia >= 0:
    for l in lines[ia:ia + 10]:
        prog += cstr(l) or ""   # a comment line between the strings gives nothing
        if "review.nvs" in l: break
check("the program has no `name (` form - BusyBox awk reads that as a call to a function (found by this test, 12-18)",
      not re.search(r"\b(?!if\b|for\b|while\b|substr\b|index\b|gsub\b|printf\b)[A-Za-z_][A-Za-z0-9_]*\s\(", prog.split("END", 1)[-1]), prog)
# REAPER-RWATCH-EB1 (T2 2026-12-21): the list is written as text over several literal lines (it was a shell loop run on
# every tick); gather them from "RV_WIFI=' to the closing quote and run that text exactly as the script would
_i0 = next((k for k, l in enumerate(lines) if l.lstrip().startswith('"RV_WIFI=\'')), None)
wl = ""
if _i0 is not None:
    for l in lines[_i0:_i0 + 40]:
        wl += cstr(l)
        if l.lstrip().startswith('"\'\\n"'):
            break
check("the row program and the key list are in rc/rwatch.c", bool(prog) and prog.rstrip().endswith("$RV_TMP/review.nvs") and bool(wl), (prog[:80], wl[:60]))
if fails:
    print("\n%d FAILED" % len(fails)); sys.exit(1)

# ---- the key list ---------------------------------------------------------------------------------------------
keys = subprocess.run(["sh", "-c", wl + 'printf "%s" "$RV_WIFI"'], stdout=subprocess.PIPE).stdout.decode().split()
check("the key list is 96 names: 4 radios x 8 networks x (enabled, mode, WEP)", len(keys) == 96 and len(set(keys)) == 96, len(keys))
check("every name is wlX[.Y]_bss_enabled / _auth_mode_x / _wep_x - nothing that holds a passphrase or a network name",
      all(re.match(r"^wl[0-3](\.[1-7])?_(bss_enabled|auth_mode_x|wep_x)$", k) for k in keys))
check("no profile string, key or network name is on any list of the review",
      not re.search(r"RV_(NV_S|NV_H|WIFI)=[^\n]*(_security|wpa_psk|_ssid|_key[1-4]|radius_key)", rw))
# 2026-12-31 REAPER-REVIEW-LOCK: the read is also checked for its line count before it is used
check("the keys are read in the review's one guarded settings read",
      rw.count("_nvs $RV_NV_S $RV_WGP $_ak $RV_WIFI > $RV_TMP/review.nvs") == 1 and rw.count("_nvs $RV_NV_S") == 1)
check("the raw keys are not rows of their own",
      r"$1 !~ /^wl[0-9](\\.[0-9])?_(bss_enabled|auth_mode_x|wep_x)$/ && !($1 in h)" in rw)
check("the row names are fixed in the program (wifi_wl0 .. wifi_wl3, always written)",
      'for (r = 0; r <= 3; r++)' in prog and 'printf "N\\twifi_wl%d\\t%s\\n", r, o' in prog)

# ---- run it -----------------------------------------------------------------------------------------------------
READING = {  # the owner's RT-BE96U, 2026-12-18 (mode words only)
 "wl0": ("1", "psk2sae"), "wl0.1": ("1", "psk2sae"), "wl0.2": ("1", "psk2"), "wl0.3": ("0", "open"), "wl0.4": ("1", "psk2"),
 "wl0.5": ("0", "open"), "wl1": ("1", "psk2sae"), "wl1.1": ("1", "psk2sae"), "wl1.2": ("1", "psk2"), "wl1.3": ("0", "open"),
 "wl2": ("1", "sae"), "wl2.1": ("1", "sae"), "wl2.2": ("0", "owe"),
}
def nvs(d, wep=None, extra=""):
    out = []
    for b, (en, am) in d.items():
        out += ["%s_bss_enabled\t%s" % (b, en), "%s_auth_mode_x\t%s" % (b, am), "%s_wep_x\t%s" % (b, (wep or {}).get(b, "0"))]
    return "\n".join(out) + "\n" + extra
AWKS = [("awk", "")]
if shutil.which("busybox") and subprocess.run(["busybox", "awk", "BEGIN{exit 0}"]).returncode == 0:
    AWKS.append(("busybox awk", 'awk() { busybox awk "$@"; }\n'))
T = tempfile.mkdtemp(prefix="rvwifi_")
def rows(text, pre):
    open(os.path.join(T, "review.nvs"), "w", encoding="utf-8", newline="\n").write(text)
    r = subprocess.run(["sh", "-c", pre + "RV_TMP=" + T + "\n" + prog], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return r.stdout.decode("utf-8", "replace").split("\n")[:-1], r.stderr.decode("utf-8", "replace")
try:
    for name, pre in AWKS:
        base, err = rows(nvs(READING), pre)
        check("[%s] the router's reading: four rows, in order, each radio's enabled networks with their mode" % name,
              base == ["N\twifi_wl0\twl0=psk2sae wl0.1=psk2sae wl0.2=psk2 wl0.4=psk2", "N\twifi_wl1\twl1=psk2sae wl1.1=psk2sae wl1.2=psk2",
                       "N\twifi_wl2\twl2=sae wl2.1=sae", "N\twifi_wl3\t"] and not err, (base, err))
        d = dict(READING); d["wl0.2"] = ("1", "open")
        r, _ = rows(nvs(d), pre)
        check("[%s] a network switched to open changes that radio's row and no other" % name,
              r[0] == "N\twifi_wl0\twl0=psk2sae wl0.1=psk2sae wl0.2=open wl0.4=psk2" and r[1:] == base[1:], r)
        d = dict(READING); d["wl0.3"] = ("1", "open")
        r, _ = rows(nvs(d), pre)
        check("[%s] an open network that is switched ON appears in the row (it was not there while off)" % name,
              r[0] == "N\twifi_wl0\twl0=psk2sae wl0.1=psk2sae wl0.2=psk2 wl0.3=open wl0.4=psk2", r)
        d = dict(READING); d["wl1.2"] = ("0", "psk2")
        r, _ = rows(nvs(d), pre)
        check("[%s] a network switched off leaves the row" % name, r[1] == "N\twifi_wl1\twl1=psk2sae wl1.1=psk2sae", r)
        d = dict(READING); d["wl0"] = ("1", "psk2")
        r, _ = rows(nvs(d), pre)
        check("[%s] a radio's first network made weaker (WPA2/WPA3 to WPA2 only) changes the row" % name, r[0].startswith("N\twifi_wl0\twl0=psk2 wl0.1="), r)
        d = dict(READING); d["wl0.2"] = ("1", "open")
        r, _ = rows(nvs(d, wep={"wl0.2": "1"}), pre)
        check("[%s] WEP is named" % name, " wl0.2=open+wep " in r[0], r)
        r, _ = rows(nvs({"wl0": ("1", 'ps"k2\\<x> long-value-beyond-sixteen')}), pre)
        check("[%s] a value that is not a mode word is written with ? and cut to 16 characters (one row stays one row)" % name,
              len(r) == 4 and r[0] == "N\twifi_wl0\twl0=ps?k2??x??long-v", r)
        r, _ = rows("", pre)
        check("[%s] no radio key at all: the four rows are still written, empty" % name,
              r == ["N\twifi_wl%d\t" % i for i in range(4)], r)
        r, _ = rows(nvs(READING, extra="sshd_enable\t1\nwl0_ssid\tMyHome\nwl0_wpa_psk\tsecret-passphrase\n"), pre)
        check("[%s] other settings in the same read (a network name or a passphrase, were one ever read) never reach a row" % name,
              r == base, r)
finally:
    shutil.rmtree(T, ignore_errors=True)

if fails:
    print("\n%d FAILED" % len(fails)); sys.exit(1)
print("\nall checks passed")
