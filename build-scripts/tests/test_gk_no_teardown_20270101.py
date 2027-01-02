#!/usr/bin/env python3
"""Gatekeeper's rule script takes nothing down before it builds (REAPER-GK-NOTEAR, 2027-01-01; review 2026-12-13 C1).

WHY.
  /tmp/gk/apply.sh began with a teardown: every jump out of the front chains, nat PREROUTING and the bridge's FORWARD
  chain, every Gatekeeper chain emptied and removed, the sinkhole stopped - and only then the build. It runs at the
  end of every firewall restart, on every Approve / Block / Guest click, on every network change and on every heal of
  the daemon. Measured on a router (36 bridge rules, 102 forward rules): no Gatekeeper rule in the filter table for
  4.4 s of a firewall restart and for 2 s of a click, none in the bridge and nat tables for 1.7 s. A held or blocked
  device passed in that time.

WHAT CHANGED (rc/gatekeeper.c).
  No teardown in apply.sh. filter: the chains are declared in the commit (emptied and refilled inside it), the jumps
  are hook.sh's and stay. nat: the same, and the PREROUTING jumps ride in the commit (-D of each one there, -I per
  bridge). bridge: the rules are collected; the chain is left alone when the list is the one last loaded and the
  chain and its jumps are as that load left them, else they are built in REAPER_GK2 beside the chain in force, hooked,
  and the old chain goes before the new one takes the name. The sinkhole stays while it runs from the same conf.
  A refused load is tried twice before the rule-by-rule replay.

WHAT IT DOES. Builds the real generator on the host (the harness and the netfilter model of
test_batchB_2026_11_05.py, read out of that file) and runs the script it writes. THE RULE THAT PROVES THE CHANGE: the
calls of a run are replayed one by one on a copy of the table, and after EVERY call the layer must be in force in
every table - the filter chains there and jumped to for every bridge, the nat chain jumped to and (while unknown
devices are held) holding the sinkhole redirect, the bridge's FORWARD chain jumping for every bridge to a chain that
ends in its DROP, and a device that is blocked before and after dropped in all of them. The unchanged source fails
this at its first call. Every end state is compared with the one the old sequence left from the same start (stop,
then arm). Cases: nothing changed (with and without the firewall tail's deferred hook run); a device approved,
blocked, a pass ended; a network added and removed; "hold unknown devices" off and on again; the waiting page off; a
router without HTTPS; the first arm; after a stock flush of the bridge table; after the nat table was replaced; a
load refused once and refused always; a bridge rule the kernel refuses; a jump that cannot be placed; a left-over
second chain (hooked or not); a jump that lost its place; the LAN not ready; stop. The sinkhole: started when there is
none, left alone when it runs from the same conf, replaced when the conf changed, stopped for "allow by default".
Under the router's BusyBox (when its file system is staged and qemu is there): the script parses, and the text tools
its new lines use give the same answers as the host's on a listing in the router's own format.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router - or no gcc /
dash on Linux, or test_batchB_2026_11_05.py not beside this file).
"""
import ast, json, os, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "gatekeeper.c")):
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

RES = []          # (name, ok, detail) in the order the checks were made


def check(name, cond, detail=""):
    RES.append((name, bool(cond), "" if cond else str(detail)[:900]))
    return bool(cond)


def rd(rel):
    with open(os.path.join(SRC, rel), encoding="utf-8", errors="surrogateescape") as fh:
        return fh.read()


def sl(t, a, b=None):
    i = t.index(a)
    return t[i:] if b is None else t[i:t.index(b, i)]


MOD = {}
for node in ast.parse(open(BB_TEST, encoding="utf-8").read()).body:
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
            and node.targets[0].id in ("NFMODEL", "STUBS_H", "TOOLS", "BASE_NV", "IP6"):
        MOD[node.targets[0].id] = ast.literal_eval(node.value)
if not check("the netfilter model and the rc stubs are read out of test_batchB_2026_11_05.py",
             all(k in MOD for k in ("NFMODEL", "STUBS_H", "TOOLS", "BASE_NV", "IP6")), sorted(MOD)):
    print("FAIL the model could not be read")
    sys.exit(1)
check("the model knows the bridge tool's rename, a refused jump and a load refused the first time",
      'cmd == "-E"' in MOD["NFMODEL"] and '"ebi"' in MOD["NFMODEL"] and "restore_refuse_first" in MOD["NFMODEL"])
NF = {"__name__": "nfmodel"}
exec(MOD["NFMODEL"], NF)          # the model's own functions, for the replay

gk = rd("rc/gatekeeper.c")
# 2027-01-01 (pre-release review C-1): what rc's service handler runs for "restart_gk". Until then it was stop_gk() (the
# full teardown) and then start_gk(); the test drove start_gk() alone and so missed that the restart still had the gap.
try:
    SVC = rd("rc/services.c")
except OSError:
    SVC = ""
HANDLER_OK = "if((action & RC_SERVICE_STOP) && !(action & RC_SERVICE_START)) stop_gk();\n\t\tif(action & RC_SERVICE_START) start_gk();" in SVC
RESTART = ["start"] if HANDLER_OK else ["stop", "start"]

# ---------------------------------------------------------------- source pins
gg = sl(gk, "static void gk_gen_apply(void)", "void gk_nat_reassert(void)")
gm = sl(gk, "#define GK_SH_WRAPPERS", "static void gk_gen_apply(void)")
td = sl(gk, "static void gk_teardown_rules(void)", "static void gk_stop(int teardown);")
check("source: apply.sh carries no teardown; the build is declared after the jump helpers and committed before the hooks",
      "# ---- teardown ----" not in gg and "GKALL=" not in gg and "REAPER-GK-NOTEAR" in gg
      and gg.index("fputs(GK_SH_JUMPS, f);") < gg.index("fputs(GK_SH_BATCH_BEGIN, f);") < gg.index('fputs("# ---- build ----\\n"')
      < gg.index("fputs(GK_SH_BATCH_COMMIT, f);") < gg.index('"# ---- hooks ----\\n"') if "fputs(GK_SH_JUMPS, f);" in gg else False)
check("source: no jump is placed at once in the hooks section; each table's jumps are looked at only when its batched step was not whole",
      "-I PREROUTING 1 -i $I -j REAPER_GKN" not in gg and "ebtables -I FORWARD 1 --logical-in $I" not in gg
      and all(x in gg for x in ('"[ \\"$_gkj4\\" = 1 ] || _gk_jn iptables\\n"', '"[ \\"$_gkj6\\" = 1 ] || _gk_jn ip6tables\\n"', '"[ \\"$_gkje\\" = 1 ] || _gk_je\\n"')))
check("source: the shim swallows -F and collects the bridge rules; every chain the build names is declared with -N; -F",
      "-F) ;; -A) _gkq" in gm and "'-A REAPER_GK') shift 2; _gkq \\\"$GKB.e\\\" \\\"$@\\\";;" in gm
      and all(("-N %s; " % c) in gg for c in ("REAPER_GKF", "REAPER_GKI", "REAPER_GKIO", "REAPER_GKN", "REAPER_GK -P RETURN")))
check("source: the nat jumps ride in the nat commit (-D of each one there, then -I), the kept file has no -D line",
      "sed -n 's/^-A \\\\(PREROUTING .* -j REAPER_GKN\\\\)$/-D \\\\1/p'" in gm and gm.count('echo \\"-I PREROUTING 1 -i $_i -j REAPER_GKN\\"') == 2
      and "-D" not in sl(gm, "/nat$_s.rst.tmp; fi", "\n").split("nat$_s.rst.tmp")[0] and gm.index(".rst.tmp; fi\\n") < gm.index("sed -n 's/^-A "))
check("source: a refused load is tried twice before the replay",
      '"  while [ $_k -lt 2 ]; do\\n"' in gm and gm.index('while [ $_k -lt 2 ]') < gm.index("-restore --noflush <") < gm.index("rebuild refused ($_e) - replaying rule by rule"))
