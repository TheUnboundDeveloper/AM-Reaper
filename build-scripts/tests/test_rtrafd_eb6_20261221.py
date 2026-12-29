#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Traffic Analyzer (rtrafd): slow tick while nobody looks, bounded flow table, history-first eviction.

WHY THIS EXISTS. Review 2026-12-20, three items in one daemon (plan T2, EB6, REAPER-RTRAF-EB6):
  - P-11 / D-P3 / H-P8: rtrafd woke ten times a second for ever and passed the connection table every 2 s with no
    page open (0.9 % of a core, the largest Reaper daemon). Now one loop covers a whole second while no page reads
    the live window and no health cycle runs, and the pass waits at least 5 s then. The register line X17: every
    cadence counted in ticks must still land on its tick.
  - D-2: one device holding more connections than the 16,384-slot flow table made every lookup walk the whole
    table (716 million steps a pass at 60,000 flows) and left the overflow uncounted anyway. Now a flow lives within
    64 slots of its home; one that finds no room is counted, said once, and its later first sighting is a baseline.
    Measured with the copied probe (one pass, fresh table): nothing refused up to 12,000 live flows (73 % of the
    table), 49 at 14,000, 443 at 16,000, 43,616 at 60,000 (2.9 million steps). A bound of 128 / 256 refuses 1 / 0 at
    14,000 and costs 2x / 4x the steps at 60,000; past ~85 % load the unbounded table was already degrading.
  - D-3: a device cycling its MAC address took the least recently seen slot of any kind once the table was full,
    wiping every offline device's saved history. Now a slot without history goes first.

