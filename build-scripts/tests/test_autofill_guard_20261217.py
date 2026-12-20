#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""REAPER-AUTOFILL-GUARD (owner, 2026-12-17): no Reaper settings page lets a browser fill a password box unasked.

WHY THIS EXISTS. A browser's password manager takes a password box and the text box before it for a login form and
fills both - on the Alerts tab that made Test answer "save first" and a Save store the router's own login as a
service's token (REAPER-ALERT-AUTOFILL). Seventeen Reaper pages have password boxes. The owner's rule: a box is not
filled until the user clicks in it.

WHAT IT CHECKS.
  1. Coverage: every Reaper page that has a password box (in its markup or made by its script) loads
     /reaper_util.js, which carries the guard, or carries the guard itself. The login, first-password and guest
     sign-in pages do not: a password manager is meant to work there.
  2. One text: the guard in reaper_util.js and the copies in the two first-boot pages are the same, character for
     character.
  3. Behaviour (node, stand-in elements): a password box and the text box before it are read-only until entered and
     again when left; other boxes are not touched; a box the page made read-only stays the page's; boxes added later
     and a box that becomes a password box are caught; a marked box is skipped.

Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router).
"""
import json, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
WWW = os.path.join(SRC, "www") if SRC else ""
if not SRC or not os.path.isfile(os.path.join(WWW, "reaper_util.js")):
    print("SKIP: no router tree with www/reaper_util.js"); sys.exit(77)
NODE = shutil.which("node") or shutil.which("nodejs")
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:700] if detail != "" else ""))
def rd(f): return open(os.path.join(WWW, f), encoding="utf-8", errors="replace").read().replace("\r\n", "\n")
B, E = "/* REAPER-AUTOFILL-GUARD-BEGIN", "/* REAPER-AUTOFILL-GUARD-END */"
def block(t):
    i, j = t.find(B), t.find(E)
    return t[i:j + len(E)] if 0 <= i < j else ""

util = rd("reaper_util.js"); g = block(util)
check("reaper_util.js carries the guard, once", bool(g) and util.count(B) == 1 and "window.ReaperAutofillGuard = " in g)

# ---- 1. coverage
PW = re.compile(r"""type\s*=\s*\\?["']?password|\.type\s*=\s*[^;\n]{0,40}password""")
pages = sorted(f for f in os.listdir(WWW) if re.match(r"^(Reaper_[A-Za-z0-9]+|Main_ReaperDash)\.asp$", f))
with_pw = [f for f in pages if PW.search(rd(f))]
bare = [f for f in with_pw if 'src="/reaper_util.js' not in rd(f) and block(rd(f)) != g]
check("every Reaper page with a password box has the guard (%d pages)" % len(with_pw), len(with_pw) >= 15 and not bare, bare)
both = [f for f in with_pw if 'src="/reaper_util.js' in rd(f) and block(rd(f))]
check("no page carries a copy beside the shared script", not both, both)
keep = [f for f in ("Main_Login.asp", "Main_Password.asp", "Captive_Portal.asp") if os.path.isfile(os.path.join(WWW, f)) and ("reaper_util.js" in rd(f) or B in rd(f))]
check("the login, first-password and guest sign-in pages are left to the password manager", not keep, keep)

# ---- 2. one text
for f in ("Reaper_WiFiSetup.asp", "Reaper_ModeSetup.asp"):
    t = rd(f)
    check("%s: its copy equals the shared guard and sits in the head" % f, block(t) == g and 0 < t.find(B) < t.lower().find("</head>"))
check("the guard is ASCII, holds no script end tag and no template character (it is copied into pages)",
      all(ord(c) < 128 for c in g) and "</script" not in g and "`" not in g and "<%" not in g and "<#" not in g)

