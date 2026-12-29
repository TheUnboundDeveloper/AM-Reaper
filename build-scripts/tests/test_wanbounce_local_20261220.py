#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PPPoE stale-session re-dial without an outside host (2026-12-20 check, F-B2 / F-2; plan X19).

WHY THIS EXISTS. The watcher's one-shot PPPoE re-dial (v1.9.2: the ISP keeps the old session after a cold boot and
black-holes the new one; LCP still answers, so pppd never notices) pinged 1.1.1.1 and 8.8.8.8 at every tick, for
ever - the router contacting outside hosts by itself. Owner 2026-12-20: off by default as long as it does not stop
their WAN working. So the re-dial stays on and its trigger is local: wanduck's "no internet activity" state AND the
ppp interface sending with nothing received on two ticks in a row. The pings are only an extra confirmation with the
new switch reaper_wanbounce_ping (off). A line that carried traffic both ways ends the check for the boot.
2026-12-27 (REAPER-WANBOUNCE-LOCAL): wanduck reaches that state only with its DNS or ping monitoring on, both off by
default and never used in load balance, so on factory settings the re-dial could not fire. Its state counts only where
it is measured; otherwise the packet counts decide (5 or more sent per check, none received).

WHAT IT DOES. Lifts the block out of rc/rwatch.c, points its paths at a scratch folder, and runs it tick by tick under
sh and busybox ash with stand-ins for the settings, ping, kill and logger: an idle line, a healthy line, a black hole,
a black hole while wanduck says the internet is fine, the switch on with an answering host, and the re-dial switched
off. Exit 0 pass, 1 fail, 77 skipped (no router tree).
"""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "rwatch.c")):
    print("SKIP: no router source tree"); sys.exit(77)
rw = open(os.path.join(SRC, "rc", "rwatch.c"), encoding="utf-8").read()
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:400]) if detail and not cond else ""))
    if not cond: fails.append(name)

a = rw.find('"BOUNCE_MARK=/tmp/reaper/reaper_wan_bounced\\n"'); z = rw.find('"# ============ reaper v3.2.8', a)
check("the re-dial block is found", 0 < a < z)
lines = []
for ln in rw[a:z].split("\n"):
    m = re.match(r'\s*"(.*)\\n"', ln)
    if m: lines.append(m.group(1).encode("latin-1", "backslashreplace").decode("unicode_escape"))
block = "\n".join(lines) + "\n"
check("no outside host is pinged unless reaper_wanbounce_ping is 1",
      block.count("ping -c1") == 3 and 'if [ "$BGO" = 1 ] && [ "$(_nvc reaper_wanbounce_ping)" = 1 ]; then' in block)
check("the trigger reads the ppp counters, and wanduck's state only where wanduck measures it",
      '{ [ "$BMON" = 0 ] || [ "$BAUX" = 2 ]; }' in block and "statistics/tx_packets" in block)
wd_c = open(os.path.join(SRC, "rc", "wanduck.c"), encoding="utf-8", errors="replace").read()
check("wanduck still sets that state in one place, behind the settings the block reads",
      wd_c.count("WAN_AUXSTATE_NO_INTERNET_ACTIVITY") == 1 and 'nvram_get_int("wandog_enable")' in wd_c
      and 'nvram_get_int("dns_probe")' in wd_c and '"ppp_echo", tmp)) == 2' in wd_c)

T = tempfile.mkdtemp(prefix="wb_")
try:
    BB = shutil.which("busybox")
    for label, shl in (("sh", ["sh"]),) + ((("ash", [BB, "ash"]),) if BB else ()):
        d = os.path.join(T, label); os.makedirs(d)
        sysd = os.path.join(d, "sys"); tmpd = os.path.join(d, "tmp"); run = os.path.join(d, "run"); log = os.path.join(d, "log")
        body = block.replace("/sys/class/net/", sysd + "/").replace("/tmp/reaper/", tmpd + "/").replace("/var/run/", run + "/")
        def scenario(name, ticks, nv=None, ping_ok=False, echo="1"):
            """ticks: list of (tx, rx, aux) -> (redials, pings, marks)"""
            for x in (sysd, tmpd, run):
                shutil.rmtree(x, ignore_errors=True); os.makedirs(x)
            os.makedirs(os.path.join(sysd, "ppp0", "statistics"))
            open(os.path.join(run, "ppp-wan0.pid"), "w").write("4242\n")
            if os.path.exists(log): os.unlink(log)
            s = dict(reaper_wanbounce_enable="1", reaper_wanbounce_ping="0", wandog_target="", wan_proto="pppoe")
            s.update(nv or {})
            for tx, rx, aux in ticks:
                open(os.path.join(sysd, "ppp0", "statistics", "tx_packets"), "w").write("%d\n" % tx)
                open(os.path.join(sysd, "ppp0", "statistics", "rx_packets"), "w").write("%d\n" % rx)
                n = dict(wan0_primary="1", wan0_proto="pppoe", wan0_state_t="2", wan0_pppoe_ifname="ppp0", wan0_auxstate_t=str(aux), wan0_ppp_echo=echo)
                stub = ("_nvc() { case \"$1\" in %s *) echo ;; esac; }\n" % "".join("%s) echo '%s' ;; " % kv for kv in s.items())
                        + "_nv() { case \"$1\" in %s *) echo ;; esac; }\n" % "".join("%s) echo '%s' ;; " % kv for kv in n.items())
                        + "ping() { echo ping >> '%s'; return %d; }\n" % (log, 0 if ping_ok else 1)
                        + "kill() { echo \"kill $*\" >> '%s'; }\n" % log
                        + "logger() { echo \"logger $*\" >> '%s'; }\n" % log)
                sc = os.path.join(d, "t.sh"); open(sc, "w").write(stub + body)
                r = subprocess.run(shl + [sc], capture_output=True, text=True, timeout=30)
                if r.returncode != 0 or r.stderr:
                    return ("error", r.stderr[-300:])
            L = open(log).read().splitlines() if os.path.exists(log) else []
            return (sum(1 for l in L if l == "kill -HUP 4242"), sum(1 for l in L if l == "ping"),
                    os.path.exists(os.path.join(tmpd, "reaper_wan_bounced")), os.path.exists(os.path.join(tmpd, "reaper_wan_ok")))
        t = "[%s] " % label
        idle = scenario("idle", [(100, 50, 2), (100, 50, 2), (100, 50, 2), (100, 50, 2)])
        check(t + "an idle line (both counts flat) never re-dials and never pings", idle == (0, 0, False, False), idle)
        good = scenario("good", [(100, 50, 0), (130, 80, 0), (160, 110, 2), (190, 110, 2), (220, 110, 2)])
        check(t + "a line that carried traffic both ways: done for the boot, a later black hole is not this case", good == (0, 0, False, True), good)
        hole = scenario("hole", [(100, 50, 2), (130, 50, 2), (160, 50, 2), (190, 50, 2), (220, 50, 2)])
        check(t + "a black hole (sending, nothing back, wanduck says no internet) on two ticks: ONE re-dial, no ping", hole == (1, 0, True, False), hole)
        H0 = [(100, 50, 0), (130, 50, 0), (160, 50, 0), (190, 50, 0)]
        fac = scenario("factory", H0)
        check(t + "FACTORY SETTINGS (no monitoring, wanduck's state never set): a black hole gets its one re-dial", fac == (1, 0, True, False), fac)
        for what, kw in (("DNS monitoring", dict(nv={"dns_probe": "1"})), ("ping monitoring", dict(nv={"wandog_enable": "1"})), ("PPP echo with DNS", dict(echo="2"))):
            wd = scenario("wanduck ok", H0, **kw)
            check(t + "sending with nothing back while wanduck (%s) sees internet activity: no re-dial" % what, wd == (0, 0, False, False), wd)
        lb = scenario("load balance", H0, nv={"dns_probe": "1", "wans_mode": "lb"})
        check(t + "load balance: wanduck does not probe there, the packet counts decide", lb == (1, 0, True, False), lb)
        few = scenario("few", [(100, 50, 0), (103, 50, 0), (106, 50, 0), (110, 50, 0)])
        check(t + "fewer than 5 packets sent per check is no evidence", few == (0, 0, False, False), few)
        once = scenario("one tick", [(100, 50, 2), (130, 50, 2), (160, 50, 0), (190, 50, 2)], nv={"dns_probe": "1"})
        check(t + "one bad tick, then a good one: the count starts again, no re-dial", once == (0, 0, False, False), once)
        pong = scenario("ping on, answers", [(100, 50, 2), (130, 50, 2), (160, 50, 2)], nv={"reaper_wanbounce_ping": "1"}, ping_ok=True)
        check(t + "with reaper_wanbounce_ping on and a host answering: no re-dial (the old confirmation)", pong[0] == 0 and pong[1] >= 1 and not pong[2], pong)
        pdead = scenario("ping on, silent", [(100, 50, 2), (130, 50, 2), (160, 50, 2)], nv={"reaper_wanbounce_ping": "1"})
        check(t + "with reaper_wanbounce_ping on and nothing answering: one re-dial after three pings", pdead == (1, 3, True, False), pdead)
        off = scenario("off", [(100, 50, 2), (130, 50, 2), (160, 50, 2)], nv={"reaper_wanbounce_enable": "0"})
        check(t + "with the re-dial switched off nothing happens", off == (0, 0, False, False), off)
        reset = scenario("counter reset", [(100, 50, 2), (130, 50, 2), (5, 1, 2), (30, 1, 2)])
        check(t + "counters that start again (a new ppp unit) are read as a fresh start, not as traffic", reset[0] <= 1 and reset[1] == 0, reset)
finally:
    shutil.rmtree(T, ignore_errors=True)

if fails:
    print("\n%d FAILED" % len(fails)); sys.exit(1)
print("\nall checks passed")
