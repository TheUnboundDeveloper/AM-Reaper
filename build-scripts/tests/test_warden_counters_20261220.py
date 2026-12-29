#!/usr/bin/env python3
"""Warden's block statistics without zeroing the rule counters (review 2026-12-20: C-B2, P-08 / H-P9, P-25; plan X8).

WHY.
  fold.sh banked Warden's live packet counters every 15 minutes and then ZEROED them with twelve `iptables -Z` /
  `ip6tables -Z` calls - each a read and a rewrite of the whole filter table, outside the firewall lock. A layer's
  commit that landed in between was undone without an error, or the zeroing was lost and the same packets were banked
  twice. It also wrote /jffs on every run (96 flash writes a day).

WHAT CHANGED (REAPER-WARDEN-NOZERO).
  Nothing is written to a table any more. fold.sh keeps the counters as it last read them (RAM, one row per stack and
  key) and banks cur - last; a counter that went down means that stack's chains were built anew, and apply.sh also
  says so ("fold.sh rebuilt"). The statistics live in RAM while the router runs; /jffs gets a copy at most once an
  hour, at a stop, at a retention reset and the first time, and only when something changed. stats.sh (the page) and
  blocks.sh (Alerts, the watcher) read through the same shell text as fold.sh. Cron: minutes 2, 17, 32, 47.

WHAT IT DOES. Builds rw_gen_fold(), rw_gen_blocks() and rw_gen_stats() of rc/rwarden.c on the host and runs the three
scripts they write - under sh and, when it is installed, under busybox ash with busybox's awk, sort, cut, cmp, grep and
date - against a stand-in iptables / ip6tables that prints whole-table listings from counters kept in files and records
every call that would write. Cases: the first run, a run with nothing new (no double count), growth between runs, the
hourly copy to /jffs and the copy skipped when nothing changed, a stop, a rebuild seen by a counter that went down, a
rebuild that only "rebuilt" can tell, a stack whose listing fails (not banked twice), both failing, the retention
reset, statistics saving off, a start with a store on /jffs, the page's numbers, the alert sums, the lock.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router - or no cc / sh).
"""
import json, os, re, shutil, subprocess, sys, tempfile, time

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "rwarden.c")):
    print("SKIP: no router source tree"); sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")
if not CC or not shutil.which("sh"):
    print("SKIP: no cc / sh"); sys.exit(77)

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:600]) if detail and not cond else ""))
    if not cond:
        fails.append(name)
def read(rel): return open(os.path.join(SRC, rel), encoding="utf-8", errors="surrogateescape").read()
def wr(p, s, x=False):
    with open(p, "w", newline="\n") as f: f.write(s)
    if x: os.chmod(p, 0o755)

rwd, rwt, wgc = read("rc/rwarden.c"), read("rc/rwatch.c"), read("rc/wallguard.c")

# ------------------------------------------------------------------------------------------------ the source
def fn(name):
    a = rwd.index("static void %s(void)\n{" % name); return rwd[a:rwd.index("\n}\n", a) + 3]
gen = fn("rw_gen_fold") + fn("rw_gen_blocks") + fn("rw_gen_stats")
check("no script Warden writes zeroes a counter any more", "iptables -Z" not in gen and "ip6tables -Z" not in gen and "-Z \\\"$C\\\"" not in rwd)
check("the carry file of the alerts is gone", "RW_CARRY" not in rwd and "alert.carry" not in rwd)
check("the three scripts share one reader", all(fn(x).count("\n\t  RW_SH_CTR\n") == 1 for x in ("rw_gen_fold", "rw_gen_blocks", "rw_gen_stats")))
ap = fn("rw_gen_apply")
check("apply.sh banks at its top and says 'rebuilt' right after its commit",
      0 < ap.find('"[ -x " RW_FOLD " ] && sh " RW_FOLD " 2>/dev/null\\n"') < ap.find("fputs(RW_SH_BATCH_COMMIT, f);")
      < ap.find('" RW_FOLD " rebuilt 2>/dev/null\\n"') < ap.find("fprintf(f, REAPER_HOOK_RUN);"))
