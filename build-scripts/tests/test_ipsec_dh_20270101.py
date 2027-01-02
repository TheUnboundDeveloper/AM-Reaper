#!/usr/bin/env python3
"""test_ipsec_dh_20270101.py - the key exchange groups the IPsec server and imported IPsec profiles may use (v4.5.1).

WHY. rc/rc_ipsec.c wrote "ike=aes256-sha1-modp1024" for both servers the VPN Server page sets up (IKEv1 with XAuth,
IKEv2 with EAP) and for the default section. The line was not exact, so strongSwan added its own (strong) defaults
AFTER it, and strongSwan prefers the order of its own list: a client that offered the 1024-bit group beside better
ones got the 1024-bit group. A profile that selects its algorithms by bit position (site-to-site and client profiles,
which a settings restore or the profile import can bring) could list DES, MD5 and the 768-bit group, was written
weakest first, and a wide selection wrote past a 1024-byte buffer.

WHAT CHANGED (marked REAPER-IPSEC-DH).
  * The server writes an exact list, strongest first. "aes256-sha1-modp1024" - what the built-in Windows client offers
    unless it is reconfigured - is the last entry and only while the setting ipsec_dh_legacy allows it.
  * ipsec_dh_legacy: "1" allowed, "0" not, empty (never chosen) = allowed exactly while IPsec is in use, so a router
    that ran the server before this firmware keeps its clients. A switch on the VPN Server page; rc never writes it.
  * Bit-selected profiles: DES, MD5, group 1 and the groups 22-24 are never written; 3DES and the groups 2 and 5 only
    with the setting; the rest strongest first, bounded by the buffer. Nothing left = the profile is refused.
    The table rows stay (the bits are positions); the saved value is never rewritten.
  * ipsec_pqc 2 (the new default) adds the ML-KEM proposals to the two servers only; 1 keeps its old meaning.
  * The page shows how many key exchanges ended on the 1024-bit group since strongSwan started (httpd reads
    strongSwan's own log line).

WHAT THIS DOES. Source pins, then the REAL helper code compiled on the host with stand-in setting and log functions:
every host-to-net line for IKEv1 / IKEv2 x server / outgoing x the ML-KEM setting x the legacy setting; the
bit-selected lists (masks, order, bound, a guard area behind the buffer); the refusal rule; the log counter on a
sample log. The checks that describe the change fail on the v4.5.0 source (38 of them); five are invariants that
hold on both (the table rows stay, the helpers write no setting and no log line).

Exit 0 pass, 1 fail, 77 skipped (no gcc, or no router source tree - argv[1] or REAPER_ROUTER_SRC = release/src/router).
"""
import os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
LEAN = os.path.dirname(os.path.dirname(HERE))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "rc_ipsec.c")):
    print("SKIP: no router source tree")
    sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    print("SKIP: no C compiler")
    sys.exit(77)

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:500] if detail else ""))
def rd(p):
    with open(os.path.join(SRC, p), encoding="utf-8", errors="replace") as fh:
        return fh.read()
def cut(s, a, b):
    i = s.find(a)
    j = s.find(b, i + 1) if i >= 0 else -1
    return s[i:j] if 0 <= i < j else ""

ri, rh, df, wc, pg = rd("rc/rc_ipsec.c"), rd("rc/rc_ipsec.h"), rd("shared/defaults.c"), rd("httpd/web.c"), rd("www/Reaper_VPNServer.asp")

# ------------------------------------------------------------------ 1. source pins
check("rc: no line leads with the 1024-bit proposal any more",
      "ike=aes256-sha1-modp1024" not in ri and "dh_group[DH_GROUP_2]);" not in ri)
check("rc: the default section carries the strong list, and the two old list builders are gone",
      'ike=" RC_IPSEC_IKE_CBC "\\n");' in ri and "get_ike_esp_bit_convert" not in ri)
check("rc: both host-to-net kinds go through one writer, which knows the server role",
      ri.count("rc_ipsec_hostnet_ike(fp, prof[prof_count][i].ike, PROF_SVR == prof_count && VPN_TYPE_HOST_NET == prof[prof_count][i].vpn_type);") == 1)
check("rc: a bit-selected profile gets its ML-KEM proposals only for the old value 1",
      'fprintf(fp, "  ike=%s%s!\\n", rc_ipsec_pq_ike(prof[prof_type][prof_idx].ike, 0), str);' in ri)