check("source: the bridge chain is built beside the one in force and renamed; the old jumps go only after the new ones are in",
      gm.index("ebtables -N REAPER_GK2 -P RETURN") < gm.index("-I FORWARD 1 --logical-in $_i -j REAPER_GK2", gm.index("ebtables -N REAPER_GK2 -P RETURN")) < gm.index('"  _gk_ejd REAPER_GK\\n"')
      < gm.index('"  if /usr/sbin/ebtables -E REAPER_GK2 REAPER_GK 2>/dev/null; then\\n"') if "ebtables -N REAPER_GK2" in gm else False)
check("source: the stop path still takes everything down, the working chain and the two kept files included",
      "-j REAPER_GK2 2>/dev/null; do :; done; done;" in td and "ebtables -X REAPER_GK2" in td and "unlink(GK_EBT_LAST);" in td and "unlink(GK_SINK_RUN);" in td
      and "$T -X REAPER_GKF" in td and "-t nat -X REAPER_GKN" in td)
check("source: the sinkhole stays while it runs from the same conf; 'allow by default' stops it after the commit",
      'cmp -s " GK_SINK_CONF " " GK_SINK_RUN "; then :; else\\n"' in gg and gg.index("fputs(GK_SH_BATCH_COMMIT, f);") < gg.index("if (!quarantine)\n", gg.index("fputs(GK_SH_BATCH_COMMIT, f);")) < gg.index('"# ---- hooks ----\\n"'))

# ---------------------------------------------------------------- harness
ALLW = tempfile.mkdtemp(prefix="gknt_")
PAUSE = ALLW + "/pause"
open(PAUSE + ".c", "w").write("#include <unistd.h>\nint main(void) { for (;;) pause(); }\n")
subprocess.run([CC, "-w", "-o", PAUSE, PAUSE + ".c"], check=True)

MAIN = r'''
int main(int c, char **v) { int i; for (i = 1; i < c; i++) {
	if (!strcmp(v[i], "start")) start_gk(); else if (!strcmp(v[i], "stop")) stop_gk();
	else if (!strcmp(v[i], "refresh")) gk_refresh(); else if (!strcmp(v[i], "natre")) gk_nat_reassert();
	else if (!strcmp(v[i], "hook")) reaper_hook_gen(); } return 0; }
'''
DEV = ["02:aa:bb:cc:00:%02x" % i for i in range(0x10, 0x18)]
RL_A = "<%s>0<%s>1<%s>2<%s>3" % tuple(DEV[:4])                     # blocked, full, internet-only, guest pass
NV_A = dict(gk_enable="1", gk_default="0", h_gk_rl=RL_A)
BR2 = ("br0", "br52")


class Box:
    """one scratch root with its own stubs and its own build of the generator (the paths are compiled in)"""

    def __init__(self, name, src_text=None):
        self.W = tempfile.mkdtemp(prefix=name + "_", dir=ALLW)
        self.STUB, self.ROOT = self.W + "/stub", self.W + "/root"
        os.makedirs(self.STUB)
        with open(self.STUB + "/nfmodel.py", "w") as fh:
            fh.write("#!" + sys.executable + "\n" + MOD["NFMODEL"])
        os.chmod(self.STUB + "/nfmodel.py", 0o755)
        for t in MOD["TOOLS"]:
            os.symlink(self.STUB + "/nfmodel.py", self.STUB + "/" + t)
        os.symlink(DASH, self.STUB + "/sh")
        subs = {"/usr/sbin/": self.STUB + "/", "/sbin/reaper_aimesh_sync": self.STUB + "/reaper_aimesh_sync"}
        for p in ("/tmp/rwarden", "/jffs/rwarden", "/tmp/reaper", "/jffs/reaper", "/tmp/gk", "/tmp/resolv.dnsmasq", "/sys/class/net"):
            subs[p] = self.ROOT + p
        rx = re.compile("|".join(re.escape(k) for k in sorted(subs, key=len, reverse=True)))
        sub = lambda t: rx.sub(lambda m: subs[m.group(0)], t)
        head = "\n".join([MOD["STUBS_H"].replace("@ROOT@", self.ROOT).replace("@STUB@", self.STUB), sub(rd("rc/reaper_nv.h")),
                          sub(rd("rc/reaper_hook.h")), sub(rd("shared/reaper_fwlog.h")),
                          '#define REAPER_FW_BUILT_MARK "%s/tmp/reaper/.reaper_firewall_built"' % self.ROOT,
                          sub(sl(rd("rc/reaper_hook.c"), "void reaper_hook_gen(void)", "/* v3.1.7: the firewall table walker"))])
        self.bin = self.W + "/gk"
        with open(self.bin + ".c", "w") as fh:
            fh.write(head + "\n#define RTCONFIG_CFGSYNC 1\n" + sl(sub(src_text or gk), "#define GK_DIR ") + MAIN)
        r = subprocess.run([CC, "-w", "-O0", "-Darm=1", "-o", self.bin, self.bin + ".c"], capture_output=True, text=True)
        self.ok = r.returncode == 0
        self.err = r.stderr[-2500:]
        self.AP = self.ROOT + "/tmp/gk/apply.sh"
        self.conf = {}

    # ---- state
    def setup(self, nv=None):
        if os.path.exists(self.ROOT):
            shutil.rmtree(self.ROOT)
        for d in ("tmp/rwarden", "tmp/reaper", "tmp/gk", "jffs/rwarden", "jffs/reaper", "sys/class/net/br0", "sys/class/net/br52"):
            os.makedirs(self.ROOT + "/" + d)
        self.nv = dict(MOD["BASE_NV"])
        self.nv.update(nv or {})
        self._wnv()
        self.set_conf({})
        open(self.ROOT + "/tmp/reaper/.reaper_firewall_built", "w").close()
        open(self.ROOT + "/tmp/resolv.dnsmasq", "w").write("server=9.9.9.9\n")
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
                        "POSTROUTING": {"policy": "ACCEPT", "builtin": True, "rules": []},
                        "VSERVER": {"policy": None, "builtin": False, "rules": []}}}
        self.put(json.dumps(st))

    def _wnv(self):
        with open(self.ROOT + "/nvram.txt", "w") as fh:
            fh.write("".join("%s=%s\n" % kv for kv in self.nv.items()))

    def nv_set(self, **kv):
        self.nv.update(kv)
        self._wnv()

    def set_conf(self, c):
        self.conf = dict(c)
        self.conf.setdefault("ip6", MOD["IP6"])
        json.dump(self.conf, open(self.ROOT + "/conf.json", "w"))
        if os.path.exists(self.ROOT + "/nf.json.rf"):
            os.unlink(self.ROOT + "/nf.json.rf")

    def get(self):
        return open(self.ROOT + "/nf.json").read()

    def put(self, s):
        open(self.ROOT + "/nf.json", "w").write(s)

    def syslog(self):
        return open(self.ROOT + "/syslog").read() if os.path.exists(self.ROOT + "/syslog") else ""

    def failcount(self):
        p = self.ROOT + "/tmp/gk/failcount"
        return open(p).read().strip() if os.path.exists(p) else None

    # ---- runs
    def run(self, cmd, env=None):
        for f in ("calls.jsonl", "syslog"):
            if os.path.exists(self.ROOT + "/" + f):
                os.unlink(self.ROOT + "/" + f)
        e = dict(os.environ)
        e.update(NF_STATE=self.ROOT + "/nf.json", NF_CONF=self.ROOT + "/conf.json", NF_NVRAM=self.ROOT + "/nvram.txt",
                 NF_SYSLOG=self.ROOT + "/syslog", NF_LOG=self.ROOT + "/calls.jsonl", PATH=self.STUB + ":/usr/bin:/bin")
        e.pop("REAPER_HOOK_DEFER", None)
        e.update(env or {})
        r = subprocess.run(cmd, env=e, capture_output=True, text=True, timeout=600)
        calls = [json.loads(ln) for ln in open(self.ROOT + "/calls.jsonl")] if os.path.exists(self.ROOT + "/calls.jsonl") else []
        return r, calls

    def gkb(self, *verbs):
        return self.run([self.bin] + list(verbs))

    def apply(self, defer=False, script=None, env=None):
        """the script as the firewall tail (defer: hook.sh is rc's to run afterwards) or as anybody else runs it"""
        env = dict(env or {})
        if defer:
            open(self.ROOT + "/tmp/reaper/hook.defer", "w").write("tok.1")
            env["REAPER_HOOK_DEFER"] = "tok.1"
        r, calls = self.run([self.STUB + "/sh", script or self.AP], env)
        if defer:
            os.unlink(self.ROOT + "/tmp/reaper/hook.defer")
        return r, calls

    def ref(self, pre, *verbs):
        """the end state of the old sequence from `pre`: stop (the C teardown), then the verbs - on a copy, then back"""
        d = self.ROOT + "/tmp/gk"
        shutil.copytree(d, d + ".keep", symlinks=True)       # the kept files of the run under test (a symlink stays one)
        now = self.get()
        self.put(pre)
        self.gkb("stop")
        self.gkb(*verbs)
        out = view(self.get())
        self.put(now)
        shutil.rmtree(d)
        os.rename(d + ".keep", d)
        return out


