#!/usr/bin/env python3
"""System Log: one line for one thing (2026-12-14; REAPER-HOSTAPD-LEAVE-ONCE, REAPER-DNSMASQ-ONEBLOCK,
REAPER-DNSMASQ-STARTBLOCK, REAPER-DNSMASQ-HOSTS-ONCE, REAPER-LOG-NAMEONCE).

WHY. The System Log showed the same line twice in four places, read on a router:
  1. A Wi-Fi device leaving: "IEEE 802.11: disassociated" twice in one second for one leave (7 pairs among 23 lines of
     one boot). hostapd wrote the line before it looked the station up, so a second report for a station the first
     report had already removed wrote it again.
  2. The DNS server's status block ("using nameserver ...", "using only locally-known addresses for ...", 12 lines
     here) twice on every start and every reload: read_servers_file() ends with check_servers(), and the reload code
     asked for check_servers() once more right after it. At a start there was one more copy of the lines for locally
     answered names: main() checks the servers before the event loop, before the servers file is read, and the
     first event reads the file and checks again at once.
  3. "read /etc/hosts - N names" twice on every start and reload: the generated configuration names /etc/hosts
     (addn-hosts=) and the DNS server also reads that file by default.
  4. The program's name twice ("rpunctd[1234]: rpunctd: ..."): three Reaper daemons give their name to openlog() and
     started every message with it as well.

WHAT CHANGED. hostapd logs the leave for a station it still holds as associated, once. The reload code leaves the
check to read_servers_file(), which makes it also when the file cannot be read. With a servers file, the check before
the event loop does its work and writes its warnings, and leaves its status lines to the check that follows (a server
the first check drops is gone for the second, so the warnings stay). The configuration says no-hosts beside
addn-hosts=/etc/hosts (the same names, read once), for the main DNS server and for a network's own. The three
daemons' messages no longer start with the name.
The single reloads the WAN start asks for (lease released, WAN up, lease bound, first clock sync) are unchanged:
a reload also makes the DNS server open its sockets again, which a WAN interface that was re-created needs.

WHAT IT DOES. Builds the real hostapd_notif_disassoc() on the host with stand-ins for what it calls and reports the
same leave twice; builds the function as the commit before had it, when git can show it, and expects two lines
there. Starts the STAGED DNS server (ARM, under qemu-arm-static) with a servers file, sends it one reload, and counts
the lines. Reads the configuration writers and the three daemons.
Exit 0 pass, 1 fail, 77 skipped (no router tree: argv[1] or REAPER_ROUTER_SRC = .../release/src/router). The hostapd
run needs a host C compiler, the DNS server run a staged image and qemu-arm-static: each is left out with a note."""
import os, re, shutil, signal, subprocess, sys, tempfile, time, getpass

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "services.c")):
    skip("no router tree (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)")
PLAT = os.path.normpath(os.path.join(SRC, "..", "..", "src-rt-5.04behnd.4916"))
DRV_REL = "bcmdrivers/broadcom/net/wl/impl103/main/components/opensource/router_tools/hostapd/src/ap/drv_callbacks.c"
DRV = os.path.join(PLAT, *DRV_REL.split("/"))
FS = os.environ.get("REAPER_STAGED_FS") or os.path.join(PLAT, "targets", "96813GW", "fs")
CC = shutil.which("gcc") or shutil.which("cc")
Q = shutil.which("qemu-arm-static")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:700] if detail != "" else ""))
def note(msg):
    print("note: " + msg)
def rd(*rel):
    p = os.path.join(SRC, *rel)
    return open(p, encoding="utf-8", errors="replace").read() if os.path.isfile(p) else ""

# ============================================================================ 1  hostapd: one line for one leave
def func(text):
    m = re.search(r"\nvoid hostapd_notif_disassoc\(struct hostapd_data \*hapd, const u8 \*addr\)\n\{\n.*?\n\}\n", text, re.S)
    return m.group(0) if m else ""

