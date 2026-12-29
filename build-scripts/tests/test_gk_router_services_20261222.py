#!/usr/bin/env python3
"""REAPER-GKIO (review 2026-12-20 C-5, owner 2026-12-22): the per-device mark "may use the router's own services".

WHY. Internet-only and guest-pass devices now reach only a short list of the router's own services (the rules are walked
in test_batchB_2026_11_05.py). A mark in the device's row, "<MAC>state>expiry>1", lets one device use them all. The row
is rewritten in several places: a mark that got lost would cut a device off, one that stayed too long would leave a
device open that the admin had just sealed.

WHAT IT DOES. Compiles the list functions lifted from httpd/web.c on the host and runs them on a plain string store; runs
the page's row menu under node when installed; checks the 25 language packs. Exit 0 pass, 1 fail, 77 skipped.
"""
import os, re, shutil, subprocess, sys, tempfile
SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "httpd", "web.c")):
    print("SKIP: no router source tree"); sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    print("SKIP: no cc"); sys.exit(77)
fails = []
def check(n, c, d=""):
    print(("ok   " if c else "FAIL ") + n + (" :: " + str(d)[:600] if d and not c else ""))
    if not c: fails.append(n)
def rd(r): return open(os.path.join(SRC, r), encoding="utf-8", errors="surrogateescape").read()
web = rd("httpd/web.c"); page = rd("www/Reaper_GK.asp")
W = tempfile.mkdtemp()