def view(s):
    j = json.loads(s)
    return json.dumps({"ipt": j["ipt"], "ebt": j["ebt"]}, sort_keys=True)


def replay(pre, calls, conf):
    """the calls of one run, one by one, on a copy of `pre`: yields (call, table state after it)"""
    st = json.loads(pre)
    seen = 0
    for c in calls:
        tool, a = c["tool"], c["args"]
        fam = "6" if tool.startswith("ip6") else "4"
        try:
            if tool in ("iptables", "ip6tables"):
                NF["ipt_cmd"](conf, st, fam, a)
            elif tool.endswith("-restore"):
                seen += 1
                if conf.get("restore_refuse", {}).get(fam) or seen <= int(conf.get("restore_refuse_first", 0)):
                    raise NF["Err"]("refused")
                NF["ipt_restore"](conf, st, fam, a, c.get("stdin", ""))
            elif tool == "ebtables":
                NF["ebt_cmd"](conf, st, a)
        except NF["Err"]:
            pass
        yield c, st


def in_force(st, bridges, held, blocked):
    """what is missing of the layer in this table state (empty = in force everywhere)"""
    bad = []
    for fam in ("4", "6"):
        f, n = st["ipt"][fam]["filter"], st["ipt"][fam]["nat"]
        for base, front, ch in (("INPUT", "REAPER_HOOK", "REAPER_GKI"), ("FORWARD", "REAPER_HOOK_F", "REAPER_GKF")):
            if ch not in f:
                bad.append("v%s no %s" % (fam, ch)); continue
            if ["-j", front] not in f[base]["rules"]:
                bad.append("v%s %s does not jump to %s" % (fam, base, front))
            for b in bridges:
                if ["-i", b, "-j", ch] not in f.get(front, {"rules": []})["rules"]:
                    bad.append("v%s %s has no jump to %s for %s" % (fam, front, ch, b))
            if held and f[ch]["rules"][-1:] != [["-j", "DROP"]]:
                bad.append("v%s %s does not end in its DROP" % (fam, ch))
            for m in blocked:
                if ["-m", "mac", "--mac-source", m, "-j", "DROP"] not in f[ch]["rules"]:
                    bad.append("v%s %s: the blocked device %s is not dropped" % (fam, ch, m))
        if "REAPER_GKN" not in n:
            bad.append("v%s nat: no REAPER_GKN" % fam)
        else:
            for b in bridges:
                if ["-i", b, "-j", "REAPER_GKN"] not in n["PREROUTING"]["rules"]:
                    bad.append("v%s nat PREROUTING has no jump for %s" % (fam, b))
            if held and not [r for r in n["REAPER_GKN"]["rules"] if "REDIRECT" in r and "5300" in r]:
                bad.append("v%s nat: no sinkhole redirect" % fam)
    e = st["ebt"]
    for b in bridges:
        tg = [r[-1] for r in e["FORWARD"]["rules"] if r[:2] == ["--logical-in", b] and r[-2] == "-j" and r[-1].startswith("REAPER_GK")]
        if not tg or tg[0] not in e:
            bad.append("bridge: FORWARD has no jump for %s" % b); continue
        c = e[tg[0]]["rules"]
        if held and c[-1:] != [["-j", "DROP"]]:
            bad.append("bridge: %s does not end in its DROP" % tg[0])
        for m in blocked:
            if ["-s", m, "-j", "DROP"] not in c:
                bad.append("bridge: %s does not drop the blocked device %s" % (tg[0], m))
    return bad


def moments(box, pre, calls, bridges=BR2, held=True, blocked=(DEV[0],)):
    """(findings, replay_is_faithful): the first calls after which the layer was not in force everywhere"""
    bad, st = [], json.loads(pre)
    first = in_force(st, bridges, held, blocked)
    if first:
        return ["before the run: " + "; ".join(first[:3])], True
    for i, (c, st) in enumerate(replay(pre, calls, box.conf)):
        if c["tool"] not in ("iptables", "ip6tables", "iptables-restore", "ip6tables-restore", "ebtables"):
            continue
        miss = in_force(st, bridges, held, blocked)
        if miss:
            bad.append("after call %d (%s %s): %s" % (i + 1, c["tool"], " ".join(c["args"])[:70], "; ".join(miss[:2])))
            if len(bad) >= 4:
                break
    return bad, bad != [] or view(json.dumps(st)) == view(box.get())


def writes(calls):
    """the calls that change a table, as text"""
    out = []
    for c in calls:
        a = c["args"]
        if c["tool"].endswith("-restore"):
            out.append(c["tool"] + (" hook" if ":REAPER_HOOK" in c.get("stdin", "") else ""))
        elif c["tool"] in ("iptables", "ip6tables", "ebtables") and [x for x in a if x in ("-A", "-I", "-D", "-N", "-F", "-X", "-E", "-P")]:
            out.append(c["tool"] + " " + " ".join(a))
    return out


def armed_box(name, nv=NV_A):
    b = Box(name)
    if not b.ok:
        return b, None
    b.setup(nv)
    b.gkb("start")
    return b, b.get()


