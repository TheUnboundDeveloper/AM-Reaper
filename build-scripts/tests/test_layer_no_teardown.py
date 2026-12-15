#!/usr/bin/env python3
"""A firewall layer's own re-apply never tears down the chains it is about to rebuild (review 2026-12-10, C-7).

WHY.
  Three layers rebuilt their chains by tearing them down first. Warden's apply.sh unhooked, emptied and removed all
  six of its chains and then loaded them again; the rules engine's apply.sh did the same with its three filter chains
  and its three nat chains (the jumps out of PREROUTING and POSTROUTING included) before it queued the new rules; and
  guest isolation emptied the guests' DNS redirect (nat REAPER_GUN), took its jump out of PREROUTING, put the jump back
  and refilled the chain one call at a time. Each re-apply - a page Apply, a feed update, a commit-confirm, every
  firewall restart - left a moment in which the layer was not there: no Warden drop, no engine rule, a portal guest's
  DNS to a hand-set resolver not redirected.

WHAT CHANGED.
  REAPER-WARDEN-NOTEAR     rc/rwarden.c rw_gen_apply: no teardown before the batched build. Every chain is declared
                           (`:X - [0:0]`) in its family's restore payload, so it is emptied and refilled inside the
                           commit with its jumps left in place. A chain the new build does not have ("the router's own
                           traffic" or direction "out" switched off) is removed after the commit: jump out of the front
                           chain first, then -F, then -X. The teardown stays for stop / disable / a deferred apply.
  REAPER-FW-NOTEAR         rc/reaper_fw.c rfw_gen_apply: the teardown runs only in the teardown-only script and on the
                           rule-by-rule re-run (RFW_NOBATCH=1). New helpers: RFWC declares a chain in the header of its
                           commit; RFWD queues one `-D` per copy of a nat jump that is there now, so the jump is moved
                           inside the nat commit. A rule set with no nat line removes the nat chains of an earlier one
                           after the commit.
  REAPER-GUEST-NAT-NOTEAR  rc/reaper_guest.c: REAPER_GUN, its PREROUTING jump and its redirects are one nat commit,
                           with the old calls as the fallback; every line of that part names REAPER_GUN, so
                           reaper_guest_nat_reassert() (which runs those lines after a nat restore) gets the same load.

WHAT IT DOES. Builds the three generators on the host (Warden's start/stop, rfw_gen_apply with the engine's emitters,
guest isolation's script writer, and hook.sh's writer) and runs what they write against the stateful netfilter model
of test_batchB_2026_11_05.py (read out of that file; every call is recorded, a restore commits per table). For each
layer: a first start, a restart, a shrink (Warden: direction and "the router's own traffic" off; engine: the nat rules
removed; guest: the portal network removed), a grow back, and the shrink again with every restore refused. It FAILS
when a batched run empties, deletes or unhooks a chain that is live and that the new build has (a `-F` / `-X` of it or
a `-D` of a jump to it outside a commit), or removes a chain the new build no longer has before the layer's commit.
Every end state must hold exactly the layer chains the build declares, and must equal the state the old sequence left
from the same start (the layer's stop path, then the apply); the refused run must end in the same state. Also: the
guest nat reassert after a nat restore, refused or not; the scripts parse under the router's BusyBox ash when the
router file system is in the tree. Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC =
.../release/src/router - or no gcc / dash on Linux, or test_batchB_2026_11_05.py not beside this file).
"""
import ast, json, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not all(os.path.isfile(os.path.join(SRC, "rc", f)) for f in ("rwarden.c", "reaper_fw.c", "reaper_guest.c", "reaper_hook.c")):
    print("SKIP: no router source tree (pass release/src/router as argv[1] or REAPER_ROUTER_SRC)")
    sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")
DASH = shutil.which("dash")
if not CC or not DASH or not sys.platform.startswith("linux"):
    print("SKIP: need gcc and dash on Linux")
    sys.exit(77)
HERE = os.path.dirname(os.path.abspath(__file__))
BB_TEST = os.path.join(HERE, "test_batchB_2026_11_05.py")
if not os.path.isfile(BB_TEST):
    print("SKIP: test_batchB_2026_11_05.py (the netfilter model) is not beside this file")
    sys.exit(77)

fails = []


def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:900] if detail else ""))


def rd(rel):
    with open(os.path.join(SRC, rel), encoding="utf-8", errors="surrogateescape") as fh:
        return fh.read()


