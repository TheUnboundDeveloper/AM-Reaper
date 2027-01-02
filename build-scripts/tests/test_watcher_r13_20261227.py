#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Three watcher items of review 2026-12-20, built 2026-12-27 for test image _r13.

1. REAPER-WATCH-3D-ONEDUMP (P-04, the rest). rwatch 3d - the check that Warden's drop chains still end in DROP and
   that Reaper's front chains are still first in INPUT / FORWARD / OUTPUT - started two iptables for each chain and
   family, each a full fetch of the filter table. It now takes ONE dump per family and reads every chain out of it.
   This is a security check, so the proof is a comparison: the loop as it was (kept below, word for word) and the
   loop as rc generates it now are run over the same tables through a stand-in iptables, and must say the same
   about every one of them - including look-alike chain names, a missing chain, a missing jump and a failed dump.
2. REAPER-AIMESH-TICKSKIP (G-P4 / P-22). The tick runs reaper_aimesh_sync -t: the refill of the shared node set is
   left out when the list is the one the set was filled from and the set holds that many entries. Only the refill.
3. REAPER-V6N-ONDEMAND (H-P15, the rest). The IPv6 names daemon is started only with its switch, IPv6 and router
   mode on, and leaves when one of them goes; start_ipv6 starts it again; the keeper wants it only while marked.

