#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""An AiMesh node is exempt while it is ONLINE, not while it is merely paired (REAPER-AIMESH-PRESENCE, review
2026-12-20 G-1; the owner's choice: presence + alert).

WHY THIS EXISTS. Every Reaper layer exempted the addresses of the pairing registry. A node that is unplugged, broken or
sold stays in that registry until the admin removes it, so its addresses stayed exempt for ever: a device that took one
left Gatekeeper's hold, the rules engine, Policy Routing and the Encrypted DNS block, with no second device on the
network to give it away, and nothing was logged.

WHAT IT DOES. (A) Builds the presence block of rc/reaper_aimesh.c on the host and walks it: records from both registry
lists, online by any address of the node, the grace after the last report and after a boot, the addresses that fall out,
a registry that does not fit. (B) Builds the "address in use while its node is offline" block against a made-up bridge
forwarding table: said once, only after the address was seen twice nine minutes apart, never for the bridge's own
entries, forgotten when the node is back. (C) Pins the wiring: the mesh daemon's table is attached read-only, never
created, never locked, and checked for its size; every way out of it answers with the whole registry; the set, and
Gatekeeper's rules, are written from the nodes that are online; an offline node keeps one door in Gatekeeper (the mesh
daemon's port, input only) so that it can report again; the daemon looks every half minute; the alert follows the
"new node" switch.

Exit 0 pass, 1 fail, 77 skipped (no gcc, or no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import os, re, shutil, struct, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
CC = shutil.which("gcc") or shutil.which("cc")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "reaper_aimesh.c")) or not CC:
    print("SKIP: no router tree (argv[1] or REAPER_ROUTER_SRC) or no host C compiler"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)
        if detail != "": print("       " + str(detail)[:900])
