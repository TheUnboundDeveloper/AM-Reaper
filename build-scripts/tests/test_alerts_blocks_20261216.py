#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Alerts for what Warden and Dreadwatch block (REAPER-ALERT-BLOCKS, 2026-12-16).

WHY THIS EXISTS. A device - or the router itself - that reaches for an address Warden blocks, or looks up a name
Dreadwatch blocks, may be calling home; only the counters and the firewall log showed it. The counters are zeroed every
15 minutes by fold.sh, so whoever compares them now and then loses what came in between.

WHAT IT DOES. Builds rw_gen_fold() and rw_gen_blocks() of rc/rwarden.c on the host and runs the two scripts they write
against a stand-in iptables: the sum blocks.sh prints is the same before and after fold.sh zeroed the live counters, also
at a retention reset, and nothing is printed while fold.sh holds the lock. Then runs the real rnotify.sh, under sh and
busybox ash when there is one: the first run only notes the count, the first block is queued at once, the next ones at
most once an hour per kind with everything since, a count that began again is not a loss, a switch that is off costs
nothing, and the detail names the address or device but never the name that was looked up. Last, the page: three switches,
and a note where the source is off.

Exit 0 pass, 1 fail, 77 skipped (no gcc, or no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)
SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "wallguard", "rnotify.sh")):
    skip("no router tree (argv[1] or REAPER_ROUTER_SRC)")
CC = shutil.which("gcc") or shutil.which("cc")
if not CC: skip("no host C compiler")
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)
        if detail != "": print("       " + str(detail)[:800])
def read(rel): return open(os.path.join(SRC, rel), encoding="utf-8", errors="surrogateescape").read()
def wr(p, s, x=False):
    open(p, "w").write(s)
    if x: os.chmod(p, 0o755)

rwd, rwt, page, sh = read("rc/rwarden.c"), read("rc/rwatch.c"), read("www/Reaper_Firewall.asp"), read("wallguard/rnotify.sh")
check("the marker is in the sources", all("REAPER-ALERT-BLOCKS" in t for t in (rwd, rwt, page, sh, read("shared/reaper_alert.h"))))
if fails: sys.exit(1)