def sl(t, a, b=None):
    i = t.index(a)
    return t[i:] if b is None else t[i:t.index(b, i)]


# ---------------------------------------------------------------- the batch B model, read out of its test file
MOD = {}
for node in ast.parse(open(BB_TEST, encoding="utf-8").read()).body:
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
            and node.targets[0].id in ("NFMODEL", "STUBS_H", "TOOLS", "BASE_NV", "IP6"):
        MOD[node.targets[0].id] = ast.literal_eval(node.value)
check("the netfilter model and the rc stubs are read out of test_batchB_2026_11_05.py",
      all(k in MOD for k in ("NFMODEL", "STUBS_H", "TOOLS", "BASE_NV", "IP6")), sorted(MOD))
if fails:
    sys.exit(1)
check("the model takes a -D line inside a restore (the in-commit jump move)",
      '(["-A"], ["-I"], ["-D"])' in MOD["NFMODEL"])

rw = rd("rc/rwarden.c")
fw = rd("rc/reaper_fw.c")
gs = rd("rc/reaper_guest.c")

# ---------------------------------------------------------------- source pins
print("== source")
ga = sl(rw, "static void rw_gen_apply(void)", "/* The updater: fetches")
check("Warden: apply.sh carries no teardown before its build; the stop path keeps the text (REAPER-WARDEN-NOTEAR)",
      "fputs(RW_SH_TEARDOWN, f);" not in ga and "REAPER-WARDEN-NOTEAR" in ga
      and "static void rw_teardown_rules(void)\n{\n\tsystem(RW_SH_TEARDOWN);\n}" in rw)
check("Warden: the chains this build lacks are removed after the commit and before hook.sh, jump first",
      ga.index("fputs(RW_SH_BATCH_COMMIT, f);") < ga.index('"  while $T -D " REAPER_HOOK_OUT " -j RW_SELF')
      < ga.index('"  $T -F RW_SELF 2>/dev/null; $T -X RW_SELF') < ga.index("fprintf(f, REAPER_HOOK_RUN);")
      if "REAPER-WARDEN-NOTEAR" in ga else False)
gf = sl(fw, "static int rfw_gen_apply(", "static void rfw_write_admin(void)")
check("engine: the teardown runs only for the teardown-only script and the rule-by-rule re-run (REAPER-FW-NOTEAR)",
      'fputs("if [ -n \\"$RFW_NOBATCH\\" ]; then\\n", f);' in gf and "fputs(RFW_SH_NAT_TEARDOWN, f);" in gf
      and "RFWC() {" in fw and "RFWD() {" in fw)
check("engine: no chain is created or emptied at once on the batched path (RFWC), nat jumps ride in the commit (RFWD)",
      'fprintf(f, "RFWC %s %s\\n", ipt, ch);' in gf and '"RFWD iptables nat PREROUTING -j " RFW_CHAIN_NAT' in gf
      and '"%s -N %s 2>/dev/null; RFWH %s -F %s\\n"' not in gf)
check("engine: the nat reassert still finds the jump line in the script",
      "-t nat -I PREROUTING -j \" RFW_CHAIN_NAT" in fw and "grep -q -- '-t nat -I PREROUTING -j \" RFW_CHAIN_NAT \"'" in fw)
check("guest: REAPER_GUN is one nat load; the reassert still reads its lines (REAPER-GUEST-NAT-NOTEAR)",
      "static void rg_write_nat(" in gs and "REAPER-GUEST-NAT-NOTEAR" in gs
      and "grep REAPER_GUN \" RG_APPLY \" | grep -v '^#'" in gs
      and '"iptables -t nat -N REAPER_GUN 2>/dev/null; iptables -t nat -F REAPER_GUN\\n"' not in gs)

# ---------------------------------------------------------------- harness
W = tempfile.mkdtemp(prefix="lnt_")
STUB, ROOT = W + "/stub", W + "/root"
os.makedirs(STUB)
with open(STUB + "/nfmodel.py", "w") as fh:
    fh.write("#!" + sys.executable + "\n" + MOD["NFMODEL"])
os.chmod(STUB + "/nfmodel.py", 0o755)
for t in MOD["TOOLS"] + ["modprobe"]:
    if not os.path.exists(STUB + "/" + t):
        os.symlink(STUB + "/nfmodel.py", STUB + "/" + t)