tab = cut(ri, "char encryp[ENCRYPTION_TYPE_MAX_NUM][SZ_MIN] = {", "static ipsec_samba_t samba_prof;")
check("rc: every row of the three tables is still there, in its position",
      re.findall(r'\{"([a-z0-9]+)"\}', tab) == ["des", "3des", "aes128", "aes192", "aes256", "md5", "sha1", "sha256", "sha384", "sha512",
                                               "modp768", "modp1024", "modp1536", "modp2048", "modp3072", "modp4096", "modp6144", "modp8192",
                                               "modp1024s160", "modp2048s224", "modp2048s256"], tab[:200])
check("rc: the value filled in for a profile saved without its second half names groups 14-18 only",
      'nvram_set(&buf_ext[0], "6>6>248>6>6>248");' in ri and "6>6>255>6>6>255" not in ri)
blk_a = cut(ri, "/* reaper 2027-01-01 REAPER-IPSEC-DH (owner", "/* REAPER-IPSEC-DH: end */")
blk_b = cut(ri, "/* reaper 2027-01-01 REAPER-IPSEC-DH: the IKE proposals of a host-to-net connection", "void rc_ipsec_topology_set()\n{")
pq = cut(ri, "#define RC_IPSEC_PQ_IKE", "void ipsec_conf_phase1_set(FILE *fp")
check("rc: the three pieces of the change are where the test expects them", blk_a != "" and blk_b != "" and pq != "" and tab != "")
check("rc: the helper never writes a setting", "nvram_set" not in blk_a and "nvram_commit" not in blk_a and "nvram_set" not in blk_b)
pre = cut(ri, "int pre_ipsec_prof_set()\n{", "int pre_ipsec_samba_prof_set()")
check("rc: the gate asks after the field rules and refuses with its own reason and line",
      "#define IPSEC_GATE_WEAK     4" in ri
      and pre.find("ipsec_profile_fields_ok(&prof[prof_count][i-1], &gate_bad, &gate_why);") > 0
      and pre.find("ipsec_profile_fields_ok(") < pre.find("if(gate_why == IPSEC_GATE_OK && !ipsec_profile_algs_ok(&prof[prof_count][i-1]))") < pre.find("ipsec_profile_gate_apply(")
      and 'reaper_log(LOG_ERR, "ipsec", "%s profile %d skipped: no cipher or key exchange group it lists is accepted any more", who, idx);' in ri)
check("defaults: ipsec_dh_legacy exists and is empty (never chosen); ipsec_pqc is 2",
      re.search(r'\{ "ipsec_dh_legacy",\s*"", CKN_STR1,', df) is not None and re.search(r'\{ "ipsec_pqc",\s*"2", CKN_STR1,', df) is not None)

