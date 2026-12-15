#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The mesh-wide firmware check runs when the admin asks, not when a page opens (REAPER-FWCHK-ONDEMAND, 2026-12-06).

WHY THIS EXISTS. Reaper_AiMesh.asp sent action_mode=firmware_check five seconds after every open, as the stock page
does. Each time every unit contacted its update server (the main router even with Scheduled Check off), rc stopped
every download in flight on the router, and the system log gained check lines beside whatever else was happening -
an owner read them as the cause of a node dropping off (they were the page being opened to look at it). The check now
has one starting point in Reaper's pages: Check for Update on Reaper_Firmware.asp, which asks the mesh when a node is
listed and falls back to the router's own check when the mesh does not take the request.

WHAT IT DOES.
  A. Static: the AiMesh page sends no firmware check; the Firmware page sends it from exactly one place.
  B. Runs the Firmware page's real check functions under node against stand-ins for the page's helpers, for five
     cases: no node; mesh answers; the request fails; the mesh accepts but never starts; nothing stored yet and the
     mesh never starts. The check must always finish, and the router's own check must run exactly once whenever the
     mesh did not deliver.

Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC - or no node).
"""
import json, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isdir(os.path.join(SRC, "www")):
    print("SKIP: no router source tree (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)"); sys.exit(77)

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + ((" - " + str(detail)[:600]) if detail else ""))

def rd(f):
    with open(os.path.join(SRC, "www", f), encoding="utf-8", errors="replace") as fh:
        return fh.read()

am, fw = rd("Reaper_AiMesh.asp"), rd("Reaper_Firmware.asp")

# ------------------------------------------------------------------ A. static
def code_only(t):                      # comments say what was removed; only code counts
    t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    return re.sub(r"<!--.*?--!?>", "", t, flags=re.S)

check("AiMesh page: no firmware check is sent from the page", "firmware_check" not in code_only(am))
check("AiMesh page: the new-firmware mark still reads what the last check stored", "n.newfwver" in am and "c_fwnew" in am)
check("Firmware page: the mesh check is requested from exactly one place",
      code_only(fw).count("action_mode=firmware_check") == 1 and "function meshCheck(" in fw)
check("Firmware page: Check for Update chooses by the node list", re.search(r"if\(MESHN > 0\)\{ meshCheck\(\); return; \}\s*\n\s*directCheck\(\);", fw) is not None)
check("Firmware page: the node rows are counted where they are drawn", "MESHN = shown;" in fw)
check("Firmware page: a node's own new-firmware mark uses the existing text", "<#FW_new_firmware_available#>" in fw and "nodeFw(nd.newfwver)" in fw)

# ------------------------------------------------------------------ B. behaviour
NODE = shutil.which("node")
if not NODE:
    print("SKIP: node not found (static checks above: %d failure(s))" % len(fails)); sys.exit(1 if fails else 77)

def func(name):
    m = re.search(r"\nfunction %s\(" % re.escape(name), fw)
    if not m:
        check("Firmware page: function %s exists" % name, False); return ""
    i = fw.index("{", m.end()); depth = 0
    for j in range(i, len(fw)):
        if fw[j] == "{": depth += 1
        elif fw[j] == "}":
            depth -= 1
            if depth == 0:
                return fw[m.start():j + 1]
    return ""

body = "\n".join(func(n) for n in ("once", "doCheck", "directCheck", "meshCheck", "meshWait", "pollCheck"))
body = re.sub(r"<#[A-Za-z0-9_]+#>", "T", body)

HARNESS = r"""
var C = JSON.parse(process.argv[2]);
var busy = 0, MESHN = C.nodes, meshChk = 0, log = [], gets = 0, getsAtPost = -1, posts = 0, done = null;
var nv = { webs_state_update: C.start };
var plan = null;                    // {after: n, then: v}: the stored value changes after n more reads
var timers = [];
function setTimeout(fn){ timers.push(fn); }
function $id(){ return { disabled: false, style: {} }; }
function setStat(){} function esc(s){ return s; }
function begin(){ nv.webs_state_update = '0'; plan = { after: 3, then: '1' }; }   // a check starts: cleared, later finished
function post(o){ posts++; getsAtPost = gets; log.push('post:' + o.action_script); begin(); }
function nvGet(n, cb){
  gets++;
  if(plan && --plan.after <= 0){ nv.webs_state_update = plan.then; plan = null; }
  cb(nv[n]);
}
function nvGetMany(names, cb){ cb({ webs_state_flag: '0', webs_state_error: '0' }); }
function checkDone(r){ done = r.webs_state_error || '0'; }
function XMLHttpRequest(){
  var x = this;
  x.open = function(m, u){ log.push(u.indexOf('action_mode=firmware_check') > 0 ? 'mesh-request' : 'other-request'); };
  x.send = function(){
    if(C.xhr === 'timeout'){ x.ontimeout(); x.readyState = 4; x.status = 0; x.onreadystatechange(); return; }
    x.readyState = 4; x.status = C.xhr; x.onreadystatechange();
    if(C.xhr === 200 && C.meshRuns) begin();
  };
}
__BODY__
doCheck();
for(var i = 0; i < 2000 && timers.length; i++){ timers.shift()(); }
console.log(JSON.stringify({ log: log, posts: posts, done: done, gets: gets, getsAtPost: getsAtPost, left: timers.length }));
"""

def run(case):
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
        tf.write(HARNESS.replace("__BODY__", body))
    try:
        r = subprocess.run([NODE, tf.name, json.dumps(case)], capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(tf.name)
    if r.returncode != 0:
        return {"error": r.stderr.strip()[:500]}
    return json.loads(r.stdout.strip().splitlines()[-1])

o = run({"nodes": 0, "start": "1", "xhr": 200, "meshRuns": True})
check("no node: the router's own check, no request to the mesh", o.get("log") == ["post:start_webs_update"] and o.get("done") == "0", o)

o = run({"nodes": 1, "start": "1", "xhr": 200, "meshRuns": True})
check("a node, the mesh runs the check: one request to the mesh, the router's own check is NOT started as well",
      o.get("log") == ["mesh-request"] and o.get("posts") == 0 and o.get("done") == "0", o)

for how in (500, "timeout"):
    o = run({"nodes": 1, "start": "1", "xhr": how, "meshRuns": False})
    check("a node, the request to the mesh fails (%s): the router checks alone, once" % how,
          o.get("log") == ["mesh-request", "post:start_webs_update"] and o.get("done") == "0", o)

o = run({"nodes": 1, "start": "1", "xhr": 200, "meshRuns": False})
check("a node, the mesh accepts but never starts (the last result stays stored): not read as this check's result",
      o.get("log") == ["mesh-request", "post:start_webs_update"] and o.get("getsAtPost", 0) >= 13 and o.get("done") == "0", o)

o = run({"nodes": 1, "start": "", "xhr": 200, "meshRuns": False})
check("a node, nothing stored yet and the mesh never starts: the router's own check after about 20 s, once",
      o.get("log") == ["mesh-request", "post:start_webs_update"] and o.get("posts") == 1 and o.get("done") == "0", o)

for c in ({"nodes": 1, "start": "1", "xhr": 200, "meshRuns": True}, {"nodes": 1, "start": "", "xhr": 200, "meshRuns": False}):
    o = run(c)
    check("the check always ends and leaves no timer running (%s)" % ("mesh ran" if c["meshRuns"] else "mesh silent"),
          o.get("done") is not None and o.get("left") == 0, o)

print("\n%d failing" % len(fails) if fails else "\nall checks passed")
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
