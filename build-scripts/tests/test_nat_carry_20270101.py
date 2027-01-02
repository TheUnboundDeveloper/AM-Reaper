#!/usr/bin/env python3
"""The Reaper address-translation rules stay in force while the stock code replaces that table (REAPER-NAT-CARRY, 2027-01-01).

WHY. Three places load a whole nat table with a flushing restore: start_nat_rules(), stop_nat_rules() (the WAN-down
redirect page) and the IPv6 DNS Director load. Gatekeeper's redirect chain for held devices, the guests' DNS redirect and
the rules engine's nat chains went with the old table and came back with a put-back step afterwards: measured on a router,
30 to 50 ms without Gatekeeper's chain at every firewall restart (a held device's DNS reached the real resolver). The
filter table has had the cure since 2026-11-30 (REAPER-FW-CARRY); this is the same for nat.

WHAT IT DOES. Lifts the helper script out of rc/firewall.c and runs it with a stand-in for the save tool, then loads the
file it writes into the netfilter model of test_batchB_2026_11_05.py (a flushing restore, as rc does): every live chain
of the pattern is there with its rules; the jumps out of PREROUTING head that chain in the order they had; a jump out of
POSTROUTING ends it; every stock line is kept in order; a chain outside the pattern is not carried, nor a rule that
jumps to one; nothing to carry, a file that is not a nat table and a save tool that fails each leave the plain load to
the caller. The same output under the router's BusyBox awk when its file system is staged. Source pins for the three
call sites and the rule "a layer only while it is on".
Exit 0 pass, 1 fail, 77 skipped (no router source tree, or no dash / awk on this host)."""
import ast, json, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "firewall.c")):
    print("SKIP: no router source tree (argv[1] or REAPER_ROUTER_SRC)"); sys.exit(77)
SH = shutil.which("dash") or shutil.which("sh")
if not SH or not shutil.which("awk"):
    print("SKIP: need a POSIX shell and awk"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:700] if detail else ""))
def rd(rel):
    return open(os.path.join(SRC, rel), encoding="utf-8", errors="surrogateescape").read()
def c_strings(t):
    return "".join(bytes(m, "utf-8").decode("unicode_escape") for m in re.findall(r'"((?:[^"\\]|\\.)*)"', t))

fc, sv, rh = rd("rc/firewall.c"), rd("rc/services.c"), rd("rc/rc.h")
a = fc.find("static const char reaper_nat_carry_sh[] ="); b = fc.find("int reaper_nat_carry_restore(", a)
script = c_strings(fc[a:b]) if 0 < a < b else ""
check("the carry script for the nat table is in the source", script.startswith("#!/bin/sh\n# REAPER-NAT-CARRY"), script[:80])
fn = fc[b:fc.find("\n}\n", b)] if b > 0 else ""
check("a layer is carried only while it is on and has the script a later step runs",
      all(x in fn for x in ('nvram_match("gk_enable", "1") && f_exists("/tmp/gk/apply.sh")', '"|REAPER_GKN"',
                            'nvram_match("reaper_fw_enable", "1")', '"|REAPER_FWN|REAPER_FWHC|REAPER_FWM"', 'f_exists("/tmp/rguest/apply.sh")'))
      and "if (!pat[0])\n\t\treturn 1;" in fn)
check("a refused load is tried three times, then left to the caller with one log line; the return says who loads",
      "for (t = 0; t < 3; t++) {" in fn and "return ret ? 1 : 0;" in fn and "loaded without them" in fn)
check("two callers at once (rc and wanduck) cannot read each other's files: the work files carry the process id, the script is put in place by a rename",
      'snprintf(tmp, sizeof(tmp), REAPER_TMPDIR "/natcarry.sh.%d", (int)getpid());' in fn and 'rename(tmp, REAPER_TMPDIR "/natcarry.sh")' in fn
      and 'snprintf(out, sizeof(out), REAPER_TMPDIR "/natcarry.%s.%d", v6 ? "6" : "4", (int)getpid());' in fn
      and 'fopen(REAPER_TMPDIR "/natcarry.sh", "w")' not in fn and fn.index("rename(tmp,") < fn.index("for (t = 0; t < 3; t++) {"))