# ------------------------------------------------------------------ 2. the real helper code on the host
HARNESS = r'''
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <syslog.h>
#include "__HDR__"
static const char *NV_LEG = "", *NV_PQ = "0", *NV_SEN = "0", *NV_CEN = "0", *NV_IG = "0";
static char *nvram_safe_get(const char *k) { return (char *)(strcmp(k, "ipsec_dh_legacy") ? "" : NV_LEG); }
static int nvram_get_int(const char *k)
{
	if (!strcmp(k, "ipsec_pqc")) return atoi(NV_PQ);
	if (!strcmp(k, "ipsec_server_enable")) return atoi(NV_SEN);
	if (!strcmp(k, "ipsec_client_enable")) return atoi(NV_CEN);
	if (!strcmp(k, "ipsec_ig_enable")) return atoi(NV_IG);
	return 7;
}
#define reaper_log(lvl, tag, ...) do { printf("LOG|%d|%s|", lvl, tag); printf(__VA_ARGS__); printf("\n"); } while (0)
__TABLES__
__BLOCK_A__
__PQ__
static ipsec_prof_t prof[2][MAX_PROF_NUM];
__BLOCK_B__
int main(void)
{
	static const char *legs[] = { "", "0", "1", "2", "10" };
	static const char *pqs[] = { "0", "1", "2", "3" };
	static const int masks[][3] = { {6, 6, 255}, {6, 6, 0}, {1, 1, 1}, {31, 31, 0x7ff}, {2, 2, 6}, {2, 31, 248}, {31, 31, 6}, {16, 4, 8}, {0, 0, 0}, {31, 1, 255}, {31, 31, 0x700} };
	static const size_t sizes[] = { 1024, 64, 30, 12, 1 };
	struct { char buf[1024]; unsigned char guard[64]; } g;
	ipsec_prof_t p;
	size_t i, j, k, m;
	int n;

	for (i = 0; i < 5; i++) for (j = 0; j < 4; j++) for (k = 0; k < 4; k++) {   /* k: bit 0 = server, bit 1 = IPsec in use */
		int ikes[] = { IKE_TYPE_AUTO, IKE_TYPE_V1, IKE_TYPE_V2 };
		NV_LEG = legs[i]; NV_PQ = pqs[j]; NV_SEN = (k & 2) ? "1" : "0"; NV_CEN = "0";
		for (m = 0; m < 3; m++) { printf("H|%d|%d|%s|%s|%s|", ikes[m], (int)(k & 1), pqs[j], legs[i], NV_SEN); rc_ipsec_hostnet_ike(stdout, ikes[m], (int)(k & 1)); }
	}
	for (i = 0; i < 8; i++) {   /* bit 0 = server, 1 = Instant Guard, 2 = a client profile that is on; a server profile is always saved */
		NV_SEN = (i & 1) ? "1" : "0"; NV_IG = (i & 2) ? "1" : "0"; NV_CEN = "0";
		memset(prof, 0, sizeof(prof)); prof[PROF_SVR][0].ipsec_conn_en = IPSEC_CONN_EN_UP;
		for (j = 0; j < MAX_PROF_NUM; j++) prof[PROF_CLI][j].ipsec_conn_en = IPSEC_CONN_EN_DOWN;
		if (i & 4) prof[PROF_CLI][MAX_PROF_NUM - 1].ipsec_conn_en = IPSEC_CONN_EN_UP;
		printf("U|%d|%d\n", (int)i, rc_ipsec_in_use());
	}
	NV_LEG = ""; NV_SEN = "0"; NV_IG = "0"; NV_CEN = "1"; printf("L|cli|%d\n", rc_ipsec_dh_legacy());
	NV_CEN = "0"; printf("L|none|%d\n", rc_ipsec_dh_legacy());
	for (i = 1; i <= 2; i++) for (j = 0; j < sizeof(masks) / sizeof(masks[0]); j++) for (k = 0; k < 5; k++) {
		NV_LEG = legs[i]; memset(&g, 0x5a, sizeof(g));
		n = ipsec_bits_proposals(g.buf, sizes[k], masks[j][0], masks[j][1], masks[j][2]);
		for (m = 0; m < sizeof(g.guard) && g.guard[m] == 0x5a; m++) ;
		printf("B|%s|%d|%d|%d|%d|%d|%d|%d|%s\n", legs[i], masks[j][0], masks[j][1], masks[j][2], (int)sizes[k], n,
		       m == sizeof(g.guard) && memchr(g.buf, 0, sizes[k]) != NULL, (int)(sizes[k] < sizeof(g.buf) ? (unsigned char)g.buf[sizes[k]] : 0x5a), g.buf);
	}
	for (i = 1; i <= 2; i++) {
		static const int pr[][7] = { {VPN_TYPE_NET_NET_SVR, 6, 6, 255, 6, 6, 255}, {VPN_TYPE_NET_NET_CLI, 1, 1, 1, 6, 6, 255}, {VPN_TYPE_NET_NET_PEER, 6, 6, 255, 1, 6, 0},
			{VPN_TYPE_NET_NET_SVR, 2, 6, 248, 6, 6, 0}, {VPN_TYPE_NET_NET_SVR, 6, 6, 6, 6, 6, 0}, {VPN_TYPE_NET_NET_SVR, 6, 6, 248, 6, 6, 0x700},
			{VPN_TYPE_HOST_NET, 0, 0, 0, 0, 0, 0}, {VPN_TYPE_HOST_NET_CLI, 1, 1, 1, 1, 1, 1}, {VPN_TYPE_NET_NET_SVR, 0, 0, 0, 0, 0, 0}, {VPN_TYPE_NET_NET_SVR, 6, 6, 248, 6, 6, 0} };
		NV_LEG = legs[i];
		for (j = 0; j < sizeof(pr) / sizeof(pr[0]); j++) {
			memset(&p, 0, sizeof(p));
			p.vpn_type = pr[j][0]; p.encryption_p1_ext = pr[j][1]; p.hash_p1_ext = pr[j][2]; p.dh_group = pr[j][3];
			p.encryption_p2_ext = pr[j][4]; p.hash_p2_ext = pr[j][5]; p.pfs_group = pr[j][6];
			printf("A|%s|%d|%d\n", legs[i], (int)j, ipsec_profile_algs_ok(&p));
		}
	}
	return 0;
}
'''
out = ""
if blk_a and blk_b and pq and tab:
    with tempfile.TemporaryDirectory() as td:
        src = (HARNESS.replace("__HDR__", os.path.join(os.path.abspath(SRC), "rc", "rc_ipsec.h").replace("\\", "/"))
               .replace("__TABLES__", tab).replace("__BLOCK_A__", blk_a + "/* end */\n").replace("__PQ__", pq).replace("__BLOCK_B__", blk_b))
        with open(os.path.join(td, "t.c"), "w", encoding="utf-8") as fh:
            fh.write(src)
        r = subprocess.run([CC, "-Wall", "-Werror", "-Wno-unused-function", "-DRTCONFIG_INSTANT_GUARD", "-o", os.path.join(td, "t"), os.path.join(td, "t.c")], capture_output=True, text=True)
        check("the real helper code compiles on the host without a warning", r.returncode == 0, r.stderr[:900])
        if r.returncode == 0:
            rr = subprocess.run([os.path.join(td, "t")], capture_output=True, text=True, timeout=60)
            out = rr.stdout
            check("the harness ran", rr.returncode == 0 and out.count("\nH|") > 100, rr.stderr[:300])
