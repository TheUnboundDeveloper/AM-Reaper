#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""REAPER-ALERT-AUTOFILL (owner report, 2026-12-17): a browser's password manager must not be able to edit the Alerts tab.

WHY THIS EXISTS. The ntfy section is a text box followed by two hidden boxes, which a browser takes for a login form: it
filled them, again after every 30 s refresh of the tab. Each fill counted as typing, so Test answered "save first" with
nothing changed, and a Save stored what the browser had put in - the router's own login, as a destination's token.

WHAT IT DOES. Runs the page's Alerts script under node with stand-in elements and plays both sides: a fill of a box the
administrator is not in (no edit, put back, Test still runs, Save does not send it) and real typing in a box he is in
(an edit, sent by Save). Also checks that every value the page sets itself is the value "put back" returns to, and the
attributes that keep a fill out in the first place.

Exit 0 pass, 1 fail, 77 skipped (no router tree, or no node).
"""
import json, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
FW = os.path.join(SRC, "www", "Reaper_Firewall.asp") if SRC else ""
NODE = shutil.which("node") or shutil.which("nodejs")
if not SRC or not os.path.isfile(FW) or not NODE:
    print("SKIP: no router tree with www/Reaper_Firewall.asp, or no node"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:600] if detail != "" else ""))

fw = open(FW, encoding="utf-8").read()
a, b = fw.find("/* =================== ALERTS (REAPER-ALERTS, 2026-12-09)"), fw.find("/* =================== SECURITY REVIEW (rwatch 3h")
al = fw[a:b] if 0 < a < b else ""
m = re.search(r"^function showSaved\(.*$", fw, re.M)
check("page: the Alerts script is found", bool(al and m))
# no value of a text or hidden box is set past alVal (a select's value and the test's own lines do not count)
raw = [l.strip()[:110] for l in al.splitlines() if re.search(r"(?<![A-Za-z_.])(el|inp|\$\('al_[a-z_]+'\))\.value\s*=[^=]", l) and "f.opt" not in l and "function alVal" not in l and "inp._v" not in l]
check("page: every value the page sets itself goes through alVal", not raw, raw)

stub = r'''
var els={},FOCUS=null;
function mk(tag){var e={tag:tag,id:'',className:'',children:[],attrs:{},value:'',type:'',placeholder:'',textContent:'',title:'',_h:{},parentNode:null,readOnly:false,
  classList:{_e:null,contains:function(c){return (' '+this._e.className+' ').indexOf(' '+c+' ')>=0;},
    add:function(c){if(!this.contains(c))this._e.className=(this._e.className+' '+c).replace(/^ /,'');},
    remove:function(c){this._e.className=(' '+this._e.className+' ').replace(' '+c+' ',' ').replace(/^ | $/g,'');},
    toggle:function(c,on){if(on===undefined)on=!this.contains(c);if(on)this.add(c);else this.remove(c);return on;}},
  appendChild:function(c){c.parentNode=this;this.children.push(c);return c;},
  setAttribute:function(k,v){this.attrs[k]=''+v;},removeAttribute:function(k){delete this.attrs[k];},
  addEventListener:function(n,f){(this._h[n]=this._h[n]||[]).push(f);},
  fire:function(n){(this._h[n]||[]).forEach(function(f){f({});});}};
  e.classList._e=e;return e;}
function reg(e){if(e.id)els[e.id]=e;e.children.forEach(reg);}
function $(id){reg(root);if(!els[id])throw new Error('no element '+id);return els[id];}
var root=mk('div');
['al_chs','al_evs','al_state','al_warn','al_msg','al_save','al_first'].forEach(function(i){var e=mk('div');e.id=i;root.appendChild(e);});
['al_en','al_detail'].forEach(function(i){var w=mk('span'),t=mk('span');t.id=i;t.className='tg';w.appendChild(t);root.appendChild(w);});
var ReaperNames={refresh:function(){},byMac:function(m,d){return d;},macs:function(){return [];}};   // REAPER-ALERT-WOEXCL: the excluded devices' picker
var document={createElement:mk,get activeElement(){return FOCUS;}},window={crypto:{getRandomValues:function(a){for(var i=0;i<a.length;i++)a[i]=(i*37+11)&255;}}};
var REAPER_HTTPID='tok',rvTimer=null,rvEn=false,posts=[],AL_SRC={warden:'1',self:'1',dir:'both',dread:'1'};
function rvLoad(){}
function tgSet(el,on){el.classList.toggle('on',!!on);}
function xhr(u,cb){cb(NEXT);}
var ReaperBusy={start:function(){return function(){};},startLast:function(){return function(){};}};
function XMLHttpRequest(){this.open=function(){};this.setRequestHeader=function(){};this.send=function(b){posts.push(b);this.readyState=4;this.status=200;this.responseText=JSON.stringify(REPLY);this.onreadystatechange();};}
var NEXT=null,REPLY={ok:1};
function setTimeout(){return 1;} function clearTimeout(){}
/* the browser's side: a fill sets the value and reports it; a person first enters the box */
function fill(id,v){var e=$(id);if(e.readOnly)return 'locked';e.value=v;e.fire('input');return e.value;}
function enter(id){var e=$(id);if(FOCUS&&FOCUS!==e)FOCUS.fire('blur');FOCUS=e;e.fire('focus');}
function leave(){if(FOCUS)FOCUS.fire('blur');FOCUS=null;}
function type(id,v){enter(id);var e=$(id);if(e.readOnly)return 'locked';e.value=v;e.fire('input');return e.value;}
'''
drive = r'''
var out={};
function dparam(p){var m=/(?:^|&)d=([^&]*)/.exec(p||'');return m?decodeURIComponent(m[1]):null;}
function res(ch){var r=$('al_res_'+ch);return r.classList.contains('hidden')?'(hidden)':r.textContent;}
alBuild();
NEXT={ok:1,enable:1,detail:0,ntp:1,now:100,ev:'',evdef:'review-change',ch:'ntfy:1:1,tg:0:1,mail:0:1,hook:0:1',
  d:{ntfy_server:'push.example',ntfy_topic:1,ntfy_token:0,tg_token:0,tg_chat:'',mail_host:'',mail_port:'',mail_sec:'tls',mail_user:'',mail_pass:0,mail_from:'',mail_to:'',hook_url:0,hook_fmt:'',hook_auth:0},status:[],queue:0,waiting:0};
alLoad();
var ids=['al_ntfy_server','al_ntfy_topic','al_ntfy_token','al_mail_user','al_mail_pass'];
out.locked=ids.map(function(i){var e=$(i);return [e.readOnly,e.attrs['data-lpignore'],e.attrs['data-1p-ignore'],e.attrs['data-bwignore'],e.attrs['data-form-type'],e.attrs['aria-readonly']].join(',');});
/* 1. a fill while the boxes are locked: nothing happens */
out.fillLocked=[fill('al_ntfy_server','admin'),fill('al_ntfy_token','hunter2')];
/* 2. a fill that gets past the lock (the box is open because the administrator is in ANOTHER box) */
enter('al_ntfy_topic');$('al_ntfy_server').readOnly=false;$('al_ntfy_token').readOnly=false;
out.fillOpen=[fill('al_ntfy_server','admin'),fill('al_ntfy_token','hunter2')];
out.afterFill={dirty:alDirty,server:$('al_ntfy_server').value,token:$('al_ntfy_token').value};
leave();
var np=posts.length;REPLY={ok:1};alTest('ntfy',mk('button'));
out.test={sent:posts.length-np,body:posts[posts.length-1],res:res('ntfy')};
np=posts.length;REPLY={ok:1};alSave();out.saveAfterFill=dparam(posts[posts.length-1]);
/* 3. the refresh of the tab, then the fill again: still no edit */
alLoad();$('al_ntfy_token').readOnly=false;fill('al_ntfy_token','hunter2');
out.afterRefresh={dirty:alDirty,token:$('al_ntfy_token').value};
/* 4. real typing */
out.typed=type('al_ntfy_token','tk_real');out.typedDirty=alDirty;leave();
out.relock=$('al_ntfy_token').readOnly;
REPLY={ok:0};np=posts.length;alTest('ntfy',mk('button'));out.testDirty={sent:posts.length-np,res:res('ntfy')};
REPLY={ok:1};alSave();out.saveTyped=dparam(posts[posts.length-1]);
/* 5. a value the page set itself survives a later fill of that box */
alLoad();alGen();var gen=$('al_ntfy_topic').value;$('al_ntfy_topic').readOnly=false;fill('al_ntfy_topic','hunter2');
out.gen={len:gen.length,kept:$('al_ntfy_topic').value===gen};
alLoad();$('al_ntfy_server').readOnly=false;fill('al_ntfy_server','admin');out.serverKept=$('al_ntfy_server').value;
console.log(JSON.stringify(out));
'''
PH = set("RALR_%d" % n for n in (4, 6, 43, 46, 70, 72, 82, 86, 87, 88))
pcode = re.sub(r"<#([A-Za-z0-9_]+)#>", lambda x: x.group(1) + (" %1" if x.group(1) in PH else ""), (m.group(0) if m else "") + "\n" + al)
td = tempfile.mkdtemp(prefix="al_af_")
open(os.path.join(td, "a.js"), "w", encoding="utf-8", newline="\n").write(stub + pcode + drive)
r = subprocess.run([NODE, os.path.join(td, "a.js")], capture_output=True, timeout=60)
shutil.rmtree(td, ignore_errors=True)
try: o = json.loads(r.stdout.decode("utf-8", "replace"))
except ValueError: o = None
check("run: the Alerts script runs under node", o is not None, (r.stdout[-200:], r.stderr[-900:]))
if o:
    check("every text and hidden box starts locked and tells the password managers to leave it", o["locked"] == ["true,true,true,true,other,false"] * 5, o["locked"])
    check("a fill of a locked box does nothing", o["fillLocked"] == ["locked", "locked"], o["fillLocked"])
    check("a fill of a box the administrator is not in is put back and is no edit",
          o["fillOpen"] == ["push.example", ""] and o["afterFill"] == {"dirty": False, "server": "push.example", "token": ""}, (o["fillOpen"], o["afterFill"]))
    check("Test then runs (no 'save first')", o["test"]["sent"] == 1 and "action=test&ch=ntfy" in (o["test"]["body"] or ""), o["test"])
    check("a Save then sends nothing the browser put in", "admin" not in (o["saveAfterFill"] or "") and "hunter2" not in (o["saveAfterFill"] or "") and "server=push.example" in (o["saveAfterFill"] or ""), o["saveAfterFill"])
    check("the same after the tab's refresh", o["afterRefresh"] == {"dirty": False, "token": ""}, o["afterRefresh"])
    check("typing in a box is an edit, and the box locks again when left", o["typed"] == "tk_real" and o["typedDirty"] is True and o["relock"] is True, (o["typed"], o["typedDirty"], o["relock"]))
    check("an unsaved edit still asks for a save before Test", o["testDirty"]["sent"] == 0 and o["testDirty"]["res"] != "(hidden)", o["testDirty"])
    check("and Save sends what was typed", "token=tk_real" in (o["saveTyped"] or ""), o["saveTyped"])
    check("a topic the page made and a saved server name are what a later fill is put back to", o["gen"] == {"len": 32, "kept": True} and o["serverKept"] == "push.example", (o["gen"], o["serverKept"]))
print("%d check(s) failed" % len(fails) if fails else "all checks passed")
for f in fails: print("  - " + f)
sys.exit(1 if fails else 0)