HARNESS = r'''
#include <stdio.h>
#include <stdarg.h>
#include <string.h>
typedef unsigned char u8;
#define MACSTR "%02x:%02x:%02x:%02x:%02x:%02x"
#define MAC2STR(a) (a)[0], (a)[1], (a)[2], (a)[3], (a)[4], (a)[5]
#define MSG_DEBUG 0
#define HOSTAPD_MODULE_IEEE80211 1
#define HOSTAPD_LEVEL_INFO 2
#define WLAN_STA_AUTH 1u
#define WLAN_STA_ASSOC 2u
#define WLAN_STA_DRIVER_IND 4u
#define WPA_DISASSOC 0
#define RADIUS_ACCT_TERMINATE_CAUSE_USER_REQUEST 1
#define CONFIG_DRIVER_BRCM 1
struct hostapd_data { int x; };
struct sta_info { unsigned flags; u8 addr[6]; void *wpa_sm; void *eapol_sm; int acct_terminate_cause; };
static struct sta_info *present;
static int logs, freed;
static char last[64];
static struct sta_info *ap_get_sta(struct hostapd_data *h, const u8 *a) { (void)h; (void)a; return present; }
static void hostapd_logger(struct hostapd_data *h, const u8 *a, int m, int l, const char *fmt, ...) { (void)h; (void)a; (void)m; (void)l; logs++; strncpy(last, fmt, sizeof(last) - 1); }
static void wpa_printf(int l, const char *fmt, ...) { (void)l; (void)fmt; }
static void ap_sta_set_authorized(struct hostapd_data *h, struct sta_info *s, int a) { (void)h; (void)s; (void)a; }
static void hostapd_set_sta_flags(struct hostapd_data *h, struct sta_info *s) { (void)h; (void)s; }
static void wpa_auth_sm_event(void *sm, int e) { (void)sm; (void)e; }
static void ieee802_1x_notify_port_enabled(void *sm, int e) { (void)sm; (void)e; }
static void ap_free_sta(struct hostapd_data *h, struct sta_info *s) { (void)h; (void)s; freed++; present = NULL; }
@FUNC@
int main(void)
{
	struct hostapd_data h; struct sta_info s; u8 mac[6] = {2, 0, 0, 0, 0, 1};
	memset(&s, 0, sizeof(s));
	/* A: an associated station leaves, and the driver reports the leave twice */
	s.flags = WLAN_STA_AUTH | WLAN_STA_ASSOC; present = &s; logs = freed = 0;
	hostapd_notif_disassoc(&h, mac); hostapd_notif_disassoc(&h, mac);
	printf("A %d %d %s\n", logs, freed, last);
	/* B: a report for a station this AP does not hold */
	present = NULL; logs = freed = 0; hostapd_notif_disassoc(&h, mac);
	printf("B %d %d\n", logs, freed);
	/* C: a station that is here and not associated (authenticated only) */
	s.flags = WLAN_STA_AUTH; present = &s; logs = freed = 0; hostapd_notif_disassoc(&h, mac);
	printf("C %d %d %u\n", logs, freed, s.flags & (WLAN_STA_AUTH | WLAN_STA_ASSOC));
	/* D: no address */
	present = &s; logs = freed = 0; hostapd_notif_disassoc(&h, NULL);
	printf("D %d %d\n", logs, freed);
	return 0;
}
'''
def run_hostapd(body):
    td = tempfile.mkdtemp(prefix="hapd_")
    try:
        c = os.path.join(td, "t.c"); open(c, "w").write(HARNESS.replace("@FUNC@", body))
        r = subprocess.run([CC, "-O0", "-w", "-o", os.path.join(td, "t"), c], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        if r.returncode:
            return None, r.stdout[-600:]
        o = subprocess.run([os.path.join(td, "t")], stdout=subprocess.PIPE, universal_newlines=True).stdout
        return dict((l.split()[0], l.split()[1:]) for l in o.splitlines() if l), o
    finally:
        shutil.rmtree(td, ignore_errors=True)

drv = open(DRV, encoding="utf-8", errors="replace").read() if os.path.isfile(DRV) else ""
fn = func(drv)
check("hostapd: the function is found", bool(fn))
if fn:
    a, b, c = fn.find("sta = ap_get_sta(hapd, addr);"), fn.find("if (sta->flags & WLAN_STA_ASSOC)"), fn.find('HOSTAPD_LEVEL_INFO, "disassociated");')
    code = re.sub(r"/\*.*?\*/", "", fn, flags=re.S)
    check("hostapd: the line is written after the station is looked up, and only for an associated one",
          0 < a < b < c and code.count('"disassociated"') == 1 and "REAPER-HOSTAPD-LEAVE-ONCE" in fn, (a, b, c, code.count('"disassociated"')))
    check("hostapd: the 2026-10-15 rule (no flag push for a leave the driver reported) is still there",
          "sta->flags |= WLAN_STA_DRIVER_IND;" in fn and "ap_free_sta(hapd, sta);" in fn)
    if CC:
        res, raw = run_hostapd(fn)
        check("hostapd (run): the function builds on the host", res is not None, raw)
        if res:
            check("hostapd (run): a leave reported twice is ONE 'disassociated' line, and the station is freed once",
                  res.get("A") == ["1", "1", "disassociated"], raw)
            check("hostapd (run): a report for a station that is not here writes nothing", res.get("B") == ["0", "0"], raw)
            check("hostapd (run): a station that is here and not associated is cleared and freed without a line",
                  res.get("C") == ["0", "1", "0"], raw)
            check("hostapd (run): a report with no address does nothing", res.get("D") == ["0", "0"], raw)
        # the function as the commit before had it: two lines for the same leave
        top = os.path.normpath(os.path.join(PLAT, "..", ".."))
        g = shutil.which("git")
        old = ""
        if g:
            r = subprocess.run([g, "-C", top, "show", "HEAD:release/src-rt-5.04behnd.4916/" + DRV_REL], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, universal_newlines=True, errors="replace")
            old = func(r.stdout) if r.returncode == 0 else ""
        if old and "REAPER-HOSTAPD-LEAVE-ONCE" not in old:
            res, raw = run_hostapd(old)
            check("hostapd (run, the function as it was): the same leave writes the line TWICE", res is not None and res.get("A", [""])[0] == "2", raw)
        else:
            note("the earlier form of the function is not at HEAD - its run is left out")
    else:
        note("no host C compiler - the hostapd function is checked by its text only")

# ============================================================================ 2  dnsmasq: one status block per reload
dq = rd("dnsmasq", "src", "dnsmasq.c"); op = rd("dnsmasq", "src", "option.c")
m = re.search(r"if \(daemon->servers_file\)\s*\{(.*?)\}\s*if \(check\)\s*check_servers\(0\);", dq, re.S)
blk = m.group(1) if m else ""
check("dnsmasq: after read_servers_file() the reload code does not ask for the check a second time",
      "read_servers_file();" in blk and "check = 0;" in blk and "check = 1;" not in blk and "REAPER-DNSMASQ-ONEBLOCK" in blk, blk[-200:])
m = re.search(r"\nvoid read_servers_file\(void\)\n\{.*?\n\}\n", op, re.S)
check("dnsmasq: read_servers_file() still ends with the check itself (the reason the second one was a repeat)",
      m is not None and m.group(0).rstrip().endswith("check_servers(0);\n}"), (m.group(0)[-120:] if m else "not found"))
check("dnsmasq: a reload without a servers file is checked as before (resolv files with no-poll)",
      re.search(r"reload_servers\(daemon->resolv_files->name\);\s*check = 1;", dq) is not None)
m = re.search(r"\nvoid read_servers_file\(void\)\n\{.*?\n\}\n", op, re.S)
check("dnsmasq: a servers file that cannot be read still ends with the check (the caller no longer makes it)",
      m is not None and re.search(r'cannot read %s: %s"\), daemon->servers_file, strerror\(errno\)\);.*?check_servers\(0\);\s*return;',
                                  m.group(0), re.S) is not None and m.group(0).count("check_servers(0);") == 2)
# the status lines once at a start (REAPER-DNSMASQ-STARTBLOCK)
nw = rd("dnsmasq", "src", "network.c")
m = re.search(r"\nvoid check_servers\(int no_loop_check\)\n\{\n.*?\n\}\n", nw, re.S)
cs = m.group(0) if m else ""
check("dnsmasq: the nine status lines of the check can be left out; its two warnings are always written",
      cs.count("rsq_syslog(LOG_INFO, ") == 9 and cs.count("my_syslog(") == 2 and cs.count("my_syslog(LOG_WARNING") == 2,
      "status %d, other %d" % (cs.count("rsq_syslog(LOG_INFO, "), cs.count("my_syslog(")))
check("dnsmasq: the form that leaves a line out is one statement (safe inside the if / else chain it is used in)",
      "#define rsq_syslog(pri, ...) do { if (!reaper_servers_quiet) rsb_add(__VA_ARGS__); } while (0)\n" in nw
      and "\nint reaper_servers_quiet = 0;\n" in nw)
# 2026-12-16 (REAPER-DNSMASQ-SAMEBLOCK): the lines are collected and the block is written when it differs from the last one
check("dnsmasq: the status block ends in one place, after its last line, and not for main()'s quiet check",
      cs.count("rsb_end(servers);") == 1 and cs.find("if (!reaper_servers_quiet)\n    rsb_end(servers);") > cs.rfind("rsq_syslog(LOG_INFO, ") and nw.count("rsb_end(") == 2)
check("dnsmasq: main() asks for that only for its own check before the event loop, and only with a servers file",
      re.search(r"reaper_servers_quiet = \(daemon->servers_file != NULL\);\s*check_servers\(0\);\s*reaper_servers_quiet = 0;", dq) is not None
      and dq.count("reaper_servers_quiet = ") == 2 and (dq + nw + op).count("reaper_servers_quiet = ") == 3
      and "REAPER-DNSMASQ-STARTBLOCK" in dq)
check("dnsmasq: the first event is still sent before the event loop (it is what reads the file and checks again)",
      "send_event(pipewrite, EVENT_INIT, 0, NULL);" in dq and re.search(r"case EVENT_INIT:\s*clear_cache_and_reload\(now\);", dq) is not None)

DM = os.path.join(FS, "usr", "sbin", "dnsmasq")
def staged_has_fix():
    """the staged program is at least as new as the source it is built from"""
    try: return os.path.getmtime(DM) >= max(os.path.getmtime(os.path.join(SRC, "dnsmasq", "src", n)) for n in ("dnsmasq.c", "network.c", "option.c"))
    except OSError: return False
LOCAL = "using only locally-known addresses for blocked-one.test"
def run_dm(port, servers_file_there):
    """start the staged DNS server, read its log, send one reload, read again: (alive, log at the start, whole log, hosts file)"""
    td = tempfile.mkdtemp(prefix="dmonce_")
    try:
        hosts = os.path.join(td, "hosts"); open(hosts, "w").write("192.0.2.7 one.test\n192.0.2.8 two.test\n")
        srv = os.path.join(td, "servers")
        if servers_file_there:
            open(srv, "w").write("server=127.0.0.2#1\n")
        conf = os.path.join(td, "d.conf")
        open(conf, "w").write("\n".join(["port=%d" % port, "listen-address=127.0.0.1", "bind-interfaces", "no-resolv", "servers-file=" + srv, "no-poll",
                                         "no-hosts", "addn-hosts=" + hosts, "local=/blocked-one.test/", "local=/blocked-two.test/",
                                         "user=" + getpass.getuser(), "pid-file=" + os.path.join(td, "pid")]) + "\n")
        log = os.path.join(td, "log")
        with open(log, "w") as lf:
            p = subprocess.Popen([Q, "-L", FS, DM, "-k", "-C", conf, "--log-facility=-"], stdout=lf, stderr=subprocess.STDOUT)
            time.sleep(2.5)
            alive = p.poll() is None
            n0 = open(log, errors="replace").read()
            if alive:
                p.send_signal(signal.SIGHUP); time.sleep(2.0)
                run_dm.same = open(log, errors="replace").read()[len(n0):]
                if servers_file_there:	# a server added, one that cannot be used (a warning), then the same once more
                    open(srv, "w").write("server=127.0.0.2#1\nserver=127.0.0.3#1\nserver=127.0.0.1#%d\n" % port)
                    k = len(open(log, errors="replace").read()); p.send_signal(signal.SIGHUP); time.sleep(2.0)
                    run_dm.changed = open(log, errors="replace").read()[k:]
                    k = len(open(log, errors="replace").read()); p.send_signal(signal.SIGHUP); time.sleep(2.0)
                    run_dm.again = open(log, errors="replace").read()[k:]
                p.terminate()
                try: p.wait(timeout=5)
                except subprocess.TimeoutExpired: p.kill(); p.wait()
        return alive, n0, open(log, errors="replace").read(), hosts
    finally:
        shutil.rmtree(td, ignore_errors=True)
if os.path.isfile(DM) and Q and os.name != "nt":
    alive, n0, out, hosts = run_dm(45411, True)
    same, changed, again = run_dm.same, run_dm.changed, run_dm.again
    ns0, ns = n0.count("using nameserver 127.0.0.2#1"), same.count("using nameserver 127.0.0.2#1")
    rh0, rh = n0.count("read " + hosts), same.count("read " + hosts)
    lo0, lo = n0.count(LOCAL), same.count(LOCAL)
    UNCH = "name servers unchanged ("
    if not staged_has_fix():
        note("the staged DNS server is older than its source (build first): its run is shown, not judged - at the start %d "
             "'using nameserver' and %d local-name line(s), after one reload %d and %d" % (ns0, lo0, ns, lo))
    else:
        check("dnsmasq (run): the staged DNS server starts with a servers file", alive and ns0 >= 1, out[-500:])
        check("dnsmasq (run): the status block once at the start, not again for a reload that changes nothing",
              ns0 == 1 and lo0 == 1 and UNCH not in n0 and ns == 0 and lo == 0, "start %d/%d, reload %d/%d\n%s" % (ns0, lo0, ns, lo, same[-700:]))
        check("dnsmasq (run): that reload says so in one line, with the number of servers", same.count(UNCH + "1 in use)") == 1, same[-500:])
        check("dnsmasq (run): the reload itself is done: the hosts file is read once at the start and once more (no-hosts + addn-hosts)",
              rh0 == 1 and rh == 1, "start %d, reload %d" % (rh0, rh))
        check("dnsmasq (run): a changed servers file gives the whole block again",
              all(changed.count(x) == 1 for x in ("using nameserver 127.0.0.2#1", "using nameserver 127.0.0.3#1", LOCAL)) and UNCH not in changed, changed[-700:])
        check("dnsmasq (run): a warning about a server is written at every reload, also when the block is the same",
              changed.count("ignoring nameserver 127.0.0.1 - local interface") == again.count("ignoring nameserver 127.0.0.1 - local interface") == 1 and again.count(UNCH) == 1 and LOCAL not in again, (changed[-400:], again[-400:]))
        # the same with a servers file that is not there: the one check is still made, with its lines
        alive2, m0, mout, _h = run_dm(45412, False)
        check("dnsmasq (run): with a servers file that cannot be read the server still starts and says so",
              alive2 and m0.count("cannot read ") == 1, m0[-500:])
        check("dnsmasq (run): and its status lines are still written once; the reload says unchanged",
              m0.count(LOCAL) == 1 and mout.count(LOCAL) == 1 and mout.count(UNCH + "0 in use)") == 1, "start %d, in all %d\n%s" % (m0.count(LOCAL), mout.count(LOCAL), mout[-900:]))
else:
    note("no staged DNS server or no qemu-arm-static - the reload is checked by the source text only")

# ============================================================================ 3  /etc/hosts read once
sv = rd("rc", "services.c"); sd = rd("rc", "sdn.c")
check("rc: the main DNS server's configuration says no-hosts beside addn-hosts=/etc/hosts",
      'fprintf(fp, "no-hosts\\n"\n\t\t    "addn-hosts=/etc/hosts\\n");' in sv and sv.count('addn-hosts=/etc/hosts\\n"') == 1
      and "REAPER-DNSMASQ-HOSTS-ONCE" in sv)
check("rc: a network's own DNS server that takes the router's names says the same",
      'else if(pmtl->sdn_t.ahs_sw)\t/* REAPER-DNSMASQ-HOSTS-ONCE: named once, the default read of the same file off */\n'
      '\t\t\tfprintf(fp, "no-hosts\\n"\n\t\t\t\t    "addn-hosts=/etc/hosts\\n");' in sd)
check("rc: a network that hides the main network's names still gets no-hosts alone (REAPER-GUESTDNS)",
      'if (reaper_sdn_hide_lan_names(pmtl))\t/* 2026-11-13 (owner): REAPER-GUESTDNS */\n\t\t\tfprintf(fp, "no-hosts\\n");\n\t\telse if' in sd)
ca = rd("dnsmasq", "src", "cache.c")
check("dnsmasq: no-hosts switches off only the default read; a named file is still read",
      "if (!option_bool(OPT_NO_HOSTS))" in ca and re.search(r"if \(option_bool\(OPT_NO_HOSTS\) && !daemon->addn_hosts\)", ca) is not None)

# ============================================================================ 4  the program's name once
for name, rel, sample in (("rpunctd", ("rpunctd", "rpunctd.c"), None), ("rtrafd", ("rtrafd", "rtrafd.c"), "\"store '%s' not mounted yet - holding history in RAM"),
                          ("rednsd", ("rednsd", "rednsd.c"), '"encrypted DNS for devices on %d address(es)"')):
    t = rd(*rel)
    code = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    check("%s: gives its name to the system log once (openlog), and no message starts with it" % name,
          code.count('openlog("%s", LOG_PID, LOG_DAEMON);' % name) == 1 and ('"%s: ' % name) not in code and "REAPER-LOG-NAMEONCE" in t,
          code.count('"%s: ' % name))
    n = len(re.findall(r"\b(?:syslog|logmsg)\(LOG_[A-Z]+,", code))
    check("%s: its messages are all still there (%d system-log calls)" % (name, n), n >= {"rpunctd": 26, "rtrafd": 21, "rednsd": 10}[name], n)
    if sample:
        check("%s: a message as it reads now" % name, sample in t, sample)
for name in ("rpunctd", "rtrafd", "rednsd"):
    hit = [os.path.join(dp, f) for dp, dn, fs in os.walk(FS) for f in fs if f == name] if os.path.isdir(FS) else []
    if hit and os.path.getmtime(hit[0]) >= os.path.getmtime(os.path.join(SRC, name, name + ".c")):
        data = open(hit[0], "rb").read()
        check("%s (staged program): no message text starts with the name" % name, (name + ": ").encode() not in data, data.count((name + ": ").encode()))
    else:
        note("no staged %s newer than its source - the program itself is not read" % name)

print()
if fails:
    print("FAILED %d:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("PASS")
sys.exit(0)