# ---------------------------------------------------------------- the cases (each group has its own box)
def g_same(_):
    b, e1 = armed_box("same")
    if not check("the generator compiles on the host", b.ok, b.err):
        return
    j = json.loads(e1)
    check("first arm: in force in every table, the jumps first in FORWARD and ahead of the stock rule in nat PREROUTING",
          not in_force(j, BR2, True, (DEV[0],)) and j["ebt"]["FORWARD"]["rules"][:2] == [["--logical-in", "br52", "-j", "REAPER_GK"], ["--logical-in", "br0", "-j", "REAPER_GK"]]
          and j["ipt"]["4"]["nat"]["PREROUTING"]["rules"][:2] == [["-i", "br52", "-j", "REAPER_GKN"], ["-i", "br0", "-j", "REAPER_GKN"]]
          and "REAPER_GK2" not in j["ebt"], in_force(j, BR2, True, (DEV[0],)) or j["ebt"]["FORWARD"])
    check("first arm: the same end state as the old sequence (stop, then arm)", view(e1) == b.ref(e1, "start"))
    check("first arm: the bridge rule list of that load is kept", os.path.exists(b.ROOT + "/tmp/gk/ebt.last") and b.failcount() == "0", b.failcount())
    # the firewall tail: nothing changed, hook.sh deferred
    r, calls = b.apply(defer=True)
    bad, ok = moments(b, e1, calls)
    check("firewall restart (nothing changed): in force after every single call", not bad and ok and r.returncode == 0, bad or "the replay does not end in the run's state")
    w = writes(calls)
    check("firewall restart: one load per family and table, no bridge write, no hook run, nothing placed at once but the SDN_FI rule",
          sorted(x for x in w if "restore" in x) == ["ip6tables-restore"] * 2 + ["iptables-restore"] * 2
          and not [x for x in w if x.startswith("ebtables")] and not [x for x in w if "restore" not in x and "SDN_FI" not in x], w)
    check("firewall restart: the same end state, and the bridge table was only read",
          view(b.get()) == view(e1) and [c["args"] for c in calls if c["tool"] == "ebtables"] == [["-L"]], [c["args"] for c in calls if c["tool"] == "ebtables"])
    check("firewall restart: the nat load deletes the jumps that are there and inserts them again, in one commit",
          all(len([c for c in calls if c["tool"] == t and "*nat" in c.get("stdin", "") and c["stdin"].count("-D PREROUTING -i br") == 2
                   and c["stdin"].count("-I PREROUTING 1 -i br") == 2 and ":REAPER_GKN - [0:0]" in c["stdin"]]) == 1 for t in ("iptables-restore", "ip6tables-restore")))
    keep = open(b.ROOT + "/tmp/gk/nat4.rst").read()
    check("firewall restart: the file kept for the nat reassert has the jumps and no -D line", keep.count("-I PREROUTING 1 -i br") == 2 and "-D " not in keep, keep[-300:])
    # the same, run by anybody else: hook.sh runs and finds nothing to change
    r, calls = b.apply()
    bad, ok = moments(b, e1, calls)
    check("re-apply outside the firewall tail: in force after every call, the front chains are not written (they are as wanted)",
          not bad and ok and not [x for x in writes(calls) if "hook" in x] and view(b.get()) == view(e1), bad or writes(calls))
    # three in a row end where one ended, and the old sequence too
    b.apply(); b.apply()
    check("three applies in a row: the state of the first", view(b.get()) == view(e1) and view(e1) == b.ref(e1, "start"))
    # the whole restart of the layer (restart_gk): no teardown either
    check("source: the service handler runs the teardown only for a plain stop, never in front of a start (restart_gk)", HANDLER_OK)
    r, calls = b.gkb(*RESTART)
    bad, ok = moments(b, e1, calls)
    check("restart of the layer as the service handler runs it (restart_gk): in force after every call", not bad and ok and view(b.get()) == view(e1), bad)
    b.nv_set(h_gk_rl=RL_A + "<%s>0" % DEV[5])
    pre = b.get()
    r, calls = b.gkb(*RESTART)
    bad, ok = moments(b, pre, calls)
    check("restart of the layer with a changed list (a guest pass ran out): in force after every call, the new decision in force at the end",
          not bad and ok and not in_force(json.loads(b.get()), BR2, True, (DEV[0], DEV[5])), bad)
    b.nv_set(h_gk_rl=RL_A); b.gkb(*RESTART)
    if QEMU_OK:
        rr = subprocess.run([QEMU, "-L", FS, FS + "/bin/busybox", "ash", "-n", b.AP], capture_output=True, text=True, timeout=60)
        check("the script parses under the router's BusyBox ash", rr.returncode == 0, rr.stderr)
    txt = open(b.AP).read()
    check("the script carries its marker line and no teardown", txt.count("# REAPER-GK-NOTEAR: nothing is taken down first") == 1 and "# ---- teardown ----" not in txt)


def g_devices(_):
    b, e1 = armed_box("dev")
    if not b.ok:
        return
    for lab, rl, blocked in (("a device approved", RL_A + "<%s>1" % DEV[4], (DEV[0],)),
                             ("a device blocked", RL_A + "<%s>0" % DEV[5], (DEV[0],)),
                             ("a guest pass ended (the device is blocked)", RL_A.replace("<%s>3" % DEV[3], "<%s>0" % DEV[3]), (DEV[0],)),
                             ("a device removed from the list", "<%s>0<%s>1" % (DEV[0], DEV[1]), (DEV[0],))):
        b.put(e1)
        b.nv_set(h_gk_rl=RL_A); b.gkb("refresh")          # the kept files of the start state
        pre = b.get()
        b.nv_set(h_gk_rl=rl)
        r, calls = b.gkb("refresh")
        bad, ok = moments(b, pre, calls, blocked=blocked)
        check("%s: in force after every call, the device blocked all along stays dropped" % lab, not bad and ok, bad or "replay differs")
        check("%s: the same end state as the old sequence with the new list" % lab, view(b.get()) == b.ref(pre, "start") and "REAPER_GK2" not in json.loads(b.get())["ebt"])
        w = [x for x in writes(calls) if x.startswith("ebtables")]
        check("%s: the bridge rules are built beside the chain in force, the old jumps go after the new ones, then the rename" % lab,
              w[:1] == ["ebtables -N REAPER_GK2 -P RETURN"] and w[-1:] == ["ebtables -E REAPER_GK2 REAPER_GK"]
              and w.index("ebtables -I FORWARD 1 --logical-in br0 -j REAPER_GK2") < w.index("ebtables -D FORWARD --logical-in br0 -j REAPER_GK")
              < w.index("ebtables -X REAPER_GK") if "ebtables -X REAPER_GK" in w and "ebtables -D FORWARD --logical-in br0 -j REAPER_GK" in w else False, w[:3] + w[-6:])
    # the new decision is in force at the end: the newly blocked device is dropped in every table
    j = json.loads(b.get())
    b.put(e1); b.nv_set(h_gk_rl=RL_A + "<%s>0" % DEV[5]); b.gkb("refresh")
    check("a device blocked: dropped in every table at the end", not in_force(json.loads(b.get()), BR2, True, (DEV[0], DEV[5])), in_force(json.loads(b.get()), BR2, True, (DEV[0], DEV[5])))


def g_nets(_):
    b, e1 = armed_box("net")
    if not b.ok:
        return
    one = "1,br0,br0,192.168.50.1,255.255.255.0,192.168.50.0,24,192.168.50.10,"
    three = MOD["BASE_NV"]["h_mtlan"] + ";1,br53,br53,192.168.53.1,255.255.255.0,192.168.53.0,24,,"
    b.nv_set(h_mtlan=one)
    r, calls = b.gkb("refresh")
    bad, ok = moments(b, e1, calls, bridges=("br0",))
    j = json.loads(b.get())
    left = [r_ for t in (j["ipt"]["4"]["filter"].get("REAPER_HOOK", {"rules": []}), j["ipt"]["6"]["filter"].get("REAPER_HOOK_F", {"rules": []}),
                         j["ipt"]["4"]["nat"]["PREROUTING"], j["ipt"]["6"]["nat"]["PREROUTING"], j["ebt"]["FORWARD"]) for r_ in t["rules"] if "br52" in r_]
    check("a network removed: the network that stays is in force after every call; no jump of the removed one is left in any table", not bad and ok and not left, bad or left)
    check("a network removed: the same end state as the old sequence", view(b.get()) == b.ref(e1, "start"))
    e2 = b.get()
    os.makedirs(b.ROOT + "/sys/class/net/br53", exist_ok=True)
    b.nv_set(h_mtlan=three)
    r, calls = b.gkb("refresh")
    bad, ok = moments(b, e2, calls, bridges=("br0",))
    check("two networks added: the old one in force after every call, all three in force at the end",
          not bad and ok and not in_force(json.loads(b.get()), ("br0", "br52", "br53"), True, (DEV[0],)), bad or in_force(json.loads(b.get()), ("br0", "br52", "br53"), True, (DEV[0],)))
    check("two networks added: the same end state as the old sequence", view(b.get()) == b.ref(e2, "start"))


def g_modes(_):
    b, e1 = armed_box("mode")
    if not b.ok:
        return
    sdn = lambda s: [r for r in json.loads(s)["ipt"]["4"]["filter"]["SDN_FI"]["rules"] if "DNAT" in r]
    check("hold unknown devices: the waiting-room rule is in SDN_FI", len(sdn(e1)) == 1, sdn(e1))
    b.nv_set(gk_default="1")
    r, calls = b.gkb("start")
    bad, ok = moments(b, e1, calls, held=False)
    e2 = b.get()
    check("switched to 'allow by default': chains and jumps in force after every call, the blocked device dropped all along", not bad and ok, bad or "replay differs")
    check("... the same end state as the old sequence; no DROP tail, no sinkhole redirect, no waiting-room rule left",
          view(e2) == b.ref(e1, "start") and not sdn(e2) and json.loads(e2)["ipt"]["4"]["filter"]["REAPER_GKF"]["rules"][-1:] != [["-j", "DROP"]]
          and not [r_ for r_ in json.loads(e2)["ipt"]["4"]["nat"]["REAPER_GKN"]["rules"] if "REDIRECT" in r_])
    b.nv_set(gk_default="0")
    r, calls = b.gkb("start")
    bad, ok = moments(b, e2, calls, held=False)
    check("switched back to holding unknown devices: in force after every call, and the first arm's state at the end", not bad and ok and view(b.get()) == view(e1), bad)
    for lab, nv in (("the waiting page off", dict(gk_captive="0")), ("a router without HTTPS", dict(http_enable="0"))):
        b.put(e1); b.nv_set(gk_captive="1", http_enable="1"); b.gkb("start")
        pre = b.get()
        b.nv_set(**nv)
        r, calls = b.gkb("start")
        bad, ok = moments(b, pre, calls)
        check("%s: in force after every call, the same end state as the old sequence" % lab, not bad and ok and view(b.get()) == b.ref(pre, "start"), bad)