check("stop_rwarden banks and copies to /jffs (fold.sh stop); a genuine disable drops the RAM copies too",
      'system(warden ? "sh " RW_FOLD " stop 2>/dev/null"' in rwd and "unlink(RW_RAMB);" in rwd and "unlink(RW_LAST);" in rwd)
check("P-25: Warden's checkpoint on minutes 2, 17, 32, 47; Wallguard's on 7, 22, 37, 52",
      '"2-59/15 * * * * sh " RW_FOLD : "2-59/15 * * * * sh " RW_DNSSH " fold"' in rwd and '"7-59/15 * * * * sh " SH_SCRIPT " fold expire"' in wgc
      and '"*/15 * * * * sh " RW_FOLD' not in rwd)
check("rwatch 3e reads the outbound count through blocks.sh win, never banked + live",
      "_ob=$(sh /tmp/rwarden/blocks.sh win 2>/dev/null); _od=${_ob%% *}; _os=${_ob#* }" in rwt
      and "iptables -nvxL RW_ODROP" not in rwt and "/jffs/rwarden/counters" not in rwt)
m = re.search(r"#define RW_SH_CTR \\\n(?:.*\\\n)*.*\n", rwd)
check("the shared reader is found", m is not None)
if fails:
    print("\n%d FAILED" % len(fails)); sys.exit(1)
SHCTR = m.group(0)
check("the shared reader holds no interval expression and no awk 'name (' (BusyBox awk)",
      not re.search(r"\{\d+(,\d*)?\}", SHCTR.replace("{print", "")) and not re.search(r"\b(?:print|split|substr|toupper|sub)\s+\(", SHCTR))

# ------------------------------------------------------------------------------------------------ the scripts
IPT = r'''#!/bin/sh
# stand-in for iptables / ip6tables: whole-table listings from counters kept in files; every write is recorded
f=${0##*/}; D=$CNT
case "$f" in ip6*) S=6; G=rw_g6_; T6=6 ;; *) S=4; G=rw_g_; T6= ;; esac
n() { cat "$D/$S.$1" 2>/dev/null || echo 0; }
row() { echo "    $1      $2 $3       all  --  *      *       0.0.0.0/0            0.0.0.0/0            $4"; }
case "$1" in
-nL) [ -f "$D/$S.gone" ] && exit 1; exit 0 ;;
-nvxL)
  [ -f "$D/$S.fail" ] && exit 1
  [ -f "$D/$S.gone" ] && { echo "Chain INPUT (policy ACCEPT 0 packets, 0 bytes)"; exit 0; }
  H="    pkts      bytes target     prot opt in     out     source               destination"
  echo "Chain INPUT (policy ACCEPT 12 packets, 999 bytes)"; echo "$H"; row 77 4000 REAPER_HOOK ""; echo
  echo "Chain REAPER_WARDEN (1 references)"; echo "$H"
  row "$(n threat)" 0 RW_DROP "match-set rw_threat$T6 src"; row "$(n ban)" 0 RW_DROP "match-set rw_ban$T6 src"
  row "$(n cn)" 0 RW_DROP "match-set ${G}cn src"; row "$(n ru)" 0 RW_DROP "match-set ${G}ru src"; row 5 300 RW_OUT ""; echo
  echo "Chain RW_OUT (1 references)"; echo "$H"; row "$(n ocn)" 0 RW_ODROP "match-set ${G}cn dst"; echo
  echo "Chain RW_SELF (1 references)"; echo "$H"; row "$(n scn)" 0 RW_SDROP "match-set ${G}cn dst"; echo
  echo "Chain RW_DROP (4 references)"; echo "$H"; row "$(n drop)" 60 DROP ""; echo
  echo "Chain RW_SDROP (1 references)"; echo "$H"; row "$(n sdrop)" 60 DROP ""; echo
  echo "Chain RW_ODROP (1 references)"; echo "$H"; row "$(n odrop)" 60 DROP "" ;;
*) echo "$f $*" >> "$D/writes.log" ;;
esac
exit 0
'''
KEYS = ("drop", "sdrop", "odrop", "threat", "ban", "cn", "ru", "ocn", "scn")

