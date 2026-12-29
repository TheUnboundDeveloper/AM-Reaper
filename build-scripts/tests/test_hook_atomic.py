#!/usr/bin/env python3
"""The firewall hook loads its front chains in one step, and a guest's connection to the router is judged packet by
packet (review 2026-12-10, C-1).

WHY.
  Every Reaper firewall layer (Warden, guest isolation, Gatekeeper, the rules engine) ends its apply with one script,
  hook.sh. It puts the layers' jumps into three front chains in a fixed order and pins one jump to each front chain
  near the top of INPUT, FORWARD and OUTPUT. Up to v4.0.0 it did that rule by rule: it emptied a front chain, put the
  jumps back one tool call at a time, then took the jump out of the base chain and inserted it again. While those
  calls ran, a packet met the base chain with a part of the layers, or with none of them. And the first rule of the
  guest chain let every packet of an existing connection through, so a guest that reached a router service in such a
  moment kept that connection for as long as it liked.

WHAT CHANGED.
  REAPER-HOOK-ATOMIC  hook.sh reads the table once and hands everything that has to change to ONE
                      iptables-restore --noflush per family: a front chain whose jumps differ is emptied and filled
                      inside the commit, a base-chain jump that stands at the wrong place is deleted and inserted in
                      the same commit. What already is as wanted is not named; a run that changes nothing writes
                      nothing. A refused load is tried once more from a fresh read; after that the old rule-by-rule
                      path runs for that family, with one log line.
  REAPER-GUEST-CTDIR  the first rule of the guest chain passes only the ANSWERS to what the router itself opened
                      (--ctdir REPLY); a second rule keeps ICMP errors of a tracked connection. Every packet a guest
                      sends is judged by the port rules (DNS, DHCP, the portal and waiting-room ports), which hold
                      for the first packet and for every later one.

WHAT IT DOES. Lifts the text of hook.sh out of rc/reaper_hook.c and runs it under sh and, when it is installed, under
busybox ash, against stand-ins for iptables, ip6tables and their restore tools that keep a rule state in files and
record every call. Thirteen start states (a fresh table, everything in place, a layer added, a layer gone, a jump
displaced by a broad rule, a narrow rule ahead, a declared chain ahead, doubled jumps, a changed Gatekeeper interface
list, no layer at all; a refused load, a failed table read, a chain that vanishes between the read and the load) and
two more (one family in place and the other fresh, a rule that is not ours in a front chain): for each, the calls
made, the text of the load, and the end state - which must be the state the rule-by-rule path leaves from the same
start, and the state the fixed order asks for. Then it builds the guest rule
writer of rc/reaper_guest.c on the host and walks packets through the chain to the router: the flows a guest needs,
as a first and as a later packet, and the connections a guest must not keep.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router - or no cc / sh).

2026-12-11 (REAPER-PBR-DNSGUARD): Policy Routing's lookup guard REAPER_PBRD joins the INPUT front chain after
Gatekeeper and before the rules engine, in both paths.
"""
import copy, json, os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "reaper_hook.c")) or not os.path.isfile(os.path.join(SRC, "rc", "reaper_guest.c")):
    skip("no router tree with rc/reaper_hook.c (argv[1] or REAPER_ROUTER_SRC)")
CC = shutil.which("gcc") or shutil.which("cc")
SH = shutil.which("dash") or shutil.which("sh")
BB = shutil.which("busybox")
if not CC or not SH:
    skip("no C compiler or no POSIX sh on the host")
SHELLS = [("sh", [SH])] + ([("ash", [BB, "ash"])] if BB else [])
if not BB:
    print("note: busybox is not installed - hook.sh runs under sh only")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:700] if detail else ""))

def rd(*rel):
    p = os.path.join(SRC, *rel)
    return open(p, encoding="latin1").read() if os.path.isfile(p) else ""
def wr(path, text, mode=None):
    with open(path, "w", encoding="latin1", newline="\n") as f:
        f.write(text)
    if mode:
        os.chmod(path, mode)

# ------------------------------------------------------------------------------------------------ the script text
def macros_of(header):
    m = {}
    for line in header.splitlines():
        mm = re.match(r'\s*#define\s+([A-Za-z_][A-Za-z0-9_]*)\s+(.*)$', line)
        if not mm:
            continue
        name, rest = mm.group(1), mm.group(2)
        parts = re.findall(r'"((?:[^"\\]|\\.)*)"|([A-Za-z_][A-Za-z0-9_]*)', rest)
        if not parts or not any(s for s, _ in parts):
            continue
        val, okay = "", True
        for s, ident in parts:
            if ident:
                if ident in m:
                    val += m[ident]
                else:
                    okay = False
                    break
            else:
                val += s
        if okay:
            m[name] = val
    return m

def c_unescape(s):
    out, i = [], 0
    table = {"n": "\n", "t": "\t", '"': '"', "\\": "\\", "'": "'", "r": "\r"}
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s):
            out.append(table.get(s[i + 1], "\\" + s[i + 1])); i += 2
        else:
            out.append(s[i]); i += 1
    return "".join(out)

def lifted_script(csrc, needle, macros):
    """the C string literals of the fputs() call that holds `needle`, joined; strings, comments and macro names are
    taken in order, so a comment between two literals drops out and a macro of reaper_hook.h is put in"""
    at = csrc.find(needle)
    start = csrc.rfind("fputs(", 0, at) if at >= 0 else -1
    end = csrc.find(", f);", at) if at >= 0 else -1
    if start < 0 or end < 0:
        return ""
    text = ""
    for m in re.finditer(r'"((?:[^"\\]|\\.)*)"|(/\*.*?\*/)|([A-Za-z_][A-Za-z0-9_]*)', csrc[start + 6:end], re.S):
        if m.group(1) is not None:
            text += c_unescape(m.group(1))
        elif m.group(3) is not None:
            text += c_unescape(macros.get(m.group(3), ""))
    return text

MAC = macros_of(rd("rc", "reaper_hook.h"))
HOOK = lifted_script(rd("rc", "reaper_hook.c"), "_front_pos()", MAC)
check("hook.sh is lifted from rc/reaper_hook.c with the names of rc/reaper_hook.h",
      HOOK.startswith("#!/bin/sh\n") and HOOK.rstrip().endswith("exit $_hrc")
      and all(MAC.get(k) for k in ("REAPER_HOOK_DIR", "GK_IFS_FILE", "REAPER_FRONT_EXEMPT", "REAPER_HOOK_IN", "REAPER_HOOK_FWD", "REAPER_HOOK_OUT")),
      HOOK[:200])
if fails:
    print("\n%d FAILED:" % len(fails))
    for f in fails:
        print("  " + f)
    sys.exit(1)
HIN, HFW, HOUT = MAC["REAPER_HOOK_IN"], MAC["REAPER_HOOK_FWD"], MAC["REAPER_HOOK_OUT"]
FRONT = {"INPUT": HIN, "FORWARD": HFW, "OUTPUT": HOUT}

