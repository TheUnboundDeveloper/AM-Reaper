#!/usr/bin/env python3
"""Policy Routing: the whole script runs once per firewall build; a WAN route rebuild puts the routing rules back alone.

WHY THIS EXISTS. Review 2026-12-13: on a WAN start the generated Policy Routing script ran up to three times - in
start_firewall()'s QoS step, again at its tail a few seconds later with nothing changed in between, and a third
time after add_multi_routes(), whose `ip rule flush` takes the routing rules and nothing else. Every run rebuilt
the address sets, swapped the mark chain and, with a WireGuard rule, flushed the hardware flow cache. Reading the
code for that also showed the opposite fault with QoS off (the default): nothing put the mark chain back between
the mangle flush and the tail, so for that time a device sent to a tunnel left by the WAN and a BLOCK rule did not
block. REAPER-PBR-ONCE (rc/reaper_pbr.c, rc/firewall.c):
  - start_firewall() runs the script right after its mangle step, under the lock it holds, unless a run of this
    build (the QoS step's) loaded everything and is still in place; the tail asks the same question and runs it
    only when nothing whole stands;
  - the four add_multi_routes() sites call reaper_pbr_reassert_rules(): the script's routing-rules-only mode
    (the script itself is run in that mode by test_pbr_apply_script.py).

WHAT IT CHECKS. The real functions (ppbr_live_run, reaper_pbr_reassert, reaper_pbr_fw_begin, reaper_pbr_fw_ensure,
reaper_pbr_reassert_rules and the PPBR_INPLACE shell line), cut from reaper_pbr.c and compiled on the host with
stand-ins that record every lock, hook write, walk request and script run; the script and iptables are stand-ins
that keep the state a router would have (the jump per family, the guard chain and its hook, the `expect` record).
Each firewall-build case is driven step by step and the recorded events are compared: how many whole runs, where,
under which lock. Then the call sites in the source. Exit 0 pass, 1 fail, 77 skipped (no compiler, or no router
tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "reaper_pbr.c")):
    print("SKIP: no router tree with rc/reaper_pbr.c (argv[1] or REAPER_ROUTER_SRC)"); sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    print("SKIP: no host C compiler"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:500] if detail else ""))
def rd(*p):
    with open(os.path.join(SRC, *p), encoding="latin-1") as f:
        return f.read()
def cut(src, sig):      # one function, brace-matched
    i = src.find(sig)
    if i < 0:
        print("FAIL: not found in the source: %r" % sig); sys.exit(1)
    j = src.index("{", i); depth = 0
    for k in range(j, len(src)):
        if src[k] == "{": depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0: return src[i:k + 1]
    print("FAIL: unbalanced braces after %r" % sig); sys.exit(1)
def strip_comments(s):
    return re.sub(r"/\*.*?\*/", "", s, flags=re.S)

pbr = rd("rc", "reaper_pbr.c")
fw = rd("rc", "firewall.c")
m = re.search(r"^#define PPBR_INPLACE \\\n(?:.*\\\n)*.*\n", pbr, re.M)
if not m:
    print("FAIL: the PPBR_INPLACE line is not in rc/reaper_pbr.c"); sys.exit(1)
INPLACE = m.group(0)
mh = re.search(r'^#define\s+REAPER_HOOK_IN\s+("[^"]+")', rd("rc", "reaper_hook.h"), re.M)

td = tempfile.mkdtemp(prefix="pbronce-")
try:
    PDIR = os.path.join(td, "pbr"); STATE = os.path.join(td, "state"); BIN = os.path.join(td, "bin")
    for d in (PDIR, STATE, BIN): os.mkdir(d)
    EVLOG = os.path.join(td, "events"); XTN = os.path.join(td, "xt.calls")
    prog = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/wait.h>
#define PPBR_DIR "%(pdir)s"
#define PPBR_APPLY PPBR_DIR "/apply.sh"
#define PPBR_CAND PPBR_DIR "/candidate.sh"
#define PPBR_CHAIN "REAPER_PBR"
#define REAPER_HOOK_IN %(hook)s
static void ev(const char *s) { FILE *f = fopen(getenv("EVLOG"), "a"); if (f) { fprintf(f, "%%s\n", s); fclose(f); } }
int nvram_match(const char *k, const char *v) { char e[64]; const char *x; snprintf(e, sizeof(e), "NV_%%s", k); x = getenv(e); return !strcmp(x ? x : "", v); }
int f_exists(const char *p) { return access(p, F_OK) == 0; }
int reaper_script_ok(const char *p) { (void)p; return getenv("SCRIPT_BAD") ? 0 : 1; }
int file_lock(const char *n) { ev(strcmp(n, "firewall") ? "LOCK-OTHER" : "LOCK"); return 7; }
void file_unlock(int l) { ev(l == 7 ? "UNLOCK" : "UNLOCK-BAD"); }
void reaper_hook_gen(void) { ev("HOOKGEN"); }
void reaper_fwsim_kick(int d) { char b[16]; snprintf(b, sizeof(b), "KICK %%d", d); ev(b); }
int reaper_fw_building = 0;
static int ppbr_fw_whole;
%(inplace)s
%(funcs)s
int main(int argc, char **argv)
{
	int i;
	for (i = 1; i < argc; i++) {
		const char *o = argv[i];
		if (!strcmp(o, "begin")) reaper_pbr_fw_begin();
		else if (!strcmp(o, "qos")) { reaper_fw_building = 1; reaper_pbr_reassert(); reaper_fw_building = 0; }
		else if (!strcmp(o, "reassert")) reaper_pbr_reassert();
		else if (!strcmp(o, "early")) reaper_pbr_fw_ensure(1);
		else if (!strcmp(o, "tail")) reaper_pbr_fw_ensure(0);
		else if (!strcmp(o, "rules")) reaper_pbr_reassert_rules();
		else if (!strncmp(o, "sh:", 3)) { if (system(o + 3) != 0) ev("STEP-FAILED"); }
		else { ev("BAD-OP"); return 2; }
	}
	return 0;
}
''' % {"pdir": PDIR, "hook": mh.group(1) if mh else '"REAPER_HOOK"', "inplace": INPLACE,
       "funcs": "\n".join(cut(pbr, s) for s in ("static int ppbr_live_run(const char *mode)", "void reaper_pbr_reassert(void)",
                                                 "void reaper_pbr_fw_begin(void)", "void reaper_pbr_fw_ensure(int held)",
                                                 "void reaper_pbr_reassert_rules(void)"))}
    with open(os.path.join(td, "t.c"), "w") as f: f.write(prog)
    exe = os.path.join(td, "t")
    r = subprocess.run([CC, "-std=gnu99", "-Wall", "-Wextra", "-Werror", "-Darm=1", "-o", exe, os.path.join(td, "t.c")],
                       capture_output=True, text=True)
    check("the real functions compile on the host with -Wall -Wextra -Werror", r.returncode == 0, r.stderr[-800:])
    check("the hook chain's name is read from reaper_hook.h", mh is not None)

    # the stand-in script: what a run leaves behind on a router, as far as the "in place" question can see it
    STAND = ('#!/bin/sh\n'
             'if [ -n "$PBR_RULES_ONLY" ]; then m=rules; else m=whole; fi\n'
             'echo "RUN $(basename "$0" .sh) $m" >> "$EVLOG"\n'
             'if [ "$m" = whole ]; then\n'
             '  echo "${FAKE_EXPECT-3}" > "$PDIR/expect"\n'
             '  : > "$STATE/j4"; : > "$STATE/j6"\n'
             '  if [ -n "$FAKE_GUARD" ]; then for n in g4 g6 h4 h6; do : > "$STATE/$n"; done; fi\n'
             'fi\n'
             'r=$(cat "$STATE/rc" 2>/dev/null); exit ${r:-0}\n')
    XT = ('#!/bin/sh\n'
          'echo x >> "$XTN"\n'
          'case " $* " in\n'
          '  *" -t mangle -C PREROUTING -j REAPER_PBR "*) [ -e "$STATE/jFAM" ]; exit $?;;\n'
          '  *" -S REAPER_PBRD "*) [ -e "$STATE/gFAM" ]; exit $?;;\n'
          '  *" -C REAPER_HOOK -j REAPER_PBRD "*) [ -e "$STATE/hFAM" ]; exit $?;;\n'
          'esac\n'
          'echo "UNEXPECTED-XT $0 $*" >> "$EVLOG"; exit 1\n')
    for name, fam in (("iptables", "4"), ("ip6tables", "6")):
        p = os.path.join(BIN, name)
        with open(p, "w") as f: f.write(XT.replace("FAM", fam))
        os.chmod(p, 0o755)

    def scenario(ops, nv=None, extra=None, scripts=("apply",)):
        """a fresh router state, then the steps; returns the recorded events and the number of iptables calls"""
        for d in (PDIR, STATE):
            for n in os.listdir(d): os.unlink(os.path.join(d, n))
        for n in scripts:
            p = os.path.join(PDIR, n + ".sh")
            with open(p, "w") as f: f.write(STAND)
            os.chmod(p, 0o700)
        for p in (EVLOG, XTN):
            with open(p, "w"): pass
        env = dict(os.environ, PATH=BIN + os.pathsep + os.environ.get("PATH", ""), EVLOG=EVLOG, XTN=XTN, PDIR=PDIR, STATE=STATE)
        for k in [k for k in env if k.startswith(("NV_", "FAKE_")) or k == "SCRIPT_BAD"]: del env[k]
        for k, v in (nv if nv is not None else {"reaper_pbr_enable": "1"}).items(): env["NV_" + k] = v
        env.update(extra or {})
        r = subprocess.run([exe] + ops, capture_output=True, text=True, env=env, timeout=60)
        with open(EVLOG) as f: evs = f.read().split("\n")[:-1]
        with open(XTN) as f: nxt = len(f.read().split())
        return evs + (["EXIT %d" % r.returncode] if r.returncode else []), nxt
    RUN, RULES = "RUN apply whole", "RUN apply rules"
    def runs(evs): return sum(1 for e in evs if e.startswith("RUN ") and e.endswith(" whole"))
    def balanced(evs): return evs.count("LOCK") == evs.count("UNLOCK") and not [e for e in evs if "BAD" in e or "OTHER" in e or "UNEXPECTED" in e or "FAILED" in e]

    if os.path.isfile(exe):
        # ---- one firewall build: begin, [qos step], the point after the mangle step (early), the tail
        e, n = scenario(["begin", "early", "tail"])
        check("QoS off: ONE whole run, right after the mangle step and under the build's own lock; the tail only asks (and takes the lock for that)",
              e == ["HOOKGEN", RUN, "LOCK", "UNLOCK"], e)
        check("QoS off: asking costs four iptables calls at most", 0 < n <= 4, n)
        e, n = scenario(["begin", "qos", "early", "tail"])
        check("QoS on, IPv6 on: ONE whole run, in the QoS step (no lock, no walk request there); the two later points only ask",
              e == ["HOOKGEN", RUN, "LOCK", "UNLOCK"], e)
        e, n = scenario(["begin", "qos", "sh:rm -f \"$STATE/j6\"", "early", "tail"])
        check("QoS on, IPv6 off (the build flushes the IPv6 mangle table after the QoS step): the second run comes right after that flush, not at the tail",
              e == ["HOOKGEN", RUN, "HOOKGEN", RUN, "LOCK", "UNLOCK"], e)
        e, n = scenario(["sh:echo 2 > \"$STATE/rc\"", "begin", "qos", "sh:rm -f \"$STATE/rc\"", "early", "tail"])
        check("a partial load (exit 2) in the QoS step does not count as the build's run: it is run again after the mangle step",
              e == ["HOOKGEN", RUN, "HOOKGEN", RUN, "LOCK", "UNLOCK"], e)
        e, n = scenario(["sh:echo 2 > \"$STATE/rc\"", "begin", "qos", "early", "tail"])
        check("still partial: every point tries again, the tail under the lock (the watchdog takes over from there, as before)",
              e == ["HOOKGEN", RUN, "HOOKGEN", RUN, "LOCK", "HOOKGEN", RUN, "UNLOCK"], e)
        e, n = scenario(["begin", "early", "tail", "begin", "tail"])
        check("a build that leaves before the mangle step still gets its run at the tail - a whole run of the build BEFORE it does not count",
              e == ["HOOKGEN", RUN, "LOCK", "UNLOCK", "LOCK", "HOOKGEN", RUN, "UNLOCK"], e)
        for what, step in (("the IPv4 jump", 'rm -f "$STATE/j4"'), ("the IPv6 jump", 'rm -f "$STATE/j6"'),
                           ("the record of what was meant to load", 'rm -f "$PDIR/expect"'),
                           ("a readable record (it holds text)", 'echo x > "$PDIR/expect"')):
            e, n = scenario(["begin", "early", "sh:" + step, "tail"])
            check("gone between the mangle step and the tail - %s: the tail runs the script again" % what,
                  e == ["HOOKGEN", RUN, "LOCK", "HOOKGEN", RUN, "UNLOCK"], e)
        e, n = scenario(["begin", "early", 'sh:rm -f "$STATE/j4" "$STATE/j6"', "tail"], extra={"FAKE_EXPECT": "0"})
        check("no mark rule was meant to load (record 0): no jump is expected, the tail does not run it again",
              e == ["HOOKGEN", RUN, "LOCK", "UNLOCK"], e)
        e, n = scenario(["begin", "early", "tail"], extra={"FAKE_GUARD": "1"})
        check("the lookup guard exists and is hooked in both families: in place (six iptables calls to know it)",
              e == ["HOOKGEN", RUN, "LOCK", "UNLOCK"] and n == 6, (e, n))
        for famn, f in (("IPv4", "h4"), ("IPv6", "h6")):
            e, n = scenario(["begin", "early", 'sh:rm -f "$STATE/%s"' % f, "tail"], extra={"FAKE_GUARD": "1"})
            check("the lookup guard exists but its %s hook is gone: the tail runs the script again" % famn,
                  e == ["HOOKGEN", RUN, "LOCK", "HOOKGEN", RUN, "UNLOCK"], e)
        allev = []
        for ops in (["begin", "early", "tail"], ["begin", "qos", "early", "tail"], ["begin", "tail"], ["rules"], ["reassert"]):
            allev += scenario(ops)[0]
        check("locks: every one taken is given back, and none is taken by a step that runs inside the build", balanced(allev), allev)

        # ---- outside a build
        e, n = scenario(["rules"])
        check("after add_multi_routes(): the lock, the script in its routing-rules-only mode, a walk request, the lock back",
              e == ["LOCK", RULES, "KICK 1", "UNLOCK"] and n == 0, (e, n))
        e, n = scenario(["reassert"])
        check("the whole re-assert outside a build (QoS setters, WireGuard client start) is what it was",
              e == ["LOCK", RUN, "KICK 1", "UNLOCK"], e)
        e, n = scenario(["rules", "begin", "early", "tail", "reassert"], nv={})
        check("Policy Routing off: nothing at all - no lock, no run, no hook write", e == [], e)
        AR = {"reaper_pbr_enable": "1", "reaper_pbr_armed": "1"}
        e, n = scenario(["rules", "begin", "early", "tail"], nv=AR, scripts=("apply", "candidate"))
        check("a change awaiting confirmation: the candidate is the script that runs, in both modes",
              e == ["LOCK", "RUN candidate rules", "KICK 1", "UNLOCK", "HOOKGEN", "RUN candidate whole", "LOCK", "UNLOCK"], e)
        e, n = scenario(["rules", "begin", "early"], nv=AR)
        check("armed but no candidate on disk: the committed script runs", e == ["LOCK", RULES, "KICK 1", "UNLOCK", "HOOKGEN", RUN], e)
        e, n = scenario(["begin", "early", "tail", "rules"], extra={"SCRIPT_BAD": "1"})
        check("a script that is not root's private file never runs; every lock is still given back",
              runs(e) == 0 and RULES not in e and balanced(e) and e.count("LOCK") == 2, e)
        e, n = scenario(["begin", "early", "tail", "rules"], scripts=())
        check("no script yet (first build after boot): nothing runs, nothing breaks", runs(e) == 0 and balanced(e) and "EXIT" not in " ".join(e), e)

    # ---- the source
    ra = strip_comments(cut(pbr, "void reaper_pbr_reassert(void)"))
    en = strip_comments(cut(pbr, "void reaper_pbr_fw_ensure(int held)"))
    rr = strip_comments(cut(pbr, "void reaper_pbr_reassert_rules(void)"))
    check("reaper_pbr.c: only a run that exits 0 counts as the build's run",
          "ppbr_fw_whole = (rc == 0);" in ra and "ppbr_fw_whole = (ppbr_live_run(\"\") == 0);" in en
          and "if (!ppbr_fw_whole || system(PPBR_INPLACE) != 0) {" in en)
    check("reaper_pbr.c: the routing-rules-only mode is asked for by its environment name, nowhere else",
          'ppbr_live_run("PBR_RULES_ONLY=1 ")' in rr and strip_comments(pbr).count('"PBR_RULES_ONLY=1 "') == 1)
    fwc = strip_comments(fw)
    sf = fwc[fwc.index("int start_firewall(int wanunit, int lanunit)"):]
    sf = sf[:sf.index("\nvoid enable_ip_forward(void)")]
    i_lock = sf.find('lock = file_lock("firewall");'); i_begin = sf.find("reaper_pbr_fw_begin();")
    i_ms = max(sf.rfind("mangle_setting("), sf.rfind("mangle_setting2("))
    i_v6 = sf.find('eval("ip6tables", "-t", "mangle", "-F");', i_ms)
    i_early = sf.find("reaper_pbr_fw_ensure(1);"); i_fwd = sf.find("enable_ip_forward();")
    i_unlock = sf.find("leave:\n\tfile_unlock(lock);"); i_tail = sf.find("reaper_pbr_fw_ensure(0);")
    i_addon = sf.find('run_custom_script("firewall-start"')
    check("firewall.c: the build clears the mark first thing under its lock",
          0 < i_lock < i_begin and sf[i_lock:i_begin].count(";") == 1 and sf.count("reaper_pbr_fw_begin();") == 1, (i_lock, i_begin))
    check("firewall.c: the run sits after every mangle builder and after the IPv6-off flush, before anything else, still under the lock",
          0 < i_ms < i_v6 < i_early < i_fwd < i_unlock and sf.count("reaper_pbr_fw_ensure(1);") == 1
          and "goto " not in sf[i_v6:i_early] and ":\n" not in sf[i_v6:i_early], (i_ms, i_v6, i_early, i_fwd, i_unlock))
    check("firewall.c: the tail asks once, after the lock is back and the other layers ran, before the add-on hook",
          0 < i_unlock < sf.find("reaper_guest_apply(1);") < i_tail < i_addon and sf.count("reaper_pbr_fw_ensure(0);") == 1, (i_unlock, i_tail, i_addon))
    check("firewall.c: no direct run of the Policy Routing scripts is left there",
          "/tmp/reaper_pbr/" not in sf and "sh /tmp/reaper_pbr/" not in fw)
    check("firewall.c: the QoS step is still fenced by the building mark in both mangle builders",
          len(re.findall(r"reaper_fw_building = 1;[^\n]*\n\t\t\tadd_iQosRules\(wan_if\);\n\t\t\treaper_fw_building = 0;", fw)) == 2)
    sites = {"wan.c": 2, "wanduck.c": 1, "rc.c": 1}
    for fn, want in sites.items():
        t = strip_comments(rd("rc", fn))
        got = len(re.findall(r"add_multi_routes\([^;{]*\);\s*\n\s*reaper_pbr_reassert_rules\(\);", t))
        check("rc/%s: %d add_multi_routes() site(s), each followed at once by the routing-rules re-assert" % (fn, want),
              got == want and "reaper_pbr_reassert();" not in t, got)
    qos = strip_comments(rd("rc", "qos.c")); wg = strip_comments(rd("rc", "wireguard.c"))
    check("the sites that lose more than the routing rules keep the whole re-assert (QoS x3, WireGuard client start, the OpenVPN no-DNS mark)",
          qos.count("reaper_pbr_reassert();") == 3 and wg.count("reaper_pbr_reassert();") == 1
          and "reaper_pbr_reassert();" in strip_comments(cut(pbr, "void reaper_pbr_nodns(int unit, int up)"))
          and "reaper_pbr_reassert_rules" not in qos + wg)
    rch = rd("rc", "rc.h")
    check("rc.h declares the three entry points",
          all(("extern void %s;" % p) in rch for p in ("reaper_pbr_fw_begin(void)", "reaper_pbr_fw_ensure(int held)", "reaper_pbr_reassert_rules(void)")))
finally:
    shutil.rmtree(td, ignore_errors=True)

if fails:
    print("\n%d FAIL:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall pass")