os.symlink(DASH, STUB + "/sh")


SUBS = {"/usr/sbin/": STUB + "/", "/sbin/reaper_aimesh_sync": STUB + "/reaper_aimesh_sync"}
for _p in ("/tmp/rwarden", "/jffs/rwarden", "/tmp/reaper_fw", "/jffs/reaper_fw", "/tmp/reaper", "/jffs/reaper", "/tmp/gk",
           "/tmp/resolv.dnsmasq", "/sys/class/net"):
    SUBS[_p] = ROOT + _p
SUBS_RE = re.compile("|".join(re.escape(k) for k in sorted(SUBS, key=len, reverse=True)))


def subst(t):
    """the router's fixed paths -> the scratch root (one pass: a replaced path is never replaced again)"""
    return SUBS_RE.sub(lambda m_: SUBS[m_.group(0)], t)


def head():
    return "\n".join([MOD["STUBS_H"].replace("@ROOT@", ROOT).replace("@STUB@", STUB), subst(rd("rc/reaper_nv.h")),
                      subst(rd("rc/reaper_hook.h")), subst(rd("shared/reaper_fwlog.h")),
                      '#define REAPER_FW_BUILT_MARK "%s/tmp/reaper/.reaper_firewall_built"' % ROOT,
                      subst(sl(rd("rc/reaper_hook.c"), "void reaper_hook_gen(void)", "/* v3.1.7: the firewall table walker"))])


def compile_c(name, text):
    out = W + "/" + name
    with open(out + ".c", "w") as fh:
        fh.write(text)
    r = subprocess.run([CC, "-w", "-O0", "-Darm=1", "-o", out, out + ".c"], capture_output=True, text=True)
    check("the %s generator compiles on the host" % name, r.returncode == 0, r.stderr[-2500:])
    return out if r.returncode == 0 else None


# Warden: the real start / stop (batch B's slices)
t = subst(rw)
RWB = compile_c("warden", head() + "\n" + "\n".join([
    sl(t, "#define RW_DIR ", "static int rw_valid_cidr("), sl(t, "static int rw_valid_cidr(", "/* The updater: fetches"),
    sl(t, "static void rw_stop(int teardown);", "/* 1 when the whitelist"), sl(t, "void start_rwarden(void)"),
    "int main(int c, char **v) { int i; for (i = 1; i < c; i++) { if (!strcmp(v[i], \"start\")) start_rwarden();"
    " else if (!strcmp(v[i], \"stop\")) stop_rwarden(); else if (!strcmp(v[i], \"hook\")) reaper_hook_gen(); } return 0; }"]))

# the rules engine: everything of reaper_fw.c from its own defines to the end of rfw_gen_apply
FW_STUBS = r'''
#include <stddef.h>
#include <time.h>
static size_t strlcat(char *d, const char *s, size_t n) { size_t l = strlen(d); if (l < n) strlcpy(d + l, s, n - l); return l + strlen(s); }
static int ipv6_enabled(void) { return 1; }
static int reaper_pbr_uses_object(const char *name) { (void)name; return 0; }
static const char *reaper_fw_list_get(const char *k) { (void)k; return ""; }
static void stop_dnsmasq(void) { }
static int start_dnsmasq(void) { return 0; }
static int notify_rc(const char *s) { (void)s; return 0; }
static void rwarden_listsrc_seed(void) { }
#define REAPER_AIMESH_SET "reaper_aimesh"
#define DAYS_PARAM " --kerneltz --weekdays "
#define RFW_SETS "@ROOT@/tmp/reaper_fw/sets.sh"
#define RFW_DNSMASQ_CONF "@ROOT@/tmp/reaper_fw/dnsmasq.conf"
'''.replace("@ROOT@", ROOT)
a = fw.index('#include "reaper_cc.h"')
FWB = compile_c("engine", head() + FW_STUBS + subst(fw[fw.index("\n", a) + 1:fw.index("static void rfw_write_admin(void)")]) + r'''
int main(int argc, char **argv) { rfw_cfg_t c; memset(&c, 0, sizeof(c));
	if (!strcmp(argv[1], "hook")) { reaper_hook_gen(); return 0; }
	c.enable = "1"; c.obj = ""; c.grp = ""; c.svc = ""; c.zone = ""; c.zpol = ""; c.rules = ""; c.edef = "";
	c.nat = argv[3]; return !rfw_gen_apply(argv[2], &c, !strcmp(argv[1], "teardown")); }
''')