WHAT IT DOES. Lifts the flow-table functions and the eviction pickers out of rtrafd.c, compiles them on the host
with a small driver and checks the behaviour; lifts the step expression of the main loop and checks that every
tick-counted cadence is still reached; and pins the wiring statically.
Exit 0 pass, 1 fail, 77 skipped (no gcc, or no router source tree - argv[1] or REAPER_ROUTER_SRC).
"""
import os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
RT = os.path.join(SRC, "rtrafd", "rtrafd.c")
if not SRC or not os.path.isfile(RT):
    skip("no router source tree with rtrafd (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)")
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    skip("no host C compiler")
src = open(RT, encoding="utf-8", errors="surrogateescape").read()
HERE = os.path.dirname(os.path.abspath(__file__))
mk = open(os.path.join(HERE, "..", "verify_markers.txt"), encoding="utf-8").read()

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:300] if detail else ""))

def define(name):
    m = re.search(r"^#define\s+" + name + r"\b.*$", src, re.M)
    if not m:
        fails.append("missing #define " + name); return ""
    return re.sub(r"\s*/\*.*$", "", m.group(0))

def function(sig):
    i = src.find(sig)
    if i < 0:
        fails.append("missing function " + sig); return ""
    j = src.find("\n}\n", i)
    return src[i:j + 3]

def typedef(tail):
    j = src.find(tail)
    if j < 0:
        fails.append("missing typedef " + tail); return ""
    i = src.rfind("typedef struct", 0, j)
    return src[i:j + len(tail)]

def compile_run(code, label):
    with tempfile.TemporaryDirectory() as td:
        c = os.path.join(td, "t.c"); exe = os.path.join(td, "t")
        open(c, "w").write(code)
        r = subprocess.run([CC, "-O1", "-Wall", "-Wextra", "-Werror", "-o", exe, c], capture_output=True, text=True)
        check(label + ": compiles on the host (-Wall -Wextra -Werror)", r.returncode == 0, r.stderr)
        if r.returncode != 0:
            return ""
        return subprocess.run([exe], capture_output=True, text=True, timeout=120).stdout

# ------------------------------------------------------------------ static wiring
check("FLOW_PROBE_MAX is 64", re.search(r"^#define FLOW_PROBE_MAX\t64\b", src, re.M) is not None)
check("no flow-table loop walks the whole table any more", "j < NFLOW;" not in src, src.count("j < NFLOW;"))
pc = function("static void poll_conntrack(void)\n{")
check("the pass looks a flow up through flow_find()", "fl = flow_find(key);" in pc)
check("a flow without room is counted and marked, then skipped",
      re.search(r"if \(!fl\) \{[^}]*ct_refused\+\+;\s*flow_refused_mark\(key\);\s*continue;", pc) is not None)
check("a flow refused before is a baseline on the sighting that finds it a slot",
      "} else if (fl->key != key && flow_refused_was(key)) {\n\t\t\t\tdob = drb = 0;" in pc)
check("the pass ends with the refused note, before the probe's publish",
      re.search(r"flow_refused_note\(\);\s*fclose\(f\);\s*if \(hcount\) \{ hp_count_publish\(\);", pc) is not None)
check("live.json carries the refused count", '\\"ct_refused\\":%d' in src and "qos_on, ct_refused);" in src)
check("build marker for the refused log line", "bin/rtrafd|more connections than the Traffic Analyzer follows|1" in mk)
check("build marker for the bounded probe's live field", 'bin/rtrafd|"ct_refused":%d|1' in mk)
cs = function("static int cli_slot(const char *key, const char *ip)\n{")
check("eviction: IP-keyed slots first for an IP key, then the history-first pick",
      "cand = cli_evict_pick(1);" in cs and "cand = cli_evict_pick(0);" in cs
      and cs.find("cli_evict_pick(1)") < cs.find("cli_evict_pick(0)") < cs.find("memset(r_cli[oldest], 0, sizeof(ring_t));"))
check("CT_IDLE_MS is 5 s", re.search(r"^#define CT_IDLE_MS\t5000\b", src, re.M) is not None)
check("the pass waits CT_IDLE_MS only while nobody reads and no health cycle waits",
      "if (nms >= ct_due_ms && (live_viewer || h_phase != HP_IDLE || nms - ct_last_ms >= CT_IDLE_MS)) {" in src)
check("the nap covers the rest of the second on a slow loop", "nap_ms += (long)(step - 1) * TICK_MS;" in src)
check("the loop advances the tick by its step", "tick += step;" in src and "\t\ttick++;\n" not in src)
check("the 1 Hz viewer look is unchanged",
      re.search(r"if \(tick % TPS == 0\) \{\s*live_viewer = viewer_active\(RTRAF_VIEWER, time\(NULL\)\);", src) is not None)

m = re.search(r"\n\t\tstep = (\([^;]*\) \? TPS : 1);", src)
check("the step expression is found", m is not None)
step_expr = m.group(1) if m else "1"

if fails:
    for f in fails: print("FAIL " + f)
    sys.exit(1)

# ------------------------------------------------------------------ D-2: the bounded table
defs = "\n".join(define(n) for n in ("NFLOW", "FLOW_PROBE_MAX", "FLOW_STALE_SECS"))
flow_t = typedef("} flow_t;")
state = src[src.find("static int ct_refused = 0;"):src.find("static int flow_refused_was(uint64_t key)")]
state += function("static int flow_refused_was(uint64_t key)")
fns = "\n".join(function(s) for s in ("static int flow_stale(uint32_t g)", "static int flow_compact(void)",
                                       "static flow_t *flow_find(uint64_t key)"))
fns = fns.replace("flow_t *e = &flows[(idx + j) & (NFLOW - 1)];", "flow_t *e = &flows[(idx + j) & (NFLOW - 1)]; steps++;")
check("the lookup loop is instrumented once", fns.count("steps++;") == 1)
code = ("#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <stdint.h>\n" + defs + "\n" + flow_t
        + "\nstatic long ct_iv_ms = 2000;\nstatic uint32_t flowgen = 0;\nstatic int flow_strain = 0;\n"
        "static flow_t *flows;\nstatic unsigned long long steps = 0;\n" + state + "\n" + fns + r'''
static uint64_t mix(uint64_t x) { x += 0x9e3779b97f4a7c15ULL; x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
	x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL; return x ^ (x >> 31); }
/* one pass the way poll_conntrack runs it; returns refused, counts sightings that are baselines / own entries */
static int pass(int n, uint64_t seed, int *own, int *base)
{
	int i, refused = 0;
	flowgen++;
	if (flow_strain) {
		if (flow_compact_hold > 0) flow_compact_hold--;
		else { if (flow_compact() == 0) flow_compact_hold = 8; flow_strain = 0; }
	}
	*own = *base = 0;
	for (i = 0; i < n; i++) {
		uint64_t key = mix(seed + (uint64_t)i);
		flow_t *fl;
		if (!key) continue;
		fl = flow_find(key);
		if (!fl) { refused++; flow_refused_mark(key); continue; }
		if (fl->key == key) (*own)++;
		else if (flow_refused_was(key)) (*base)++;
		fl->key = key; fl->gen = flowgen;
	}
	if (!refused && flow_refused_dirty) { memset(flow_refused_bm, 0, sizeof(flow_refused_bm)); flow_refused_dirty = 0; }
	ct_refused = refused;
	return refused;
}
static int placed_within_bound(void)
{
	uint32_t i;
	for (i = 0; i < NFLOW; i++) {
		uint32_t home;
		if (!flows[i].key) continue;
		home = (uint32_t)(flows[i].key & (NFLOW - 1));
		if (((i - home) & (NFLOW - 1)) >= FLOW_PROBE_MAX) return 0;
	}
	return 1;
}
int main(void)
{
	int p, r = 0, own = 0, base = 0, n;
	int sizes[] = { 12000, 60000 };
	for (n = 0; n < 2; n++) {
		flows = calloc(NFLOW, sizeof(flow_t));
		flowgen = 0; flow_strain = 0; flow_compact_hold = 0; flow_refused_dirty = 0;
		memset(flow_refused_bm, 0, sizeof(flow_refused_bm));
		for (p = 1; p <= 6; p++) {
			steps = 0;
			r = pass(sizes[n], 1000, &own, &base);
			printf("flows %d pass %d steps %llu refused %d own %d bound %d\n", sizes[n], p, steps, r, own, placed_within_bound());
		}
		free(flows);
	}
	/* a burst that ends: 30,000 flows for 3 passes, then the first 8,000 of them alone */
	flows = calloc(NFLOW, sizeof(flow_t));
	flowgen = 0; flow_strain = 0; flow_compact_hold = 0; flow_refused_dirty = 0;
	memset(flow_refused_bm, 0, sizeof(flow_refused_bm));
	for (p = 0; p < 3; p++) r = pass(30000, 5000, &own, &base);
	printf("burst refused %d dirty %d\n", r, flow_refused_dirty);
	ct_iv_ms = 2000;
	for (p = 0; p < 10; p++) { r = pass(8000, 5000, &own, &base); if (p < 9) continue; }
	printf("after refused %d own %d dirty %d\n", r, own, flow_refused_dirty);
	/* the baseline sighting: a key refused while its chain is full, given a slot once one frees */
	{
		uint64_t K = 0x1234000000000005ULL;
		uint32_t h = (uint32_t)(K & (NFLOW - 1)), j;
		flow_t *fl;
		free(flows); flows = calloc(NFLOW, sizeof(flow_t));
		flowgen = 10; ct_iv_ms = 2000; flow_refused_dirty = 0;
		memset(flow_refused_bm, 0, sizeof(flow_refused_bm));
		for (j = 0; j < FLOW_PROBE_MAX; j++) { flows[(h + j) & (NFLOW - 1)].key = 0x77000000ULL + j; flows[(h + j) & (NFLOW - 1)].gen = 10; }
		fl = flow_find(K);
		printf("full chain %s\n", fl ? "slot" : "none");
		if (!fl) flow_refused_mark(K);
		flows[(h + 10) & (NFLOW - 1)].key = 0;
		fl = flow_find(K);
		printf("freed chain %s baseline %d\n", fl ? "slot" : "none", fl && fl->key != K && flow_refused_was(K));
		memset(flow_refused_bm, 0, sizeof(flow_refused_bm)); flow_refused_dirty = 0;
		printf("after a clean pass baseline %d\n", flow_refused_was(K));
	}
	return 0;
}
''')
out = compile_run(code, "D-2 flow table")
print(out, end="")
def rows(n):
    return [l for l in out.splitlines() if l.startswith("flows %d " % n)]
r16, r60 = rows(12000), rows(60000)
check("12,000 flows (73 % of the table): nothing refused on any pass", len(r16) == 6 and all(" refused 0 " in l for l in r16), r16)
check("12,000 flows: from the second pass on every flow finds its own entry",
      all(" own 12000 " in l for l in r16[1:]), r16)
st60 = [int(re.search(r"steps (\d+)", l).group(1)) for l in r60]
check("60,000 flows: no pass takes more than 64 steps per flow (was 716 million at this size)",
      len(st60) == 6 and max(st60) <= 64 * 60000, st60)
ref60 = [int(re.search(r"refused (\d+)", l).group(1)) for l in r60]
check("60,000 flows: the overflow is counted (at least 60,000 - 16,384 refused)",
      all(x >= 60000 - 16384 for x in ref60), ref60)
check("every entry sits within 64 slots of its home after every pass", all(l.endswith("bound 1") for l in r16 + r60))
m = re.search(r"after refused (\d+) own (\d+) dirty (\d+)", out)
check("after the burst ends nothing is refused, the flows find their own entries and the marks are cleared",
      m is not None and m.group(1) == "0" and m.group(2) == "8000" and m.group(3) == "0", m and m.group(0))
check("a flow whose 64 slots all hold live flows is refused", "full chain none\n" in out)
check("...and taken as a baseline when a slot frees (no whole-counter spike)", "freed chain slot baseline 1\n" in out)
check("...a normal new flow again once a pass refused nothing", "after a clean pass baseline 0\n" in out)

# ------------------------------------------------------------------ D-3: eviction
defs3 = "\n".join(define(n) for n in ("N5", "NH", "ND", "NM", "NCLI"))
cnt = src[src.find("typedef struct { uint64_t rx, tx; } cnt_t;"):]
cnt = cnt[:cnt.find("\n")]
ring_t = typedef("} ring_t;")
cli_t = typedef("} cli_t;")
fns3 = function("static int cli_has_history(int s)") + "\n" + function("static int cli_evict_pick(int ipkeyed_only)")
code3 = ("#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <stdint.h>\n#include <time.h>\n"
         + defs3 + "\n" + cnt + "\n" + ring_t + "\n" + cli_t + "\n"
         "static ring_t *r_cli[NCLI];\nstatic cli_t cli[NCLI];\nstatic int idcur = 100, imcur = 3;\n" + fns3 + r'''
int main(void)
{
	int i, k, hist_ok = 1, got;
	time_t now = 1000;
	for (i = 0; i < NCLI; i++) {
		r_cli[i] = calloc(1, sizeof(ring_t));
		cli[i].used = 1;
		snprintf(cli[i].key, sizeof(cli[i].key), "02:00:00:00:%02x:%02x", i >> 8, i & 255);
		r_cli[i]->bd[idcur].rx = 5;			/* everyone has today */
		if (i < 100) { r_cli[i]->bd[idcur - 3].rx = 777; cli[i].last = 100 + i; }	/* history, seen long ago */
		else cli[i].last = 500 + i;			/* no history, seen recently */
	}
	got = cli_evict_pick(0);
	printf("first pick %d\n", got);
	/* a device cycling 192 made-up MACs */
	for (k = 0; k < NCLI; k++) {
		int s = cli_evict_pick(0);
		memset(r_cli[s], 0, sizeof(ring_t));
		snprintf(cli[s].key, sizeof(cli[s].key), "0a:00:00:00:%02x:%02x", k >> 8, k & 255);
		r_cli[s]->bd[idcur].tx = 1;
		cli[s].last = ++now;
	}
	for (i = 0; i < 100; i++) if (r_cli[i]->bd[idcur - 3].rx != 777) hist_ok = 0;
	printf("history kept %d\n", hist_ok);
	/* a month-only history counts as well */
	for (i = 0; i < NCLI; i++) memset(r_cli[i], 0, sizeof(ring_t));
	for (i = 0; i < NCLI; i++) { cli[i].last = 2000 + i; if (i != 7) r_cli[i]->bm[imcur - 1].tx = 1; }
	printf("month pick %d\n", cli_evict_pick(0));
	/* every slot has history: the least recently seen goes */
	r_cli[7]->bd[0].rx = 1;
	printf("all-history pick %d\n", cli_evict_pick(0));
	/* the IP-keyed pick stays inside IP keys */
	strcpy(cli[50].key, "192.168.50.77"); strcpy(cli[60].key, "192.168.50.78");
	printf("ip pick %d\n", cli_evict_pick(1));
	r_cli[60]->bm[imcur - 1].tx = 0;
	printf("ip pick nohist %d\n", cli_evict_pick(1));
	return 0;
}
''')
out3 = compile_run(code3, "D-3 eviction")
print(out3, end="")
check("a full table gives up the least recently seen slot WITHOUT history first (not the older ones with history)",
      "first pick 100\n" in out3, out3)
check("192 cycled MACs leave every device's saved history in place", "history kept 1" in out3)
check("a month slot counts as history", "month pick 7\n" in out3)
check("when every slot has history, the least recently seen goes (as before)", "all-history pick 0\n" in out3)
check("an IP key only ever recycles an IP-keyed slot", "ip pick 50\n" in out3)
check("...and there too a slot without history first", "ip pick nohist 60\n" in out3)

# ------------------------------------------------------------------ P-11: every tick cadence still lands
cad = {n: define(n) for n in ("TPS", "CLASS_EVERY", "PROBE_EVERY")}
code4 = ("#include <stdio.h>\n#define TICK_MS 100\n" + "\n".join(cad.values()) + r'''
enum { HP_IDLE = 0, HP_SCAN, HP_SEND, HP_WAIT };
int main(void)
{
	unsigned long tick = 0, step = 1, loops = 0, hticks = 60UL * TPS;
	unsigned long want_cls = 0, got_cls = 0, want_prb = 0, got_prb = 0, want_1hz = 0, got_1hz = 0, want_h = 0, got_h = 0;
	unsigned long t;
	int live_viewer = 1, h_phase = HP_IDLE, h_left = 0, ms = 0;
	/* 2 h of simulated time: a viewer for the first 5 min and again from 60 to 61 min; a health cycle
	 * (scan + send + wait, 40 base ticks) at every 60 s boundary */
	while (tick < 2UL * 3600 * TPS) {
		loops++;
		if (tick % CLASS_EVERY == 0) got_cls++;
		if (tick % PROBE_EVERY == 0) got_prb++;
		if (h_phase == HP_IDLE && tick % hticks == 0) { got_h++; h_phase = HP_SEND; h_left = 40; }
		else if (h_phase != HP_IDLE && --h_left <= 0) h_phase = HP_IDLE;
		if (tick % TPS == 0) {
			got_1hz++;
			ms = (int)(tick / TPS);
			live_viewer = ms < 300 || (ms >= 3600 && ms < 3660);
		}
		step = ''' + step_expr + r''';
		tick += step;
	}
	for (t = 0; t < 2UL * 3600 * TPS; t++) {
		if (t % CLASS_EVERY == 0) want_cls++;
		if (t % PROBE_EVERY == 0) want_prb++;
		if (t % TPS == 0) want_1hz++;
		if (t % hticks == 0) want_h++;
	}
	printf("loops %lu cls %lu/%lu prb %lu/%lu 1hz %lu/%lu health %lu/%lu\n", loops, got_cls, want_cls,
	       got_prb, want_prb, got_1hz, want_1hz, got_h, want_h);
	return 0;
}
''')
out4 = compile_run(code4, "P-11 tick step")
print(out4, end="")
m = re.search(r"loops (\d+) cls (\d+)/(\d+) prb (\d+)/(\d+) 1hz (\d+)/(\d+) health (\d+)/(\d+)", out4)
check("every class, probe, 1 Hz and health tick of two hours is still reached",
      m is not None and m.group(2) == m.group(3) and m.group(4) == m.group(5) and m.group(6) == m.group(7)
      and m.group(8) == m.group(9), m and m.group(0))
loops = int(m.group(1)) if m else 0
check("wake-ups fall from 72,000 to about a fifth (viewer 6 min, health 4 s a minute, idle 1 a second)",
      0 < loops < 72000 / 4, loops)

if fails:
    print("\n%d FAILED:" % len(fails))
    for f in fails: print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
