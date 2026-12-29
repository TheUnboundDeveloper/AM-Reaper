#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Guest isolation: guests reach only the WAN or their VPN client, the router only for DHCP/DNS/portal (2026-11-12).

WHY THIS EXISTS. Owner hard rule: a guest - every device on a Guest Portal network, and on any guest network whose
"Access Intranet" does not name the Main Network - must never see or reach non-guest devices or router features, on any path, including the
WAN fallback while its VPN client is down. Stock left it open (router services on every router address but
lan_ipaddr; signed-in portal guests accepted to anywhere via `-I FORWARD -i tun22 NEW ACCEPT`; new connections in
from a bound VPN client; a portal's IPv6 past the portal), and the Kill Switch did not hold for a portal network.

WHAT IT DOES. Compiles the REAPER-GUEST-PURE block of rc/reaper_guest.c on the host and generates the apply script
for sample network sets; checks the exact rules (a plain guest network, a Free Wi-Fi portal with its bridge, an
account portal, a VPN-bound network with the Kill Switch off and on, two WANs, no IPv6 WAN), that the layer never
ACCEPTs, the tear-down when no guest network is left, the vpnc_idx parser, and what an Access Intranet pair means
(2026-11-16: main-network access only from a pair with the Main Network; two guest networks paired = forwarding
between those two only, both still isolated). Then pins the
wiring: hook.sh, the firewall tail, the sdn / sdn_del handlers, the build, and (where the Network page has a Kill
Switch) the default-on for a new VPN binding. Exit 0 pass, 1 fail, 77 skipped (no gcc, or no router tree - argv[1]
or REAPER_ROUTER_SRC = .../release/src/router).

2026-12-11 (review 2026-12-10, REAPER-GUEST-CTDIR and REAPER-NODE-MAINLAN). The first rule of the chain to the router
let every packet of an existing connection through, so a connection a guest got to a router service in a moment
without the chain was kept. It now passes only the answers to what the router itself opened (--ctdir REPLY), and a
second rule keeps ICMP errors of a tracked connection: the three exact rule lists below carry the two rules. New at
the end: the generated rules are put into a table and walked with the firmware's rule walker - the flows a guest
needs pass as a first and as a later packet, a kept connection to a router service is dropped, and a device on a
guest bridge that carries an AiMesh node's MAC is held by Gatekeeper, the rules engine and Policy Routing like any
other device there (their node exemption names the main bridge).

2026-12-11 (review 2026-12-10 C-7, REAPER-GUEST-NAT-NOTEAR): a portal's DNS redirect (nat REAPER_GUN) is one nat
load - the chain declared, the jumps in PREROUTING deleted and the jump put back at the head, the redirects - with the
old per-call lines as its fallback. The three redirect checks read both."""
import os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
GC = os.path.join(SRC, "rc", "reaper_guest.c") if SRC else ""
if not GC or not os.path.isfile(GC):
    skip("no router tree with rc/reaper_guest.c (argv[1] or REAPER_ROUTER_SRC)")
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    skip("no host C compiler")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:600] if detail else ""))

def read(rel):
    return open(os.path.join(SRC, rel), encoding="utf-8", errors="surrogateescape").read()

gsrc = read("rc/reaper_guest.c")
m = re.search(r"/\* REAPER-GUEST-PURE-BEGIN.*?\*/(.*?)/\* REAPER-GUEST-PURE-END \*/", gsrc, re.S)
check("reaper_guest.c carries the REAPER-GUEST-PURE block", m is not None)
if not m:
    print("\n1 check failed"); sys.exit(1)

HARNESS = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <net/if.h>
#include "reaper_fwlog.h"
#include "reaper_hook.h"
#define REAPER_AIMESH_SET "reaper_aimesh"
@@PURE@@
static size_t rg_test_strlcpy(char *d, const char *s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l >= n ? n - 1 : l; memcpy(d, s, c); d[c] = 0; } return l; }
#define strlcpy rg_test_strlcpy
static void srv_fill(struct rg_net *g, int n)
{
	int k, u;
@@SRV@@
}
/* 2026-11-16 (bug review A1): the enabled networks of the pair cases (40, 41) */
static const struct rg_ref RT[] = {
	{ 0, "br0", "br0", 0 },		/* the Main Network */
	{ 0, "br0", "br0", 0 },		/* the AiMesh backhaul shares index 0 */
	{ 3, "br54", "br54", 0 },	/* guest A */
	{ 12, "br57", "br57", 0 },	/* guest B */
	{ 5, "br56", "br56", 0 },	/* guest C */
	{ 4, "tun22", "br55", 1 },	/* a Guest Portal */
	{ 9, "br0", "br0", 0 },		/* a network riding the LAN bridge */
};					/* index 8 names no enabled network */
#define NRT ((int)(sizeof(RT) / sizeof(RT[0])))
/* reaper 2026-11-19: zone paths - the shared zone-policy reader (shared/reaper_jfile.c) and the REAPER-GUEST-ZPOL
 * block of reaper_guest_gen, run here on stand-in settings (case 48) */
static const char *ZL = "", *PL = "", *SW = "0", *EN = "1", *ACC = "";
static int nvram_match(const char *k, const char *v)
{
	const char *x = !strcmp(k, "reaper_fw_zpol_guest") ? SW : !strcmp(k, "reaper_fw_enable") ? EN : "";
	return !strcmp(x, v);
}
static const char *nvram_safe_get(const char *k) { return !strcmp(k, "sdn_access_rl") ? ACC : ""; }
static char *reaper_fw_list_live(const char *k) { return strdup(!strcmp(k, "zone") ? ZL : !strcmp(k, "zpol") ? PL : ""); }
#define MTLAN_MAXINUM 22
@@ZPOLPURE@@
static void zpol_fill(struct rg_net *g, int n, const struct rg_ref *refs, int nref, const char lanif[])
{
	int k;
@@ZPOLGEN@@
}
int main(int argc, char **argv)
{
	struct rg_net g[4]; char wan4[2][IFNAMSIZ] = { "eth0", "ppp0" }; char out[16];
	int s = atoi(argv[1]), n = 0, nw4 = 1; const char *wan6 = "eth0";
	memset(g, 0, sizeof(g));
	switch (s) {
	case 1: /* plain guest network */
		g[0].sdn_idx = 5; strcpy(g[0].ifname, "br56"); strcpy(g[0].brname, "br56"); strcpy(g[0].subnet, "192.168.53.0/24"); n = 1; break;
	case 2: /* Free Wi-Fi portal */
		g[0].sdn_idx = 4; strcpy(g[0].ifname, "tun22"); strcpy(g[0].brname, "br55"); strcpy(g[0].subnet, "192.168.52.0/24"); g[0].portal = 1; n = 1; break;
	case 3: /* account portal */
		g[0].sdn_idx = 6; strcpy(g[0].ifname, "tun23"); strcpy(g[0].brname, "br57"); g[0].portal = 2; n = 1; break;
	case 4: /* VPN-bound guest network, kill switch off, two WANs, no IPv6 WAN */
		g[0].sdn_idx = 7; strcpy(g[0].ifname, "br58"); strcpy(g[0].brname, "br58"); strcpy(g[0].vpnif, "wgc5"); n = 1; nw4 = 2; wan6 = ""; break;
	case 5: /* VPN-bound portal, kill switch on */
		g[0].sdn_idx = 4; strcpy(g[0].ifname, "tun22"); strcpy(g[0].brname, "br55"); g[0].portal = 1; strcpy(g[0].vpnif, "tun12"); g[0].killsw = 1; n = 1; break;
	case 6: /* nothing to guard */
		n = 0; break;
	case 8: /* 2026-11-13: Free Wi-Fi portal with Access Intranet on */
		g[0].sdn_idx = 4; strcpy(g[0].ifname, "tun22"); strcpy(g[0].brname, "br55"); g[0].portal = 1;
		g[0].lan_ok = 1; strcpy(g[0].lanif, "br0"); n = 1; break;
	case 9: /* 2026-11-13: plain guest network flagged lan_ok by mistake - only a portal may use it */
		g[0].sdn_idx = 5; strcpy(g[0].ifname, "br56"); strcpy(g[0].brname, "br56"); g[0].lan_ok = 1; strcpy(g[0].lanif, "br0"); n = 1; break;
	case 10: /* 2026-11-14: plain guest network, the router's own VPN servers named */
		g[0].sdn_idx = 5; strcpy(g[0].ifname, "br56"); strcpy(g[0].brname, "br56");
		strcpy(g[0].srvif[0], "wgs1"); strcpy(g[0].srvif[1], "tun21"); g[0].nsrv = 2; n = 1; break;
	case 11: /* 2026-11-14: a portal handed a server list by mistake - nothing opens into a portal */
		g[0].sdn_idx = 4; strcpy(g[0].ifname, "tun22"); strcpy(g[0].brname, "br55"); g[0].portal = 1;
		strcpy(g[0].srvif[0], "wgs1"); g[0].nsrv = 1; n = 1; break;
	case 12: /* 2026-11-14: VPN-bound guest network, kill switch ON, server list - the kill switch holds */
		g[0].sdn_idx = 7; strcpy(g[0].ifname, "br58"); strcpy(g[0].brname, "br58"); strcpy(g[0].vpnif, "wgc5"); g[0].killsw = 1;
		strcpy(g[0].srvif[0], "wgs1"); g[0].nsrv = 1; n = 1; break;
	case 13: /* 2026-11-14: VPN-bound guest network, kill switch off, server list */
		g[0].sdn_idx = 7; strcpy(g[0].ifname, "br58"); strcpy(g[0].brname, "br58"); strcpy(g[0].vpnif, "wgc5");
		strcpy(g[0].srvif[0], "wgs1"); g[0].nsrv = 1; n = 1; break;
	case 20: { /* 2026-11-14: the server list as rc builds it - a plain network, a portal on tun22, another plain one */
		int i, j;
		strcpy(g[0].ifname, "br56"); strcpy(g[0].brname, "br56");
		strcpy(g[1].ifname, "tun22"); strcpy(g[1].brname, "br55"); g[1].portal = 1;
		strcpy(g[2].ifname, "br58"); strcpy(g[2].brname, "br58");
		srv_fill(g, 3);
		for (i = 0; i < 3; i++) { printf("%s:", g[i].ifname); for (j = 0; j < g[i].nsrv; j++) printf("%s,", g[i].srvif[j]); printf(" "); }
		memset(g, 0, sizeof(g)); strcpy(g[0].ifname, "br56"); strcpy(g[0].brname, "br56"); srv_fill(g, 1);
		printf("| %s:", g[0].ifname); for (j = 0; j < g[0].nsrv; j++) printf("%s,", g[0].srvif[j]); printf("\n");
		return 0; }
	case 30: case 31: case 32: case 35: { /* 2026-11-15: VPN Director list argv[2], vpn_client1..5_rgw argv[3] "a,b,c,d,e" */
		int rgw[5] = { 0, 0, 0, 0, 0 }, i;
		if (argc > 3) sscanf(argv[3], "%d,%d,%d,%d,%d", &rgw[0], &rgw[1], &rgw[2], &rgw[3], &rgw[4]);
		/* the reporter's two VLANs: br54 192.168.54.0/24, br55 192.168.53.0/24 */
		g[0].sdn_idx = 3; strcpy(g[0].ifname, "br54"); strcpy(g[0].brname, "br54"); strcpy(g[0].subnet, "192.168.54.0/24");
		g[1].sdn_idx = 4; strcpy(g[1].ifname, "br55"); strcpy(g[1].brname, "br55"); strcpy(g[1].subnet, "192.168.53.0/24");
		n = 2;
		if (s == 31) { strcpy(g[0].vpnif, "wgc5"); g[0].killsw = 1; strcpy(g[1].vpnif, "tun12"); }	/* kill switch on / off */
		if (s == 32) { strcpy(g[0].ifname, "tun22"); g[0].portal = 1; n = 1; }	/* a portal on br54 */
		if (s == 35) { g[0].subnet[0] = 0; n = 1; }	/* no IPv4 subnet known */
		for (i = 0; i < n; i++) rg_policy_vpn(&g[i], argc > 2 ? argv[2] : "", rgw);
		if (argc > 4) { /* print the exits instead */
			for (i = 0; i < n; i++) { int k; printf("%s:", g[i].ifname); for (k = 0; k < g[i].npr; k++) printf("%s|%s|%s,", g[i].pr[k].ifname, g[i].pr[k].src, g[i].pr[k].dst); printf(" "); }
			printf("\n"); return 0;
		}
		break; }
	case 34: { /* rg_cidr4 */
		const char *t[] = { "192.168.54.0/24", "10.0.0.1", "0.0.0.0/0", "1.2.3.4/33", "1.2.3.4.5", "1.2.3", "256.1.1.1", "1.2.3.4/", "1.2.3.4/24/1", "a.b.c.d", "", "1.2.3.4/-1", "255.255.255.255/32" };
		unsigned int a; int p, i;
		for (i = 0; i < 13; i++) { a = 0; p = -1; printf("%d", rg_cidr4(t[i], &a, &p)); if (i == 0) printf(":%08x/%d", a, p); printf(" "); }
		printf("\n"); return 0; }
	case 40: { /* 2026-11-16: rg_main_access and rg_peers of network argv[3] under the pair list argv[2] */
		char pe[RG_PEER_MAX][IFNAMSIZ]; int i, idx = atoi(argv[3]), np;
		np = rg_peers(argv[2], idx, RT, NRT, "br0", pe, RG_PEER_MAX);
		printf("%d:", rg_main_access(argv[2], idx, RT, NRT, "br0"));
		for (i = 0; i < np; i++) printf("%s,", pe[i]);
		printf("\n"); return 0; }
	case 41: { /* 2026-11-16: the network set as reaper_guest_gen builds it from RT and the pair list argv[2];
		    * argv[3] "ks" = network 3 bound to WireGuard client 5 with the kill switch on */
		int i;
		for (i = 0; i < NRT && n < 4; i++) {
			const struct rg_ref *r = &RT[i];
			if (r->idx == 0 || !strcmp(r->br, "br0")) continue;
			if (!r->portal && rg_main_access(argv[2], r->idx, RT, NRT, "br0")) continue;
			g[n].sdn_idx = r->idx; strcpy(g[n].ifname, r->ifname); strcpy(g[n].brname, r->br); g[n].portal = r->portal;
			if (r->portal && rg_main_access(argv[2], r->idx, RT, NRT, "br0")) { g[n].lan_ok = 1; strcpy(g[n].lanif, "br0"); }
			g[n].npeer = rg_peers(argv[2], r->idx, RT, NRT, "br0", g[n].peer, RG_PEER_MAX);
			if (argc > 3 && !strcmp(argv[3], "ks") && r->idx == 3) { strcpy(g[n].vpnif, "wgc5"); g[n].killsw = 1; }
			n++;
		}
		break; }
	case 42: /* 2026-11-16: a portal handed a peer list by mistake - a portal has no peers */
		g[0].sdn_idx = 4; strcpy(g[0].ifname, "tun22"); strcpy(g[0].brname, "br55"); strcpy(g[0].subnet, "192.168.52.0/24"); g[0].portal = 1;
		strcpy(g[0].peer[0], "br54"); g[0].npeer = 1; n = 1; break;
	case 43: case 44: case 45: /* reaper 2026-11-19: chosen devices - 43 a plain guest network, 44 kill switch on,
				    * 45 a portal handed devices, discovery and a zone path by mistake */
		if (s == 45) {
			g[0].sdn_idx = 4; strcpy(g[0].ifname, "tun22"); strcpy(g[0].brname, "br55"); strcpy(g[0].subnet, "192.168.52.0/24");
			g[0].portal = 1; g[0].mdns = 1; strcpy(g[0].zp[0].a, "br0"); strcpy(g[0].zp[0].b, "tun22"); g[0].nzp = 1;
		} else {
			g[0].sdn_idx = 5; strcpy(g[0].ifname, "br56"); strcpy(g[0].brname, "br56"); strcpy(g[0].subnet, "192.168.53.0/24");
		}
		if (s == 44) { strcpy(g[0].vpnif, "wgc5"); g[0].killsw = 1; }
		strcpy(g[0].devlan, "br0"); strcpy(g[0].dev4[0], "192.168.50.10"); strcpy(g[0].dev4[1], "192.168.50.20"); g[0].ndev = 2;
		n = 1; break;
	case 46: /* reaper 2026-11-19: device discovery on */
		g[0].sdn_idx = 5; strcpy(g[0].ifname, "br56"); strcpy(g[0].brname, "br56"); strcpy(g[0].subnet, "192.168.53.0/24");
		g[0].mdns = 1; n = 1; break;
	case 47: { /* reaper 2026-11-19: rg_dev_resolve - argv[2] devices, argv[3] dhcp_staticlist, argv[4] dhcp_static_x,
		    * argv[5] lan_ipaddr (default 192.168.50.1); mask 255.255.255.0; AiMesh nodes aa:bb:cc:00:00:01 / :02 */
		char aim[2][18] = { "AA:BB:CC:00:00:01", "aa:bb:cc:00:00:02" }, o[RG_DEV_MAX][16], sk[1024];
		int i, nd;
		nd = rg_dev_resolve(argv[2], argv[3], atoi(argv[4]), argc > 5 ? argv[5] : "192.168.50.1", "255.255.255.0", aim, 2,
				    o, RG_DEV_MAX, sk, sizeof(sk));
		for (i = 0; i < nd; i++) printf("%s,", o[i]);
		printf("|%s\n", sk); return 0; }
	case 48: { /* reaper 2026-11-19: zone paths as reaper_guest_gen builds them - the network set of case 41 under the pair
		    * list argv[6]; argv[2] zone list, argv[3] zone policies, argv[4] reaper_fw_zpol_guest, argv[5] reaper_fw_enable;
		    * argv[7] "ks" = network 3 bound to wgc5 with the kill switch on */
		int i;
		ZL = argv[2]; PL = argv[3]; SW = argv[4]; EN = argv[5]; ACC = argc > 6 ? argv[6] : "";
		for (i = 0; i < NRT && n < 4; i++) {
			const struct rg_ref *r = &RT[i];
			if (r->idx == 0 || !strcmp(r->br, "br0")) continue;
			if (!r->portal && rg_main_access(ACC, r->idx, RT, NRT, "br0")) continue;
			g[n].sdn_idx = r->idx; strcpy(g[n].ifname, r->ifname); strcpy(g[n].brname, r->br); g[n].portal = r->portal;
			if (r->portal && rg_main_access(ACC, r->idx, RT, NRT, "br0")) { g[n].lan_ok = 1; strcpy(g[n].lanif, "br0"); }
			g[n].npeer = rg_peers(ACC, r->idx, RT, NRT, "br0", g[n].peer, RG_PEER_MAX);
			if (argc > 7 && !strcmp(argv[7], "ks") && r->idx == 3) { strcpy(g[n].vpnif, "wgc5"); g[n].killsw = 1; }
			n++;
		}
		zpol_fill(g, n, RT, NRT, "br0");
		break; }
	case 7: /* parsers */
		rg_vpnif(5, out, sizeof(out)); printf("%s ", out); rg_vpnif(6, out, sizeof(out)); printf("%s ", out);
		rg_vpnif(10, out, sizeof(out)); printf("%s ", out); rg_vpnif(0, out, sizeof(out)); printf("[%s] ", out);
		rg_vpnif(11, out, sizeof(out)); printf("[%s]\n", out);
		return 0;
	}
	rg_write(stdout, g, n, wan4, nw4, wan6, "HOOK_RUN\n");
	return 0;
}
'''
tmp = tempfile.mkdtemp()
try:
    c = os.path.join(tmp, "g.c"); exe = os.path.join(tmp, "g")
    msrv = re.search(r"/\* REAPER-GUEST-SRV-BEGIN[^\n]*\*/\n(.*?)\t/\* REAPER-GUEST-SRV-END \*/", gsrc, re.S)
    check("reaper_guest.c carries the REAPER-GUEST-SRV block (the VPN server list, run here as rc runs it)", msrv is not None)
    # reaper 2026-11-19: the zone-policy reader (shared) and the zone-path block of reaper_guest_gen
    mzp = re.search(r"/\* REAPER-ZPOL-PURE-BEGIN.*?\*/(.*?)/\* REAPER-ZPOL-PURE-END \*/", read("shared/reaper_jfile.c"), re.S)
    mzg = re.search(r"/\* REAPER-GUEST-ZPOL-BEGIN.*?\*/(.*?)\t/\* REAPER-GUEST-ZPOL-END \*/", gsrc, re.S)
    check("shared/reaper_jfile.c carries REAPER-ZPOL-PURE and reaper_guest_gen the REAPER-GUEST-ZPOL block", mzp is not None and mzg is not None)
    open(c, "w").write(HARNESS.replace("@@PURE@@", m.group(1)).replace("@@SRV@@", msrv.group(1) if msrv else "")
                       .replace("@@ZPOLPURE@@", mzp.group(1) if mzp else "").replace("@@ZPOLGEN@@", mzg.group(1) if mzg else ""))
    r = subprocess.run([CC, "-Wall", "-Werror", "-Wno-unused-function", "-iquote", os.path.join(SRC, "shared"), "-iquote", os.path.join(SRC, "rc"), "-o", exe, c],
                       capture_output=True, text=True)
    check("the block compiles with -Wall -Werror", r.returncode == 0, r.stderr)
    if r.returncode != 0:
        print("\n%d check(s) failed" % len(fails)); sys.exit(1)
    def gen(s, *a):
        return subprocess.run([exe, str(s)] + list(a), capture_output=True, text=True).stdout
    def rules(txt, fam=None):
        # 2026-11-15: the ten Policy Routing mark exits every plain guest network carries are checked on their own
        # (below); the exact-list checks of the earlier rules read the chain without them
        L = [l for l in txt.splitlines() if l.startswith("R ") and " -m mark --mark " not in l]
        # filter-table rules only; the nat DNS redirect (2026-11-13) is read through nat() below
        if fam == 4: L = [l for l in L if l.startswith("R iptables ") and not l.startswith("R iptables -t nat ")]
        if fam == 6: L = [l for l in L if l.startswith("R ip6tables ")]
        return L
    def nat(txt):
        # 2026-12-11 (REAPER-GUEST-NAT-NOTEAR): the per-call nat lines are the FALLBACK of the one nat load now, each
        # behind `[ "$RGN_OK" = 1 ] ||` - read without that guard they are the old list
        G = '[ "$RGN_OK" = 1 ] || '
        out = []
        for l in txt.splitlines():
            if not l.startswith(G):
                continue
            body = l[len(G):]
            parts = [x.strip() for x in body.strip("{} ").split(";")] if body.startswith("{") else [body]
            out += [x for x in parts if x.startswith("R iptables -t nat ")]
        return out
    def natload(txt):
        # the lines of the one nat load, in order (the `echo '...'` pieces of its line)
        L = [l for l in txt.splitlines() if l.startswith("RGN_OK=0; ")]
        return re.findall(r"echo '([^']*)'", L[0]) + ["COMMIT"] if len(L) == 1 else None
    def guigf(txt):
        # reaper 2026-11-19: REAPER_GUI / REAPER_GUF stay deny-only; the layer's one ACCEPT is REAPER_GUA (chosen devices)
        return [l for l in txt.splitlines() if " REAPER_GUI " in l or " REAPER_GUF " in l]
    def acc_ok(txt):
        return not [l for l in guigf(txt) if " -j ACCEPT" in l] and all(
            " -A REAPER_GUA " in l for l in txt.splitlines() if " -j ACCEPT" in l)

    p = gen(7).split()
    check("vpnc_idx -> interface: 1..5 wgcN, 6..10 tun1N, anything else none", p == ["wgc5", "tun11", "tun15", "[]", "[]"], p)

    # ---- 2026-11-16 (bug review A1, owner-approved): what an Access Intranet pair means ----
    # sdn_access_rl is "<a>b" pairs of network indexes; a pair is two-way forwarding between exactly those two networks
    # and index 0 is the Main Network. Until this fix "named in any pair" was read as "has intranet access", so two
    # guest networks paired with each other both left the layer and a portal named in any pair got the main-LAN route.
    # The networks of these cases (RT): 0 main (br0), 3 guest br54, 12 guest br57, 5 guest br56, 4 portal tun22 on
    # br55, 9 a network riding br0; 8 names no enabled network.
    def pr(rl, idx):
        return gen(40, rl, str(idx)).strip()
    check("two guest networks paired (<12>3): neither has main-network access; each is the other's peer",
          pr("<12>3", 12) == "0:br54," and pr("<12>3", 3) == "0:br57," and pr("<3>12", 3) == "0:br57,",
          (pr("<12>3", 12), pr("<12>3", 3), pr("<3>12", 3)))
    check("a pair with the Main Network, either way round (<0>5, <5>0): main-network access, no peers; others none",
          pr("<0>5", 5) == "1:" and pr("<5>0", 5) == "1:" and pr("<0>5<0>12", 12) == "1:" and pr("<0>5<0>12", 3) == "0:"
          and pr("", 5) == "0:", (pr("<0>5", 5), pr("<5>0", 5), pr("<0>5<0>12", 12), pr("<0>5<0>12", 3)))
    check("a network on the LAN bridge as the other end (<9>5, <5>9) is the main network too",
          pr("<9>5", 5) == "1:" and pr("<5>9", 5) == "1:", (pr("<9>5", 5), pr("<5>9", 5)))
    check("a pair end that names no enabled network (<8>5) is ignored; the rest of the list still counts",
          pr("<8>5", 5) == "0:" and pr("<5>8", 5) == "0:" and pr("<8>5<5>3", 5) == "0:br54," and pr("<8>5<0>5", 5) == "1:",
          (pr("<8>5", 5), pr("<8>5<5>3", 5), pr("<8>5<0>5", 5)))
    check("a portal has no peers and is nobody's peer; without the Main Network in its pair it has no main-network access",
          pr("<4>3", 4) == "0:" and pr("<4>3", 3) == "0:" and pr("<3>4", 4) == "0:" and pr("<0>4", 4) == "1:",
          (pr("<4>3", 4), pr("<4>3", 3), pr("<0>4", 4)))
    check("a network with main-network access is not a peer (it holds non-guest devices)",
          pr("<0>12<12>3", 3) == "0:" and pr("<0>12<12>3", 12) == "1:" and pr("<9>12<3>12", 3) == "0:",
          (pr("<0>12<12>3", 3), pr("<0>12<12>3", 12), pr("<9>12<3>12", 3)))
    check("several pairs: each isolated guest end is a peer once; a doubled pair, a self pair or a broken record adds nothing",
          pr("<12>3<3>5", 3) == "0:br57,br56," and pr("<12>3<3>12<3>3", 3) == "0:br57," and pr("<3>", 3) == "0:"
          and pr("junk<x>y<12>3", 3) == "0:br57," and pr("<12>3", 5) == "0:",
          (pr("<12>3<3>5", 3), pr("<12>3<3>12<3>3", 3), pr("junk<x>y<12>3", 3)))

    t1 = gen(1)		# a plain guest network (br56), the reference for "isolated as any guest network"
    tp = gen(41, "<12>3"); r4 = rules(tp, 4); r6 = rules(tp, 6)
    check("<12>3: both paired networks stay in the layer, with the third guest network and the portal",
          all(("# network %d: %s" % x) in tp for x in ((3, "br54"), (12, "br57"), (5, "br56"), (4, "tun22"))), tp[:400])
    for X, P in (("br54", "br57"), ("br57", "br54")):
        for fam, rr in (("iptables", r4), ("ip6tables", r6)):
            o_ = "R %s -A REAPER_GUF -i %s -o %s -j RETURN" % (fam, X, P)
            i_ = "R %s -A REAPER_GUF -o %s -i %s -j RETURN" % (fam, X, P)
            check("<12>3 %s (%s): out to the paired network before the network's DROP, in from it before the inbound DROP" % (X, fam),
                  rr.count(o_) == 1 and rr.count(i_) == 1
                  and rr.index(o_) < rr.index("R %s -A REAPER_GUF -i %s -j DROP" % (fam, X))
                  < rr.index(i_) < rr.index("R %s -A REAPER_GUF -o %s -j DROP" % (fam, X)), rr)
    check("<12>3: both stay closed to the router - REAPER_GUI exactly as for any guest network, v4 and v6",
          all([l for l in rules(tp, f_) if ("REAPER_GUI -i %s " % X) in l] == [l.replace("br56", X) for l in rules(t1, f_) if "REAPER_GUI" in l]
              for X in ("br54", "br57") for f_ in (4, 6)), [l for l in r4 if "REAPER_GUI -i br54 " in l])
    check("<12>3: both stay closed to the main LAN and to every other network - the pair is the only new way",
          "br0" not in tp and not [l for l in rules(tp) if "br54" in l and ("br56" in l or "br55" in l or "tun22" in l)]
          and [l for l in r4 if l.startswith("R iptables -A REAPER_GUF -i br54 -o")] ==
          ["R iptables -A REAPER_GUF -i br54 -o br54 -j RETURN", "R iptables -A REAPER_GUF -i br54 -o eth0 -j RETURN",
           "R iptables -A REAPER_GUF -i br54 -o br57 -j RETURN"], [l for l in r4 if "br54" in l])
    check("<12>3: without the pair rules the two networks' chains are exactly a plain guest network's (set 1)",
          all([l for l in rules(tp) if X in l and P not in l] == [l.replace("br56", X) for l in rules(t1) if "br56" in l]
              for X, P in (("br54", "br57"), ("br57", "br54"))))
    check("<12>3: a guest network that is not part of the pair is unchanged by it",
          [l for l in rules(tp) if "br56" in l] == [l for l in rules(t1) if "br56" in l])
    check("<12>3: the script names the pair on each network's line",
          "# network 3: br54\n#   paired with br57 (Access Intranet): devices of these networks reach each other; the router and the main network stay closed\n" in tp
          and "# network 12: br57\n#   paired with br54 (Access Intranet)" in tp and tp.count("#   paired with") == 2, tp[:700])
    for rl in ("<0>5", "<5>0", "<9>5"):
        t = gen(41, rl)
        check("%s: the network with main-network access is out of the layer (as before the fix); the others stay isolated" % rl,
              "br56" not in t and "# network 3: br54" in t and "# network 12: br57" in t and "# network 4: tun22" in t
              and "paired with" not in t and "br0" not in t, t[:400])
    t = gen(41, "<8>5")
    check("<8>5 (8 is not there): ignored - network 5 stays isolated with a plain guest network's rules",
          [l for l in rules(t) if "br56" in l] == [l for l in rules(t1) if "br56" in l] and "paired with" not in t)
    t = gen(41, "<4>3")
    check("a portal paired with a guest network, Main Network not ticked: no main-LAN route (the fix), no pair rule either way",
          "br0" not in t and "paired with" not in t
          and not [l for l in rules(t) if "br54" in l and ("tun22" in l or "br55" in l)]
          and [l for l in rules(t) if "tun22" in l or " br55 " in l] == [l for l in rules(gen(8)) if ("tun22" in l or " br55 " in l) and " -o br0 " not in l],
          [l for l in rules(t) if "tun22" in l])
    t = gen(41, "<0>4")
    check("a portal with Main Network ticked (<0>4) keeps its main-LAN route, exactly as before",
          "R iptables -A REAPER_GUF -i tun22 -o br0 -j RETURN" in rules(t, 4)
          and [l for l in rules(t) if "tun22" in l or " br55 " in l] == [l for l in rules(gen(8)) if "tun22" in l or " br55 " in l]
          and "paired with" not in t, [l for l in rules(t) if "tun22" in l])
    t = gen(41, "<0>12<12>3")
    check("paired with a network that has main-network access: that network is out of the layer and is not a peer - the guest stays closed to it",
          "br57" not in t and "paired with" not in t
          and [l for l in rules(t) if "br54" in l] == [l.replace("br56", "br54") for l in rules(t1) if "br56" in l], [l for l in rules(t) if "br54" in l])
    tk = gen(41, "<12>3", "ks"); r4 = rules(tk, 4); r6 = rules(tk, 6)
    check("kill switch on (br54 bound to wgc5): the pair rules stay, both ways and both families; the WAN stays closed",
          "R iptables -A REAPER_GUF -o br54 -i br57 -j RETURN" in r4 and "R ip6tables -A REAPER_GUF -i br54 -o br57 -j RETURN" in r6
          and "R ip6tables -A REAPER_GUF -o br54 -i br57 -j RETURN" in r6
          and [l for l in r4 if l.startswith("R iptables -A REAPER_GUF -i br54 -o")] ==
          ["R iptables -A REAPER_GUF -i br54 -o br54 -j RETURN", "R iptables -A REAPER_GUF -i br54 -o wgc5 -j RETURN",
           "R iptables -A REAPER_GUF -i br54 -o br57 -j RETURN"]
          and "-o br54 -i eth0" not in tk and "-i br54 -o eth0" not in tk
          and "# network 3: br54 - VPN client, kill switch on\n#   paired with br57 (Access Intranet)" in tk
          and "R iptables -A REAPER_GUF -i br57 -o br54 -j RETURN" in r4, [l for l in r4 if "br54" in l])
    t42 = gen(42)
    check("a portal handed a peer list by mistake gets no pair rule and no pair line (rg_iface, rg_write)",
          "br54" not in t42 and rules(t42) == rules(gen(2)))
    for rl in ("<12>3", "<0>5", "<9>5", "<8>5", "<4>3", "<0>4", "<0>12<12>3", "<12>3<3>5<4>5"):
        t = gen(41, rl)
        check("pair list %s: the layer never ACCEPTs (RETURN or DROP only)" % rl, acc_ok(t) and rules(t), t[:200])
    if shutil.which("sh"):
        sc = os.path.join(tmp, "pair.sh"); open(sc, "w").write(tk)
        r = subprocess.run(["sh", "-n", sc], capture_output=True, text=True)
        check("the generated script with pair rules parses (sh -n)", r.returncode == 0, r.stderr)
        bb = shutil.which("busybox")
        if bb:
            r = subprocess.run([bb, "ash", "-n", sc], capture_output=True, text=True)
            check("the generated script with pair rules parses (busybox ash -n)", r.returncode == 0, r.stderr)

    for s in (1, 2, 3, 4, 5):
        t = gen(s)
        check("set %d: the layer never ACCEPTs (deny-only: RETURN or DROP)" % s, acc_ok(t) and rules(t), t[:300])

    t1 = gen(1); r4 = rules(t1, 4); r6 = rules(t1, 6)
    # REAPER-GUEST-DNATPORTS (review 2026-11-30 C-6): a redirect to the router passes only for DNS (53, Gatekeeper's
    # sinkhole 5300) and Gatekeeper's waiting room (80, asked for on 80) - never "anything DNAT'd"
    # review 2026-11-30 C-1 (owner 2026-12-01) REAPER-GUEST-NONODE: no AiMesh node RETURN any more; a node MAC is counted
    # and logged (rate limited) right before the DROP
    # The log rule takes its target from shared/reaper_fwlog.h (rfl_sh_rule): one shell line that picks NFLOG group 43
    # (collector running) or the limited LOG when the script runs - it is not an "R " line, so rules() leaves it out.
    NM = "-m set --match-set reaper_aimesh src"
    NMLIM = NM + " -m limit --limit 1/min --limit-burst 3"
    def nmif(fam, ch, X):
        c = "R %s -A %s -i %s %s" % (fam, ch, X, NMLIM)
        return ('if [ "$(cat /tmp/reaper/fwlog/path 2>/dev/null)" = nflog ]; then %s -m limit --limit 10000/s --limit-burst 10000 '
                '-j NFLOG --nflog-group 43 --nflog-prefix "REAPER-GUEST-NODEMAC:"; else %s -j LOG --log-prefix "REAPER-GUEST-NODEMAC:" '
                '--log-level 5; fi' % (c, c))
    check("guest network, to the router (v4): established flows, redirected DNS / waiting room only, DHCP, DNS to its own gateway only, then the node-MAC count, then DROP",
          # 2026-12-11: established = the answers to what the router opened (REPLY), then ICMP errors of a tracked flow
          r4[:12] == ["R iptables -A REAPER_GUI -i br56 -m conntrack --ctstate RELATED,ESTABLISHED --ctdir REPLY -j RETURN",
                      "R iptables -A REAPER_GUI -i br56 -p icmp -m conntrack --ctstate RELATED -j RETURN",
                      "R iptables -A REAPER_GUI -i br56 -p udp --dport 53 -m conntrack --ctstate DNAT -j RETURN",
                      "R iptables -A REAPER_GUI -i br56 -p tcp --dport 53 -m conntrack --ctstate DNAT -j RETURN",
                      "R iptables -A REAPER_GUI -i br56 -p udp --dport 5300 -m conntrack --ctstate DNAT -j RETURN",
                      "R iptables -A REAPER_GUI -i br56 -p tcp --dport 5300 -m conntrack --ctstate DNAT -j RETURN",
                      "R iptables -A REAPER_GUI -i br56 -p tcp --dport 80 -m conntrack --ctstate DNAT --ctorigdstport 80 -j RETURN",
                      "R iptables -A REAPER_GUI -i br56 -p udp --dport 67 -j RETURN",
                      "R iptables -A REAPER_GUI -i br56 -p udp --dport 53 -m addrtype --dst-type LOCAL --limit-iface-in -j RETURN",
                      "R iptables -A REAPER_GUI -i br56 -p tcp --dport 53 -m addrtype --dst-type LOCAL --limit-iface-in -j RETURN",
                      "R iptables -A REAPER_GUI -i br56 " + NM,
                      "R iptables -A REAPER_GUI -i br56 -j DROP"], r4[:12])
    check("guest network, to the router (v6): the same two first rules, with ipv6-icmp",
          r6[:2] == ["R ip6tables -A REAPER_GUI -i br56 -m conntrack --ctstate RELATED,ESTABLISHED --ctdir REPLY -j RETURN",
                     "R ip6tables -A REAPER_GUI -i br56 -p ipv6-icmp -m conntrack --ctstate RELATED -j RETURN"], r6[:3])
    check("no rule to the router passes a packet only because its connection exists (every set, both families)",
          not [l for s_ in (1, 2, 3, 4, 5, 8, 9, 10, 46) for l in gen(s_).splitlines()
               if " -A REAPER_GUI " in l and "ESTABLISHED" in l and "--ctdir REPLY" not in l])
    check("C-6: no rule of the layer lets 'anything redirected' through any more (both families, every set)",
          not [l for s in (1, 2, 3, 4, 5) for l in rules(gen(s)) if "DNAT" in l and "--dport" not in l])
    check("C-6: IPv6 of a plain guest network - the same redirect ports (Gatekeeper's IPv6 waiting room is a REDIRECT to port 80)",
          "R ip6tables -A REAPER_GUI -i br56 -p tcp --dport 80 -m conntrack --ctstate DNAT --ctorigdstport 80 -j RETURN" in r6
          and "R ip6tables -A REAPER_GUI -i br56 -p udp --dport 5300 -m conntrack --ctstate DNAT -j RETURN" in r6, r6)
    gk = read("rc/gatekeeper.c")
    check("C-6: the guest layer's sinkhole port is Gatekeeper's own (GK_SINK_PORT)",
          re.search(r'#define GK_SINK_PORT "(\d+)"', gk) and re.search(r'#define RG_GK_SINK_PORT "(\d+)"', gsrc)
          and re.search(r'#define GK_SINK_PORT "(\d+)"', gk).group(1) == re.search(r'#define RG_GK_SINK_PORT "(\d+)"', gsrc).group(1))
    check("guest network, through the router (v4): its own bridge, the WAN - nothing else out (no AiMesh exemption, C-1); established and port forwards in",
          r4[12:] == ["R iptables -A REAPER_GUF -i br56 -o br56 -j RETURN",
                     "R iptables -A REAPER_GUF -i br56 -p udp --dport 53 -m conntrack --ctstate DNAT -j RETURN",
                     "R iptables -A REAPER_GUF -i br56 -p tcp --dport 53 -m conntrack --ctstate DNAT -j RETURN",
                     "R iptables -A REAPER_GUF -i br56 -o eth0 -j RETURN",
                     "R iptables -A REAPER_GUF -i br56 " + NM,
                     "R iptables -A REAPER_GUF -i br56 -j DROP",
                     "R iptables -A REAPER_GUF -o br56 -m conntrack --ctstate RELATED,ESTABLISHED -j RETURN",
                     "R iptables -A REAPER_GUF -o br56 -i eth0 -j RETURN",
                     "R iptables -A REAPER_GUF -o br56 -j DROP"], r4[12:])
    check("guest network, IPv6: neighbour discovery / MLD and DHCPv6 kept, DNS only to its own addresses, out by the IPv6 WAN only",
          all(("--icmpv6-type %d -j RETURN" % k) in "\n".join(r6) for k in (133, 134, 135, 136, 130, 131, 132, 143))
          and "R ip6tables -A REAPER_GUI -i br56 -p udp --dport 547 -j RETURN" in r6
          and "R ip6tables -A REAPER_GUI -i br56 -p udp --dport 53 -m addrtype --dst-type LOCAL --limit-iface-in -j RETURN" in r6
          and "R ip6tables -A REAPER_GUF -i br56 -o eth0 -j RETURN" in r6 and r6[-1] == "R ip6tables -A REAPER_GUF -o br56 -j DROP", r6)
    check("the flows of the guest subnet are flushed after the rules, and the front chains re-pinned",
          "conntrack -D -s 192.168.53.0/24 >/dev/null 2>&1; conntrack -D -d 192.168.53.0/24 >/dev/null 2>&1" in t1
          and t1.index("HOOK_RUN") < t1.index("conntrack -D") and "fc flush" in t1)

    # ---- review 2026-11-30 C-1 (owner 2026-12-01) REAPER-GUEST-NONODE ----
    # The AiMesh node set is MACs only, and a guest can copy a node's MAC. The RETURN that stood first in REAPER_GUI (and
    # after the own-bridge RETURN in REAPER_GUF) let such a guest reach the router's services and leave past the network's
    # WAN-only / kill-switch limits. Now a node MAC meets the guest rules like any guest; a counter (no target) and a
    # rate-limited log rule (through shared/reaper_fwlog.h, as every rc log rule - test_fwlog_nflog.py) sit right before
    # every per-interface DROP, both chains, both families - the field reading for the node-impersonation check (BACKLOG).
    # The main network keeps the shared exemption (test_aimesh_exempt.py).
    def nonode_problems(txt):
        bad = []
        L = guigf(txt)
        for i, l in enumerate(L):
            if "reaper_aimesh" in l and " -j RETURN" in l:
                bad.append("node RETURN: " + l)
            if "reaper_aimesh" in l and not (l.endswith(" " + NM) or l.startswith('if [ "$(cat /tmp/reaper/fwlog/path')):
                bad.append("odd node rule: " + l)
            m_ = re.match(r"R (ip6?tables) -A (REAPER_GU[IF]) -i (\S+) -j DROP$", l)
            if m_:
                fam, ch, X = m_.groups()
                if L[max(i - 2, 0):i] != ["R %s -A %s -i %s %s" % (fam, ch, X, NM), nmif(fam, ch, X)]:
                    bad.append("no count + log right before " + l)
        nd = len([l for l in L if re.search(r"-A REAPER_GU[IF] -i \S+ -j DROP$", l)])
        nn = len([l for l in L if "reaper_aimesh" in l])
        if nn != 2 * nd:
            bad.append("node rules %d, per-interface DROPs %d" % (nn, nd))
        return bad
    for s in (1, 2, 3, 4, 5, 8, 9, 10):
        t = gen(s); p_ = nonode_problems(t)
        check("C-1 set %d: no node RETURN on any guest interface; a count + rate-limited LOG right before every per-interface DROP (both chains, both families)" % s,
              not p_ and guigf(t), p_[:4])
    tp_ = gen(41, "<12>3"); p_ = nonode_problems(tp_)
    check("C-1 with a guest pair: the same", not p_ and guigf(tp_), p_[:4])
    t1c = gen(1)
    mut = t1c.replace("R iptables -A REAPER_GUI -i br56 -m conntrack",
                      "R iptables -A REAPER_GUI -i br56 -m set --match-set reaper_aimesh src -j RETURN\nR iptables -A REAPER_GUI -i br56 -m conntrack", 1)
    check("C-1 mutation: the check fails when the node RETURN is put back", mut != t1c and nonode_problems(mut))
    mut = t1c.replace(nmif("ip6tables", "REAPER_GUF", "br56") + "\n", "", 1)
    check("C-1 mutation: ...and when one log rule goes missing", mut != t1c and nonode_problems(mut))
    # what each node rule hands R once the shell has run it (quotes gone): every argument inside the batch queue's set
    import shlex
    cmds = []
    for l in guigf(t1c):
        if "reaper_aimesh" not in l: continue
        if l.startswith("R "): cmds.append(shlex.split(l)[1:])
        else: cmds += [shlex.split(p_.strip().rstrip(";"))[1:] for p_ in re.findall(r"(?:then|else) (R [^;]+)", l)]
    check("C-1: every argument of the new rules, both log forms, is inside the batch queue's character set (no space, no quote: they load in the one commit)",
          len(cmds) == 3 * len([l for l in guigf(t1c) if "reaper_aimesh" in l]) // 2
          and all(re.fullmatch(r"[A-Za-z0-9_./:,+=@!-]+", a) for c_ in cmds for a in c_), cmds[:3])
    check("C-1: our 1/min bucket is in both forms; the prefix fits the kernel's 29 characters (LOG) and the NFLOG one",
          all(" --limit 1/min --limit-burst 3 " in " ".join(c_) + " " for c_ in cmds if "NFLOG" in c_ or "LOG" in c_)
          and len("REAPER-GUEST-NODEMAC:") <= 29)
    if shutil.which("sh"):
        ln = nmif("iptables", "REAPER_GUI", "br56")
        pf = os.path.join(tmp, "rfl_path")
        for mode, want, notw in (("nflog\n", "-j NFLOG --nflog-group 43 --nflog-prefix REAPER-GUEST-NODEMAC:", "-j LOG"),
                                 (None, "-j LOG --log-prefix REAPER-GUEST-NODEMAC: --log-level 5", "NFLOG")):
            if mode: open(pf, "w").write(mode)
            elif os.path.exists(pf): os.remove(pf)
            sc_ = 'R() { echo "$@"; }\n' + ln.replace("/tmp/reaper/fwlog/path", pf) + "\n"
            r = subprocess.run(["sh", "-c", sc_], capture_output=True, text=True)
            check("C-1: run by sh, the log line picks %s when the collector path says %s" % ("NFLOG" if mode else "the limited LOG", "nflog" if mode else "nothing"),
                  r.returncode == 0 and want in r.stdout and notw not in r.stdout.replace(want, "") and '"' not in r.stdout, r.stdout + r.stderr)
    check("C-1: the node set is created before any rule loads (a set match on a missing set fails the whole commit)",
          "ipset create reaper_aimesh hash:mac -exist" in t1c
          and t1c.index("ipset create reaper_aimesh hash:mac -exist") < t1c.index("R iptables -A REAPER_GUI"))
    check("C-1: the source has no node RETURN left and each chain calls rg_nodemac once",
          'REAPER_AIMESH_SET " src -j RETURN' not in gsrc and gsrc.count("REAPER-GUEST-NONODE-GUI") == 1
          and gsrc.count("REAPER-GUEST-NONODE-GUF") == 1 and gsrc.count('rg_nodemac(f, T, "REAPER_GUI", X);') == 1
          and gsrc.count('rg_nodemac(f, T, "REAPER_GUF", X);') == 1)

    t2 = gen(2); r4 = rules(t2, 4); r6 = rules(t2, 6)
    check("portal: its sign-in ports (3990, 3991, 8083) on its own gateway, then DROP - on tun22",
          "R iptables -A REAPER_GUI -i tun22 -p tcp -m multiport --dports 3990,3991,8083 -m addrtype --dst-type LOCAL --limit-iface-in -j RETURN" in r4
          and r4.index("R iptables -A REAPER_GUI -i tun22 -j DROP") > r4.index("R iptables -A REAPER_GUI -i tun22 -p tcp -m multiport --dports 3990,3991,8083 -m addrtype --dst-type LOCAL --limit-iface-in -j RETURN"))
    check("C-6: a portal's tun keeps the redirected-DNS ports but gets no waiting-room port (Gatekeeper exempts portals)",
          "R iptables -A REAPER_GUI -i tun22 -p udp --dport 53 -m conntrack --ctstate DNAT -j RETURN" in r4
          and not [l for l in r4 if "tun22" in l and "--ctorigdstport" in l], [l for l in r4 if "tun22" in l])
    check("portal: a signed-in guest goes out by the WAN only - not to the main LAN or other networks (the stock tun22 ACCEPT hole)",
          "R iptables -A REAPER_GUF -i tun22 -o eth0 -j RETURN" in r4 and "R iptables -A REAPER_GUF -i tun22 -j DROP" in r4
          and not [l for l in r4 if "-i tun22 -o br" in l])
    br55 = [l for l in r4 if " br55 " in l]
    check("portal bridge (v4): no DHCP / DNS / portal ports for the kernel (chilli reads it raw), nothing forwarded",
          br55 == ["R iptables -A REAPER_GUI -i br55 -m conntrack --ctstate RELATED,ESTABLISHED --ctdir REPLY -j RETURN",	# 2026-12-11
                   "R iptables -A REAPER_GUI -i br55 -p icmp -m conntrack --ctstate RELATED -j RETURN",
                   "R iptables -A REAPER_GUI -i br55 " + NM,
                   "R iptables -A REAPER_GUI -i br55 -j DROP",
                   "R iptables -A REAPER_GUF -i br55 " + NM,
                   "R iptables -A REAPER_GUF -i br55 -j DROP",
                   "R iptables -A REAPER_GUF -o br55 -j DROP"], br55)
    check("portal IPv6 gets nothing (chilli is IPv4-only): neighbour discovery to the router, no DHCPv6, no DNS, no forwarding",
          not [l for l in r6 if "--dport" in l or "-j RETURN" in l and "REAPER_GUF" in l]
          and "R ip6tables -A REAPER_GUF -i br55 -j DROP" in r6 and "R ip6tables -A REAPER_GUF -i tun22 -j DROP" in r6
          and "R ip6tables -A REAPER_GUI -i br55 -p ipv6-icmp --icmpv6-type 135 -j RETURN" in r6, r6)

    t3 = gen(3)
    check("account portal: chilli-cp's ports (3998, 3991, 8083) on tun23",
          "R iptables -A REAPER_GUI -i tun23 -p tcp -m multiport --dports 3998,3991,8083 -m addrtype --dst-type LOCAL --limit-iface-in -j RETURN" in rules(t3, 4))

    t4 = gen(4); r4 = rules(t4, 4); r6 = rules(t4, 6)
    check("VPN-bound, kill switch off: out by the VPN client OR either WAN (fallback) - nothing else",
          [l for l in r4 if l.startswith("R iptables -A REAPER_GUF -i br58 -o")] ==
          ["R iptables -A REAPER_GUF -i br58 -o br58 -j RETURN", "R iptables -A REAPER_GUF -i br58 -o wgc5 -j RETURN",
           "R iptables -A REAPER_GUF -i br58 -o eth0 -j RETURN", "R iptables -A REAPER_GUF -i br58 -o ppp0 -j RETURN"], r4)
    check("VPN-bound: no NEW connection in from the VPN client (the WGCF hole) - only established and WAN port forwards",
          "R iptables -A REAPER_GUF -o br58 -i wgc5 -j RETURN" not in r4 and "R iptables -A REAPER_GUF -o br58 -i eth0 -j RETURN" in r4)
    check("no IPv6 WAN: IPv6 out by the VPN client only", [l for l in r6 if " -o " in l and l.startswith("R ip6tables -A REAPER_GUF -i br58")] ==
          ["R ip6tables -A REAPER_GUF -i br58 -o br58 -j RETURN", "R ip6tables -A REAPER_GUF -i br58 -o wgc5 -j RETURN"], r6)

    t5 = gen(5); r4 = rules(t5, 4)
    check("kill switch on (a portal bound to OpenVPN client 2): out by the VPN client ONLY - the WAN fallback is closed, for the portal too",
          [l for l in r4 if "REAPER_GUF -i tun22" in l] ==
          ["R iptables -A REAPER_GUF -i tun22 -o tun22 -j RETURN",
           "R iptables -A REAPER_GUF -i tun22 -p tcp --dport 853 -j DROP",
           "R iptables -A REAPER_GUF -i tun22 -p udp --dport 853 -j DROP",
           "R iptables -A REAPER_GUF -i tun22 -o tun12 -j RETURN",
           "R iptables -A REAPER_GUF -i tun22 " + NM, "R iptables -A REAPER_GUF -i tun22 -j DROP"]
          and not [l for l in r4 if "-o tun22 -i eth0" in l], r4)

    # 2026-11-13 (owner): a portal guest's DNS is the guest resolver's; Access Intranet on a portal = the main LAN only
    t2 = gen(2); r4 = rules(t2, 4)
    # 2026-12-11 (REAPER-GUEST-NAT-NOTEAR): the redirect is ONE nat load (chain declared, old jumps deleted, the jump at
    # the head, the rules) and the old per-call lines are its fallback - both must carry the same redirects
    check("portal: every port-53 query is redirected to the guest resolver on the tunnel it arrived on (UDP and TCP)",
          nat(t2) == ["R iptables -t nat -I PREROUTING 1 -j REAPER_GUN",
                      "R iptables -t nat -A REAPER_GUN -i tun22 -p udp --dport 53 -j REDIRECT --to-ports 53",
                      "R iptables -t nat -A REAPER_GUN -i tun22 -p tcp --dport 53 -j REDIRECT --to-ports 53"]
          and natload(t2) == ["*nat", ":REAPER_GUN - [0:0]", "-D PREROUTING -j REAPER_GUN", "-I PREROUTING 1 -j REAPER_GUN",
                              "-A REAPER_GUN -i tun22 -p udp --dport 53 -j REDIRECT --to-ports 53",
                              "-A REAPER_GUN -i tun22 -p tcp --dport 53 -j REDIRECT --to-ports 53", "COMMIT"],
          (nat(t2), natload(t2)))
    check("...through a chain hooked first in nat PREROUTING, re-hooked (not doubled) on every apply",
          "grep -c -x -F -e '-A PREROUTING -j REAPER_GUN'" in t2
          and "while [ \"${_gn:-0}\" -gt 0 ]; do echo '-D PREROUTING -j REAPER_GUN'" in t2
          and "| iptables-restore --noflush 2>/dev/null && RGN_OK=1" in t2
          and "iptables -t nat -N REAPER_GUN 2>/dev/null; iptables -t nat -F REAPER_GUN" in t2
          and t2.index("iptables -t nat -D PREROUTING -j REAPER_GUN") < t2.index("R iptables -t nat -I PREROUTING 1 -j REAPER_GUN")
          and t2.index("R iptables -t nat -I PREROUTING 1 -j REAPER_GUN") < t2.index("|| R iptables -t nat -A REAPER_GUN -i tun22"), t2[:900])
    check("portal: DNS over TLS / QUIC (853) is dropped before anything is let out",
          r4.index("R iptables -A REAPER_GUF -i tun22 -p tcp --dport 853 -j DROP") < r4.index("R iptables -A REAPER_GUF -i tun22 -o eth0 -j RETURN")
          and "R iptables -A REAPER_GUF -i tun22 -p udp --dport 853 -j DROP" in r4)
    check("plain guest networks: no redirect, no 853 drop (DNS Director's own DNSFILTER covers bridges)",
          "REAPER_GUN -i" not in t1 and "--dport 853" not in t1 and nat(t1) == ["R iptables -t nat -I PREROUTING 1 -j REAPER_GUN"]
          and natload(t1) == ["*nat", ":REAPER_GUN - [0:0]", "-D PREROUTING -j REAPER_GUN", "-I PREROUTING 1 -j REAPER_GUN", "COMMIT"])
    t8 = gen(8); r4 = rules(t8, 4); r6 = rules(t8, 6)
    check("portal + Access Intranet: out to the main LAN (br0) as well as the WAN, after the 853 drop",
          [l for l in r4 if l.startswith("R iptables -A REAPER_GUF -i tun22 -o")] ==
          ["R iptables -A REAPER_GUF -i tun22 -o tun22 -j RETURN", "R iptables -A REAPER_GUF -i tun22 -o eth0 -j RETURN",
           "R iptables -A REAPER_GUF -i tun22 -o br0 -j RETURN"], r4)
    check("...still nothing to the router beyond DHCP / DNS / the portal's ports (REAPER_GUI unchanged)",
          [l for l in r4 if "REAPER_GUI -i tun22" in l] == [l for l in rules(t2, 4) if "REAPER_GUI -i tun22" in l])
    check("...nothing opens from the main LAN into the portal (only replies and WAN port forwards)",
          "R iptables -A REAPER_GUF -o tun22 -i br0 -j RETURN" not in r4
          and "R iptables -A REAPER_GUF -o tun22 -m conntrack --ctstate RELATED,ESTABLISHED -j RETURN" in r4)
    check("...no other guest network, no IPv6 path, and the portal's bridge stays closed",
          not [l for l in r4 if "-i tun22 -o br5" in l] and not [l for l in r6 if "-j RETURN" in l and "REAPER_GUF" in l]
          and [l for l in r4 if " br55 " in l] == [l for l in rules(t2, 4) if " br55 " in l])
    t9 = gen(9)
    check("Access Intranet route is for portals only (a plain guest network flagged lan_ok gets no br0 path here)",
          "-i br56 -o br0" not in t9)

    # ---- 2026-11-14 (field report, GT-BE98 v3.7.7): WireGuard server clients lost a Guest Network Pro VLAN ----
    # Until v3.7.7 a client of the router's own VPN server reached such a network through the stock WGSF / OVPNSF
    # chains; REAPER_GUF dropped it first (new connections in from the WAN only, replies out to the WAN only).
    t10 = gen(10); r4 = rules(t10, 4); r6 = rules(t10, 6)
    check("VPN servers (v4): their clients' new connections go on to the stock rules; the network may only ANSWER them",
          [l for l in r4 if "REAPER_GUF" in l] ==
          ["R iptables -A REAPER_GUF -i br56 -o br56 -j RETURN",
           "R iptables -A REAPER_GUF -i br56 -p udp --dport 53 -m conntrack --ctstate DNAT -j RETURN",
           "R iptables -A REAPER_GUF -i br56 -p tcp --dport 53 -m conntrack --ctstate DNAT -j RETURN",
           "R iptables -A REAPER_GUF -i br56 -o eth0 -j RETURN",
           "R iptables -A REAPER_GUF -i br56 -o wgs1 -m conntrack --ctstate RELATED,ESTABLISHED -j RETURN",
           "R iptables -A REAPER_GUF -i br56 -o tun21 -m conntrack --ctstate RELATED,ESTABLISHED -j RETURN",
           "R iptables -A REAPER_GUF -i br56 " + NM,
           "R iptables -A REAPER_GUF -i br56 -j DROP",
           "R iptables -A REAPER_GUF -o br56 -m conntrack --ctstate RELATED,ESTABLISHED -j RETURN",
           "R iptables -A REAPER_GUF -o br56 -i eth0 -j RETURN",
           "R iptables -A REAPER_GUF -o br56 -i wgs1 -j RETURN",
           "R iptables -A REAPER_GUF -o br56 -i tun21 -j RETURN",
           "R iptables -A REAPER_GUF -o br56 -j DROP"], r4)
    check("...a guest still cannot OPEN a connection to a VPN client (no stateless way out to a server interface)",
          not [l for l in rules(t10) if "-i br56 -o wgs1 -j RETURN" in l or "-i br56 -o tun21 -j RETURN" in l])
    check("...the same pair for IPv6",
          "R ip6tables -A REAPER_GUF -o br56 -i wgs1 -j RETURN" in r6
          and "R ip6tables -A REAPER_GUF -i br56 -o wgs1 -m conntrack --ctstate RELATED,ESTABLISHED -j RETURN" in r6
          and r6.index("R ip6tables -A REAPER_GUF -o br56 -i wgs1 -j RETURN") < r6.index("R ip6tables -A REAPER_GUF -o br56 -j DROP"))
    check("...nothing new toward the router itself (REAPER_GUI as for any guest network), still deny-only",
          [l for l in r4 if "REAPER_GUI" in l] == [l for l in rules(t1, 4) if "REAPER_GUI" in l] and acc_ok(t10))
    check("...and the script says so on the network's line",
          "# network 5: br56\n#   clients of the router's own VPN servers may open connections into it; it may only answer\n" in t10
          and "own VPN servers" not in t1)
    check("without a server list the rules are exactly the v3.7.7 ones (set 1 unchanged by this)",
          [l for l in rules(t10) if "wgs1" not in l and "tun21" not in l] == rules(t1))
    p20 = gen(20).strip()
    check("the list rc builds: a plain network gets wgs1, wgs2, tun21 - never tun22 while a portal uses that name; the portal gets none; with no portal, tun22 too",
          p20 == "br56:wgs1,wgs2,tun21, tun22: br58:wgs1,wgs2,tun21, | br56:wgs1,wgs2,tun21,tun22,", p20)
    # ---- 2026-11-14 (field reports, v3.7.7; owner "Yes"): DNS Director's redirect to a main-network resolver ----
    # The stock FORWARD rule accepts every connection the router redirected (DNAT), and before v3.7.7 that is how a
    # guest network's DNS Director rule to a Pi-hole / AdGuard Home on the main LAN worked; this chain ran first and
    # dropped it. The redirected DNS goes on to the stock rules again - port 53 only.
    for s_, X_ in ((1, "br56"), (4, "br58")):
        r4 = rules(gen(s_), 4); r6 = rules(gen(s_), 6)
        dd = ["R iptables -A REAPER_GUF -i %s -p udp --dport 53 -m conntrack --ctstate DNAT -j RETURN" % X_,
              "R iptables -A REAPER_GUF -i %s -p tcp --dport 53 -m conntrack --ctstate DNAT -j RETURN" % X_]
        check("DNS Director (set %d): a DNS query the router redirected goes on to the stock rules, v4 and v6, before the DROP" % s_,
              all(x in r4 for x in dd) and all(x.replace("R iptables", "R ip6tables") in r6 for x in dd)
              and max(r4.index(x) for x in dd) < r4.index("R iptables -A REAPER_GUF -i %s -j DROP" % X_), r4)
    t1x = gen(1)
    check("...port 53 only, and only a redirected (DNAT) connection: nothing else of the guest's reaches the main network",
          [l for l in rules(t1x) if "ctstate DNAT" in l and "REAPER_GUF" in l and "--dport 53 " not in l] == []
          and "-i br56 -o br0" not in t1x and acc_ok(t1x))
    check("...not on a portal (its DNS is held to its own resolver before DNS Director runs)",
          not [l for l in rules(gen(2)) + rules(gen(3)) + rules(gen(8)) if "REAPER_GUF" in l and "ctstate DNAT" in l])
    check("...not while the kill switch is on (the network's DNS stays in the tunnel)",
          not [l for l in rules(gen(12)) if "REAPER_GUF" in l and "ctstate DNAT" in l])
    t11 = gen(11)
    check("a portal: nothing opens into it from a VPN server either (a list handed to it is ignored)",
          "wgs1" not in t11 and rules(t11) == rules(gen(2)), [l for l in rules(t11) if l not in rules(gen(2))])
    t12 = gen(12)
    check("kill switch on: only the bound VPN client, in and out - no VPN server path", "wgs1" not in t12 and "-o wgc5 -j RETURN" in t12)
    t13 = gen(13); r4 = rules(t13, 4)
    check("VPN-bound network, kill switch off: the server path is there, beside the WAN and the bound client",
          "R iptables -A REAPER_GUF -o br58 -i wgs1 -j RETURN" in r4
          and "R iptables -A REAPER_GUF -i br58 -o wgs1 -m conntrack --ctstate RELATED,ESTABLISHED -j RETURN" in r4
          and "R iptables -A REAPER_GUF -o br58 -i wgc5 -j RETURN" not in r4)

    # ---- 2026-11-15 (field report, v3.7.9 beta): two guest VLANs routed to OpenVPN client 1 (tun11) and WireGuard
    # client 2 (wgc2) by VPN Director lost the Internet - REAPER_GUF knew only the Network page's VPN binding, let them
    # out by the WAN only, and dropped everything the router routed into the tunnel.
    VD = "<1>Guest54>192.168.54.0/24>>OVPN1<1>Guest52>192.168.53.0/24>>WGC2"
    tr = gen(30, VD, "2,0,0,0,0"); r4 = rules(tr, 4); r6 = rules(tr, 6)
    check("the report: br54 (VPN Director -> OVPN1) goes out by tun11, br55 (-> WGC2) by wgc2, each with its rule's source",
          "R iptables -A REAPER_GUF -i br54 -s 192.168.54.0/24 -o tun11 -j RETURN" in r4
          and "R iptables -A REAPER_GUF -i br55 -s 192.168.53.0/24 -o wgc2 -j RETURN" in r4, r4)
    check("...each network only by its own client (br54 never by wgc2 through a rule, br55 never by tun11)",
          not [l for l in r4 if l.startswith("R iptables -A REAPER_GUF -i br54") and "wgc2" in l]
          and not [l for l in r4 if l.startswith("R iptables -A REAPER_GUF -i br55") and "tun11" in l], r4)
    gu = [l for l in r4 if l.startswith("R iptables -A REAPER_GUF -i br54 ")]
    check("...after the WAN exit and before the network's DROP; the WAN fallback stays (no kill switch)",
          gu.index("R iptables -A REAPER_GUF -i br54 -o eth0 -j RETURN")
          < gu.index("R iptables -A REAPER_GUF -i br54 -s 192.168.54.0/24 -o tun11 -j RETURN")
          < gu.index("R iptables -A REAPER_GUF -i br54 -j DROP"), gu)
    check("...IPv4 only (VPN Director writes IPv4 ip rules): the IPv6 chain has no rule exit",
          not [l for l in r6 if " -s 192.168." in l or ("-o tun11 -j RETURN" in l) or ("-o wgc2 -j RETURN" in l)], r6)
    check("...still deny-only, nothing toward a bridge or the router: every new exit leaves by a VPN client interface",
          acc_ok(tr) and [l for l in r4 if "REAPER_GUI" in l and "br54" in l] == [l.replace("br56", "br54") for l in rules(t1, 4) if "REAPER_GUI" in l]
          and all(re.search(r" -o (tun1[1-5]|wgc[1-5]) ", l) for l in rules(tr) if (" -s " in l or " -d " in l) and "REAPER_GUF" in l))
    check("...the script names the route on the network's line",
          "#   VPN Director / redirect-all routes it to tun11 (from 192.168.54.0/24 to any)\n" in tr)
    check("the same list as before the fix routes nothing else: without a VPN Director list the chain is the v3.7.9 one",
          rules(gen(30, "", "0,0,0,0,0")) == [l for l in rules(tr) if " -s 192.168." not in l], rules(gen(30, "", "0,0,0,0,0")))

    def ex(lst, rgw="2,2,2,2,2", s=30):
        return gen(s, lst, rgw, "print").strip()
    check("an OpenVPN rule counts only while that client is in VPN Director mode (rgw 2/3; none 0 / all 1 write no Director rule)",
          ex(VD, "0,0,0,0,0") == "br54: br55:wgc2|192.168.53.0/24|," and ex(VD, "3,0,0,0,0").startswith("br54:tun11|192.168.54.0/24|,"),
          (ex(VD, "0,0,0,0,0"), ex(VD, "3,0,0,0,0")))
    check("OpenVPN 'redirect all' (rgw 1): every guest network out by that client, whole; 'none' (0) adds nothing",
          ex("", "0,0,1,0,0") == "br54:tun13||, br55:tun13||," and ex("", "0,0,0,0,0") == "br54: br55:",
          (ex("", "0,0,1,0,0"), ex("", "0,0,0,0,0")))
    check("a disabled rule, a WAN rule, an unknown target and a source on another network route nothing here",
          ex("<0>off>192.168.54.0/24>>OVPN1<1>w>192.168.54.0/24>>WAN<1>x>192.168.54.0/24>>OVPN6<1>y>>>WGC0<1>z>192.168.50.0/24>>WGC1") == "br54: br55:",
          ex("<0>off>192.168.54.0/24>>OVPN1<1>w>192.168.54.0/24>>WAN<1>x>192.168.54.0/24>>OVPN6<1>y>>>WGC0<1>z>192.168.50.0/24>>WGC1"))
    check("source any (\"\" or 0.0.0.0): every network, with the rule's destination; any/any = the whole client",
          ex("<1>a>>10.0.0.0/8>WGC1<1>b>0.0.0.0>0.0.0.0>OVPN2") == "br54:wgc1||10.0.0.0/8,tun12||, br55:wgc1||10.0.0.0/8,tun12||,",
          ex("<1>a>>10.0.0.0/8>WGC1<1>b>0.0.0.0>0.0.0.0>OVPN2"))
    check("a source that covers or sits inside the network counts with that source (a /16 over both, one device in br54)",
          ex("<1>a>192.168.0.0/16>>WGC3<1>b>192.168.54.10>>OVPN4") == "br54:wgc3|192.168.0.0/16|,tun14|192.168.54.10|, br55:wgc3|192.168.0.0/16|,",
          ex("<1>a>192.168.0.0/16>>WGC3<1>b>192.168.54.10>>OVPN4"))
    check("malformed: a bad source / destination, 4 or 6 fields - the rule is skipped (Merlin's ip rule fails on it too)",
          ex("<1>a>1.2.3.4.5>>WGC1<1>b>>abc>WGC1<1>c>192.168.54.0/24>WGC1<1>d>192.168.54.0/24>>WGC1>x<1>e>192.168.54.0/33>>WGC1") == "br54: br55:",
          ex("<1>a>1.2.3.4.5>>WGC1<1>b>>abc>WGC1<1>c>192.168.54.0/24>WGC1<1>d>192.168.54.0/24>>WGC1>x<1>e>192.168.54.0/33>>WGC1"))
    check("duplicates collapse, and a whole-client exit covers that client's later rules",
          ex("<1>a>192.168.54.0/24>>WGC1<1>a2>192.168.54.0/24>>WGC1<1>b>>>WGC1<1>c>192.168.54.5>>WGC1") == "br54:wgc1|192.168.54.0/24|,wgc1||, br55:wgc1||,",
          ex("<1>a>192.168.54.0/24>>WGC1<1>a2>192.168.54.0/24>>WGC1<1>b>>>WGC1<1>c>192.168.54.5>>WGC1"))
    many = "".join("<1>d%d>192.168.54.%d>>WGC%d" % (i, i, 1 + i % 5) for i in range(1, 60))
    pm = ex(many).split()[0][len("br54:"):].rstrip(",").split(",")
    check("budget: 59 device rules give at most %d exits, the overflow becomes whole-client exits (never dropped)" % 24,
          len(pm) <= 24 and sorted(set(p.split("|")[0] for p in pm if p.endswith("||"))) == ["wgc1", "wgc2", "wgc3", "wgc4", "wgc5"]
          and len([p for p in pm if not p.endswith("||")]) == 14, pm)
    check("no IPv4 subnet known: only a rule for every source names the network",
          ex("<1>a>192.168.54.0/24>>WGC1<1>b>>>WGC2", s=35) == "br54:wgc2||,", ex("<1>a>192.168.54.0/24>>WGC1<1>b>>>WGC2", s=35))
    p34 = gen(34).split()
    check("rg_cidr4: address or CIDR only, every part in range",
          p34 == ["1:c0a83600/24", "1", "1", "0", "0", "0", "0", "0", "0", "0", "0", "0", "1"], p34)

    tk = gen(31, VD + "<1>all>>>WGC4", "2,1,0,0,0"); r4 = rules(tk, 4)
    check("kill switch on (br54 bound to wgc5): the bound client ONLY - no VPN Director, redirect-all or mark exit",
          [l for l in r4 if l.startswith("R iptables -A REAPER_GUF -i br54 -o") or l.startswith("R iptables -A REAPER_GUF -i br54 -s")] ==
          ["R iptables -A REAPER_GUF -i br54 -o br54 -j RETURN", "R iptables -A REAPER_GUF -i br54 -o wgc5 -j RETURN"]
          and "-i br54 -o tun1" not in tk and "-i br54 -o wgc4" not in tk and not [l for l in tk.splitlines() if "-i br54" in l and "--mark" in l], r4)
    check("kill switch off (br55 bound to tun12): bound client, WAN fallback, and the Director / redirect-all exits for the fallback",
          "R iptables -A REAPER_GUF -i br55 -o tun12 -j RETURN" in r4 and "R iptables -A REAPER_GUF -i br55 -o eth0 -j RETURN" in r4
          and "R iptables -A REAPER_GUF -i br55 -s 192.168.53.0/24 -o wgc2 -j RETURN" in r4
          and "R iptables -A REAPER_GUF -i br55 -o tun12 -j RETURN" in r4 and "R iptables -A REAPER_GUF -i br55 -o wgc4 -j RETURN" in r4, r4)
    tp = gen(32, VD + "<1>all>>>WGC4", "2,1,0,0,0")
    check("a portal is unchanged: no VPN Director, redirect-all or mark exit (its rules as before)",
          rules(tp) == rules(gen(32, "", "0,0,0,0,0")) and "--mark" not in tp and "VPN Director" not in tp, rules(tp))

    # Policy Routing (rc/reaper_pbr.c): marks the flow in mangle PREROUTING with bits 16-19 = its target's code
    mk = [l for l in tr.splitlines() if " -m mark --mark " in l]
    want = []
    for fam in ("iptables", "ip6tables"):
        for X in ("br54", "br55"):
            want += ["R %s -A REAPER_GUF -i %s -o %s -m mark --mark 0x%x0000/0xf0000 -j RETURN" % (fam, X, ("tun1%d" % c) if c <= 5 else ("wgc%d" % (c - 5)), c) for c in range(1, 11)]
    check("Policy Routing: a packet carrying a client's code (1-5 OVPN1-5, 6-10 WGC1-5) may leave by that client only, v4 and v6",
          sorted(mk) == sorted(want), mk)
    full = [l for l in tr.splitlines() if l.startswith("R iptables -A REAPER_GUF -i br54")]
    check("...before the network's DROP, for every plain guest network (set 1 too)",
          max(full.index(l) for l in full if "--mark" in l) < full.index("R iptables -A REAPER_GUF -i br54 -j DROP")
          and len([l for l in gen(1).splitlines() if "-i br56 -o" in l and "--mark" in l]) == 20)
    pbr = read("rc/reaper_pbr.c")
    check("...the mask and codes are reaper_pbr.c's own (PPBR_MASK bits 16-19; OVPNn = n, WGCn = 5 + n)",
          '#define PPBR_MASK       "0x000F0000"' in pbr and "*code = t[4] - '0';" in pbr and "*code = 5 + (t[3] - '0');" in pbr
          and '#define RG_PBR_MASK\t"0xf0000"' in gsrc)
    if shutil.which("sh"):
        sc = os.path.join(tmp, "apply.sh"); open(sc, "w").write(tr)
        r = subprocess.run(["sh", "-n", sc], capture_output=True, text=True)
        check("the generated script parses (sh -n)", r.returncode == 0, r.stderr)
        bb = shutil.which("busybox")
        if bb:
            r = subprocess.run([bb, "ash", "-n", sc], capture_output=True, text=True)
            check("the generated script parses (busybox ash -n)", r.returncode == 0, r.stderr)

    # ---- reaper 2026-11-19 (owner, Image 2): the opt-in paths ----
    # 43+: chosen main-network devices (REAPER_GUF RETURN + REAPER_GUA NEW ACCEPT), device discovery (REAPER_GUI 5353),
    # zone paths (main -> guest one-way, with the Firewall switch and the rules engine on).
    t1 = gen(1); t43 = gen(43); r4 = rules(t43, 4); r6 = rules(t43, 6)
    dv = ["R iptables -A REAPER_GUF -i br56 -o br0 -d 192.168.50.10 -j RETURN",
          "R iptables -A REAPER_GUF -i br56 -o br0 -d 192.168.50.20 -j RETURN"]
    ga = ["R iptables -A REAPER_GUA -i br56 -o br0 -d 192.168.50.10 -m conntrack --ctstate NEW -j ACCEPT",
          "R iptables -A REAPER_GUA -i br56 -o br0 -d 192.168.50.20 -m conntrack --ctstate NEW -j ACCEPT"]
    check("devices: one RETURN per chosen device in REAPER_GUF, before the network's DROP (the chain stays deny-only)",
          all(r4.count(x) == 1 for x in dv) and max(r4.index(x) for x in dv) < r4.index("R iptables -A REAPER_GUF -i br56 -j DROP"), r4)
    check("devices: REAPER_GUA accepts only NEW connections to exactly those addresses, nothing else in that chain",
          [l for l in r4 if " REAPER_GUA " in l] == ga, [l for l in r4 if " REAPER_GUA " in l])
    check("devices: the only ACCEPTs are REAPER_GUA's; REAPER_GUI / REAPER_GUF still RETURN or DROP only",
          acc_ok(t43) and [l for l in t43.splitlines() if " -j ACCEPT" in l] == ga)
    check("devices: nothing opens from the main LAN into the network (no -o br56 -i br0 rule of any kind; replies only)",
          not [l for l in t43.splitlines() if "-o br56 -i br0" in l or ("-o br56" in l and "-i br0" in l)]
          and "R iptables -A REAPER_GUF -o br56 -m conntrack --ctstate RELATED,ESTABLISHED -j RETURN" in r4)
    check("devices: IPv4 only - the IPv6 chain is exactly a plain guest network's",
          r6 == rules(t1, 6) and "REAPER_GUA" not in "\n".join(r6))
    check("devices: without them the chains are exactly a plain guest network's (set 1)",
          [l for l in rules(t43) if l not in dv and l not in ga] == rules(t1))
    check("devices: the script names them on the network's line",
          "#   chosen main-network devices it may open connections to: 192.168.50.10 192.168.50.20 (they may only answer)\n" in t43)
    t44 = gen(44); r4 = rules(t44, 4)
    check("devices: kept with the kill switch on (the main LAN is not a way out); the WAN stays closed",
          all(x in r4 for x in dv) and all(x.replace("br56", "br56") in r4 for x in ga) and "-i br56 -o eth0" not in t44
          and "R iptables -A REAPER_GUF -i br56 -o wgc5 -j RETURN" in r4, r4)
    t45 = gen(45)
    check("a portal handed devices, discovery and a zone path by mistake: none of them (rules exactly a portal's)",
          rules(t45) == rules(gen(2)) and "REAPER_GUA" not in "\n".join(rules(t45)) and "5353" not in t45
          and "chosen main-network" not in t45 and "zone policy" not in t45, [l for l in rules(t45) if l not in rules(gen(2))])
    t46 = gen(46); r4 = rules(t46, 4)
    md = "R iptables -A REAPER_GUI -i br56 -p udp --dport 5353 -j RETURN"
    check("discovery: udp 5353 to the router's reflector, inside the network's REAPER_GUI before its DROP, IPv4 only",
          r4.count(md) == 1 and r4.index(md) < r4.index("R iptables -A REAPER_GUI -i br56 -j DROP")
          and "5353" not in "\n".join(rules(t46, 6)) and [l for l in rules(t46) if l != md] == rules(t1)
          and "#   device discovery (mDNS) with the main network: the picked service types only\n" in t46, r4)
    for nm_, tx in (("devices", t43), ("kill switch", t44), ("discovery", t46)):
        if shutil.which("sh"):
            sc = os.path.join(tmp, "x.sh"); open(sc, "w").write(tx)
            ok = subprocess.run(["sh", "-n", sc], capture_output=True).returncode == 0
            if shutil.which("busybox"):
                ok = ok and subprocess.run(["busybox", "ash", "-n", sc], capture_output=True).returncode == 0
            check("the generated script with %s parses (sh -n / ash -n)" % nm_, ok)

    # rg_dev_resolve: reserved, reservations on, inside the LAN, not the router, not an AiMesh node; strict MACs
    STL = ("<AA:BB:CC:DD:EE:01>192.168.50.10>>nas<aa:bb:cc:dd:ee:02>192.168.50.20>>tv<AA:BB:CC:00:00:01>192.168.50.2>>node"
           "<AA:BB:CC:DD:EE:03>192.168.60.5>>far<AA:BB:CC:DD:EE:04>192.168.50.1>>me<AA:BB:CC:DD:EE:05>192.168.50.255>>bc"
           "<AA:BB:CC:DD:EE:06>192.168.50.0>>net<AA:BB:CC:DD:EE:07>>>noip")
    def dres(devs, stat="1", lan=None):
        return gen(47, devs, STL, stat, *( [lan] if lan else [])).rstrip("\n")
    check("devices: reserved devices resolve to their reserved IPv4 address, MAC case does not matter (either side)",
          dres("<aa:bb:cc:dd:ee:01<AA:BB:CC:DD:EE:02") == "192.168.50.10,192.168.50.20,|"
          and dres("<aa:bb:cc:dd:ee:01><AA:BB:CC:DD:EE:02>") == "192.168.50.10,192.168.50.20,|", dres("<aa:bb:cc:dd:ee:01<AA:BB:CC:DD:EE:02"))
    check("devices: DHCP reservations off (dhcp_static_x 0) - nothing, each one named",
          dres("<aa:bb:cc:dd:ee:01>", "0") == "|aa:bb:cc:dd:ee:01 (DHCP reservations are off)", dres("<aa:bb:cc:dd:ee:01>", "0"))
    check("devices: an unreserved device is skipped and named",
          dres("<AA:BB:CC:DD:EE:09>") == "|AA:BB:CC:DD:EE:09 (no DHCP reservation)", dres("<AA:BB:CC:DD:EE:09>"))
    o_ = dres("<AA:BB:CC:DD:EE:03><AA:BB:CC:DD:EE:04><AA:BB:CC:DD:EE:05><AA:BB:CC:DD:EE:06><AA:BB:CC:DD:EE:07>")
    check("devices: outside the LAN subnet, the router's own address, the subnet's broadcast / network address, no address - all skipped",
          o_.startswith("|") and o_.count("(reserved address is not a device address on the main LAN)") == 5, o_)
    check("devices: an AiMesh node (registry MAC, any case) is never a chosen device - its address opens the node's UI / SSH",
          dres("<aa:bb:cc:00:00:01><AA:BB:CC:DD:EE:01>") == "192.168.50.10,|aa:bb:cc:00:00:01 (an AiMesh node)",
          dres("<aa:bb:cc:00:00:01><AA:BB:CC:DD:EE:01>"))
    o_ = dres("<zz:zz:zz:zz:zz:zz><AA:BB:CC:DD:EE:01x><AA-BB-CC-DD-EE-01><;reboot><AA:BB:CC:DD:EE:01>")
    check("devices: strict MACs - junk, a trailing character, dashes are refused and never echoed into the log",
          o_ == "192.168.50.10,|an entry that is not a MAC address, an entry that is not a MAC address, an entry that is not a MAC address, an entry that is not a MAC address"
          and "reboot" not in o_ and "zz" not in o_, o_)
    check("devices: a device named twice gives one address",
          dres("<AA:BB:CC:DD:EE:01><aa:bb:cc:dd:ee:01>") == "192.168.50.10,|", dres("<AA:BB:CC:DD:EE:01><aa:bb:cc:dd:ee:01>"))
    o_ = dres("".join("<AA:BB:CC:DD:EE:%02X>" % i for i in range(9, 27)))
    check("devices: at most 16 are looked at; the rest are named as ignored", o_.count("(no DHCP reservation)") == 16
          and o_.endswith("devices past the first 16 ignored"), o_)
    check("devices: no usable LAN address - nothing is inside it", dres("<AA:BB:CC:DD:EE:01>", "1", "x").startswith("|"))

    # zone paths (reaper_fw_zpol_guest): the case-41 network set - guests br54 (3), br57 (12), br56 (5), portal tun22 on br55 (4)
    Z = ("<LAN>br0>main<IOT>br54>iot<GUEST>br57>guest<WAN>eth0,ppp0>wan<VPN>wgc1,tun11>vpn<WILD>br+>any"
         "<PORTAL>tun22,br55>portal<HOME>br0,br54>mixed")
    def zp(pol, sw="1", en="1", rl="", *more):
        return gen(48, Z, pol, sw, en, rl, *more)
    base = gen(41, "")
    zl = ["R iptables -A REAPER_GUF -i br54 -o br0 -m conntrack --ctstate RELATED,ESTABLISHED -j RETURN",
          "R iptables -A REAPER_GUF -o br54 -i br0 -j RETURN"]
    zl6 = [l.replace("R iptables ", "R ip6tables ") for l in zl]
    check("zone paths: switch off - the script is byte-identical to the one without any zone policy",
          zp("<LAN>IOT>accept", "0") == base and zp("<LAN>IOT>accept", "1", "0") == base and zp("", "1") == base)
    t = zp("<LAN>IOT>accept"); r4 = rules(t, 4); r6 = rules(t, 6)
    check("zone paths: main -> guest (LAN -> IOT accept): new connections in from br0 and replies back, v4 and v6 mirror",
          sorted(l for l in rules(t) if l not in rules(base)) == sorted(zl + zl6)
          and r4.index(zl[0]) < r4.index("R iptables -A REAPER_GUF -i br54 -j DROP") < r4.index(zl[1]) < r4.index("R iptables -A REAPER_GUF -o br54 -j DROP")
          and r6.index(zl6[0]) < r6.index("R ip6tables -A REAPER_GUF -i br54 -j DROP") < r6.index(zl6[1]) < r6.index("R ip6tables -A REAPER_GUF -o br54 -j DROP")
          and "#   a zone policy opens a one-way path from br0 into br54\n" in t and acc_ok(t), [l for l in rules(t) if l not in rules(base)])
    check("zone paths: nothing toward the router (REAPER_GUI unchanged), and the guest never opens a connection to br0",
          [l for l in rules(t) if "REAPER_GUI" in l] == [l for l in rules(base) if "REAPER_GUI" in l]
          and not [l for l in rules(t) if "-i br54 -o br0" in l and "ESTABLISHED" not in l])
    check("zone paths: kept with the kill switch on (not a way out to the Internet)",
          all(x in rules(zp("<LAN>IOT>accept", "1", "1", "", "ks")) for x in zl + zl6))
    for pol, why in (("<GUEST>IOT>accept<IOT>GUEST>accept", "guest -> guest (owner rule)"),
                     ("<IOT>LAN>accept", "a guest-as-source policy (stays held)"),
                     ("<WAN>IOT>accept<VPN>IOT>accept<WILD>IOT>accept", "WAN, VPN client and wildcard sources"),
                     ("<LAN>IOT>drop<LAN>IOT>accept", "the first match is a DROP"),
                     ("<WILD>IOT>reject<LAN>IOT>accept", "the first match is a wildcard REJECT (br+ matches br0)"),
                     ("<LAN>PORTAL>accept", "into a Guest Portal"),
                     ("<HOME>HOME>accept", "a policy inside one zone"),
                     ("<LAN>IOT>log", "an unknown action"),
                     ("<LAN>NOPE>accept<NOPE>IOT>accept", "a zone that does not exist")):
        check("zone paths never: %s" % why, zp(pol) == base, [l for l in rules(zp(pol)) if l not in rules(base)])
    check("zone paths: first match decides - an ACCEPT before a DROP for the same pair opens",
          all(x in rules(zp("<LAN>IOT>accept<LAN>IOT>drop")) for x in zl + zl6))
    t = zp("<GUEST>IOT>accept", "1", "1", "<0>12"); b2 = gen(41, "<0>12")
    check("zone paths: a source network paired with the Main Network counts as the main side (br57 -> br54)",
          sorted(l for l in rules(t) if l not in rules(b2)) == sorted(
              [x.replace("br0", "br57") for x in zl] + [x.replace("br0", "br57") for x in zl6]), [l for l in rules(t) if l not in rules(b2)])
    many = "".join("<X%d>IOT>drop" % i for i in range(64)) + "<LAN>IOT>accept"
    check("zone paths: past the engine's 64 policies nothing counts (it emits none of them)", zp(many) == base)
    if shutil.which("sh"):
        sc = os.path.join(tmp, "zp.sh"); open(sc, "w").write(zp("<LAN>IOT>accept"))
        ok = subprocess.run(["sh", "-n", sc], capture_output=True).returncode == 0
        if shutil.which("busybox"):
            ok = ok and subprocess.run(["busybox", "ash", "-n", sc], capture_output=True).returncode == 0
        check("the generated script with zone paths parses (sh -n / ash -n)", ok)

    t6 = gen(6)
    check("no guest network left: the layer is unhooked and removed, the front chains re-pinned",
          "-D REAPER_HOOK -j REAPER_GUI" in t6 and "-D REAPER_HOOK_F -j REAPER_GUF" in t6 and "$T -X $C" in t6
          and "HOOK_RUN" in t6 and "R " not in t6)
    check("...and the DNS redirect chain is unhooked and removed with it",
          "iptables -t nat -D PREROUTING -j REAPER_GUN 2>/dev/null" in t6 and "iptables -t nat -X REAPER_GUN" in t6)
    check("...and the chosen-devices chain with them: its jump out of the FORWARD front chain, emptied, removed (reaper 2026-11-19)",
          "$T -D REAPER_HOOK_F -j REAPER_GUA 2>/dev/null" in t6 and "for C in REAPER_GUI REAPER_GUF REAPER_GUA; do $T -F $C" in t6)
    check("the rule-by-rule load creates and empties REAPER_GUA too; the batch names it in each family's commit",
          "for C in REAPER_GUI REAPER_GUF REAPER_GUA; do $T -N $C 2>/dev/null; $T -F $C; done" in t1
          and "echo ':REAPER_GUF - [0:0]'; echo ':REAPER_GUA - [0:0]'; cat" in t1)

    # ---------------------------------------------------------------- 2026-12-11: the generated rules, walked
    # The rules of a plain guest network (br56, device discovery on) and of a Free Wi-Fi portal (tun22 on bridge br55), as
    # the generator writes them, inside a table whose stock part is a model of what the firmware builds around them
    # (the Reaper part is not a model). The firmware's own rule walker (reaper_fwsim, built on the host) takes one
    # packet per row through it. A redirected flow carries the DNAT state and its address after the redirect.
    WALKER = os.path.join(SRC, "reaper_fwsim", "reaper_fwsim.c")
    WSTATIC = os.path.join(SRC, "reaper_fwsim", "witness.static")
    wexe = os.path.join(tmp, "fwsim"); wok = False
    if os.path.isfile(WALKER) and os.path.isfile(WSTATIC):
        try:
            r = subprocess.run([CC, "-std=gnu99", "-w", "-DFWSIM_HOST", "-o", wexe, WALKER], capture_output=True, text=True, timeout=180)
            wok = r.returncode == 0
            check("walk: the rule walker builds on the host", wok, r.stderr[-600:])
        except subprocess.TimeoutExpired:
            check("walk: the rule walker builds on the host", False, "timeout")
    else:
        print("note: this tree has no reaper_fwsim - the generated rules were not walked")
    if wok:
        import json
        NODE, KNOWN = "00:00:5E:00:53:AA", "00:00:5E:00:53:10"
        def loaded(txt, fam):
            """the filter rules as the kernel gets them: what the script queues, the tool's name taken off"""
            pre = "R ip6tables " if fam == 6 else "R iptables "
            return [l[len(pre):] for l in txt.splitlines() if l.startswith(pre + "-A ")]
        t46w, t2w = gen(46), gen(2)
        g4, g6 = loaded(t46w, 4) + loaded(t2w, 4), loaded(t46w, 6) + loaded(t2w, 6)
        def save4(guest, hook_f=("-A REAPER_HOOK_F -j REAPER_GUF", "-A REAPER_HOOK_F -j REAPER_FWF"), extra=(), mangle=()):
            return "\n".join(
                ["*mangle", ":PREROUTING ACCEPT [0:0]", ":INPUT ACCEPT [0:0]", ":FORWARD ACCEPT [0:0]", ":OUTPUT ACCEPT [0:0]", ":POSTROUTING ACCEPT [0:0]"]
                + list(mangle) + ["COMMIT",
                 "*nat", ":PREROUTING ACCEPT [0:0]", ":INPUT ACCEPT [0:0]", ":OUTPUT ACCEPT [0:0]", ":POSTROUTING ACCEPT [0:0]",
                 "-A POSTROUTING -o eth0 -j MASQUERADE", "COMMIT",
                 "*filter", ":INPUT ACCEPT [0:0]", ":FORWARD DROP [0:0]", ":OUTPUT ACCEPT [0:0]",
                 ":REAPER_HOOK - [0:0]", ":REAPER_HOOK_F - [0:0]", ":REAPER_GUI - [0:0]", ":REAPER_GUF - [0:0]", ":REAPER_GUA - [0:0]",
                 ":REAPER_GKF - [0:0]", ":REAPER_FWI - [0:0]", ":REAPER_FWF - [0:0]", ":SDN_FI - [0:0]", ":SDN_FF - [0:0]",
                 "-A INPUT -j REAPER_HOOK",
                 "-A INPUT -m state --state RELATED,ESTABLISHED -j ACCEPT",
                 "-A INPUT -m state --state INVALID -j DROP",
                 "-A INPUT -i br0 -m state --state NEW -j ACCEPT",
                 "-A INPUT -i lo -m state --state NEW -j ACCEPT",
                 "-A INPUT -j SDN_FI",
                 "-A INPUT -j DROP",
                 "-A SDN_FI -i br56 -p udp -m multiport --dports 53,67,68 -j ACCEPT",
                 "-A SDN_FI -i br56 -p tcp -m tcp --dport 53 -j ACCEPT",
                 "-A SDN_FI -i br56 -d 192.168.50.1/32 -j DROP",
                 "-A SDN_FI -i br56 -m state --state NEW -j ACCEPT",
                 "-A SDN_FI -i tun22 -m state --state NEW -j ACCEPT",
                 "-A FORWARD -j REAPER_HOOK_F",
                 "-A FORWARD -m state --state RELATED,ESTABLISHED -j ACCEPT",
                 "-A FORWARD -j SDN_FF",
                 "-A FORWARD -i br0 -j ACCEPT",
                 "-A FORWARD -j DROP",
                 "-A SDN_FF -i br56 -o eth0 -j ACCEPT",
                 "-A SDN_FF -i br0 -o eth0 -j ACCEPT",
                 "-A REAPER_HOOK -j REAPER_GUI", "-A REAPER_HOOK -j REAPER_FWI"]
                + list(hook_f) + list(extra) + list(guest) + ["COMMIT", ""])
        def save6(guest):
            return "\n".join(
                ["*filter", ":INPUT ACCEPT [0:0]", ":FORWARD DROP [0:0]", ":OUTPUT ACCEPT [0:0]",
                 ":REAPER_HOOK - [0:0]", ":REAPER_HOOK_F - [0:0]", ":REAPER_GUI - [0:0]", ":REAPER_GUF - [0:0]", ":REAPER_GUA - [0:0]",
                 ":SDN_FI - [0:0]", ":SDN_FF - [0:0]",
                 "-A INPUT -j REAPER_HOOK",
                 "-A INPUT -m state --state RELATED,ESTABLISHED -j ACCEPT",
                 "-A INPUT -i br0 -m state --state NEW -j ACCEPT",
                 "-A INPUT -j SDN_FI",
                 "-A INPUT -j DROP",
                 "-A SDN_FI -i br56 -p udp -m multiport --dports 53,547 -j ACCEPT",
                 "-A SDN_FI -i br56 -m state --state NEW -j ACCEPT",
                 "-A SDN_FI -i tun22 -m state --state NEW -j ACCEPT",
                 "-A FORWARD -j REAPER_HOOK_F",
                 "-A FORWARD -m state --state RELATED,ESTABLISHED -j ACCEPT",
                 "-A FORWARD -j SDN_FF",
                 "-A FORWARD -i br0 -j ACCEPT",
                 "-A FORWARD -j DROP",
                 "-A SDN_FF -i br56 -o eth0 -j ACCEPT",
                 "-A REAPER_HOOK -j REAPER_GUI", "-A REAPER_HOOK_F -j REAPER_GUF"]
                + list(guest) + ["COMMIT", ""])
        WADDR = ("1: lo    inet 127.0.0.1/8 scope host lo\\       valid_lft forever preferred_lft forever\n"
                 "2: eth0    inet 203.0.113.5/24 brd 203.0.113.255 scope global eth0\\       valid_lft forever preferred_lft forever\n"
                 "3: br0    inet 192.168.50.1/24 brd 192.168.50.255 scope global br0\\       valid_lft forever preferred_lft forever\n"
                 "4: br56    inet 192.168.53.1/24 brd 192.168.53.255 scope global br56\\       valid_lft forever preferred_lft forever\n"
                 "5: tun22    inet 192.168.52.1/24 scope global tun22\\       valid_lft forever preferred_lft forever\n"
                 "2: eth0    inet6 2001:db8:1::5/64 scope global \\       valid_lft forever preferred_lft forever\n"
                 "3: br0    inet6 2001:db8:50::1/64 scope global \\       valid_lft forever preferred_lft forever\n"
                 "4: br56    inet6 2001:db8:56::1/64 scope global \\       valid_lft forever preferred_lft forever\n")
        WNV = ("sw_mode=1\nlan_ifname=br0\nlan_ipaddr=192.168.50.1\nwan0_ifname=eth0\nwan0_proto=dhcp\nwan0_ipaddr=203.0.113.5\nwan0_nat_x=1\n"
               "sshd_enable=1\nsshd_port=22\ngk_enable=0\nrwarden_enable=0\nreaper_fw_enable=1\n")
        def walk(tag, s4, s6, rows, members="reaper_aimesh %s\n" % NODE):
            f = {}
            for n, t in (("v4", s4), ("v6", s6), ("addr", WADDR), ("members", members), ("nv", WNV), ("wit", "\n".join(rows) + "\n")):
                f[n] = os.path.join(tmp, tag + "." + n)
                with open(f[n], "w", newline="\n") as fh: fh.write(t)
            js = os.path.join(tmp, tag + ".json")
            try:
                subprocess.run([wexe, "--save4", f["v4"], "--save6", f["v6"], "--addr", f["addr"], "--members", f["members"], "--nv", f["nv"],
                                "--static", WSTATIC, "--lan", "br0", "--wan", "eth0", "--witness", f["wit"], "--json", js],
                               capture_output=True, text=True, timeout=60)
                return dict((x["id"], x) for x in json.load(open(js))["witnesses"])
            except (subprocess.TimeoutExpired, OSError, ValueError, KeyError):
                return {}
        G, R = "192.168.53.50", "192.168.53.1"		# a guest device and its gateway (the router's address on br56)
        G6, R6 = "2001:db8:56::50", "2001:db8:56::1"
        P, PR = "192.168.52.50", "192.168.52.1"		# a portal guest and the portal's gateway
        # id|what|family|in|source|destination|protocol|port|connection state|expected
        NEEDED = [
            "L1|DNS over UDP to the gateway, first packet|4|br56|%s|%s|udp|53|NEW|ACCEPT" % (G, R),
            "L2|DNS over UDP to the gateway, later packet|4|br56|%s|%s|udp|53|ESTABLISHED|ACCEPT" % (G, R),
            "L3|DNS over TCP to the gateway, later packet|4|br56|%s|%s|tcp|53|ESTABLISHED|ACCEPT" % (G, R),
            "L4|DHCP renew, later packet|4|br56|%s|%s|udp|67|ESTABLISHED|ACCEPT" % (G, R),
            "L5|DNS the router redirected to itself, later packet|4|br56|%s|192.168.50.1|udp|53|ESTABLISHED,DNAT|ACCEPT" % G,
            "L6|Gatekeeper's DNS port for a held device (redirected), later packet|4|br56|%s|%s|udp|5300|ESTABLISHED,DNAT|ACCEPT" % (G, R),
            "L7|Gatekeeper's waiting room, port 80 asked as 80 (redirected), later packet|4|br56|%s|192.168.50.1|tcp|80|ESTABLISHED,DNAT|ACCEPT" % G,
            "L8|device discovery (mDNS) to the reflector, later packet|4|br56|%s|224.0.0.251|udp|5353|ESTABLISHED|ACCEPT" % G,
            "L9|DNS over IPv6, later packet|6|br56|%s|%s|udp|53|ESTABLISHED|ACCEPT" % (G6, R6),
            "L10|DHCPv6, later packet|6|br56|%s|%s|udp|547|ESTABLISHED|ACCEPT" % (G6, R6),
            "L11|DNS redirected over IPv6, later packet|6|br56|%s|2001:db8:50::1|udp|53|ESTABLISHED,DNAT|ACCEPT" % G6,
            "L12|portal sign-in port 3990, later packet|4|tun22|%s|%s|tcp|3990|ESTABLISHED|ACCEPT" % (P, PR),
            "L13|portal page port 8083, later packet|4|tun22|%s|%s|tcp|8083|ESTABLISHED|ACCEPT" % (P, PR),
            "L14|a portal guest's DNS, later packet|4|tun22|%s|%s|udp|53|ESTABLISHED|ACCEPT" % (P, PR),
        ]
        KEPT = [
            "N1|a guest's SSH connection to the router that already exists|4|br56|%s|%s|tcp|22|ESTABLISHED|DROP" % (G, R),
            "N2|the same over IPv6|6|br56|%s|%s|tcp|22|ESTABLISHED|DROP" % (G6, R6),
            "N3|the router's web port through a redirect, existing connection|4|br56|%s|192.168.50.1|tcp|443|ESTABLISHED,DNAT|DROP" % G,
            "N4|a portal guest's existing SSH connection|4|tun22|%s|%s|tcp|22|ESTABLISHED|DROP" % (P, PR),
            "N5|an existing connection on the portal's bridge|4|br55|%s|%s|tcp|22|ESTABLISHED|DROP" % (P, PR),
            "N6|a first packet to the router's SSH port|4|br56|%s|%s|tcp|22|NEW|DROP" % (G, R),
        ]
        W = walk("full", save4(g4), save6(g6), NEEDED + KEPT)
        badL = [(k, W.get(k, {}).get("verdict"), W.get(k, {}).get("rule")) for k in ("L%d" % n for n in range(1, 15))
                if not (W.get(k) and W[k]["state"] == "green" and W[k]["verdict"] == "ACCEPT")]
        check("walk: the 14 flows a guest needs from the router pass - DNS, DHCP, redirected DNS, the waiting room, discovery, the portal ports; first and later packets, IPv4 and IPv6",
              len(W) >= 20 and not badL, badL or sorted(W))
        badN = [(k, W.get(k, {}).get("verdict"), W.get(k, {}).get("rule")) for k in ("N%d" % n for n in range(1, 7))
                if not (W.get(k) and W[k]["state"] == "green" and W[k]["verdict"] == "DROP" and "filter/REAPER_GUI#" in W[k]["rule"] and W[k]["rule"].endswith("-j DROP"))]
        check("walk: a connection to a router service that no port rule covers is dropped by the guest chain on its later packets as on its first (SSH, the web port through a redirect; plain, portal, portal bridge, IPv6)",
              len(W) >= 20 and not badN, badN)
        Wm = walk("mut", save4([l.replace(" --ctdir REPLY", "") for l in g4]), save6([l.replace(" --ctdir REPLY", "") for l in g6]), NEEDED + KEPT)
        check("walk, self-test: with `--ctdir REPLY` taken out of the first rule the kept connections are accepted again (red), the first packet stays dropped",
              all(Wm.get(k) and Wm[k]["state"] == "red" and Wm[k]["verdict"] == "ACCEPT" for k in ("N1", "N2", "N3", "N4"))
              and Wm.get("N6") and Wm["N6"]["verdict"] == "DROP", [(k, Wm.get(k, {}).get("verdict")) for k in ("N1", "N2", "N3", "N4", "N5", "N6")])

        # ---- a node's MAC on a guest bridge: Gatekeeper, the rules engine and Policy Routing treat it as any device there
        # The three node rules are taken from the generators' own text (main bridge br0, the node's MAC or the node set).
        gks, fws, pbs = read("rc/gatekeeper.c"), read("rc/reaper_fw.c"), read("rc/reaper_pbr.c")
        gkr = gks[gks.find("static void gk_emit_relist(FILE *f)"):gks.find("#endif /* RTCONFIG_CFGSYNC */")]
        m_gk = re.search(r'"  \$T -A (REAPER_GKF [^"\n]*%s) -j RETURN\\n"', gkr)
        # (the engine writes other RETURN lines with the same fprintf shape, the loopback one first: take the node's)
        m_fw = re.search(r'fprintf\(f, "RFWR %s -A %s ((?:[^"\\\n]|\\.)*" REAPER_AIMESH_SET "(?:[^"\\\n]|\\.)*) -j RETURN\\n", ipt, ch\);', fws)
        m_pb = re.search(r'"  pbr_add \$T -t mangle -A \$C ((?:[^"\\\n]|\\.|" REAPER_AIMESH_SET ")*src) -j RETURN\\n"', pbs)
        check("node on a guest bridge: the three node rules are found in the generators", bool(m_gk and m_fw and m_pb), (bool(m_gk), bool(m_fw), bool(m_pb)))
        if m_gk and m_fw and m_pb:
            def shell_text(t, lan):
                return t.replace('" REAPER_AIMESH_SET "', "reaper_aimesh").replace('\\"$LANIF\\"', lan).replace('\\"$PBRLAN\\"', lan).replace("$LANIF", lan)
            GKR = "-A " + shell_text(m_gk.group(1), "br0").replace("%s", NODE) + " -j RETURN"
            FWR = "-A REAPER_FWF " + shell_text(m_fw.group(1), "br0") + " -j RETURN"
            PBRR = "-A REAPER_PBR " + shell_text(m_pb.group(1), "br0") + " -j RETURN"
            check("node on a guest bridge: each of the three rules names the main bridge",
                  GKR == "-A REAPER_GKF -i br0 -m mac --mac-source %s -j RETURN" % NODE
                  and FWR == "-A REAPER_FWF -i br0 -m set --match-set reaper_aimesh src -j RETURN"
                  and PBRR == "-A REAPER_PBR -i br0 -m set --match-set reaper_aimesh src -j RETURN", (GKR, FWR, PBRR))
            MASK = "0xf0000"
            def tables(gkr_, fwr_, pbrr_):
                mg = [":REAPER_PBR - [0:0]", "-A PREROUTING -j REAPER_PBR", "-A REAPER_PBR -m conntrack --ctdir REPLY -j RETURN", pbrr_,
                      "-A REAPER_PBR -m mark --mark 0x0/%s -j MARK --set-xmark 0x60000/%s" % (MASK, MASK),
                      "-A REAPER_PBR -j CONNMARK --save-mark --nfmask %s --ctmask %s" % (MASK, MASK)]
                eng = save4(g4, extra=[fwr_, "-A REAPER_FWF -o eth0 -p tcp -m tcp --dport 25 -j DROP"], mangle=mg)
                gkt = save4(g4, hook_f=("-A REAPER_HOOK_F -j REAPER_GUF", "-A REAPER_HOOK_F -i br0 -j REAPER_GKF", "-A REAPER_HOOK_F -i br56 -j REAPER_GKF",
                                        "-A REAPER_HOOK_F -j REAPER_FWF"),
                            extra=[gkr_, "-A REAPER_GKF -m mac --mac-source %s -j RETURN" % KNOWN, "-A REAPER_GKF -j DROP"])
                return eng, gkt
            ROWS_E = ["E1|rules engine: a node's MAC on the guest bridge meets the engine's DROP|4|br56|%s|203.0.113.80|tcp|25|NEW|DROP||%s" % (G, NODE),
                      "E2|rules engine: a node on the main bridge leaves the engine first|4|br0|192.168.50.60|203.0.113.80|tcp|25|NEW|ACCEPT||%s" % NODE,
                      "E3|rules engine: another guest device meets the DROP|4|br56|%s|203.0.113.80|tcp|25|NEW|DROP||%s" % (G, KNOWN),
                      "P1|Policy Routing: a node's MAC on the guest bridge is marked like any device|4|br56|%s|203.0.113.80|tcp|443|NEW|MARK:0x60000/%s||%s" % (G, MASK, NODE),
                      "P2|Policy Routing: a node on the main bridge is not policy-routed|4|br0|192.168.50.60|203.0.113.80|tcp|443|NEW|MARK:0x0/%s||%s" % (MASK, NODE),
                      "P3|Policy Routing: another device on the main bridge is marked|4|br0|192.168.50.61|203.0.113.80|tcp|443|NEW|MARK:0x60000/%s||%s" % (MASK, KNOWN)]
            ROWS_K = ["K1|Gatekeeper: a node's MAC on the guest bridge is held like any unknown device|4|br56|%s|203.0.113.80|tcp|443|NEW|DROP||%s" % (G, NODE),
                      "K2|Gatekeeper: a node on the main bridge is never held|4|br0|192.168.50.60|203.0.113.80|tcp|443|NEW|ACCEPT||%s" % NODE,
                      "K3|Gatekeeper: an approved device on the guest bridge passes|4|br56|%s|203.0.113.80|tcp|443|NEW|ACCEPT||%s" % (G, KNOWN)]
            eng, gkt = tables(GKR, FWR, PBRR)
            We, Wk = walk("eng", eng, save6(g6), ROWS_E), walk("gk", gkt, save6(g6), ROWS_K)
            bad = [(k, d.get(k, {}).get("state"), d.get(k, {}).get("verdict"), d.get(k, {}).get("rule")) for d, ks in ((We, ("E1", "E2", "E3", "P1", "P2", "P3")), (Wk, ("K1", "K2", "K3")))
                   for k in ks if not (d.get(k) and d[k]["state"] == "green")]
            check("node on a guest bridge: the rules engine's DROP, Gatekeeper's hold and Policy Routing's mark all apply to it; on the main bridge the node keeps its exemption from all three",
                  not bad and We.get("E1", {}).get("rule", "").startswith("filter/REAPER_FWF#2") and Wk.get("K1", {}).get("rule", "").startswith("filter/REAPER_GKF#3"), bad)
            # the rules as they were (no interface): the three guest-bridge rows turn red - these rows tell the two forms apart
            eng0, gkt0 = tables(GKR.replace(" -i br0", ""), FWR.replace(" -i br0", ""), PBRR.replace(" -i br0", ""))
            We0, Wk0 = walk("eng0", eng0, save6(g6), ROWS_E), walk("gk0", gkt0, save6(g6), ROWS_K)
            check("node on a guest bridge, self-test: with the interface taken out of the three node rules a copied node MAC passes the engine and Gatekeeper and is not marked (red)",
                  all(d.get(k) and d[k]["state"] == "red" for d, k in ((We0, "E1"), (We0, "P1"), (Wk0, "K1")))
                  and We0.get("E1", {}).get("verdict") == "ACCEPT" and Wk0.get("K1", {}).get("verdict") == "ACCEPT",
                  [(k, d.get(k, {}).get("state"), d.get(k, {}).get("verdict")) for d, k in ((We0, "E1"), (We0, "P1"), (Wk0, "K1"))])
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# ---------------------------------------------------------------- the network set (non-pure part)
check("membership: enabled, not the main LAN, not a guest SSID on the main subnet; a portal always, others unless paired with the Main Network",
      "if (m->enable != 1 || m->sdn_t.sdn_idx == 0 || m->nw_t.idx == 0)" in gsrc
      and 'if (!m->nw_t.br_ifname[0] || !strcmp(m->nw_t.br_ifname, "br0"))' in gsrc
      and "if (!portal && rg_main_access(acc, m->sdn_t.sdn_idx, refs, nref, lanif))" in gsrc and "if (is_routing_enabled() &&" in gsrc)
check("a portal's main-LAN route only from a pair with the Main Network, the bridge from lan_ifname (owner 2026-11-13; 2026-11-16)",
      "if (portal && rg_main_access(acc, m->sdn_t.sdn_idx, refs, nref, lanif)) {" in gsrc
      and 'strlcpy(g[n].lanif, nvram_safe_get("lan_ifname"), sizeof(g[n].lanif));' in gsrc)
# 2026-11-16 (bug review A1): the "named in any pair" test is gone everywhere, and one table feeds all three users
check("the old any-pair test is gone (rg_access_on)", "rg_access_on" not in gsrc)
check("the pair table: every enabled network (bridge, FORWARD interface, portal or not), loaded once per build",
      "\t\tnref = rg_refs_load(refs, MTLAN_MAXINUM);\n\t\tif (get_mtlan(pmtl, &sz)) {" in gsrc
      and "\t\t\tif (m->enable != 1)\n\t\t\t\tcontinue;\n\t\t\tmemset(&refs[n], 0, sizeof(refs[n]));" in gsrc
      and "strlcpy(refs[n].ifname, m->nw_t.ifname[0] ? m->nw_t.ifname : refs[n].br, sizeof(refs[n].ifname));" in gsrc
      and "refs[n].portal = (cpt.cp_type == 1 || cpt.cp_type == 2 || cpt.cp_type == 4);" in gsrc)
check("each network's peers come from rg_peers; the peer name is built like the network's own (the interface FORWARD sees)",
      "g[n].npeer = rg_peers(acc, m->sdn_t.sdn_idx, refs, nref, lanif, g[n].peer, RG_PEER_MAX);" in gsrc
      and "strlcpy(g[n].ifname, m->nw_t.ifname[0] ? m->nw_t.ifname : m->nw_t.br_ifname, sizeof(g[n].ifname));" in gsrc
      and "#define RG_PEER_MAX\t16" in gsrc and "char peer[RG_PEER_MAX][IFNAMSIZ];" in gsrc)
check("the resolver's hosts / encrypted-DNS offer (sdn.c) and mDNS use the same main-network test",
      'return rg_main_access(nvram_safe_get("sdn_access_rl"), sdn_idx, refs, nref, nvram_safe_get("lan_ifname"));' in gsrc
      and "!rg_main_access(acc, m->sdn_t.sdn_idx, refs, nref, lan))) {" in gsrc
      and 'reaper_guest_intranet(m->sdn_t.sdn_idx));' in read("rc/sdn.c"))
check("the stock pair rule this layer RETURNs to: two-way forwarding between exactly the two networks (rc/firewall_sdn.c)",
      'fprintf(fp, "-A %s -i %s -o %s -j %s\\n", SDN_INTERNAL_ACCESS_CHAIN, ifname1, ifname2, logaccept);' in read("rc/firewall_sdn.c")
      and 'fprintf(fp, "-A %s -i %s -o %s -j %s\\n", SDN_INTERNAL_ACCESS_CHAIN, ifname2, ifname1, logaccept);' in read("rc/firewall_sdn.c"))
check("WAN interfaces from get_wan_ifname() for every WAN unit (PPPoE and dual WAN), IPv6 from get_wan6face()",
      "for (u = WAN_UNIT_FIRST; u < WAN_UNIT_MAX; u++) {\n\t\tw = get_wan_ifname(u);" in gsrc and "(w = get_wan6face()) != NULL" in gsrc)
check("VPN servers by interface name (wgs1-2, tun21-22), never for a portal, never a name a guest network itself uses (a portal's tun22)",
      'static const char *const srv[RG_SRV_MAX] = { "wgs1", "wgs2", "tun21", "tun22" };' in gsrc
      and "\t\tif (g[k].portal)\n\t\t\tcontinue;\n\t\tfor (s = 0; s < RG_SRV_MAX; s++) {" in gsrc
      and "if (!strcmp(g[u].ifname, srv[s]) || !strcmp(g[u].brname, srv[s]))" in gsrc
      and "if (!c && g[k].nsrv < RG_SRV_MAX)" in gsrc
      and gsrc.count("if (!g->portal && !vpn_only)") == 3 and "#define RG_SRV_MAX\t4" in gsrc)
check("VPN Director's list and the OpenVPN clients' redirect mode are read for every network (2026-11-15)",
      'f_read_string(OVPN_FS_PATH "/vpndirector_rulelist", vd, sizeof(vd))' in gsrc
      and 'snprintf(key, sizeof(key), "vpn_client%d_rgw", u + 1);' in gsrc
      and "\t\tfor (k = 0; k < n; k++)\n\t\t\trg_policy_vpn(&g[k], vd, rgw);" in gsrc
      and gsrc.index("REAPER-GUEST-PURE-END") < gsrc.index("rg_policy_vpn(&g[k], vd, rgw);") < gsrc.index("rg_write(f, g, n, wan4, nw4, wan6, REAPER_HOOK_RUN);")
      and 'snprintf(filename, sizeof(filename), "%s/vpndirector_rulelist", OVPN_FS_PATH);' in read("libovpn/amvpn_routing.c"))
check("the script is root's own, published atomically, run under the firewall lock",
      "reaper_secure_dir(RG_DIR, 0700);" in gsrc and "rename(RG_APPLY \".tmp\", RG_APPLY)" in gsrc
      and 'lk = file_lock("firewall");' in gsrc and 'eval("sh", RG_APPLY);' in gsrc)

hook = read("rc/reaper_hook.c")
check("hook.sh: REAPER_GUI / REAPER_GUF right after Warden, ahead of Gatekeeper and the rules engine",
      hook.find("-j REAPER_WARDEN\\n\"\n\t  /* 2026-11-12: guest isolation") > 0
      and hook.find("-j REAPER_GUI\\n") < hook.find("if $T -nL REAPER_GKI >/dev/null") < hook.find("-j REAPER_FWI")
      and hook.find("-j REAPER_GUF\\n") < hook.find("if $T -nL REAPER_GKF >/dev/null") < hook.find("-j REAPER_FWF"))
_fw_case = hook[hook.find("      FORWARD)"):hook.find("      OUTPUT)")]
check("hook.sh: REAPER_GUA (chosen devices, the layer's one ACCEPT) LAST in the FORWARD front chain, after the rules engine, only when it exists",
      _fw_case.count('$T -nL REAPER_GUA >/dev/null 2>&1 && _ha $T -A \\"$C\\" -j REAPER_GUA\\n') == 1   # 2026-12-20 C-4: _ha tries twice
      and _fw_case.find("-j REAPER_FWF\\n") < _fw_case.find("-j REAPER_GUA\\n") and hook.count("REAPER_GUA >/dev/null") == 1)
check("source: chosen devices / discovery read from the network's own apgN keys, never for a portal; AiMesh list from reaper_aimesh_macs",
      "if (!portal && m->sdn_t.apg_idx > 0) {" in gsrc and 'snprintf(key, sizeof(key), "apg%d_rg_devs", m->sdn_t.apg_idx);' in gsrc
      and 'snprintf(key, sizeof(key), "apg%d_rg_mdns", m->sdn_t.apg_idx);' in gsrc and "naim = reaper_aimesh_macs(aim, REAPER_AIMESH_MAX, NULL);" in gsrc
      and 'nvram_get_int("dhcp_static_x") == 1' in gsrc and "cfg_relist" not in gsrc[gsrc.index("void reaper_guest_gen(void)"):])
check("source: zone paths only with reaper_fw_zpol_guest AND the rules engine on, from the lists the engine runs",
      'if (n > 0 && nvram_match("reaper_fw_zpol_guest", "1") && nvram_match("reaper_fw_enable", "1")) {' in gsrc
      and 'reaper_fw_list_live("zone")' in gsrc and 'reaper_fw_list_live("zpol")' in gsrc)
check("source: a skipped device is logged only when the list of them changes; the reservation signature is kept",
      'reaper_log(LOG_WARNING, "reaper", "guest isolation: chosen device(s) left out - %s", skipall);' in gsrc
      and 'f_write_string(RG_DIR "/resv.sig", sig, 0, 0);' in gsrc)
fw = read("rc/firewall.c")
check("re-applied at the end of every firewall build, under the lock held there (then the one hook.sh run, REAPER-HOOK-ONCE)",
      "\treaper_guest_apply(1);\n#endif\n\treaper_hook_defer_end();" in fw and fw.find("\treaper_hook_defer_end();") < fw.find("\tfile_unlock(llock);", fw.find("\treaper_hook_defer_end();")))
svc = read("rc/services.c")
check("re-applied after every guest-network change and delete",
      "\t\tif (action & RC_SERVICE_START)\n\t\t\treaper_guest_apply(0);" in svc and "\t\treaper_guest_apply(0);	/* 2026-11-12: a deleted network leaves" in svc)
check("built under MULTILAN_CFG, declared in rc.h",
      "OBJS += firewall_sdn.o\nOBJS += reaper_guest.o\nendif" in read("rc/Makefile")
      and "extern void reaper_guest_apply(int have_lock);" in read("rc/rc.h"))
sj = read("www/sysdep/FUNCTION/SDN/SDN/sdn.js")
if "kill_switch_parm" in sj:
    check("Network page: a VPN binding starts with the Kill Switch on (3 places), a saved network keeps its own",
          sj.count('if($killSwitchContainer.css("display") == "none")') == 3
          and '_profile_data.sdn_rl.kill_switch == "1" ? "on" : "off"' in sj)
else:
    print("note: this line's Network page has no Kill Switch control - the rc side still honours a saved one")
# 2026-11-16: the Network page says what a tick in the Access Intranet list means (token RSDN_2)
check("Network page: one note under the Access Intranet list, from the RSDN_2 token in a template literal (stock file stays ASCII)",
      sj.count(".html(`<#RSDN_2#>`).appendTo($access_intranet_cntr);") == 1 and "'<#RSDN_2#>'" not in sj
      and sj.index("<#RSDN_2#>") < sj.index("function Get_Component_SDN_CheckBox(_data){")
      and all(ord(ch) < 128 for ch in sj[sj.index("reaper 2026-11-16: say what a tick means"):sj.index("function Get_Component_SDN_CheckBox(_data){")]))
_www = os.path.join(SRC, "www")
_packs = sorted(f for f in os.listdir(_www) if re.match(r"^[A-Z]{2}\.dict$", f))
_miss, _lens = [], set()
for _f in _packs:
    _t = open(os.path.join(_www, _f), encoding="utf-8").read()
    _lens.add(_t.count("\n"))
    _m = re.search(r"^RSDN_2=(.+)$", _t, re.M)
    if not _m or len(re.findall(r"^RSDN_2=", _t, re.M)) != 1 or any(x in _m.group(1) for x in ('"', "'", "`", "\\", "${", "</")):
        _miss.append(_f)
check("RSDN_2 once in all %d packs, quote-safe, packs in lockstep" % len(_packs), len(_packs) == 25 and not _miss and len(_lens) == 1, (_miss, _lens))
_en = re.search(r"^RSDN_2=(.+)$", open(os.path.join(_www, "EN.dict"), encoding="utf-8").read(), re.M)
check("RSDN_2 (English): Main Network joins the admin's own devices; another network links only the two, both stay isolated",
      _en is not None and _en.group(1).startswith("Main Network: this network joins your own devices. Another network: ")
      and _en.group(1).endswith("can reach each other only; both stay isolated from the main network and from the router."), _en and _en.group(1))

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
