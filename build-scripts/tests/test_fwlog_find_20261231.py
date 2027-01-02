#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Firewall log: Find searches the whole log on the router (REAPER-FWLOG-FIND, field report 2026-12-31).

WHY THIS EXISTS. The System Log's Firewall view loads the newest 400 firewall lines and its Find box searched only
those. On a router with steady inbound drops (about 300 lines an hour) a Warden outbound block was out of reach within
the hour, while the two log files on the router still held more than a day.

WHAT IT DOES. Compiles the web server's real reader (fw_find_words, fw_line_wanted, fw_scan_syslog) on the host and runs
it on two made-up log files: without Find the newest 400 lines as before; with Find the newest 400 MATCHING lines of both
files - any word, no case, comma separated, at most 8 words; never more than 400. Then the page side by text.
Exit 0 pass, 1 fail, 77 skipped.
"""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "httpd", "web.c")):
    print("SKIP: no router source tree with httpd/web.c"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:500] if detail else ""))
web = open(os.path.join(SRC, "httpd", "web.c"), encoding="utf-8", errors="surrogateescape").read()
page = open(os.path.join(SRC, "www", "Reaper_Log.asp"), encoding="utf-8", errors="surrogateescape").read()

a = web.find("#define FW_FIND_WORDS"); b = web.find("\n/* reaper 2026-08-13: number of records in an ASUS", a)
fn = web[a:b] if 0 < a < b else ""
check("httpd: the reader and its word list are found", "static int fw_find_words(" in fn and "static int fw_line_wanted(" in fn and "fw_scan_syslog(const char *path, char *ring, int *head, int *count, char want[FW_FIND_WORDS][FW_FIND_LEN], int nw)" in fn)
d = web[web.find('if (strcmp(action, "drops") == 0) {'):]; d = d[:d.find("/* ---------------- Phase 1")]
check("httpd: the Firewall view's request takes find=, hands the words to every read of both branches, and says how many it used",
      'int nw = fw_find_words(get_cgi("find"), want);' in d and d.count(", &head, &count, want, nw);") == 8 and d.count("fw_scan_syslog(") == 8
      and '\\"n\\":%d,\\"find\\":%d,\\"log\\":"' in d and "calloc(FW_DROPS_MAX, FW_DROPS_LINE)" in d)
check("httpd: the words are only compared - never run, written or put into a path", not re.search(r"system|popen|eval\(|fopen\(|snprintf\(", web[web.find("static int fw_find_words("):web.find("static void\nfw_scan_syslog(")]))

CC = shutil.which("gcc") or shutil.which("cc")
if fn and CC:
    w = tempfile.mkdtemp(prefix="fwfind_")
    try:
        open(os.path.join(w, "t.c"), "w").write(r'''#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define FW_DROPS_MAX 400
#define FW_DROPS_LINE 640
static size_t strlcpy(char *d, const char *s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l >= n ? n - 1 : l; memcpy(d, s, c); d[c] = 0; } return l; }
static int fw_line_is_fwlog(const char *l) { return strstr(l, "REAPER-") != NULL; }
''' + fn + r'''
int main(int argc, char **argv)
{
	char *ring = calloc(FW_DROPS_MAX, FW_DROPS_LINE), want[FW_FIND_WORDS][FW_FIND_LEN];
	int head = 0, count = 0, i, nw = fw_find_words(argc > 3 ? argv[3] : NULL, want);
	fw_scan_syslog(argv[1], ring, &head, &count, want, nw);
	fw_scan_syslog(argv[2], ring, &head, &count, want, nw);
	printf("nw=%d n=%d\n", nw, count);
	for (i = 0; i < nw; i++) printf("w[%s]\n", want[i]);
	for (i = 0; i < count; i++) { int idx = (count < FW_DROPS_MAX) ? i : (head + i) % FW_DROPS_MAX; fputs(ring + (size_t)idx * FW_DROPS_LINE, stdout); }
	return 0;
}
''')
        r = subprocess.run([CC, "-Wall", "-Wextra", "-Werror", "-o", os.path.join(w, "t"), os.path.join(w, "t.c")], capture_output=True, text=True)
        check("the reader compiles on the host (-Wall -Wextra -Werror)", r.returncode == 0, r.stderr[-600:])
        if r.returncode == 0:
            DEV = "192.168.50.20"
            prev = ["2026-12-30T10:%02d:%02d REAPER-WARDEN-OUT IN=br0 SRC=%s DST=192.0.0.6 PROTO=UDP n=%d" % (i // 60, i % 60, DEV, i) for i in range(30)]
            prev += ["2026-12-30T11:00:00 REAPER-DROP IN=eth0 SRC=203.0.113.%d DST=198.51.100.1 PROTO=TCP p%d" % (i % 250, i) for i in range(2000)]
            prev += ["2026-12-30T12:00:00 kernel: something that is no firewall line " + DEV]
            cur = ["2026-12-31T08:00:00 REAPER-DROP IN=eth0 SRC=203.0.113.%d DST=198.51.100.1 PROTO=TCP c%d" % (i % 250, i) for i in range(1500)]
            cur.insert(700, "2026-12-31T08:00:01 reaper-warden-out lower case SRC=%s DST=192.0.0.2 PROTO=UDP REAPER-X" % DEV)
            open(os.path.join(w, "prev.log"), "w").write("\n".join(prev) + "\n"); open(os.path.join(w, "current.log"), "w").write("\n".join(cur) + "\n")
            def run(find=None):
                o = subprocess.run([os.path.join(w, "t"), os.path.join(w, "prev.log"), os.path.join(w, "current.log")] + ([find] if find is not None else []), capture_output=True, text=True).stdout.split("\n")
                return o[0], [l for l in o[1:] if l.startswith("w[")], [l for l in o[1:] if l and not l.startswith("w[")]
            h, _, ls = run()
            check("no Find: the newest 400 firewall lines, as before (the device's blocks are not among them)",
                  h == "nw=0 n=400" and ls == cur[-400:] and not [l for l in ls if DEV in l], (h, len(ls)))
            h, ws, ls = run(DEV)
            check("Find = the device's address: all 31 of its firewall lines from BOTH files, oldest first; the line that is no firewall line stays out",
                  h == "nw=1 n=31" and ls == prev[:30] + [cur[700]], (h, ls[:2], ls[-1:]))
            h, ws, ls = run("WARDEN-OUT")
            check("no case: the upper-case word finds the lower-case line too", h == "nw=1 n=31" and ls[-1] == cur[700], (h, ls[-1:]))
            h, ws, ls = run(" dst=192.0.0.2 ,, n=29 , ")
            check("comma separated, any word, blanks and empty words dropped", h == "nw=2 n=2" and ws == ["w[dst=192.0.0.2]", "w[n=29]"] and ls == [prev[29], cur[700]], (h, ws, ls))
            h, ws, ls = run("proto=tcp")
            check("more than 400 matches: the newest 400 of them, never more", h == "nw=1 n=400" and ls == [l for l in prev + cur if "PROTO=TCP" in l][-400:], (h, len(ls)))
            h, ws, ls = run(",".join("w%d" % i for i in range(12)))
            check("at most 8 words are taken", h.startswith("nw=8 ") and len(ws) == 8, (h, ws))
            h, ws, ls = run("x" * 300)
            check("a word is cut at 63 characters and the text at 256", ws == ["w[" + "x" * 63 + "]"], ws)
            h, ws, ls = run("")
            check("an empty Find is no Find", h == "nw=0 n=400", h)
    finally:
        shutil.rmtree(w, ignore_errors=True)
else:
    print("note: no host compiler - the reader was not run")

check("page: with text in Find on the Firewall view the router is asked (find=), 400 ms after the last key, and at every load",
      "x.open('GET', '/reaper_fw.cgi?action=drops&find=' + encodeURIComponent(f) + '&http_id=' + encodeURIComponent(HID)" in page
      and "on('find', 'input', function(){ render(); if (view === 'fw'){ clearTimeout(fwT); fwT = setTimeout(fwSearch, 400); } });" in page
      # 2027-01-01 (pre-release review D-2): one read of the log per refresh - the router is searched again only when the
      # newest lines changed, or while the text has no answer yet
      and "if (v === 'fw' && fwFindText() && (fwFound === null || fwFoundFor !== fwFindText())) fwSearch();\n" in page
      and "var had = lastText[v]; lastText[v] = t; lpEval(v); if (v === 'fw' && had !== null) fwSearch();" in page
      and "  if (v === 'fw') fwSearch();\n" not in page)
check("page: the found lines are shown only for the Find text they were asked with, and never under a preset",
      "var srv = !act && view === 'fw' && want.length > 0 && fwFound !== null && fwFoundFor === fwFindText();" in page and "if (srv) lines = fwFound.split('\\n');" in page
      and "if (j && j.ok && j.find > 0){ fwFound = String(j.lines || ''); fwFoundFor = f;" in page and "if (fwFindText() !== f) fwSearch(); };" in page)
check("page: the line under the log says which lines it shows; the plain newest-400 text still feeds the presets",
      "(view === 'fw' ? ' - ' + (srv ? `<#RLOG_166#>` : `<#RLOG_103#>`) : '');" in page and "lastText[v] = t; lpEval(v);" in page and "fwFound" not in page[page.find("function fetchLog("):page.find("function load(")])
packs = sorted(f for f in os.listdir(os.path.join(SRC, "www")) if re.fullmatch(r"[A-Z]{2}\.dict", f))
pos, bad = set(), []
for p in packs:
    L = open(os.path.join(SRC, "www", p), encoding="utf-8").read().split("\n")
    i = [n for n, l in enumerate(L) if l.startswith("RLOG_166=")]
    if len(i) != 1 or "400" not in L[i[0]] or re.search(r'["`\\<>]', L[i[0]][9:]): bad.append(p)
    else: pos.add(i[0])
check("the new line's text is in all 25 packs, once, on the same line, and names the 400", len(packs) == 25 and not bad and len(pos) == 1, (bad, pos))

# 2027-01-01 (pre-release review D-1, D-4): the page sends only what the router searches. Its limits and the router's agree;
# past them the page keeps its own search of the newest 400 lines.
m = re.search(r"function fwFindText\(\)\{(.*?)\n\}", page, re.S)
lim = re.findall(r"#define FW_FIND_(WORDS|LEN|MAX)\s+(\d+)", web)
L_ = dict((k, int(v)) for k, v in lim)
check("Find: the page's limits are the router's (8 words, 63 characters a word, 200 of the router's 256)",
      m is not None and L_.get("WORDS") == 8 and "w.length > %d" % L_.get("WORDS", -1) in m.group(1) and "w[i].length > %d" % (L_.get("LEN", 0) - 1) in m.group(1)
      and "t.length > 200" in m.group(1) and L_.get("MAX", 0) >= 200 and "var w = words('find'), t = w.join(',')" in m.group(1), (lim, m.group(1)[:200] if m else None))
check("Find: a failed request searches a text that changed meanwhile", "x.onerror = x.ontimeout = function(){ fwBusy = false; if (fwFindText() !== f) fwSearch(); };" in page)
check("Find: the old raw-text form is gone (a ninth word was sent to nobody and shown by nobody)", ".value.trim().slice(0, 200)" not in page)

print("\n%d failure(s)" % len(fails) if fails else "\nall checks passed")
if fails:
    print("\n".join(fails)); sys.exit(1)