def g_foreign(_):
    b, e1 = armed_box("frn")
    if not b.ok:
        return
    # a stock `ebtables -F`: every bridge chain empty, the jumps gone
    j = json.loads(e1)
    for c in j["ebt"].values():
        c["rules"] = []
    b.put(json.dumps(j))
    r, calls = b.apply()
    check("after a stock flush of the bridge table: the rules and the jumps are back as the first arm left them", view(b.get()) == view(e1) and b.failcount() == "0", b.failcount())
    # the nat table replaced by the stock restore, then rc's reassert, then the firewall tail's apply
    j = json.loads(e1)
    for fam in ("4",):
        j["ipt"][fam]["nat"] = {"PREROUTING": {"policy": "ACCEPT", "builtin": True, "rules": [["-i", "eth0", "-j", "VSERVER"]]},
                                "INPUT": {"policy": "ACCEPT", "builtin": True, "rules": []}, "OUTPUT": {"policy": "ACCEPT", "builtin": True, "rules": []},
                                "POSTROUTING": {"policy": "ACCEPT", "builtin": True, "rules": []}, "VSERVER": {"policy": None, "builtin": False, "rules": []}}
    b.put(json.dumps(j))
    b.gkb("natre")
    mid = b.get()
    check("after the nat table was replaced: the kept file puts chain, rules and jumps back in one load", view(mid) == view(e1), json.loads(mid)["ipt"]["4"]["nat"]["PREROUTING"])
    r, calls = b.apply(defer=True)
    bad, ok = moments(b, mid, calls)
    check("... and the apply that follows keeps everything in force", not bad and ok and view(b.get()) == view(e1), bad)
    # a jump that lost its place: a stock rule put ahead of ours in the bridge's FORWARD chain and in nat PREROUTING
    j = json.loads(e1)
    j["ebt"]["FORWARD"]["rules"].insert(0, ["-i", "eth9", "-j", "ACCEPT"])
    j["ipt"]["4"]["nat"]["PREROUTING"]["rules"].insert(0, ["-i", "eth9", "-j", "VSERVER"])
    pre = json.dumps(j)
    b.put(pre)
    r, calls = b.apply()
    bad, ok = moments(b, pre, calls)
    jj = json.loads(b.get())
    check("a rule put ahead of the jumps: in force after every call, and the jumps head their chains again",
          not bad and ok and jj["ebt"]["FORWARD"]["rules"][:2] == [["--logical-in", "br52", "-j", "REAPER_GK"], ["--logical-in", "br0", "-j", "REAPER_GK"]]
          and jj["ipt"]["4"]["nat"]["PREROUTING"]["rules"][:2] == [["-i", "br52", "-j", "REAPER_GKN"], ["-i", "br0", "-j", "REAPER_GKN"]], bad or jj["ebt"]["FORWARD"]["rules"])
    check("... the same end state as the old sequence", view(b.get()) == b.ref(pre, "start"))
    # a doubled nat jump (a raced apply): one per bridge again, inside the commit
    j = json.loads(e1)
    j["ipt"]["4"]["nat"]["PREROUTING"]["rules"].append(["-i", "br0", "-j", "REAPER_GKN"])
    pre = json.dumps(j)
    b.put(pre)
    r, calls = b.apply(defer=True)
    bad, ok = moments(b, pre, calls)
    check("a doubled nat jump: one per bridge again, moved inside the commit", not bad and ok and view(b.get()) == view(e1)
          and not [x for x in writes(calls) if "-t nat" in x], bad or writes(calls))
    # left-over second chain
    for lab, mk in (("not hooked (a part-built chain)", lambda e: e.update({"REAPER_GK2": {"policy": "RETURN", "builtin": False, "rules": [["-s", DEV[7], "-j", "DROP"]]}})),
                    ("hooked beside the old chain (the run died before it unhooked the old one)",
                     lambda e: (e.update({"REAPER_GK2": {"policy": "RETURN", "builtin": False, "rules": [list(x) for x in e["REAPER_GK"]["rules"]]}}),
                                [e["FORWARD"]["rules"].insert(0, ["--logical-in", x, "-j", "REAPER_GK2"]) for x in ("br0", "br52")])),
                    ("hooked alone (the run died before the rename)",
                     lambda e: (e.update({"REAPER_GK2": e.pop("REAPER_GK")}), [r_.__setitem__(-1, "REAPER_GK2") for r_ in e["FORWARD"]["rules"] if r_[-1] == "REAPER_GK"]))):
        j = json.loads(e1)
        mk(j["ebt"])
        pre = json.dumps(j)
        b.put(pre)
        r, calls = b.apply(defer=True)
        bad, ok = moments(b, pre, calls)
        check("a left-over second bridge chain, %s: in force after every call; one chain under its name at the end" % lab,
              not bad and ok and view(b.get()) == view(e1) and b.failcount() == "0", bad or (b.failcount(), sorted(json.loads(b.get())["ebt"])))


def g_refused(_):
    b, e1 = armed_box("ref")
    if not b.ok:
        return
    b.nv_set(h_gk_rl=RL_A + "<%s>1" % DEV[4])
    b.gkb("refresh"); want = b.get()
    b.put(e1); b.nv_set(h_gk_rl=RL_A); b.gkb("refresh")
    # refused the first time only: the second try loads it, no replay
    b.nv_set(h_gk_rl=RL_A + "<%s>1" % DEV[4])
    b.set_conf({"restore_refuse_first": 1})
    r, calls = b.gkb("refresh")
    bad, ok = moments(b, e1, calls)
    lg = b.syslog()
    check("a load refused once (another writer): tried again, loaded, no rule-by-rule replay; in force after every call",
          not bad and ok and "rebuild refused" not in lg and view(b.get()) == view(want) and b.failcount() == "0", bad or lg[-300:])
    # refused always: two tries per table, one log line per table, the replay reaches the same state
    b.set_conf({}); b.put(e1); b.nv_set(h_gk_rl=RL_A); b.gkb("refresh")
    b.nv_set(h_gk_rl=RL_A + "<%s>1" % DEV[4])
    b.set_conf({"restore_refuse": {"4": True, "6": True}})
    r, calls = b.gkb("refresh")
    lg = b.syslog()
    own = [c for c in calls if c["tool"].endswith("-restore") and ":REAPER_GK" in c.get("stdin", "")]
    check("every load refused: each table tried twice, one log line per table, and the replay ends in the same state (jumps included)",
          len(own) == 8 and lg.count("rebuild refused") == 4 and view(b.get()) == view(want) and b.failcount() == "0", (len(own), lg.count("rebuild refused"), b.failcount()))
    bad, ok = moments(b, e1, calls)
    check("every load refused: the bridge table and every jump stay in force all the same (only the replayed chains are empty while refilled)",
          ok is not None and not [x for x in bad if "jump" in x or "bridge" in x], bad)
    check("every load refused: no file is kept for the nat reassert", not os.path.exists(b.ROOT + "/tmp/gk/nat4.rst") and not os.path.exists(b.ROOT + "/tmp/gk/nat6.rst"))
    # a bridge rule the kernel refuses: counted, the switch still happens, the list is not kept - the next clean run writes it
    b.set_conf({}); b.put(e1); b.nv_set(h_gk_rl=RL_A); b.gkb("refresh")
    b.nv_set(h_gk_rl=RL_A + "<%s>1" % DEV[4])
    b.set_conf({"reject": [["eb", DEV[4]]]})
    r, calls = b.gkb("refresh")
    bad, ok = moments(b, e1, calls)
    check("a bridge rule that is refused: counted and logged, everything else in force after every call, the list of this load is not kept",
          not bad and b.failcount() == "1" and "rule add failed twice" in b.syslog() and not os.path.exists(b.ROOT + "/tmp/gk/ebt.last")
          and "REAPER_GK2" not in json.loads(b.get())["ebt"], bad or b.failcount())
    b.set_conf({})
    r, calls = b.apply()
    check("... and the next run builds the bridge chain again, whole", view(b.get()) == view(want) and b.failcount() == "0" and os.path.exists(b.ROOT + "/tmp/gk/ebt.last")
          and "ebtables -E REAPER_GK2 REAPER_GK" in writes(calls), b.failcount())
    # a jump of the new chain that cannot be placed: the old chain and its jumps stay
    b.put(e1); b.nv_set(h_gk_rl=RL_A); b.gkb("refresh")
    pre = b.get()
    b.nv_set(h_gk_rl=RL_A + "<%s>0" % DEV[5])
    b.set_conf({"reject": [["ebi", "REAPER_GK2"]]})
    r, calls = b.gkb("refresh")
    bad, ok = moments(b, pre, calls)
    j = json.loads(b.get())
    check("the new bridge chain cannot be hooked: the chain in force and its jumps stay, the working chain is removed, counted and logged",
          not bad and "REAPER_GK2" not in j["ebt"] and j["ebt"]["REAPER_GK"] == json.loads(pre)["ebt"]["REAPER_GK"] and j["ebt"]["FORWARD"] == json.loads(pre)["ebt"]["FORWARD"]
          and b.failcount() not in (None, "0") and "the new chain could not be hooked" in b.syslog(), bad or (b.failcount(), b.syslog()[-200:]))
    b.set_conf({})


