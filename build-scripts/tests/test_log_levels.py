#!/usr/bin/env python3
"""Reaper's log lines at the level of what they say (REAPER-LOGLEVEL, owner-approved list 2026-12-15).

WHY. logmessage() gave every line the one level of the "Level of the router's own messages" setting, so an error, a
warning and a routine count arrived alike, and "Log only messages more urgent than" could not keep the errors while
dropping the chatter. Each Reaper line now carries its own level; build-scripts/reaper_loglevels.tsv names it.

WHAT IT DOES. Holds every Reaper log call in the router source to the table (a new line without a row fails, as does a
level that differs); runs reaper_log() from shared/reaper_log.h on the host against a stand-in syslog (tag, level,
message, the 512-byte cut); checks rc.h brings it in, the scripts' log functions carry the right level, a line another
program counts is not written at info (a "Log only" setting of 6 would hide it from that reader), and the shipped
presets of the System Log page know the level of the lines they look for.
"""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "rc.h")):
    print("SKIP: no router source tree (argv[1] / REAPER_ROUTER_SRC)"); sys.exit(77)
HERE = os.path.dirname(os.path.abspath(__file__))
BS = os.path.dirname(HERE)
TABLE = os.path.join(BS, "reaper_loglevels.tsv")
sys.path.insert(0, BS)
import reaper_loglevels as rl
rd = lambda p: open(os.path.join(SRC, p), encoding="utf-8", errors="surrogateescape").read()
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:600] if detail else ""))

# ---- the table and the source
bad, n = rl.check(SRC, TABLE)
check("every Reaper log call is in the table, at the table's level (%d lines)" % n, not bad and n > 500, "\n".join(bad[:12]))
files, bad = rl.apply(SRC, TABLE, dry=True)
check("--apply would change nothing", not files and not bad, (files, bad[:5]))
want = rl.read_table(TABLE)
lv = {}
for (f, tag, text), (level, why) in want.items():
    lv[level] = lv.get(level, 0) + 1
check("the table holds the four levels, each with a reason", set(lv) == set(rl.LEVELS) and all(w for _, w in want.values()), lv)

# ---- the helper
hdr = rd("shared/reaper_log.h")
check("rc.h brings in reaper_log.h", "#include <reaper_log.h>" in rd("rc/rc.h"))
check("the helper is static inline (nothing new exported from libshared) and checks its format",
      "static inline void reaper_log(int level, const char *tag, const char *fmt, ...) __attribute__((format(printf, 3, 4)));" in hdr)
CC = shutil.which("gcc") or shutil.which("cc")
if CC:
    work = tempfile.mkdtemp(prefix="rlog_")
    try:
        c = os.path.join(work, "t.c")
        body = hdr.replace("#include <syslog.h>", "#include <syslog.h>\n#define openlog fake_openlog\n#define syslog fake_syslog\n#define closelog fake_closelog\n"
                           "static void fake_openlog(const char *, int, int); static void fake_syslog(int, const char *, ...); static void fake_closelog(void);")
        open(c, "w", encoding="utf-8").write(r'''#include <string.h>
#include <stdlib.h>
static char got_tag[64], got_msg[1024]; static int got_lv = -1, tz, opened;
void refresh_tz_env(void) { tz++; }
''' + body + r'''
static void fake_openlog(const char *t, int o, int f) { strcpy(got_tag, t); opened = (o == 0 && f == 0); }
static void fake_syslog(int l, const char *fmt, ...) { va_list a; va_start(a, fmt); got_lv = l; vsnprintf(got_msg, sizeof(got_msg), fmt, a); va_end(a); }
static void fake_closelog(void) { opened = 0; }
int main(void) {
	char big[700]; int bad = 0;
	reaper_log(LOG_ERR, "httpd login lock", "%d failed logins from %s", 5, "10.0.0.2");
	if (strcmp(got_tag, "httpd_login_lock") || got_lv != LOG_ERR || strcmp(got_msg, "5 failed logins from 10.0.0.2") || tz != 1 || opened) { bad++; printf("1: [%s] %d [%s]\n", got_tag, got_lv, got_msg); }
	reaper_log(LOG_WARNING, "a_tag_that_is_far_longer_than_thirty_two_bytes", "%s", "100%");
	if (strlen(got_tag) != 32 || got_lv != LOG_WARNING || strcmp(got_msg, "100%")) { bad++; printf("2: [%s] %d [%s]\n", got_tag, got_lv, got_msg); }
	memset(big, 'x', sizeof(big) - 1); big[sizeof(big) - 1] = 0;
	reaper_log(LOG_INFO | LOG_DAEMON, "t", "%s", big);
	if (strlen(got_msg) != 511 || got_lv != LOG_INFO) { bad++; printf("3: %zu %d\n", strlen(got_msg), got_lv); }
	return bad;
}
''')
        exe = os.path.join(work, "t")
        r = subprocess.run([CC, "-Wall", "-Wextra", "-Werror", "-Wno-unused-parameter", "-o", exe, c], capture_output=True, text=True)
        check("reaper_log.h compiles on its own with -Wall -Wextra -Werror", r.returncode == 0, r.stderr)
        if r.returncode == 0:
            r = subprocess.run([exe], capture_output=True, text=True)
            check("reaper_log(): the tag as logmessage writes it, the level, the message, the 512-byte cut", r.returncode == 0, r.stdout)
    finally:
        shutil.rmtree(work, ignore_errors=True)
