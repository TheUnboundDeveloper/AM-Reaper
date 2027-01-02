#!/usr/bin/env python3
"""Alerts: the hardened sender (2026-12-11; tags REAPER-ALERT-GLOB, -REPLY, -SEV, -PERM, -LOCK, -SEEN, -PAIR, -KEEP,
-ORDER, -TOPIC16 in the source). 7b: on ntfy.sh without an access token an ntfy topic needs 16 or more characters. The feature itself is checked by test_alerts_20261209.py; this file checks what changed.

WHY. Firewall > Alerts sends security events to the administrator off the network. A review found ways in which an
alert could be lost, held back, silenced or sent to the wrong place:
  - curl read [ ] { } in a webhook address as a range of addresses, and the reply of the alert service was written
    to the RAM disk with no size limit;
  - anybody on the LAN can raise "login locked" events with wrong passwords; twenty of them used up the hour's
    messages, and a real alert then waited up to an hour;
  - events whose switch was off, and bursts of new devices, filled the 200 places of the queue; what came after
    was only counted, and the count was erased before any message had carried it;
  - a message the service refuses for good (HTTP 400) was tried again for 24 hours at the head of its channel and
    held everything behind it; a detail cut inside a multi-byte character made such a message;
  - the lock of a killed run stopped the sender until a reboot when its process number was alive again in another
    program;
  - alerts could be switched off, or sent elsewhere, outside the Alerts tab (the stock settings handler, a settings
    import, a restore, a shell) and nobody was told;
  - "Find chat ID" took whoever wrote to the Telegram bot last;
  - a saved secret that the page keeps with "*" was kept also when the same request changed the server it goes to;
  - a settings import of every section could leave alerts switched on with no sender job.

WHAT CHANGED. One revision of the sender (wallguard/rnotify.sh) with its C side (shared/reaper_alert.h, gkd, rc,
httpd) and the page: "globoff" in every curl config and brackets refused; no reply stored; every event has a class
(critical / important / informational) that decides its room in the queue (200 / 160 / 100) and whether its message
may use the ten messages an hour kept for critical events; the switch is read before an event is queued; many new
devices in one sweep are one event; a message refused for good goes after one more try; details are printable
ASCII; the lock has an owner and an age; the sender keeps its own record of the alert settings and tells the
PREVIOUS destinations when they change behind its back; pairing is by a one-time code; a kept secret stays with its
server; the settings import restarts the sender first; three new page strings and two reworded ones in 25 packs.

WHAT IT DOES. Runs the real rnotify.sh under sh and, when busybox is installed, under busybox ash with BusyBox awk,
sed and tr (the router's kind of tools), with stand-ins for nvram, curl, cru and logger - no service is contacted.
(One lock case needs a lock older than 900 s; a freshly booted test host cannot have one, so for that case alone a
copy of the script reads the uptime from a stand-in file.) Builds shared/reaper_alert.h and the pieces cut from
httpd/web.c and gkd/gkd.c on the host and drives them. Runs the page's pairing script under node when it is
installed. Reads the 25 language packs.
  1  curl configuration            6  pairing by code (script and page)
  2  classes and room              7  a kept secret and its server
  3  refused for good, ASCII       8  state files of the release before
  4  the lock                      9  the settings import restarts the sender first
  5  changed outside the tab      10  the language packs
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router - or no C
compiler / sh). busybox and node are optional: their part is left out with a note."""
import json, os, re, shutil, stat, subprocess, sys, tempfile, time

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
SH_FILE = os.path.join(SRC, "wallguard", "rnotify.sh") if SRC else ""
if not SRC or not all(os.path.isfile(os.path.join(SRC, *p)) for p in (("wallguard", "rnotify.sh"), ("shared", "reaper_alert.h"), ("httpd", "web.c"))):
    skip("no router tree with wallguard/rnotify.sh, shared/reaper_alert.h and httpd/web.c (argv[1] or REAPER_ROUTER_SRC)")
CC = shutil.which("gcc") or shutil.which("cc")
SH = shutil.which("sh")
if not CC or not SH:
    skip("no C compiler or no POSIX sh on the host")
BB = shutil.which("busybox")
NODE = shutil.which("node") or shutil.which("nodejs")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:700] if detail != "" else ""))
def note(msg):
    print("note: " + msg)

def rd(*rel):
    p = os.path.join(SRC, *rel)
    return open(p, encoding="latin1").read() if os.path.isfile(p) else ""
def wr(path, data, mode=None):
    if isinstance(data, bytes):
        with open(path, "wb") as f:
            f.write(data)
    else:
        with open(path, "w", encoding="latin1", newline="\n") as f:
            f.write(data)
    if mode is not None:
        os.chmod(path, mode)
def run(cmd, timeout=30, **kw):
    try:
        return subprocess.run(cmd, capture_output=True, timeout=timeout, **kw)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, b"TIMEOUT", b"TIMEOUT")
def out_of(cmd, **kw):
    return run(cmd, **kw).stdout.decode("latin1")
def cut(text, start, end):
    a = text.find(start)
    b = text.find(end, a + len(start)) if a >= 0 else -1
    return text[a:b] if 0 <= a < b else ""
def cc(src_path, bin_path, *flags):
    return run([CC, "-Wall", "-O2"] + list(flags) + ["-o", bin_path, src_path], timeout=120)

rn, web, hdr, gkd, rcn = rd("wallguard", "rnotify.sh"), rd("httpd", "web.c"), rd("shared", "reaper_alert.h"), rd("gkd", "gkd.c"), rd("rc", "rnotify.c")

T = 1800000000
DEST = ("ntfy server=ntfy.example.org topic=topic_1 token=tk_AAAA\n"
        "tg token=123456%3AAAAA_bbbb chat=-1001\n"
        "mail host=smtp.example.org port=465 sec=tls user=u%40example.org pass=p%22w%5Cd from=r%40example.org to=a%40example.org\n"
        "hook url=https%3A%2F%2Fhook.example.org%2Fx fmt=json auth=Bearer%20abc\n")
OTHER = "hook url=https%3A%2F%2Fother.example.net%2Fy fmt=json\n"
ALLCH = "ntfy:1:1,tg:1:1,mail:1:1,hook:1:1"
EV16 = ["review-change", "review-seal", "login-lock", "login-fail", "login-new", "fw-apply", "fw-revert", "watch-critical",
        "setting-change", "new-device", "wan-down", "wan-up", "boot", "watch-fail", "watch-ok", "fw-update",
        "warden-self", "warden-out", "dread-block", "mesh-node"]	# 2026-12-16 (REAPER-ALERT-BLOCKS, REAPER-AIMESH-NODELOG): 20 of them now

# ---------------------------------------------------------------------------------------------- the stand-ins
NVRAM_STUB = '#!/bin/sh\n[ "$1" = get ] && [ -f "$RN_NV/$2" ] && cat "$RN_NV/$2"\nexit 0\n'
CRU_STUB = '#!/bin/sh\necho "cru $*" >> "$RN_CAP/cru.log"\n'
LOGGER_STUB = '#!/bin/sh\necho "$*" >> "$RN_CAP/logger.log"\n'
# curl: contacts nothing. Records its arguments, a copy of the -K config, of the file that config names as the
# message, and where the reply was to go. Then it answers as the test asked: next.code (HTTP status, default 200),
# next.exit (exit code, default 0), next.reply (the body for -o); rules / payrules hold lines "<needle> <exit>
# <status>" - the first whose needle is in the config (rules) or in the message (payrules) decides.
CURL_STUB = r'''#!/bin/sh
n=$(cat "$RN_CAP/n" 2>/dev/null); n=$((${n:-0} + 1)); echo "$n" > "$RN_CAP/n"
printf '%s\n' "$@" > "$RN_CAP/$n.argv"
cfg=; out=; w=
while [ $# -gt 0 ]; do
  case "$1" in
  -K) cfg=$2; shift ;;
  -o) out=$2; shift ;;
  -w) w=$2; shift ;;
  --max-time) shift ;;
  esac
  shift
done
code=200; [ -f "$RN_CAP/next.code" ] && code=$(cat "$RN_CAP/next.code")
ex=0; [ -f "$RN_CAP/next.exit" ] && ex=$(cat "$RN_CAP/next.exit")
if [ -n "$cfg" ] && [ -f "$cfg" ]; then
  cp "$cfg" "$RN_CAP/$n.cfg"
  sed -n 's/^data-binary = "@\(.*\)"$/\1/p; s/^data-urlencode = "text@\(.*\)"$/\1/p; s/^upload-file = "\(.*\)"$/\1/p' "$cfg" | while read -r f; do
    [ -f "$f" ] && cp "$f" "$RN_CAP/$n.pay"
  done
  if [ -f "$RN_CAP/rules" ]; then
    while read -r needle e c; do
      if grep -q -F -- "$needle" "$cfg"; then ex=$e; code=$c; break; fi
    done < "$RN_CAP/rules"
  fi
  if [ -f "$RN_CAP/payrules" ] && [ -f "$RN_CAP/$n.pay" ]; then
    while read -r needle e c; do
      if grep -q -F -- "$needle" "$RN_CAP/$n.pay"; then ex=$e; code=$c; break; fi
    done < "$RN_CAP/payrules"
  fi
fi
echo "$out" > "$RN_CAP/$n.out"
if [ -n "$out" ] && [ "$out" != /dev/null ]; then
  if [ -f "$RN_CAP/next.reply" ]; then cp "$RN_CAP/next.reply" "$out"; else : > "$out"; fi
fi
[ -n "$w" ] && printf '%s' "$code"
exit "$ex"
'''
# a curl that waits until the test lets it go (at most 15 s), then is the stand-in above
SLOW_STUB = r'''#!/bin/sh
t0=$(date +%s)
while [ ! -e "$RN_CAP/go" ] && [ $(($(date +%s) - t0)) -lt 15 ]; do sleep 0.1 2>/dev/null || sleep 1; done
exec "$(dirname "$0")/curl" "$@"
'''

class Box:
    """One shell with its tools, and the folders the script works in: d (the RAM folder), j (the /jffs folder),
    nv (one file per nvram setting), cap (what the stand-ins recorded)."""
    def __init__(self, tag, argv, path):
        self.tag, self.argv, self.path = tag, argv, path
        self.S = os.path.join(WORK, "box_" + tag)
        self.d, self.j, self.nvd, self.cap = (os.path.join(self.S, n) for n in ("d", "j", "nv", "cap"))
        os.makedirs(self.S)
        self.havelog = False
    def reset(self):
        for p in (self.d, self.j, self.nvd, self.cap):
            shutil.rmtree(p, ignore_errors=True); os.makedirs(p)
        os.chmod(self.d, 0o700)
        self.nv(rnotify_enable="1", sw_mode="1", rnotify_detail="1", ntp_ready="1", rnotify_ch=ALLCH, rnotify_ev=",".join(EV16), lan_hostname="Router-1")
        self.dest(DEST)
    def nv(self, **kw):
        for k, v in kw.items():
            wr(os.path.join(self.nvd, k), v)
    def dest(self, text):
        wr(os.path.join(self.j, "dest"), text)
    def put(self, name, text):
        wr(os.path.join(self.cap, name), text)
    def env(self, now=None, curl=None, extra=None):
        e = {"PATH": self.path, "HOME": self.S, "LC_ALL": "C", "TZ": "UTC", "RN_NV": self.nvd, "RN_CAP": self.cap,
             "RNOTIFY_DIR": self.d, "RNOTIFY_JFFS": self.j, "RNOTIFY_NVRAM": os.path.join(STUB, "nvram"),
             "RNOTIFY_CURL": curl or os.path.join(STUB, "curl"), "RNOTIFY_CRU": os.path.join(STUB, "cru")}
        if now is not None:
            e["RNOTIFY_NOW"] = str(now)
            e["RNOTIFY_FULL"] = "1"	# REAPER-ALERT-IDLE: every run does the full round (cadence: test_alerts_idle_20261221.py)
        if extra:
            e.update(extra)
        return e
    def rn(self, *args, now=None, curl=None, script=None, extra=None):
        return run(self.argv + [script or SH_FILE] + list(args), env=self.env(now, curl, extra))
    def out(self, *args, **kw):
        return self.rn(*args, **kw).stdout.decode("latin1").strip()
    def ncalls(self):
        p = os.path.join(self.cap, "n")
        return int(open(p).read().strip() or 0) if os.path.exists(p) else 0
    def _cap(self, i, ext):
        p = os.path.join(self.cap, "%d.%s" % (i, ext))
        return open(p, "rb").read() if os.path.exists(p) else b""
    def cfg(self, i): return self._cap(i, "cfg").decode("latin1")
    def payb(self, i): return self._cap(i, "pay")
    def pay(self, i): return self._cap(i, "pay").decode("latin1")
    def args(self, i): return self._cap(i, "argv").decode("latin1").split("\n")[:-1]
    def outarg(self, i): return self._cap(i, "out").decode("latin1").strip()
    def cfgs(self): return [self.cfg(i) for i in range(1, self.ncalls() + 1)]
    def pays(self): return [self.pay(i) for i in range(1, self.ncalls() + 1)]
    def qf(self, epoch, n, event, detail=""):
        """one queue file, as reaper_alert() in C writes it"""
        os.makedirs(os.path.join(self.d, "q"), exist_ok=True)
        data = ("%d\t%s\t" % (epoch, event)).encode() + (detail if isinstance(detail, bytes) else detail.encode()) + b"\n"
        wr(os.path.join(self.d, "q", "%d.777.%d" % (epoch, n)), data)
    def qn(self):
        q = os.path.join(self.d, "q")
        return len([f for f in os.listdir(q) if not f.startswith(".")]) if os.path.isdir(q) else 0
    def spn(self, ch):
        p = os.path.join(self.d, "sp", ch)
        return len(os.listdir(p)) if os.path.isdir(p) else 0
    def dfile(self, name):
        p = os.path.join(self.d, name)
        return open(p).read().strip() if os.path.isfile(p) else None
    def jfile(self, name):
        p = os.path.join(self.j, name)
        return open(p, "rb").read().decode("latin1") if os.path.isfile(p) and not os.path.islink(p) else None
    def log(self):
        p = os.path.join(self.cap, "logger.log")
        return open(p).read() if os.path.exists(p) else ""
    def cru(self):
        p = os.path.join(self.cap, "cru.log")
        return open(p).read() if os.path.exists(p) else ""

