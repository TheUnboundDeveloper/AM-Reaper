#!/usr/bin/env python3
"""System Log presets (REAPER-LOGPRESETS, 2026-12-15).

WHY. The owner asked for saved checks on the System Log page: "did this happen" and "did this run", each with a result.
The router stores them (/jffs/reaper/logpresets) and checks only their shape; the matching runs in the browser.

WHAT IT DOES. Runs the validator and the editor of the file (rlogp_*) under the host gcc; checks the CGI actions sit behind
the token and that the settings file carries the presets; runs the page's matcher under node: results, time windows, a
start without a clock, a log that does not reach back far enough, a level that is not logged, held-back repeats, patterns that could
run for ever; looks every entry of a shipped preset up in the source that writes the line; checks all language packs.
"""
import json, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "httpd", "web.c")):
    print("SKIP: no router source tree (argv[1] / REAPER_ROUTER_SRC)"); sys.exit(77)
rd = lambda p: open(os.path.join(SRC, p), encoding="utf-8", errors="surrogateescape").read()
web, page = rd("httpd/web.c"), rd("www/Reaper_Log.asp")
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:400] if detail else ""))

# ---- httpd: where it hangs
m = re.search(r'\ndo_reaper_logf_cgi\(char \*url, FILE \*stream\)\n\{(.*?)\n\}\n', web, re.S)
body = m.group(1) if m else ""
check("the three saving actions and pget come after the token check",
      0 <= body.find("reaper_gate_deny") < body.find('"pget"') < body.find('"pset"') and '"pdel"' in body and '"phide"' in body)
check("the list is read without following a link, bounded", "rview_slurp(RLOGP_FILE, RLOGP_BYTES)" in body)
m = re.search(r'\nstatic void rlogp_save\(.*?\n\}\n', web, re.S)
save = m.group(0) if m else ""
check("a file that is there but cannot be read is never written over", "if (!old && f_exists(RLOGP_FILE))" in save)
check("the whole new file is checked before it is stored, and the change is in the audit log",
      0 < save.find("rlogp_ok(now)") < save.find("rlogp_store(now)") < save.find('reaper_audit("log", "presets"'))
check("the settings file carries the presets: row, export, import through the same check",
      '{ "log",    "rlog_presets",    RLOGP_BYTES }' in web and 'if (!strcmp(nv, "rlog_presets")) {' in web and
      "return (rlogp_ok(v) != 0 || rlogp_store(v) != 0) ? -1 : 0;" in web)