a = web.index('/* find mac in gk_rl ("<MAC>state>expiry...")')
b = web.index("static int\ngk_rl_merge(const char *in)"); b = web.index("\n}\n", b) + 3
va = web.index("\ngk_valid_mac(const char *m)"); va = web.rindex("\nstatic", 0, va); vb = web.index("\n}\n", va) + 3
open(W + "/t.c", "w").write("""#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/file.h>
static char store[4096]; static int refuse;
static char *gk_rl_get(void) { return store; }
static int gk_rl_set(const char *v) { if (refuse) return -1; snprintf(store, sizeof(store), "%s", v); return 0; }
static void logmessage(const char *a, const char *b, ...) { (void)a; (void)b; }
static size_t t_strlcat(char *d, const char *s, size_t n) { size_t l = strlen(d); if (l + 1 < n) snprintf(d + l, n - l, "%s", s); return l + strlen(s); }
#define strlcat t_strlcat
""" + web[va:vb] + web[a:b] + """
int main(int c, char **v)
{
	int r = 0;
	snprintf(store, sizeof(store), "%s", v[1]);
	if (!strcmp(v[2], "svc")) r = gk_rl_set_svc(v[3], atoi(v[4]));
	else if (!strcmp(v[2], "svcfail")) { refuse = 1; r = gk_rl_set_svc(v[3], atoi(v[4])); }
	else if (!strcmp(v[2], "set")) gk_rl_update(v[3], atoi(v[4]), atol(v[5]));
	else if (!strcmp(v[2], "merge")) r = gk_rl_merge(v[3]);
	(void)c; printf("%d %s", r, store);
	return 0;
}
""")
r = subprocess.run([CC, "-Wall", "-O1", "-o", W + "/t", W + "/t.c"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
check("the list functions compile on the host", r.returncode == 0, r.stdout)
if r.returncode == 0:
    A, B, C = "02:00:5E:00:53:01", "02:00:5E:00:53:02", "02:00:5E:00:53:03"
    def go(*x): return subprocess.run([W + "/t"] + list(x), stdout=subprocess.PIPE, universal_newlines=True).stdout
    base = "<%s>2>0<%s>3>1999999999<%s>1>0" % (A, B, C)
    def exp(n, got, want): check(n, got == want, (got, want))
    exp("allow: the mark is added to that row alone", go(base, "svc", A, "1"), "1 <%s>2>0>1<%s>3>1999999999<%s>1>0" % (A, B, C))
    exp("allow: a guest pass keeps its end time", go(base, "svc", B, "1"), "1 <%s>2>0<%s>3>1999999999>1<%s>1>0" % (A, B, C))
    exp("allow twice is the same as once", go("<%s>2>0>1" % A, "svc", A, "1"), "1 <%s>2>0>1" % A)
    exp("refuse: the row is the plain one again", go("<%s>2>0>1" % A, "svc", A, "0"), "1 <%s>2>0" % A)
    exp("a device with full access takes no mark", go(base, "svc", C, "1"), "0 " + base)
    exp("an unknown device takes no mark", go(base, "svc", "02:00:5E:00:53:09", "1"), "0 " + base)
    exp("a list that cannot be written is reported, not claimed", go(base, "svcfail", A, "1"), "-1 " + base)
    exp("choosing the same state again keeps the mark", go("<%s>2>0>1" % A, "set", A, "2", "0"), "0 <%s>2>0>1" % A)
    exp("another state drops it", go("<%s>2>0>1" % A, "set", A, "1", "0"), "0 <%s>1>0" % A)
    exp("internet-only with the mark -> guest pass: sealed", go("<%s>2>0>1" % A, "set", A, "3", "1999999999"), "0 <%s>3>1999999999" % A)
    exp("removing the device removes the row", go("<%s>2>0>1<%s>1>0" % (A, B), "set", A, "-1", "0"), "0 <%s>1>0" % B)
    exp("changing one device leaves another's mark", go("<%s>2>0>1<%s>1>0" % (A, B), "set", B, "0", "0"), "0 <%s>2>0>1<%s>0>0" % (A, B))
    exp("a restore brings the mark back", go("<%s>1>0" % C, "merge", "<%s>2>0>1" % A), "1 <%s>1>0<%s>2>0>1" % (C, A))
    exp("a restore takes no mark for a full or blocked device, nor another value", go("", "merge", "<%s>1>0>1<%s>0>0>1<%s>2>0>7" % (A, B, C)), "3 <%s>1>0<%s>0>0<%s>2>0" % (A, B, C))

h = web[web.index('if (!strcmp(action, "svc")) {'):]; h = h[:h.index('if (!strcmp(action, "remove")) {')]
g = web[web.index("do_reaper_gk_cgi(char *url, FILE *stream)\n{"):]
check("the action sits behind the page's request gate, checks its input, re-applies and is in the audit log",
      g.index("reaper_gate()") < g.index('if (!strcmp(action, "svc")) {') and "!gk_valid_mac(mac)" in h and 'strcmp(on, "0") && strcmp(on, "1")' in h
      and 'notify_rc("start_gk_refresh");' in h and '"allow-router-services" : "refuse-router-services"' in h)
check("the diagnostic counts a row by its state field only",
      'grep -c "^[^>]*>$st\\(>\\|$\\)"' in rd("others/reaper_diag"))
row = "02:00:5E:00:53:01>2>0>1\n02:00:5E:00:53:02>0>0\n02:00:5E:00:53:03>2>0\n"
def cnt(rx): return subprocess.run(["grep", "-c", rx], input=row, stdout=subprocess.PIPE, universal_newlines=True).stdout.strip()
check("... an allowed internet-only device is not counted as blocked", (cnt(r"^[^>]*>0\(>\|$\)"), cnt(r"^[^>]*>2\(>\|$\)"), cnt("^[^>]*>[23]>[^>]*>1$")) == ("1", "2", "1"))

node = shutil.which("node")
if node:
    js = page[page.index("function gkRender(){"):page.index("function gkFilter(el){")] + page[page.index("function gkSet(mac, state){"):page.index("function gkToggle(){")]
    js = re.sub(r"<#(\w+)#>", r"\1", js)
    open(W + "/p.js", "w").write("""var el={q:{value:''},devrows:{innerHTML:''}},url='';
var document={getElementById:function(i){return el[i];}};
var GK={filter:'all',st:{devices:[{mac:'02:00:5E:00:53:01',state:2,svc:1,online:1},{mac:'02:00:5E:00:53:02',state:2,svc:0},{mac:'02:00:5E:00:53:03',state:1,svc:0},{mac:'02:00:5E:00:53:04',state:3,svc:0,expiry:9},{mac:'02:00:5E:00:53:05',state:0}]}};
function gkEditing(){return false;} function gkOrder(d){return d;} function gkSortHead(){} function gkEsc(s){return String(s);} function gkMac(m){return m;}
function gkLeft(){return '1:00';} function gkAgo(){return '-';} function gkConn(){return '-';} function gkAct(u){url=u;}
""" + js + """
gkRender(); var r=el.devrows.innerHTML.split('</tr>'); var o=r.slice(0,5).map(function(x){return [x.indexOf('svc0')>0,x.indexOf('svc1')>0,x.indexOf('RGK_64')>0];});
var u=[]; ['svc1','svc0','2','-1'].forEach(function(s){gkSet('02:00:5E:00:53:01',s);u.push(url);});
console.log(JSON.stringify([o,u]));
""")
    p = subprocess.run([node, W + "/p.js"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    m = "02%3A00%3A5E%3A00%3A53%3A01"
    want = '[[[true,false,true],[false,true,false],[false,false,false],[false,true,false],[false,false,false]],["/reaper_gk.cgi?action=svc&mac=%s&on=1","/reaper_gk.cgi?action=svc&mac=%s&on=0","/reaper_gk.cgi?action=set&mac=%s&state=2","/reaper_gk.cgi?action=remove&mac=%s"]]' % (m, m, m, m)
    check("the row menu offers allow or refuse to internet-only and guest-pass rows only, and marks an allowed one", p.stdout.strip() == want, p.stdout)
else:
    print("     note: no node, the row menu was not run")
packs = [x for x in sorted(os.listdir(os.path.join(SRC, "www"))) if re.fullmatch(r"[A-Z]{2}\.dict", x)]
en = dict(re.findall(r"^(RGK_6[2-5])=(.*)$", rd("www/EN.dict"), re.M)); bad = []
for x in packs:
    d = dict(re.findall(r"^(RGK_6[2-5])=(.*)$", rd("www/" + x), re.M))
    # the explanation names the menu entry: it must be that pack's own wording
    if len(d) != 4 or not all(d.values()) or (x != "EN.dict" and any(d[k] == en[k] for k in en)) or d["RGK_62"] not in d["RGK_65"]: bad.append(x)
check("25 packs carry the four texts, translated, and the explanation names the menu entry as the pack words it", len(packs) == 25 and not bad, (len(packs), bad))
shutil.rmtree(W, ignore_errors=True)
print("FAILED: %d" % len(fails) if fails else "all passed"); sys.exit(1 if fails else 0)