def g_edges(_):
    b, e1 = armed_box("edge")
    if not b.ok:
        return
    # the LAN not ready: nothing is touched by the script; the start then takes the kept chains down (as stop-then-apply left it)
    b.nv_set(lan_ifname="")
    r, calls = b.apply()
    check("the LAN not ready: the script exits 1 before any call that writes", r.returncode == 1 and not writes(calls) and view(b.get()) == view(e1), writes(calls))
    b.gkb("start")
    j = json.loads(b.get())
    check("... and a start that defers leaves no chain and no jump of the layer behind",
          not [c for f in j["ipt"].values() for t in f.values() for c in t if c.startswith("REAPER_GK")] and not [c for c in j["ebt"] if c.startswith("REAPER_GK")]
          and not [r_ for r_ in j["ebt"]["FORWARD"]["rules"] if "REAPER_GK" in r_[-1]])
    # stop: nothing left, a half-switched bridge table included
    b.nv_set(lan_ifname="br0")
    j = json.loads(e1)
    j["ebt"]["REAPER_GK2"] = {"policy": "RETURN", "builtin": False, "rules": [["-j", "DROP"]]}
    j["ebt"]["FORWARD"]["rules"].insert(0, ["--logical-in", "br0", "-j", "REAPER_GK2"])
    b.put(json.dumps(j))
    open(b.ROOT + "/tmp/gk/ebt.last", "w").write("x\n"); open(b.ROOT + "/tmp/gk/sink.run", "w").write("x\n")
    b.gkb("stop")
    j = json.loads(b.get())
    check("stop: no chain, no jump, no kept list or sinkhole copy is left - a half-switched bridge table included",
          not [c for f in j["ipt"].values() for t in f.values() for c in t if c.startswith("REAPER_GK")] and not [c for c in j["ebt"] if c.startswith("REAPER_GK")]
          and not j["ebt"]["FORWARD"]["rules"] and not os.path.exists(b.ROOT + "/tmp/gk/ebt.last") and not os.path.exists(b.ROOT + "/tmp/gk/sink.run"), sorted(j["ebt"]))


def g_sink(_):
    b, e1 = armed_box("sink")
    if not b.ok:
        return
    conf, bin_, run_ = b.ROOT + "/tmp/gk/sink.conf", b.ROOT + "/tmp/gk/gksink", b.ROOT + "/tmp/gk/sink.run"
    # the script starts the sinkhole only from a conf that is root's; this run is not root: its own uid stands in
    mine = b.ROOT + "/apply_uid.sh"

    def own():
        t = open(b.AP).read()
        a = "awk '{print $3}')\" = 0 ]"
        assert t.count(a) == 1
        open(mine, "w").write(t.replace(a, "awk '{print $3}')\" = %d ]" % os.getuid()))

    def starts(calls):
        return len([c for c in calls if c["tool"] == "gksink" and c["args"] == ["-C", conf]])

    own()
    r, calls = b.apply(script=mine)
    check("sinkhole: none running - started once, and the conf it was started with is kept beside it",
          starts(calls) == 1 and os.path.exists(run_) and open(run_).read() == open(conf).read(), starts(calls))
    p = subprocess.Popen([bin_, "-C", conf], executable=PAUSE)
    try:
        time.sleep(0.2)
        r, calls = b.apply(script=mine)
        check("sinkhole: running from the same conf - left alone (not stopped, not started)", p.poll() is None and starts(calls) == 0, (p.poll(), starts(calls)))
        r, calls = b.gkb("refresh"); own()
        r, calls = b.apply(script=mine)
        check("sinkhole: the script written again with the same networks - still left alone", p.poll() is None and starts(calls) == 0, (p.poll(), starts(calls)))
        one = "1,br0,br0,192.168.50.1,255.255.255.0,192.168.50.0,24,192.168.50.10,"
        b.nv_set(h_mtlan=one)
        b.gkb("refresh")        # not root: this run can stop it (the conf changed) but does not start one
        own()
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        r, calls = b.apply(script=mine)
        check("sinkhole: the conf changed (a network removed) - the old instance is stopped and a new one started from the new conf",
              p.poll() is not None and starts(calls) == 1 and open(run_).read() == open(conf).read() and "interface=br52" not in open(conf).read(), (p.poll(), starts(calls)))
    finally:
        if p.poll() is None:
            p.kill()
    p = subprocess.Popen([bin_, "-C", conf], executable=PAUSE)
    try:
        time.sleep(0.2)
        b.nv_set(gk_default="1")
        r, calls = b.gkb("start")
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        check("sinkhole: 'allow by default' - stopped, its kept conf removed, none started", p.poll() is not None and not os.path.exists(run_) and starts(calls) == 0, (p.poll(), starts(calls)))
    finally:
        if p.poll() is None:
            p.kill()