def rd(*p): return open(os.path.join(SRC, *p), encoding="utf-8", errors="surrogateescape").read()
def code(t): return re.sub(r"/\*.*?\*/", " ", t, flags=re.S)
am, gk, gkd, rch = rd("rc", "reaper_aimesh.c"), rd("rc", "gatekeeper.c"), rd("gkd", "gkd.c"), rd("rc", "rc.h")
alh, rn, lan, gst = rd("shared", "reaper_alert.h"), rd("wallguard", "rnotify.sh"), rd("rc", "lan.c"), rd("rc", "reaper_guest.c")
amc = code(am)
tmp = tempfile.mkdtemp(prefix="amp_")
HDR = "#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <strings.h>\n#include <ctype.h>\n"
try:
    v = re.search(r"static int aimesh_valid_mac\(const char \*m\)\n\{.*?\n\}\n", am, re.S)
    m = re.search(r"/\* REAPER-AIMESH-LIVE-BEGIN.*?\*/(.*?)/\* REAPER-AIMESH-LIVE-END \*/", am, re.S)
    a = re.search(r"/\* REAPER-AIMESH-ALIAS-BEGIN.*?\*/(.*?)/\* REAPER-AIMESH-ALIAS-END \*/", am, re.S)
    check("reaper_aimesh.c carries the presence block and the alias block", bool(v and m and a))
    if not (v and m and a): sys.exit(1)

    # ------------------------------------------------------------------ (A) presence
    c = os.path.join(tmp, "live.c")
    open(c, "w").write(HDR + v.group(0) + m.group(1) + r'''
int main(int c, char **v) {
	static struct aimesh_rec rec[AIMESH_RECS]; static char on[16][18], a[8][18], b[8][18]; char sig[40]; int nrec, i, s, k, na = 0, nb = 0;
	if (!strcmp(v[1], "sig")) {
		for (i = 2; i < c; i++) { if (v[i][0] == '|') { na = -1 - na; continue; } if (na >= 0) strcpy(a[na++], v[i]); else strcpy(b[nb++], v[i]); }
		if (na < 0) na = -1 - na;
		aimesh_sig(a, na, b, nb, sig, sizeof(sig)); printf("%s\n", sig); return 0;
	}
	nrec = aimesh_records(v[1], rec, 0); if (nrec >= 0) nrec = aimesh_records(v[2], rec, nrec);
	printf("recs %d:", nrec); if (nrec < 0) { printf("\n"); return 0; }
	for (i = 0; i < nrec; i++) printf(" %s/%d", rec[i].mac[0] + 15, rec[i].n);
	printf("\n");
	for (s = 3; s < c; s++) {
		long up = atol(v[s]); char *p = strchr(v[s], '='); int non = 0;
		for (p = p ? p + 1 : NULL; p && strlen(p) >= 17 && non < 16; p = strchr(p, ',') ? strchr(p, ',') + 1 : NULL) { memcpy(on[non], p, 17); on[non++][17] = 0; }
		aimesh_judge(rec, nrec, on, non, up, 900);
		for (i = 0; i < nrec; i++) printf("%s=%d ", rec[i].mac[0] + 15, rec[i].exempt);
		printf("out:");
		for (i = 0; i < nrec; i++) for (k = 0; k < rec[i].n; k++) if (aimesh_mac_out(rec, nrec, rec[i].mac[k])) printf(" %s", rec[i].mac[k] + 15);
		printf("\n");
	}
	return 0; }
''')
    r = subprocess.run([CC, "-Wall", "-Werror", "-o", os.path.join(tmp, "live"), c], capture_output=True, text=True)
    check("the presence block builds with -Wall -Werror", r.returncode == 0, r.stderr)
    def live(*args): return [l.strip() for l in subprocess.run([os.path.join(tmp, "live")] + [str(x) for x in args], capture_output=True, text=True).stdout.splitlines()]
    A, A2, A5, A6 = "02:00:5E:00:53:0A", "02:00:5E:00:53:1A", "02:00:5E:00:53:2A", "02:00:5E:00:53:3A"
    B, B2, B5, B6 = "02:00:5E:00:53:0B", "02:00:5E:00:53:1B", "02:00:5e:00:53:2b", "02:00:5E:00:53:3B"
    L0 = "<%s>%s>%s>1700000000<%s>%s>%s>1700000001" % (A, A2, A5, B, B2, B5)
    L1 = "<%s>%s>><%s>%s>>" % (A, A6, B.lower(), B6)
    o = live(L0, L1)
    check("one record for each node; the 6 GHz list joins the node's record, whatever the case", o == ["recs 2: 0A/4 0B/4"], o)
    o = live(L0, L1, "100=%s,%s" % (A, B))
    check("both nodes online: both exempt, no address falls out", o[1:] == ["0A=1 0B=1 out:"], o)
    o = live(L0, L1, "100=%s,%s" % (A, B), "200=%s" % A, "999=%s" % A, "1000=%s" % A, "1001=%s" % A)
    check("a node that stops reporting stays exempt for the grace (900 s after its last report), then all its addresses fall out",
          o[2:] == ["0A=1 0B=1 out:", "0A=1 0B=1 out:", "0A=1 0B=0 out: 0B 1B 2B 3B", "0A=1 0B=0 out: 0B 1B 2B 3B"], o)
    o = live(L0, L1, "100=%s,%s" % (A, B), "200=%s" % A, "1200=%s" % A, "1230=%s,%s" % (A, B), "1260=%s" % A, "2100=%s" % A, "2131=%s" % A)
    check("a node that reports again is exempt again at once, and its grace counts from that report",
          o[3:] == ["0A=1 0B=0 out: 0B 1B 2B 3B", "0A=1 0B=1 out:", "0A=1 0B=1 out:", "0A=1 0B=1 out:", "0A=1 0B=0 out: 0B 1B 2B 3B"], o)
    o = live(L0, L1, "60=", "500=", "959=", "960=")
    check("after a boot nobody has reported yet: the grace counts from the first look, then both fall out", o[1:] == ["0A=1 0B=1 out:"] * 3 + ["0A=0 0B=0 out: 0A 1A 2A 3A 0B 1B 2B 3B"], o)
    o = live(L0, L1, "100=%s" % B5.upper(), "2000=%s" % A6)
    check("any address of the node's row counts (the table holds its station addresses too)", o[1:] == ["0A=1 0B=1 out:", "0A=1 0B=0 out: 0B 1B 2B 3B"], o)
    o = live(L0, L1, "5000=%s,%s" % (A, B), "100=%s" % A, "900=%s" % A, "1000=%s" % A)
    check("an uptime that starts again does not cut a node off: its grace starts again", o[2:] == ["0A=1 0B=1 out:", "0A=1 0B=1 out:", "0A=1 0B=0 out: 0B 1B 2B 3B"], o)
    o = live("junk<zz>1<%s;rm -rf />x" % A[:10], "")
    check("text that is no address makes no record", o == ["recs 0:"], o)
    big = "".join("<02:00:00:00:%02X:01>02:00:00:00:%02X:02>1" % (i, i) for i in range(65))
    check("a registry with more nodes than the table here does not fit (the caller answers with the whole registry)",
          live(big, "") == ["recs -1:"] and live(big[:64 * 38], "")[0].startswith("recs 64:"), live(big, ""))
    wide = "<" + ">".join("02:00:00:01:00:%02X" % i for i in range(13))
    check("a record with more addresses than fit does not fit either", live(wide, "") == ["recs -1:"] and live(wide[:1 + 12 * 18 - 1], "") == ["recs 1: 00/12"], live(wide, ""))
    s1, s2, s3, s4 = live("sig", A, B), live("sig", A, "|", B), live("sig", B, A), live("sig", A.lower(), B)
    check("the list signature: an address that moves to the door changes it, the order changes it, the case does not",
          len({s1[0], s2[0], s3[0]}) == 3 and s1 == s4 and s1[0].startswith("2/0/") and s2[0].startswith("1/1/"), (s1, s2, s3, s4))

    # ------------------------------------------------------------------ (B) an address in use while its node is offline
    net, st = os.path.join(tmp, "net"), os.path.join(tmp, "alias.state")
    c = os.path.join(tmp, "alias.c")
    open(c, "w").write(HDR + '#include <stdarg.h>\n#include <unistd.h>\n#include <fcntl.h>\n#include <dirent.h>\n#include <sys/types.h>\n#define LOG_WARNING 4\n'
        '#define AIMESH_ALIAS "%s"\n#define AIMESH_SYSNET "%s"\n' % (st, net) + r'''
static long UP;
static long uptime(void) { return UP; }
static size_t strlcpy(char *d, const char *s, size_t n) { size_t l = strlen(s); if (n) { size_t k = l < n - 1 ? l : n - 1; memcpy(d, s, k); d[k] = 0; } return l; }
static void reaper_log(int lv, const char *tag, const char *fmt, ...) { va_list ap; va_start(ap, fmt); printf("W%d ", lv); vprintf(fmt, ap); printf("\n"); va_end(ap); }
static void reaper_alert(const char *ev, const char *fmt, ...) { va_list ap; va_start(ap, fmt); printf("ALERT %s ", ev); vprintf(fmt, ap); printf("\n"); va_end(ap); }
''' + a.group(1) + r'''
int main(int c, char **v) { static char door[40][18]; int i, nd = 0; UP = atol(v[1]);
	for (i = 2; i < c && nd < 40; i++) strcpy(door[nd++], v[i]);
	aimesh_alias(door, nd); return 0; }
''')
    r = subprocess.run([CC, "-Wall", "-Werror", "-o", os.path.join(tmp, "alias"), c], capture_output=True, text=True)
    check("the alias block builds with -Wall -Werror", r.returncode == 0, r.stderr)
    def fdb(br, *ents):
        """a bridge forwarding table as the kernel gives it: 16 bytes for each entry, the address first, is_local at 7"""
        os.makedirs(os.path.join(net, br), exist_ok=True)
        with open(os.path.join(net, br, "brforward"), "wb") as f:
            for mac, local in ents:
                f.write(bytes(int(x, 16) for x in mac.split(":")) + struct.pack("<BBIBBH", 1, local, 100, 0, 0, 0))
    def alias(up, *door): return subprocess.run([os.path.join(tmp, "alias"), str(up)] + list(door), capture_output=True, text=True).stdout.splitlines()
    def state(): return open(st).read().split() if os.path.exists(st) else None
    os.makedirs(os.path.join(net, "eth0")); os.makedirs(os.path.join(net, "lo"))
    X, Y, OTHER = "02:00:5E:00:53:0B", "02:00:5E:00:53:1B", "02:00:5E:00:53:77"
    fdb("br0", (OTHER, 0), (X, 1))
    check("no node is offline: nothing to look for, no state", alias(1000) == [] and state() is None, state())
    check("the address as the bridge's own entry is not a device using it", alias(1000, X, Y) == [] and state() is None, state())
    fdb("br0", (OTHER, 0), (X, 0))
    check("first seen: noted, not said (a node that comes back is seen before it has reported)", alias(1000, X, Y) == [] and state() == [X, "1000", "0"], state())
    check("seen again five minutes later: still not said", alias(1300, X, Y) == [] and state() == [X, "1000", "0"], state())
    o = alias(1540, X, Y)
    check("seen again nine minutes after the first time, the node offline all the while: one warning and one alert that name the address",
          len(o) == 2 and o[0].startswith("W4 the address %s belongs to an AiMesh node that is offline" % X) and o[1] == "ALERT mesh-alias %s" % X and state() == [X, "1000", "1"], o)
    check("...and said once", alias(2200, X, Y) == [] and state() == [X, "1000", "1"], state())
    check("the node is back (its addresses are no longer asked about): forgotten", alias(2300) == [] and state() is None, state())
    check("offline again: it starts over", alias(5000, X, Y) == [] and alias(5539, X, Y) == [] and len(alias(5540, X, Y)) == 2, state())
    os.remove(st); fdb("br0", (OTHER, 0)); fdb("br55", (Y.lower().upper(), 0))
    check("an address on another bridge (a guest network) counts too", alias(100, X, Y) == [] and state() == [Y, "100", "0"], state())
    fdb("br55", (OTHER, 0))
    check("not in any table at the later look: nothing is said, the first sighting is kept", alias(700, X, Y) == [] and state() == [Y, "100", "0"], state())
    fdb("br55", *([("02:00:00:00:%02X:%02X" % (i >> 8, i & 255), 0) for i in range(300)] + [(Y, 0)]))
    o = alias(900, X, Y)
    check("found behind 300 other entries (the table is read to its end), and said now", len(o) == 2 and o[1] == "ALERT mesh-alias %s" % Y, o)
    os.remove(st)
    check("an uptime that starts again does not bring the warning forward", alias(5000, Y) == [] and alias(100, Y) == [] and alias(600, Y) == [] and len(alias(640, Y)) == 2, state())

    # ------------------------------------------------------------------ (C) the wiring
    tb = amc[amc.index("static int aimesh_table_online("):amc.index("int reaper_aimesh_macs_live(")]
    check("the mesh daemon's table is found, never created, and attached read-only",
          "shmget((key_t)KEY_SHM_CFG, 0, 0)" in tb and "IPC_CREAT" not in am and "shmat(id, NULL, SHM_RDONLY)" in tb and tb.count("shmdt(t);") == 2)
    check("a table of another size, or a row count that cannot be, is 'another layout' (-1), not read",
          re.search(r"if \(ds\.shm_segsz != sizeof\(CM_CLIENT_TABLE\)\)\s*return -1;", tb) is not None
          and re.search(r"if \(cnt < 0 \|\| cnt > CFG_CLIENT_NUM\) \{\s*shmdt\(t\);\s*return -1;", tb) is not None)
    check("no lock of the closed mesh daemon is ever waited on", "CFG_FILE_LOCK" not in amc and "cfg_mnt\"" not in amc)
    check("online is the AiMesh page's own test, and row 0 (this router) is not a node",
          "if (up - (long)t->reportStartTime[i] >= OFFLINE_THRESHOLD)" in tb and "for (i = 1; i < cnt; i++)" in tb)
    lv = amc[amc.index("int reaper_aimesh_macs_live("):amc.index("void reaper_aimesh_gk_mark(")]
    check("the answer starts as the whole registry, and stays that on a node, with no table, another layout, no memory or a registry that does not fit",
          "int n = reaper_aimesh_macs(macs, max, dropped);" in lv and re.search(r'if \(!n \|\| nvram_get_int\("re_mode"\) == 1\)\s*return n;', lv) is not None
          and re.search(r"if \(st <= 0\) \{.*?return n;\s*\}", lv, re.S) is not None and re.search(r"calloc\(AIMESH_RECS, sizeof\(\*rec\)\)\) == NULL\)\s*return n;", lv) is not None
          and re.search(r"if \(nrec <= 0\) \{\s*free\(rec\);\s*return n;", lv) is not None)
    check("another layout is said once for each boot, as a warning", 'if (st < 0 && !f_exists(AIMESH_LAYOUT))' in lv and 'reaper_log(LOG_WARNING, "reaper_aimesh", "the mesh daemon\'s node table has another layout' in lv)
    check("the state is kept in the root-only /tmp/reaper, under its own lock, written aside and renamed",
          '#define AIMESH_SEEN\t"/tmp/reaper/aimesh.seen"' in am and 'file_lock("reaper_aimesh_st")' in lv and 'rename(AIMESH_SEEN ".tmp", AIMESH_SEEN)' in lv
          and lv.index('reaper_secure_dir("/tmp/reaper", 0700);\n\tlock') < lv.index("fopen(AIMESH_SEEN"))
    check("the grace is 15 minutes", "#define AIMESH_GRACE\t900" in am and "aimesh_judge(rec, nrec, on, non, up, AIMESH_GRACE);" in lv)
    check("a node that goes offline, and one that is back, is one line each (not at the first look)",
          "if (rec[i].was < 0 || rec[i].was == rec[i].exempt)" in lv and lv.count('logmessage("reaper_aimesh", "AiMesh node %s is ') == 2)
    sy = amc[amc.index("int reaper_aimesh_sync_main("):]
    check("the set is filled from the nodes that are online",
          "n = reaper_aimesh_macs_live(macs, REAPER_AIMESH_MAX, &dropped, door, &nd);" in sy and "reaper_aimesh_macs(macs" not in sy)
    check("-q leaves before any ipset run when the list is the one the set holds",
          re.search(r'if \(quick && f_read_string\(AIMESH_LIVE, was, sizeof\(was\)\) > 0 && !strcmp\(was, sig\)\)\s*return 0;\s*lock = file_lock\("reaper_aimesh"\);', sy) is not None
          and sy.index("return 0;") < sy.index('eval("ipset", "create"') and sy.index('eval("ipset", "swap"') < sy.index("f_write_string(AIMESH_LIVE, sig, 0, 0);"))
    check("Gatekeeper is asked for a rebuild when its rules were written from another list: only with Gatekeeper on, never from rc itself, at most once a minute",
          re.search(r'if \(getpid\(\) != 1 && nvram_match\("gk_enable", "1"\) && is_routing_enabled\(\)\s*&& f_read_string\(AIMESH_GKSIG, was, sizeof\(was\)\) > 0 && strcmp\(was, sig\)\)', sy) is not None
          and "if (last <= 0 || last > up || up - last >= 60)" in sy and sy.count('notify_rc("restart_gk");') == 1)
    check("the look for a node address in use runs in the applet, under its lock, with the offline addresses",
          re.search(r'lock = file_lock\("reaper_aimesh"\);\s*aimesh_nodelog\(\);\s*aimesh_alias\(door, nd\);\s*file_unlock\(lock\);', sy) is not None)
    check("the wait is nine minutes and the warning is a warning with the alert beside it",
          "#define AIMESH_ALIAS_WAIT\t540" in am and amc.count('reaper_alert("mesh-alias", "%s", door[i]);') == 1 and 'reaper_log(LOG_WARNING, "reaper_aimesh", "the address %s belongs to an AiMesh node that is offline' in amc)
    check("rc.h declares both", "extern int reaper_aimesh_macs_live(char macs[][18], int max, int *dropped, char door[][18], int *ndoor);" in rch
          and "extern void reaper_aimesh_gk_mark(char macs[][18], int n, char door[][18], int nd);" in rch)

    gkr = code(gk[gk.index("static void gk_emit_relist(FILE *f)"):gk.index("#endif /* RTCONFIG_CFGSYNC */")])
    check("Gatekeeper writes its node rules from the nodes that are online, and marks the list it used",
          "nseen = reaper_aimesh_macs_live(seen, REAPER_AIMESH_MAX, &dropped, door, &ndoor);" in gkr and "reaper_aimesh_gk_mark(seen, nseen, door, ndoor);" in gkr
          and "reaper_aimesh_macs(seen" not in gkr)
    dr = [l.strip() for l in gkr.splitlines() if "7788" in l]
    check("the door of an offline node: the mesh daemon's port, TCP and UDP, IPv4, on the main bridge, into the router only",
          dr == ['"iptables -A REAPER_GKI -i $LANIF -m mac --mac-source %s -p tcp --dport 7788 -j RETURN\\n"',
                 '"iptables -A REAPER_GKI -i $LANIF -m mac --mac-source %s -p udp --dport 7788 -j RETURN\\n",'], dr)
    d0 = gkr.index("for (i = 0; i < ndoor; i++)"); dblk = gkr[d0:gkr.index("fprintf(f, \"echo %d > \"", d0)]
    check("...and nothing else for it: no forward, nat or bridge rule, no IPv6", "REAPER_GKF" not in dblk and "REAPER_GKN" not in dblk and "ebtables" not in dblk and "ip6tables" not in dblk
          and dblk.count("%s") == 2 and "door[i], door[i]" in dblk)
    check("the full exemption rows are written for the online nodes only (the loop over nseen)", gkr.index("for (i = 0; i < nseen; i++)") < d0 and "seen[i], seen[i], seen[i], seen[i]" in gkr)

    gc = code(gkd)
    check("the Gatekeeper daemon looks every half minute, only while a node is paired, with one process",
          "#define GK_PRES_EVERY 3" in gkd and re.search(r"if \(\(\+\+pres_tick % GK_PRES_EVERY\) == 0 && strchr\(nvram_safe_get\(\"cfg_relist\"\), ':'\)\)\s*eval\(\"/sbin/reaper_aimesh_sync\", \"-q\"\);", gc) is not None)
    check("the port isolation helper and the guest layer still read the whole registry (a returning node's port, a paired node is never a guest's device)",
          "n = reaper_aimesh_macs(macs, REAPER_BRPORT_NODES, &dropped);" in lan and gst.count("reaper_aimesh_macs(") >= 2 and "reaper_aimesh_macs_live" not in lan + gst)

    # the alert: its own text, the switch of "a new node"
    check("the alert is an event of its own that follows the 'new node' switch, in the header and in the sender",
          '{ "mesh-alias", \'i\', "mesh-node" }' in alh and "mesh-alias) _eo=mesh-node ;;" in rn
          and re.search(r"^  mesh-alias\)\s+EV_SEV=3; EV_CLS=i; EV_TXT='AiMesh: a device is using the address of a node that is offline' ;;$", rn, re.M) is not None)
    hn = dict(re.findall(r'\{ "([a-z-]+)", \'([cin])\', (?:NULL|"[a-z-]*") \}', alh))
    sn = dict(re.findall(r"^  ([a-z-]+)\)\s+EV_SEV=\d; EV_CLS=([cin]);", rn, re.M))
    check("header and sender know the same events with the same classes", hn == sn and "mesh-alias" in hn and len(hn) >= 23, sorted(set(hn.items()) ^ set(sn.items())))
    check("the starting set of switches is unchanged (the new event needs no switch of its own)",
          'REAPER_ALERT_EV_DEF "review-change,review-seal,login-lock,login-fail,login-new,fw-apply,fw-revert,watch-critical,warden-self,mesh-node"' in alh
          and "EV_DEF=review-change,review-seal,login-lock,login-fail,login-new,fw-apply,fw-revert,watch-critical,warden-self,mesh-node\n" in rn)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails: print("  " + f)
    sys.exit(1)
print("\nall checks passed: a node is exempt while it is online, an offline node keeps only the mesh control port, and its address in use is said")