# ============================================================================================ 1  curl configuration
BRACKETS = [("https%3A%2F%2Fh.example.com%2Fx%5B1-3%5D", "[1-3]"), ("https%3A%2F%2Fh.example.com%2F%7Ba%2Cb%7D", "{a,b}"),
            ("https%3A%2F%2Fh.example.com%2Fa%5D", "a lone ]"), ("https%3A%2F%2Fh.example.com%2Fa%7D", "a lone }"),
            ("https%3A%2F%2F%5B2001%3Adb8%3A%3A1%5D%2Fx", "an IPv6 literal as the host")]
def case_curl(b):
    t = "1 curl [%s]: " % b.tag
    b.reset()
    for c in ("ntfy", "tg", "mail", "hook"):
        b.rn("test", c)
    b.put("next.reply", '{"ok":true,"result":[]}')
    b.rn("tgpair", "123456")
    n = b.ncalls()
    cfgs, outs = b.cfgs(), [b.outarg(i) for i in range(1, n + 1)]
    check(t + "four test messages and one pairing request make five curl calls", n == 5, n)
    check(t + "globoff is the first line of every config the script writes (ntfy, Telegram, mail, webhook, pairing)",
          n == 5 and all(c.split("\n", 1)[0] == "globoff" for c in cfgs), [c[:30] for c in cfgs])
    check(t + "-q is the first argument of every call, so a .curlrc adds nothing; every call still reads its settings from a file (-K)",
          n == 5 and all(b.args(i)[:1] == ["-q"] and "-K" in b.args(i) for i in range(1, 6)), [b.args(i)[:3] for i in range(1, n + 1)])
    check(t + "a send does not store the service's reply: -o /dev/null", outs[:4] == ["/dev/null"] * 4, outs)
    check(t + "the one reply that is read (pairing) goes to a file in the work folder and has a size limit; a send has no such limit",
          n == 5 and outs[4].startswith(b.d + "/") and "\nmax-filesize = 1048576\n" in cfgs[4] and not any("max-filesize" in c for c in cfgs[:4]),
          (outs[4:], cfgs[4:]))
    left = [f for f in os.listdir(b.d) if re.match(r"^(out|pair|cfg|pay|t)\.", f)]
    check(t + "no reply, config or message file is left in the work folder", not left, left)
    res = []
    for u, what in BRACKETS:
        b.reset(); b.dest("hook url=%s fmt=json\n" % u)
        res.append((what, b.out("test", "hook"), b.ncalls()))
    check(t + "a webhook address with [ ] { } is refused by the script: 'not set up', and curl is not started",
          [r[1:] for r in res] == [("err not set up", 0)] * len(BRACKETS), res)
    b.reset(); b.dest("hook url=https%3A%2F%2Fh.example.com%2Fa%3Fb%3D1%26c%3D%2520 fmt=json\n")
    r = b.out("test", "hook")
    check(t + "an ordinary webhook address (a query, & and %20) is still sent",
          r == "ok" and '\nurl = "https://h.example.com/a?b=1&c=%20"\n' in b.cfg(1), (r, b.cfg(1)))

# ============================================================================================ 2  classes and room
def case_classes(b):
    t = "2 classes [%s]: " % b.tag
    # ---- the switch is read before anything is queued
    b.reset(); b.nv(rnotify_ev="")
    b.rn("emit", "new-device", "00:00:5e:00:53:01", now=T); b.rn("emit", "device-burst", "9 more new devices", now=T + 1)
    q1 = b.qn()
    b.rn("emit", "alerts-changed", "x", now=T + 2); b.rn("emit", "review-seal", "y", now=T + 3)
    q2 = b.qn()
    b.nv(rnotify_ev="-"); b.rn("emit", "review-seal", "z", now=T + 4)
    q3 = b.qn()
    b.nv(rnotify_ev="new-device")
    b.rn("emit", "device-burst", "12 more new devices", now=T + 5); b.rn("emit", "new-device", "m", now=T + 6); b.rn("emit", "review-seal", "n", now=T + 7)
    q4 = b.qn()
    check(t + "emit queues nothing for an event whose switch is off (new device and its burst in the starting set; a critical one with every event off); "
              "the notice of changed settings has no switch; the burst follows the switch of 'new device'",
          (q1, q2, q3, q4) == (0, 2, 2, 4), (q1, q2, q3, q4))
    # ---- room by class
    b.reset(); b.nv(rnotify_ch="hook:1:1")
    for i in range(98): b.qf(T, i, "new-device", "d%d" % i)
    for k in range(4): b.rn("emit", "new-device", "e%d" % k, now=T + 1 + k)
    r1 = (b.qn(), b.dfile("dropped"))
    for i in range(58): b.qf(T + 10, i, "login-lock", "l%d" % i)
    for k in range(4): b.rn("emit", "login-lock", "m%d" % k, now=T + 21 + k)
    b.rn("emit", "new-device", "late", now=T + 30)
    r2 = (b.qn(), b.dfile("dropped"))
    for i in range(38): b.qf(T + 40, i, "review-seal", "s%d" % i)
    for k in range(4): b.rn("emit", "review-seal", "t%d" % k, now=T + 51 + k)
    r3 = (b.qn(), b.dfile("dropped"))
    check(t + "room in the queue by class: an informational event is queued while fewer than 100 wait, an important one below 160, "
              "a critical one up to 200 - what finds no room is counted",
          (r1, r2, r3) == ((100, "2"), (160, "5"), (200, "7")), (r1, r2, r3))
    if b.havelog:
        check(t + "the full queue is logged once, not once per event", b.log().count("the alert queue is full") == 1, b.log())
    b.rn("run", now=T + 600)
    p = b.pay(1)
    check(t + "the next message carries all three kinds and the count of what was left out; only then is the count removed",
          b.ncalls() == 1 and "(x100)" in p and "(x60)" in p and "(x40)" in p and "7 event(s) were dropped" in p and b.dfile("dropped") is None, p[:600])
    # ---- the flood: a host without a login raises one "login locked" a minute and uses up the hour's 20 messages
    b.reset(); b.nv(rnotify_ch="hook:1:1", rnotify_ev="")
    for m in range(21):
        b.qf(T + 60 * m, m, "login-lock", "5 failed logins from 192.0.2.%d" % (m + 1)); b.rn("run", now=T + 60 * m)
    used = (b.ncalls(), b.qn())
    b.qf(T + 60 * 21, 999, "review-seal", "the baseline is missing"); b.rn("run", now=T + 60 * 21)
    n = b.ncalls(); p = b.pay(n); sent = (b.dfile("sent") or "").split("\n")
    # review 2026-12-20 (D-7): the 21st flood event is the hour's one important event allowed into the critical room
    check(t + "the flood gets its 20 messages and the 21st event goes once from the critical room; a critical event queued then leaves in the same "
              "minute, from the allowance kept for critical events (the first Alerts build: an hour later)",
          used == (21, 0) and n == 22 and "baseline or the watch rules" in p and b.qn() == 0
          and sent[-1] == "%d c" % (T + 60 * 21) and len([l for l in sent if l.endswith(" o")]) == 20
          and len([l for l in sent if l.endswith(" c")]) == 2, (used, n, sent[-3:], p[:300]))
    b.qf(T + 60 * 22, 1000, "login-lock", "5 failed logins from 192.0.2.99"); b.rn("run", now=T + 60 * 22)
    check(t + "the flood itself gets nothing more out of that allowance: its next event waits", (b.ncalls(), b.qn()) == (22, 1), (b.ncalls(), b.qn()))
    # ---- the allowance for critical events has an end too; lines of the release before count as ordinary ones
    b.reset(); b.nv(rnotify_ch="hook:1:1")
    wr(os.path.join(b.d, "sent"), "".join("%d\n" % (T - 100 - i) for i in range(20)) + "".join("%d c\n" % (T - 50 - i) for i in range(9)))
    b.qf(T, 1, "review-seal", "one"); b.rn("run", now=T)
    a1 = (b.ncalls(), b.qn())
    b.qf(T + 60, 2, "review-seal", "two"); b.rn("run", now=T + 60)
    a2 = (b.ncalls(), b.qn())
    b.rn("run", now=T + 3700)
    check(t + "20 lines without a letter (the old form) are the ordinary allowance; the tenth critical message of the hour leaves, "
              "the eleventh waits, and goes out when the hour is over - none is lost",
          a1 == (1, 0) and a2 == (1, 1) and (b.ncalls(), b.qn()) == (2, 0) and "one" in b.pay(1) and "two" in b.pay(2), (a1, a2, b.ncalls(), b.qn()))
    # ---- the count of dropped events survives until a message has carried it
    b.reset(); b.nv(rnotify_ch="hook:1:1"); os.makedirs(os.path.join(b.d, "q"))
    wr(os.path.join(b.d, "dropped"), "7\n"); wr(os.path.join(b.d, "sent"), "".join("%d o\n" % (T - 100 - i) for i in range(20)))
    b.rn("run", now=T)
    d1 = (b.ncalls(), b.dfile("dropped"))
    if b.havelog:
        check(t + "drops counted by the C sources are logged by the sender, once", b.log().count("the alert queue was full") == 1, b.log())
    b.rn("run", now=T + 3700)
    p = b.pay(1)
    check(t + "allowance used and queue empty: nothing is sent and the count of 7 stays; an hour later one message says "
              "'7 event(s) were dropped', and only then the count goes",
          d1 == (0, "7") and b.ncalls() == 1 and "7 event(s) were dropped: the queue was full" in p and "Router-1: 7 event(s) were dropped" in p
          and b.dfile("dropped") is None, (d1, b.ncalls(), p[:300]))
    b.reset(); b.nv(rnotify_ch="hook:1:4"); os.makedirs(os.path.join(b.d, "q")); wr(os.path.join(b.d, "dropped"), "3\n")
    b.rn("run", now=T)
    d2 = (b.ncalls(), b.dfile("dropped"))
    b.qf(T + 60, 1, "review-seal", "x"); b.rn("run", now=T + 60)
    check(t + "a destination that takes only critical messages gets no message of the count alone; the count stays and the next critical message carries it",
          d2 == (0, "3") and b.ncalls() == 1 and "3 event(s) were dropped" in b.pay(1) and b.dfile("dropped") is None, (d2, b.ncalls(), b.pay(1)[:300]))
    # ---- 200 queue files of a switched-off event, then two real events
    b.reset(); b.nv(rnotify_ch="hook:1:1", rnotify_ev="")
    for i in range(200): b.qf(T, i, "new-device", "00:00:5e:00:53:%02x made up" % (i % 256))
    b.rn("emit", "review-seal", "the baseline was altered", now=T + 1); b.rn("emit", "login-lock", "5 failed logins from 192.0.2.7", now=T + 2)
    b.rn("run", now=T + 60)
    check(t + "a queue filled with 200 events whose switch is off: the two real events that found it full are not lost without a trace - "
              "one message says 2 were dropped, and the queue is empty again",
          b.ncalls() == 1 and "2 event(s) were dropped" in b.pay(1) and b.qn() == 0, (b.ncalls(), b.pay(1)[:300], b.qn()))