# The rule-by-rule path is the reference: the function the script keeps for a refused load, run for both families.
# (A tree from before this change has no such function: its whole script is that path, and the checks on the calls
# below fail there.)
MAIN = "\nfor T in iptables ip6tables; do\n"
HAS_LEGACY = "_hook_legacy() {" in HOOK
REF = (HOOK[:HOOK.rfind(MAIN)] + '\nfor T in iptables ip6tables; do _hook_legacy "$T"; done\nexit 0\n') if HAS_LEGACY else HOOK
leg = HOOK[HOOK.find("_hook_legacy() {"):HOOK.find("\n}\n", HOOK.find("_hook_legacy() {"))] if HAS_LEGACY else ""
tail = HOOK[HOOK.rfind(MAIN):]
check("source: the rule-by-rule path is kept as a function of one family (flush, one append per layer, delete every jump, insert)",
      HAS_LEGACY and 'T="$1"' in leg and '$T -F "$C"' in leg and 'while $T -D "$H" -j "$C" 2>/dev/null; do :; done' in leg
      and '$T -I "$H" "$_pos" -j "$C"' in leg and leg.count("$T -A \"$C\"") == 12, leg[:300])   # 12 since 2026-12-11 (REAPER_PBRD)
# 2026-12-11 (REAPER-PBR-DNSGUARD): Policy Routing's lookup guard joins the INPUT front chain after Gatekeeper and
# before the rules engine (deny-only, ahead of the one layer that can ACCEPT), in both paths
for _nm, _t in (("rule-by-rule", leg), ("one-step", HOOK[HOOK.find("_hook_payload() {"):])):
    _a, _b, _c = _t.find("REAPER_GKI"), _t.find("REAPER_PBRD"), _t.find("REAPER_FWI")
    check("source (%s path): REAPER_PBRD is placed in INPUT after Gatekeeper and before the rules engine, only when it exists" % _nm,
          0 < _a < _b < _c and _t.count("REAPER_PBRD") == 2, (_a, _b, _c))
# 2026-12-20 (review C-4, REAPER-HOOK-CHECK): five tries with a doubling pause, then the rule-by-rule path
check("source: the main loop calls it only after five refused tries, behind one log line; nothing else in the loop writes a rule",
      tail.count("_hook_legacy") == 1 and tail.find('if [ "$_ok" != 1 ]; then') < tail.find("front chains were not loaded in one step") < tail.find('_hook_legacy "$T"')
      and '[ "$_try" -lt 5 ]' in tail and '_us=$((_us * 2))' in tail and "$T-restore --noflush" in tail
      and not re.search(r"\$T -[AIDFNX] ", tail), tail[:400])
pay = HOOK[HOOK.find("_hook_payload() {"):HOOK.find("\n}\n", HOOK.find("_hook_payload() {"))] if "_hook_payload() {" in HOOK else ""
check("source: the load is built from ONE table read into a file of the private directory; no tool call in it writes a rule",
      pay.count('$T -S > "$_af"') == 1 and "$T -S" not in pay.replace('$T -S > "$_af"', "") and not re.search(r"\$T -[AIDFNX] ", pay)
      and ('_af="' + MAC["REAPER_HOOK_DIR"] + '/hook.t.$$"') in HOOK and 'rm -f "$_af"' in tail, pay[:300])

# ------------------------------------------------------------------------------------------------ the stand-ins
# One program under four names. The rule state of a family is a JSON file: the policies, the user chains in the order
# they were made, and per chain the rules as the text `iptables -S` prints after the chain name. A load is applied to
# a copy and saved at COMMIT, or not at all - as the kernel takes a table. A rule that jumps to a chain that is not
# there is refused, as the kernel refuses it. Every call is one JSON line in calls.log.
FAKE = r'''#!%s -S
import json, os, sys
D = os.environ["HA_DIR"]
tool = os.path.basename(sys.argv[0]); args = sys.argv[1:]
fam = "6" if tool.startswith("ip6") else "4"
BUILTIN = ("INPUT", "FORWARD", "OUTPUT")
TARGETS = ("ACCEPT", "DROP", "RETURN", "REJECT", "LOG")
class Err(Exception):
    pass
def load():
    with open(D + "/st." + fam) as f:
        return json.load(f)
def save(st):
    with open(D + "/st." + fam + ".tmp", "w") as f:
        json.dump(st, f)
    os.rename(D + "/st." + fam + ".tmp", D + "/st." + fam)
def note(rc, data=None):
    with open(D + "/calls.log", "a") as f:
        f.write(json.dumps({"t": tool, "a": args, "in": data, "rc": rc}) + "\n")
def chains(st):
    return list(BUILTIN) + st["order"]
def target_ok(st, toks):
    for i, t in enumerate(toks):
        if t in ("-j", "-g"):
            tg = toks[i + 1] if i + 1 < len(toks) else ""
            if tg not in TARGETS and tg not in st["rules"]:
                raise Err("no chain/target " + tg)
def op(st, a):
    out = []
    if a[:2] == ["-t", "filter"]:
        a = a[2:]
    if not a:
        raise Err("no command")
    cmd = a[0]
    if cmd in ("-A", "-I", "-D", "-C"):
        ch = a[1] if len(a) > 1 else ""
        if ch not in st["rules"]:
            raise Err("no chain " + ch)
        rest = a[2:]
        R = st["rules"][ch]
        if cmd == "-I":
            pos = 1
            if rest and rest[0].isdigit():
                pos = int(rest[0]); rest = rest[1:]
            target_ok(st, rest)
            if pos < 1 or pos > len(R) + 1:
                raise Err("index of insertion too big")
            R.insert(pos - 1, " ".join(rest))
        elif cmd == "-A":
            target_ok(st, rest)
            R.append(" ".join(rest))
        else:
            if " ".join(rest) not in R:
                raise Err("no such rule")
            if cmd == "-D":
                R.remove(" ".join(rest))
    elif cmd == "-N":
        if len(a) < 2 or a[1] in st["rules"]:
            raise Err("chain exists")
        st["order"].append(a[1]); st["rules"][a[1]] = []
    elif cmd == "-F":
        if len(a) < 2 or a[1] not in st["rules"]:
            raise Err("no chain")
        st["rules"][a[1]] = []
    elif cmd == "-X":
        if len(a) < 2 or a[1] not in st["order"] or st["rules"][a[1]]:
            raise Err("no chain, or not empty")
        if any(r.endswith(" " + a[1]) or r == "-j " + a[1] for R in st["rules"].values() for r in R):
            raise Err("too many links")
        st["order"].remove(a[1]); del st["rules"][a[1]]
    elif cmd == "-S":
        if len(a) > 1 and a[1] not in st["rules"]:
            raise Err("no chain")
        names = [a[1]] if len(a) > 1 else chains(st)
        for c in names:
            out.append("-P %%s %%s" %% (c, st["policy"][c]) if c in BUILTIN else "-N " + c)
        for c in names:
            out += ["-A %%s %%s" %% (c, r) for r in st["rules"][c]]
    elif cmd in ("-nL", "-L"):
        if len(a) > 1 and a[1] not in st["rules"]:
            raise Err("no chain")
        out.append("Chain")
    else:
        raise Err("unknown command " + cmd)
    return out
def flag(name):
    p = D + "/" + name + "." + fam
    return open(p).read().strip() if os.path.exists(p) else ""
try:
    if tool.endswith("-restore"):
        data = sys.stdin.read()
        n = flag("refuse")
        if n and int(n) > 0:
            open(D + "/refuse." + fam, "w").write(str(int(n) - 1))
            raise Err("load refused (forced)")
        gone = flag("race")
        if gone:
            os.remove(D + "/race." + fam)
            st = load()
            if gone in st["order"]:
                st["order"].remove(gone); del st["rules"][gone]
                for c in st["rules"]:
                    st["rules"][c] = [r for r in st["rules"][c] if not r.endswith("-j " + gone)]
                save(st)
        work = load()
        intable = False; done = False
        for line in data.split("\n"):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("*"):
                if line != "*filter" or intable:
                    raise Err("table")
                intable = True
                if "--noflush" not in args and "-n" not in args:
                    work = {"policy": work["policy"], "order": [], "rules": {c: [] for c in BUILTIN}}
            elif not intable:
                raise Err("no table")
            elif line == "COMMIT":
                intable = False; done = True
            elif line.startswith(":"):
                p = line[1:].split()
                if p[0] in BUILTIN:
                    if p[1] != "-":
                        work["policy"][p[0]] = p[1]
                elif p[0] in work["rules"]:
                    work["rules"][p[0]] = []
                else:
                    work["order"].append(p[0]); work["rules"][p[0]] = []
            else:
                t = line.split()
                if t[0] not in ("-A", "-I", "-D"):
                    raise Err("line " + line)
                op(work, t)
        if not done or intable:
            raise Err("no COMMIT")
        save(work)
        note(0, data)
    else:
        if args == ["-S"] and flag("noread"):
            raise Err("table read failed (forced)")
        fa = flag("failA")
        if fa and args[:1] == ["-A"] and args[-1] == fa.split(":")[0] and int(fa.split(":")[1]) > 0:
            open(D + "/failA." + fam, "w").write(fa.split(":")[0] + ":" + str(int(fa.split(":")[1]) - 1))
            raise Err("rule refused (forced)")
        st = load()
        out = op(st, list(args))
        if args and args[0] in ("-A", "-I", "-D", "-N", "-F", "-X"):
            save(st)
        note(0)
        if out:
            sys.stdout.write("\n".join(out) + "\n")
except Err as e:
    note(1, data if tool.endswith("-restore") else None)
    sys.stderr.write("%%s: %%s\n" %% (tool, e))
    sys.exit(1)
''' % sys.executable