# ---- httpd: the validator and the editor, run on the host
a, b = web.find("#define RLOGP_FILE"), web.find("\n/* store the list (an empty one removes the file)")
CC = shutil.which("gcc") or shutil.which("cc")
check("the rlogp block is found", 0 < a < b)
if 0 < a < b and CC:
    work = tempfile.mkdtemp(prefix="rlogp_")
    try:
        c = os.path.join(work, "t.c")
        open(c, "w", encoding="utf-8", errors="surrogateescape").write("#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n" + web[a:b] + r'''
static int bad;
static void is(const char *what, int got, int want) { if (got != want) { bad++; printf("  %s: %d, want %d\n", what, got, want); } }
#define REC(s) rlogp_rec_ok(s, strlen(s))
#define P(id) "v1\t" id "\tName\tw\ts\t1440\t3\t-\t+link down\t&wan\t-test"
static char *many(int n, int ent, int len)
{
	char *b = malloc(400000), e[200]; int i, k; *b = 0;
	memset(e, 'x', len); e[len] = 0;
	for (i = 0; i < n; i++) { sprintf(b + strlen(b), "v1\tu%d\tn\tf\ts\tall\t1\t-", i); for (k = 0; k < ent; k++) { strcat(b, "\t+"); strcat(b, e); } strcat(b, "\n"); }
	return b;
}
int main(void)
{
	char *x, *y, big[300];
	is("a preset", REC(P("u1")), 1);
	is("UTF-8 name", REC("v1\tu1\tStörung\tf\ts\tall\t1\t-\t+a"), 1);
	is("broken UTF-8", REC("v1\tu1\tSt\xc3\tf\ts\tall\t1\t-\t+a"), 0);
	is("overlong UTF-8", REC("v1\tu1\t\xc0\xaf\tf\ts\tall\t1\t-\t+a"), 0);
	is("surrogate", REC("v1\tu1\t\xed\xa0\x80\tf\ts\tall\t1\t-\t+a"), 0);
	is("control character", REC("v1\tu1\ta\x01\tf\ts\tall\t1\t-\t+a"), 0);
	is("a carriage return", REC("v1\tu1\ta\tf\ts\tall\t1\t-\t+a\r"), 0);
	is("no name", REC("v1\tu1\t\tf\ts\tall\t1\t-\t+a"), 0);
	is("id in capitals", REC("v1\tU1\ta\tf\ts\tall\t1\t-\t+a"), 0);
	is("id with a path", REC("v1\t../x\ta\tf\ts\tall\t1\t-\t+a"), 0);
	is("no entry", REC("v1\tu1\ta\tf\ts\tall\t1\t-"), 0);
	is("only a none-entry", REC("v1\tu1\ta\tf\ts\tall\t1\t-\t-a"), 0);
	is("an empty entry", REC("v1\tu1\ta\tf\ts\tall\t1\t-\t+"), 0);
	is("unknown entry kind", REC("v1\tu1\ta\tf\ts\tall\t1\t-\t*a"), 0);
	is("unknown type", REC("v1\tu1\ta\tz\ts\tall\t1\t-\t+a"), 0);
	is("did it run, whole log", REC("v1\tu1\ta\tr\ts\tall\t1\t-\t+a"), 0);
	is("did it run, since the start", REC("v1\tu1\ta\tr\ts\tboot\t1\t-\t+a"), 1);
	is("10080 minutes", REC("v1\tu1\ta\tr\ts\t10080\t1\t-\t+a"), 1);
	is("10081 minutes", REC("v1\tu1\ta\tr\ts\t10081\t1\t-\t+a"), 0);
	is("0 minutes", REC("v1\tu1\ta\tr\ts\t0\t1\t-\t+a"), 0);
	is("threshold 0", REC("v1\tu1\ta\tw\ts\tall\t0\t-\t+a"), 0);
	is("version 2", REC("v2\tu1\ta\tw\ts\tall\t1\t-\t+a"), 0);
	is("hide", REC("hide\twan\tusb"), 2);
	is("hide nothing", REC("hide"), 0);
	is("hide with a blank", REC("hide\twan usb"), 0);
	memset(big, 'x', 299); big[299] = 0;
	{ char l[700]; sprintf(l, "v1\tu1\ta\tf\ts\tall\t1\t-\t+%.128s", big); is("128 bytes", REC(l), 1);
	  sprintf(l, "v1\tu1\ta\tf\ts\tall\t1\t-\t+%.129s", big); is("129 bytes", REC(l), 0);
	  sprintf(l, "v1\tu1\t%.65s\tf\ts\tall\t1\t-\t+a", big); is("name of 65", REC(l), 0); }
	is("16 entries", rlogp_ok(many(1, 16, 5)), 0);
	is("17 entries", rlogp_ok(many(1, 17, 5)), -1);
	is("the largest file there can be", rlogp_ok(many(24, 16, 128)), 0);
	is("25 presets", rlogp_ok(many(25, 1, 5)), -1);
	is("an id twice", rlogp_ok(P("u1") "\n" P("u1") "\n"), -1);
	is("ids that begin alike", rlogp_ok(P("u1") "\n" P("u11") "\n"), 0);
	is("two hide lines", rlogp_ok("hide\twan\nhide\tusb\n"), -1);
	is("empty", rlogp_ok(""), 0);
	is("no newline at the end", rlogp_ok(P("u1")), 0);
	/* the editor */
	x = rlogp_with(P("u1") "\n" P("u11") "\nhide\twan\n", "u1", "v1\tu1\tNew\tf\ts\tall\t1\t-\t+a");
	is("replaced in its place", strcmp(x, "v1\tu1\tNew\tf\ts\tall\t1\t-\t+a\n" P("u11") "\nhide\twan\n"), 0);
	y = rlogp_with(x, "u1", ""); is("taken out, u11 stays", strcmp(y, P("u11") "\nhide\twan\n"), 0);
	x = rlogp_with(y, NULL, "hide\tusb"); is("hide line replaced", strcmp(x, P("u11") "\nhide\tusb\n"), 0);
	y = rlogp_with(x, NULL, ""); is("hide line gone", strcmp(y, P("u11") "\n"), 0);
	x = rlogp_with(P("u2"), "u3", P("u3")); is("appended after a line without newline", strcmp(x, P("u2") "\n" P("u3") "\n"), 0);
	x = rlogp_with("rubbish\n\n" P("u2") "\n", "u3", P("u3")); is("an unreadable line is left out", strcmp(x, P("u2") "\n" P("u3") "\n"), 0);
	x = rlogp_with(P("u2") "\n", "u2", ""); is("the last one gone = empty", strcmp(x, ""), 0);
	x = rlogp_with("", "u2", ""); is("nothing from nothing", strcmp(x, ""), 0);
	return bad != 0;
}
''')
        exe = os.path.join(work, "t")
        r = subprocess.run([CC, "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", "-g", "-o", exe, c], capture_output=True, text=True)
        check("the rlogp block compiles with -Wall -Wextra -Werror", r.returncode == 0, r.stderr)
        if r.returncode == 0:
            r = subprocess.run([exe], capture_output=True, text=True)
            check("validator and editor cases", r.returncode == 0, r.stdout)
    finally:
        shutil.rmtree(work, ignore_errors=True)
