#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dashboard band tiles: an AiMesh node is not a client (REAPER-DASH-NODE-NOTCLIENT, 2026-12-06).

WHY THIS EXISTS. The owner saw the dashboard's per-band client counts disagree with the Wireless Log. A Lab reading the
same minute showed three causes: the node's own clients counted in the router's bands (a design question, left to the
owner), devices networkmap still marked online after they left (networkmap's own lag), and the node itself counted as
one more 5 GHz client - the client list carries the node (amesh_isRe = 1) with its backhaul band. The access-point-mode
path of the same tiles already skipped nodes (d.node); the router-mode path did not.

WHAT IT DOES. Runs the page's real pollClients() under node with a stand-in client list and checks the node is left out
and everything else is bucketed as before.

Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC - or no node).
"""
import json, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isdir(os.path.join(SRC, "www")):
    print("SKIP: no router source tree"); sys.exit(77)
NODE = shutil.which("node")
if not NODE:
    print("SKIP: node not found"); sys.exit(77)

page = open(os.path.join(SRC, "www", "Main_ReaperDash.asp"), encoding="utf-8", errors="replace").read()
m = re.search(r"\nfunction pollClients\(\)\{", page)
if not m:
    print("FAIL: pollClients() not found"); sys.exit(1)
i = page.index("{", m.end() - 1); d = 0
for j in range(i, len(page)):
    if page[j] == "{": d += 1
    elif page[j] == "}":
        d -= 1
        if d == 0: break
fn = re.sub(r"<%.*?%>", "", page[m.start():j + 1], flags=re.S)

LIST = {"maclist": ["AA", "BB", "CC", "DD", "EE"],
        "AA": {"isOnline": "1", "isWL": "1", "ip": "192.0.2.10"},
        "BB": {"isOnline": "1", "isWL": "2", "ip": "192.0.2.11"},
        "CC": {"isOnline": "1", "isWL": "2", "amesh_isRe": "1", "ip": "192.0.2.12"},   # the node
        "DD": {"isOnline": "1", "isWL": "4", "ip": "192.0.2.13"},
        "EE": {"isOnline": "1", "isWL": "0", "ip": "192.0.2.14"}}
def run(lst):
    JS = ("var out=null, scope={style:{display:'none'}};\nfunction $id(i){ return i==='c_scope'?scope:null; }\n"
          "var ReaperNames={refresh:function(cl,cb){cb(" + json.dumps(lst) + ");},byMac:function(m,d){return d;}};\n"
          "function paintClients(b){out={'6':b['6'].length,'5':b['5'].length,'24':b['24'].length,'eth':b['eth'].length,"
          "macs5:b['5'].map(function(x){return x.m;})};}\n" + fn +
          "\npollClients();\nout.scope=scope.style.display;\nconsole.log(JSON.stringify(out));\n")
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
        tf.write(JS)
    try:
        r = subprocess.run([NODE, tf.name], capture_output=True, text=True, timeout=30)
    finally:
        os.unlink(tf.name)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        print("FAIL: the function did not run: " + r.stderr[-400:]); sys.exit(1)
fails = []
def check(c, w):
    print(("ok   " if c else "FAIL ") + w)
    if not c: fails.append(w)
o = run(LIST)
check(o["5"] == 1 and o["macs5"] == ["BB"], "the node (amesh_isRe) is not counted on its backhaul band (got %s)" % o["macs5"])
check(o["24"] == 1 and o["6"] == 1 and o["eth"] == 1, "every other device is bucketed as before (got %s)" % o)
# 2026-12-06 REAPER-DASH-MESH-SCOPE (owner: count the whole mesh, say so): the label shows while a node is listed
check(o["scope"] == "", "a node in the list: the card says the counts are the whole mesh")
nonode = dict(LIST); nonode["maclist"] = ["AA", "BB", "DD", "EE"]; del nonode["CC"]
check(run(nonode)["scope"] == "none", "no node: no whole-mesh label (the counts are this router's)")
check('<span class="u" id="c_scope" style="display:none">&middot; <#RDSH_130#></span>' in page, "the label is the RDSH_130 text beside the count")
EN = None
packs = ["BR", "CN", "CZ", "DA", "DE", "EN", "ES", "FI", "FR", "HU", "IT", "JP", "KR", "MS", "NL", "NO", "PL", "RO",
         "RU", "SL", "SV", "TH", "TR", "TW", "UK"]
vals = {}
for p in packs:
    t = open(os.path.join(SRC, "www", p + ".dict"), encoding="utf-8").read().splitlines()
    hits = [i for i, l in enumerate(t) if l.startswith("RDSH_130=")]
    vals[p] = (len(hits), hits[0] if hits else -1, t[hits[0]][9:] if hits else "")
check(all(v[0] == 1 for v in vals.values()) and len({v[1] for v in vals.values()}) == 1,
      "RDSH_130 once in all 25 packs, on the same line in each (lockstep)")
check(all(v[2] and v[2] != vals["EN"][2] for p, v in vals.items() if p != "EN") and vals["EN"][2] == "Whole mesh",
      "RDSH_130 is translated in the 24 other packs")
check(not any(c in v[2] for v in vals.values() for c in "\"'`\\<>"), "RDSH_130 carries no quote, backtick, backslash or markup in any pack")
print("\nall checks passed" if not fails else "\n%d failing" % len(fails))
sys.exit(1 if fails else 0)