# ============================================================================================ 3  refused for good
def case_perm(b):
    t = "3 refused [%s]: " % b.tag
    res, logs = {}, {}
    for code in ("400", "413", "422"):
        b.reset(); b.nv(rnotify_ch="hook:1:1"); b.put("payrules", "POISON 0 %s\n" % code)
        b.qf(T, 1, "new-device", "POISON"); b.rn("run", now=T)
        a = (b.spn("hook"), b.ncalls())
        b.qf(T + 60, 2, "review-seal", "the baseline is missing"); b.rn("run", now=T + 60)
        crit = len([p for p in b.pays() if "baseline or the watch rules" in p])
        res[code] = (a, (b.spn("hook"), b.ncalls()), crit)
        logs[code] = b.log()
    check(t + "HTTP 400 / 413 / 422: the message is kept once (1 waiting, 1 call), dropped at the one retry, and the critical "
              "message behind it leaves in that same run (0 waiting, 3 calls)",
          all(v == ((1, 1), (0, 3), 1) for v in res.values()), res)
    if b.havelog:
        check(t + "the drop is logged once with the status and without a destination",
              all(logs[c].count("hook: the service refused one alert for good (HTTP %s) - dropped after one retry" % c) == 1 and "example" not in logs[c]
                  for c in logs), logs)
    res = {}
    for rule in ("POISON 0 403", "POISON 0 500", "POISON 7 000"):
        b.reset(); b.nv(rnotify_ch="hook:1:1"); b.put("payrules", rule + "\n")
        b.qf(T, 1, "new-device", "POISON")
        for dt in (0, 60, 180): b.rn("run", now=T + dt)
        res[rule] = (b.spn("hook"), b.ncalls())
    check(t + "HTTP 403, HTTP 500 and a network error (a wrong token, a server fault, no connection) keep the long retry: "
              "still waiting after three tries", all(v == (1, 3) for v in res.values()), res)
    b.reset(); b.nv(rnotify_ch="hook:1:1"); b.put("payrules", "POISON 0 400\n")
    for i in range(1, 13):
        sp = os.path.join(b.d, "sp", "hook", "%d.9" % (T - 500 + i)); os.makedirs(sp)
        wr(os.path.join(sp, "title"), "Router-1: x\n"); wr(os.path.join(sp, "body"), "POISON %d\n" % i); wr(os.path.join(sp, "prio"), "2\n")
        wr(os.path.join(sp, "ev"), "[]\n"); wr(os.path.join(sp, "created"), "%d\n" % (T - 500)); wr(os.path.join(sp, "try"), "1 %d\n" % (T - 60))
    b.rn("run", now=T)
    check(t + "twelve refused messages at their retry: one run drops six of them (6 sends on the channel) and leaves the other six for the next run",
          (b.ncalls(), b.spn("hook")) == (6, 6), (b.ncalls(), b.spn("hook")))
    # the bound holds for any mix: five refused ones first, then good ones - still 6 sends in the run, not 5 + 5
    b.reset(); b.nv(rnotify_ch="hook:1:1"); b.put("payrules", "POISON 0 400\n")
    for i in range(1, 13):
        sp = os.path.join(b.d, "sp", "hook", "%d.9" % (T - 500 + i)); os.makedirs(sp)
        wr(os.path.join(sp, "title"), "Router-1: x\n"); wr(os.path.join(sp, "body"), ("POISON %d\n" if i <= 5 else "fine %d\n") % i); wr(os.path.join(sp, "prio"), "2\n")
        wr(os.path.join(sp, "ev"), "[]\n"); wr(os.path.join(sp, "created"), "%d\n" % (T - 500)); wr(os.path.join(sp, "try"), "1 %d\n" % (T - 60))
    b.rn("run", now=T)
    check(t + "five refused messages and then good ones: the run still stops at 6 sends on the channel (five given up, one sent, six waiting)",
          (b.ncalls(), b.spn("hook")) == (6, 6), (b.ncalls(), b.spn("hook")))
    # Telegram says 400 for a chat it cannot find too (a wrong chat ID): its 400 waits for the corrected setting
    b.reset(); b.nv(rnotify_ch="tg:1:1"); b.put("payrules", "POISON 0 400\n")
    b.qf(T, 1, "new-device", "POISON")
    for dt in (0, 60, 180): b.rn("run", now=T + dt)
    check(t + "Telegram's HTTP 400 keeps the long retry (it also means 'chat not found'): still waiting after three tries",
          (b.spn("tg"), b.ncalls()) == (1, 3), (b.spn("tg"), b.ncalls()))
    # ---- details are printable ASCII
    b.reset(); b.nv(rnotify_ch="hook:1:1,tg:1:1")
    b.qf(T, 1, "fw-update", b"version \xff\xfe.1.2_x"); b.rn("run", now=T)
    pays = [b.payb(i) for i in range(1, b.ncalls() + 1)]
    check(t + "a queued detail with bytes that are no text (0xff 0xfe): every message is plain ASCII, the bytes became '?'",
          len(pays) == 2 and all(max(p) < 128 for p in pays) and all(b"version ??.1.2_x" in p for p in pays), pays)
    b.reset(); b.nv(rnotify_ch="hook:1:1")
    b.rn("emit", "fw-apply", b"a" * 199 + b"\xc3\xa9" + b"tail", now=T); b.rn("run", now=T + 60)
    p = b.payb(1)
    check(t + "a detail cut at 200 characters in the middle of a two-byte character: no half character is sent",
          b.ncalls() == 1 and max(p) < 128 and b"a" * 199 + b"?" in p and b"a" * 199 + b"??" not in p, p[-300:])
    b.reset(); b.dest(DEST.replace("fmt=json", "fmt=discord"))
    n = 0
    for ev in EV16 + ["device-burst"]:
        for k in range(4):
            n += 1; b.qf(T, n, ev, "x" * 200)
    b.rn("run", now=T)
    dc = tb = -1
    for i in range(1, b.ncalls() + 1):
        if "hook.example.org" in b.cfg(i):
            try: dc = len(json.loads(b.pay(i))["content"])
            except Exception: dc = -2
        if "api.telegram.org" in b.cfg(i):
            tb = len(b.payb(i))
    check(t + "the largest message (17 kinds of event, four details of 200 characters each, Detailed on) stays under what the services take: "
              "2,000 characters for a Discord webhook, 4,096 bytes for Telegram", 0 < dc <= 2000 and 0 < tb <= 4096, (dc, tb))

# ============================================================================================ 4  the lock
def uptime():
    return int(float(open("/proc/uptime").read().split()[0]))