else:
    check("the real helper code compiles on the host without a warning", False, "a piece is missing")

# REAPER-IPSEC-STOP 2027-01-01 (found on the router, _r7): switching the server off left UDP 500 / 4500, ESP and AH open on
# the WAN and dnsmasq listening there until the next firewall restart, and wrote the 1024-bit line once more.
check("rc: the 1024-bit line is due while the server, Instant Guard or a client profile is on, and not while IPsec is switched off",
      [l for l in out.splitlines() if l.startswith("U|")] == ["U|%d|%d" % (i, i != 0) for i in range(8)]
      and re.search(r"if\(rc_ipsec_dh_legacy\(\) && rc_ipsec_in_use\(\)\)\{[^\n]*\n\s*reaper_log\(LOG_WARNING, \"ipsec\", \"the 1024-bit key", ri) is not None)
sv = rd("rc/services.c")
stop = cut(sv, '"ipsec_stop")){', '"ipsec_restart")){')
check("rc: ipsec_stop takes the firewall rules and the DNS listener back, after IPsec itself is down",
      0 < stop.find("rc_ipsec_set(IPSEC_STOP,PROF_SVR);") < stop.find("start_firewall(wan_primary_ifunit(), 0);") < stop.find("start_dnsmasq(ALL_SDN);")
      and "start_dnsmasq();" in stop, stop[:300])

KW = rd("strongswan/src/libstrongswan/crypto/proposal/proposal_keywords_static.txt")
OLD = "aes256-sha1-modp1024"
H = [l.split("|") for l in out.splitlines() if l.startswith("H|")]
def on(leg, sen):      # the rule of the setting
    return leg == "1" or (leg == "" and sen == "1")
bad = {k: [] for k in ("shape", "old", "order", "pq", "v1", "aead", "kw", "weak", "first")}
for f in H:
    ike, server, pqc, leg, sen, line = f[1], f[2], f[3], f[4], f[5], "|".join(f[6:])
    m = re.fullmatch(r"  ike=([a-z0-9_,\-]+)!", line)
    if not m:
        bad["shape"].append(f)
        continue
    props = m.group(1).split(",")
    v2 = ike == "2"
    want_pq = v2 and (pqc == "1" or (pqc == "2" and server == "1"))
    want_old = on(leg, sen)
    if (props[-1] == OLD) != want_old or sum(OLD == x or "modp1024" in x for x in props) != (1 if want_old else 0):
        bad["old"].append(f)
    body = props[:-1] if want_old else props
    npq = sum("ke1_mlkem" in x for x in body)
    if npq != (2 if want_pq else 0) or (want_pq and not all("ke1_mlkem" in x for x in body[:2])):
        bad["pq"].append(f)
    rest = body[2:] if want_pq else body
    if v2:
        if len(rest) != 2 or "gcm16" not in rest[0] or "prfsha" not in rest[0] or "gcm" in rest[1] or re.search(r"(^|-)sha\d", rest[0]):
            bad["aead"].append(f)
    else:
        single = ["aes256-sha256-modp2048", "aes256-sha1-modp2048"]
        if any("gcm" in x for x in rest) or (server == "1" and len(rest) != 1) or (server == "0" and rest[:2] != single) or (server == "0" and len(rest) != 3):
            bad["v1"].append(f)
    for x in rest:
        t = x.split("-")
        if len(t) > 3:      # a long proposal: curves before the big groups, 2048 bit last of them, SHA-2 before SHA-1
            g = [w for w in t if w in ("x25519", "ecp384", "ecp256", "ecp521", "modp3072", "modp4096", "modp2048")]
            if g != ["x25519", "ecp384", "ecp256", "ecp521", "modp3072", "modp4096", "modp2048"] or ("sha1" in t and t.index("sha1") < t.index("sha256")):
                bad["order"].append(f)
    toks = set(w[4:] if w.startswith("ke1_") else w for x in props for w in x.split("-"))   # ke1_ is a prefix the parser adds itself
    if any(("\n%s," % w) not in ("\n" + KW) for w in toks):
        bad["kw"].append(sorted(w for w in toks if ("\n%s," % w) not in ("\n" + KW)))
    if toks & {"des", "3des", "md5", "modp768", "modp1536", "modp1024s160", "modp2048s224", "modp2048s256"}:
        bad["weak"].append(f)
    if want_pq is False and not props[0].startswith("aes256"):
        bad["first"].append(f)