# guest isolation: the pure block (as test_review_2026_11_18_batch.py builds it)
mg = re.search(r"/\* REAPER-GUEST-PURE-BEGIN.*?\*/(.*?)/\* REAPER-GUEST-PURE-END \*/", gs, re.S)
check("guest isolation: reaper_guest.c carries the pure block", mg is not None)
GUB = None
if mg:
    GUB = compile_c("guest", '#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <net/if.h>\n'
                    '#define RFL_DIR "%s/no-fwlog"\n#include <fcntl.h>\n#include <unistd.h>\n' % ROOT + rd("shared/reaper_fwlog.h") +
                    '\n#define REAPER_AIMESH_SET "reaper_aimesh"\n#define REAPER_HOOK_IN "REAPER_HOOK"\n#define REAPER_HOOK_FWD "REAPER_HOOK_F"\n'
                    + mg.group(1) + r'''
int main(int argc, char **argv) { struct rg_net g[2]; char wan4[2][IFNAMSIZ] = { "eth0", "" }; int n = 0;
	memset(g, 0, sizeof(g));
	if (!strcmp(argv[1], "A")) {	/* a portal network and a plain one */
		g[0].sdn_idx = 4; strcpy(g[0].ifname, "tun22"); strcpy(g[0].brname, "br55"); strcpy(g[0].subnet, "192.168.52.0/24"); g[0].portal = 1;
		g[1].sdn_idx = 5; strcpy(g[1].ifname, "br56"); strcpy(g[1].brname, "br56"); strcpy(g[1].subnet, "192.168.53.0/24"); n = 2;
	} else if (!strcmp(argv[1], "B")) {	/* the portal network removed */
		g[0].sdn_idx = 5; strcpy(g[0].ifname, "br56"); strcpy(g[0].brname, "br56"); strcpy(g[0].subnet, "192.168.53.0/24"); n = 1;
	}
	rg_write(stdout, g, n, wan4, 1, "eth0", argv[2]); return 0; }
''')


def env_():
    e = dict(os.environ)
    e.update(NF_STATE=ROOT + "/nf.json", NF_CONF=ROOT + "/conf.json", NF_NVRAM=ROOT + "/nvram.txt", NF_SYSLOG=ROOT + "/syslog",
             NF_LOG=ROOT + "/calls.jsonl", PATH=STUB + ":/usr/bin:/bin")
    return e


NV = dict(MOD["BASE_NV"])
NV.update(wan0_ifname="eth0", wan_ifname="eth0", sshd_enable="0", reaper_fw_enable="1", reaper_pbr_enable="0")


def base_state():
    """a stock-like table: other rules in INPUT / FORWARD and in nat PREROUTING / POSTROUTING, so a jump's place counts"""
    st = {"ipt": {}, "ebt": {c: {"policy": "ACCEPT", "builtin": True, "rules": []} for c in ("FORWARD", "INPUT", "OUTPUT")}, "ipset": {}}
    for fam in ("4", "6"):
        st["ipt"][fam] = {
            "filter": {"INPUT": {"policy": "DROP", "builtin": True, "rules": [["-i", "lo", "-j", "ACCEPT"]]},
                       "FORWARD": {"policy": "DROP", "builtin": True, "rules": [["-i", "br0", "-j", "ACCEPT"]]},
                       "OUTPUT": {"policy": "ACCEPT", "builtin": True, "rules": []},
                       "SDN_FI": {"policy": None, "builtin": False, "rules": []}},
            "nat": {"PREROUTING": {"policy": "ACCEPT", "builtin": True, "rules": [["-i", "eth0", "-j", "VSERVER"]]},
                    "INPUT": {"policy": "ACCEPT", "builtin": True, "rules": []},
                    "OUTPUT": {"policy": "ACCEPT", "builtin": True, "rules": []},
                    "POSTROUTING": {"policy": "ACCEPT", "builtin": True, "rules": [["-o", "eth0", "-j", "MASQUERADE"]]},
                    "VSERVER": {"policy": None, "builtin": False, "rules": []}}}
    return st