# ---- 3. behaviour
if NODE and g:
    js = r'''
var FOCUS=null, OBS=null, ALL=[];
function mk(type, ro){ var e={tagName:'INPUT',nodeType:1,type:type,readOnly:!!ro,attrs:{},_h:{},
  getAttribute:function(k){return (k in this.attrs)?this.attrs[k]:null;}, setAttribute:function(k,v){this.attrs[k]=''+v;},
  addEventListener:function(n,f){(this._h[n]=this._h[n]||[]).push(f);}, fire:function(n){(this._h[n]||[]).forEach(function(f){f({});});},
  getElementsByTagName:function(){return [];}}; return e; }
var document={documentElement:{}, get activeElement(){return FOCUS;}, getElementsByTagName:function(t){return ALL;}, addEventListener:function(){}};
var window={document:document,MutationObserver:function(cb){OBS=cb;this.observe=function(el,o){window.opts=o;};}};
var MutationObserver=window.MutationObserver;
function add(e){ALL.push(e);OBS([{type:'childList',addedNodes:[e]}]);return e;}
function st(e){return (e.readOnly?'locked':'open')+(e.__rpAfg?'*':'');}
var t0=mk('text'), chk=mk('checkbox'), user=mk('text'), num=mk('number'), pw=mk('password'), after=mk('text'), ro=mk('password',true), ok=mk('password');
ok.attrs['data-rp-autofill']='allow';
ALL=[t0,user,chk,num,pw,after];
'''
    js += g + r'''
var out={};
out.first=[t0,user,chk,num,pw,after].map(st);
out.attrs=[pw.attrs['aria-readonly'],pw.attrs['data-lpignore'],pw.attrs['data-1p-ignore'],pw.attrs['data-bwignore']];
out.opts=window.opts;
FOCUS=pw;pw.fire('focus');out.entered=st(pw);pw.fire('blur');FOCUS=null;out.left=st(pw);
user.fire('pointerdown');out.touched=st(user);user.fire('blur');user.fire('touchstart');out.touch2=st(user);user.fire('blur');
/* a box the page made read-only: not ours, entering it does not open it */
add(ro);ro.fire('focus');out.pageRo=st(ro);
/* a marked box */
add(ok);out.marked=st(ok);
/* boxes added later: a text box and then a password box */
var u2=add(mk('email'));out.u2before=st(u2);var p2=add(mk('password'));out.added=[st(u2),st(p2)];
/* a text box that becomes a password box */
var late=mk('text');ALL.push(late);OBS([{type:'childList',addedNodes:[{nodeType:1,tagName:'DIV',getElementsByTagName:function(){return [late];}}]}]);out.lateText=st(late);
late.type='password';OBS([{type:'attributes',addedNodes:[]}]);out.lateNow=st(late);
/* shown as text by a "show" switch: it stays guarded */
pw.type='text';OBS([{type:'attributes',addedNodes:[]}]);out.shown=st(pw);
/* a box that has the focus when it is found is open */
var f=mk('password');FOCUS=f;add(f);out.focused=st(f);FOCUS=null;
/* something that adds no input does not rescan (no error either) */
OBS([{type:'childList',addedNodes:[{nodeType:3},{nodeType:1,tagName:'P',getElementsByTagName:function(){return [];}}]}]);
out.twice=(typeof window.ReaperAutofillGuard.scan==='function');
console.log(JSON.stringify(out));
'''
    td = tempfile.mkdtemp(prefix="afg_")
    open(os.path.join(td, "g.js"), "w", encoding="utf-8", newline="\n").write(js)
    r = subprocess.run([NODE, os.path.join(td, "g.js")], capture_output=True, text=True, timeout=60)
    shutil.rmtree(td, ignore_errors=True)
    try: o = json.loads(r.stdout)
    except ValueError: o = None
    check("run: the guard runs under node", o is not None, (r.stdout[-200:], r.stderr[-800:]))
    if o:
        check("the password box and the text box before it are locked; a checkbox and a number box in between are skipped; the others are untouched",
              o["first"] == ["open", "locked*", "open", "open", "locked*", "open"], o["first"])
        check("a locked box does not announce itself as read-only and tells the password managers to leave it", o["attrs"] == ["false", "true", "true", "true"], o["attrs"])
        check("the page is watched for new boxes and for a box changing its kind", o["opts"] == {"childList": True, "subtree": True, "attributes": True, "attributeFilter": ["type"]}, o["opts"])
        check("entering opens a box, leaving locks it again; a click and a touch open it before the focus", [o["entered"], o["left"], o["touched"], o["touch2"]] == ["open*", "locked*", "open*", "open*"], o)
        check("a box the page itself made read-only stays the page's", o["pageRo"] == "locked", o["pageRo"])
        check("a box marked data-rp-autofill=allow is skipped", o["marked"] == "open", o["marked"])
        check("a password box added later is locked, with the text box before it", o["u2before"] == "open" and o["added"] == ["locked*", "locked*"], (o["u2before"], o["added"]))
        check("a text box that becomes a password box is locked then", o["lateText"] == "open" and o["lateNow"] == "locked*", (o["lateText"], o["lateNow"]))
        check("a password shown as text stays guarded; a box found while it has the focus is open", o["shown"] == "locked*" and o["focused"] == "open*" and o["twice"], (o["shown"], o["focused"]))
    # a script host that is not a browser page (some tests load reaper_util.js that way): the guard does nothing, no error
    td = tempfile.mkdtemp(prefix="afg_")
    open(os.path.join(td, "b.js"), "w", encoding="utf-8", newline="\n").write("var window={},document={};\n" + g + "\nconsole.log(typeof window.ReaperAutofillGuard.scan);window.ReaperAutofillGuard.scan();")
    r = subprocess.run([NODE, os.path.join(td, "b.js")], capture_output=True, text=True, timeout=60)
    shutil.rmtree(td, ignore_errors=True)
    check("outside a browser page the guard does nothing and raises no error", r.returncode == 0 and r.stdout.strip() == "function", (r.stdout[-100:], r.stderr[-400:]))
else:
    print("note: node is not installed - the guard is checked by its text only")

print("%d check(s) failed" % len(fails) if fails else "all checks passed")
for f in fails: print("  - " + f)
sys.exit(1 if fails else 0)