def g_recover(_):
    """2027-01-01 (pre-release review C-2, C-3, C-4, C-6): a run that ended half-way, two runs at once, the waiting-room rule"""
    import fcntl, threading
    b, e1 = armed_box("rec")
    if not b.ok:
        return
    gkc = sl(gk, "#define GK_SH_BATCH_COMMIT", "#define GK_SH_LOCK") if "#define GK_SH_LOCK" in gk else ""
    check("source: the kept bridge list is removed before the chain is touched; the script takes its own lock after the LAN checks; the sinkhole does not inherit it",
          gkc.find('"  rm -f " GK_EBT_LAST "\\n"') > 0 and gkc.find('"  rm -f " GK_EBT_LAST "\\n"') < gkc.find("ebtables -N REAPER_GK2 -P RETURN")
          and "fputs(GK_SH_JUMPS, f);\n\tfputs(GK_SH_LOCK, f);" in gk and '" -C " GK_SINK_CONF " 8>&- || logger' in gk)
    # C-3: a left-over second chain hooked for ONE of two bridges
    j = json.loads(e1)
    j["ebt"]["REAPER_GK2"] = {"policy": "RETURN", "builtin": False, "rules": [list(x) for x in j["ebt"]["REAPER_GK"]["rules"]]}
    j["ebt"]["FORWARD"]["rules"].insert(0, ["--logical-in", "br0", "-j", "REAPER_GK2"])
    pre = json.dumps(j)
    b.put(pre)
    r, calls = b.apply(defer=True)
    bad, ok = moments(b, pre, calls)
    check("a left-over second chain hooked for one of two bridges, the old chain whole: the old chain stays in force for both after every call; one chain at the end",
          not bad and ok and view(b.get()) == view(e1) and b.failcount() == "0", bad or sorted(json.loads(b.get())["ebt"]))
    j = json.loads(pre)
    j["ebt"]["FORWARD"]["rules"] = [r_ for r_ in j["ebt"]["FORWARD"]["rules"] if r_ != ["--logical-in", "br52", "-j", "REAPER_GK"]]
    pre = json.dumps(j)                       # br52 has no jump at all: the run that died had taken it out
    b.put(pre)
    r, calls = b.apply(defer=True)
    bad, ok = moments(b, pre, calls, bridges=("br0",))
    st = None
    for c, st in replay(pre, calls, b.conf):
        if c["tool"] == "ebtables" and [x for x in c["args"] if x in ("-I", "-D", "-E", "-X", "-F", "-N")]:
            break                              # the state after the FIRST bridge write of the run
    first = in_force(st, BR2, True, (DEV[0],)) if st else ["no write"]
    check("... the old chain has lost a bridge's jump: the left-over gets its missing jump FIRST, then the old remnants go; in force after every call",
          not bad and ok and not [x for x in first if x.startswith("bridge")] and view(b.get()) == view(e1), bad or first)
    # second review 2027-01-01, C2-2: a left-over that was EMPTIED by a clean-up whose delete failed is still hooked. With the
    # old chain short of one bridge's jump it was taken for "what protects": the old chain went, and br0 had no bridge rule
    # until the new chain was built. A frame of a bridge meets every jump for it in order; an empty chain returns.
    def whole_met(st, bridges):
        e, miss = st["ebt"], []
        for b_ in bridges:
            tg = [r_[-1] for r_ in e["FORWARD"]["rules"] if r_[:2] == ["--logical-in", b_] and r_[-2] == "-j" and r_[-1].startswith("REAPER_GK") and r_[-1] in e]
            if not [t_ for t_ in tg if e[t_]["rules"][-1:] == [["-j", "DROP"]] and ["-s", DEV[0], "-j", "DROP"] in e[t_]["rules"]]:
                miss.append("%s: no whole chain met (%s)" % (b_, tg))
        return miss
    j = json.loads(e1)
    j["ebt"]["REAPER_GK2"] = {"policy": "RETURN", "builtin": False, "rules": []}
    j["ebt"]["FORWARD"]["rules"] = [["--logical-in", "br0", "-j", "REAPER_GK2"], ["--logical-in", "br0", "-j", "REAPER_GK"]]
    pre = json.dumps(j)
    b.put(pre)
    r, calls = b.apply(defer=True)
    gaps = ["after call %d (%s)" % (i + 1, " ".join(c["args"])[:70]) for i, (c, st) in enumerate(replay(pre, calls, b.conf))
            if c["tool"] == "ebtables" and whole_met(st, ("br0",))]
    check("a left-over second chain that was emptied and is still hooked, the old chain short of one bridge's jump: the empty chain is not taken for the one that protects - br0 meets a whole chain after every bridge call; one chain at the end",
          not whole_met(json.loads(pre), ("br0",)) and not gaps and view(b.get()) == view(e1) and b.failcount() == "0", (len(gaps), gaps[:2]))
    # second review C2-1: the teardown in C waits for a live run of the script
    td = sl(gk, "static void gk_teardown_rules(void)", "static void gk_stop(int teardown);")
    check("source: the teardown takes the script's lock first (a run that outlived gkd ends before the rules go), and removes the kept files once more after it",
          "\t\tGK_SH_LOCK_TD\n\t\tREAPER_NV_HELPER" in td and td.count("unlink(GK_EBT_LAST);") == 2 and td.count('unlink(GK_DIR "/nat4.rst");') == 2
          and td.index("GK_SH_LOCK_TD\n") < td.index('"fc flush 2>/dev/null");') < td.rindex("unlink(GK_EBT_LAST);"))
    # third review 2027-01-01, C3-1: the lock puts the teardown after a run that HOLDS it; a run that reaches the lock a moment
    # later waited, and then built every rule again with Gatekeeper off. rc now removes the script before the teardown, and a
    # run that finds its script gone when it has the lock ends there.
    kept = b.ROOT + "/kept_apply.sh"
    shutil.copy2(b.AP, kept); os.unlink(b.AP)
    j = json.loads(e1); j["ebt"].pop("REAPER_GK"); j["ebt"]["FORWARD"]["rules"] = []      # the bridge part as a teardown leaves it
    down = json.dumps(j); b.put(down)
    r, calls = b.apply(script=kept)
    check("a run whose script was withdrawn while it waited ends after its lock: no table is touched, nothing is built again",
          r.returncode == 0 and not writes(calls) and view(b.get()) == view(down), (r.returncode, writes(calls)[:3]))
    shutil.copy2(kept, b.AP); os.unlink(kept); b.put(e1)
    stp = gk[gk.index("static void gk_stop(int teardown)\n{"):]; stp = stp[:stp.index("unlink(GK_STAMP);")]
    check("source: rc removes the script before the teardown; the script asks for its own file right after the lock, before anything is read or built",
          stp.index("unlink(GK_APPLY);") < stp.index("gk_teardown_rules();") and stp.count("unlink(GK_APPLY);") == 1
          and gk.index("fputs(GK_SH_LOCK, f);") < gk.index('fputs("[ -f " GK_APPLY " ] || exit 0\\n", f);') < gk.index("fputs(GK_SH_BATCH_BEGIN, f);"))
    check("source: the teardown has a warning of its own for a run that did not end (the script's sentence would be untrue there)",
          "#define GK_SH_LOCK_TD GK_SH_LOCK_A" in gk and "the rules are taken down beside it" in gk
          and gk.count("another run of the rule script did not end in time - this run goes on beside it") == 1)
    # C-4: a run that ends right after the rename, before the list is kept
    b.put(e1); b.nv_set(h_gk_rl=RL_A); b.gkb("refresh")
    l1 = RL_A.replace("<%s>1" % DEV[1], "<%s>0" % DEV[1])        # the approved device blocked: one bridge rule either way
    b.nv_set(h_gk_rl=l1)
    b.gkb("refresh")                                               # writes the script for l1 (and applies it)
    t = open(b.AP).read()                                          # the script of the run that will be cut short
    b.put(e1); b.nv_set(h_gk_rl=RL_A); b.gkb("refresh"); b.nv_set(h_gk_rl=l1)      # back to the state and kept list of before
    cut = "REAPER_GK 2>/dev/null; then\n    _gkje=1;"
    check("the generated script has the rename step where the test expects it", t.count(cut) == 1)
    killed = b.ROOT + "/apply_killed.sh"
    open(killed, "w").write(t.replace(cut, "REAPER_GK 2>/dev/null; then\n    exit 9; _gkje=1;"))
    r, calls = b.apply(script=killed)
    live1 = json.loads(b.get())["ebt"]["REAPER_GK"]["rules"]
    check("a run that ends right after the rename leaves NO kept list beside the new chain",
          r.returncode == 9 and ["-s", DEV[1], "-j", "DROP"] in live1 and not os.path.exists(b.ROOT + "/tmp/gk/ebt.last"), (r.returncode, os.path.exists(b.ROOT + "/tmp/gk/ebt.last")))
    b.nv_set(h_gk_rl=RL_A)
    r, calls = b.gkb("refresh")
    check("... so going back to the list of before (same number of rules) rebuilds the bridge chain: it follows the list again",
          ["-s", DEV[1], "-j", "RETURN"] in json.loads(b.get())["ebt"]["REAPER_GK"]["rules"] and view(b.get()) == view(e1), json.loads(b.get())["ebt"]["REAPER_GK"]["rules"][:6])
    # C-2: the script's own lock
    lk = b.ROOT + "/tmp/gk/apply.lock"
    r, calls = b.apply(defer=True)
    check("the lock: a run alone takes it and says nothing", r.returncode == 0 and os.path.exists(lk) and "did not end in time" not in b.syslog())
    fh = open(lk, "a")
    fcntl.flock(fh, fcntl.LOCK_EX)
    t0 = time.time()
    threading.Timer(1.2, lambda: fcntl.flock(fh, fcntl.LOCK_UN)).start()
    r, calls = b.apply(defer=True, env={"GK_LOCK_WAIT": "20"})
    dt = time.time() - t0
    check("the lock: a run that finds it held waits for the other run and then does its work (no warning)",
          r.returncode == 0 and 1.0 <= dt < 15 and "did not end in time" not in b.syslog() and view(b.get()) == view(e1), (r.returncode, round(dt, 1), b.syslog()[-200:]))
    fcntl.flock(fh, fcntl.LOCK_EX)
    t0 = time.time()
    r, calls = b.apply(defer=True, env={"GK_LOCK_WAIT": "2"})
    dt = time.time() - t0
    fcntl.flock(fh, fcntl.LOCK_UN); fh.close()
    check("the lock: held past the limit - one warning, and the run goes on and ends whole",
          r.returncode == 0 and dt >= 2 and b.syslog().count("did not end in time") == 1 and view(b.get()) == view(e1) and b.failcount() == "0", (r.returncode, round(dt, 1)))
    # C-6: the waiting-room rule follows "hold unknown devices"
    gkd_c = ""
    try:
        gkd_c = rd("gkd/gkd.c")
    except OSError:
        pass
    sd = open(b.ROOT + "/tmp/gk/sdnfi.sh").read()
    check("the waiting-room rule is put in only while unknown devices are held, and the daemon's probe asks the same",
          '[ "$(_nv gk_default)" != 1 ]' in sd and '[ \\"$GKDEF\\" != 1 ]' in gkd_c and 'GKDEF=%d; ' in gkd_c)