check("host-to-net: 240 lines, each an exact list (ends in '!') of well-formed proposals", len(H) == 240 and not bad["shape"], bad["shape"][:2])
check("host-to-net: the 1024-bit proposal is the LAST entry, is the only one with that group, and is there exactly when the setting allows it "
      "(1; or never chosen while IPsec is in use)", H != [] and not bad["old"], bad["old"][:2])
check("host-to-net: a value other than 1 / empty, or empty with IPsec off, never allows it",
      H != [] and all(OLD not in "|".join(f[6:]) for f in H if f[4] in ("0", "2", "10") or (f[4] == "" and f[5] == "0")))
check("host-to-net: ML-KEM leads for IKEv2 with the value 1, and with the value 2 only for a server; never for IKEv1, 0 or another value",
      H != [] and not bad["pq"], bad["pq"][:2])
check("host-to-net: IKEv2 gets one AES-GCM proposal (with its own PRFs) and one AES-CBC proposal", H != [] and not bad["aead"], bad["aead"][:2])
check("host-to-net: IKEv1 (and 'auto') gets no AES-GCM; an outgoing IKEv1 profile gets two single proposals with the 2048-bit group first",
      H != [] and not bad["v1"], bad["v1"][:2])
check("host-to-net: in each long proposal X25519 and the curves come before 3072 / 4096 / 2048 bit, SHA-2 before SHA-1", H != [] and not bad["order"], bad["order"][:2])
check("host-to-net: no DES, 3DES, MD5, 768 / 1536-bit group or subgroup group in any line", H != [] and not bad["weak"], bad["weak"][:2])
check("host-to-net: every word is one strongSwan's proposal parser knows", H != [] and not bad["kw"], bad["kw"][:2])
L = dict(l.split("|")[1:3] for l in out.splitlines() if l.startswith("L|"))
check("the setting never chosen: an IPsec client profile in use counts as 'in use' too; nothing in use = not allowed", L == {"cli": "1", "none": "0"}, L)

B = {}
for l in out.splitlines():
    if l.startswith("B|"):
        f = l.split("|")
        B[(f[1], int(f[2]), int(f[3]), int(f[4]), int(f[5]))] = (int(f[6]), f[7] == "1", int(f[8]), f[9])
def props(leg, n1, n2, n3, size=1024):
    v = B.get((leg, n1, n2, n3, size))
    return v[3].split(",") if v and v[3] else []
GORD = ["modp3072", "modp4096", "modp2048", "modp6144", "modp8192", "modp1536", "modp1024"]
def ordered(ps):
    g = [GORD.index(x.split("-")[2]) for x in ps if x.count("-") == 2 and x.split("-")[2] in GORD]
    return len(g) == len(ps) and g == sorted(g)
a0, a1 = props("0", 6, 6, 255), props("1", 6, 6, 255)
check("bit-selected, the stock fill-in (3DES + AES-128, SHA-1 + SHA-256, every regular group), setting off: AES-128 only, groups 14-18 only, 10 proposals, strongest first",
      len(a0) == 10 and a0[0] == "aes128-sha256-modp3072" and ordered(a0) and all(x.startswith("aes128-") for x in a0)
      and not any(w in ",".join(a0) for w in ("modp768", "modp1024", "modp1536", "3des")), a0[:3])
check("bit-selected, the same with the setting on: 3DES and the groups 2 and 5 come back, every weak-group proposal after every strong-group one, 768 bit never",
      len(a1) == 28 and ordered(a1) and a1[-1].endswith("-modp1024") and "modp768" not in ",".join(a1) and a1[0] == "aes128-sha256-modp3072", a1[-3:])