else:
    print("note: no host compiler - the validator was not run")

# ---- the page: the matcher under node
core = re.search(r'/\* REAPER-LOGPRESETS-CORE-BEGIN.*?REAPER-LOGPRESETS-CORE-END \*/', page, re.S)
star = re.search(r'/\* REAPER-LOGPRESETS-STARTERS-BEGIN \*/(.*?)/\* REAPER-LOGPRESETS-STARTERS-END \*/', page, re.S)
check("the matcher and the shipped presets are found in the page", core and star)
NODE = shutil.which("node")
starters = []
if core and star and NODE:
    js = core.group(0) + "\n" + star.group(1) + r'''
var bad = [], H = 3600000, D = 24 * H, now = Date.UTC(2026, 11, 15, 12, 0, 0);
function is(w, got, want){ if (JSON.stringify(got) !== JSON.stringify(want)) bad.push(w + ': ' + JSON.stringify(got) + ', want ' + JSON.stringify(want)); }
function P(o){ var p = {id: 'u1', name: 'n', type: 'f', log: 's', win: 'all', thr: 1, pat: false, any: [], all: [], not: []}, k; for (k in o) p[k] = o[k]; return p; }
var tick = 0;
function go(p, text, o){ o = o || {}; var kind = {s: 'sys', l: 'login', f: 'fw'}[p.log], n = 'now' in o ? o.now : now, b = 'boot' in o ? o.boot : now - 10 * D;
  return LPC.run(p, LPC.prep(text, kind, n, b), {now: n, boot: b, level: o.level || 7, clock: o.clock || function(){ return 0; }}); }
function st(p, text, o){ return go(p, text, o).st; }
var L = 'Dec 13 10:00:00 a: start\nDec 14 13:00:00 wan: link down\nDec 15 11:59:00 b: end';
is('a filter counts', [st(P({any: ['LINK']}), L), go(P({any: ['LINK']}), L).n], ['lines', 1]);
is('a filter with nothing', [st(P({any: ['zzz']}), L), go(P({any: ['zzz']}), L).n], ['lines', 0]);
is('any + all + none', go(P({any: ['link', 'end'], all: ['wan']}), L).hits, [1]);
is('none takes it out', go(P({any: ['link', 'end'], not: ['WAN']}), L).hits, [2]);
is('watch, 24 h', st(P({type: 'w', win: '1440', any: ['link down']}), L), 'found');
is('watch, 1 h: clear', st(P({type: 'w', win: '60', any: ['link down']}), L), 'clear');
is('watch, 7 days, the log is shorter', st(P({type: 'w', win: '10080', any: ['zzz']}), L), 'notcovered');
is('watch, 7 days, found all the same', st(P({type: 'w', win: '10080', any: ['link down']}), L), 'found');
is('a threshold', [st(P({type: 'w', thr: 2, any: ['link down']}), L), st(P({type: 'w', thr: 2, any: [' ']}), L)], ['clear', 'found']);
is('did it run', [st(P({type: 'r', win: '1440', any: ['link']}), L), st(P({type: 'r', win: '60', any: ['link']}), L)], ['ran', 'notseen']);
is('did it run: never "not seen" on a short log', st(P({type: 'r', win: '10080', any: ['zzz']}), L), 'notcovered');
is('an empty log', [st(P({type: 'w', win: '60', any: ['a']}), ''), st(P({type: 'w', any: ['a']}), '')], ['notcovered', 'clear']);
is('the level is not kept', [st(P({type: 'w', any: ['zzz'], lv: 5}), L, {level: 5}), st(P({type: 'w', any: ['zzz'], lv: 5}), L, {level: 6}), st(P({type: 'w', any: ['link'], lv: 5}), L, {level: 5})], ['notkept', 'clear', 'found']);
is('no router clock: a timed check is not answered', st(P({type: 'w', win: '60', any: ['zzz']}), L, {now: null}), 'notcovered');
// the year
is('December read in January', LPC.stamp('Dec 31 23:00:00 x', Date.UTC(2027, 0, 1, 1)), Date.UTC(2026, 11, 31, 23));
is('a padded day', LPC.stamp('Dec  5 01:02:03 x', now), Date.UTC(2026, 11, 5, 1, 2, 3));
is('the firewall log', LPC.stamp('2026-12-15T10:00:00-0500 kernel: x', now), Date.UTC(2026, 11, 15, 10));
is('ctime', LPC.stamp('Tue Dec 15 10:00:00 2026 [x]', now), Date.UTC(2026, 11, 15, 10));
is('no time', LPC.stamp('hello', now), null);
// a start without a clock: the lines up to the first time sync carry the build day
var B = 'Dec 14 09:00:00 a: old\nDec 15 09:00:00 rc_service: Rebooting...\nDec 13 20:00:00 syslogd started: BusyBox\nDec 13 20:00:00 kernel: Booting Linux on physical CPU 0x0\n' +
        'Dec 13 20:00:20 kernel: usb thing\nDec 15 09:01:30 ntpd: Initial clock set\nDec 15 09:05:00 syslogd started: BusyBox\nDec 15 11:00:00 z: end', up = {boot: Date.UTC(2026, 11, 15, 9, 0, 40)};
is('a boot line counts in its real hour', st(P({type: 'w', win: '240', any: ['usb thing']}), B, up), 'found');
is('... and not in the last hour', st(P({type: 'w', win: '120', any: ['usb thing']}), B, up), 'clear');
is('since the start', go(P({type: 'r', win: 'boot', any: ['initial clock set']}), B, up).hits, [5]);
is('before the start does not count', st(P({type: 'r', win: 'boot', any: ['rebooting']}), B, up), 'notseen');
is('a service restart is not a start', LPC.prep(B, 'sys', now, up.boot).boot, 3);
is('the start is no longer in the log', st(P({type: 'r', win: 'boot', any: ['zzz']}), 'Dec 15 11:00:00 a: x', {boot: now - 5 * D}), 'notcovered');
is('no clock line was written', st(P({type: 'w', win: '240', any: ['usb thing']}), B.replace(/.*Initial.*\n/, ''), up), 'found');
// a start writes a WAN link down before the clock is set: a preset with noboot leaves it out, a later one still counts
var W = B.replace('Dec 13 20:00:20 kernel: usb thing', 'Dec 13 20:00:20 WAN_Connection: WAN(0) link down.');
is('noboot: the start-up link down is left out', st(P({type: 'w', win: '1440', any: ['link down.'], noboot: true}), W, up), 'clear');
is('without noboot it counts', st(P({type: 'w', win: '1440', any: ['link down.']}), W, up), 'found');
is('noboot: a link down after the clock is set still counts', st(P({type: 'w', win: '1440', any: ['link down.'], noboot: true}), W + '\nDec 15 11:30:00 WAN_Connection: WAN(0) link down.', up), 'found');
is('the shipped Internet connection lost preset has noboot', STARTERS.filter(function(s){ return s.id === 'wan'; })[0].noboot, 1);
// held back repeats
var R = 'Dec 15 11:00:00 kernel: Buffer I/O error on dev sda1\nDec 15 11:00:09 syslogd: 40 line(s) not logged - the same kind of line more than 10 times a second: kernel:Buffer I/O error on dev sda#...';
is('repeats are added, and said', (function(r){ return [r.st, r.n, r.least, r.hits]; })(go(P({type: 'w', any: ['buffer i/o error']}), R)), ['found', 41, true, [0]]);
is('repeats of another kind', (function(r){ return [r.n, r.least]; })(go(P({any: ['11:00:00']}), R)), [1, false]);
// patterns
is('a pattern', go(P({pat: true, any: ['^dec 14 .*down$']}), L).hits, [1]);
is('a bad pattern', st(P({pat: true, any: ['(']}), L), 'bad');
['(a+)+$', '(a|a)*b', '(.*)*', '(a*)*', '((a+))+', '(a{1,9}){1,9}', '.*.*.*x', '(a)\\1', '(?:a+)+', '(x|(y+))*'].forEach(function(e){ is('refused: ' + e, LPC.safe(e), false); });
['link (up|down)', 'a+b+', '^x.*y$', 'dev sd[a-z]+', '\\(a\\+\\)\\+', '[*+]{3}', '(ab)+', '(?:up|down)?', 'a{2,5}', '[)]+', 'wl\\d+: \\S+'].forEach(function(e){ is('allowed: ' + e, LPC.safe(e), true); });
var t = 0; is('a pattern that takes too long stops', st(P({pat: true, any: ['x']}), new Array(400).join('Dec 15 11:00:00 a: b\n'), {clock: function(){ return t += 50; }}), 'slow');
var t0 = Date.now(), big = new Array(20001).join('Dec 15 11:00:00 daemon: some ordinary line of about this length, number 12345\n');
STARTERS.forEach(function(s){ go(P({type: s.type, log: s.log, win: s.win, any: s.any, all: s.all}), big); });
if (Date.now() - t0 > 4000) bad.push('twelve presets on 20,000 lines took ' + (Date.now() - t0) + ' ms');
// the file
var f = P({id: 'u7', name: 'Störung', type: 'w', log: 'f', win: '90', thr: 4, pat: true, any: ['a, b', '-x'], all: ['&c'], not: ['&d']});
is('written and read back', LPC.parse(LPC.ser(f) + '\nrubbish\nhide\twan\tusb\n'), {own: [f], hide: {wan: 1, usb: 1}});
var lim = {ent: 16, len: 128, name: 64};
is('check', [LPC.check(f, lim), LPC.check(P({any: ['a'], name: ''}), lim), LPC.check(P({not: ['a']}), lim), LPC.check(P({type: 'r', any: ['a']}), lim), LPC.check(P({any: [new Array(130).join('x')]}), lim),
  LPC.check(P({any: ['a'], name: new Array(34).join('ö')}), lim), LPC.check(P({any: ['a'], thr: NaN}), lim), LPC.check(P({any: ['a'], thr: 1.5}), lim), LPC.check(P({pat: true, any: ['(a+)+']}), lim), LPC.check(P({any: ['a\tb']}), lim)],
  ['', 'shape', 'shape', 'shape', 'shape', 'shape', 'shape', 'shape', 'pattern', 'shape']);
STARTERS.forEach(function(s){ if (LPC.check(P({name: 'x', type: s.type, win: s.win, any: s.any, all: s.all}), lim)) bad.push('shipped preset ' + s.id); });
console.log(JSON.stringify({bad: bad, starters: STARTERS, recs: STARTERS.map(function(s){ return LPC.ser(P({id: s.id, type: s.type, log: s.log, win: s.win, any: s.any, all: s.all})); })}));
'''
    r = subprocess.run([NODE, "-e", js], capture_output=True, text=True, encoding="utf-8") if len(js) < 30000 else None
    if r is None:
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as h: h.write(js)
        r = subprocess.run([NODE, h.name], capture_output=True, text=True, encoding="utf-8"); os.unlink(h.name)
    try: out = json.loads(r.stdout)
    except ValueError: out = None
    check("the matcher runs under node", out is not None, r.stderr)
    if out:
        check("matcher cases", not out["bad"], "\n".join(out["bad"]))
        starters = out["starters"]