def g_busybox(_):
    """the text tools of the new lines, under the router's BusyBox, on a listing in the router's own format"""
    if not QEMU_OK:
        return
    d = tempfile.mkdtemp(prefix="bb_", dir=ALLW)
    open(d + "/el", "w").write("Bridge table: filter\n\nBridge chain: INPUT, entries: 0, policy: ACCEPT\n\nBridge chain: FORWARD, entries: 3, policy: ACCEPT\n"
                               "--logical-in br52 -j REAPER_GK\n--logical-in br0 -j REAPER_GK\n-i eth9 -j ACCEPT\n\nBridge chain: OUTPUT, entries: 0, policy: ACCEPT\n\n"
                               "Bridge chain: REAPER_GK, entries: 2, policy: RETURN\n-s 2:aa:bb:cc:0:10 -j DROP\n-j DROP\n")
    open(d + "/a", "w").write("-s 02:aa -j DROP\n-j DROP\n"); open(d + "/b", "w").write("-s 02:aa -j DROP\n-j DROP\n"); open(d + "/c", "w").write("-j DROP\n")
    open(d + "/nat", "w").write("-P PREROUTING ACCEPT\n-A PREROUTING -i br52 -j REAPER_GKN\n-A PREROUTING -i eth0 -j VSERVER\n-A PREROUTING -i br0 -j REAPER_GKN\n")
    lines = re.findall(r'"((?:[^"\\]|\\.)*)"', sl(gk, "#define GK_SH_BATCH_COMMIT", "#define GK_SH_JUMPS"))
    awk = [x for x in lines if "_ef=$(awk " in x]
    check("the listing line of the bridge step can be read out of the source", len(awk) == 1)
    if len(awk) != 1:
        return
    aw = awk[0].encode().decode("unicode_escape").strip()
    aw = aw[aw.index("awk "):aw.rindex(" \"$GKB.el\"")]
    sh = "\n".join([
        "cd %s" % d,
        "echo A; %s el" % aw,
        "echo B; sed -n 's/^Bridge chain: REAPER_GK, entries: \\([0-9]*\\),.*/\\1/p' el",
        "echo C; grep -c '^Bridge chain: REAPER_GK2,' el; grep -c '' a; : > e; grep -c '' e",
        "echo D; cmp -s a b && echo same; cmp -s a c || echo differs; cmp -s a nofile || echo nofile",
        "echo E; sed -e '/^Bridge /d' -e '/^$/d' -e 's/ *$//' el | head -n 2; sed 's/ *$//' el | grep -- \" -j REAPER_GK\\$\" | head -n 1",
        "echo F; sed -n 's/^-A \\(PREROUTING .* -j REAPER_GKN\\)$/-D \\1/p' nat; grep '^-A ' nat | grep -n -- ' -j REAPER_GKN$' | cut -d: -f1 | sort -rn",
        "echo G; printf '%s' '--logical-in br0 -j REAPER_GK' | tr -d -- '-A-Za-z0-9_. '; echo \"[$(printf '%s' 'x;y' | tr -d -- '-A-Za-z0-9_. ')]\"",
        "_nl='\n'; _w=''; for i in br0 br52; do _w=\"--logical-in $i -j REAPER_GK${_w:+$_nl$_w}\"; done; echo H; echo \"$_w\"", ""])
    open(d + "/t.sh", "w").write(sh)
    host = subprocess.run([DASH, d + "/t.sh"], capture_output=True, text=True, timeout=60)
    bb = subprocess.run([QEMU, "-L", FS, FS + "/bin/busybox", "ash", d + "/t.sh"], capture_output=True, text=True, timeout=120)
    want = "A\n--logical-in br52 -j REAPER_GK\n--logical-in br0 -j REAPER_GK\n-i eth9 -j ACCEPT\nB\n2\nC\n0\n2\n0\nD\nsame\ndiffers\nnofile\nE\n--logical-in br52 -j REAPER_GK\n" \
           "--logical-in br0 -j REAPER_GK\n--logical-in br52 -j REAPER_GK\nF\n-D PREROUTING -i br52 -j REAPER_GKN\n-D PREROUTING -i br0 -j REAPER_GKN\n3\n1\nG\n[;]\nH\n" \
           "--logical-in br52 -j REAPER_GK\n--logical-in br0 -j REAPER_GK\n"
    check("the text tools of the new lines answer as expected on the host", host.stdout == want, host.stdout + host.stderr)
    check("... and the router's BusyBox (awk, sed, grep, cmp, head, sort, cut, tr) answers the same on a listing in the router's format", bb.stdout == want, bb.stdout[-600:] + bb.stderr[-300:])


FS = os.path.normpath(os.path.join(SRC, "..", "..", "src-rt-5.04behnd.4916", "targets", "96813GW", "fs"))
QEMU = shutil.which("qemu-arm-static")
QEMU_OK = bool(QEMU and os.path.isfile(FS + "/bin/busybox"))
GROUPS = [g_same, g_devices, g_nets, g_modes, g_foreign, g_refused, g_edges, g_sink, g_recover, g_busybox]
ONLY = os.environ.get("GKNT_ONLY", "")
todo = [g for g in GROUPS if not ONLY or g.__name__ in ONLY.split(",")]
errs = []


def guarded(g):
    try:
        g(None)
    except Exception as e:      # a crash in a group is a failure of the test, with the place
        import traceback
        errs.append("%s: %s" % (g.__name__, traceback.format_exc()[-1500:]))


with ThreadPoolExecutor(max_workers=min(len(todo), int(os.environ.get("GKNT_JOBS", "6")))) as ex:
    list(ex.map(guarded, todo))
shutil.rmtree(ALLW, ignore_errors=True)
for e in errs:
    check("the group ran to its end", False, e)
fails = 0
for name, ok, detail in RES:
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        fails += 1
if fails:
    print("\n%d check(s) failed:" % fails)
    for name, ok, detail in RES:
        if not ok:
            print("  - " + name + (" - " + detail if detail else ""))
    sys.exit(1)
print("\nall %d checks passed" % len(RES))
sys.exit(0)
