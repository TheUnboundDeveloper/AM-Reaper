#!/usr/bin/env python3
"""reaper_diag v1.3.63, section 12b: a D-state process counts only when it is D in every re-sample (REAPER-DIAG-DSTATE).

Field report (RT-BE88U, v4.0.0, 2026-12-08): the diag flagged a kworker "in D-state, age ~50 097 s (~14 h)" with the
stack msleep <- merlin_chk_lane_link_status+0x78 <- ... <- phy_link_work_cb, and it was gone a day later. That is
Broadcom's 1 Hz PHY link poll (bcmdrivers/opensource/phy/phy_drv.c), which sleeps ~10-20 ms per linked SerDes port in
an msleep() loop - uninterruptible, so D for that instant - and 12b read the state ONCE and printed the PROCESS age
(uptime - starttime) as if it were the time in D. Now the walk only collects candidates; each is read again 10 times
over ~2 s: 10/10 = stuck (counted, WARN, wait point + top of the kernel stack), fewer = "D-brief", no finding.

v1.3.65 (2026-12-27): the candidates are sampled together - ten waits for all of them, not ten for each (it took up
to 16 s for eight candidates, 80 s where usleep is missing).

The block is lifted from the tree and run against a fixture /proc (RDIAG_PROC) under sh and busybox ash.
Exit 0 pass, 1 fail, 77 skipped (no router source tree).
"""
import os, re, shutil, subprocess, sys, tempfile
import diag_ver	# one source for the diag version: the script's own VER line (tooling item 14)

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "others", "reaper_diag")):
    skip("no router source tree (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)")
D = open(os.path.join(SRC, "others", "reaper_diag"), encoding="utf-8").read()
A = open(os.path.join(SRC, "www", "Reaper_Diag.asp"), encoding="utf-8").read()

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:400] if detail else ""))

check("the script carries a diag version and the page shows the same one", diag_ver.ver_line(D) in D and diag_ver.page_span(D) in A)
check("the /proc walk only collects D candidates (pid, process age, name); nothing counts there",
      '    D) echo "$PID $AGE $CMD" >> "$DSTF";;' in D and 'D) DST=$((DST+1))' not in D
      and 'DSTF="$CPUF.dst"; : > "$DSTF"' in D)
check("the finding names the rule (D in 10 of 10 samples) and only stuck ones raise it",
      '[ "$DST" -gt 0 ] && finding WARN "$DST process(es) stuck in uninterruptible D-state (D in 10 of 10 samples over 2 s) - see 12b"' in D
      and "finding WARN" not in D[D.find("# v1.3.63 (field report RT-BE88U"):D.find('rm -f "$DSTF"')])
m = re.search(r"# v1\.3\.63 \(field report RT-BE88U 2026-12-08, REAPER-DIAG-DSTATE\).*?\nrm -f \"\$DSTF\"\n", D, re.S)
check("the re-sample block found", m is not None)
SH = shutil.which("sh"); BB = shutil.which("busybox")
if m and SH:
    work = tempfile.mkdtemp(prefix="dstate_")
    try:
        proc = os.path.join(work, "proc")
        def mk(pid, comm, state, wchan="", stack=None):
            d = os.path.join(proc, str(pid)); os.makedirs(d, exist_ok=True)
            open(os.path.join(d, "stat"), "w").write("%d (%s) %s 2 0 0 0 -1 69238880 0 0 0 0 0 5 0 0 20 0 1 0 1234 0 0\n" % (pid, comm, state))
            open(os.path.join(d, "wchan"), "w").write(wchan)
            if stack is not None: open(os.path.join(d, "stack"), "w").write(stack)
        mk(101, "kworker/u8:2", "D", "msleep",
           "[<0>] __switch_to+0xe8/0x170\n[<0>] msleep+0x28/0x40\n[<0>] merlin_chk_lane_link_status+0x78/0x490\n"
           "[<0>] dsl_merlin16_serdes_link_stats+0xc/0x20\n[<0>] serdes_link_stats+0x20/0xd0\n[<0>] phy_dsl_serdes_read_status+0x114/0x8d0\n"
           "[<0>] phy_dsl_serdes_read_status_lock+0x28/0x50\n")
        mk(102, "kworker/1:0", "I", "worker_thread")
        mk(104, "my proc", "S", "")
        def run(shell, cands):
            dstf = os.path.join(work, "dst.txt"); open(dstf, "w").write("".join("%s\n" % c for c in cands))
            script = ('usleep() { echo w >> "%s.waits"; }\nDST=0\nDSTF="%s"\nRDIAG_PROC="%s"\n' % (dstf, dstf, proc) + m.group(0)
                      + 'echo "COUNTS $DST $DSTB"\necho "WAITS $(cat "%s.waits" 2>/dev/null | wc -l)"\nrm -f "%s.waits"\n' % (dstf, dstf))
            sp = os.path.join(work, "t.sh"); open(sp, "w").write(script)
            cmd = [BB, "ash", sp] if shell == "busybox" else [shell, sp]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            return r.stdout, r.returncode, os.path.exists(dstf)
        for shell in [SH] + (["busybox"] if BB else []):
            tag = "ash" if shell == "busybox" else "sh"
            out, rc, left = run(shell, ["101 50097 kworker/u8:2", "102 50097 kworker/1:0", "103 7 gone", "104 9 my proc"])
            lines = out.splitlines()
            check("[%s] a thread D in every sample is stuck: counted, process age said so, wait point and its stack" % tag,
                  "  D-state   pid=101 kworker/u8:2 in D 10/10 samples over 2 s  process age=50097s  wchan=msleep" in lines
                  and "    stack: merlin_chk_lane_link_status+0x78/0x490" in lines and "    stack: __switch_to+0xe8/0x170" in lines
                  and not any("phy_dsl_serdes_read_status_lock" in l for l in lines), out)
            check("[%s] a thread that is no longer D, one that exited and one with a space in its name: D-brief, not counted" % tag,
                  "  D-brief   pid=102 kworker/1:0 in D 0/10 samples (process age=50097s, wchan=worker_thread) - a short uninterruptible sleep, normal" in lines
                  and any(l.startswith("  D-brief   pid=103 gone in D 0/10") for l in lines)
                  and any(l.startswith("  D-brief   pid=104 my proc in D 0/10") for l in lines), out)
            check("[%s] counts: 1 stuck, 3 brief; the candidate file removed; exit 0" % tag,
                  "COUNTS 1 3" in lines and not left and rc == 0, (out, rc, left))
            check("[%s] four candidates are sampled together: ten waits in all (v1.3.65), not ten each" % tag,
                  [l.split()[1] for l in lines if l.startswith("WAITS ")] == ["10"], out)
            out, rc, left = run(shell, ["102 1 kworker/1:0"] * 9)
            check("[%s] at most 8 candidates are re-sampled (2 s each), the rest said" % tag,
                  out.count("D-brief") == 8 and "  (further D-state candidates not re-sampled)" in out.splitlines(), out)
            out, rc, left = run(shell, [])
            check("[%s] no candidate: nothing printed, no wait, counts 0 0" % tag, out.split() == ["COUNTS", "0", "0", "WAITS", "0"], out)
    finally:
        shutil.rmtree(work, ignore_errors=True)

if fails:
    print("FAILED %d check(s):" % len(fails))
    for f in fails: print("  - " + f)
    sys.exit(1)
print("all checks passed: 12b counts a process as stuck in D only when every re-sample finds it there")