elif not NODE:
    print("note: no node - the matcher was not run")

# ---- every entry of a shipped preset is written by something
WHERE = {
    "crash": None, "usb": None,                                        # the kernel's own words (below)
    "wan": ["rc/wanduck.c"], "weblock": ["httpd/web.c"], "ssh": ["dropbear/src/svr-auth.c", "dropbear/src/svr-authpasswd.c", "dropbear/src/svr-authpubkey.c"],
    "rwatch": ["rc/rwatch.c"], "review": ["rc/rwatch.c"], "wifi": None,     # two closed Wi-Fi daemons
    "restart": ["rc/init.c", "rc/services.c", "rc/watchdog.c"], "warden": ["rc/rwarden.c"], "clock": ["rc/ntpd.c"],
    "vpn": ["rc/wireguard.c", "openvpn/src/openvpn/init.c"]}
# a tag and its text are two arguments in the source, a blank in a tag is written as _ ; the kernel's line is the boot marker
SPLIT = {"httpd_login_lock:": '"httpd login lock"', "connection:": "Connection", "rwatch:": "logger -t rwatch", "dropbear": "dropbear",
         "rc_service: rebooting": '"rc_service", reboot ? "Rebooting', "wireguard: starting": '"WireGuard", "Starting',
         "wireguard: stopping": '"WireGuard", "Stopping', "wireguard: client": '"WireGuard", "client', "factory reset: begin": "factory reset: begin",
         "booting linux on physical cpu": None}
