#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""REAPER-REVIEW-LIVE (2026-12-17): open ports and programs from outside the firmware in the Security Review.

WHY THIS EXISTS. The Review watched files, cron lines and settings, not what runs. Two row types were added in
rc/rwatch.c: L (an open port) and P (a running program that is not part of the firmware). A router's port list is not
still: dnsmasq opens a random UDP port (4096-65535) for a moment at each lookup, so a list taken once reports a port
nobody can find again. The rules checked here keep that quiet without a hole:
  - a port counts after it was there at every check for 200 s, compared by its exact number and program; an extra
    check a second later (the Accept button starts one) is not a second sighting;
  - only after that a port from the kernel's own range is stored as "auto" - folding first would let two different
    lookups count as one steady port;
  - a program in /tmp or /var, or whose file was deleted, is listed at the first check and never adopted;
  - what the baseline has counts at once (after a reboot too), and one that stops is "off", not a change;
  - a baseline from an older firmware adopts ports and add-on programs once, with one log line.

WHAT IT DOES. Lifts the review shell out of rwatch.c, stands in for netstat / ip / the exe list with text in the
formats read from an RT-BE96U, and runs it under /bin/sh and, when the host has it, busybox ash with busybox awk.
Then checks httpd's rule check (compiled) and the page's (run with node when there is one).

Exit 0 pass, 1 fail, 77 skipped (no router source tree, or no /bin/sh).
"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile

def skip(m): print("SKIP: " + m); sys.exit(77)
def die(m): print("FAIL: " + m); sys.exit(1)
n_ok = 0; bad = []
def ok(c, what):
    global n_ok
    if c: n_ok += 1; print("ok   " + what)
    else: bad.append(what); print("FAIL " + what)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "rwatch.c")): skip("no router source tree")
SH = "/bin/sh"
if not os.path.exists(SH): skip("no /bin/sh")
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
block = script[script.index("RV_JFFS=/jffs\n"):script.index(E) + len(E)]
if "_rv_live() {" not in block: die("rwatch.c has no _rv_live: open ports and programs are not watched")
NVS = unesc(macros(read("rc/reaper_nv.h").replace("\\\n", ""))["REAPER_NVS_HELPER"])

W = tempfile.mkdtemp(prefix="rvl_")
J, T, NV = (os.path.join(W, d) for d in ("jffs", "tmp", "nv"))
BASE = os.path.join(J, "reaper/review/baseline"); RULES = os.path.join(J, "reaper/review/rules"); LOG = os.path.join(W, "log")
WANIP = "203.0.113.7"
IP4 = ("1: lo    inet 127.0.0.1/8 brd 127.255.255.255 scope host lo\\       valid_lft forever preferred_lft forever\n"
       "22: eth0    inet %s/24 brd 203.0.113.255 scope global eth0\\       valid_lft forever preferred_lft forever\n"
       "29: br0    inet 192.168.50.1/24 brd 192.168.50.255 scope global br0\\       valid_lft forever preferred_lft forever\n")
HEAD = ("Active Internet connections (only servers)\nProto Recv-Q Send-Q Local Address                                       Foreign Address"
        "                                     State       PID/Program name    \n")
def tcp(a, p): return "tcp        0      0 %-51s 0.0.0.0:*                                           LISTEN      %s\n" % (a, p)
def udp(a, p): return "udp        0      0 %-51s 0.0.0.0:*                                                       %s\n" % (a, p)
def exe(pid, path): return "lrwxrwxrwx    1 admin    root             0 Dec 16 21:09 /proc/%d/exe -> %s\n" % (pid, path)
def steady(wan=WANIP):
    return (tcp("127.0.0.1:80", "3602/httpd") + tcp("192.168.50.1:80", "3602/httpd") + tcp("192.168.50.1:8443", "3601/httpds")
            + tcp(wan + ":853", "3626/rednsd") + tcp("0.0.0.0:18017", "2404/wanduck") + tcp(":::1845", "6456/dropbear") + tcp("0.0.0.0:1845", "6456/dropbear")
            + udp("0.0.0.0:5353", "10362/avahi-daemon: r") + udp("192.168.50.255:137", "10600/nmbd") + udp("127.0.0.1:58000", "3393/eapd"))
EXE = exe(1, "/sbin/rc") + exe(3602, "/usr/sbin/httpd") + exe(2404, "/sbin/rc") + exe(10362, "/usr/sbin/avahi-daemon")
STEADY = {"tcp LAN:80 httpd", "tcp LAN:8443 httpds", "tcp WAN:853 rednsd", "tcp *:18017 wanduck", "tcp *:1845 dropbear",
          "udp *:5353 avahi-daemon", "udp LAN-bcast:137 nmbd"}