def setup(nv=None, refuse=False):
    if os.path.exists(ROOT):
        shutil.rmtree(ROOT)
    for d in ("tmp/rwarden", "tmp/reaper", "tmp/reaper/guest", "tmp/reaper_fw", "tmp/gk", "jffs/rwarden", "jffs/reaper",
              "jffs/reaper_fw", "sys/class/net/br0"):
        os.makedirs(ROOT + "/" + d)
    n = dict(NV)
    n.update(nv or {})
    write_nv(n)
    conf(refuse)
    open(ROOT + "/tmp/reaper/.reaper_firewall_built", "w").close()
    open(ROOT + "/tmp/resolv.dnsmasq", "w").write("server=192.0.2.53\n")
    put_state(json.dumps(base_state()))


def write_nv(n):
    with open(ROOT + "/nvram.txt", "w") as fh:
        fh.write("".join("%s=%s\n" % kv for kv in n.items()))


def nv_set(**kv):
    n = {}
    for ln in open(ROOT + "/nvram.txt"):
        k, _, v = ln.rstrip("\n").partition("=")
        n[k] = v
    n.update(kv)
    write_nv(n)


def conf(refuse):
    c = {"ip6": MOD["IP6"]}
    if refuse:
        c["restore_refuse"] = {"4": True, "6": True}
    json.dump(c, open(ROOT + "/conf.json", "w"))


def get_state():
    return open(ROOT + "/nf.json").read()


def put_state(s):
    open(ROOT + "/nf.json", "w").write(s)


def run(cmd):
    """run one command against the model; the calls it made, in order"""
    if os.path.exists(ROOT + "/calls.jsonl"):
        os.unlink(ROOT + "/calls.jsonl")
    r = subprocess.run(cmd, env=env_(), capture_output=True, text=True, timeout=600)
    calls = [json.loads(ln) for ln in open(ROOT + "/calls.jsonl")] if os.path.exists(ROOT + "/calls.jsonl") else []
    return r, calls


def view(s):
    """the comparable end state: every chain of filter + nat, both families, ebtables and the set names"""
    j = json.loads(s)
    return json.dumps({"ipt": j["ipt"], "ebt": j["ebt"], "ipset": sorted(j["ipset"])}, sort_keys=True)


def chains_of(s, names):
    j = json.loads(s)
    return sorted((f, t, c) for f in j["ipt"] for t in j["ipt"][f] for c in j["ipt"][f][t] if c in names)


def tear_scan(calls, pre, declared, mine, commit_mark):
    """the teardown findings of one batched run: a -F / -X of a live chain the build declares, a -D of a jump to one,
    or the removal of a live chain the build no longer has before the layer's last commit"""
    pj = json.loads(pre)["ipt"]
    last = max([i for i, c in enumerate(calls) if c["tool"].endswith("-restore") and re.search(commit_mark, c.get("stdin", ""))] or [-1])
    bad = []
    for i, c in enumerate(calls):
        if c["tool"] not in ("iptables", "ip6tables"):
            continue
        fam = "6" if c["tool"] == "ip6tables" else "4"
        a = list(c["args"])
        tbl = "filter"
        if "-t" in a:
            k = a.index("-t"); tbl = a[k + 1]; del a[k:k + 2]
        if not a:
            continue
        if a[0] in ("-F", "-X") and len(a) > 1:
            ch, what = a[1], a[0] + " " + a[1]
        elif a[0] == "-D" and "-j" in a and a.index("-j") + 1 < len(a):
            ch, what = a[a.index("-j") + 1], "-D %s -j %s" % (a[1], a[a.index("-j") + 1])
        else:
            continue
        if ch not in mine or ch not in pj[fam].get(tbl, {}):
            continue
        if (fam, tbl, ch) in declared:
            bad.append("%s %s %s (live and rebuilt: torn down)" % (c["tool"], tbl, what))
        elif i < last:
            bad.append("%s %s %s (removed before the commit)" % (c["tool"], tbl, what))
    return bad, last


FS = os.path.normpath(os.path.join(SRC, "..", "..", "src-rt-5.04behnd.4916", "targets", "96813GW", "fs"))
QEMU = shutil.which("qemu-arm-static")


def ash_parse(label, path):
    if not (QEMU and os.path.isfile(FS + "/bin/busybox")):
        return
    r = subprocess.run([QEMU, "-L", FS, FS + "/bin/busybox", "ash", "-n", path], capture_output=True, text=True, timeout=60)
    check("%s: the script parses under the router's BusyBox ash" % label, r.returncode == 0, r.stderr)