# third review 2027-01-01 (A3-1): the filter carry this one was made from had the same fixed names, and the interim table is
# loaded outside the firewall lock
_fa = fc.find("int reaper_fw_carry_restore(const char *bin, const char *path)\n{"); _ff = fc[_fa:fc.find("\n}\n", _fa)] if _fa > 0 else ""
check("the filter carry likewise: work files with the process id, the script put in place by a rename",
      'snprintf(tmp, sizeof(tmp), REAPER_TMPDIR "/fwcarry.sh.%d", (int)getpid());' in _ff and 'rename(tmp, REAPER_TMPDIR "/fwcarry.sh")' in _ff
      and 'snprintf(out, sizeof(out), REAPER_TMPDIR "/fwcarry.%s.%d", v6 ? "6" : "4", (int)getpid());' in _ff
      and 'fopen(REAPER_TMPDIR "/fwcarry.sh", "w")' not in _ff and 'eval("sh", REAPER_TMPDIR "/fwcarry.sh",' in _ff)
check("the three loads that replace a whole nat table go through it, each with the plain load behind it",
      'if (reaper_nat_carry_restore("iptables-restore", NAT_RULES) == 0) {\n\t\tret = 0;\n\t\tretry = 1;\n\t} else\n\tfor (retry = 1; (ret = eval("iptables-restore", NAT_RULES)) != 0 && retry < 5; retry++)' in sv
      and 'ret = reaper_nat_carry_restore("iptables-restore", REDIRECT_RULES) ? eval("iptables-restore", REDIRECT_RULES) : 0;' in sv
      and fc.count('if (reaper_nat_carry_restore("ip6tables-restore", "/tmp/nat_rules_ipv6.dnsfilter"))') == 2
      and fc.count('eval("ip6tables-restore", "/tmp/nat_rules_ipv6.dnsfilter");') == 2
      and "extern int reaper_nat_carry_restore(const char *bin, const char *path);" in rh)
i = sv.find("int start_nat_rules(void)")
check("the put-back steps stay behind the load (they find their chains in place after a carried one)",
      i > 0 and sv.find("reaper_nat_carry_restore(", i) < sv.find("reaper_guest_nat_reassert();", i) < sv.find("reaper_fw_nat_reassert();", i)
      < sv.find("gk_nat_reassert();", i) < sv.find("reaper_nat_head();", i))

LIVE = """# Generated by iptables-save
*nat
:PREROUTING ACCEPT [0:0]
:INPUT ACCEPT [0:0]
:OUTPUT ACCEPT [0:0]
:POSTROUTING ACCEPT [0:0]
:DNSFILTER - [0:0]
:REAPER_FWHC - [0:0]
:REAPER_FWM - [0:0]
:REAPER_FWN - [0:0]
:REAPER_GKN - [0:0]
:REAPER_GUN - [0:0]
:REAPER_OLD - [0:0]
:VSERVER - [0:0]
-A PREROUTING -j REAPER_GUN
-A PREROUTING -i br52 -j REAPER_GKN
-A PREROUTING -i br0 -j REAPER_GKN
-A PREROUTING -j REAPER_FWN
-A PREROUTING -d 203.0.113.5/32 -j VSERVER
-A PREROUTING -j REAPER_OLD
-A POSTROUTING -o eth0 -j MASQUERADE
-A POSTROUTING -j REAPER_FWM
-A REAPER_FWHC -j RETURN
-A REAPER_FWM -s 192.168.50.0/24 -d 192.168.50.20/32 -p tcp -m tcp --dport 443 -j MASQUERADE
-A REAPER_FWN -d 203.0.113.5/32 -p tcp -m tcp --dport 8443 -j REAPER_FWHC
-A REAPER_FWN -p tcp -m tcp --dport 8443 -m comment --comment "a note" -j DNAT --to-destination 192.168.50.20:443
-A REAPER_FWN -p tcp -m tcp --dport 81 -j REAPER_OLD
-A REAPER_GKN -i br0 -m mac --mac-source 02:11:22:33:44:55 -j RETURN
-A REAPER_GKN -p udp -m udp --dport 53 -j REDIRECT --to-ports 5300
-A REAPER_GKN -p tcp -m tcp --dport 80 -j DNAT --to-destination 192.168.50.1:80
-A REAPER_GUN -i tun22 -p udp -m udp --dport 53 -j REDIRECT --to-ports 53
-A REAPER_OLD -j RETURN
-A VSERVER -j RETURN
COMMIT
"""
STOCK = """*nat
:PREROUTING ACCEPT [0:0]
:POSTROUTING ACCEPT [0:0]
:OUTPUT ACCEPT [0:0]
:VSERVER - [0:0]
:DNSFILTER - [0:0]
-A PREROUTING -d 203.0.113.5/32 -j VSERVER
-A PREROUTING -i br+ -p udp -m udp --dport 53 -j DNSFILTER
-A POSTROUTING -o eth0 -j MASQUERADE
COMMIT
"""
STOCK6 = "*nat\n:DNSFILTER - [0:0]\n-A DNSFILTER -j RETURN\nCOMMIT\n"
ALL = "REAPER_GKN|REAPER_FWN|REAPER_FWHC|REAPER_FWM|REAPER_GUN"