else:
    print("note: no host compiler - reaper_log() was not run")

# ---- the scripts' log functions
for f, tag in (("wallguard/wallguard.sh", "wallguard"), ("wallguard/rnotify.sh", "rnotify"), ("rednsd/encdns.sh", "encdns")):
    s = rd(f)
    check("%s: loge / logw / logi write err / warning / info" % f, all(
        '%s() { logger -p user.%s -t %s "$*" 2>/dev/null; }' % (fn, p, tag) in s for fn, p in (("loge", "err"), ("logw", "warning"), ("logi", "info"))))
fw = rd("rc/reaper_fw.c")
check("reaper_fw.c: the lists script has loge / logw / logi, and the two record macros their levels",
      all('"%s() { logger -p user.%s -t reaper_fw \\"lists: $*\\"; }\\n"' % (fn, p) in fw for fn, p in (("loge", "err"), ("logw", "warning"), ("logi", "info")))
      and 'reaper_log(LOG_ERR, "reaper_fw", __VA_ARGS__)' in fw and 'reaper_log(LOG_WARNING, "reaper_fw", __VA_ARGS__)' in fw)

# ---- a line another program counts is never written at info
readers = rd("others/reaper_diag") + rd("rc/rwatch.c") + rd("wallguard/rnotify.sh")
pats = set()
for m in re.finditer(r"""grep\s+(?:-[a-zA-Z]+\s+)*(?:-e\s+)?(['"])(.+?)\1""", readers):
    for p in re.split(r"\\\||\|", m.group(2)):
        p = re.sub(r"\\(.)", r"\1", p).strip("^$")
        if (len(p) >= 14 or (":" in p and len(p) >= 6)) and not re.search(r"[\[\]*+?(){}]", p):   # a tag, or a phrase: not one word
            pats.add(p.lower())
hit = sorted("%s [%s] %s <- '%s'" % (f, tag, text[:60], p) for (f, tag, text), (level, _) in want.items() if level == "info"
             for p in pats if p in ("%s: %s" % (tag, text)).lower())
check("no info line is one the diagnostics, the watchdog or the alert sender count", not hit, hit[:8])

# ---- the System Log page's shipped presets
page = rd("www/Reaper_Log.asp")
check("shipped presets: the watchdog and Security Review checks know their lines are warnings or worse (lv 4)",
      "{id: 'rwatch', name: `<#RLOG_158#>`, type: 'w', log: 's', win: '1440', lv: 4," in page and
      "{id: 'review', name: `<#RLOG_159#>`, type: 'w', log: 's', win: '1440', lv: 4," in page)
for text, lvl in (("keeps stopping: it was started 3 times", "error"), ("was not running with its feature on - started again", "warning"),
                  ("change(s) since the accepted baseline", "warning")):
    got = sorted({v[0] for k, v in want.items() if text in k[2]})
    check("table: '%s' is %s" % (text, lvl), got == [lvl], got)

# ---- the hints say what changed, in every pack
packs = sorted(f for f in os.listdir(os.path.join(SRC, "www")) if re.fullmatch(r"[A-Z]{2}\.dict", f))
short = [p for p in packs if not re.search(r"(?m)^RLOG_07=.*Reaper", rd("www/" + p))]
check("RLOG_07 names Reaper's own levels in all %d packs" % len(packs), len(packs) == 25 and not short, short)
en = rd("www/EN.dict")
check("RLOG_09 says a remote log server still gets every line",
      re.search(r"(?m)^RLOG_09=.*A remote log server still receives every line\.$", en))

print("\n%s" % ("FAILED:\n  " + "\n  ".join(fails) if fails else "ALL PASS"))
sys.exit(1 if fails else 0)