def layer(label, mine, commit_mark, decl, apply_, stop_, cfg_a, cfg_b):
    """start / restart / shrink / grow / refused for one layer.
    apply_(cfg, refuse) runs the layer's apply in the current state and returns its calls; stop_() its stop path;
    decl(cfg) the (family, table, chain) set the build has."""
    # 1. first start
    setup()
    s0 = get_state()
    calls = apply_(cfg_a, False)
    e1 = get_state()
    check("%s, first start: exactly the declared chains exist" % label, chains_of(e1, mine) == sorted(decl(cfg_a)),
          (chains_of(e1, mine), sorted(decl(cfg_a))))
    # 2. restart from that state
    calls = apply_(cfg_a, False)
    bad, last = tear_scan(calls, e1, decl(cfg_a), mine, commit_mark)
    check("%s, restart: no chain it rebuilds is emptied, deleted or unhooked outside the commit" % label, not bad and last >= 0, bad[:8])
    e2 = get_state()
    check("%s, restart: the same end state as the first start" % label, view(e2) == view(e1))
    put_state(e1); stop_(); apply_(cfg_a, False)
    check("%s, restart: the same end state as the old sequence (stop, then apply) from the same start" % label, view(get_state()) == view(e2))
    # 3. shrink
    put_state(e1)
    calls = apply_(cfg_b, False)
    bad, last = tear_scan(calls, e1, decl(cfg_b), mine, commit_mark)
    check("%s, shrink: no chain it keeps is torn down; the ones it drops go only after the commit" % label, not bad and last >= 0, bad[:8])
    e3 = get_state()
    check("%s, shrink: no stale chain - exactly the declared chains are left, in both families" % label,
          chains_of(e3, mine) == sorted(decl(cfg_b)), (chains_of(e3, mine), sorted(decl(cfg_b))))
    put_state(e1); stop_(); apply_(cfg_b, False)
    ref_b = get_state()
    check("%s, shrink: the same end state as the old sequence (stop, then apply) from the same start" % label, view(e3) == view(ref_b))
    put_state(s0); apply_(cfg_b, False)
    check("%s, shrink: the same end state as a first start with the smaller set" % label, view(get_state()) == view(e3))
    # 4. grow back
    put_state(e3)
    calls = apply_(cfg_a, False)
    bad, last = tear_scan(calls, e3, decl(cfg_a), mine, commit_mark)
    check("%s, grow back: nothing live torn down, and the end state is the first start's" % label,
          not bad and view(get_state()) == view(e1), bad[:8])
    # 5. the shrink with every restore refused: the rule-by-rule fallback
    put_state(e1)
    apply_(cfg_b, True)
    check("%s, shrink with every restore refused: the fallback reaches the same end state" % label, view(get_state()) == view(ref_b))
    conf(False)
    return e1


# ---------------------------------------------------------------- Warden
print("== Warden (rc/rwarden.c)")
RW_MINE = {"REAPER_WARDEN", "RW_DROP", "RW_OUT", "RW_ODROP", "RW_SELF", "RW_SDROP"}
if RWB:
    W_A = dict(rwarden_enable="1", rwarden_dir="both", rwarden_self="1", rwarden_log="1", rwarden_geo="cn ru",
               h_list_allow="192.168.50.0/24 2001:db8:50::/64", h_list_ban="198.51.100.7 2001:db8:dead::1")
    W_B = dict(W_A, rwarden_dir="in", rwarden_self="0")

    def w_decl(cfg):
        ch = {"REAPER_WARDEN", "RW_DROP"}
        if cfg["rwarden_dir"] in ("out", "both"):
            ch |= {"RW_OUT", "RW_ODROP"}
        if cfg["rwarden_self"] == "1":
            ch |= {"RW_SELF", "RW_SDROP"}
        return {(f, "filter", c) for f in ("4", "6") for c in ch}

    def w_apply(cfg, refuse):
        nv_set(**cfg)
        conf(refuse)
        r, calls = run([RWB, "start"])     # start_rwarden: the chains are kept (Warden on, a build since boot), apply.sh runs
        conf(False)
        return calls

    def w_stop():
        run([RWB, "stop"])

    e1 = layer("Warden", RW_MINE, r":(REAPER_WARDEN|RW_[A-Z]+) ", w_decl, w_apply, w_stop, W_A, W_B)
    s = json.loads(e1)["ipt"]
    check("Warden: hooked from the front chains after the first start (RW_SELF in the OUTPUT front chain)",
          any("REAPER_WARDEN" in r for r in s["4"]["filter"].get("REAPER_HOOK", {"rules": []})["rules"])
          and any("RW_SELF" in r for r in s["6"]["filter"].get("REAPER_HOOK_O", {"rules": []})["rules"]))
    ash_parse("Warden apply.sh", ROOT + "/tmp/rwarden/apply.sh")