def put(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(s)
def seal():
    b = open(BASE, "rb").read(); r = open(RULES, "rb").read() if os.path.exists(RULES) else b""
    h = hashlib.sha256(b"reaper-review-seal-1\nbaseline %d\n" % len(b) + b + b"\nrules %d\n" % len(r) + r + b"\n").hexdigest()
    put(os.path.join(NV, "rwatch_review_seal"), h + " 1 192.168.50.20")
def accept():
    os.makedirs(os.path.dirname(BASE), exist_ok=True); shutil.copyfile(os.path.join(T, "review.inv"), BASE); seal()
    if os.path.exists(os.path.join(T, "review.last")): os.unlink(os.path.join(T, "review.last"))

def tick(shell, up, net=None, ex=EXE, ips=None, opt="/tmp/opt", fail=False):
    """one check at uptime `up`; returns the report, the new log lines and the rows by kind"""
    put(os.path.join(W, "net"), "" if fail else HEAD + (steady() if net is None else net))
    put(os.path.join(W, "exe"), ex); put(os.path.join(W, "ips"), IP4 % WANIP if ips is None else ips)
    had = len(open(LOG).read().splitlines()) if os.path.exists(LOG) else 0
    head = ('_nv() { cat "$NVDIR/$1" 2>/dev/null; }\n_nvc() { _nv "$1"; }\nusleep() { sleep 0.02; }\ncru() { :; }\n'
            'nvram() { case "$1" in show) for f in "$NVDIR"/*; do printf "%s=" "${f##*/}"; cat "$f"; echo; done;; get) cat "$NVDIR/$2" 2>/dev/null;; set) printf "%s" "${2#*=}" > "$NVDIR/${2%%=*}";; esac; }\n'
            'logger() { printf "%s\\n" "$*" >> "$LOGF"; }\n' + ("awk() { busybox awk \"$@\"; }\n" if shell != SH else "") + NVS)
    up_l = "" if up is None else "UP=%d\n" % up
    tail = ('\nRV_JFFS="%s"\nRV_TMP="%s"\nRV_BASE="%s"\nRV_RULES="%s"\n%s_rv_net() { cat "%s/net"; }\n_rv_ips() { cat "%s/ips"; }\n_rv_exe() { cat "%s/exe"; }\n'
            '_rv_opt() { echo "%s"; }\n_rv_rng() { printf "32768\\t60999\\n"; }\n_rv_run\n' % (J, T, BASE, RULES, up_l, W, W, W, opt))
    put(os.path.join(W, "run.sh"), head + block + tail)
    env = dict(os.environ, NVDIR=NV, LOGF=LOG, LC_ALL="C", RV_WWT_ROOTS=os.path.join(W, "none"), RV_SEAL_WAIT="0")
    r = subprocess.run([SH, W + "/run.sh"] if shell == SH else [BB, "ash", W + "/run.sh"], capture_output=True, text=True, env=env, cwd=W, timeout=60)
    if r.returncode or r.stderr.strip(): die("the review failed under %s: %s" % (shell, r.stderr[-600:]))
    if not os.path.exists(os.path.join(T, "review.json")): return None, [], {}
    j = json.load(open(os.path.join(T, "review.json")))
    rows = {t: {i["k"]: i for i in j["items"] if i["t"] == t} for t in "LPN"}
    return j, (open(LOG).read().splitlines() if os.path.exists(LOG) else [])[had:], rows
def fresh():
    for d in (J, T, NV): shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    if os.path.exists(LOG): os.unlink(LOG)
    for k, v in {"rwatch_review": "1", "lan_ifname": "br0", "wan0_ifname": "eth0"}.items(): put(os.path.join(NV, k), v)
def started(shell, **k):
    """an accepted baseline from before the two row types, then the pass that adopts what is there"""
    fresh(); tick(shell, None); accept(); tick(shell, 1000, **k); tick(shell, 1300, **k)
    return tick(shell, 1600, **k)
def diffs(rows, t): return {k for k, i in rows[t].items() if i["st"] != "baseline"}

try:
    for shell in [SH] + ([BB] if BB else []):
        g = "[sh] " if shell == SH else "[ash] "
        # ---- adoption by a baseline that predates the rows
        fresh(); j, l, r = tick(shell, None)
        ok(not r["L"] and not r["P"], g + "no uptime to go by: nothing listed")
        accept()
        j, l, r = tick(shell, 1000)
        ok(not r["L"] and j["unreviewed"] == 0 and not l, g + "first check: the ports are noted, none listed, nothing logged")
        j, l, r = tick(shell, 1300)
        ok(not r["L"] and j["unreviewed"] == 0 and not l, g + "second check: still none (services that start late are waited for)")
        j, l, r = tick(shell, 1600); n, l0, r = tick(shell, 1601)
        ok(set(r["L"]) == STEADY and not diffs(r, "L") and j["unreviewed"] == 0,
           g + "third check: the steady ports, loopback left out, v4 and v6 any as one, names as they run (got %s)" % sorted(r["L"]))
        ok(len(l) == 1 and "7 port(s) and 0 program(s) adopted" in l[0] and "tcp LAN:8443 httpds" in l[0] and "rwatch_review_ports" not in l[0]
           and "N\trwatch_review_ports\t1" in open(BASE).read() and j["seal"] == "ok", g + "adopted once, one log line, sealed again (got %s)" % l)
        j, l, r = tick(shell, 1900)
        ok(not l and j["unreviewed"] == 0 and j["seal"] == "ok", g + "the next check is quiet")

        # ---- a new port
        new = steady() + tcp("0.0.0.0:8081", "700/nc")
        j, l, r = tick(shell, 2200, new); a = diffs(r, "L")
        j, l2, r = tick(shell, 2201, new)
        ok(not a and not l and not diffs(r, "L") and not l2, g + "a new port is not reported at its first check, nor by a second check a second later")
        j, l, r = tick(shell, 2500, new)
        ok(diffs(r, "L") == {"tcp *:8081 nc"} and j["unreviewed"] == 1 and len(l) == 1 and "1 change(s)" in l[0] and "added open port tcp *:8081 nc" in l[0],
           g + "five minutes later it is, with one log line (got %s %s)" % (diffs(r, "L"), l))
        j, l, r = tick(shell, 2800, new); ok(not l and j["unreviewed"] == 1, g + "and not logged again")
        accept(); j, l, r = tick(shell, 3100, new); ok(j["unreviewed"] == 0, g + "accepted")
        j, l, r = tick(shell, 3400)
        ok(j["unreviewed"] == 0 and not l and r["L"]["tcp *:8081 nc"]["v"] == "off", g + "an accepted port that closes is 'off', not a change")
        accept(); j, l, r = tick(shell, 3700); j, l, r = tick(shell, 4000, new)
        ok(j["unreviewed"] == 0 and r["L"]["tcp *:8081 nc"]["v"] == "on", g + "Accept all while it is closed keeps it: opening again is no change")
        # the same port taken over by another program is a new row
        swap = steady() + tcp("0.0.0.0:8081", "701/telnetd"); tick(shell, 4300, swap); j, l, r = tick(shell, 4600, swap)
        ok(diffs(r, "L") == {"tcp *:8081 telnetd"}, g + "another program on an accepted port is reported")

        # ---- dnsmasq's lookups: random ports, in and out of the kernel's range
        started(shell); quiet = True
        for i, p in enumerate((24912, 44401, 45002, 19583, 46000, 46001)):
            j, l, r = tick(shell, 2000 + 300 * i, steady() + udp("0.0.0.0:%d" % p, "31935/dnsmasq"))
            quiet = quiet and j["unreviewed"] == 0 and not l
        ok(quiet, g + "a different lookup port at every check, two in the kernel's range in a row: nothing reported")
        # ---- a program that keeps such a port
        k = steady() + udp("0.0.0.0:45000", "800/miniupnpd")
        tick(shell, 4000, k); j, l, r = tick(shell, 4300, k)
        ok(diffs(r, "L") == {"udp *:auto miniupnpd"} and r["L"]["udp *:auto miniupnpd"]["v"] == "on 45000", g + "a port kept in the kernel's range is listed as auto, with its number (got %s)" % diffs(r, "L"))
        accept(); k = k.replace(":45000", ":46500"); tick(shell, 4600, k); j, l, r = tick(shell, 4900, k)
        ok(j["unreviewed"] == 0 and not l and r["L"]["udp *:auto miniupnpd"]["v"] == "on 46500", g + "once accepted, another number after a restart is no change")

        # ---- addresses
        started(shell)
        j, l, r = tick(shell, 2000, steady("198.51.100.9"), ips=IP4 % "198.51.100.9"); j, l, r = tick(shell, 2300, steady("198.51.100.9"), ips=IP4 % "198.51.100.9")
        ok(j["unreviewed"] == 0 and not l, g + "a new ISP address is not a new port")
        down = re.sub(r"22: eth0.*\n", "", IP4 % WANIP)
        for u in (2600, 2900, 3200): j, l, r = tick(shell, u, steady("198.51.100.9"), ips=down)
        ok(j["unreviewed"] == 0 and not l, g + "the internet down while a program still holds the old address: not a new port")
        v6 = (IP4 % WANIP + "30: br52    inet 192.168.52.1/24 brd 192.168.52.255 scope global br52\\       valid_lft forever\n"
              "29: br0    inet6 2001:db8:aaaa:bbbb:cccc:dddd:eeee:1/64 scope global \\       valid_lft forever\n29: br0    inet6 fe80::1/64 scope link \\       valid_lft forever\n")
        net6 = (steady() + tcp("2001:db8:aaaa:bbbb:cccc:dddd:eeee:1:8443", "3601/httpds") + udp("fe80::1:546", "900/odhcp6c") + udp("192.168.52.1:53", "31935/dnsmasq")
                + tcp("::1:53", "31935/dnsmasq") + tcp("::ffff:192.168.50.1:80", "3602/httpd") + udp("0.0.0.0:51000", "-"))
        tick(shell, 3500, net6, ips=v6); j, l, r = tick(shell, 3800, net6, ips=v6)
        ok(diffs(r, "L") == {"udp link:546 odhcp6c", "udp br52:53 dnsmasq", "udp *:auto -"},
           g + "IPv6 by its interface (the LAN's own is the known port), link-local as link, a guest bridge by name, no owner as - (got %s)" % sorted(diffs(r, "L")))

        # ---- programs
        tmpx = EXE + exe(950, "/tmp/.x/dnsmasq")
        j, l, r = started(shell, net=steady() + udp("0.0.0.0:54", "950/dnsmasq"),
                          ex=tmpx + exe(960, "/tmp/mnt/sda1/entware/sbin/lighttpd") + exe(970, "/jffs/addons/a/d"), opt="/tmp/mnt/sda1/entware")
        b = open(BASE).read()
        ok(diffs(r, "P") == {"/tmp/.x/dnsmasq"} and "P\t/opt/sbin/lighttpd\t" in b and "P\t/jffs/addons/a/d\t" in b and "7 port(s) and 2 program(s)" in "".join(l)
           and "/tmp/.x" not in b,
           g + "first pass: Entware (as /opt) and add-ons adopted, a program in /tmp is not (got %s / %s)" % (diffs(r, "P"), l[:1]))
        ok(diffs(r, "L") == {"udp *:54 /tmp/.x/dnsmasq"}, g + "nor is the port it opened, which names its path whatever it calls itself (got %s)" % diffs(r, "L"))
        j, l, r = started(shell); j, l, r = tick(shell, 1900, ex=EXE + exe(980, "/tmp/evil") + exe(981, "/usr/sbin/httpd (deleted)") + exe(982, "/opt/bin/x"))
        ok(diffs(r, "P") == {"/tmp/evil", "/usr/sbin/httpd (deleted)"} and "added program /tmp/evil" in "".join(l),
           g + "a program in /tmp and one whose file was deleted are listed at the first check, an add-on is not yet (got %s)" % diffs(r, "P"))
        j, l, r = tick(shell, 2200, ex=EXE + exe(982, "/opt/bin/x"))
        ok(diffs(r, "P") == {"/opt/bin/x"}, g + "...and is at the second")
        j, l, r = started(shell, ex=EXE + exe(990, "/tmp/opt/bin/y"))
        ok(diffs(r, "P") == {"/tmp/opt/bin/y"}, g + "/opt without a disk behind it is /tmp: never adopted")

        # ---- rules
        put(RULES, "ignore prog:/tmp/opt/*\nignore listen:tcp *:18017 *\n"); seal(); j, l, r = tick(shell, 1900, ex=EXE + exe(990, "/tmp/opt/bin/y"))
        ok(not r["P"] and "tcp *:18017 wanduck" not in r["L"] and len(r["L"]) == 6 and j["unreviewed"] == 0, g + "ignore rules for a port and for a program (got %s)" % sorted(r["L"]))

        # ---- a reboot, then Accept all at the first check after it
        started(shell); shutil.rmtree(T); os.makedirs(T)
        j, l, r = tick(shell, 400); ok(set(r["L"]) == STEADY and j["unreviewed"] == 0 and not l, g + "after a reboot the accepted ports are there at the first check")
        accept(); quiet = True
        for u in (700, 1000, 1300): j, l, r = tick(shell, u); quiet = quiet and j["unreviewed"] == 0 and not l
        ok(quiet, g + "Accept all right after a reboot loses none of them")
        j, l, r = tick(shell, 1600, fail=True)
        ok(j["unreviewed"] == 0 and not l and set(r["L"]) == STEADY, g + "a port list that cannot be read is no change")
        # ---- an altered baseline brings nothing along
        open(BASE, "a").write("L\ttcp *:6666 evil\ton\n"); j, l, r = tick(shell, 1900)
        ok(j["seal"] == "changed" and "L\ttcp *:6666 evil" not in open(os.path.join(T, "review.inv")).read(), g + "a row written into the baseline behind the page is not carried into the next Accept")
        put(os.path.join(NV, "rwatch_review"), "0")
        # 2027-01-01: review.lock is the lock file of a check (flock), not a note. It stays, empty: a check that still
        # runs when the switch goes off holds it, and a removed file would let a second check start beside it
        j, l, r = tick(shell, 2200); left = [f for f in os.listdir(T) if f.startswith("review.") and f != "review.lock"]
        lk = os.path.join(T, "review.lock")
        ok(j is None and not left and (not os.path.exists(lk) or os.path.getsize(lk) == 0),
           g + "the review switched off leaves no note behind, only its empty lock file (got %s)" % left)

    # ---- nothing is sent or stored elsewhere: the rows live in the review's own files only
    live = block[block.index("# REAPER-REVIEW-LIVE"):block.index("# every candidate, unclassified")]
    ok(not re.search(r"\b(curl|wget|nc|uci|nvram set|_ntf|logger)\b", live), "the collector only reads: no network, no setting, no log")
    ok(live.count(">") and not re.search(r">\s*/(jffs|mnt|opt)", live), "and writes to the review's RAM folder only")

    # ---- httpd: the rule check
    web = read("httpd/web.c"); ok(web.count('strchr("SAKECNLP"') == 2 and 'strchr("SAKECN",' not in web, "httpd accepts both kinds one by one and in a selection")
    a = web.index("static int rview_rules_ok(const char *s)"); fn = web[a:web.index("\n}\n", a) + 3]
    CC = shutil.which("gcc") or shutil.which("cc")
    if CC:
        put(W + "/r.c", "#include <stdio.h>\n#include <string.h>\n#define RVIEW_RULES_MAX 100\n#define RVIEW_RULES_BYTES 8192\n" + fn +
            'int main(int c,char**v){for(int i=1;i<c;i++)printf("%d ",rview_rules_ok(v[i]));return 0;}\n')
        subprocess.run([CC, "-o", W + "/r", W + "/r.c"], check=True)
        out = subprocess.run([W + "/r", "ignore listen:tcp *:80 *", "ignore prog:/opt/*", "hash listen:tcp *:80 *", "exist prog:/opt/*", "hash nvram:x", "ignore other:x"], capture_output=True, text=True).stdout
        ok(out.split() == ["0", "0", "-1", "-1", "0", "-1"], "httpd saves listen: and prog: with ignore only (got %s)" % out)
    # ---- the page
    pg = read("www/Reaper_Firewall.asp"); NODE = shutil.which("node") or shutil.which("nodejs")
    ok("L:`<#RFW_437#>`,P:`<#RFW_438#>`" in pg and pg.count("rvlivenote") == 3, "the page names both kinds and explains the two patterns")
    if NODE:
        def fnc(name): i = pg.index("function %s(" % name); return pg[i:pg.index("\n", i) if pg[i:pg.index("\n", i)].endswith("}") else pg.index("\n}\n", i) + 2]
        js = ("var RV_WHY={live:'LIVE',mode:'MODE',name:'NAME',sec:'SEC'},RV_SEC='passw';" + fnc("rvRuleWhy") + fnc("rvLiveText") +
              ";console.log(JSON.stringify([rvRuleWhy('ignore','listen:tcp *:80 *'),rvRuleWhy('hash','prog:/opt/x'),rvRuleWhy('hash','nvram:a'),rvLiveText('on'),rvLiveText('on 45000 45001'),rvLiveText('off'),rvLiveText('on <b>')]))")
        out = subprocess.run([NODE, "-e", js], capture_output=True, text=True)
        ok(out.returncode == 0 and json.loads(out.stdout) == ["", "LIVE", "", "<#RFW_439#>", "<#RFW_439#> (45000, 45001)", "<#RFW_440#>", "<#RFW_439#>"], "the page's rule check and value text (got %s%s)" % (out.stdout.strip(), out.stderr[-200:]))
finally:
    shutil.rmtree(W, ignore_errors=True)
print("%d ok, %d failed" % (n_ok, len(bad)))
sys.exit(1 if bad else 0)