LAYERS = ["REAPER_WARDEN", "RW_SELF", "REAPER_GUI", "REAPER_GUF", "REAPER_GUA", "REAPER_GKI", "REAPER_GKF",
          "REAPER_FWI", "REAPER_FWF", "REAPER_FWO"]
def table(layers=LAYERS, stock=True):
    """a filter table: the layer chains (what they hold is not the point here) and a stock-like base"""
    r = {"INPUT": ["-m state --state RELATED,ESTABLISHED -j ACCEPT"] + (["-m state --state INVALID -j DROP"] if stock else []),
         "FORWARD": ["-m state --state RELATED,ESTABLISHED -j ACCEPT"] if stock else [], "OUTPUT": []}
    for c in layers:
        r[c] = []
    return {"policy": {"INPUT": "ACCEPT", "FORWARD": "DROP", "OUTPUT": "ACCEPT"}, "order": list(layers), "rules": r}
def add_chain(st, name, rules=()):
    st["order"].append(name); st["rules"][name] = list(rules)
def del_chain(st, name):
    st["order"].remove(name); del st["rules"][name]
    for c in st["rules"]:
        st["rules"][c] = [r for r in st["rules"][c] if not r.endswith("-j " + name)]

def want_front(st, ifs):
    """what the fixed order asks for: Warden, guest isolation, Gatekeeper per interface, the rules engine, and in
    FORWARD the guests' chosen devices last - each only when its chain exists"""
    has = lambda c: c in st["rules"]
    gi = ifs.split() if ifs else []
    return {
        HIN: (["-j REAPER_WARDEN"] if has("REAPER_WARDEN") else []) + (["-j REAPER_GUI"] if has("REAPER_GUI") else [])
             + (["-i %s -j REAPER_GKI" % i for i in gi] if has("REAPER_GKI") else []) + (["-j REAPER_FWI"] if has("REAPER_FWI") else []),
        HFW: (["-j REAPER_WARDEN"] if has("REAPER_WARDEN") else []) + (["-j REAPER_GUF"] if has("REAPER_GUF") else [])
             + (["-i %s -j REAPER_GKF" % i for i in gi] if has("REAPER_GKF") else []) + (["-j REAPER_FWF"] if has("REAPER_FWF") else [])
             + (["-j REAPER_GUA"] if has("REAPER_GUA") else []),
        HOUT: (["-j RW_SELF"] if has("RW_SELF") else []) + (["-j REAPER_FWO"] if has("REAPER_FWO") else []),
    }

class Run(object):
    out = ""

def run_hook(tmp, shell, script, world, args=()):
    """one run of `script` from the start state `world`; returns the end state of both families, the calls, the log"""
    d = tempfile.mkdtemp(dir=tmp)
    for sub in ("bin", "reaper", "gk", "jffs"):
        os.mkdir(os.path.join(d, sub))
    for t in ("iptables", "ip6tables", "iptables-restore", "ip6tables-restore"):
        wr(os.path.join(d, "bin", t), FAKE, 0o755)
    for fam in ("4", "6"):
        wr(os.path.join(d, "st." + fam), json.dumps(world[fam]))
        if world.get("refuse", {}).get(fam):
            wr(os.path.join(d, "refuse." + fam), str(world["refuse"][fam]))
        if fam in world.get("noread", ()):
            wr(os.path.join(d, "noread." + fam), "1")
        if world.get("race", {}).get(fam):
            wr(os.path.join(d, "race." + fam), world["race"][fam])
        if world.get("failA", {}).get(fam):
            wr(os.path.join(d, "failA." + fam), world["failA"][fam])
    wr(os.path.join(d, "calls.log"), "")
    if world.get("ifs") is not None:
        wr(os.path.join(d, "gk", "ifs"), world["ifs"])
    if world.get("fex") is not None:
        wr(os.path.join(d, "jffs", "front_exempt"), world["fex"])
    text = (script.replace(MAC["GK_IFS_FILE"], os.path.join(d, "gk", "ifs"))
            .replace(MAC["REAPER_FRONT_EXEMPT"], os.path.join(d, "jffs", "front_exempt"))
            .replace(MAC["REAPER_HOOK_DIR"] + "/", os.path.join(d, "reaper") + "/"))
    # logger and usleep as shell functions: a function wins over a busybox applet of the same name
    pre = ('logger() { printf \'%%s\\n\' "$*" >> "%s/log.txt"; }\nusleep() { :; }\n' % d)
    wr(os.path.join(d, "hook.sh"), text.replace("#!/bin/sh\n", "#!/bin/sh\n" + pre, 1))
    env = dict(os.environ, PATH=os.path.join(d, "bin") + os.pathsep + os.environ.get("PATH", ""), HA_DIR=d)
    r = Run()
    try:
        p = subprocess.run(shell + [os.path.join(d, "hook.sh")] + list(args), capture_output=True, timeout=60, env=env, cwd=d)
        r.rc, r.err, r.out = p.returncode, p.stderr.decode("latin1"), p.stdout.decode("latin1")
    except subprocess.TimeoutExpired:
        r.rc, r.err = 124, "TIMEOUT"
    r.st = {fam: json.load(open(os.path.join(d, "st." + fam))) for fam in ("4", "6")}
    r.calls = [json.loads(l) for l in open(os.path.join(d, "calls.log")).read().splitlines() if l]
    lp = os.path.join(d, "log.txt")
    r.log = open(lp).read().splitlines() if os.path.exists(lp) else []
    r.left = sorted(os.listdir(os.path.join(d, "reaper")))
    shutil.rmtree(d, ignore_errors=True)
    return r