tmp = tempfile.mkdtemp(prefix="abl_")
try:
    # ------------------------------------------------------------------ the two generated scripts
    rt, jf, binp = (os.path.join(tmp, x) for x in ("rwarden", "jffs", "bin"))
    for x in (rt, jf, binp): os.mkdir(x)
    def fn(name):
        a = rwd.index("static void %s(void)\n{" % name); return rwd[a:rwd.index("\n}\n", a) + 3]
    defs = "\n".join(re.findall(r'^#define RW_\w+\s+(?:"|RW_)[^\n]*', rwd, re.M))
    # 2026-12-20 (REAPER-WARDEN-NOZERO): the shell text fold.sh, blocks.sh and stats.sh share (a macro of several lines)
    defs += "\n" + re.search(r"#define RW_SH_CTR \\\n(?:.*\\\n)*.*\n", rwd).group(0)
    c = ("#include <stdio.h>\n#include <stdlib.h>\n#include <unistd.h>\n#include <sys/stat.h>\n#include \"reaper_nv.h\"\n" + defs + "\n"
         + fn("rw_gen_fold") + fn("rw_gen_blocks") + "int main(void) { rw_gen_fold(); rw_gen_blocks(); return 0; }\n")
    c = c.replace("/tmp/rwarden", rt).replace("/jffs/rwarden", jf)
    wr(os.path.join(tmp, "g.c"), c)
    r = subprocess.run([CC, "-w", "-iquote", os.path.join(SRC, "rc"), "-o", os.path.join(tmp, "g"), os.path.join(tmp, "g.c")], capture_output=True, text=True)
    check("the two writers build on the host", r.returncode == 0, r.stderr)
    subprocess.run([os.path.join(tmp, "g")])
    fold, blocks = os.path.join(rt, "fold.sh"), os.path.join(rt, "blocks.sh")
    # iptables: -nvxL prints the counts kept in files; any other call would write a table and is recorded
    # (2026-12-20, REAPER-WARDEN-NOZERO: fold.sh zeroed the counters and kept a carry file; it writes nothing now - it
    # banks what the counters gained since its last read, and blocks.sh prints two sums that fold.sh keeps in RAM)
    wr(os.path.join(binp, "iptables"), r"""#!/bin/sh
f=${0##*/}; D=$CNT
show() { echo "Chain $1 (1 references)"; echo "    pkts      bytes target     prot opt in     out     source               destination"; echo "    $(cat $D/$f.$1 2>/dev/null || echo 0)     60 DROP       all  --  *      *       0.0.0.0/0            0.0.0.0/0"; echo; }
case "$1" in
-nL) exit 0 ;;
-nvxL) if [ -n "$2" ]; then show $2; else for c in RW_DROP RW_SDROP RW_ODROP; do show $c; done; fi ;;
*) echo "$f $*" >> $D/writes.log ;;
esac
""", True)
    shutil.copy(os.path.join(binp, "iptables"), os.path.join(binp, "ip6tables"))
    wr(os.path.join(binp, "nvram"), '#!/bin/sh\n[ "$1" = get ] && cat "$NVD/$2" 2>/dev/null\nexit 0\n', True)
    wr(os.path.join(binp, "logger"), '#!/bin/sh\necho "$*" >> "$LOGF"\n', True)
    wr(os.path.join(binp, "usleep"), "#!/bin/sh\nsleep 0.02\n", True)
    cnt, nvd = os.path.join(tmp, "cnt"), os.path.join(tmp, "nv"); os.mkdir(cnt); os.mkdir(nvd)
    env = dict(os.environ, PATH=binp + os.pathsep + os.environ["PATH"], CNT=cnt, NVD=nvd, LOGF=os.path.join(tmp, "log"))
    def setc(**kw):
        for k, v in kw.items(): wr(os.path.join(cnt, k.replace("ip6_", "ip6tables.").replace("ip4_", "iptables.")), str(v))
    def live(): return open(os.path.join(cnt, "iptables.RW_SDROP")).read().strip()
    def blk(): return subprocess.run(["sh", blocks], capture_output=True, text=True, env=env).stdout.strip()
    def do_fold(*a): subprocess.run(["sh", fold] + list(a), capture_output=True, env=env)
    setc(ip4_RW_SDROP=3, ip6_RW_SDROP=2, ip4_RW_ODROP=10, ip6_RW_ODROP=1, ip4_RW_DROP=999)
    b0 = blk(); do_fold(); z = live(); b1 = blk()
    check("blocks.sh: '<router itself> <outbound>', both IP families, the inbound drops not in it", b0 == "5 11", b0)
    check("fold.sh leaves the live counters alone and the sum stays the same", z == "3" and b1 == "5 11", (z, b1))
    setc(ip4_RW_SDROP=4); do_fold()
    check("... and keeps growing over a second run", blk() == "6 11", blk())
    setc(ip4_RW_SDROP=1, ip4_RW_ODROP=0, ip4_RW_DROP=0)    # the IPv4 chains were built anew: its counters count from zero
    check("chains built anew (counters went down): the sum goes on from where it was", blk() == "7 11", blk())
    do_fold(); do_fold("rebuilt"); do_fold()
    check("... also through apply.sh's bank and 'rebuilt', and nothing is counted twice", blk() == "7 11", blk())
    wr(os.path.join(nvd, "rwarden_reset"), "24h"); wr(os.path.join(rt, "counters"), "SINCE 1000\nTOTAL 50\nOUT 1\n")
    do_fold()
    check("a retention reset starts a new window in the store; the alert sums stay",
          live() == "1" and blk() == "7 11" and "TOTAL 0" in open(os.path.join(jf, "counters")).read(), blk())
    os.unlink(os.path.join(nvd, "rwarden_reset")); wr(os.path.join(nvd, "rwarden_stats_save"), "0"); setc(ip4_RW_SDROP=3); do_fold()
    check("with statistics saving off the sums are kept all the same (they are in RAM)", live() == "3" and blk() == "9 11", blk())
    hold = subprocess.Popen(["sh", "-c", "exec 9>%s/ctr.lock; flock -n 9; echo held; sleep 3" % rt], stdout=subprocess.PIPE, text=True)
    hold.stdout.readline(); b = blk(); hold.wait()
    check("while fold.sh holds the lock nothing is printed", b == "", b)
    f3 = fn("rw_gen_fold")
    check("fold.sh writes no table: no -Z, no carry file; not one writing call was made",
          "iptables -Z" not in f3 and "_carry" not in f3 and "RW_CARRY" not in rwd and not os.path.exists(os.path.join(cnt, "writes.log")))
    check("rwatch 3b follows the same sum, and no answer is no finding", "SD=$(sh /tmp/rwarden/blocks.sh 2>/dev/null | cut -d' ' -f1)" in rwt and "iptables -nvxL RW_SDROP" not in rwt)

    # ------------------------------------------------------------------ the sender
    EVS = "warden-self,warden-out,dread-block"
    BB = shutil.which("busybox")
    for label, shl in (("sh", ["sh"]),) + ((("ash", [BB, "ash"]),) if BB else ()):
        T = "[%s] " % label
        d = os.path.join(tmp, label); D, J = os.path.join(d, "n"), os.path.join(d, "j")
        os.makedirs(D); os.makedirs(J); Q = os.path.join(D, "q")
        wr(os.path.join(nvd, "rnotify_enable"), "1"); wr(os.path.join(nvd, "sw_mode"), "1"); wr(os.path.join(nvd, "ntp_ready"), "1"); wr(os.path.join(nvd, "rnotify_ev"), EVS)
        wr(os.path.join(nvd, "rwarden_stats_save"), "1")
        num, fwl, dc = os.path.join(d, "num"), os.path.join(d, "fw.log"), os.path.join(d, "dc")
        wr(os.path.join(d, "blocks.sh"), 'cat "%s"\n' % num)
        lines = "".join("2026-12-16T10:00:%02d REAPER-WARDEN-%s IN=br0 OUT=eth0 SRC=%s DST=%s LEN=60 PROTO=TCP\n" % x for x in
                        ((1, "SELF", "192.0.2.1", "203.0.113.9"), (2, "SELF", "192.0.2.1", "203.0.113.7"), (3, "SELF", "192.0.2.1", "203.0.113.7"),
                         (4, "OUT", "192.168.50.20", "203.0.113.1"), (5, "OUT", "192.168.50.21", "203.0.113.1"), (6, "OUT", "192.168.50.21", "203.0.113.2")))
        wr(fwl, lines)
        # the channels are all off: what is queued is read from the batch before it is dropped - so look at the queue itself
        body = sh.replace("if [ \"$_en\" = 1 ]; then blk_check; ingest; deliver; fi", "if [ \"$_en\" = 1 ]; then blk_check; fi")
        check(T + "the run compares the counts before it sends", body != sh)
        script = os.path.join(d, "rnotify.sh"); wr(script, body)
        def go(up, a, b, total=0, clients="", names="NAME bad.example 5 f 1\n"):
            wr(num, "%s %s\n" % (a, b) if a is not None else ""); wr(dc, "SINCE 1\nTOTAL %d\n%s%s" % (total, names, clients))
            shutil.rmtree(Q, ignore_errors=True)
            r = subprocess.run(shl + [script, "run"], capture_output=True, text=True, env=dict(env, RNOTIFY_DIR=D, RNOTIFY_JFFS=J, RNOTIFY_NOW="1800000000",
                RNOTIFY_UP=str(up), RNOTIFY_CRU="true", RNOTIFY_BLOCKS=os.path.join(d, "blocks.sh"), RNOTIFY_FWLOG=fwl, RNOTIFY_DCJ=dc, RNOTIFY_DCT=dc + ".none"))
            go.err = r.stderr
            return sorted(tuple(open(os.path.join(Q, f)).read().rstrip("\n").split("\t")[1:]) for f in os.listdir(Q)) if os.path.isdir(Q) else []
        C1 = "CLIENT 192.168.50.30 100 1\nCLIENT 192.168.50.31 5 1\n"
        C2 = "CLIENT 192.168.50.30 101 1\nCLIENT 192.168.50.31 12 1\n"
        o = go(1000, 7, 40, 500, C1)
        check(T + "the first run only notes the counts", o == [] and go.err == "", (o, go.err))
        check(T + "nothing new, nothing queued", go(1060, 7, 40, 500, C1) == [])
        o = go(1120, 10, 42, 508, C2)
        check(T + "the first blocks are queued at once, each kind by itself, with the address most of them name",
              o == [("dread-block", "8 blocked, most: 192.168.50.31 (7)"), ("warden-out", "2 blocked, most: 192.168.50.21 (2)"), ("warden-self", "3 blocked, most: 203.0.113.7 (2)")], (o, go.err))
        check(T + "the name that was looked up is never in it", "bad.example" not in str(o))
        check(T + "more within the hour is kept back", go(1180, 20, 42, 508, C2) == [] and go(4600, 21, 42, 508, C2) == [])
        o = go(4720, 22, 42, 508, C2)
        check(T + "after the hour one alert with everything since the last", len(o) == 1 and o[0][0] == "warden-self" and o[0][1].startswith("12 blocked"), o)
        check(T + "no answer from blocks.sh: nothing happens, nothing is lost", go(8400, None, None, 508, C2) == [] and go(8460, 23, 42, 508, C2)[0][1].startswith("1 blocked"))
        o = go(12100, 2, 42, 508, C2)
        check(T + "a count that began again counts from zero", len(o) == 1 and o[0][1].startswith("2 blocked"), o)
        wr(os.path.join(nvd, "rnotify_ev"), "warden-out"); go(15800, 50, 42)
        gone = not os.path.exists(os.path.join(D, "blk.warden-self"))
        wr(os.path.join(nvd, "rnotify_ev"), EVS); o = go(15860, 90, 42, 508, C2)
        check(T + "a switch that was off starts afresh when it comes on again", gone and o == [], o)
        wr(os.path.join(nvd, "rnotify_enable"), "0"); go(15920, 99, 99)
        check(T + "alerts off: the notes go", not [f for f in os.listdir(D) if f.startswith("blk.")], os.listdir(D))
        os.unlink(os.path.join(nvd, "rnotify_ev"))
        sh_def = re.search(r"^EV_DEF=(\S+)$", sh, re.M).group(1).split(",")
        check(T + "warden-self is in the starting set, the two others are not", "warden-self" in sh_def and "warden-out" not in sh_def and "dread-block" not in sh_def)

    # ------------------------------------------------------------------ the page
    NODE = shutil.which("node") or shutil.which("nodejs")
    a = page.index("function alNoSrc(id){"); f = page[a:page.index("\n}\n", a) + 3]
    check("page: the three switches", all("{id:'%s',ids:['%s']," % (e, e) in page for e in EVS.split(",")))
    if NODE:
        js = re.sub(r"<#(\w+)#>", lambda m: {"RALR_95": "OFF %1", "RALR_96": "INBOUND", "RWDN_69": "SELFSW"}[m.group(1)], f)
        js += "var r=[];[['1','1','both','1'],['0','1','both','0'],['1','0','in','1'],['1','1','out','1']].forEach(function(v){AL_SRC={warden:v[0],self:v[1],dir:v[2],dread:v[3]};r.push(['warden-self','warden-out','dread-block','boot'].map(alNoSrc));});console.log(JSON.stringify(r));"
        o = subprocess.run([NODE, "-e", "var AL_SRC;" + js], capture_output=True, text=True).stdout.strip()
        check("page: a note under a switch whose source is off, none otherwise",
              o == '[["","","",""],["OFF Warden","OFF Warden","OFF Dreadwatch",""],["OFF \\"SELFSW\\"","INBOUND","",""],["","","",""]]', o)
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print("\n%s" % ("all checks passed" if not fails else "%d check(s) failed" % len(fails)))
sys.exit(1 if fails else 0)