check("bit-selected without a group (ESP without PFS): 'cipher-integrity' pairs, SHA-2 first",
      props("0", 6, 6, 0) == ["aes128-sha256", "aes128-sha1"] and props("1", 6, 6, 0) == ["aes128-sha256", "aes128-sha1", "3des-sha256", "3des-sha1"], props("1", 6, 6, 0))
check("bit-selected: DES + MD5 + group 1 leaves nothing, with either setting; neither does an empty selection",
      all(B.get((leg, 1, 1, 1, 1024), (9,))[0] == 0 and props(leg, 1, 1, 1) == [] and B.get((leg, 0, 0, 0, 1024), (9,))[0] == 0 for leg in ("0", "1")))
wide0, wide1 = props("0", 31, 31, 0x7ff), props("1", 31, 31, 0x7ff)
check("bit-selected, everything selected: no DES, MD5, 768-bit or subgroup group ever; 3DES and 1024 / 1536 bit only with the setting",
      wide0 != [] and wide1 != [] and not any(re.search(r"(^|,)des-|md5|modp768|modp\d+s\d+", ",".join(w)) for w in (wide0, wide1))
      and not re.search(r"3des|modp1024|modp1536", ",".join(wide0)), wide0[:2])
check("bit-selected: the groups 22-24 alone are refused; 3DES with the groups 2 and 5 alone only with the setting",
      B.get(("1", 31, 31, 0x700, 1024), (9,))[0] == 0 and B.get(("0", 2, 2, 6, 1024), (9,))[0] == 0 and props("1", 2, 2, 6) == ["3des-sha1-modp1536", "3des-sha1-modp1024"],
      props("1", 2, 2, 6))
sane = True
for (leg, n1, n2, n3, size), (n, guard, nextb, text) in B.items():
    if not guard or len(text) >= size or (text and (text.endswith(",") or text.startswith(",") or len(text.split(",")) != n)) or (not text and n != 0):
        sane = False
    if size < 1024 and nextb != 0x5a:
        sane = False
    if text and any(not re.fullmatch(r"(aes128|aes192|aes256|3des)-(sha1|sha256|sha384|sha512)(-modp\d+)?", x) for x in text.split(",")):
        sane = False
check("bit-selected: the list never passes its buffer (1024, 64, 30, 12 and 1 bytes; the byte behind it and a guard area stay untouched), "
      "ends on a whole proposal and reports how many it wrote", len(B) == 2 * 11 * 5 and sane)
check("bit-selected: a full selection does not fit 1024 bytes - what is cut is the weak end",
      0 < len(wide1) < 4 * 4 * 7 and wide1[0] == "aes256-sha256-modp3072" and len(",".join(wide1)) < 1024, len(wide1))
A = {(f[1], int(f[2])): f[3] for f in (l.split("|") for l in out.splitlines() if l.startswith("A|"))}
check("refusal rule: a site-to-site profile needs something accepted in BOTH phases; the host-to-net kinds are not judged by their bits",
      [A.get(("0", i)) for i in range(10)] == ["1", "0", "0", "0", "0", "0", "1", "1", "0", "1"], [A.get(("0", i)) for i in range(10)])
check("refusal rule: 3DES alone, or the groups 2 and 5 alone, pass only with the setting; the groups 22-24 as PFS never",
      [A.get(("1", i)) for i in range(10)] == ["1", "0", "0", "1", "1", "0", "1", "1", "0", "1"], [A.get(("1", i)) for i in range(10)])
check("no log line from the pure helpers (the two warnings are written by the callers)", "LOG|" not in out)
check("rc: the two warnings - the group is allowed; a profile lost weak entries",
      'reaper_log(LOG_WARNING, "ipsec", "the 1024-bit key exchange group is allowed for older clients (VPN Server, IPsec)");' in ri
      and 'reaper_log(LOG_WARNING, "ipsec", "%s profile %d: weak ciphers or key exchange groups it lists are left out", PROF_SVR == prof_type ? "server" : "client", prof_idx + 1);' in ri)

# ------------------------------------------------------------------ 3. the counter httpd reads from strongSwan's log
hk = cut(wc, "static int\nreaper_ipsec_old_count(FILE *fp)", "static int\nej_reaper_ipsec_old(")
check("httpd: the counter and its page hook exist and the hook is registered",
      hk != "" and '{ "reaper_ipsec_old", ej_reaper_ipsec_old},' in wc and 'fopen("/var/log/strongswan.charon.log", "r")' in wc
      and 'return websWrite(wp, "-1");' in cut(wc, "ej_reaper_ipsec_old(int eid", "struct ej_handler ej_handlers[] = {"))
