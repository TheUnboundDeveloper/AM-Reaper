#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AiMesh topology: the main router's row is coloured by its health (REAPER-AIMESH-ROOTQ).

WHY. Field report 2026-11-30: "on the AiMesh screen the Primary Router has a red colour, yet everything is working
fine". The router's row had a fixed red bar (class q-root) and the selected-row mark was red as well; the router's row
is selected when the page opens. The legend under the tree says red = Disconnected, so a healthy router read as down.

WHAT IT DOES. Source checks on www/Reaper_AiMesh.asp, then a node run of the page's own rootUp() / rootClass() /
qClass() (extracted, never copied): in router and WISP mode the router's bar and its pill follow link_internet (2 =
connected, the value the WAN LEDs use), read with the page and with every refresh; in AP / repeater / media-bridge
mode it reads healthy; nodes keep their own grade; the selection mark carries no accent or alert colour.
Exit 0 pass, 1 fail, 77 skipped.
"""
import json, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
P = os.path.join(SRC, "www", "Reaper_AiMesh.asp")
if not SRC or not os.path.isfile(P):
    print("SKIP: no router source tree with www/Reaper_AiMesh.asp"); sys.exit(77)
page = open(P, encoding="utf-8", errors="replace").read()

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:300] if detail else ""))

check("no fixed colour for the router's row (q-root is gone)", "q-root" not in page)
sel = re.search(r"\n\.node\.sel\{([^}]*)\}", page)
check("the selection mark is neutral: no accent or alert colour in it",
      sel is not None and "--cb-acc" not in sel.group(1) and "--cb-alert" not in sel.group(1) and "crimson" not in sel.group(1),
      sel.group(1) if sel else None)
check("link_internet is read with the page and with every refresh",
      'link_internet: <% nvram_get_js("link_internet"); %>' in page
      and "'nvram_get(smart_connect_x)', 'nvram_get(link_internet)'];" in page
      and "'smart_connect_x', 'link_internet'].forEach(function(key){" in page)
check("the tree repaints when it changes",
      "if (!changed('tree', [D.cfg, D.cli, D.bind, reconFlag, LIVE.amas_eap_bhmode, LIVE.link_internet])) return;" in page)
check("the router's row is graded by rootClass(), and in router / WISP mode it gets a pill that says the same",
      "if (n.mac === CAP) return rootClass();" in page
      and "if (n.mac === CAP && is('rt', 'wisp')) ln.appendChild(el('div', 'qw ' + rootClass(), rootUp() ? `<#Connected#>` : `<#Disconnected#>`));" in page)
check("the pill texts are stock keys present in every pack",
      all(re.search(r"^Connected=.+$", t, re.M) and re.search(r"^Disconnected=.+$", t, re.M)
          for t in (open(os.path.join(SRC, "www", f), encoding="utf-8").read()
                    for f in os.listdir(os.path.join(SRC, "www")) if f.endswith(".dict") and f != "temp.dict")))

def fn(name):
    i = page.find("\nfunction %s(" % name)
    if i < 0: return None
    j = page.find("{", i); d = 0
    for k in range(j, len(page)):
        if page[k] == "{": d += 1
        elif page[k] == "}":
            d -= 1
            if d == 0: return page[i + 1:k + 1]
    return None

NAMES = ["rootUp", "rootClass", "qClass"]
src = {n: fn(n) for n in NAMES}
check("the page's functions are found for the run", all(src.values()), [n for n in NAMES if not src[n]])
node = shutil.which("node")
if node and all(src.values()):
    H = r"""
var MODE, LIVE = {}, CAP = 'R';
function is(){ for (var i = 0; i < arguments.length; i++) if (arguments[i] === MODE) return true; return false; }
function isOnline(n){ return n.online === '1'; }
function quality(n){ return {quality: n.q}; }
var out = [];
[['rt', '2'], ['rt', '1'], ['rt', '0'], ['rt', ''], ['wisp', '2'], ['wisp', '1'], ['ap', '0'], ['re', ''], ['mb', '1']].forEach(function(c){
  MODE = c[0]; LIVE.link_internet = c[1]; out.push(c[0] + ':' + c[1] + '=' + qClass({mac: 'R'}));
});
MODE = 'rt'; LIVE.link_internet = '2';
out.push(qClass({mac: 'N1', online: '1', q: 3}), qClass({mac: 'N2', online: '1', q: 1}), qClass({mac: 'N3', online: '0', q: 3}));
console.log(JSON.stringify(out));
"""
    fd, jp = tempfile.mkstemp(suffix=".js"); os.close(fd)
    open(jp, "w", encoding="utf-8").write("\n".join(src[n] for n in NAMES) + H)
    r = subprocess.run([node, jp], capture_output=True, text=True); os.unlink(jp)
    try: got = json.loads(r.stdout)
    except ValueError: got = None
    want = ["rt:2=q-great", "rt:1=q-disc", "rt:0=q-disc", "rt:=q-disc", "wisp:2=q-great", "wisp:1=q-disc",
            "ap:0=q-great", "re:=q-great", "mb:1=q-great", "q-great", "q-weak", "q-disc"]
    check("run: router mode green only with the Internet connected, red without; other modes green; nodes keep their grade",
          got == want, "\n got %s\nwant %s\n%s" % (got, want, r.stderr[-300:]))
elif not node:
    print("note: node not found - the run is skipped")

if fails:
    print("\n%d FAILED" % len(fails))
    for f in fails: print("  " + f)
    sys.exit(1)
print("\nall checks passed")