def build(tmp, rt, jf):
    defs = "\n".join(re.findall(r'^#define RW_\w+\s+(?:"|RW_|\d)[^\n]*', rwd, re.M))
    c = ('#include <stdio.h>\n#include <stdlib.h>\n#include <unistd.h>\n#include <sys/stat.h>\n#include "reaper_nv.h"\n' + defs + "\n" + SHCTR + "\n"
         + "#ifndef RW_THREAT_MAXELEM_S\n#define RW_THREAT_MAXELEM_S \"1048576\"\n#endif\n"
         + fn("rw_gen_fold") + fn("rw_gen_blocks") + fn("rw_gen_stats")
         + "int main(void) { rw_gen_fold(); rw_gen_blocks(); rw_gen_stats(); return 0; }\n")
    c = c.replace("/tmp/rwarden", rt).replace("/jffs/rwarden", jf)
    wr(os.path.join(tmp, "g.c"), c)
    r = subprocess.run([CC, "-w", "-iquote", os.path.join(SRC, "rc"), "-iquote", os.path.join(SRC, "shared"), "-o", os.path.join(tmp, "g"), os.path.join(tmp, "g.c")],
                       capture_output=True, text=True)
    return r

BB = shutil.which("busybox")
if not BB:
    print("note: no busybox on this host - the ash / busybox-awk run is left out")
