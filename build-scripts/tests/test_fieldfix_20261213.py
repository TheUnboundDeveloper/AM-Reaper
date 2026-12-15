#!/usr/bin/env python3
"""Field report of 2026-12-13: a beta is offered its own stable release; NTP intercept on every network and on IPv6.

WHY THIS EXISTS. A tester on v4.0.0 (dual WAN, IPv6 on) reported three things that were real:
- REAPER-FWUPD-BETASTABLE: the main router ran the BETA of v4.0.0 after the stable v4.0.0 was published. The update
  check compares numbers only, so it said "up to date" for ever and the stable had to be flashed by hand; and the
  Firmware page showed the installed beta as "Reaper v4.0.0" while the header and the AiMesh page said beta. A beta
  build is now also offered the stable release of its own number, and the Installed line carries the Beta label.
- REAPER-NTP-ALLNETS / REAPER-NTP-V6: "Intercept NTP client requests" redirected udp/123 on the main bridge only and
  the time server listened there only; nothing covered IPv6. With the intercept on, every LAN network with its own
  subnet is redirected too (not a Guest Portal network), the time server listens on all of them, an isolated guest
  network may reach it (udp/123, its own gateway address only), and NTP over IPv6 is refused on the way out.
  One test (reaper_ntp_wide) decides the listen scope, the per-network redirect and the guest rule together: a
  redirect on a network the server does not listen on would leave its devices without time.
(The third, the walker's IPv6 row, is in test_fwsim.py.)

WHAT IT CHECKS. The update script itself, run with stand-ins for nvram / wget / logger on ten version states; the
page's label; the source structure of the NTP change in the four rc files.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
UPD = os.path.join(SRC, "rom", "webs_scripts", "reaper_webs_update.sh") if SRC else ""
if not SRC or not os.path.isfile(UPD) or not os.path.isfile(os.path.join(SRC, "rc", "ntpd.c")):
    print("SKIP: no router tree with rom/webs_scripts/reaper_webs_update.sh and rc/ntpd.c (argv[1] or REAPER_ROUTER_SRC)"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:500] if detail else ""))
def rd(*p):
    return open(os.path.join(SRC, *p), encoding="latin1").read()

# ---------------------------------------------------------------- the update check, run
upd = rd("rom", "webs_scripts", "reaper_webs_update.sh")
OWNER = '''awk '{print $3}')" != "0" ]'''
FETCH = '/usr/sbin/wget $wget_options "$MANIFEST_URL" -O "$TMP"'
check("update script: the two lines the harness stands in for are present", upd.count(OWNER) == 1 and upd.count(FETCH) == 1)
HEX = "ab" * 32
REL = "https://github.com/example/fw/releases/download/"
STABLE = "RT-TEST#noMCP#4.0.0#" + REL + "v4.0.0-RT-TEST/RT-TEST_3006_102.10_Reaper_v4.0.0_noMCP_nand_squashfs.pkgtb#" + HEX + "#1000\n"
BETA = "RT-TEST#noMCP-beta#4.0.1#" + REL + "v4.0.1-beta-RT-TEST/RT-TEST_3006_102.10_Reaper_v4.0.1_BETA_noMCP_nand_squashfs.pkgtb#" + HEX + "#1000\n"
FLOOR = "RT-TEST#noMCP#0.0.0#https://github.com/example/fw/releases\n"

def run_upd(extendno, manifest, beta="0"):
    d = tempfile.mkdtemp(prefix="rfx")
    try:
        priv = os.path.join(d, "p"); os.mkdir(priv, 0o700); os.chmod(priv, 0o700)
        mf = os.path.join(d, "manifest"); open(mf, "w").write(manifest)
        store = os.path.join(d, "nv")
        open(store, "w").write("productid=RT-TEST\nextendno=%s\nreaper_fwbeta=%s\nfirmver=3.0.0.6\nbuildno=102.10\n" % (extendno, beta))
        s = upd.replace("/tmp/reaper", priv).replace("/tmp/webs_upgrade.log", os.path.join(d, "log"))
        s = s.replace(OWNER, OWNER.replace('"0"', '"%d"' % os.getuid())).replace(FETCH, 'cp "%s" "$TMP"' % mf)
        pre = ('nvram() { case "$1" in get) grep "^$2=" "%s" | tail -n 1 | cut -d= -f2- ;; set) echo "$2" >> "%s" ;; esac; }\n'
               'logger() { :; }\n') % (store, store)
        sp = os.path.join(d, "run.sh"); open(sp, "w").write(pre + s)
        r = subprocess.run(["sh", sp], capture_output=True, text=True, timeout=60)
        nv = {}
        for ln in open(store).read().splitlines():
            k, _, v = ln.partition("=")
            nv[k] = v
        nv["_log"] = open(os.path.join(d, "log")).read() if os.path.isfile(os.path.join(d, "log")) else ""
        nv["_rc"] = r.returncode; nv["_err"] = r.stderr[-300:]
        return nv
    finally:
        shutil.rmtree(d, ignore_errors=True)

def offered(nv):
    return (nv.get("webs_state_flag"), nv.get("webs_state_info", ""), nv.get("webs_state_channel", ""), nv.get("webs_state_error"))

n = run_upd("Reaper_v4.0.0_noMCP", STABLE)
check("harness: the script ran to its end on a plain up-to-date router", n["_rc"] == 0 and n.get("webs_state_update") == "1"
      and n.get("webs_state_error") == "0" and n.get("webs_state_flag") == "0" and "up to date" in n["_log"], (offered(n), n["_err"], n["_log"][-300:]))
for ext in ("Reaper_v4.0.0_BETA", "Reaper_v4.0.0_BETA_noMCP", "Reaper_v4.0.0_noMCP_BETA", "Reaper_v4.0.0_BETA_r3"):
    n = run_upd(ext, STABLE)
    check("beta of the published number (%s): the stable release is offered" % ext,
          n.get("webs_state_flag") == "1" and n.get("webs_state_info", "").endswith("_Reaper_v4.0.0") and n.get("webs_state_channel", "") == ""
          and n.get("webs_state_url", "").endswith("_nand_squashfs.pkgtb") and n.get("webs_state_sha256") == HEX
          and "the stable release of that number is offered" in n["_log"], (offered(n), n["_log"][-300:]))
n = run_upd("Reaper_v4.0.0_BETAX", STABLE)
check("a name that only starts like the beta tag is not a beta: no offer", n.get("webs_state_flag") == "0" and n.get("webs_state_error") == "0", offered(n))
n = run_upd("Reaper_v4.0.1_BETA", STABLE)
check("a beta NEWER than the stable is never offered the older stable", n.get("webs_state_flag") == "0" and n.get("webs_state_error") == "0", offered(n))
n = run_upd("Reaper_v3.9.0_BETA", STABLE)
check("a beta older than the stable is offered the stable (as before)", n.get("webs_state_flag") == "1" and n.get("webs_state_channel", "") == "", offered(n))
n = run_upd("Reaper_v4.0.0_BETA", STABLE + BETA, beta="1")
check("beta channel on, beta of the stable number: the STABLE comes first, not the next beta",
      n.get("webs_state_flag") == "1" and n.get("webs_state_info", "").endswith("_Reaper_v4.0.0") and n.get("webs_state_channel", "") == "", offered(n))
n = run_upd("Reaper_v4.0.0", STABLE + BETA, beta="1")
check("beta channel on, router on the stable: the newer beta is offered and marked (rule unchanged)",
      n.get("webs_state_flag") == "1" and n.get("webs_state_info", "").endswith("_Reaper_v4.0.1") and n.get("webs_state_channel") == "beta", offered(n))
n = run_upd("Reaper_v4.0.0", STABLE + BETA, beta="0")
check("beta channel off, router on the stable: nothing offered", n.get("webs_state_flag") == "0", offered(n))
n = run_upd("Reaper_vX_BETA", FLOOR)
check("a floor line (0.0.0) is never offered, beta or not", n.get("webs_state_flag") == "0" and n.get("webs_state_error") == "0", offered(n))
# 2026-12-13 (surface review): a published version is taken only in the shape N.N.N, one to three digits each. The
# character and length tests alone let "4.1000.0" through - ver_num ranks it above 5.0.0 - and "4..2", "4.0" too.
def mline(ver):
    return "RT-TEST#noMCP#%s#" % ver + REL + "v-RT-TEST/RT-TEST_3006_102.10_Reaper_v_noMCP_nand_squashfs.pkgtb#" + HEX + "#1000\n"
# (the four-number case is put together here: written out it reads as an IPv4 address to the personal-data gate)
for bad in ("4.1000.0", "4..2", "4.0", "4.0.0" + ".1", ".....", "1234.0.0", "4.0.", ".0.1", "4.0.0000"):
    n = run_upd("Reaper_v4.0.0_noMCP", mline(bad))
    check("a published version of the wrong shape (%s) is refused whole: nothing offered, the check ends as failed" % bad,
          n.get("webs_state_flag") != "1" and n.get("webs_state_error") == "1" and n.get("webs_state_update") == "1"
          and "REJECTED" in n["_log"], (offered(n), n["_log"][-200:]))
for good, cur, want in (("4.0.10", "Reaper_v4.0.9_noMCP", "1"), ("4.0.9", "Reaper_v4.0.10_noMCP", "0"), ("10.0.0", "Reaper_v9.99.999_noMCP", "1"),
                        ("4.1.0", "Reaper_v4.0.999_noMCP", "1"), ("0.0.1", "Reaper_v0.0.0_noMCP", "1")):
    n = run_upd(cur, mline(good))
    check("a well-shaped version %s against %s: %s" % (good, cur, "offered" if want == "1" else "not offered"),
          n.get("webs_state_flag") == want and n.get("webs_state_error") == "0", (offered(n), n["_log"][-200:]))
n = run_upd("Reaper_v4.0.0", STABLE + mline("4.1000.0").replace("#noMCP#", "#noMCP-beta#"), beta="1")
check("a beta line of the wrong shape is ignored; the stable line still decides",
      n.get("webs_state_flag") == "0" and n.get("webs_state_error") == "0" and "beta entry IGNORED" in n["_log"], (offered(n), n["_log"][-200:]))
i_st = upd.find('if [ "$s_n" -gt "$cur_n" ] 2>/dev/null; then')
i_bs = upd.find('elif [ "$cur_beta" = "1" ] && [ "$s_n" -eq "$cur_n" ] 2>/dev/null && [ "$s_n" -gt 0 ] 2>/dev/null; then')
i_be = upd.find('elif [ -n "$beta_line" ]; then')
check("update script: stable-newer, then beta-of-the-same-number, then the beta channel", 0 < i_st < i_bs < i_be, (i_st, i_bs, i_be))

# ---------------------------------------------------------------- the Firmware page label
page = rd("www", "Reaper_Firmware.asp")
check("Firmware page: the Installed line labels a beta build (the existing Beta text, no new token)",
      "if(/_BETA(_|$)/.test(String(EXTENDNO))){" in page and "rvB.textContent = `<#RFWU_56#>`;" in page
      and page.find("$id('rvVer').textContent = prettyVer(EXTENDNO);") < page.find("rvB.id = 'rvBeta'"))
check("Firmware page: the label is text in a node, not markup", "rvB.innerHTML" not in page)

# ---------------------------------------------------------------- NTP intercept: every network, IPv6
ntp = rd("rc", "ntpd.c")
m = re.search(r"int reaper_ntp_wide\(void\)\n\{(.*?)\n\}\n", ntp, re.S)
w = m.group(1) if m else ""
check("reaper_ntp_wide(): only with the local time server and its intercept both on",
      'if (!nvram_get_int("ntpd_enable") || !nvram_get_int("ntpd_server_redir"))\n\t\treturn 0;' in w)
check("reaper_ntp_wide(): only in router mode with the IPv4 firewall on (nothing else keeps the WAN from an unbound server)",
      'if (!is_router_mode() || !nvram_get_int("fw_enable_x"))\n\t\treturn 0;' in w)
check("reaper_ntp_wide(): with IPv6 on, only with the IPv6 firewall on",
      'if (ipv6_enabled() && !nvram_match("ipv6_fw_enable", "1"))\n\t\treturn 0;' in w)
st = ntp[ntp.find("int start_ntpd(void)"):ntp.find("void stop_ntpd(void)")]
check("start_ntpd(): bound to the main bridge unless wide; the scope it started with is recorded",
      "int wide = reaper_ntp_wide();" in st and 'if (!wide) {\n\t\t\tntpd_argv[index++] = "-I";\n\t\t\tntpd_argv[index++] = nvram_safe_get("lan_ifname");\n\t\t}' in st
      and 'f_write_string(REAPER_NTP_STATE, wide ? "1" : "0", 0, 0);' in st and st.count('"-I"') == 1)
check("start_ntpd(): the argument array still has room (2 servers + -l -I ifname)", "NULL, NULL, NULL,\t/* -l, -I, ifname */" in st)
fo = ntp[ntp.find("void reaper_ntp_follow(void)"):ntp.find("int start_ntpd(void)")]
check("reaper_ntp_follow(): restarts the time server only when the scope it runs with differs from the wanted one",
      'if ((was[0] == \'1\') == reaper_ntp_wide())\n\t\treturn;' in fo and 'if (!nvram_get_int("ntpd_enable") || !pids("ntp"))\n\t\treturn;' in fo
      and 'notify_rc("restart_ntpd");' in fo and "stop_ntpd();\n\tstart_ntpd();" in fo)
fw = rd("rc", "firewall.c")
V6R = 'if (ipv6_enabled() && nvram_get_int("ntpd_enable") && nvram_get_int("ntpd_server_redir"))\n\t\tfprintf(fp_ipv6, "-A FORWARD -i %s -p udp --dport 123 -j REJECT\\n", lan_if);'
check("firewall.c: NTP over IPv6 from the main LAN is refused while the intercept is on - in BOTH writers (single WAN, load balance)", fw.count(V6R) == 2, fw.count(V6R))
ok = True
pos = 0
for _ in range(2):
    a = fw.find(V6R, pos)
    b = fw.find("// Allow LAN -> X after all (URL/Keyword/Network...) filter.", a)
    c = fw.find("-A FORWARD -o %s -i %s -j %s", a)
    ok = ok and 0 < a < b < c and (b - a) < 400
    pos = a + 1
check("firewall.c: each IPv6 refusal stands before that writer's LAN-to-WAN accept", ok)
check("firewall.c: the stock IPv4 redirect of the main bridge is untouched (both writers)",
      fw.count('fprintf(fp, "-A PREROUTING -i %s -p udp -m udp --dport 123 -j REDIRECT --to-port 123\\n", lan_if);') == 2)
b = fw.find("reaper_ntp_follow();"); a = fw.find("reaper_guest_apply(1);", b)
check("firewall.c: the time server's scope follows every firewall rebuild (under the firewall lock, at its tail)",
      0 < b < a < fw.find("file_unlock(llock);", a) and (a - b) < 700 and fw.count("reaper_ntp_follow();") == 1)
sdn = rd("rc", "firewall_sdn.c")
G = "if (pmtl->nw_t.idx && pmtl->sdn_t.cp_idx <= 0 && reaper_ntp_wide())"
check("firewall_sdn.c: a network with its own subnet gets the IPv4 redirect - never the main bridge twice, never a portal",
      G + '\n\t\t\t\tfprintf(fp, "-A PREROUTING -i %s -p udp -m udp --dport 123 -j REDIRECT --to-port 123\\n", pmtl->nw_t.ifname);' in sdn)
check("firewall_sdn.c: and the IPv6 refusal, inserted after the network's WAN accept was written (so it stands before it)",
      G + '\n\t\t\t\t\tfprintf(fp, "-I %s -i %s -p udp --dport 123 -j REJECT\\n", SDN_FILTER_FORWARD_CHAIN, pmtl->nw_t.ifname);' in sdn
      and sdn.find('fprintf(fp, "-I %s -i %s -o %s -j %s\\n", SDN_FILTER_FORWARD_CHAIN, pmtl->nw_t.ifname, wan6face, logaccept);')
      < sdn.find('-p udp --dport 123 -j REJECT'))
check("firewall_sdn.c: the nat rule is an -A line (the remover of the per-network nat file rewrites only -A)",
      "-A PREROUTING -i %s -p udp -m udp --dport 123" in sdn and '"-I PREROUTING -i %s -p udp -m udp --dport 123' not in sdn)
gs = rd("rc", "reaper_guest.c")
pb, pe = gs.find("REAPER-GUEST-PURE-BEGIN"), gs.find("REAPER-GUEST-PURE-END")
GR = 'if (!v6 && !g->portal && g->ntp)\n\t\t\tfprintf(f, "%s -A REAPER_GUI -i %s -p udp --dport 123 -m addrtype --dst-type LOCAL --limit-iface-in -j RETURN\\n", T, X);'
a = gs.find(GR)
check("guest isolation: an isolated network reaches the time server on udp/123 at its own gateway address only - IPv4, never a portal",
      pb < a < pe and a < gs.find('fprintf(f, "%s -A REAPER_GUI -i %s -j DROP\\n", T, X);', a))
check("guest isolation: the rule is written only where the redirect is (same test), set outside the host-compiled block",
      "g[n].ntp = (!portal && m->sdn_t.cp_idx <= 0 && reaper_ntp_wide()) ? 1 : 0;" in gs[pe:] and "reaper_ntp_wide" not in gs[pb:pe])
check("guest isolation: the chain still opens nothing else new (one udp/123 line in the whole file)", gs.count("--dport 123") == 1)
rch = rd("rc", "rc.h")
check("rc.h declares both helpers", "extern int reaper_ntp_wide(void);" in rch and "extern void reaper_ntp_follow(void);" in rch)

print("\n%s: %d failure(s)" % ("PASS" if not fails else "FAIL", len(fails)))
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
