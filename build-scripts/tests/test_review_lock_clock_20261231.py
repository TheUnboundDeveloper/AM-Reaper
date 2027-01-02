#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Security Review: one check at a time, and none before the clock is set (field report 2026-12-31, RT-BE88U).

WHY THIS EXISTS. Two things listed changes that never happened.
  REAPER-REVIEW-LOCK   Accept starts a check of its own while the five-minute check may be running. Both used the same
                       working files with no lock: one read what the other had half written - 3628 empty rows, and 129
                       settings dropped from the baseline as "no longer watched".
  REAPER-REVIEW-CLOCK  Watched files are compared by the date text ls prints, which depends on the router's clock. A
                       check that ran before the clock was set listed every watched file (the SSH host keys too) as
                       changed. An Accept at that moment would have stored the wrong text.

WHAT IT DOES. Lifts the real script out of rc/rwatch.c and runs it under sh and busybox ash: no clock = no check and
one log line; a held lock = the five-minute check steps aside, Accept's check waits and then runs, and gives up with a
line after its wait; the lock is free after a check; a baseline accepted while a check ran is not written into; a short
settings read retires nothing. Then the web server and page side by text.
Exit 0 pass, 1 fail, 77 skipped.
"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, time

def skip(m): print("SKIP: " + m); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:500] if detail else ""))

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "rwatch.c")): skip("no router source tree")
if not shutil.which("flock"): skip("needs flock")
BB = shutil.which("busybox")
if BB and subprocess.run([BB, "ash", "-c", "true"], capture_output=True).returncode != 0: BB = None
def read(rel):
    with open(os.path.join(SRC, rel), encoding="utf-8", errors="replace") as f: return f.read()
def unesc(s):
    t = {"n": "\n", "t": "\t", '"': '"', "\\": "\\", "'": "'", "r": "\r"}
    return re.sub(r'\\([0-7]{1,3}|.)', lambda m: chr(int(m.group(1), 8)) if m.group(1)[0] in "01234567" else t.get(m.group(1), "\\" + m.group(1)), s)
def macros(h):
    m = {}
    for l in h.splitlines():
        x = re.match(r'\s*#define\s+(\w+)\s+(.*)$', l)
        if not x: continue
        v = ""
        for s, i in re.findall(r'"((?:[^"\\]|\\.)*)"|([A-Za-z_]\w*)', x.group(2)):
            if i and i not in m: v = None; break
            v += m[i] if i else s
        if v: m[x.group(1)] = v
    return m
rw = read("rc/rwatch.c"); M = macros(read("rc/reaper_hook.h"))
at = rw.find("RV_JFFS=/jffs"); body = rw[rw.rfind("fputs(", 0, at) + 6:rw.find(", f);", at)]
script = "".join(unesc(m.group(1)) if m.group(1) is not None else unesc(M.get(m.group(3), "")) if m.group(3) else ""
                 for m in re.finditer(r'"((?:[^"\\]|\\.)*)"|(/\*.*?\*/)|([A-Za-z_]\w*)', body, re.S))
E = '[ "$1" = review ] && { _rv_run; exit 0; }\n'
block = script[script.index("RV_JFFS=/jffs\n"):script.index(E)]
NVS = unesc(macros(read("rc/reaper_nv.h").replace("\\\n", ""))["REAPER_NVS_HELPER"])

check("script: every check waits for the lock (180 s at most) - the five-minute one and Accept's alike",
      '    _rvlt=${RV_LW:-180}; _rv_lock "$_rvlt"; _rvlk=$?\n' in block and "RV_LW=0" not in script and "RV_LW=90" not in script)
check("script: the first call takes the lock, calls back, gives the lock up before closing it; switched off = no lock",
      '  if [ "$_rv_in" != 1 ] && [ "$(_nvc rwatch_review)" = 1 ]; then\n' in block and '    _rv_in=1; _rv_run; _rv_in=0\n    [ "$_rvlk" = 0 ] && { flock -u 7; exec 7>&-; }\n    return 0\n  fi\n' in block
      and '  ( : >> $RV_TMP/review.lock ) 2>/dev/null || return 2\n' in block and '    [ "$_lr" = 1 ] || { exec 7>&-; return 2; }\n' in block
      and "flock -w" not in block and "flock --" not in block)
# second review 2027-01-01 (F2-1, F2-2): the two lines nothing held
check("script: the settings read counts only when it gave one line a setting (a cut-short read is no read)",
      '  if _nvs $RV_NV_S $RV_WGP $_ak $RV_WIFI > $RV_TMP/review.nvs && [ "$(wc -l < $RV_TMP/review.nvs | tr -d \' \')" = "$(set -- $RV_NV_S $RV_WGP $_ak $RV_WIFI; echo $#)" ]; then' in script)
check("script: switching the review off removes its clock note and leaves the lock file (a check that still runs holds it)",
      '  [ "$(_nvc rwatch_review)" = 1 ] || rm -f $RV_TMP/review.clock\n' in script and "rm -f $RV_TMP/review.lock" not in script)