for label in ["sh"] + (["ash"] if BB else []):
    T = "[%s] " % label
    tmp = tempfile.mkdtemp(prefix="wct_")
    try:
        rt, jf, binp, cnt, nvd = (os.path.join(tmp, x) for x in ("rwarden", "jffs", "bin", "cnt", "nv"))
        for x in (rt, jf, binp, cnt, nvd): os.mkdir(x)
        r = build(tmp, rt, jf)
        check(T + "the three writers build on the host", r.returncode == 0, r.stderr[:900])
        if r.returncode != 0:
            continue
        subprocess.run([os.path.join(tmp, "g")])
        fold, blocks, stats = (os.path.join(rt, x) for x in ("fold.sh", "blocks.sh", "stats.sh"))
        wr(os.path.join(binp, "iptables"), IPT, True); shutil.copy(os.path.join(binp, "iptables"), os.path.join(binp, "ip6tables"))
        wr(os.path.join(binp, "nvram"), '#!/bin/sh\n[ "$1" = get ] && cat "$NVD/$2" 2>/dev/null\nexit 0\n', True)
        wr(os.path.join(binp, "logger"), '#!/bin/sh\necho "$*" >> "$LOGF"\n', True)
        wr(os.path.join(binp, "usleep"), "#!/bin/sh\nsleep 0.02\n", True)
        wr(os.path.join(binp, "ipset"), "#!/bin/sh\nexit 0\n", True)
        shell = ["sh"]
        if label == "ash":
            have = set(subprocess.run([BB, "--list"], capture_output=True, text=True).stdout.split())
            for t in ("awk", "sort", "cut", "cmp", "grep", "cat", "mv", "rm", "date", "mkdir", "head", "flock", "sed"):
                if t in have:   # an applet this busybox lacks is taken from the host
                    os.symlink(BB, os.path.join(binp, t))
            shell = [BB, "ash"]
        env = dict(os.environ, PATH=binp + os.pathsep + os.environ["PATH"], CNT=cnt, NVD=nvd, LOGF=os.path.join(tmp, "log"))
        ramb, last, ctr = os.path.join(rt, "counters"), os.path.join(rt, "ctr.last"), os.path.join(jf, "counters")
        def setc(fam, **kw):
            for k, v in kw.items(): wr(os.path.join(cnt, "%s.%s" % (fam, k)), str(v))
        def run(script, *a):
            p = subprocess.run(shell + [script] + list(a), capture_output=True, text=True, env=env)
            return p.stdout.strip(), p.stderr.strip()
        def store(p=None):
            d = {}
            try:
                for l in open(p or ramb).read().splitlines():
                    f = l.split()
                    if f and f[0] == "CC": d["CC:" + f[1]] = int(f[2])
                    elif f: d[f[0]] = int(f[1])
            except OSError:
                return None
            return d
        def writes():
            p = os.path.join(cnt, "writes.log"); return open(p).read() if os.path.exists(p) else ""
        def flag(fam, name, on):
            p = os.path.join(cnt, "%s.%s" % (fam, name))
            if on: wr(p, "1")
            elif os.path.exists(p): os.unlink(p)
        def page():
            o, e = run(stats)
            try: return json.loads(o)
            except ValueError: return {"bad": o, "err": e}

        # ---- 1) the first run
        setc(4, drop=100, sdrop=3, odrop=10, threat=40, ban=5, cn=30, ru=20, ocn=7, scn=2)
        setc(6, drop=9, sdrop=2, odrop=1, threat=1, cn=4)
        b0, _ = run(blocks)
        check(T + "before any run: blocks.sh prints what the counters hold (router itself, outbound; both stacks)", b0 == "5 11", b0)
        o, e = run(fold)
        s1 = store()
        want1 = {"TOTAL": 125, "THREAT": 41, "BAN": 5, "OUT": 11, "SELF": 5, "CC:CN": 43, "CC:RU": 20}
        check(T + "first run: the store holds every counter of both stacks, in the keys the page reads",
              s1 is not None and all(s1.get(k) == v for k, v in want1.items()) and s1.get("SINCE", 0) > 1700000000 and not e, (s1, e))
        check(T + "first run: /jffs gets its copy at once (there was none), the same content",
              store(ctr) == s1 and open(ctr).read() == open(ramb).read())
        check(T + "the store's lines are in a fixed order (a copy that did not change is not written again)",
              [l.split()[0] for l in open(ramb).read().splitlines()] == ["SINCE", "TOTAL", "THREAT", "BAN", "OUT", "SELF", "CC", "CC"])
        check(T + "nothing was written to a table", writes() == "", writes())
        # ---- 2) nothing new: no double count (the old script could only be idempotent by zeroing)
        run(fold); run(fold)
        check(T + "two more runs with nothing new: the store is unchanged", store() == s1, store())
        check(T + "blocks.sh: the sum is the same after the bank as before it", run(blocks)[0] == "5 11", run(blocks)[0])
        # ---- 3) growth between runs: the readers see it at once, the bank takes only the difference
        setc(4, drop=105, cn=33, odrop=12); setc(6, drop=10)
        pg = page()
        check(T + "stats.sh: total, buckets and the country table = the store + what the counters gained",
              pg.get("blocked", {}).get("total") == 133 and pg["blocked"]["geo"] == 66 and pg["blocked"]["threat"] == 41 and pg["blocked"]["ban"] == 5
              and pg["blocked"]["uncl"] == 21 and pg["out_n"] == 13 and pg["self_n"] == 5 and pg["blocked"]["since"] == s1["SINCE"]
              and pg["blocked"]["top"][0] == {"cc": "CN", "n": 46} and pg["self"] == 1 and pg["out"] == 1, pg)
        check(T + "blocks.sh: the outbound sum grew by 2; with win: the window's outbound count and its start",
              run(blocks)[0] == "5 13" and run(blocks, "win")[0] == "13 %d" % s1["SINCE"], (run(blocks)[0], run(blocks, "win")[0]))
        m0 = os.stat(ctr).st_mtime
        run(fold)
        s2 = store()
        check(T + "second run: only the difference is banked", s2["TOTAL"] == 133 and s2["OUT"] == 13 and s2["CC:CN"] == 46 and s2["CC:RU"] == 20, s2)
        check(T + "second run within the hour: /jffs is left alone", os.stat(ctr).st_mtime == m0 and store(ctr) == s1)
        # ---- 4) the hourly copy, and no write when nothing changed
        os.utime(ctr, (time.time() - 3600, time.time() - 3600)); run(fold)
        check(T + "an hour after the last copy: /jffs gets the store", store(ctr) == s2 and os.stat(ctr).st_mtime > time.time() - 60)
        old = time.time() - 7200; os.utime(ctr, (old, old)); run(fold)
        check(T + "an hour later with nothing new: the file on /jffs is not written again", abs(os.stat(ctr).st_mtime - old) < 2)
        # ---- 5) a stop
        os.utime(ctr, None); setc(4, drop=106); run(fold, "stop")
        check(T + "fold.sh stop: banked and copied to /jffs at once", store()["TOTAL"] == 134 and store(ctr)["TOTAL"] == 134, (store(), store(ctr)))
        # ---- 6) the chains built anew, seen by a counter that went down (IPv4 only: IPv6 keeps its last read)
        setc(4, drop=4, sdrop=1, odrop=0, threat=2, ban=0, cn=1, ru=0, ocn=0, scn=0); setc(6, drop=12)
        run(fold)
        s3 = store()
        check(T + "a stack whose counters went down counts from zero; the other stack's difference is banked as before",
              s3["TOTAL"] == 134 + 5 + 2 and s3["THREAT"] == 41 + 2 and s3["SELF"] == 5 + 1 and s3["CC:CN"] == 46 + 1 and s3["OUT"] == 13, s3)
        # ---- 7) 'rebuilt' (apply.sh, right after its commit): the counters as they stand are the new last read
        Z = dict(drop=0, sdrop=0, odrop=0, threat=0, ban=0, cn=0, ru=0, ocn=0, scn=0)
        setc(4, **Z); setc(6, **Z)                    # the commit: every chain built anew, every counter at zero
        run(fold, "rebuilt")
        rows = sorted(x for x in open(last).read().split("\n") if x)
        check(T + "fold.sh rebuilt: nothing is banked; the last read is the counters as they stand; the two alert sums stay",
              store() == s3 and "4 TOTAL 0" in rows and "6 TOTAL 0" in rows and "A OUT 13" in rows and "A SELF 6" in rows, (store(), rows))
        setc(4, drop=50, sdrop=1, odrop=0, threat=2, cn=1); setc(6, drop=20, sdrop=2, odrop=1, threat=1, cn=4)
        run(fold)
        s4 = store()
        check(T + "... so counters that have already climbed past their old values are still counted from zero (51 + 23)",
              s4["TOTAL"] == s3["TOTAL"] + 51 + 23 and s4["CC:CN"] == s3["CC:CN"] + 5, (s3, s4))
        check(T + "the alert sums never went back through all of it", run(blocks)[0] == "9 14", run(blocks)[0])
        run(fold, "rebuilt"); run(fold)
        check(T + "'rebuilt' on chains that were NOT reset: nothing is counted a second time", store() == s4 and run(blocks)[0] == "9 14", (store(), run(blocks)[0]))
        # ---- 8) a listing that fails
        flag(6, "fail", True); setc(4, drop=52)
        run(fold)
        s5 = store()
        check(T + "IPv6 listing fails: IPv4's difference is banked, nothing else", s5["TOTAL"] == s4["TOTAL"] + 2, (s4["TOTAL"], s5["TOTAL"]))
        flag(6, "fail", False); setc(6, drop=21)
        run(fold)
        check(T + "... and when it answers again only its difference since the last good read is banked (not all of it a second time)",
              store()["TOTAL"] == s5["TOTAL"] + 1, (s5["TOTAL"], store()["TOTAL"]))
        flag(4, "fail", True); flag(6, "fail", True); before, lb = store(), open(last).read()
        run(fold); pgf = page()
        check(T + "both listings fail: nothing is banked, the last read is kept, the page shows the store",
              store() == before and open(last).read() == lb and pgf.get("blocked", {}).get("total") == before["TOTAL"], (store(), pgf))
        flag(4, "fail", False); flag(6, "fail", False)
        # ---- 9) the retention reset
        wr(os.path.join(nvd, "rwarden_reset"), "24h")
        txt = open(ramb).read(); wr(ramb, re.sub(r"^SINCE \d+", "SINCE %d" % (int(time.time()) - 90000), txt, flags=re.M))
        b9 = run(blocks)[0]
        run(fold)
        s9 = store()
        check(T + "retention interval reached: a new window (SINCE now, TOTAL 0, OUT 0), copied to /jffs at once, one log line",
              s9["TOTAL"] == 0 and s9["OUT"] == 0 and s9["SINCE"] > time.time() - 60 and "CC:CN" not in s9 and store(ctr) == s9
              # busybox ash runs its own logger applet, not the stand-in: the line is read under sh
              and (label != "sh" or "block statistics reset - retention interval reached" in open(env["LOGF"]).read()), s9)
        check(T + "... the alert sums do not go back at a reset", run(blocks)[0] == b9, (b9, run(blocks)[0]))
        setc(4, drop=55, odrop=1); run(fold)
        check(T + "... and the new window counts what came after it", store()["TOTAL"] == 4 and store()["OUT"] == 1, store())
        os.unlink(os.path.join(nvd, "rwarden_reset"))
        # ---- 10) statistics saving off
        wr(os.path.join(nvd, "rwarden_stats_save"), "0"); os.unlink(ctr); setc(4, drop=60); run(fold, "stop")
        check(T + "statistics saving off: counted in RAM (the page still shows it), no file on /jffs - not even at a stop",
              store()["TOTAL"] == 9 and not os.path.exists(ctr) and page()["blocked"]["total"] == 9 and page()["save"] == 0, (store(), os.listdir(jf)))
        os.unlink(os.path.join(nvd, "rwarden_stats_save"))
        # ---- 11) a start of the router: RAM is empty, /jffs has the store, the chains are new
        os.unlink(ramb); os.unlink(last)
        wr(ctr, "SINCE 1766188800\nTOTAL 42591612\nTHREAT 7\nBAN 1\nOUT 42000000\nCC CN 9\n")
        flag(4, "gone", True); flag(6, "gone", True); run(fold)
        check(T + "after a start, before the chains exist (apply.sh's top): the store comes from /jffs, nothing is added",
              store() == {"SINCE": 1766188800, "TOTAL": 42591612, "THREAT": 7, "BAN": 1, "OUT": 42000000, "CC:CN": 9}, store())
        flag(4, "gone", False); flag(6, "gone", False)
        setc(4, **Z); setc(6, **Z); run(fold, "rebuilt")          # apply.sh built the chains
        setc(4, drop=3, sdrop=0, odrop=2, threat=0, ban=0, cn=1, ru=0, ocn=1, scn=0)
        run(fold)
        s11 = store()
        check(T + "... then the new chains' counts are added to it (large numbers kept exact)",
              s11["TOTAL"] == 42591617 and s11["OUT"] == 42000002 and s11["CC:CN"] == 11 and s11["SINCE"] == 1766188800 and s11["SELF"] == 0, s11)
        check(T + "blocks.sh win: the window's outbound count and start, as rwatch 3e reads them", run(blocks, "win")[0] == "42000002 1766188800", run(blocks, "win")[0])
        # ---- 12) the lock, and no table write anywhere
        if label == "sh":   # busybox ash runs its own usleep applet: the 5 s of polling would outlast the holder
            hold = subprocess.Popen(["sh", "-c", "exec 9>%s/ctr.lock; flock -n 9; echo held; sleep 3" % rt], stdout=subprocess.PIPE, text=True)
            hold.stdout.readline(); bl = run(blocks)[0]; hold.wait()
            check(T + "while fold.sh holds the lock blocks.sh prints nothing (the caller asks again)", bl == "", bl)
        check(T + "through every case: not one call that writes a table", writes() == "", writes()[:300])
        left = [x for x in os.listdir(rt) if x.startswith(("fold.", "blk.", "ch.")) and x not in ("fold.sh",)]
        check(T + "no scratch file is left behind", not left, left)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if fails:
    print("\n%d FAILED" % len(fails)); sys.exit(1)
print("\nall checks passed")