Exit 0 pass, 1 fail, 77 skipped (no source tree, or no shell).
"""
import os, re, shutil, subprocess, sys

def skip(m): print("SKIP: " + m); sys.exit(77)
src = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not src or not os.path.isfile(os.path.join(src, "rc", "rwatch.c")):
    skip("no router source tree (pass release/src/router as argv[1] or REAPER_ROUTER_SRC)")
SH = "/bin/sh" if os.path.exists("/bin/sh") else shutil.which("sh")
if not SH: skip("no /bin/sh")
def read(p):
    with open(os.path.join(src, p), encoding="utf-8", errors="replace") as f: return f.read()
fails = []
def check(what, ok, got=None):
    print(("ok   " if ok else "FAIL ") + what + ("" if ok or got is None else "\n     got: %r" % (got,)))
    if not ok: fails.append(what)

# ---------------------------------------------------------------- lifting (the method of test_front_narrow.py)
def macros_of(header):
    m = {}
    for line in header.splitlines():
        mm = re.match(r'\s*#define\s+([A-Za-z_][A-Za-z0-9_]*)\s+(.*)$', line)
        if not mm: continue
        parts = re.findall(r'"((?:[^"\\]|\\.)*)"|([A-Za-z_][A-Za-z0-9_]*)', mm.group(2))
        if not parts or not any(s for s, _ in parts): continue
        val, good = "", True
        for s, ident in parts:
            if ident:
                if ident in m: val += m[ident]
                else: good = False; break
            else: val += s
        if good: m[mm.group(1)] = val
    return m
def c_unescape(s):
    out, i = [], 0
    tab = {"n": "\n", "t": "\t", '"': '"', "\\": "\\", "'": "'", "?": "?", "a": "\a", "r": "\r"}
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s): out.append(tab.get(s[i + 1], "\\" + s[i + 1])); i += 2
        else: out.append(s[i]); i += 1
    return "".join(out)
def lifted(csrc, needle, macros):
    at = csrc.find(needle); start = csrc.rfind("fputs(", 0, at); end = csrc.find(", f);", at)
    if at < 0 or start < 0 or end < 0: print("FAIL: cannot frame the script around %r" % needle); sys.exit(1)
    text = ""
    for m in re.finditer(r'"((?:[^"\\]|\\.)*)"|(/\*.*?\*/)|([A-Za-z_][A-Za-z0-9_]*)', csrc[start + 6:end], re.S):
        if m.group(1) is not None: text += c_unescape(m.group(1))
        elif m.group(3) is not None: text += c_unescape(macros.get(m.group(3), ""))
    return text
rw_c = read("rc/rwatch.c")
sh = lifted(rw_c, "FCNARROW='", macros_of(read("rc/reaper_hook.h")))
def cut(text, a, b, what):
    i = text.find(a); j = text.find(b, i + len(a)) if i >= 0 else -1
    if i < 0 or j < 0: print("FAIL: %s not found in the generated script" % what); sys.exit(1)
    return text[i:j + len(b)]
helpers = cut(sh, 'CHRULES=""; CHRN=0\n', "\n}\nfor T in iptables ip6tables; do\n", "the 3d helpers")[:-len("for T in iptables ip6tables; do\n")]
new_loop = cut(sh, "for T in iptables ip6tables; do\n  _fd=", "\ndone\n", "the 3d loop")

# the loop as it was up to test image _r12 (rc/rwatch.c at canon ee2e87a0fd4 plus the uncommitted v4.2.2 work)
OLD_LOOP = r'''for T in iptables ip6tables; do
  for C in RW_DROP RW_ODROP RW_SDROP; do
    $T -nL "$C" >/dev/null 2>&1 || continue
    _cs=$($T -S "$C" 2>/dev/null)
    case "$(echo "$_cs" | tail -1)" in
      "-A $C -j DROP") ;;
      *) FAIL="$FAIL chain-tail:$T/$C" ;;
    esac
    echo "$_cs" | grep -qE -- '-j (ACCEPT|RETURN)$' && CRIT="$CRIT chain-disarmed:$T/$C"
  done
  for HP in INPUT:REAPER_HOOK FORWARD:REAPER_HOOK_F OUTPUT:REAPER_HOOK_O; do
    H="${HP%%:*}"; C="${HP##*:}"
    case "$H" in FORWARD) _n="$FCNARROW_F";; *) _n="$FCNARROW";; esac
    $T -nL "$C" >/dev/null 2>&1 || continue
    _hs=$($T -S "$H" 2>/dev/null)
    _hn=$(echo "$_hs" | grep -n -- "-j $C$" | head -1 | cut -d: -f1)
    if [ -z "$_hn" ]; then CHDRIFT="$CHDRIFT $T/$H:unhooked"; continue; fi
    [ "$_hn" = 2 ] && continue
    _bad=""; _tol=""; _i=2
    while [ "$_i" -lt "$_hn" ]; do
      _r=$(echo "$_hs" | sed -n "${_i}p"); _i=$((_i+1))
      [ -n "$_r" ] || continue
      _tg=$(printf '%s' "$_r" | sed -n 's/.* -[jg] \([A-Za-z0-9_.-]*\).*/\1/p')
      if [ -z "$_tg" ]; then _bad="$_bad unparsed"; _fc_rule "$T" "$_r"; continue; fi
      case " $FEX " in *" $_tg "*) _tol="$_tol $_tg(declared)"; continue ;; esac
      case "$_tg" in
        ACCEPT|RETURN)
          _nr=0; case "$_r" in *' ! '*) ;; *) printf '%s' "$_r" | grep -qE -- "$_n" && _nr=1;; esac
          if [ "$_nr" = 1 ]; then _tol="$_tol $_tg(narrow)";
          else _bad="$_bad $_tg"; _fc_rule "$T" "$_r"; fi ;;
        DROP|REJECT|LOG|MARK|CONNMARK|TCPMSS) _tol="$_tol $_tg(terminal)" ;;
        *) if _fc_narrow "$T" "$_tg" "$_n"; then _tol="$_tol $_tg(narrow)";
           else _bad="$_bad $_tg"; _fc_rule "$T" "$_r"; fi ;;
      esac
    done
    if [ -n "$_bad" ]; then CHDRIFT="$CHDRIFT $T/$H:pos$((_hn-1))[$(echo $_bad)]"
    else FCTOL="$FCTOL $T/$H[$(echo $_tol)]"; fi
  done
done
'''
# the two loops differ in exactly the lines the change names: nothing else of the check moved
def body(t): return [l for l in t.splitlines()]
o, nw = body(OLD_LOOP), body(new_loop)
only_old = [l for l in o if l not in nw]; only_new = [l for l in nw if l not in o]
check("3d: the new loop differs from the old one in the dump and the three chain reads only",
      only_old == ['    $T -nL "$C" >/dev/null 2>&1 || continue', '    _cs=$($T -S "$C" 2>/dev/null)', '    $T -nL "$C" >/dev/null 2>&1 || continue', '    _hs=$($T -S "$H" 2>/dev/null)']
      and only_new == ['  _fd=$($T -S 2>/dev/null)', '    _cs=$(echo "$_fd" | grep -e "^-N $C\\$" -e "^-A $C ")', '    [ -n "$_cs" ] || continue',
                       '    echo "$_fd" | grep -qx -- "-N $C" || continue', '    _hs=$(echo "$_fd" | grep -- "^-[PA] $H ")'], (only_old, only_new))
check("3d: the loop starts one iptables per family (the narrowness test of a user chain ahead of the jump aside)",
      new_loop.count("$T -") == 1 and "-nL" not in new_loop, new_loop.count("$T -"))

# a stand-in iptables: the table of each family is one -S dump in the environment (empty = the command fails)
FAKE = r'''
_fake() { _ff=$1; shift; eval "_fdump=\$FXD_$_ff"; echo "$_ff $*" >> "$CALLS"
  [ -n "$_fdump" ] || return 1
  case "$1" in
    -S) if [ -z "$2" ]; then printf '%s\n' "$_fdump"; return 0; fi
        printf '%s\n' "$_fdump" | grep -q -e "^-N $2\$" -e "^-P $2 " || return 1
        printf '%s\n' "$_fdump" | grep -e "^-P $2 " -e "^-N $2\$" -e "^-A $2 ";;
    -nL) printf '%s\n' "$_fdump" | grep -q -e "^-N $2\$" -e "^-P $2 ";;
    *) return 1;;
  esac; }
iptables() { _fake iptables "$@"; }
ip6tables() { _fake ip6tables "$@"; }
FAIL=""; CRIT=""; CHDRIFT=""; FCTOL=""; FEX="$FXFEX"
'''
TAIL = '\necho "FAIL=$FAIL"; echo "CRIT=$CRIT"; echo "DRIFT=$CHDRIFT"; echo "TOL=$FCTOL"; echo "RULES=$CHRULES"\n'
import tempfile
td = tempfile.mkdtemp(prefix="r13w_")
def run(shell, loop, v4, v6, fex=""):
    calls = os.path.join(td, "calls")
    if os.path.exists(calls): os.remove(calls)
    e = dict(os.environ); e.update({"FXD_iptables": v4, "FXD_ip6tables": v6, "FXFEX": fex, "CALLS": calls})
    p = subprocess.run(shell + ["-c", FAKE + helpers + loop + TAIL], capture_output=True, text=True, env=e, timeout=60)
    n = len(open(calls).read().splitlines()) if os.path.exists(calls) else 0
    return p.stdout + ("STDERR " + p.stderr if p.stderr.strip() else ""), n

POL = "-P INPUT ACCEPT\n-P FORWARD DROP\n-P OUTPUT ACCEPT"
HK = "-N REAPER_HOOK\n-N REAPER_HOOK_F\n-N REAPER_HOOK_O"
WD = "-N RW_DROP\n-N RW_ODROP\n-N RW_SDROP"
WR = ("-A RW_DROP -m limit --limit 5/min -j LOG --log-prefix \"RW \"\n-A RW_DROP -j DROP\n"
      "-A RW_ODROP -m set --match-set rw_nolog src -j DROP\n-A RW_ODROP -j LOG\n-A RW_ODROP -m set --match-set rw_noalert src -j DROP\n-A RW_ODROP -j DROP\n-A RW_SDROP -j DROP")
JMP = "-A INPUT -j REAPER_HOOK\n-A INPUT -i lo -j ACCEPT\n-A FORWARD -j REAPER_HOOK_F\n-A FORWARD -m state --state RELATED,ESTABLISHED -j ACCEPT\n-A OUTPUT -j REAPER_HOOK_O"
def tbl(*parts): return "\n".join(parts)
GOOD = tbl(POL, HK, WD, JMP, WR)
DNSV = "-A REAPER_DNSV -d 10.20.0.98/32 -p udp -m udp --dport 53 -j ACCEPT"
cases = [
    ("everything in place", GOOD, GOOD, ""),
    ("no Warden chains, no front chains (every feature off)", tbl(POL, "-A INPUT -i lo -j ACCEPT"), POL, ""),
    ("a Warden chain with no rule at all", tbl(POL, HK, WD, JMP, WR.replace("-A RW_SDROP -j DROP", "")), GOOD, ""),
    ("a Warden chain that no longer ends in DROP", tbl(POL, HK, WD, JMP, WR + "\n-A RW_DROP -j LOG"), GOOD, ""),
    ("a Warden chain with an ACCEPT put into it", tbl(POL, HK, WD, JMP, "-A RW_ODROP -s 10.0.0.9/32 -j ACCEPT\n" + WR), GOOD, ""),
    ("a Warden chain with a RETURN put into it (IPv6 only)", GOOD, tbl(POL, HK, WD, JMP, "-A RW_SDROP -j RETURN\n" + WR), ""),
    ("a front chain that does not exist is skipped", tbl(POL, "-N REAPER_HOOK\n-N REAPER_HOOK_O", WD, JMP.replace("-A FORWARD -j REAPER_HOOK_F\n", ""), WR), GOOD, ""),
    ("the FORWARD jump is gone", tbl(POL, HK, WD, JMP.replace("-A FORWARD -j REAPER_HOOK_F\n", ""), WR), GOOD, ""),
    ("the OUTPUT jump is gone in IPv6 only", GOOD, tbl(POL, HK, WD, JMP.replace("\n-A OUTPUT -j REAPER_HOOK_O", ""), WR), ""),
    ("a narrowed ACCEPT ahead of the INPUT jump (the lab daemon) is tolerated", tbl(POL, HK, WD, "-A INPUT -i br0 -p tcp -m tcp --dport 5219 -j ACCEPT\n" + JMP, WR), GOOD, ""),
    ("a blanket ACCEPT ahead of the FORWARD jump is drift", tbl(POL, HK, WD, "-A FORWARD -i tailscale0 -j ACCEPT\n-A FORWARD -o tailscale0 -j ACCEPT\n" + JMP, WR), GOOD, ""),
    ("a narrow user chain and a DROP ahead of the FORWARD jump", tbl(POL, HK, "-N REAPER_DNSV", WD, "-A FORWARD -j REAPER_DNSV\n-A FORWARD -s 5.6.7.8/32 -j DROP\n" + JMP, WR, DNSV), GOOD, ""),
    ("a broad user chain ahead of the INPUT jump", tbl(POL, HK, "-N Wide", WD, "-A INPUT -j Wide\n" + JMP, WR, "-A Wide -m set --match-set Trusted src -j ACCEPT"), GOOD, ""),
    ("the same broad chain, declared in the exemption file", tbl(POL, HK, "-N Wide", WD, "-A INPUT -j Wide\n" + JMP, WR, "-A Wide -m set --match-set Trusted src -j ACCEPT"), GOOD, "Wide"),
    ("a user chain ahead that does not exist counts as broad", tbl(POL, HK, WD, "-A OUTPUT -j Ghost\n" + JMP, WR), GOOD, ""),
    ("look-alike names: RW_DROPX with an ACCEPT, REAPER_HOOK_FX, INPUT_X jumping to the hook",
     tbl(POL, HK, "-N RW_DROPX\n-N REAPER_HOOK_FX\n-N INPUT_X", WD, JMP, WR, "-A RW_DROPX -j ACCEPT\n-A INPUT_X -j REAPER_HOOK\n-A REAPER_HOOK_FX -j ACCEPT"), GOOD, ""),
    ("only a look-alike chain jumps to the hook: INPUT itself is unhooked",
     tbl(POL, HK, "-N INPUT_X", WD, JMP.replace("-A INPUT -j REAPER_HOOK\n", ""), WR, "-A INPUT_X -j REAPER_HOOK"), GOOD, ""),
    ("only the look-alike RW_DROPX exists: no Warden chain is judged", tbl(POL, HK, "-N RW_DROPX", JMP, "-A RW_DROPX -j ACCEPT"), GOOD, ""),
    ("a rule of another chain names the hook chain as a set or comment, not a jump", tbl(POL, HK, WD, JMP.replace("-A OUTPUT -j REAPER_HOOK_O", "-A OUTPUT -m comment --comment \"-j REAPER_HOOK_O\" -j DROP"), WR), GOOD, ""),
    ("the IPv6 dump fails (the table is locked): IPv4 is judged, IPv6 skipped", tbl(POL, HK, WD, JMP, WR + "\n-A RW_DROP -j LOG"), "", ""),
    ("both dumps fail", "", "", ""),
]
shells = [("sh", [SH])]
bb = shutil.which("busybox")
if bb and subprocess.run([bb, "ash", "-c", "exit 0"]).returncode == 0: shells.append(("busybox ash", [bb, "ash"]))
EXPECT = {  # what the check must say, in its own words (the comparison alone would pass two loops that are both blind)
    "everything in place": ("", "", ""),
    "a Warden chain with no rule at all": (" chain-tail:iptables/RW_SDROP", "", ""),
    "a Warden chain that no longer ends in DROP": (" chain-tail:iptables/RW_DROP", "", ""),
    "a Warden chain with an ACCEPT put into it": ("", " chain-disarmed:iptables/RW_ODROP", ""),
    "a Warden chain with a RETURN put into it (IPv6 only)": ("", " chain-disarmed:ip6tables/RW_SDROP", ""),
    "the FORWARD jump is gone": ("", "", " iptables/FORWARD:unhooked"),
    "the OUTPUT jump is gone in IPv6 only": ("", "", " ip6tables/OUTPUT:unhooked"),
    "a blanket ACCEPT ahead of the FORWARD jump is drift": ("", "", " iptables/FORWARD:pos3[ACCEPT ACCEPT]"),
    "a broad user chain ahead of the INPUT jump": ("", "", " iptables/INPUT:pos2[Wide]"),
    "a user chain ahead that does not exist counts as broad": ("", "", " iptables/OUTPUT:pos2[Ghost]"),
    "only a look-alike chain jumps to the hook: INPUT itself is unhooked": ("", "", " iptables/INPUT:unhooked"),
    "look-alike names: RW_DROPX with an ACCEPT, REAPER_HOOK_FX, INPUT_X jumping to the hook": ("", "", ""),
    "only the look-alike RW_DROPX exists: no Warden chain is judged": ("", "", ""),
    "the IPv6 dump fails (the table is locked): IPv4 is judged, IPv6 skipped": (" chain-tail:iptables/RW_DROP", "", ""),
    "both dumps fail": ("", "", ""),
}
try:
    for label, shell in shells:
        diff, wrong, starts = [], [], []
        for name, v4, v6, fex in cases:
            a, na = run(shell, OLD_LOOP, v4, v6, fex); b, nb = run(shell, new_loop, v4, v6, fex)
            if a != b or "STDERR" in b: diff.append((name, a, b))
            if name in EXPECT:
                g = dict(l.split("=", 1) for l in b.splitlines() if "=" in l)
                if (g.get("FAIL"), g.get("CRIT"), g.get("DRIFT")) != EXPECT[name]: wrong.append((name, b))
            if name == "everything in place": starts = [na, nb]
        check("3d (%s): old loop and new loop say the same about all %d tables" % (label, len(cases)), not diff, diff[:2])
        check("3d (%s): the new loop names each fault in the check's own words (%d tables with a fixed answer)" % (label, len(EXPECT)), not wrong, wrong[:2])
        check("3d (%s): a table in order costs 2 iptables starts (it was %d)" % (label, starts[0]), starts[1] == 2 and starts[0] >= 20, starts)
finally:
    shutil.rmtree(td, ignore_errors=True)

# ---------------------------------------------------------------- 2. REAPER-AIMESH-TICKSKIP
am = read("rc/reaper_aimesh.c"); sy = am[am.index("int reaper_aimesh_sync_main("):]
check("node set: the watcher runs the applet with -t; the layer scripts keep the plain form (they always refill)",
      '/sbin/reaper_aimesh_sync -t >/dev/null 2>&1\\n"' in rw_c and rw_c.count("reaper_aimesh_sync -t") == 1
      and all("reaper_aimesh_sync -t" not in read(f) for f in ("rc/gatekeeper.c", "rc/reaper_fw.c", "rc/reaper_pbr.c", "rc/encdns.c")))
check("node set: -t skips only when the list is the one the set was filled from AND the set holds that many entries",
      'skip = tick && f_read_string(AIMESH_LIVE, was, sizeof(was)) > 0 && !strcmp(was, sig) && aimesh_set_holds(n);' in sy
      and 'int tick = argc > 1 && !strcmp(argv[1], "-t"), skip;' in sy)
check("node set: the skip covers the refill alone - Gatekeeper's request, the guest request, the node log and the alias check stay (plan X21)",
      sy.count("skip") == 4 and "if (!skip)\n\t\teval(\"ipset\", \"create\"" in sy and 'if (!skip && (p = popen("ipset restore -exist", "w")) != NULL) {' in sy
      and all(sy.index(x) > sy.index("file_unlock(lock);") for x in ('notify_rc("restart_gk");', "aimesh_nodelog();", "aimesh_alias(door, nd);", "reaper_guest_resv_changed()"))
      and "return 0;\n\tlock = file_lock" in sy.replace("\t\treturn 0;", "return 0;"))
hl = am[am.index("static int aimesh_set_holds(int n)"):am.index("int reaper_aimesh_sync_main(")]
check("node set: the count comes from one ipset run without a shell; a set that is missing, or an ipset that prints no count, means refill",
      '{ "ipset", "list", "-t", REAPER_AIMESH_SET, NULL }' in hl and "_eval(cmd, out, 0, NULL) == 0" in hl and "popen" not in hl and "system(" not in hl
      and 'strstr(buf, "Number of entries: ")) != NULL && atoi(p + 19) == n' in hl and "unlink(out + 1);" in hl)

# ---------------------------------------------------------------- 3. REAPER-V6N-ONDEMAND
d = read("rc/rv6names.c"); svc = read("rc/services.c")
st = d[d.index("void start_rv6names(void)"):d.index("void rv6names_kick(void)")]
check("IPv6 names: a start needs the switch, IPv6 and router mode (one gate, the daemon's own)",
      "stop_rv6names();\n\tif (!v6n_on())" in st and st.index("if (!v6n_on())") < st.index('xstart("rv6names");')
      and 'nvram_get_int("reaper_dns_v6names") == 1 && ipv6_enabled() && is_routing_enabled()' in d)
mn = d[d.index("int rv6names_main("):d.index("void stop_rv6names(void)")]
check("IPv6 names: the daemon withdraws its names and leaves when its feature goes; it no longer idles",
      "if (!on)\n\t\t\t\tclear_all();" in mn and "\t\tif (!on)\n\t\t\tbreak;\n\t\ttick();" in mn and mn.index("clear_all();") < mn.index("break;")
      and "V6N_IDLE" not in d)
check("IPv6 names: it marks that it runs, drops the mark when it leaves on its own, keeps it when it is killed",
      'f_write_string(V6N_RUN, "1", 0, 0);' in mn and "if (!g_stop)" in mn and mn.index("if (!g_stop)") < mn.index("unlink(V6N_RUN);")
      and '#define V6N_RUN		"/tmp/reaper/v6n.run"' in d)
sp = d[d.index("void stop_rv6names(void)"):d.index("void start_rv6names(void)")]
kk = d[d.index("void rv6names_kick(void)"):]
check("IPv6 names: a stop takes the mark; start_ipv6 starts a daemon that is wanted and not running, never during boot",
      "unlink(V6N_RUN);" in sp and 'pids("rv6names")' in kk and '!nvram_match("success_start_service", "1")' in kk and "!v6n_on()" in kk
      and "stop_rv6names" not in kk and "killall" not in kk
      and re.search(r"#endif\n\trv6names_kick\(\);[^\n]*\n}\n\nvoid stop_ipv6\(void\)", svc) is not None
      and "extern void rv6names_kick(void);" in read("rc/rc.h"))
check("IPv6 names: the keeper starts it only while the mark is there (a daemon that left on its own is not a crash)",
      '[ \\"$(_nvc reaper_dns_v6names)\\" = 1 ] && [ -f /tmp/reaper/v6n.run ] && _k=1\\n"\n  "_dk rv6names start_rv6names $_k' in rw_c)
check("IPv6 names: no log line was added or reworded (the level list stays as it is)",
      d.count("logmessage(V6N_TAG") == 2 and d.count("reaper_log(LOG_WARNING, V6N_TAG") == 1)

print("\n%d check(s) failed" % len(fails) if fails else "\nall checks passed")
sys.exit(1 if fails else 0)