def case_lock(b):
    t = "4 lock [%s]: " % b.tag
    if not os.path.exists("/proc/uptime"):
        note("no /proc/uptime on this host - the lock cases are left out"); return
    lock = os.path.join(b.d, "lock")
    def one():
        b.reset(); b.nv(rnotify_ch="hook:1:1"); b.qf(T, 1, "review-seal", "x")
    hold_dir = os.path.join(b.S, "hold"); os.makedirs(hold_dir, exist_ok=True)
    wr(os.path.join(hold_dir, "rnotify.sh"), "#!/bin/sh\nwhile :; do sleep 1; done\n", 0o755)
    # the lock's age is the kernel's uptime; a test host that has just started cannot hold a lock of 1000 s, so the
    # age cases run a copy of the script that reads the uptime from a file
    up_copy = os.path.join(b.S, "upcopy"); os.makedirs(up_copy, exist_ok=True)
    wr(os.path.join(up_copy, "rnotify.sh"), rn.replace("< /proc/uptime", '< "$RN_UPTIME"'), 0o755)
    upf = os.path.join(b.S, "uptime"); wr(upf, "5000.00 1.00\n")
    other = subprocess.Popen([shutil.which("sleep") or "sleep", "300"])                   # alive, and not the sender
    holder = subprocess.Popen([SH, os.path.join(hold_dir, "rnotify.sh")], env={"PATH": os.environ.get("PATH", "/usr/bin:/bin")})   # alive, command line names rnotify.sh
    gone = subprocess.Popen([shutil.which("true") or "true"]); gone.wait(timeout=10); dead = gone.pid   # a process number nobody has
    try:
        time.sleep(0.2)
        one(); os.makedirs(lock); wr(os.path.join(lock, "pid"), "%d\n" % other.pid)
        b.rn("run", now=T)
        r1 = (b.ncalls(), os.path.lexists(lock))
        lg = b.log()
        one(); wr(lock, "%d %d\n" % (other.pid, uptime()))
        b.rn("run", now=T)
        r2 = (b.ncalls(), os.path.lexists(lock))
        check(t + "the lock of a process that is alive but is not rnotify.sh (the number was given to another program) is broken and the alert is sent - "
                  "as a lock folder of the release before, and as a young lock file", (r1, r2) == ((1, False), (1, False)) and other.poll() is None, (r1, r2))
        if b.havelog:
            check(t + "the broken lock is logged", "the lock of a run that is gone was removed" in lg, lg)
        one(); wr(lock, "%d %d\n" % (dead, uptime()))
        b.rn("run", now=T)
        r3 = b.ncalls()
        one(); wr(lock, "")
        b.rn("run", now=T)
        r4 = b.ncalls()
        one(); victim = os.path.join(b.S, "victim"); wr(victim, "keep\n"); os.symlink(victim, lock)
        b.rn("run", now=T)
        r5 = (b.ncalls(), open(victim).read(), os.path.islink(lock))
        check(t + "the lock of a dead process, an empty lock file and a link planted as the lock are broken (the link's target is untouched); the alert is sent",
              (r3, r4, r5) == (1, 1, (1, "keep\n", False)), (r3, r4, r5))
        one(); wr(lock, "%d %d\n" % (holder.pid, uptime()))
        b.rn("run", now=T)
        r6 = (b.ncalls(), (open(lock).read().split() or [""])[0] if os.path.isfile(lock) else None, b.qn())
        one(); os.makedirs(lock); wr(os.path.join(lock, "pid"), "%d\n" % holder.pid)
        b.rn("run", now=T)
        r7 = (b.ncalls(), os.path.isdir(lock))
        check(t + "a young lock of a live process that IS rnotify.sh holds: nothing is sent, the lock and the queued event stay - "
                  "as a lock file, and as a lock folder of the release before", (r6, r7) == ((0, str(holder.pid), 1), (0, True)) and holder.poll() is None, (r6, r7))
        check(t + "the script reads the lock's age from the kernel's uptime in one place", rn.count("< /proc/uptime") == 1, rn.count("< /proc/uptime"))
        one(); wr(lock, "%d 4101\n" % holder.pid)                                           # 899 s old
        b.rn("run", now=T, script=os.path.join(up_copy, "rnotify.sh"), extra={"RN_UPTIME": upf})
        r8 = (b.ncalls(), holder.poll() is None)
        one(); wr(lock, "%d 4000\n" % holder.pid)                                           # 1000 s old
        b.rn("run", now=T, script=os.path.join(up_copy, "rnotify.sh"), extra={"RN_UPTIME": upf})
        try: holder.wait(timeout=5)
        except subprocess.TimeoutExpired: pass
        r9 = (b.ncalls(), holder.poll() is not None, os.path.lexists(lock))
        check(t + "the same holder with a lock of 899 s is still respected; at 1000 s (the limit is 900) the stuck run is ended, the lock taken and the alert sent",
              (r8, r9) == ((0, True), (1, True, False)), (r8, r9))
        one(); b.rn("run", now=T)
        left = [f for f in os.listdir(b.d) if f == "lock" or f.startswith(".lk.")]
        check(t + "after an ordinary run no lock and no half-made lock file is left", b.ncalls() == 1 and not left, (b.ncalls(), left))
        # two runs at once: the second one leaves
        one()
        p = subprocess.Popen(b.argv + [SH_FILE, "run"], env=b.env(now=T, curl=os.path.join(STUB, "curl.slow")), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            t0 = time.time()
            while time.time() - t0 < 10 and not (os.path.isfile(lock) and b.qn() == 0 and b.spn("hook") == 1):
                time.sleep(0.02)
            b.qf(T + 1, 2, "watch-critical", "y")
            b.rn("run", now=T + 1)
            mid = (b.ncalls(), b.qn(), os.path.isfile(lock))
            b.put("go", "")
            p.wait(timeout=30)
        finally:
            if p.poll() is None:
                p.kill(); p.wait()
        check(t + "a second run while the first is sending leaves at once and touches nothing (no call, its event still queued, the lock still the first run's); "
                  "the first run finishes and frees the lock", mid == (0, 1, True) and b.ncalls() == 1 and not os.path.lexists(lock), (mid, b.ncalls()))
    finally:
        for pr in (other, holder):
            if pr.poll() is None:
                pr.kill()
            pr.wait()

# ============================================================================================ 5  changed outside the tab
OLD_RE = re.compile(r"ntfy\.example\.org|api\.telegram\.org/bot123456:AAAA_bbbb|smtp\.example\.org|hook\.example\.org")
OUTSIDE = "The change was not made on the Alerts tab"
def case_seen(b):
    t = "5 outside [%s]: " % b.tag
    olds = lambda: len([c for c in b.cfgs() if OLD_RE.search(c)])
    outside = lambda: len([p for p in b.pays() if OUTSIDE in p])
    def st():           # which files the record is, and when they were written
        if b.jfile("seen") is None or b.jfile("seen.dest") is None:
            return None
        return [(s.st_ino, s.st_mtime_ns) for s in (os.stat(os.path.join(b.j, f)) for f in ("seen", "seen.dest"))]
    def tab_prev(when):
        os.makedirs(os.path.join(b.d, "prev"))
        wr(os.path.join(b.d, "prev", "dest"), b.jfile("dest")); wr(os.path.join(b.d, "prev", "ch"), open(os.path.join(b.nvd, "rnotify_ch")).read() + "\n")
        wr(os.path.join(b.d, "prev", "t"), "%d\n" % when)
    b.reset(); b.rn("run", now=T)
    seen = b.jfile("seen") or ""
    modes = [stat.S_IMODE(os.lstat(os.path.join(b.j, f)).st_mode) if os.path.lexists(os.path.join(b.j, f)) else None for f in ("seen", "seen.dest")]
    check(t + "the first run with no record (also: the first run after an upgrade) sends nothing and writes the record: the switch, the channels, "
              "the events and a sum of the destinations, with a root-only copy of the destinations beside it",
          b.ncalls() == 0 and seen.startswith("1|" + ALLCH + "|" + ",".join(EV16) + "|") and b.jfile("seen.dest") == DEST and modes == [0o600, 0o600], (seen, modes))
    s0 = st()
    b.rn("run", now=T + 60); b.rn("run", now=T + 120)
    check(t + "while nothing changes the record is not written again (same file, same time - no wear on the flash)", s0 is not None and st() == s0, (s0, st()))
    # ---- the switch
    b.nv(rnotify_enable="0"); b.rn("run", now=T + 180)
    r1 = (b.ncalls(), olds(), outside(), "Alert settings were changed on the router" in b.pay(1), "d rnotify" in b.cru())
    b.rn("run", now=T + 240)
    r2 = ("d rnotify" in b.cru(), b.jfile("seen"), b.jfile("seen.dest"), os.path.exists(os.path.join(b.d, "prev")), b.ncalls())
    check(t + "alerts switched off behind the sender's back: each of the four destinations as they were gets ONE notice, with the line that the change "
              "was not made on the Alerts tab; the job is not removed before the notice is out",
          r1 == (4, 4, 4, True, False), r1)
    check(t + "the next run removes the job; while alerts are off no record and no copy of the destinations stays on the router",
          r2 == (True, None, None, False, 4), r2)
    if b.havelog:
        check(t + "the sender logs the outside change once, without a destination", b.log().count("changed outside the Alerts tab") == 1 and "example" not in b.log(), b.log())
    # ---- the destinations
    b.reset(); b.rn("run", now=T)
    b.dest(OTHER); b.nv(rnotify_ch="hook:1:1"); b.rn("run", now=T + 60)
    r1 = (b.ncalls(), olds(), outside(), any("other.example.net" in c for c in b.cfgs()))
    r2 = (b.jfile("seen.dest") == OTHER, (b.jfile("seen") or "").startswith("1|hook:1:1|"))
    b.rn("run", now=T + 120)
    check(t + "the destinations and the channels replaced behind its back: the four PREVIOUS destinations are told, the new one gets nothing; "
              "the record then holds the new state and the notice is not repeated", r1 == (4, 4, 4, False) and r2 == (True, True) and b.ncalls() == 4, (r1, r2, b.ncalls()))
    # ---- the event list, and a channel's minimum
    b.reset(); b.rn("run", now=T)
    b.nv(rnotify_ev="-"); b.rn("run", now=T + 60)
    a = (b.ncalls(), outside())
    b.nv(rnotify_ch="ntfy:1:4,tg:1:4,mail:1:4,hook:1:4"); b.rn("run", now=T + 120)
    check(t + "every event switched off behind its back (the switch itself stays on), then every channel's minimum raised: each change is told once",
          a == (4, 4) and (b.ncalls(), outside()) == (8, 8), (a, b.ncalls(), outside()))
    # ---- a Save on the tab: httpd keeps the previous destinations itself and the sender updates its record
    b.reset(); b.rn("run", now=T)
    tab_prev(T + 30); b.dest(OTHER); b.nv(rnotify_ch="hook:1:1")
    b.rn("run", now=T + 60); b.rn("run", now=T + 120)
    check(t + "a change saved on the page: the page's own notice goes out once to the previous destinations - no second notice from the record, "
              "no 'not made on the Alerts tab' line; the record holds the new state",
          (b.ncalls(), olds(), outside()) == (4, 4, 0) and b.jfile("seen.dest") == OTHER, (b.ncalls(), olds(), outside()))
    b.reset(); b.rn("run", now=T)
    tab_prev(T + 59)
    b.rn("run", now=T + 60)                             # the run falls between the page's copy and its write of the settings
    b.dest(OTHER); b.nv(rnotify_ch="hook:1:1"); b.rn("run", now=T + 120)
    a = (b.ncalls(), outside())
    b.nv(rnotify_enable="0"); b.rn("run", now=T + 520)
    check(t + "a run that falls between the page's copy and its write: no second notice a minute later; a change 400 s later with no page behind it is told again, "
              "to the destination of then", a == (4, 0) and b.ncalls() == 5 and "other.example.net" in b.cfg(5) and outside() == 1, (a, b.ncalls(), outside()))
    # ---- nobody to tell; a reboot in between; the clock; planted links
    b.reset(); b.nv(rnotify_ch="ntfy:0:1,tg:0:1,mail:0:1,hook:0:1"); b.rn("run", now=T)
    b.nv(rnotify_enable="0"); b.rn("run", now=T + 60)
    a = b.ncalls()
    b.reset(); b.rn("run", now=T)
    b.nv(rnotify_enable="0"); shutil.rmtree(b.d); os.makedirs(b.d); os.chmod(b.d, 0o700)
    b.rn("run", now=T + 300)
    check(t + "alerts were on with every destination off: nobody to tell, no notice. Switched off and then a reboot before the next run "
              "(the RAM folder is empty, the record is on flash): the four previous destinations are still told",
          a == 0 and (b.ncalls(), olds(), outside()) == (4, 4, 4), (a, b.ncalls(), olds()))
    b.reset(); b.rn("run", now=T)
    b.nv(rnotify_enable="0", ntp_ready="0"); b.rn("run", now=T + 60)
    a = (b.ncalls(), os.path.isdir(os.path.join(b.d, "prev")), "d rnotify" in b.cru())
    b.nv(ntp_ready="1"); b.rn("run", now=T + 120)
    check(t + "while the clock is not set the notice waits (the job stays), and goes out once it is", a == (0, True, False) and b.ncalls() == 4 and olds() == 4, (a, b.ncalls()))
    b.reset(); victim = os.path.join(b.S, "victim2"); wr(victim, "keep\n")
    os.symlink(victim, os.path.join(b.j, "seen")); os.symlink(victim, os.path.join(b.j, "seen.dest"))
    b.rn("run", now=T)
    check(t + "links planted as the record are neither read nor written through",
          open(victim).read() == "keep\n" and not os.path.islink(os.path.join(b.j, "seen")) and not os.path.islink(os.path.join(b.j, "seen.dest")) and b.ncalls() == 0,
          (open(victim).read(), b.ncalls()))

# ============================================================================================ 6  pairing by code
PAIR5 = r'''{"ok":true,"result":[{"update_id":1,"message":{"message_id":1,"from":{"id":111,"is_bot":false,"first_name":"Mallory"},"chat":{"id":111,"first_name":"Mallory","type":"private"},"date":1,"text":"hi"}},{"update_id":2,"message":{"message_id":2,"from":{"id":4242,"is_bot":false,"first_name":"Ann","username":"annx","language_code":"en"},"chat":{"id":4242,"first_name":"Ann","username":"annx","type":"private"},"date":2,"text":"493817"}},{"update_id":3,"message":{"message_id":3,"from":{"id":666,"is_bot":false,"first_name":"Eve"},"chat":{"id":666,"first_name":"Eve","type":"private"},"date":3,"text":"hello 493817"}},{"update_id":4,"message":{"message_id":4,"from":{"id":777,"is_bot":false,"first_name":"x\",\"chat\":{\"id\":999},\"text\":\"493817"},"chat":{"id":777,"first_name":"x\",\"chat\":{\"id\":999},\"text\":\"493817","type":"private"},"date":4,"text":"x\",\"chat\":{\"id\":999,\"type\":\"private\"},\"text\":\"493817"}},{"update_id":5,"message":{"message_id":5,"from":{"id":888,"is_bot":false,"first_name":"Last"},"chat":{"id":888,"first_name":"Last","type":"private"},"date":5,"text":"/start"}}]}
'''
PAIR_GROUP = r'''{
  "ok": true,
  "result": [
    { "update_id": 10,
      "message": { "message_id": 7, "from": { "id": 5, "is_bot": false, "first_name": "Bob" },
        "chat": { "id": -1009001, "title": "Home <b>alerts</b> \"x\" @U@00e9 caf@U@00e9", "type": "supergroup" },
        "date": 9, "text": "00123456" } },
    { "update_id": 11, "message": { "message_id": 8, "chat": { "id": 31337, "type": "private" }, "text": "00123456 " } }
  ]
}
'''.replace("@U@", chr(92) + "u")      # the JSON escape for a letter that is not ASCII, built here: this file is ASCII only
PAIR_TWO = '{"ok":true,"result":[{"update_id":1,"message":{"chat":{"id":1,"type":"private"},"text":"493817"}},{"update_id":2,"message":{"chat":{"id":2,"first_name":"Two","type":"private"},"text":"493817"}}]}\n'
# a post forwarded to the bot: the chat it came through is first, the chat it was written in ("forward_from_chat") after it
PAIR_FWD = ('{"ok":true,"result":[{"update_id":1,"message":{"message_id":1,"from":{"id":4242,"is_bot":false,"first_name":"Ann"},"chat":{"id":4242,"first_name":"Ann","type":"private"},"date":1,"text":"hi"}},'
            '{"update_id":2,"message":{"message_id":2,"from":{"id":555,"is_bot":false,"first_name":"Fwd"},"chat":{"id":555,"first_name":"Fwd","type":"private"},"date":2,'
            '"forward_from_chat":{"id":-100777,"title":"News","type":"channel"},"forward_date":1,"text":"%s"}}]}\n')
def pair_many(with_code):
    res = [{"update_id": i, "message": {"message_id": i, "from": {"id": 9000 + i, "is_bot": False, "first_name": "N%d" % i},
                                        "chat": {"id": 9000 + i, "first_name": "N%d" % i, "type": "private"}, "date": i, "text": "x" * 2300}} for i in range(100 - with_code)]
    if with_code:
        res.insert(50, {"update_id": 500, "message": {"chat": {"id": 4242, "first_name": "Ann", "type": "private"}, "text": "493817"}})
    return json.dumps({"ok": True, "result": res}, separators=(",", ":"))
def case_pair(b):
    t = "6 pairing [%s]: " % b.tag
    b.reset(); b.put("next.reply", PAIR5)
    r = b.out("tgpair", "493817")
    check(t + "five chats wrote to the bot; tgpair <code> answers with the one that sent exactly the code, its type and its name with the user name - "
              "not the newest chat, not a text that only holds the code, not a name or text made to look like a chat", r == "ok 4242 private Ann (@annx)", r)
    check(t + "the request is getUpdates on the bot's address, read from a root-only config; the token is not an argument",
          'url = "https://api.telegram.org/bot123456:AAAA_bbbb/getUpdates?offset=-100"' in b.cfg(1) and not any("AAAA_bbbb" in a for a in b.args(1)), (b.cfg(1), b.args(1)))
    r = b.out("tgpair", "111111")
    check(t + "a code nobody sent: 'none'", r == "err none", r)
    n0 = b.ncalls(); res = []
    for bad in ("", "abc123", "12345", "12345678901", "493817;id", "-493817"):
        res.append((bad, b.out("tgpair", bad) if bad else b.out("tgpair")))
    check(t + "no code, or one that is not 6 to 10 digits, is refused before anything is asked of the bot",
          all(r[1] == "err code" for r in res) and b.ncalls() == n0, (res, b.ncalls() - n0))
    b.put("next.reply", PAIR_GROUP)
    r = b.out("tgpair", "00123456")
    check(t + "indented JSON, a group chat, a title with markup, quotes and \\u escapes: the id, the type, and a name of harmless characters only",
          r == "ok -1009001 supergroup Home balertsb x  caf", r)
    b.put("next.reply", PAIR_TWO)
    r = b.out("tgpair", "493817")
    check(t + "the code sent from two chats: the newer one", r == "ok 2 private Two", r)
    b.put("next.reply", PAIR_FWD % "look at this")
    r1 = b.out("tgpair", "493817")
    b.put("next.reply", PAIR_FWD % "493817")
    r2 = b.out("tgpair", "493817")
    check(t + "a forwarded post that arrives last does not pair anything ('none'); a forwarded post that IS the code pairs the chat that sent it to the bot, "
              "never the chat the post was written in", (r1, r2) == ("err none", "ok 555 private Fwd"), (r1, r2))
    b.put("next.reply", pair_many(0))
    r1 = b.out("tgpair", "493817")
    b.put("next.reply", pair_many(1))
    t0 = time.time(); r2 = b.out("tgpair", "493817"); dt = time.time() - t0
    check(t + "100 waiting updates (about 245 KB): without the code 'none', with it among them the chat is found, in seconds",
          (r1, r2) == ("err none", "ok 4242 private Ann") and dt < 15, (r1, r2, round(dt, 2)))
    b.put("next.reply", '{"ok":false,"error_code":401,"description":"Unauthorized"}\n')
    r1 = b.out("tgpair", "493817")
    b.put("next.exit", "28\n")
    r2 = b.out("tgpair", "493817")
    left = [f for f in os.listdir(b.d) if f.startswith(("pair.", "cfg."))]
    check(t + "a refused token and a failed request say so; no reply file is left behind", (r1, r2) == ("err token", "err curl 28") and not left, (r1, r2, left))

# ============================================================================================ 8  state files of the first Alerts build
def case_upgrade(b):
    t = "8 upgrade [%s]: " % b.tag
    b.reset(); b.nv(rnotify_ch="hook:1:1,ntfy:1:1")
    sp = os.path.join(b.d, "sp", "hook", "%d.4321" % (T - 300))
    for p in (os.path.join(b.d, "q"), sp, os.path.join(b.d, "lock")):
        os.makedirs(p)
    wr(os.path.join(b.d, "q", "%d.1234" % (T - 30)), "%d\tlogin-lock\t5 failed logins from 192.0.2.9\n" % (T - 30))    # as rnotify.sh emit named it
    wr(os.path.join(b.d, "q", "%d.1.0" % (T - 20)), "%d\treview-seal\tthe baseline is missing\n" % (T - 20))           # as reaper_alert() named it
    wr(os.path.join(b.d, "q", "%d.1.1" % (T - 10)), "%d\tno-such-event\tx\n" % (T - 10))
    wr(os.path.join(b.d, "sent"), "".join("%d\n" % (T - 600 - i) for i in range(5)))
    wr(os.path.join(b.d, "dropped"), "2\n"); wr(os.path.join(b.d, "dropped.said"), "")
    wr(os.path.join(sp, "title"), "Router-1: Firewall: rules were applied\n")
    wr(os.path.join(sp, "body"), "10:00 Firewall: rules were applied\nReview on the router: Firewall > Alerts.\n")
    wr(os.path.join(sp, "prio"), "2\n"); wr(os.path.join(sp, "ev"), '[{"event":"fw-apply","severity":2,"count":1,"time":1}]\n')
    wr(os.path.join(sp, "created"), "%d\n" % (T - 300)); wr(os.path.join(sp, "try"), "2 %d\n" % (T - 100))
    wr(os.path.join(b.d, "status"), "hook\t0\t%d\tcurl 6\n" % (T - 240))
    gone = subprocess.Popen([shutil.which("true") or "true"]); gone.wait(timeout=10)
    wr(os.path.join(b.d, "lock", "pid"), "%d\n" % gone.pid)
    r = b.rn("run", now=T)
    check(t + "one run over the state files of the release before (queue names, 'sent' without a letter, a waiting message with its retry file, "
              "a count of dropped events, a status line, a lock FOLDER of a dead run, no record): exit 0, nothing printed, no error",
          r.returncode == 0 and r.stdout == b"" and r.stderr == b"", (r.returncode, r.stdout[-200:], r.stderr[-300:]))
    pays = b.pays(); new = [p for p in pays if "caused a lockout" in p]
    check(t + "nothing is lost: the waiting message is delivered, the two queued events go out in one new message on both channels with the old count of 2 dropped events; "
              "the unknown event is left out", b.ncalls() == 3 and len([p for p in pays if "rules were applied" in p]) == 1 and len(new) == 2
          and all("baseline or the watch rules" in p and "2 event(s) were dropped" in p and "no-such" not in p for p in new), (b.ncalls(), [p[:200] for p in pays]))
    sent = (b.dfile("sent") or "").split("\n")
    check(t + "afterwards: queue empty, nothing waiting, count and old lock folder gone; 'sent' is the five old lines and one new line in the new form",
          b.qn() == 0 and b.spn("hook") == 0 and b.dfile("dropped") is None and not os.path.lexists(os.path.join(b.d, "lock")) and len(sent) == 6 and sent[-1] == "%d o" % T,
          (b.qn(), b.spn("hook"), sent))
    check(t + "no false 'alert settings were changed' notice on the first run; the channel's status line is rewritten in the same form",
          not any("Alert settings were changed" in p for p in pays) and "hook\t%d\t0\t\n" % T in (open(os.path.join(b.d, "status")).read() if os.path.exists(os.path.join(b.d, "status")) else ""),
          b.dfile("status"))
    b.reset(); b.nv(rnotify_ch="hook:1:1"); b.dest("hook url=https%3A%2F%2Fh.example.com%2Fx%5B1-3%5D fmt=json\n")
    b.qf(T, 1, "review-seal", "x"); b.rn("run", now=T)
    check(t + "a saved webhook address with brackets (it never worked: curl read it as a range) is not sent to; the page's last error for the channel says "
              "'not set up' and the alert waits for a corrected address", b.ncalls() == 0 and "not set up" in (b.dfile("status") or "") and b.spn("hook") == 1,
          (b.ncalls(), b.dfile("status"), b.spn("hook")))

# =====================================================================================================================
WORK_TD = tempfile.TemporaryDirectory(prefix="alerts_hard_")
WORK = WORK_TD.name
try:
    STUB = os.path.join(WORK, "stub"); os.makedirs(STUB)
    for name, text in (("nvram", NVRAM_STUB), ("cru", CRU_STUB), ("logger", LOGGER_STUB), ("curl", CURL_STUB), ("curl.slow", SLOW_STUB)):
        wr(os.path.join(STUB, name), text, 0o755)
    boxes = [Box("sh", [SH], STUB + os.pathsep + os.environ.get("PATH", "/usr/bin:/bin"))]
    boxes[0].havelog = True
    if BB:
        have = out_of([BB, "--list"]).split()
        need = "ash awk sed tr cut date ls wc head cat rm mv cp ln mkdir grep sleep md5sum".split()
        if [a for a in need if a not in have]:
            note("this busybox lacks %s - the script runs under sh only" % ", ".join(a for a in need if a not in have)); BB = None
    if BB:
        bbdir = os.path.join(WORK, "bb"); os.makedirs(bbdir)
        for a in have:
            if a in ("busybox", "logger") or os.sep in a:
                continue
            os.symlink(BB, os.path.join(bbdir, a))
        bx = Box("ash", [BB, "ash"], STUB + os.pathsep + bbdir)
        first = out_of([BB, "ash", "-c", "awk 2>&1 | head -n 1; sed 2>&1 | head -n 1"], env={"PATH": bx.path})
        check("[ash] awk and sed of this run are BusyBox applets (the router's kind of tools), not the host's", first.count("BusyBox") == 2, first)
        # this busybox may run "logger" as its own applet whatever PATH says; then the stand-in sees no log line
        run([BB, "ash", "-c", "logger -t probe x"], env={"PATH": bx.path, "RN_CAP": bx.S})
        bx.havelog = os.path.exists(os.path.join(bx.S, "logger.log"))
        if not bx.havelog:
            note("busybox ash runs its own logger applet - the checks of log lines count under sh only")
        boxes.append(bx)
    else:
        note("busybox is not installed - the script runs under sh only (the BusyBox awk run of the pairing parse is left out)")

    for b in boxes:
        case_curl(b)
        case_classes(b)
        case_perm(b)
        case_lock(b)
        case_seen(b)
        case_pair(b)
        case_upgrade(b)

    # ============================================================================== 2  classes and room: the C side
    code = "\n".join(l for l in rn.splitlines() if not l.lstrip().startswith("#"))
    check("the script is still pure ASCII with unix line ends, and uses nothing the router's BusyBox lacks (no stat, no command builtin, no flock, no find, no timeout)",
          all(ord(c) < 128 for c in rn) and "\r" not in rn and not re.search(r"(^|[;&|(\s])(stat|command|flock|find|timeout)\s", code))
    cdir = os.path.join(WORK, "c"); os.makedirs(cdir)
    INC = ["-I", os.path.join(SRC, "shared")]
    wr(os.path.join(cdir, "tab.c"), r'''#include <stdio.h>
#define REAPER_ALERT_ON() 1
#include "reaper_alert.h"
int main(void)
{
	int i;

	for (i = 0; reaper_alert_evs[i].name; i++)
		printf("ev %s %c %s\n", reaper_alert_evs[i].name, reaper_alert_evs[i].cls,
		       !reaper_alert_evs[i].sw ? "own" : *reaper_alert_evs[i].sw ? reaper_alert_evs[i].sw : "-");
	printf("def %s\n", REAPER_ALERT_EV_DEF);
	printf("lim %d %d %d\n", REAPER_ALERT_QMAX, REAPER_ALERT_QIMP, REAPER_ALERT_QINF);
	return 0;
}
''')
    r = cc(os.path.join(cdir, "tab.c"), os.path.join(cdir, "tab"), "-Werror", *INC)
    check("2 classes (C): shared/reaper_alert.h builds warning-free for an includer that brings only its own switch (the event list is then the starting set)",
          r.returncode == 0, r.stderr.decode("latin1")[-600:])
    if r.returncode == 0:
        tb = out_of([os.path.join(cdir, "tab")]).splitlines()
        evs = {l.split()[1]: l.split()[2:] for l in tb if l.startswith("ev ")}
        sh_ev = dict(re.findall(r"^  ([a-z-]+)\)\s+EV_SEV=\d; EV_CLS=([cin]);", rn, re.M))
        check("2 classes (C): header and script list the same 23 events with the same classes; six are critical, and none of those can be raised at will without a login "
              "(Security Review x2, firewall reverted, watchdog critical, alert settings changed; warden-self at most once an hour)",
              {k: v[0] for k, v in evs.items()} == sh_ev and len(sh_ev) == 23
              and sorted(k for k, v in sh_ev.items() if v == "c") == ["alerts-changed", "fw-revert", "review-change", "review-seal", "warden-self", "watch-critical"], (evs, sh_ev))
        check("2 classes (C): the notice of changed settings has no switch, the burst follows 'new device', a node address in use follows 'new node', the other 20 have their own",
              evs.get("alerts-changed", ["", ""])[1] == "-" and evs.get("device-burst", ["", ""])[1] == "new-device" and evs.get("mesh-alias", ["", ""])[1] == "mesh-node"
              and sorted(k for k, v in evs.items() if v[1] == "own") == sorted(EV16), evs)
        sh_def = re.search(r"^EV_DEF=(\S+)$", rn, re.M)
        sh_lim = [re.search(r"^%s=(\d+)\b" % n, rn, re.M) for n in ("QMAX", "QIMP", "QINF")]
        check("2 classes (C): header and script agree on the starting set and on the three limits of the queue (200 / 160 / 100); "
              "the allowance is 20 an hour and 10 more for critical messages",
              sh_def is not None and ["def " + sh_def.group(1)] == [l for l in tb if l.startswith("def ")] and all(sh_lim)
              and ["lim " + " ".join(m.group(1) for m in sh_lim)] == [l for l in tb if l.startswith("lim ")] == ["lim 200 160 100"]
              and re.search(r"^CAPN=20\b", rn, re.M) and re.search(r"^CAPC=10\b", rn, re.M), tb[-2:])
        raised = set()
        for sub in ("httpd", "rc", "gkd", "shared"):
            dd = os.path.join(SRC, sub)
            for f in (sorted(os.listdir(dd)) if os.path.isdir(dd) else []):
                if f.endswith((".c", ".h")) and os.path.isfile(os.path.join(dd, f)):
                    with open(os.path.join(dd, f), "rb") as fh:
                        raised.update(m.decode() for m in re.findall(rb'reaper_alert\("([a-z-]+)"', fh.read()))
        sh_raised = set(re.findall(r"_ntf ([a-z]+-[a-z]+) ", rd("rc", "rwatch.c")))
        check("2 classes (C): every event a C source raises is in the header's table, and every event the watchdog's script raises is in the sender's - "
              "the queue writer now drops a name it does not know, without a trace",
              len(raised) >= 10 and raised <= set(evs) and sh_raised <= set(sh_ev), (sorted(raised - set(evs)), sorted(sh_raised - set(sh_ev)), len(raised)))
    hq = os.path.join(cdir, "n")
    wr(os.path.join(cdir, "emit.c"), r'''#include <stdlib.h>
static int on;
static const char *evs;
#define REAPER_ALERT_ON() (on)
#define REAPER_ALERT_EVS() (evs)
#include "reaper_alert.h"
int main(int c, char **v)
{
	int i, n;

	if (c < 5)
		return 2;
	on = atoi(v[1]);
	evs = v[2];
	n = atoi(v[4]);
	for (i = 0; i < n; i++)
		reaper_alert(v[3], "%s", c > 5 ? v[5] : "");
	reaper_alert(NULL, "x");
	reaper_alert("", "x");
	return 0;
}
''')
    r = cc(os.path.join(cdir, "emit.c"), os.path.join(cdir, "emit"), '-DREAPER_ALERT_DIR="%s"' % hq, *INC)
    check("2 classes (C): the queue writer of the C sources builds on the host", r.returncode == 0, r.stderr.decode("latin1")[-600:])
    if r.returncode == 0:
        def emit(on, evs_, event, count, detail=None):
            run([os.path.join(cdir, "emit"), str(on), evs_, event, str(count)] + ([detail] if detail is not None else []))
        def hqn():
            return len(os.listdir(os.path.join(hq, "q"))) if os.path.isdir(os.path.join(hq, "q")) else 0
        def hdrop():
            return open(os.path.join(hq, "dropped")).read().strip() if os.path.exists(os.path.join(hq, "dropped")) else None
        def hwipe():
            shutil.rmtree(hq, ignore_errors=True)
        emit(0, "", "review-seal", 3); q0 = hqn()
        for ev in ("new-device", "device-burst", "setting-change", "no-such-event"): emit(1, "", ev, 5)
        q1 = hqn()
        emit(1, "", "review-seal", 2); emit(1, "", "alerts-changed", 1); emit(1, "", "login-lock", 1)
        q2 = hqn()
        check("2 classes (C): reaper_alert() queues nothing while alerts are off, nothing for an event whose switch is off (new device, its burst, "
              "a setting change in the starting set) or that it does not know; switched-on events and the notice of changed settings are queued",
              (q0, q1, q2) == (0, 0, 4), (q0, q1, q2))
        hwipe(); emit(1, "-", "review-seal", 2); emit(1, "-", "alerts-changed", 1); q1 = hqn()
        hwipe(); emit(1, "boot,new-device", "device-burst", 1); emit(1, "boot,new-device", "new-device", 1); emit(1, "boot,new-device", "review-seal", 1); q2 = hqn()
        hwipe(); emit(1, "new-device-x,xboot,boot2", "boot", 1); emit(1, "new-device-x,xboot,boot2", "new-device", 1); q3 = hqn()
        check("2 classes (C): with every event off only the notice of changed settings is queued; a list from the page decides (the burst follows 'new device'); "
              "a name is matched whole, not as part of another", (q1, q2, q3) == (1, 2, 0), (q1, q2, q3))
        hwipe(); L = "new-device,login-lock,review-seal"
        emit(1, L, "new-device", 130); r1 = (hqn(), hdrop())
        emit(1, L, "login-lock", 80); r2 = (hqn(), hdrop())
        emit(1, L, "review-seal", 45); r3 = (hqn(), hdrop())
        names = os.listdir(os.path.join(hq, "q")) if os.path.isdir(os.path.join(hq, "q")) else []
        check("2 classes (C): room by class - 130 informational events: 100 queued, 30 counted; 80 important more: 160 / 50; 45 critical more: 200 / 55",
              (r1, r2, r3) == ((100, "30"), (160, "50"), (200, "55")), (r1, r2, r3))
        check("2 classes (C): the queue files keep their name (<time>.<pid>.<n>) and are root-only in a root-only folder",
              len(names) == 200 and all(re.match(r"^\d+\.\d+\.\d+$", f) for f in names) and stat.S_IMODE(os.stat(os.path.join(hq, "q")).st_mode) == 0o700
              and all(stat.S_IMODE(os.stat(os.path.join(hq, "q", f)).st_mode) == 0o600 for f in names), names[:3])
        hwipe(); emit(1, "", "login-lock", 1, b"caf\xc3\xa9 \xfftab\there\nline\x01end")
        txt = [open(os.path.join(hq, "q", f), "rb").read() for f in os.listdir(os.path.join(hq, "q"))] if hqn() else []
        hwipe(); emit(1, "", "login-lock", 1, b"a" * 199 + b"\xc3\xa9zzz")
        txt2 = [open(os.path.join(hq, "q", f), "rb").read() for f in os.listdir(os.path.join(hq, "q"))] if hqn() else []
        check("3 refused (C): a detail from a C source is one line of printable ASCII - a byte that is no ASCII is '?', control characters go, "
              "and a cut at 200 characters leaves no half character",
              len(txt) == 1 and re.match(rb"^\d+\tlogin-lock\tcaf\?\? \?tabherelineend\n$", txt[0]) and len(txt2) == 1 and max(txt2[0]) < 128
              and txt2[0].endswith(b"a" * 199 + b"?\n"), (txt, txt2))

    # ---- Gatekeeper: more than five new devices in one sweep
    g0 = gkd.find("#define GK_NEW_BURST")
    if g0 < 0:
        g0 = gkd.find("static void notify_new(const char *rl)")
    g1 = gkd.find("static void expire_guests(void)")
    check("2 classes (gkd): notify_new() is there to be cut out", 0 < g0 < g1, (g0, g1))
    if 0 < g0 < g1:
        wr(os.path.join(cdir, "gk.c"), r'''#include <stdio.h>
#include <string.h>
typedef struct { char mac[18], ip[46], host[64], band[8]; int wired, logged; long first, last; } dev_t_gk;
static dev_t_gk devs[64]; static int ndev, nev, nburst, nlog; static char last[256];
static int nvram_match(const char *k, const char *v) { (void)k; (void)v; return 0; }
static int in_rl(const char *rl, const char *mac) { (void)rl; (void)mac; return 0; }
#define logmessage(...) (nlog++)
#define reaper_alert(ev, ...) do { if (!strcmp(ev, "device-burst")) { nburst++; snprintf(last, sizeof(last), __VA_ARGS__); } else if (!strcmp(ev, "new-device")) nev++; } while (0)
''' + gkd[g0:g1] + r'''
int main(void)
{
	static const int sizes[] = { 0, 1, 5, 6, 40 };
	int s, i;

	for (s = 0; s < 5; s++) {
		ndev = sizes[s]; nev = nburst = nlog = 0; last[0] = 0;
		for (i = 0; i < ndev; i++) { memset(&devs[i], 0, sizeof(devs[i])); snprintf(devs[i].mac, sizeof(devs[i].mac), "00:00:5e:00:53:%02x", i); }
		notify_new("");
		printf("%d new: %d events + %d burst, %d log lines%s%s\n", ndev, nev, nburst, nlog, last[0] ? " | " : "", last);
	}
	notify_new("");
	printf("again: %d %d\n", nev, nburst);
	return 0;
}
''')
        r = cc(os.path.join(cdir, "gk.c"), os.path.join(cdir, "gk"))
        L = out_of([os.path.join(cdir, "gk")]).splitlines() if r.returncode == 0 else []
        check("2 classes (gkd): one sweep with 0 / 1 / 5 new devices queues 0 / 1 / 5 events; with 6 or 40 it queues 5 and ONE 'device-burst' event that says "
              "how many more; the log lines stay one per device; a device is announced once",
              len(L) == 6 and L[:3] == ["0 new: 0 events + 0 burst, 0 log lines", "1 new: 1 events + 0 burst, 1 log lines", "5 new: 5 events + 0 burst, 5 log lines"]
              and L[3] == "6 new: 5 events + 1 burst, 6 log lines | 1 more new devices in one sweep (6 in all), the next: 00:00:5e:00:53:05"
              and L[4] == "40 new: 5 events + 1 burst, 40 log lines | 35 more new devices in one sweep (40 in all), the next: 00:00:5e:00:53:05"
              and L[5] == "again: 5 1", (L, r.stderr.decode("latin1")[-400:]))

    # ============================================================================== httpd: the pieces cut from web.c
    a0 = web.find("/* ================= REAPER-ALERTS (2026-12-09): Firewall > Alerts =================")
    a1 = web.find("/* The destinations as they are now, kept for the notice that they were changed")
    check("web.c: the Alerts block is there to be cut out", 0 < a0 < a1)
    ral_ok = False
    if 0 < a0 < a1:
        wr(os.path.join(cdir, "ral.c"), "#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <ctype.h>\n"
           '#define REAPER_ALERT_ON() 1\n#define REAPER_ALERT_EVS() ""\n#include "reaper_alert.h"\n' + web[a0:a1] + r'''
int main(int c, char **v)
{
	static char out[RALERT_DEST_MAX + 1];
	int bad = 0, r;

	if (c >= 3 && !strcmp(v[1], "clean")) {
		r = ralert_dest_clean(v[2], c > 3 ? v[3] : NULL, out, sizeof(out), &bad);
		printf("%d %d\n%s", r, bad, out);
	} else if (c == 3 && !strcmp(v[1], "url")) printf("%d\n", ralert_val_ok(RAF_URL, v[2]));
	else if (c == 3 && !strcmp(v[1], "ev")) printf("%d\n", ralert_ev_ok(v[2]));
	return 0;
}
''')
        r = cc(os.path.join(cdir, "ral.c"), os.path.join(cdir, "ral"), *INC)
        ral_ok = r.returncode == 0
        check("web.c: the checks behind a save build on the host with shared/reaper_alert.h", ral_ok, r.stderr.decode("latin1")[-800:])
    if ral_ok:
        RAL = os.path.join(cdir, "ral")
        def clean(text, cur=None):
            o = out_of([RAL, "clean", text] + ([cur] if cur is not None else []))
            head, _, body = o.partition("\n")
            rc, bad = (head.split() + ["?", "?"])[:2]
            return (int(rc) if rc.lstrip("-").isdigit() else None, int(bad) if bad.isdigit() else None, body)
        # ---- 1  brackets
        plain = [u.replace("%3A", ":").replace("%2F", "/").replace("%5B", "[").replace("%5D", "]").replace("%7B", "{").replace("%7D", "}").replace("%2C", ",") for u, _ in BRACKETS]
        v = [out_of([RAL, "url", u]).strip() for u in plain]
        ok = [out_of([RAL, "url", u]).strip() for u in ("https://h.example.com/a?b=1&c=%20", "https://h.example.com/a?b=%5B1%5D")]
        check("1 curl (httpd): ralert_val_ok() refuses a webhook address that holds [ ] { } (a range, a set, a lone bracket, an IPv6 literal as the host); "
              "an ordinary address, and the same characters %-encoded inside it, are taken", v == ["0"] * len(plain) and ok == ["1", "1"], (plain, v, ok))
        res = [clean("hook url=%s\n" % u, "") for u, _ in BRACKETS]
        r2 = clean("hook url=https%3A%2F%2Fh.example.com%2Fa%3Fb%3D%255B1%255D%26c%3D2\n", "")
        check("1 curl (httpd): a save with such an address is refused with its line number and nothing is stored; the %-encoded form is stored",
              all(r == (-1, 1, "") for r in res) and r2[0] == 0 and "%255B" in r2[2], (res, r2))
        # ---- 2  the event list of the page
        okv = [out_of([RAL, "ev", x]).strip() for x in ("", "-", "boot", ",".join(EV16))]
        badv = [out_of([RAL, "ev", x]).strip() for x in ("alerts-changed", "device-burst", "boot,device-burst", "no-such", "boot,", "$(reboot)")]
        check("2 classes (httpd): the event list a save or an import may carry names the 16 events with a switch of their own - not the notice of changed settings, "
              "not the burst of new devices", okv == ["1"] * 4 and badv == ["0"] * 6, (okv, badv))
        # ---- 7  a kept secret and its server
        CUR = ("ntfy server=a.example.com topic=T0pic token=tk\n"
               "tg token=123456%3AAAE-abc_DEF chat=5\n"
               "mail host=mail.example.org port=465 sec=tls user=u pass=p%20w from=a%40example.com to=c%40example.org\n"
               "hook url=https%3A%2F%2Fh.example.com%2Fx auth=Bearer%20z\n")
        r = [clean("ntfy server=evil.example.net topic=* token=*\n", CUR),
             clean("mail host=evil.example.net port=465 sec=tls user=u pass=* from=a%40example.com to=c%40example.org\n", CUR),
             clean("hook url=https%3A%2F%2Fevil.example.net%2Fx auth=*\n", CUR),
             clean("mail host=mail.example.org port=2525 sec=tls user=u pass=* from=a%40example.com to=c%40example.org\n", CUR)]
        check("7 kept secret: '*' beside ANOTHER server is refused and nothing is stored - a kept ntfy topic / token with a new server (-2), "
              "a kept mail password with a new mail server (-4), a kept webhook Authorization with a new address (-5); another mail PORT too",
              [(x[0], x[2]) for x in r] == [(-2, ""), (-4, ""), (-5, ""), (-4, "")], r)
        r = clean("ntfy server=a.example.com topic=* token=*\ntg token=* chat=77\nmail host=mail.example.org port=465 sec=starttls user=other pass=* from=x%40example.com to=c%40example.org\n"
                  "hook url=* fmt=slack auth=*\n", CUR)
        check("7 kept secret: with the servers unchanged the page's ordinary save is taken - every secret kept, the other fields changed",
              r[0] == 0 and r[2] == ("ntfy server=a.example.com topic=T0pic token=tk\ntg token=123456%3AAAE-abc_DEF chat=77\n"
                                     "mail host=mail.example.org port=465 sec=starttls user=other pass=p%20w from=x%40example.com to=c%40example.org\n"
                                     "hook url=https%3A%2F%2Fh.example.com%2Fx fmt=slack auth=Bearer%20z\n"), r)
        r1 = clean("ntfy server=evil.example.net topic=NewTopic token=newtk\n", CUR)
        r2 = clean("hook url=https%3A%2F%2Fnew.example.org%2Fy auth=Bearer%20n\n", CUR)
        r3 = clean("hook url=https%3A%2F%2Fnew.example.org%2Fy\n", CUR)
        r4 = clean("tg token=* chat=999\n", CUR)
        check("7 kept secret: a new server with its secrets typed again is taken; a new webhook address without an Authorization value keeps none; "
              "Telegram's kept token with another chat is taken (its server is fixed)",
              r1[0] == 0 and r1[2] == "ntfy server=evil.example.net topic=NewTopic token=newtk\n" and r2[0] == 0 and "Bearer%20n" in r2[2]
              and r3[0] == 0 and "auth" not in r3[2] and r4[0] == 0 and "token=123456%3AAAE-abc_DEF chat=999" in r4[2], (r1, r2, r3, r4))
        r1 = clean("ntfy server=ntfy.sh topic=*\n", "ntfy topic=PublicTopic0123456789\n")
        r2 = clean("ntfy topic=*\n", "ntfy server=ntfy.sh topic=PublicTopic0123456789\n")
        r3 = clean("ntfy server=evil.example.net topic=* token=*\n", "")
        r4 = clean("ntfy server=evil.example.net topic=* token=*\n")
        check("7 kept secret: no server saved and 'ntfy.sh' are the same place, both ways; a '*' with nothing stored, or in a settings file, is no value at all",
              r1[0] == 0 and r2[0] == 0 and "PublicTopic0123456789" in r1[2] and "PublicTopic0123456789" in r2[2]
              and (r3[0], r3[2]) == (0, "ntfy server=evil.example.net\n") and (r4[0], r4[2]) == (0, "ntfy server=evil.example.net\n"), (r1, r2, r3, r4))
        # ---- 7b  REAPER-ALERT-TOPIC16: a short ntfy topic on the public server (review D-6b, owner 2026-12-11)
        T15, T16 = "abcdefghij-_XYZ", "abcdefghij-_XYZ1"
        pub = [clean("ntfy topic=router\n", ""), clean("ntfy server=ntfy.sh topic=%s\n" % T15, ""),
               clean("ntfy server=NTFY.SH%%3A443 topic=%s\n" % T15, ""), clean("ntfy server=ntfy.sh. topic=x\n", ""),
               clean("ntfy topic=router\n")]
        check("7b topic16: on ntfy.sh (named, in capitals with a port, with a trailing dot, or no server at all) a topic under 16 characters without an "
              "access token is refused with -6 and nothing is stored - from the page and from a settings file",
              [(x[0], x[1], x[2]) for x in pub] == [(-6, 0, "")] * 5, pub)
        okt = [clean("ntfy server=ntfy.sh topic=%s\n" % T16, ""), clean("ntfy topic=router token=tk_123\n", ""),
               clean("ntfy server=ntfy.example.org topic=x\n", ""), clean("ntfy server=ntfy.shop topic=x\n", ""),
               clean("ntfy server=myntfy.sh topic=x\n", ""), clean("ntfy server=ntfy.sh\n", "")]
        check("7b topic16: 16 characters are taken; an access token, another server (also ntfy.shop / myntfy.sh) or no topic at all needs no length",
              [x[0] for x in okt] == [0] * 6 and ("topic=" + T16) in okt[0][2] and "token=tk_123" in okt[1][2] and okt[5][2] == "ntfy server=ntfy.sh\n", okt)
        kept = [clean("ntfy topic=*\n", "ntfy topic=router\n"), clean("ntfy server=ntfy.sh topic=*\n", "ntfy server=ntfy.sh topic=router\n"),
                clean("ntfy topic=* token=*\n", "ntfy topic=router token=tk\n"), clean("ntfy topic=* token=\n", "ntfy topic=router token=tk\n"),
                clean("ntfy topic=*\ntg token=* chat=5\n", "ntfy topic=%s\ntg token=123456%%3AAAE-abc_DEF chat=5\n" % T16)]
        check("7b topic16: a short topic saved earlier (kept with '*') is held to the rule at the next save; with its token kept it is taken; "
              "clearing the token beside it is refused; a long kept topic saves as before",
              [x[0] for x in kept] == [-6, -6, 0, -6, 0] and "topic=router token=tk" in kept[2][2] and ("topic=" + T16) in kept[4][2], kept)
    cgi = cut(web, "do_reaper_alerts_cgi(char *url, FILE *stream)", "\ndo_reaper_watch_cgi(char *url, FILE *stream)")
    check("7 kept secret (httpd): the save answers 'kept' with the channel's name, so the page can say which server was changed",
          'websWrite(stream, "{\\"ok\\":0,\\"ek\\":\\"kept\\",\\"ch\\":\\"%s\\"}", ralert_chans[-2 - need]);' in cgi and "if (need <= -2 && need >= -5)" in cgi)
    check("7b topic16 (httpd): the save answers 'short' for the ntfy topic, so the page can name the rule; the check sits before anything is stored",
          'else if (need == -6)' in cgi and 'websWrite(stream, "{\\"ok\\":0,\\"ek\\":\\"short\\",\\"ch\\":\\"ntfy\\"}");' in cgi
          and "#define RALERT_TOPIC_MIN\t16" in web and web.find("REAPER-ALERT-TOPIC16: on the public ntfy server") < web.find("ralert_enc(val[i], enc, sizeof(enc));"))
    check("6 pairing (httpd): the page's code must be 6 to 10 digits before the script is started, and is the script's only argument",
          # 2026-12-14 (REAPER-ALERT-JOB): started in the background as a job; the code is still the only thing a browser sent
          'if (cl < 6 || cl > 10 || strspn(code, "0123456789") != cl) {' in cgi
          and 'snprintf(cmd, sizeof(cmd), RALERT_SH " job %llu tgpair %s >/dev/null 2>&1 &", id, code);' in cgi
          and cgi.index('strspn(code, "0123456789") != cl') < cgi.index('" job %llu tgpair %s') < cgi.index('doSystem("%s", cmd);')
          and '" tgpair 2>/dev/null"' not in cgi)
    check("5 outside (httpd): a Save on the tab that changes the event list keeps the previous destinations for the notice too - the tab and the sender's record count the same five things",
          'if (dchg || (was && !on) || strcmp(nvram_safe_get("rnotify_ch"), chs) || strcmp(nvram_safe_get("rnotify_ev"), ev)\n\t\t    || strcmp(nvram_safe_get("rnotify_wo_excl"), xo))\n\t\t\tralert_keep_prev(cur);' in cgi)

    # ---- 5  the stock settings handler leaves the alert settings alone
    i0 = web.find("static int reaper_alert_key_refused(const char *name, const char *val)")
    i1 = web.find("int validate_apply(webs_t wp, json_object *root)")
    check("5 outside (httpd): the refusal of the stock settings handler is there to be cut out", 0 < i0 < i1, (i0, i1))
    if 0 < i0 < i1:
        wr(os.path.join(cdir, "apply.c"), r'''#include <stdio.h>
#include <string.h>
#include <stdarg.h>
static const char *nv_enable = "1", *nv_ev = "";
static const char *nvram_safe_get(const char *k) { return !strcmp(k, "rnotify_enable") ? nv_enable : !strcmp(k, "rnotify_ev") ? nv_ev : ""; }
static long up; static long uptime(void) { return up; }
static int logs; static void logmessage(const char *t, const char *f, ...) { va_list ap; (void)t; va_start(ap, f); vprintf(f, ap); va_end(ap); puts(""); logs++; }
static const char *rbk_peer(void) { return "192.0.2.7"; }
''' + web[i0:i1] + r'''
int main(void)
{
	int r[8];

	up = 100; r[0] = reaper_alert_key_refused("rnotify_enable", "0");
	r[1] = reaper_alert_key_refused("rnotify_ev", "-");
	up = 111; r[2] = reaper_alert_key_refused("rnotify_ch", "ntfy:0:1");
	r[3] = reaper_alert_key_refused("rnotify_enable", "1");
	r[4] = reaper_alert_key_refused("rnotify_ev", "");
	r[5] = reaper_alert_key_refused("wan_proto", "dhcp");
	r[6] = reaper_alert_key_refused("rnotify_detail", "1");
	r[7] = reaper_alert_key_refused(NULL, "x");
	printf("%d%d%d%d%d%d%d%d %d\n", r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], logs);
	return 0;
}
''')
        r = cc(os.path.join(cdir, "apply.c"), os.path.join(cdir, "apply"))
        o = out_of([os.path.join(cdir, "apply")]) if r.returncode == 0 else r.stderr.decode("latin1")
        check("5 outside (httpd): the stock settings handler refuses a CHANGE of any rnotify_ setting (the switch, the event list, the channels, the detail switch), "
              "passes the same value and every other setting, and logs who asked - at most once in 10 s",
              r.returncode == 0 and (o.strip().splitlines() or [""])[-1] == "11100010 2" and "192.0.2.7" in o and "Alerts tab" in o, o[-600:])
    check("5 outside (httpd): the handler asks that refusal for every posted setting, right after the Security Review's own refusal",
          'if (reaper_review_off_refused(name, value, "the settings handler"))\t/* REAPER-REVIEW-OFF */\n\t\t\t\tcontinue;\n'
          '\t\t\tif (reaper_alert_key_refused(name, value))\t/* REAPER-ALERT-SEEN */\n\t\t\t\tcontinue;' in web)

    # ---- 5  the record goes across a full-backup restore (which empties /jffs and unpacks the archive over it)
    s0 = web.find("#define RALERT_SEEN\t")
    s1 = web.find("\n}\n", web.find("static void ralert_seen_carry(int back)")) if s0 > 0 else -1
    check("5 outside (httpd): the piece that carries the record across a restore is there to be cut out", 0 < s0 < s1, (s0, s1))
    if 0 < s0 < s1:
        jroot, adir = os.path.join(WORK, "rst", "jffs"), os.path.join(WORK, "rst", "ram")
        wr(os.path.join(cdir, "carry.c"), r'''#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/stat.h>
#include <sys/wait.h>
static int d_exists(const char *p) { struct stat s; return stat(p, &s) == 0 && S_ISDIR(s.st_mode); }
static int f_exists(const char *p) { struct stat s; return stat(p, &s) == 0 && S_ISREG(s.st_mode); }
static void reaper_secure_dir(const char *p, int m) { mkdir(p, m); }
static int ev_run(char *const a[]) { pid_t p = fork(); int st = 0; if (p == 0) { execvp(a[0], a); _exit(127); } if (p > 0) waitpid(p, &st, 0); return st; }
#define eval(cmd, args...) ({ char *argv_[] = { cmd, ## args, NULL }; ev_run(argv_); })
''' + web[s0:s1 + 3].replace('"/jffs/', 'JROOT "/') + r'''
int main(int c, char **v)
{
	ralert_seen_carry(c > 1 && atoi(v[1]));
	return 0;
}
''')
        r = cc(os.path.join(cdir, "carry.c"), os.path.join(cdir, "carry"), '-DJROOT="%s"' % jroot, '-DREAPER_ALERT_DIR="%s"' % adir)
        check("5 outside (httpd): that piece builds on the host", r.returncode == 0, r.stderr.decode("latin1")[-600:])
        if r.returncode == 0:
            CARRY = os.path.join(cdir, "carry"); ndir = os.path.join(jroot, "reaper", "notify"); keep = os.path.join(adir, ".seen.keep")
            def fresh(record):
                shutil.rmtree(os.path.join(WORK, "rst"), ignore_errors=True); os.makedirs(ndir); os.makedirs(adir)
                wr(os.path.join(ndir, "dest"), "dest before\n", 0o600)
                if record:
                    wr(os.path.join(ndir, "seen"), "1|before\n", 0o600); wr(os.path.join(ndir, "seen.dest"), "dest before\n", 0o600)
            def archive(link=None):
                shutil.rmtree(os.path.join(jroot, "reaper"))                 # the wipe
                if link == "dir":
                    os.makedirs(os.path.join(jroot, "reaper")); os.symlink(os.path.join(WORK, "rst", "elsewhere"), ndir); os.makedirs(os.path.join(WORK, "rst", "elsewhere"))
                    return
                os.makedirs(ndir); wr(os.path.join(ndir, "dest"), "dest of the archive\n", 0o600)
                if link == "file":
                    wr(os.path.join(WORK, "rst", "victim"), "keep\n"); os.symlink(os.path.join(WORK, "rst", "victim"), os.path.join(ndir, "seen"))
                else:
                    wr(os.path.join(ndir, "seen"), "1|archive\n", 0o600)
                wr(os.path.join(ndir, "seen.dest"), "dest of the archive\n", 0o600)
            rdf = lambda p: open(p).read() if os.path.isfile(p) and not os.path.islink(p) else None
            fresh(True); run([CARRY, "0"])
            k = (rdf(os.path.join(keep, "seen")), rdf(os.path.join(keep, "seen.dest")), stat.S_IMODE(os.stat(keep).st_mode) if os.path.isdir(keep) else None)
            archive(); run([CARRY, "1"])
            r1 = (rdf(os.path.join(ndir, "seen")), rdf(os.path.join(ndir, "seen.dest")), rdf(os.path.join(ndir, "dest")), os.path.exists(keep),
                  [stat.S_IMODE(os.stat(os.path.join(ndir, f)).st_mode) for f in ("seen", "seen.dest") if os.path.exists(os.path.join(ndir, f))])
            check("5 outside (httpd): before the restore empties /jffs the sender's record is kept in a root-only RAM folder; after the archive is unpacked "
                  "it is put back over the archive's own copy (so the destinations of BEFORE the restore are told), root-only, and the RAM copy is removed",
                  k == ("1|before\n", "dest before\n", 0o700) and r1 == ("1|before\n", "dest before\n", "dest of the archive\n", False, [0o600, 0o600]), (k, r1))
            fresh(True); run([CARRY, "0"]); archive("file"); run([CARRY, "1"])
            r2 = (rdf(os.path.join(ndir, "seen")), rdf(os.path.join(WORK, "rst", "victim")))
            fresh(True); run([CARRY, "0"]); archive("dir"); run([CARRY, "1"])
            r3 = (os.listdir(os.path.join(WORK, "rst", "elsewhere")), os.path.exists(keep))
            fresh(False); run([CARRY, "0"]); k4 = os.path.exists(keep); archive(); run([CARRY, "1"])
            r4 = (k4, rdf(os.path.join(ndir, "seen")))
            check("5 outside (httpd): nothing is written through a link the archive brought (a link named as the record, a link in place of the folder); "
                  "a router with no record (alerts off) carries nothing and the archive's files stay",
                  r2 == ("1|before\n", "keep\n") and r3 == ([], False) and r4 == (False, "1|archive\n"), (r2, r3, r4))
    w0 = web.find("ralert_seen_carry(0);"); w1 = web.find('rbk_jffs_wipe();', w0); w2 = web.find("tar -xzf", w1); w3 = web.find("ralert_seen_carry(1);", w2)
    check("5 outside (httpd): the restore keeps the record BEFORE it empties /jffs and puts it back right AFTER the archive is unpacked",
          0 < w0 < w1 < w2 < w3 and w3 - w2 < 120 and w1 - w0 < 900, (w0, w1, w2, w3))
    check("5 outside (rc): with alerts off the job is still started once when the sender's copy of the destinations is there (router mode only) - "
          "switched off behind its back, then a reboot: the notice is owed",
          '#define RNOTIFY_SEEN\t"/jffs/reaper/notify/seen.dest"' in rcn
          and 'if (!on && !d_exists(REAPER_ALERT_DIR "/prev") && !(is_router_mode() && f_exists(RNOTIFY_SEEN))) {' in rcn)

    # ============================================================================== 9  the settings import
    c0 = web.find("#define RCFG_T_NV\t0x01")
    c1 = web.find("\n}\n", web.find("static void rcfg_restart(int gk, int warden, int dw, unsigned t)")) if c0 > 0 else -1
    check("9 import: rcfg_restart() is there to be cut out", 0 < c0 < c1, (c0, c1))
    if 0 < c0 < c1:
        wr(os.path.join(cdir, "rst.c"), r'''#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static size_t t_strlcat(char *d, const char *s, size_t n) { size_t l = strlen(d); if (l < n) snprintf(d + l, n - l, "%s", s); return l + strlen(s); }
#define strlcat t_strlcat
static int nvram_match(const char *k, const char *v) { (void)k; (void)v; return 0; }
static int notify_rc(const char *s) { printf("NOTIFY %s\n", s); return 0; }
''' + web[c0:c1 + 3] + r'''
int main(int c, char **v)
{
	if (c == 3)
		rcfg_restart(atoi(v[1]), atoi(v[1]), atoi(v[1]), (unsigned)strtoul(v[2], NULL, 16));
	return 0;
}
''')
        r = cc(os.path.join(cdir, "rst.c"), os.path.join(cdir, "rst"))
        check("9 import: rcfg_restart() builds on the host", r.returncode == 0, r.stderr.decode("latin1")[-600:])
        if r.returncode == 0:
            allp = out_of([os.path.join(cdir, "rst"), "1", "3ff"]).splitlines()
            one = out_of([os.path.join(cdir, "rst"), "0", "200"]).splitlines()
            two = out_of([os.path.join(cdir, "rst"), "0", "210"]).splitlines()
            none = out_of([os.path.join(cdir, "rst"), "1", "1ff"]).splitlines()
            check("9 import: an import of every section sends TWO requests to rc and the short one, restart_rnotify, goes FIRST - sent after the long list "
                  "it waited behind it and was dropped (alerts on, no sender)",
                  len(allp) == 2 and allp[0] == "NOTIFY restart_rnotify" and "restart_rnotify" not in allp[1] and "restart_firewall" in allp[1]
                  and len(allp[1]) - 7 <= 255, allp)
            check("9 import: the alerts section alone, or with a short list, is ONE request; an import without the alerts section does not restart the sender",
                  one == ["NOTIFY restart_rnotify"] and two == ["NOTIFY restart_rwatch;restart_rnotify"] and len(none) == 1 and "rnotify" not in none[0], (one, two, none))

    # ============================================================================== 6  pairing: the page under node
    fw = rd("www", "Reaper_Firewall.asp")
    check("6 pairing (page): a result line is clipped at 420 px, so its whole text is also its hover text, and the retry line starts with the code",
          "r.textContent=txt;r.title=txt;}" in fw and "alRes('tg',false,alCode+' - '+alWhy('none'),alCodeLeft());" in fw
          and ".saved:not(.hidden){display:inline-block;max-width:420px;" in fw)
    js0 = fw.find("/* =================== ALERTS (REAPER-ALERTS, 2026-12-09) =================== */")
    js1 = fw.find("/* =================== SECURITY REVIEW (rwatch 3h, 2026-10-19) =================== */")
    al = fw[js0:js1] if 0 < js0 < js1 else ""
    check("6 pairing (page): the Alerts script is there; the code comes from the browser's random source only and is posted with the request; "
          "what the router answers is placed as text",
          bool(al) and "Math.random" not in al and al.count("window.crypto.getRandomValues") >= 3 and "aljob('action=tgpair&code='+alCode" in al   # aljob since 2026-12-14 (REAPER-ALERT-JOB)
          and "innerHTML" not in al and "j.ek==='kept'" in al)
    check("7b topic16 (page): the ntfy note explains the 16-character rule for a typed topic (RALR_89 after the topic hint) and the save names the refusal (RALR_90)",
          "{ch:'ntfy',name:'ntfy',hint:`<#RALR_15#> <#RALR_89#>`,f:[" in al and "eshort:`<#RALR_90#>`" in al and "else if(j&&j.ek==='short')why=AL_T.eshort;" in al)
    used = sorted(set(int(n) for n in re.findall(r"<#RALR_(\d+)#>", fw)))
    check("6 pairing (page): the RALR strings the page uses are one unbroken run, now 0 to 103 (91: the first-save note, 2026-12-14; 92-97: block alerts, 98: mesh node, 2026-12-16; 99-101: excluded devices, 2026-12-22; 102-103: kept out of the firewall log, 2026-12-31)", used == list(range(104)), used[-5:])
    if NODE and al:
        stub = r'''
var els={};
function mk(tag){var e={tag:tag,id:'',className:'',children:[],attrs:{},value:'',type:'',placeholder:'',textContent:'',_h:{},parentNode:null,
  classList:{_e:null,contains:function(c){return (' '+this._e.className+' ').indexOf(' '+c+' ')>=0;},
    add:function(c){if(!this.contains(c))this._e.className=(this._e.className+' '+c).replace(/^ /,'');},
    remove:function(c){this._e.className=(' '+this._e.className+' ').replace(' '+c+' ',' ').replace(/^ | $/g,'');},
    toggle:function(c,on){if(on===undefined)on=!this.contains(c);if(on)this.add(c);else this.remove(c);return on;}},
  appendChild:function(c){c.parentNode=this;this.children.push(c);return c;},
  setAttribute:function(k,v){this.attrs[k]=''+v;},
  addEventListener:function(n,f){(this._h[n]=this._h[n]||[]).push(f);},
  fire:function(n,ev){(this._h[n]||[]).forEach(function(f){f(ev||{});});}};
  e.classList._e=e;return e;}
function reg(e){if(e.id)els[e.id]=e;e.children.forEach(reg);}
function $(id){reg(root);if(!els[id])throw new Error('no element '+id);return els[id];}
var root=mk('div');
['al_chs','al_evs','al_state','al_warn','al_msg','al_save'].forEach(function(i){var e=mk('div');e.id=i;root.appendChild(e);});
['al_en','al_detail'].forEach(function(i){var w=mk('span'),t=mk('span');t.id=i;t.className='tg';w.appendChild(t);root.appendChild(w);});
var ReaperNames={refresh:function(){},byMac:function(m,d){return d;},macs:function(){return [];}};   // REAPER-ALERT-WOEXCL: the excluded devices' picker
var document={createElement:mk},window={crypto:{getRandomValues:function(a){for(var i=0;i<a.length;i++)a[i]=(i*37+11)&255;}}};
var REAPER_HTTPID='tok',AL_SRC={warden:'1',self:'1',dir:'both',dread:'1'},rvTimer=null,posts=[],gets=[];
function rvLoad(){}
function tgSet(el,on){el.classList.toggle('on',!!on);}
function showSaved(el,ok,msg){el.textContent=(ok?'OK ':'ERR ')+msg;}
function setTimeout(){return 0;}function clearTimeout(){}   // REAPER-ALERT-UI: the page's message timers never fire here (node would wait them out)
function xhr(u,cb){gets.push(u);cb(NEXT);}
var ReaperBusy={start:function(){return function(){};},startLast:function(){return function(){};}};
function XMLHttpRequest(){this.open=function(m,u){this.u=u;};this.setRequestHeader=function(){};this.send=function(b){posts.push(b);this.readyState=4;this.status=200;this.responseText=JSON.stringify(REPLY);this.onreadystatechange();};}
var NEXT=null,REPLY={ok:1};
'''
        PH = set("RALR_%d" % n for n in (4, 6, 43, 46, 70, 72, 82, 86, 87, 88))     # the strings with a %1
        pcode = re.sub(r"<#([A-Za-z0-9_]+)#>", lambda m: m.group(1) + (" %1" if m.group(1) in PH else ""), al)
        drive = r'''
var out={};
alBuild();
NEXT={ok:1,enable:1,detail:0,ntp:1,now:100,ev:'',evdef:'review-change,login-lock',ch:'tg:1:1',
  d:{ntfy_server:'',ntfy_topic:0,ntfy_token:0,tg_token:1,tg_chat:'',mail_host:'',mail_port:'',mail_sec:'tls',mail_user:'',mail_pass:0,mail_from:'',mail_to:'',hook_url:0,hook_fmt:'',hook_auth:0},
  status:[],queue:0,waiting:0};
alLoad();
var n0=posts.length;
alPair(mk('button'));
out.first={res:$('al_res_tg').textContent,posted:posts.length-n0,code:alCode,chat:$('al_tg_chat').value};
REPLY={ok:0,why:'none'};alPair(mk('button'));
out.none={res:$('al_res_tg').textContent,post:posts[posts.length-1],codeKept:alCode===out.first.code,chat:$('al_tg_chat').value};
REPLY={ok:1,v:'4242 private Ann (@annx)'};alPair(mk('button'));
out.found={res:$('al_res_tg').textContent,chat:$('al_tg_chat').value,dirty:alDirty,code:alCode,post:posts[posts.length-1]};out.npost=posts.length;
alDirty=false;alPair(mk('button'));out.second={res:$('al_res_tg').textContent,newCode:alCode!==''&&posts.length===out.npost};
REPLY={ok:1,v:'-9001'};alPair(mk('button'));out.noname={res:$('al_res_tg').textContent,chat:$('al_tg_chat').value};
alDirty=false;alPair(mk('button'));REPLY={ok:1,v:'<img src=x> private x'};alPair(mk('button'));out.bad={chat:$('al_tg_chat').value,res:$('al_res_tg').textContent};
alDirty=false;alCode='';alPair(mk('button'));REPLY={ok:1,v:'77 private <b>x</b>'};alPair(mk('button'));out.markup={chat:$('al_tg_chat').value,res:$('al_res_tg').textContent};
alDirty=true;alCode='';alPair(mk('button'));out.dirty=$('al_res_tg').textContent;
alDirty=false;alCode='123456';alCodeT=Date.now()-700000;alPair(mk('button'));out.expired={fresh:alCode!=='123456',res:$('al_res_tg').textContent};
REPLY={ok:0,ek:'kept',ch:'ntfy'};alSave();out.kept=$('al_msg').textContent+'|'+$('al_res_ntfy').textContent;
REPLY={ok:0,ek:'line',line:9};alSave();out.line=$('al_msg').textContent;
REPLY={ok:0,ek:'short',ch:'ntfy'};alSave();out.short=$('al_msg').textContent+'|'+$('al_res_ntfy').textContent;
console.log(JSON.stringify(out));
'''
        jsf = os.path.join(WORK, "al.js")
        with open(jsf, "w", encoding="utf-8", errors="surrogateescape", newline="\n") as f:
            f.write(stub + pcode.encode("latin1").decode("utf-8", "surrogateescape") + drive)
        r = run([NODE, jsf], timeout=60)
        try: o = json.loads(r.stdout.decode("utf-8", "replace"))
        except Exception: o = {}
        check("6 pairing (page, node): the Alerts script runs with the pairing flow in it", bool(o), (r.stdout[-300:], r.stderr[-900:]))
        if o:
            f1, nn, d = o["first"], o["none"], o["found"]
            check("6 pairing (page, node): the first press of Find chat ID shows a 6-digit code with the instruction; nothing is sent to the router and the box stays empty",
                  re.match(r"^RALR_87 \d{6}$", f1["res"] or "") and f1["posted"] == 0 and re.match(r"^\d{6}$", f1["code"] or "") and f1["chat"] == "", f1)
            check("6 pairing (page, node): the second press posts the code; 'none' keeps the code and shows it again for another try",
                  nn["post"] == "action=tgpair&code=" + f1["code"] and nn["codeKept"] and nn["res"] == f1["code"] + " - RALR_75" and nn["chat"] == "", nn)   # the code first: the line is clipped at its end
            check("6 pairing (page, node): found - the id fills the box, the chat's type and name are shown, the form is marked changed (Save is asked for), "
                  "the code is used up; the next press starts over with a code and posts nothing",
                  d["chat"] == "4242" and d["res"] == "RALR_88 private Ann (@annx)" and d["dirty"] and d["code"] == ""
                  and o["second"]["newCode"] and o["second"]["res"].startswith("RALR_87 "), (d, o["second"]))
            check("6 pairing (page, node): an answer with the id only still pairs; an answer that does not start with a number fills nothing; "
                  "a name with markup is shown as text and only the id is taken",
                  o["noname"] == {"res": "RALR_83", "chat": "-9001"} and o["bad"]["chat"] == "-9001" and o["bad"]["res"].startswith("RALR_84")
                  and o["markup"] == {"chat": "77", "res": "RALR_88 private <b>x</b>"}, (o["noname"], o["bad"], o["markup"]))
            check("6 pairing (page, node): over unsaved changes no code is made (save first); a code older than 10 minutes is replaced",
                  o["dirty"] == "RALR_44" and o["expired"]["fresh"] and o["expired"]["res"].startswith("RALR_87 "), (o["dirty"], o["expired"]))
            # REAPER-ALERT-UI (2026-12-14): a refusal about one destination is shown in its section; the Save line names it
            check("7 kept secret (page, node): the save error 'kept' names the destination whose server was changed, in that destination's section; "
                  "a line number that matches no destination stays beside Save",
                  o["kept"] == "ERR RALR_70 ntfy|RALR_70 RALR_86 ntfy" and o["line"] == "ERR RALR_70 RALR_71", (o["kept"], o["line"]))
            check("7b topic16 (page, node): the save error 'short' shows the 16-character rule in the ntfy section",
                  o.get("short") == "ERR RALR_70 ntfy|RALR_70 RALR_90", o.get("short"))
    elif not NODE:
        note("node is not installed - the page's pairing flow is checked by its text only")

    # ============================================================================== 10  the language packs
    wdir = os.path.join(SRC, "www")
    packs = sorted(f for f in os.listdir(wdir) if re.match(r"^[A-Z]{2}\.dict$", f)) if os.path.isdir(wdir) else []
    wrong, en = {}, {}
    for pk in packs:
        lines = open(os.path.join(wdir, pk), "rb").read().decode("utf-8", "replace").split("\n")
        if lines and lines[-1] == "":
            lines.pop()
        at = lambda n: lines[n - 1].rstrip("\r") if len(lines) >= n else ""
        # 2026-12-14 (REAPER-ALERT-FIRST): RALR_91 appended as line 9527 - nothing before it moved
        five = {19: at(9455), 75: at(9511), 86: at(9522), 87: at(9523), 88: at(9524), 89: at(9525), 90: at(9526), 91: at(9527)}
        why = []
        if len(lines) < 9527: why.append("%d lines" % len(lines))
        if "%1" in five[91] or "Security Review" not in five[91]: why.append("RALR_91 has a %1 or does not name the Security Review")
        for k in (89, 90):
            if "%1" in five[k]: why.append("RALR_%d has a %%1" % k)
            if "16" not in five[k] or "ntfy.sh" not in five[k]: why.append("RALR_%d does not name 16 and ntfy.sh" % k)
        for k, l in five.items():
            if not l.startswith("RALR_%d=" % k) or not l[len("RALR_%d=" % k):].strip(): why.append("RALR_%d is not on its line" % k)
            if "`" in l or "${" in l: why.append("RALR_%d has a backtick or ${" % k)
        for k in (86, 87, 88):
            if five[k].count("%1") != 1: why.append("RALR_%d has no single %%1" % k)
        for k in (19, 75):
            if "%1" in five[k]: why.append("RALR_%d has a %%1" % k)
        if not five[87].startswith("RALR_87=%1 "): why.append("RALR_87 does not START with the code (%1): the page clips the end of a long line")
        if why: wrong[pk] = why
        if pk == "EN.dict": en = five
    check("10 packs: 25 language packs", len(packs) == 25, len(packs))
    check("10 packs: every pack has RALR_86, 87 and 88 on lines 9522-9524 with one %1 each, then RALR_89 and 90 (the 16-character topic rule) on 9525-9526, "
          "naming 16 and ntfy.sh with no %1, then RALR_91 (the first-save note) on 9527; RALR_19 and RALR_75 are still on lines 9455 and 9511 (packs are read by line position); "
          "none is empty or holds a backtick or ${ (they sit in script template text)", len(packs) == 25 and not wrong, wrong)
    check("10 packs: the English strings say what the page now does - the hint and the 'not found' text speak of the code, the new ones name the server, the code and the chat; "
          "the topic note speaks of a typed topic and Generate, the refusal of a longer topic",
          "code" in en.get(19, "") and "code" in en.get(75, "") and "server" in en.get(86, "") and "code" in en.get(87, "") and "Chat found" in en.get(88, "")
          and "type yourself" in en.get(89, "") and "Generate" in en.get(89, "") and "access token" in en.get(89, "") and "longer topic" in en.get(90, ""), en)
finally:
    WORK_TD.cleanup()

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
