#!/usr/bin/env python3
"""REAPER-FW-AUDIT (2026-12-08, field suggestion 2026-12-06): the firewall rules engine writes reaper-audit lines.

Wallguard, Dreadwatch, the Warden allow list, the Security Review and the log exclusions each write a `reaper-audit:`
line when they change; a rules-engine Apply / Keep wrote none, and Rule Status adopts the new set as its reference, so
the System Log was the only record and it said nothing about what changed. Now httpd/web.c do_reaper_fw_cgi():
  - apply / confirm (Keep): `reaper-audit: firewall apply|keep <lists>` naming the lists the staged draft changes
    against the confirmed set (rules, objects, groups, services, zones, zone-policies, egress-defaults, forwards;
    "no-list-changed" when none), computed BEFORE notify_rc - rc drops the draft on Keep;
  - rollback: `firewall revert`; the master switch: `firewall engine on|off` (only on a change); the revert timer:
    `firewall confirm-timer <s>` (only on a change).
This test checks the call sites in the source and runs fw_audit_changed() itself, lifted from web.c and compiled on
the host over a fixture draft / snapshot tree.

Exit 0 pass, 1 fail, 77 skipped (no router source tree - argv[1] or REAPER_ROUTER_SRC; the run part needs gcc).
"""
import os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "httpd", "web.c")):
    skip("no router source tree (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)")
W = open(os.path.join(SRC, "httpd", "web.c"), encoding="utf-8", errors="replace").read()

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:300] if detail else ""))

i_cgi = W.find("\nstatic void\ndo_reaper_fw_cgi(char *url, FILE *stream)\n")
cgi = W[i_cgi:W.find("\n}\n", i_cgi)] if i_cgi >= 0 else ""
check("do_reaper_fw_cgi found", bool(cgi))

def before(text, a, b):
    ia, ib = text.find(a), text.find(b)
    return ia >= 0 and ib >= 0 and ia < ib

check("apply: the audit line (changed lists) is written before rc is told to apply",
      before(cgi, "fw_audit_changed(fa, sizeof(fa));", 'notify_rc("start_reaper_fw_apply");')
      and before(cgi, 'reaper_audit("firewall", "apply", fa);', 'notify_rc("start_reaper_fw_apply");'))
ik = cgi.find('if (strcmp(action, "confirm") == 0) {')
keep = cgi[ik:cgi.find("return;", ik)] if ik >= 0 else ""
check("keep: the audit line is computed before notify_rc (rc drops the draft on Keep)",
      before(keep, "fw_audit_changed(fa, sizeof(fa));", 'notify_rc("start_reaper_fw_confirm");')
      and before(keep, 'reaper_audit("firewall", "keep", fa);', 'notify_rc("start_reaper_fw_confirm");'))
check("revert: audited", before(cgi, 'reaper_audit("firewall", "revert", "");', 'notify_rc("start_reaper_fw_rollback");'))
check("engine switch: audited only on an actual change, after the commit",
      re.search(r'if \(changed\) \{\n\t+httpd_nvram_commit\(\);\n\t+reaper_audit\("firewall", "engine", en\[0\] == \'1\' \? "on" : "off"\);', cgi) is not None)
check("revert timer: audited only on a change",
      re.search(r'nvram_set\("reaper_fw_confirm", b\);\n\t+httpd_nvram_commit\(\);\n\t+reaper_audit\("firewall", "confirm-timer", b\);', cgi) is not None)
check("read-only actions (export, dryrun, preview) write no audit line",
      all('reaper_audit(' not in cgi[cgi.find('if (strcmp(action, "%s") == 0)' % a):cgi.find("return;", cgi.find('if (strcmp(action, "%s") == 0)' % a))]
          for a in ("export", "dryrun", "preview")))

m = re.search(r"\nstatic void fw_audit_changed\(char \*out, size_t len\)\n\{.*?\n\}\n", W, re.S)
check("fw_audit_changed() found", m is not None)
if m:
    fn = m.group(0)
    check("helper: draft and snapshot paths come from the shared macros; the confirmed side falls back to nvram",
          "REAPER_FW_DRAFT_DIR" in fn and "REAPER_FW_LASTGOOD_DIR \"/.committed\"" in fn and 'snprintf(nv, sizeof(nv), "reaper_fw_%s", k[i][0]);' in fn)
    check("helper: rjf_get's buffer is copied before the second read", "strdup(d ? d : \"\")" in fn and "free(d);" in fn)