# the netfilter model of the batch B test: its restore loads what the script writes
MOD = {}
bb = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_batchB_2026_11_05.py")
if os.path.isfile(bb):
    for node in ast.parse(open(bb, encoding="utf-8").read()).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "NFMODEL":
            MOD["NFMODEL"] = ast.literal_eval(node.value)
NF = {"__name__": "nfmodel"}
if MOD:
    exec(MOD["NFMODEL"], NF)
check("the netfilter model is read out of test_batchB_2026_11_05.py", "ipt_restore" in NF)

def load(text):
    """a flushing restore of `text` into an empty table, as rc loads the file: the nat chains -> rule lists"""
    st = NF["fresh_state"]()
    try:
        NF["ipt_restore"]({}, st, "4", [], text)
    except NF["Err"] as e:
        return None, str(e)
    return {c: [" ".join(r) for r in v["rules"]] for c, v in st["ipt"]["4"]["nat"].items()}, ""

FS = os.path.normpath(os.path.join(SRC, "..", "..", "src-rt-5.04behnd.4916", "targets", "96813GW", "fs"))
QEMU = shutil.which("qemu-arm-static")
if script and "ipt_restore" in NF:
    with tempfile.TemporaryDirectory() as td:
        bins = {"host": None}
        if QEMU and os.path.isfile(FS + "/bin/busybox"):
            d = os.path.join(td, "bbawk"); os.makedirs(d)
            open(d + "/awk", "w").write('#!/bin/sh\nexec %s -L %s %s/bin/busybox awk "$@"\n' % (QEMU, FS, FS)); os.chmod(d + "/awk", 0o755)
            bins["router"] = d
        sp = os.path.join(td, "carry.sh"); open(sp, "w", newline="\n").write(script)
        def carry(live, stock, pat, name, which="host", save_ok=True):
            tool = os.path.join(td, "save_" + name)
            open(tool, "w").write('#!/bin/sh\n%s\n' % ("cat <<'EOT'\n" + live + "EOT" if save_ok else "exit 1")); os.chmod(tool, 0o755)
            sf = os.path.join(td, "stock_" + name); open(sf, "w", newline="\n").write(stock)
            out = os.path.join(td, "out_" + name)
            env = dict(os.environ)
            if bins.get(which): env["PATH"] = bins[which] + os.pathsep + env.get("PATH", "")
            r = subprocess.run([SH, sp, tool, sf, out, pat], capture_output=True, text=True, env=env)
            return r.returncode, (open(out).read() if os.path.exists(out) else None), r.stderr, os.path.exists(out + ".live")
        rc, out, err, left = carry(LIVE, STOCK, ALL, "a")
        L = (out or "").split("\n")
        check("the script runs and writes the table; its work file is gone", rc == 0 and out and out.startswith("*nat\n") and not left, (rc, err))
        check("the live chains are declared right after *nat, each once; a chain the stock file has is not declared twice",
              L[1:6] == [":REAPER_FWHC - [0:0]", ":REAPER_FWM - [0:0]", ":REAPER_FWN - [0:0]", ":REAPER_GKN - [0:0]", ":REAPER_GUN - [0:0]"]
              and (out or "").count(":VSERVER - [0:0]") == 1 and ":REAPER_OLD" not in (out or ""), L[:8])
        sl_ = STOCK.split("\n")
        check("every stock line is kept, in order", [l for l in L if l in sl_] == sl_[:-1] + [""] or [l for l in L if l and l in sl_] == [l for l in sl_ if l], L)
        tab, e = load(out or "")
        check("the file loads as one table (a flushing restore, as rc runs it)", tab is not None, e)
        if tab:
            check("the jumps out of PREROUTING head the chain in the order they had: guest, Gatekeeper per bridge, the engine; the stock rules follow",
                  tab["PREROUTING"] == ["-j REAPER_GUN", "-i br52 -j REAPER_GKN", "-i br0 -j REAPER_GKN", "-j REAPER_FWN",
                                        "-d 203.0.113.5/32 -j VSERVER", "-i br+ -p udp -m udp --dport 53 -j DNSFILTER"], tab["PREROUTING"])
            check("the engine's return path still ends POSTROUTING", tab["POSTROUTING"] == ["-o eth0 -j MASQUERADE", "-j REAPER_FWM"], tab["POSTROUTING"])
            check("Gatekeeper's chain holds its three rules, the sinkhole redirect among them",
                  tab.get("REAPER_GKN") == ["-i br0 -m mac --mac-source 02:11:22:33:44:55 -j RETURN", "-p udp -m udp --dport 53 -j REDIRECT --to-ports 5300",
                                            "-p tcp -m tcp --dport 80 -j DNAT --to-destination 192.168.50.1:80"], tab.get("REAPER_GKN"))
            check("the guests' redirect and the engine's chains hold their rules; a rule that jumps to a chain outside the pattern is left out",
                  tab.get("REAPER_GUN") == ["-i tun22 -p udp -m udp --dport 53 -j REDIRECT --to-ports 53"] and len(tab.get("REAPER_FWN", [])) == 2
                  and not [r for r in tab.get("REAPER_FWN", []) if "REAPER_OLD" in r] and tab.get("REAPER_FWHC") == ["-j RETURN"] and len(tab.get("REAPER_FWM", [])) == 1
                  and "REAPER_OLD" not in tab, (tab.get("REAPER_FWN"), sorted(tab)))
        rc2, out2, err2, _ = carry(LIVE, STOCK, "REAPER_GKN", "b")
        tab2, e2 = load(out2 or "")
        check("only Gatekeeper on: its chain and its two jumps are carried, nothing of the other layers",
              rc2 == 0 and tab2 is not None and tab2["PREROUTING"][:2] == ["-i br52 -j REAPER_GKN", "-i br0 -j REAPER_GKN"]
              and not [c for c in tab2 if c.startswith("REAPER_") and c != "REAPER_GKN"] and tab2["POSTROUTING"] == ["-o eth0 -j MASQUERADE"], (rc2, e2, tab2 and sorted(tab2)))
        rc3, out3, _, left3 = carry(STOCK, STOCK, ALL, "c")
        check("nothing of ours is live (a first load): exit 3, no file - the caller loads the plain file", rc3 == 3 and out3 is None and not left3, (rc3, out3))
        rc4, out4, _, _ = carry(LIVE, STOCK.replace("*nat", "*filter"), ALL, "d")
        check("a file that is not a nat table: exit 4, no file", rc4 == 4 and out4 is None, (rc4, out4))
        rc5, out5, _, _ = carry(LIVE, STOCK, ALL, "e", save_ok=False)
        check("the save tool fails: exit 1, no file", rc5 == 1 and out5 is None, (rc5, out5))
        rc6, out6, _, _ = carry(LIVE, STOCK6, "REAPER_GKN", "f")
        tab6, e6 = load(out6 or "")
        check("the IPv6 DNS Director load (a file with one chain of its own): Gatekeeper's chain and jumps ride in it",
              rc6 == 0 and tab6 is not None and tab6["PREROUTING"] == ["-i br52 -j REAPER_GKN", "-i br0 -j REAPER_GKN"] and len(tab6.get("REAPER_GKN", [])) == 3
              and tab6.get("DNSFILTER") == ["-j RETURN"], (rc6, e6, tab6))
        if "router" in bins:
            same = all(carry(lv, stk, pat, "r%d" % k, which="router")[:2] == carry(lv, stk, pat, "h%d" % k)[:2]
                       for k, (lv, stk, pat) in enumerate(((LIVE, STOCK, ALL), (LIVE, STOCK, "REAPER_GKN"), (STOCK, STOCK, ALL), (LIVE, STOCK6, "REAPER_GKN"))))
            check("the router's own BusyBox awk writes the same files (and the same exit codes) as this host's", same)
        else:
            print("note: no staged router file system or no qemu - the BusyBox awk comparison was left out")

print("\n%d failure(s)" % len(fails) if fails else "\nall checks passed")
if fails:
    print("\n".join(fails)); sys.exit(1)