LOG = """Jan  1 10:00:01 05[CFG] selected proposal: IKE:AES_CBC_256/HMAC_SHA1_96/PRF_HMAC_SHA1/MODP_1024
Jan  1 10:00:02 05[CFG] selected proposal: ESP:AES_CBC_256/HMAC_SHA1_96/MODP_1024/NO_EXT_SEQ
Jan  1 10:00:03 07[CFG] selected proposal: IKE:AES_CBC_256/HMAC_SHA2_256_128/PRF_HMAC_SHA2_256/MODP_2048
Jan  1 10:00:04 07[CFG] selected proposal: IKE:AES_CBC_128/HMAC_SHA1_96/PRF_HMAC_SHA1/MODP_1024_160
Jan  1 10:00:05 08[CFG] received proposals: IKE:AES_CBC_256/HMAC_SHA1_96/PRF_HMAC_SHA1/MODP_1024
Jan  1 10:00:06 09[CFG] selected proposal: IKE:3DES_CBC/HMAC_SHA1_96/PRF_HMAC_SHA1/MODP_1024
Jan  1 10:00:07 09[CFG] selected proposal: IKE:AES_GCM_16_256/PRF_HMAC_SHA2_384/CURVE_25519
""" + "x" * 2000 + "\n"
if hk:
    with tempfile.TemporaryDirectory() as td:
        with open(os.path.join(td, "h.c"), "w") as fh:
            fh.write("#include <stdio.h>\n#include <string.h>\n" + hk +
                     'int main(int c, char **v) { FILE *f = fopen(v[1], "r"); if (!f) return 2; printf("%d\\n", reaper_ipsec_old_count(f)); fclose(f); return 0; }\n')
        with open(os.path.join(td, "log"), "w") as fh:
            fh.write(LOG)
        open(os.path.join(td, "empty"), "w").close()
        r = subprocess.run([CC, "-Wall", "-Werror", "-o", os.path.join(td, "h"), os.path.join(td, "h.c")], capture_output=True, text=True)
        check("httpd: the counter compiles on the host without a warning", r.returncode == 0, r.stderr[:600])
        if r.returncode == 0:
            n1 = subprocess.run([os.path.join(td, "h"), os.path.join(td, "log")], capture_output=True, text=True).stdout.strip()
            n0 = subprocess.run([os.path.join(td, "h"), os.path.join(td, "empty")], capture_output=True, text=True).stdout.strip()
            check("httpd: it counts IKE key exchanges that ended on the 1024-bit group - not ESP lines, not group 22, not offers, not other groups",
                  n1 == "2" and n0 == "0", (n1, n0))

# ------------------------------------------------------------------ 4. the page and the language packs
check("page: the switch and the count row exist, with their texts",
      'id="r_ipdh"' in pg and 'id="t_ipdh"' in pg and "<#RVSV_166#>" in pg and "<#RVSV_167#>" in pg
      and '<div class="frow" id="r_ipdhn"><div class="fl"><#RVSV_168#></div><div class="fc"><span class="keyval" id="ipdhcount"></span></div></div>' in pg)
check("page: it reads the setting as saved (empty stays empty) and the count as a number",
      """dh: U('<% nvram_char_to_ascii("","ipsec_dh_legacy"); %>'),""" in pg and """old: parseInt('<% reaper_ipsec_old(); %>', 10) };""" in pg
      and "NV.ipsec_dh_legacy = IP.dh;" in pg)
check("page: a setting never chosen shows ON exactly where the server already runs (the rule rc uses)",
      "q('t_ipdh').checked = IP.dh === '1' || (IP.dh === '' && (IP.enable === '1' || IP.ig === '1'));" in pg)   # 2027-01-01: Instant Guard counts (B-3)
check("page: a setting never chosen stays empty until something about IPsec changes, then it is stored as shown; a chosen one is saved like any switch",
      "c.ipsec_dh_legacy = NV.ipsec_dh_legacy !== '' ? tog('t_ipdh', NV.ipsec_dh_legacy, '1', '0')" in pg
      and "(touched('t_ipdh') || touched('t_ippq') || edited || c.ipsec_server_enable !== NV.ipsec_server_enable) ? (q('t_ipdh').checked ? '1' : '0') : '');" in pg)
check("page: the count shows only while the group is accepted, the server is on and there is a log",
      "show('r_ipdhn', q('t_ipdh').checked && IP.old >= 0 && NV.ipsec_server_enable === '1');" in pg)