# ---------------------------------------------------------------- rules engine
print("== rules engine (rc/reaper_fw.c)")
FW_MINE = {"REAPER_FWI", "REAPER_FWF", "REAPER_FWO", "REAPER_FWN", "REAPER_FWHC", "REAPER_FWM"}
NAT_A = "<1>tcp>8443>192.168.50.20>443>>>>forward<1>udp>5000:5010>192.168.50.21>5000:5010>>>>forward"
if FWB:
    def f_decl(nat):
        d = {(f, "filter", c) for f in ("4", "6") for c in ("REAPER_FWI", "REAPER_FWF", "REAPER_FWO")}
        if nat:
            d |= {(f, "nat", c) for f in ("4", "6") for c in ("REAPER_FWN", "REAPER_FWHC", "REAPER_FWM")}
        return d

    def f_apply(nat, refuse):
        run([FWB, "hook", "-", ""])
        run([FWB, "apply", ROOT + "/tmp/reaper_fw/apply.sh", nat])
        conf(refuse)
        r, calls = run([STUB + "/sh", ROOT + "/tmp/reaper_fw/apply.sh"])
        conf(False)
        if os.environ.get("LNT_DEBUG"):
            print("   [engine apply rc=%d] %s | %s" % (r.returncode, r.stderr[-1500:],
                  open(ROOT + "/syslog").read()[-1500:] if os.path.exists(ROOT + "/syslog") else ""))
        return calls

    def f_stop():
        run([FWB, "teardown", ROOT + "/tmp/reaper_fw/td.sh", ""])
        run([STUB + "/sh", ROOT + "/tmp/reaper_fw/td.sh"])

    e1 = layer("engine", FW_MINE, r":REAPER_FW[A-Z]+ ", f_decl, f_apply, f_stop, NAT_A, "")
    s = json.loads(e1)["ipt"]
    check("engine: after the first start the nat jump heads PREROUTING and the return path ends POSTROUTING",
          s["4"]["nat"]["PREROUTING"]["rules"][0] == ["-j", "REAPER_FWN"] and s["6"]["nat"]["POSTROUTING"]["rules"][-1] == ["-j", "REAPER_FWM"]
          and any("DNAT" in r for r in s["4"]["nat"]["REAPER_FWN"]["rules"]), s["4"]["nat"]["PREROUTING"])
    # a doubled, displaced jump (a raced apply, another chain put in front): moved back inside the commit
    j = json.loads(e1)
    j["ipt"]["4"]["nat"]["PREROUTING"]["rules"].insert(0, ["-i", "eth0", "-j", "VSERVER"])
    j["ipt"]["4"]["nat"]["PREROUTING"]["rules"].append(["-j", "REAPER_FWN"])
    pre = json.dumps(j)
    put_state(pre)
    calls = f_apply(NAT_A, False)
    bad, last = tear_scan(calls, pre, f_decl(NAT_A), FW_MINE, r":REAPER_FW[A-Z]+ ")
    after = get_state()
    put_state(pre); f_stop(); f_apply(NAT_A, False)
    check("engine, doubled and displaced nat jump: one jump at the head again, moved inside the nat commit (no -D at once)",
          not bad and json.loads(after)["ipt"]["4"]["nat"]["PREROUTING"]["rules"].count(["-j", "REAPER_FWN"]) == 1
          and json.loads(after)["ipt"]["4"]["nat"]["PREROUTING"]["rules"][0] == ["-j", "REAPER_FWN"]
          and view(after) == view(get_state())
          and any(c["tool"] == "iptables-restore" and "-D PREROUTING -j REAPER_FWN" in c.get("stdin", "") for c in calls), bad[:6])
    # the resolver-health gate closed while the chain is declared in the same commit (it need not exist yet)
    setup()
    open(ROOT + "/tmp/reaper/rdnshc.state", "w").close()
    f_apply(NAT_A, False)
    check("engine: with the watched resolver down the gate's RETURN still lands at the head of REAPER_FWHC on a first start",
          json.loads(get_state())["ipt"]["4"]["nat"].get("REAPER_FWHC", {"rules": []})["rules"][:1] == [["-j", "RETURN"]])
    ash_parse("engine apply.sh", ROOT + "/tmp/reaper_fw/apply.sh")
    run([FWB, "apply", ROOT + "/tmp/reaper_fw/apply0.sh", ""])
    ash_parse("engine apply.sh without nat", ROOT + "/tmp/reaper_fw/apply0.sh")