check("script: the clock is set when a time server set it, or it was plainly set by hand",
      '[ "$(_nv ntp_ready)" = 1 ] || [ "$(date +%Y)" -ge 2026 ]; }' in block)

W = tempfile.mkdtemp(prefix="rvlock_")
J, T, NV = (os.path.join(W, d) for d in ("jffs", "tmp", "nv"))
BASE = os.path.join(J, "reaper/review/baseline"); RULES = os.path.join(J, "reaper/review/rules"); LOG = os.path.join(W, "log")
def put(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(s)
def seal():
    b = open(BASE, "rb").read(); r = open(RULES, "rb").read() if os.path.exists(RULES) else b""
    h = hashlib.sha256(b"reaper-review-seal-1\nbaseline %d\n" % len(b) + b + b"\nrules %d\n" % len(r) + r + b"\n").hexdigest()
    put(os.path.join(NV, "rwatch_review_seal"), h + " 1 192.168.50.20")
def fresh():
    for d in (J, T, NV): shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    if os.path.exists(LOG): os.unlink(LOG)
    for k, v in {"rwatch_review": "1", "lan_ifname": "br0", "wan0_ifname": "eth0"}.items(): put(os.path.join(NV, k), v)
def logs(): return open(LOG).read().splitlines() if os.path.exists(LOG) else []
def tick(shell, clock="1", lw=None, extra=""):
    head = ('_nv() { cat "$NVDIR/$1" 2>/dev/null; }\n_nvc() { _nv "$1"; }\nusleep() { sleep 0.02; }\ncru() { :; }\n'
            'nvram() { case "$1" in show) for f in "$NVDIR"/*; do printf "%s=" "${f##*/}"; cat "$f"; echo; done;; get) cat "$NVDIR/$2" 2>/dev/null;; set) printf "%s" "${2#*=}" > "$NVDIR/${2%%=*}";; esac; }\n'
            'logger() { printf "%s\\n" "$*" >> "$LOGF"; }\n' + ("awk() { busybox awk \"$@\"; }\n" if shell != "sh" else "") + NVS)
    tail = ('\nRV_JFFS="%s"\nRV_TMP="%s"\nRV_BASE="%s"\nRV_RULES="%s"\n_rv_net() { :; }\n_rv_ips() { :; }\n_rv_exe() { :; }\n_rv_opt() { echo /tmp/opt; }\n'
            '_rv_rng() { printf "32768\\t60999\\n"; }\n%s%s_rv_run\n' % (J, T, BASE, RULES, extra, "" if lw is None else "RV_LW=%d\n" % lw))
    put(os.path.join(W, "run.sh"), head + block + tail)
    env = dict(os.environ, NVDIR=NV, LOGF=LOG, LC_ALL="C", RV_WWT_ROOTS=os.path.join(W, "none"), RV_SEAL_WAIT="0", RV_CLOCK=clock)
    t0 = time.time()
    r = subprocess.run(["sh", W + "/run.sh"] if shell == "sh" else [BB, "ash", W + "/run.sh"], capture_output=True, text=True, env=env, cwd=W, timeout=90)
    return r, time.time() - t0
def hold(sec):
    """another check holds the lock for `sec` seconds"""
    p = subprocess.Popen(["sh", "-c", 'exec 7>"%s/review.lock"; flock -n 7 || exit 3; sleep %s' % (T, sec)])
    time.sleep(0.4); return p
rep = lambda: os.path.exists(os.path.join(T, "review.json"))

try:
    for shell in ["sh"] + (["ash"] if BB else []):
        g = "[%s] " % shell
        # ---- the clock
        fresh(); r, _ = tick(shell, clock="0"); r2, _ = tick(shell, clock="0")
        check(g + "clock not set: no check (no inventory, no report), one line however often it is asked",
              r.returncode == 0 and not rep() and not os.path.exists(os.path.join(T, "review.inv"))
              and [l for l in logs() if "security review" in l] == ["-p user.warning -t rwatch security review: waiting for the router's clock to be set - no check runs until then"],
              (r.stderr[-300:], logs()))
        r, _ = tick(shell, clock="1")
        check(g + "clock set: the check runs and the waiting mark is gone", r.returncode == 0 and rep() and not os.path.exists(os.path.join(T, "review.clock")), r.stderr[-300:])
        # ---- the lock
        fresh(); p = hold(3); r, dt = tick(shell, lw=None); p.wait()
        check(g + "a check is running: this check waits until it is over, then does its work - no skip, no error, no line",
              r.returncode == 0 and not r.stderr.strip() and rep() and 1.5 < dt < 20 and not [l for l in logs() if "another check" in l], (dt, r.stderr[-200:], logs()))
        fresh(); p = hold(4); r, dt = tick(shell, lw=1); p.wait()
        check(g + "the other check does not end in time: this one is not run and says so",
              not rep() and any("another check did not end in 1 s - this one was not run" in l for l in logs()), logs())
        fresh(); tick(shell)
        f = subprocess.run(["sh", "-c", 'exec 7>"%s/review.lock"; flock -n 7' % T]).returncode
        check(g + "after a check the lock is free again", rep() and f == 0, f)
        fresh(); os.makedirs(os.path.join(T, "review.lock")); r, _ = tick(shell)
        check(g + "the lock file cannot be made: the check still runs (without a lock), nothing breaks", r.returncode == 0 and not r.stderr.strip() and rep(), r.stderr[-300:])
        fresh(); r, _ = tick(shell, extra='flock() { return 127; }\n')
        check(g + "no flock on the system: the check still runs (without a lock), at once", r.returncode == 0 and not r.stderr.strip() and rep(), r.stderr[-300:])
        fresh(); tick(shell)
        put(os.path.join(NV, "rwatch_review"), "0"); os.unlink(os.path.join(T, "review.lock")); tick(shell)
        check(g + "switched off: no lock file is made, nothing is left behind", os.listdir(T) == [], os.listdir(T))
        # ---- a baseline accepted while a check ran is not written into
        fresh(); tick(shell); os.makedirs(os.path.dirname(BASE), exist_ok=True); shutil.copyfile(os.path.join(T, "review.inv"), BASE)
        rows = [l for l in open(BASE).read().splitlines(True) if not l.startswith("N\tsshd_enable\t")]
        check(g + "(set-up) the inventory has a row for the setting used below", len(rows) == len(open(BASE).read().splitlines()) - 1)
        open(BASE, "w").write("".join(rows)); seal(); b0 = open(BASE, "rb").read()
        r, _ = tick(shell, extra='_rv_seal_log() { printf "%s" "0000 2 192.168.50.20" > "$NVDIR/rwatch_review_seal"; }\n')
        check(g + "a baseline accepted during the check: nothing is adopted into it by this check",
              open(BASE, "rb").read() == b0 and not any("adopted as they stand" in l for l in logs()), logs())
        seal(); r, _ = tick(shell)
        check(g + "(control) the next check, with the seal unchanged, adopts the setting", open(BASE, "rb").read() != b0 and any("now watching 1 setting(s)" in l for l in logs()), logs())
        # ---- a short settings read retires nothing
        fresh(); tick(shell); os.makedirs(os.path.dirname(BASE), exist_ok=True); shutil.copyfile(os.path.join(T, "review.inv"), BASE); seal(); b0 = open(BASE, "rb").read()
        r, _ = tick(shell, extra='_nvs() { for k in "$@"; do printf "%s\\t\\n" "$k"; done | sed "1d"; }\n')
        check(g + "a settings read that comes back one line short: the check is dropped, no setting is retired",
              open(BASE, "rb").read() == b0 and any("the settings could not be read this tick" in l for l in logs()) and not any("no longer watched" in l for l in logs()), logs())
finally:
    shutil.rmtree(W, ignore_errors=True)

# ---------------------------------------------------------------- the web server and the page
web, page = read("httpd/web.c"), read("www/Reaper_Firewall.asp")
check("httpd: one clock test, the same rule as the script (time server, or set by hand: 2026-01-01 or later)",
      'static int rview_clock_ok(void)\n{\n\treturn nvram_get_int("ntp_ready") == 1 || time(NULL) >= 1767225600;\n}\n' in web)
a = web.find('if (!rview_clock_ok()) {'); b = web.find("fd = open(RVIEW_INV, O_RDONLY | O_NOFOLLOW);", a)
check("httpd: Accept is refused before the clock is set, before anything is read or written, with its own text",
      0 < a < b and b - a < 900 and '"{\\"ok\\":0,\\"ek\\":\\"RFW_445\\"}"' in web[a:b] and "accept REFUSED: the clock of the router is not set yet" in web[a:b]
      and web.count("rview_clock_ok()") == 2)
check("httpd: with no report yet the status answer says whether the clock is set",
      '\\"armed\\":%d,\\"clock\\":%d,\\"error\\":\\"no report yet\\"}",\n\t\t\t\t  en, rview_seal_word[en ? rview_seal_state() : RVS_NONE], rw, armed, rview_clock_ok());' in web)
check("page: waiting for the clock is said on the card and when Accept is refused",
      "((j&&j.clock===0)?`<#RFW_445#>`:((j&&j.armed)?`<#RFW_365#>`:`<#RFW_339#>`))" in page and "var RV_EK={RFW_445:`<#RFW_445#>`," in page)
packs = sorted(f for f in os.listdir(os.path.join(SRC, "www")) if re.fullmatch(r"[A-Z]{2}\.dict", f))
pos, bad = set(), []
for p in packs:
    L = open(os.path.join(SRC, "www", p), encoding="utf-8").read().split("\n")
    i = [n for n, l in enumerate(L) if l.startswith("RFW_445=")]
    if len(i) != 1 or len(L[i[0]]) < 30 or re.search(r'["`\\<>]', L[i[0]][8:]): bad.append(p)
    else: pos.add(i[0])
check("the text is in all 25 packs, once, on the same line, with no quote, backtick, backslash or markup", len(packs) == 25 and not bad and len(pos) == 1, (bad, pos))

print("\n%d failure(s)" % len(fails) if fails else "\nall checks passed")
if fails:
    print("\n".join(fails)); sys.exit(1)