check("page: the switch does not rebuild the two fixed profiles", "'t_ipdh'" not in pg[pg.find("IPCTL = ["):pg.find("];", pg.find("IPCTL = ["))])
check("page: the ML-KEM switch shows on for 1 and 2, keeps the saved value untouched and saves 1 when it is switched on by hand",
      "pq: (function(v){ return (v === '1' || v === '2') ? v : '0'; })(U('<% nvram_char_to_ascii(\"\",\"ipsec_pqc\"); %>'))," in pg
      and "q('t_ippq').checked = IP.pq !== '0';" in pg and "c.ipsec_pqc = tog('t_ippq', NV.ipsec_pqc, '1', '0');" in pg)
packs = sorted(f[:-5] for f in os.listdir(os.path.join(SRC, "www")) if f.endswith(".dict") and f != "temp.dict")
pos, empty = set(), []
for k in packs:
    lines = rd("www/%s.dict" % k).split("\n")
    idx = [next((i for i, l in enumerate(lines) if l.startswith("RVSV_%d=" % n)), -1) for n in (166, 167, 168)]
    pos.add(tuple(idx) + (len(lines),))
    if any(i < 0 or len(lines[i].split("=", 1)[1].strip()) < 8 for i in idx):
        empty.append(k)
check("language packs: all %d carry the three new lines, at the same positions, none empty" % len(packs),
      len(packs) == 25 and len(pos) == 1 and not empty and min(next(iter(pos))) > 0, (sorted(pos)[:2], empty))

# ------------------------------------------------------------------ 5. the log level table
tsv = open(os.path.join(LEAN, "build-scripts", "reaper_loglevels.tsv"), encoding="utf-8").read()
check("log levels: the three new lines have their rows",
      "rc/rc_ipsec.c\terror\tipsec\t%s profile %d skipped: no cipher or key exchange group it lists is accepted any more\t" in tsv
      and "rc/rc_ipsec.c\twarning\tipsec\tthe 1024-bit key exchange group is allowed for older clients (VPN Server, IPsec)\t" in tsv
      and "rc/rc_ipsec.c\twarning\tipsec\t%s profile %d: weak ciphers or key exchange groups it lists are left out\t" in tsv)

print()
# 2027-01-01 (pre-release review B-3, B-5, B-6, D-6)
_rc = rd("rc/rc_ipsec.c"); _pg = rd("www/Reaper_VPNServer.asp"); _wb = rd("httpd/web.c")
_fn = _rc[_rc.index("static int rc_ipsec_dh_legacy(void)"):_rc.index("static int ipsec_bits_proposals(")]
check("never chosen: Instant Guard counts as in use, in rc and on the page",
      '#ifdef RTCONFIG_INSTANT_GUARD\n\t\t\t|| nvram_get_int("ipsec_ig_enable") == 1\n#endif' in _fn
      and "(IP.dh === '' && (IP.enable === '1' || IP.ig === '1'))" in _pg)
check("the page waits 15 s for a switch-off (it restarts the firewall and the DNS server now), 10 s for a start",
      "wait = Math.max(wait, (c.ipsec_server_enable === '1' || IGKEEP) ? 10 : 15);" in _pg)
check("Instant Guard only (server off): switching the 1024-bit switch is applied, by a start request that reloads strongSwan - never by a stop",
      "var IGKEEP = NV.ipsec_ig_enable === '1' && !IGOFF && c.ipsec_server_enable !== '1' && NV.ipsec_server_enable !== '1';" in _pg
      and "|| IGOFF || IGKEEP){ S.push((c.ipsec_server_enable === '1' || IGKEEP) ? 'ipsec_start' : 'ipsec_stop');" in _pg
      and "NV.ipsec_ig_enable = IP.ig;" in _pg)
check("a bit-selected profile that does not fit says so in the log",
      _rc.count("ipsec_bits_cut = 0;") == 2 and "ipsec_bits_cut = 1;" in _rc
      and _rc.count('reaper_log(LOG_WARNING, "ipsec", "%s profile %d selects more cipher combinations than one line holds - the last of its order are left out"') == 2)
_hk = _wb[_wb.index("ej_reaper_ipsec_old(int eid"):_wb.index("struct ej_handler ej_handlers[]")]
check("the counter of old key exchanges is not read while the server is off",
      _hk.index('if (!nvram_match("ipsec_server_enable", "1"))') < _hk.index('fopen("/var/log/strongswan.charon.log"'))

if fails:
    print("%d check(s) FAILED" % len(fails))
    for f in fails:
        print("  " + f)
    sys.exit(1)
print("all checks passed: the IPsec server lists its strongest key exchange first, and the 1024-bit group only behind its switch")