if starters:
    check("twelve shipped presets, the ids the test knows", sorted(s["id"] for s in starters) == sorted(WHERE))
    for s in starters:
        files = WHERE.get(s["id"])
        if not files: continue
        have = "\n".join(rd(f) for f in files if os.path.isfile(os.path.join(SRC, f)))
        for e in s["any"] + s["all"]:
            w = SPLIT.get(e, e)
            if w is not None:
                check("shipped preset %s: \"%s\" is in the source" % (s["id"], e), w.lower() in have.lower(), files)
    k = os.path.join(SRC, "..", "..", "src-rt-5.04behnd.4916", "kernel", "linux-4.19")
    if os.path.isdir(k):
        kr = lambda *p: "".join(open(os.path.join(k, f), encoding="utf-8", errors="replace").read() for f in p)
        check("kernel words: panic, oops, oom, buffer I/O, ext4, the first line of a start",
              "Kernel panic" in kr("kernel/panic.c") and "Internal error: " in kr("arch/arm/kernel/traps.c") and "invoked oom-killer" in kr("mm/oom_kill.c") and
              "Buffer I/O error on dev" in kr("fs/buffer.c") and "EXT4-fs error" in kr("fs/ext4/super.c") and "Booting Linux on physical CPU" in kr("arch/arm/kernel/setup.c"))