# ---------------------------------------------------------------- guest isolation's nat chain
print("== guest isolation (rc/reaper_guest.c)")
GU_MINE = {"REAPER_GUI", "REAPER_GUF", "REAPER_GUA", "REAPER_GUN"}
HOOKRUN = "if [ -x %s/tmp/reaper/hook.sh ]; then sh %s/tmp/reaper/hook.sh; fi\n" % (ROOT, ROOT)
GAP = ROOT + "/tmp/reaper/guest/apply.sh"
if GUB and FWB:
    def g_decl(cfg):
        return {(f, "filter", c) for f in ("4", "6") for c in ("REAPER_GUI", "REAPER_GUF", "REAPER_GUA")} | {("4", "nat", "REAPER_GUN")}

    def g_write(cfg):
        txt = subprocess.run([GUB, cfg, HOOKRUN], capture_output=True, text=True).stdout
        with open(GAP, "w") as fh:
            fh.write(txt)
        os.chmod(GAP, 0o700)
        return txt

    def g_apply(cfg, refuse):
        run([FWB, "hook", "-", ""])
        g_write(cfg)
        conf(refuse)
        r, calls = run([STUB + "/sh", GAP])
        conf(False)
        return calls

    def g_stop():
        g_write("0")
        run([STUB + "/sh", GAP])

    e1 = layer("guest", GU_MINE, r":REAPER_GU[A-Z] ", g_decl, g_apply, g_stop, "A", "B")
    n4 = json.loads(e1)["ipt"]["4"]["nat"]
    check("guest: after the first start REAPER_GUN heads PREROUTING and holds the portal's two DNS redirects",
          n4["PREROUTING"]["rules"][0] == ["-j", "REAPER_GUN"]
          and n4["REAPER_GUN"]["rules"] == [["-i", "tun22", "-p", p, "--dport", "53", "-j", "REDIRECT", "--to-ports", "53"] for p in ("udp", "tcp")],
          n4.get("REAPER_GUN"))
    # the nat reassert of rc (the command read out of the source) after start_nat_rules() replaced the nat table
    m = re.search(r'eval\("sh", "-c", "((?:[^"\\]|\\.)*)" RG_APPLY "((?:[^"\\]|\\.)*)"\);', sl(gs, "void reaper_guest_nat_reassert(void)", "\n}\n"))
    check("guest: the reassert command can be read out of the source", m is not None)
    if m:
        cmd = (m.group(1) + GAP + m.group(2)).replace('\\"', '"').replace("\\\\", "\\")
        for refuse in (False, True):
            setup()
            g_apply("A", False)
            full = get_state()
            j = json.loads(full)
            j["ipt"]["4"]["nat"] = base_state()["ipt"]["4"]["nat"]       # the stock restore: the guests' chain and jump gone
            put_state(json.dumps(j))
            conf(refuse)
            r, calls = run([STUB + "/sh", "-c", cmd])
            conf(False)
            check("guest: the nat reassert after a nat restore puts chain, jump and redirects back as the apply left them%s"
                  % (" (the load refused: rule by rule)" if refuse else " (one load)"),
                  json.loads(get_state())["ipt"]["4"]["nat"] == json.loads(full)["ipt"]["4"]["nat"]
                  and (refuse or [c["tool"] for c in calls if c["tool"].startswith("ip")] == ["iptables", "iptables-restore"]),
                  (r.stderr[-400:], [c["tool"] + " " + " ".join(c["args"]) for c in calls][:12]))
    ash_parse("guest apply.sh", GAP)
    g_write("0")
    ash_parse("guest teardown apply.sh", GAP)

shutil.rmtree(W, ignore_errors=True)
if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
sys.exit(0)