TOOL = {"4": "iptables", "6": "ip6tables"}
def writes(r, fam):
    return [" ".join(c["a"]) for c in r.calls if c["t"] == TOOL[fam] and c["a"] and c["a"][0] in ("-A", "-I", "-D", "-F", "-N", "-X", "-P", "-R", "-E", "-Z")]
def reads(r, fam):
    return [c for c in r.calls if c["t"] == TOOL[fam] and c["a"] == ["-S"]]
def loads(r, fam):
    return [c for c in r.calls if c["t"] == TOOL[fam] + "-restore"]
def parse(payload):
    """a load as the restore tool got it: tables, declared chains (in order), their rules, base-chain lines, the rest"""
    o = {"tables": [], "commit": 0, "decl": [], "rules": {}, "base": [], "odd": []}
    for l in (payload or "").split("\n"):
        if not l:
            continue
        if l.startswith("*"):
            o["tables"].append(l[1:])
        elif l == "COMMIT":
            o["commit"] += 1
        elif l.startswith(":"):
            n = l[1:].split()[0]
            o["decl"].append(n); o["rules"][n] = []
            if l != ":%s - [0:0]" % n:
                o["odd"].append(l)
        elif l.startswith("-A ") and l.split()[1] in o["rules"]:
            o["rules"][l.split()[1]].append(l.split(" ", 2)[2])
        elif re.match(r"-[DI] (INPUT|FORWARD|OUTPUT) ", l):
            o["base"].append(l)
        else:
            o["odd"].append(l)
    return o
def jump_at(st, base):
    """the places (from 1) of the front-chain jump in a base chain"""
    return [i + 1 for i, x in enumerate(st["rules"][base]) if x == "-j " + FRONT[base]]

# every path the script names is one of the three this test moves into its own directory
_rest = HOOK.replace(MAC["GK_IFS_FILE"], "").replace(MAC["REAPER_FRONT_EXEMPT"], "").replace(MAC["REAPER_HOOK_DIR"] + "/", "")
check("hook.sh names three paths only: Gatekeeper's interface list, the declared-chains file, its private directory",
      "/tmp/" not in _rest and "/jffs/" not in _rest and "/var/" not in _rest, re.findall(r"\S*/(?:tmp|jffs|var)/\S*", _rest)[:4])