CC = shutil.which("gcc") or shutil.which("cc")
if m and CC:
    work = tempfile.mkdtemp(prefix="fwaud_")
    try:
        draft = os.path.join(work, "draft"); lg = os.path.join(work, "lastgood")
        os.makedirs(draft); os.makedirs(lg)
        harness = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#define REAPER_FW_DRAFT_DIR "%s"
#define REAPER_FW_LASTGOOD_DIR "%s"
static char *buf;
static int f_exists(const char *p) { return access(p, F_OK) == 0; }
static char *rjf_get(const char *p, int *ex) {
	FILE *f = fopen(p, "r"); char *nb; long n;
	*ex = f != NULL;
	if (!f) { free(buf); buf = strdup(""); return buf; }
	fseek(f, 0, SEEK_END); n = ftell(f); rewind(f);
	nb = calloc(1, n + 1); if (fread(nb, 1, n, f) != (size_t)n) *ex = -1; fclose(f);
	while (n && (nb[n - 1] == '\n' || nb[n - 1] == '\r')) nb[--n] = 0;
	free(buf); buf = nb; return buf;
}
static char *nvram_safe_get(const char *k) { const char *v = getenv(k); return (char *)(v ? v : ""); }
#define strlcpy t_strlcpy	/* newer glibc declares its own */
static size_t strlcpy(char *d, const char *s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l < n - 1 ? l : n - 1; memcpy(d, s, c); d[c] = 0; } return l; }
%s
int main(int argc, char **argv) { char o[160]; size_t n = argc > 1 ? (size_t)atoi(argv[1]) : sizeof(o); fw_audit_changed(o, n); puts(o); return 0; }
''' % (draft, lg, m.group(0))
        cp = os.path.join(work, "h.c"); bp = os.path.join(work, "h")
        open(cp, "w").write(harness)
        r = subprocess.run([CC, "-Wall", "-Wno-unused-function", "-o", bp, cp], capture_output=True, text=True)
        check("helper compiles on the host", r.returncode == 0, r.stderr[-400:])
        def run(env=None, arg=None):
            e = dict(os.environ); e.update(env or {})
            p = subprocess.run([bp] + ([str(arg)] if arg else []), capture_output=True, text=True, env=e)
            return p.stdout.strip()
        def put(d, k, v):
            open(os.path.join(d, k), "w").write(v)
        def clear(d):
            for f in os.listdir(d): os.unlink(os.path.join(d, f))
        if r.returncode == 0:
            open(os.path.join(lg, ".committed"), "w").write("")
            put(lg, "rules", "<r1>in>a>b\n"); put(lg, "obj", "<lan>cidr>192.168.50.0/24>")
            check("no draft at all: no-list-changed", run() == "no-list-changed", run())
            put(draft, "rules", "<r1>in>a>b\n"); put(draft, "obj", "<lan>cidr>192.168.50.0/24>")
            check("a draft equal to the snapshot (trailing newline aside): no-list-changed", run() == "no-list-changed", run())
            put(draft, "rules", "<r1>in>a>b<r2>in>c>d"); put(draft, "nat", "<web>tcp>443>")
            check("rules edited + a forward added (no snapshot file = empty): rules,forwards in fixed order",
                  run() == "rules,forwards", run())
            put(draft, "zpol", "<lan>wan>drop"); put(draft, "edef", "<aa:bb:cc:dd:ee:ff>drop")
            check("four lists", run() == "rules,zone-policies,egress-defaults,forwards", run())
            check("a short buffer is cut (11 characters + the terminator in 12 bytes), never overrun",
                  run(arg=12) == "rules,zone-", run(arg=12))
            clear(draft); os.unlink(os.path.join(lg, ".committed"))
            put(draft, "svc", "<dns>both>53>")
            check("an unmigrated box: the confirmed side is the nvram value", run({"reaper_fw_svc": "<dns>both>53>"}) == "no-list-changed"
                  and run({"reaper_fw_svc": ""}) == "services", (run({"reaper_fw_svc": "<dns>both>53>"}), run({"reaper_fw_svc": ""})))
    finally:
        shutil.rmtree(work, ignore_errors=True)
elif m:
    print("note: no host C compiler - the run part is skipped")

if fails:
    print("FAILED %d check(s):" % len(fails))
    for f in fails: print("  - " + f)
    sys.exit(1)
print("all checks passed: rules-engine Apply / Keep / revert / switch / timer each write a reaper-audit line")