# ---- the page around it
check("a preset shows its own lines: the saved exclusions do not touch them", "var keep = !act && view === 'sys'" in page)
check("names and log text reach the page as text, never as markup", not re.search(r"innerHTML[^;\n]*\b(lp|LP)", page) and "s.textContent = name" in page)
for i in ("lpbar", "lpsum", "lpdet", "p_lp", "lp_name", "lp_type", "lp_log", "lp_win", "lp_thr", "lp_any", "lp_all", "lp_not", "lp_pat", "b_lpsave", "b_lpdel", "b_lpcancel", "b_lpfrom"):
    if page.count('id="%s"' % i) != 1: check("id " + i + " is there once", False)
check("the page is plain ASCII", all(ord(ch) < 128 for ch in page))
used = set(re.findall(r"<#(\w+)#>", page))
packs = sorted(f for f in os.listdir(os.path.join(SRC, "www")) if f.endswith(".dict") and f != "temp.dict")
keys = ["RLOG_%d" % n for n in range(114, 165)]
check("every new text is used", not [x for x in keys if x not in used], [x for x in keys if x not in used])
bad, en = [], {}
for f in ["EN.dict"] + [p for p in packs if p != "EN.dict"]:
    d = dict(l.split("=", 1) for l in rd("www/" + f).split("\n") if "=" in l)
    for x in sorted(used):
        if x not in d: bad.append(f + ": " + x)
    for x in keys:
        v = d.get(x, "")
        if f == "EN.dict": en[x] = v
        if not v or sorted(re.findall("%[0-9]", v)) != sorted(re.findall("%[0-9]", en[x])) or "`" in v or "${" in v: bad.append("%s: %s=%s" % (f, x, v))
check("%d packs carry every text of the page, with the same placeholders" % len(packs), len(packs) == 25 and not bad, bad[:6])

print("\n%s" % ("FAILED:\n  " + "\n  ".join(fails) if fails else "ALL PASS"))
sys.exit(1 if fails else 0)