_td = tempfile.TemporaryDirectory(prefix="hookatomic.")
tmp = _td.name
try:
    IFS2 = "br0 br52"
    # two states every other start state is made from: the rule-by-rule path run on a fresh table, and on a table
    # that lacks Gatekeeper's INPUT chain and the chosen-devices chain
    r0 = run_hook(tmp, SHELLS[0][1], REF, {"4": table(), "6": table(), "ifs": IFS2})
    INPLACE = r0.st["4"]
    r1 = run_hook(tmp, SHELLS[0][1], REF, {"4": table([c for c in LAYERS if c not in ("REAPER_GKI", "REAPER_GUA")]),
                                           "6": table([c for c in LAYERS if c not in ("REAPER_GKI", "REAPER_GUA")]), "ifs": IFS2})
    PARTIAL = r1.st["4"]
    check("the stand-ins hold a state: the rule-by-rule path on a fresh table leaves the fixed order and the three jumps first (both families)",
          r0.rc == 0 and r0.st["4"] == r0.st["6"] and all(INPLACE["rules"][k] == v for k, v in want_front(INPLACE, IFS2).items())
          and all(jump_at(INPLACE, b) == [1] for b in FRONT)
          and INPLACE["rules"][HIN] == ["-j REAPER_WARDEN", "-j REAPER_GUI", "-i br0 -j REAPER_GKI", "-i br52 -j REAPER_GKI", "-j REAPER_FWI"]
          and INPLACE["rules"][HFW] == ["-j REAPER_WARDEN", "-j REAPER_GUF", "-i br0 -j REAPER_GKF", "-i br52 -j REAPER_GKF", "-j REAPER_FWF", "-j REAPER_GUA"]
          and INPLACE["rules"][HOUT] == ["-j RW_SELF", "-j REAPER_FWO"],
          (r0.rc, r0.err[:200], INPLACE["rules"].get(HIN), INPLACE["rules"].get(HFW)))

    def inplace():
        return copy.deepcopy(INPLACE)
    def both(f, **kw):
        w = {"4": f(), "6": f(), "ifs": IFS2}
        w.update(kw)
        return w
    def s_newlayer():
        st = copy.deepcopy(PARTIAL); add_chain(st, "REAPER_GKI"); add_chain(st, "REAPER_GUA"); return st
    def s_gonelayer():
        st = inplace(); del_chain(st, "REAPER_GUA"); return st
    def s_foreign():
        st = inplace(); st["rules"][HFW].insert(1, "-i br9 -j ACCEPT"); return st
    def s_displaced():
        st = inplace(); st["rules"]["INPUT"].insert(0, "-i tailscale0 -j ACCEPT"); st["rules"]["FORWARD"].insert(0, "-i tailscale0 -j ACCEPT"); return st
    def s_narrow():
        st = inplace(); st["rules"]["INPUT"].insert(0, "-i br0 -p tcp -m tcp --dport 5219 -j ACCEPT"); return st
    def s_exempt():
        st = inplace(); add_chain(st, "DNSCARVE", ["-j ACCEPT"]); st["rules"]["FORWARD"].insert(0, "-j DNSCARVE"); return st
    def s_dup():
        st = inplace(); st["rules"]["INPUT"].append("-j " + HIN); st["rules"]["FORWARD"].insert(0, "-j " + HFW); return st
    def s_vanished():
        st = table(); del_chain(st, "REAPER_GUA"); return st
    INS = ["-I INPUT 1 -j " + HIN, "-I FORWARD 1 -j " + HFW, "-I OUTPUT 1 -j " + HOUT]
    MOVE_IN = ["-D INPUT -j " + HIN, "-I INPUT 1 -j " + HIN]
    MOVE_FW = ["-D FORWARD -j " + HFW, "-I FORWARD 1 -j " + HFW]
    # name, start state, reference start (None = the same), per family: the chains the ONE load declares and its
    # base-chain lines (None = no load at all), the place of each jump at the end (INPUT, FORWARD, OUTPUT)
    ALL3 = ([HIN, HFW, HOUT], INS)
    CASES = [
        ("a fresh table", both(table), None, {"4": ALL3, "6": ALL3}, (1, 1, 1)),
        ("everything in place", both(inplace), None, {"4": None, "6": None}, (1, 1, 1)),
        ("a layer added (Gatekeeper's INPUT chain, the chosen devices)", both(s_newlayer), None, {"4": ([HIN, HFW], []), "6": ([HIN, HFW], [])}, (1, 1, 1)),
        ("a layer gone with its jump (the chosen devices)", both(s_gonelayer), None, {"4": None, "6": None}, (1, 1, 1)),
        ("a rule that is not ours in a front chain", both(s_foreign), None, {"4": ([HFW], []), "6": ([HFW], [])}, (1, 1, 1)),
        ("a broad ACCEPT put ahead of the jump", both(s_displaced), None, {"4": ([], MOVE_IN + MOVE_FW), "6": ([], MOVE_IN + MOVE_FW)}, (1, 1, 1)),
        ("a narrow ACCEPT ahead of the jump", both(s_narrow), None, {"4": None, "6": None}, (2, 1, 1)),
        ("a declared chain ahead of the jump", both(s_exempt, fex="DNSCARVE\n"), None, {"4": None, "6": None}, (1, 2, 1)),
        ("doubled jumps", both(s_dup), None,
         {"4": ([], [MOVE_IN[0]] * 2 + [MOVE_IN[1]] + [MOVE_FW[0]] * 2 + [MOVE_FW[1]]), "6": ([], [MOVE_IN[0]] * 2 + [MOVE_IN[1]] + [MOVE_FW[0]] * 2 + [MOVE_FW[1]])}, (1, 1, 1)),
        ("a changed Gatekeeper interface list", both(inplace, ifs="br0 br52 br53"), None, {"4": ([HIN, HFW], []), "6": ([HIN, HFW], [])}, (1, 1, 1)),
        ("no layer at all", {"4": table([], False), "6": table([], False)}, None, {"4": ALL3, "6": ALL3}, (1, 1, 1)),
        ("IPv4 in place, IPv6 fresh", {"4": inplace(), "6": table(), "ifs": IFS2}, None, {"4": None, "6": ALL3}, (1, 1, 1)),
    ]
    FORCED = [
        ("the IPv4 load is refused five times", both(s_displaced, refuse={"4": 5}), None),
        ("the IPv4 table read fails", both(table, noread=("4",)), None),
        ("a chain vanishes between the IPv4 read and the load", both(table, race={"4": "REAPER_GUA"}),
         {"4": s_vanished(), "6": table(), "ifs": IFS2}),
    ]
    # the end state the rule-by-rule path leaves from each start (run once, under the first shell)
    REFEND = {}
    for name, world, refworld in [(c[0], c[1], c[2]) for c in CASES] + FORCED:
        rr = run_hook(tmp, SHELLS[0][1], REF, copy.deepcopy(refworld if refworld else {k: v for k, v in world.items() if k in ("4", "6", "ifs", "fex")}))
        REFEND[name] = rr.st
    check("the start states: %d plain and %d forced, each with a rule-by-rule end state to compare with" % (len(CASES), len(FORCED)),
          len(REFEND) == len(CASES) + len(FORCED) == 15 and all(REFEND.values()))

    for sname, shell in SHELLS:
        tag = "[%s] " % sname
        bad = {k: [] for k in ("rc", "write", "read", "nload", "noflush", "shape", "decl", "base", "content", "equal", "want", "jump", "left", "log", "again")}
        nload = 0
        for name, world, _ref, exp, places in CASES:
            r = run_hook(tmp, shell, HOOK, copy.deepcopy(world))
            if r.rc != 0:
                bad["rc"].append((name, r.rc, r.err[:200]))
            if r.left:
                bad["left"].append((name, r.left))
            if r.log:
                bad["log"].append((name, r.log))
            for fam in ("4", "6"):
                w, L, e = writes(r, fam), loads(r, fam), exp[fam]
                nload += len(L)
                if w:
                    bad["write"].append((name, fam, w[:4]))
                if len(reads(r, fam)) != 1:
                    bad["read"].append((name, fam, len(reads(r, fam))))
                if len(L) != (0 if e is None else 1):
                    bad["nload"].append((name, fam, len(L)))
                for c in L:
                    p = parse(c["in"])
                    if c["a"] != ["--noflush"] or c["rc"] != 0:
                        bad["noflush"].append((name, fam, c["a"], c["rc"]))
                    if p["tables"] != ["filter"] or p["commit"] != 1 or p["odd"] or not c["in"].endswith("COMMIT\n"):
                        bad["shape"].append((name, fam, p["tables"], p["commit"], p["odd"]))
                    if e is not None and p["decl"] != e[0]:
                        bad["decl"].append((name, fam, p["decl"]))
                    if e is not None and p["base"] != e[1]:
                        bad["base"].append((name, fam, p["base"]))
                    wf = want_front(world[fam], world.get("ifs"))
                    if any(p["rules"][ch] != wf[ch] for ch in p["decl"]):
                        bad["content"].append((name, fam, p["rules"]))
                if r.st[fam] != REFEND[name][fam]:
                    bad["equal"].append((name, fam, r.st[fam]["rules"], REFEND[name][fam]["rules"]))
                wf = want_front(r.st[fam], world.get("ifs"))
                if any(r.st[fam]["rules"].get(ch) != wf[ch] for ch in wf):
                    bad["want"].append((name, fam, {ch: r.st[fam]["rules"].get(ch) for ch in wf}))
                if [jump_at(r.st[fam], b) for b in ("INPUT", "FORWARD", "OUTPUT")] != [[n] for n in places]:
                    bad["jump"].append((name, fam, [jump_at(r.st[fam], b) for b in ("INPUT", "FORWARD", "OUTPUT")]))
            # the state a run leaves is one the next run has nothing to do in
            w2 = dict(copy.deepcopy(world)); w2["4"], w2["6"] = r.st["4"], r.st["6"]
            r2 = run_hook(tmp, shell, HOOK, w2)
            if r2.rc != 0 or any(writes(r2, f) or loads(r2, f) for f in ("4", "6")) or r2.st != r.st:
                bad["again"].append((name, [c["t"] + " " + " ".join(c["a"]) for c in r2.calls][:6]))
        check(tag + "every plain start state: the script ends with exit 0", not bad["rc"], bad["rc"])
        check(tag + "one-step path: no tool call writes a rule - no flush of a front chain, no delete of a base-chain jump, no append, no insert",
              not bad["write"], bad["write"][:3])
        check(tag + "one table read per family and run", not bad["read"], bad["read"][:3])
        check(tag + "at most ONE load per family; none where nothing has to change (in place, a layer that left with its jump, a narrow rule or a declared chain ahead)",
              not bad["nload"] and nload > 0, (bad["nload"][:3], nload))
        check(tag + "every load is `<tool>-restore --noflush` and is taken", not bad["noflush"] and nload > 0, bad["noflush"][:3])
        check(tag + "every load is one filter table with one COMMIT, front-chain declarations, their jumps and base-chain lines - nothing else",
              not bad["shape"] and nload > 0, bad["shape"][:3])
        check(tag + "the load names a front chain only when its jumps differ: all three on a fresh table, two for a new layer or a new interface, one that holds a rule that is not ours",
              not bad["decl"] and nload > 0, bad["decl"][:3])
        check(tag + "a jump at the right place is not named; one at the wrong place (or doubled) is deleted and inserted in the SAME load, the delete first",
              not bad["base"] and nload > 0, bad["base"][:3])
        check(tag + "inside the load: Warden, guest isolation, Gatekeeper per interface, the rules engine; the chosen devices last in FORWARD",
              not bad["content"] and nload > 0, bad["content"][:2])
        check(tag + "every plain start state ends in the state the rule-by-rule path leaves from the same start (both families)",
              not bad["equal"], bad["equal"][:1])
        check(tag + "...and that state is the fixed order, with one jump per base chain", not bad["want"], bad["want"][:2])
        check(tag + "the jump stands first, or behind the narrow rule / the declared chain that may stay ahead of it", not bad["jump"], bad["jump"][:3])
        check(tag + "no log line and no file left in the private directory", not bad["left"] and not bad["log"], (bad["left"][:2], bad["log"][:2]))
        check(tag + "a second run from the state the first one left: one read per family, nothing written", not bad["again"], bad["again"][:2])

        # ---- forced: the load is refused five times (IPv4 only) - REAPER-HOOK-CHECK (C-4): was twice
        name, world, _ = FORCED[0]
        r = run_hook(tmp, shell, HOOK, copy.deepcopy(world))
        L4, w4 = loads(r, "4"), writes(r, "4")
        check(tag + "refused five times: five tries of the one load, then the rule-by-rule path runs ONCE for that family",
              r.rc == 0 and [c["rc"] for c in L4] == [1] * 5 and all(c["a"] == ["--noflush"] for c in L4) and len(reads(r, "4")) == 5
              and w4.count("-F " + HIN) == 1 and w4.count("-F " + HFW) == 1 and w4.count("-F " + HOUT) == 1
              and w4.count("-I INPUT 1 -j " + HIN) == 1, ([c["rc"] for c in L4], w4[:6], r.err[:200]))
        check(tag + "refused five times: ONE log line says so and names the family",
              len(r.log) == 1 and "hook: iptables front chains were not loaded in one step - rule by rule" in r.log[0] and "-t reaper" in r.log[0], r.log)
        check(tag + "refused five times: the end state is the rule-by-rule path's; the other family took its one load and wrote no rule",
              r.st == REFEND[name] and not writes(r, "6") and [c["rc"] for c in loads(r, "6")] == [0] and not r.left,
              (r.st["4"]["rules"].get("INPUT"), writes(r, "6")[:3], r.left))
        # ---- REAPER-HOOK-CHECK (review 2026-12-20 C-4): refused twice is no longer the rule-by-rule path
        r = run_hook(tmp, shell, HOOK, both(s_displaced, refuse={"4": 2}))
        check(tag + "C-4: refused twice, taken at the third try - no rule-by-rule write, no log line",
              r.rc == 0 and [c["rc"] for c in loads(r, "4")] == [1, 1, 0] and not writes(r, "4") and not r.log
              and all(jump_at(r.st["4"], b) == [1] for b in ("INPUT", "FORWARD")), ([c["rc"] for c in loads(r, "4")], writes(r, "4")[:3], r.log))
        # ...and on the rule-by-rule path a refused -A is tried again, and one that stays refused is counted
        r = run_hook(tmp, shell, HOOK, both(s_displaced, refuse={"4": 5}, failA={"4": "REAPER_GUI:1"}))
        check(tag + "C-4: one -A refused once on the rule-by-rule path - tried again, in place, exit 0, the one fallback line only",
              r.rc == 0 and r.st == REFEND[FORCED[0][0]] and len(r.log) == 1 and "not loaded in one step" in r.log[0]
              and writes(r, "4").count("-A %s -j REAPER_GUI" % HIN) == 2, (r.rc, r.log, r.st["4"]["rules"].get(HIN)))
        r = run_hook(tmp, shell, HOOK, both(s_displaced, refuse={"4": 5}, failA={"4": "REAPER_GUI:2"}))
        check(tag + "C-4: one -A refused twice - the layer is missing, the run says how many and exits 1",
              r.rc == 1 and "-j REAPER_GUI" not in r.st["4"]["rules"][HIN] and len(r.log) == 2
              and "hook: iptables - 1 jump(s) could not be put in the front chains rule by rule (each tried twice)" in r.log[1]
              and "-p user.err -t reaper" in r.log[1], (r.rc, r.log, r.st["4"]["rules"].get(HIN)))
        # ---- hook.sh --check: changes nothing, says which family's front chains differ (rwatch 3d2)
        r = run_hook(tmp, shell, HOOK, both(inplace), ("--check",))
        check(tag + "C-4 --check: everything in place - exit 0, nothing printed, one read per family, no load, no write, no log",
              r.rc == 0 and not r.out.strip() and not loads(r, "4") and not loads(r, "6") and not writes(r, "4") and not writes(r, "6")
              and not r.log and len(reads(r, "4")) == 1 and not r.left, (r.rc, r.out, r.log, r.left))
        r = run_hook(tmp, shell, HOOK, both(s_newlayer), ("--check",))
        check(tag + "C-4 --check: a layer chain without its jump - exit 1, both families named, nothing written",
              r.rc == 1 and r.out.split() == ["iptables", "ip6tables"] and not loads(r, "4") and not writes(r, "4") and not r.log
              and r.st["4"] == s_newlayer(), (r.rc, r.out, r.log))
        r = run_hook(tmp, shell, HOOK, {"4": s_newlayer(), "6": inplace(), "ifs": IFS2}, ("--check",))
        check(tag + "C-4 --check: one family differs - only that one is named", r.rc == 1 and r.out.split() == ["iptables"], (r.rc, r.out))
        r = run_hook(tmp, shell, HOOK, both(s_displaced), ("--check",))
        check(tag + "C-4 --check: a displaced base-chain jump is rwatch 3d's own check - not reported here", r.rc == 0 and not r.out.strip(), (r.rc, r.out))
        r = run_hook(tmp, shell, HOOK, both(inplace, ifs=""), ("--check",))
        check(tag + "C-4 --check: Gatekeeper's interface list missing while its chains exist - no finding (a load would unhook it; gkd re-applies), no log",
              r.rc == 0 and not r.out.strip() and not r.log, (r.rc, r.out, r.log))
        # ---- forced: the table read fails
        name, world, _ = FORCED[1]
        r = run_hook(tmp, shell, HOOK, copy.deepcopy(world))
        check(tag + "the table read fails: nothing is loaded blind - no load at all, the rule-by-rule path once, one log line, the same end state",
              r.rc == 0 and not loads(r, "4") and writes(r, "4").count("-F " + HIN) == 1 and len(r.log) == 1
              and "not loaded in one step" in r.log[0] and r.st == REFEND[name] and not writes(r, "6") and not r.left,
              (len(loads(r, "4")), r.log, writes(r, "4")[:4]))
        # ---- forced: a chain goes between the read and the load
        name, world, _ = FORCED[2]
        r = run_hook(tmp, shell, HOOK, copy.deepcopy(world))
        L4 = loads(r, "4")
        p2 = parse(L4[1]["in"]) if len(L4) == 2 else {"rules": {}}
        check(tag + "a chain vanishes after the read: the load that names it is refused as a whole, the second try from a fresh read is taken",
              r.rc == 0 and [c["rc"] for c in L4] == [1, 0] and "-A %s -j REAPER_GUA\n" % HFW in (L4[0]["in"] or "")
              and "REAPER_GUA" not in (L4[1]["in"] or "") and p2["rules"].get(HFW) == want_front(r.st["4"], IFS2)[HFW],
              ([c["rc"] for c in L4], r.err[:200]))
        check(tag + "...with no rule-by-rule write, no log line, and the end state of the rule-by-rule path on the table without that chain",
              not writes(r, "4") and not r.log and r.st == REFEND[name] and "REAPER_GUA" not in r.st["4"]["rules"] and not r.left,
              (writes(r, "4")[:4], r.log, r.st["4"]["rules"].get(HFW)))

    # ------------------------------------------------------------------------------------------------ the guest chain
    gsrc = rd("rc", "reaper_guest.c")
    m = re.search(r"/\* REAPER-GUEST-PURE-BEGIN.*?\*/(.*?)/\* REAPER-GUEST-PURE-END \*/", gsrc, re.S)
    check("guest: rc/reaper_guest.c carries the rule writer as a block that builds on the host", m is not None)
    exe = os.path.join(tmp, "rg")
    if m:
        wr(os.path.join(tmp, "rg.c"), r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <net/if.h>
#include "reaper_fwlog.h"
#include "reaper_hook.h"
#define REAPER_AIMESH_SET "reaper_aimesh"
#define MTLAN_MAXINUM 22
''' + m.group(1) + r'''
int main(void)
{
	struct rg_net g[3];
	char wan4[1][IFNAMSIZ] = { "eth0" };
	memset(g, 0, sizeof(g));
	/* a plain guest network with device discovery on, a Free Wi-Fi portal (tun22 on br53), an account portal */
	g[0].sdn_idx = 3; strcpy(g[0].ifname, "br52"); strcpy(g[0].brname, "br52"); strcpy(g[0].subnet, "192.0.2.0/24"); g[0].mdns = 1;
	g[1].sdn_idx = 4; strcpy(g[1].ifname, "tun22"); strcpy(g[1].brname, "br53"); strcpy(g[1].subnet, "198.51.100.0/24"); g[1].portal = 1;
	g[2].sdn_idx = 6; strcpy(g[2].ifname, "tun23"); strcpy(g[2].brname, "br54"); g[2].portal = 2;
	rg_write(stdout, g, 3, wan4, 1, "eth0", "true\n");
	return 0;
}
''')
        try:
            p = subprocess.run([CC, "-w", "-iquote", os.path.join(SRC, "shared"), "-iquote", os.path.join(SRC, "rc"), "-I", os.path.join(SRC, "shared"), "-o", exe, os.path.join(tmp, "rg.c")],
                               capture_output=True, timeout=120)
            crc, cerr = p.returncode, p.stderr.decode("latin1")
        except subprocess.TimeoutExpired:
            crc, cerr = 124, "TIMEOUT"
        check("guest: the rule writer builds on the host", crc == 0, cerr[:600])
        gtxt = ""
        if crc == 0:
            try:
                gtxt = subprocess.run([exe], capture_output=True, timeout=20).stdout.decode("latin1")
            except subprocess.TimeoutExpired:
                gtxt = ""

        def gui(txt, fam, X):
            """the rules of the chain to the router for interface X, as token lists (the text after the chain name)"""
            pre = "R %s -A REAPER_GUI -i %s " % ("ip6tables" if fam == 6 else "iptables", X)
            return [l[len(pre):].split() for l in txt.splitlines() if l.startswith(pre)]

        class Unknown(Exception):
            pass
        def match(toks, k):
            """does one rule match packet k? Every word the chain uses is known here; any other word is an error, so
            the walk cannot pass a rule it does not understand. Returns (matches, target or None)."""
            i, ok, tgt = 0, True, None
            while i < len(toks):
                t = toks[i]
                if t == "-p":
                    ok = ok and toks[i + 1] == k["p"]; i += 2
                elif t == "--dport":
                    ok = ok and k.get("dport") == int(toks[i + 1]); i += 2
                elif t == "-m" and toks[i + 1] in ("conntrack", "addrtype", "multiport", "set"):
                    i += 2
                elif t == "--ctstate":
                    s = toks[i + 1].split(",")
                    ok = ok and (k["ct"] in s or ("DNAT" in s and k.get("dnat", False))); i += 2
                elif t == "--ctdir":
                    ok = ok and toks[i + 1] == k.get("dir", "ORIGINAL"); i += 2
                elif t == "--ctorigdstport":
                    ok = ok and k.get("odport", k.get("dport")) == int(toks[i + 1]); i += 2
                elif t == "--dst-type" and toks[i + 1] == "LOCAL":
                    ok = ok and k.get("local", True); i += 2
                elif t == "--limit-iface-in":
                    i += 1
                elif t == "--dports":
                    ok = ok and str(k.get("dport")) in toks[i + 1].split(","); i += 2
                elif t == "--icmpv6-type":
                    ok = ok and k.get("icmp6") == int(toks[i + 1]); i += 2
                elif t == "--match-set" and toks[i + 2] == "src":
                    ok = ok and k.get("node", False); i += 3
                elif t == "-j" and toks[i + 1] in ("RETURN", "DROP"):
                    tgt = toks[i + 1]; i += 2
                else:
                    raise Unknown(" ".join(toks))
            return ok, tgt
        def walk(txt, fam, X, k):
            """RETURN = the packet goes on to the stock rules, DROP = it ends here"""
            try:
                for toks in gui(txt, fam, X):
                    ok, tgt = match(toks, k)
                    if ok and tgt:
                        return tgt
            except (Unknown, IndexError, ValueError) as e:
                return "UNKNOWN RULE: %s" % e
            return "RETURN"

        IFACES = [(4, "br52"), (6, "br52"), (4, "tun22"), (6, "tun22"), (4, "br53"), (6, "br53"), (4, "tun23")]
        first = {(f, X): gui(gtxt, f, X)[:2] for f, X in IFACES}
        check("guest: the chain's FIRST rule on every guest interface passes established packets in the REPLY direction only (both families)",
              gtxt and all(len(v) == 2 and v[0] == "-m conntrack --ctstate RELATED,ESTABLISHED --ctdir REPLY -j RETURN".split() for v in first.values()),
              {k: " ".join(v[0]) if v else None for k, v in first.items()})
        check("guest: the second rule keeps ICMP errors that belong to a tracked connection (icmp / ipv6-icmp, RELATED)",
              gtxt and all(len(v) == 2 and v[1] == ("-p %s -m conntrack --ctstate RELATED -j RETURN" % ("ipv6-icmp" if f == 6 else "icmp")).split()
                           for (f, X), v in first.items()), {k: " ".join(v[1]) if len(v) > 1 else None for k, v in first.items()})
        allgui = [l for l in gtxt.splitlines() if " -A REAPER_GUI " in l and l.startswith("R ")]
        check("guest: no other rule of the chain passes a packet for its connection state - the port rules name a port, never NEW or ESTABLISHED",
              allgui and not [l for l in allgui if re.search(r"--ctstate \S*(NEW|ESTABLISHED)", l) and "--ctdir REPLY" not in l]
              and not [l for l in allgui if "--ctstate" in l and "--ctdir REPLY" not in l and not re.search(r"--ctstate (DNAT|RELATED) ", l)],
              [l for l in allgui if "--ctstate" in l][:6])

        NEED = [
            # what a guest needs from the router: family, interface, the packet
            ("DNS over UDP to its gateway", 4, "br52", {"p": "udp", "dport": 53}),
            ("DNS over TCP to its gateway", 4, "br52", {"p": "tcp", "dport": 53}),
            ("DHCP", 4, "br52", {"p": "udp", "dport": 67}),
            ("DNS the router redirected to itself", 4, "br52", {"p": "udp", "dport": 53, "dnat": True, "local": False}),
            ("the same over TCP", 4, "br52", {"p": "tcp", "dport": 53, "dnat": True, "local": False}),
            ("Gatekeeper's DNS port for a held device (redirected)", 4, "br52", {"p": "udp", "dport": 5300, "dnat": True, "odport": 53}),
            ("Gatekeeper's waiting room (port 80, asked for on port 80)", 4, "br52", {"p": "tcp", "dport": 80, "dnat": True, "odport": 80, "local": False}),
            ("device discovery (mDNS) when it is switched on", 4, "br52", {"p": "udp", "dport": 5353, "local": False}),
            ("DNS over IPv6", 6, "br52", {"p": "udp", "dport": 53}),
            ("DHCPv6", 6, "br52", {"p": "udp", "dport": 547}),
            ("neighbour discovery over IPv6", 6, "br52", {"p": "ipv6-icmp", "icmp6": 135}),
            ("DNS the router redirected, IPv6", 6, "br52", {"p": "udp", "dport": 53, "dnat": True, "local": False}),
            ("the waiting room over IPv6", 6, "br52", {"p": "tcp", "dport": 80, "dnat": True, "odport": 80}),
            ("portal sign-in (3990)", 4, "tun22", {"p": "tcp", "dport": 3990}),
            ("portal sign-in (3991)", 4, "tun22", {"p": "tcp", "dport": 3991}),
            ("the portal page (8083)", 4, "tun22", {"p": "tcp", "dport": 8083}),
            ("a portal guest's DNS", 4, "tun22", {"p": "udp", "dport": 53}),
            ("a portal guest's DHCP", 4, "tun22", {"p": "udp", "dport": 67}),
            ("account portal sign-in (3998)", 4, "tun23", {"p": "tcp", "dport": 3998}),
        ]
        lost = []
        for what, fam, X, k in NEED:
            for ct in ("NEW", "ESTABLISHED"):
                v = walk(gtxt, fam, X, dict(k, ct=ct))
                if v != "RETURN":
                    lost.append((what, X, ct, v))
        check("guest: DNS, DHCP, redirected DNS, the waiting room, discovery and the portal ports pass as a FIRST packet and as every LATER packet of the flow (%d flows)" % len(NEED),
              gtxt and not lost, lost[:4])
        KEPT = [
            ("a guest's SSH connection to the router that already exists", 4, "br52", {"p": "tcp", "dport": 22, "ct": "ESTABLISHED"}),
            ("the same over IPv6", 6, "br52", {"p": "tcp", "dport": 22, "ct": "ESTABLISHED"}),
            ("the router's web port through a redirect, existing connection", 4, "br52", {"p": "tcp", "dport": 443, "ct": "ESTABLISHED", "dnat": True, "local": False}),
            ("a portal guest's existing SSH connection", 4, "tun22", {"p": "tcp", "dport": 22, "ct": "ESTABLISHED"}),
            ("an existing connection on a portal's bridge", 4, "br53", {"p": "tcp", "dport": 22, "ct": "ESTABLISHED"}),
            ("a related connection a guest opens (not ICMP)", 4, "br52", {"p": "tcp", "dport": 2121, "ct": "RELATED"}),
        ]
        got = [(what, walk(gtxt, fam, X, k)) for what, fam, X, k in KEPT]
        check("guest: a connection to a router service that no port rule covers is DROPPED on its later packets too (SSH, the web port through a redirect; plain, portal, IPv6)",
              gtxt and all(v == "DROP" for _, v in got), [g for g in got if g[1] != "DROP"])
        got = [(X, fam, walk(gtxt, fam, X, {"p": "tcp", "dport": 22, "ct": "NEW"})) for fam, X in IFACES]
        check("guest: a first packet to such a service is dropped as before, on every guest interface", gtxt and all(v == "DROP" for _, _, v in got), got)
        got = [(X, fam, walk(gtxt, fam, X, {"p": "tcp", "dport": 40000, "ct": "ESTABLISHED", "dir": "REPLY"}),
                walk(gtxt, fam, X, {"p": "ipv6-icmp" if fam == 6 else "icmp", "ct": "RELATED"})) for fam, X in IFACES]
        check("guest: the answers to what the ROUTER opened pass (REPLY direction), and ICMP errors of a tracked connection, on every guest interface",
              gtxt and all(a == "RETURN" and b == "RETURN" for _, _, a, b in got), got)
        mut = gtxt.replace(" --ctdir REPLY", "")
        check("guest, self-test: with `--ctdir REPLY` taken out of the text the walk lets the existing SSH connection through (the checks above can fail)",
              mut != gtxt and walk(mut, 4, "br52", {"p": "tcp", "dport": 22, "ct": "ESTABLISHED"}) == "RETURN"
              and walk(gtxt, 4, "br52", {"p": "tcp", "dport": 22, "ct": "ESTABLISHED"}) == "DROP")
finally:
    _td.cleanup()

if fails:
    print("\n%d FAILED:" % len(fails))
    for f in fails:
        print("  " + f)
    sys.exit(1)
print("\nall checks passed")
