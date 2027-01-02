#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""REAPER-ALERT-EDITGATE (owner, 2026-12-18): an Alerts section cannot be changed until its Edit switch is on.

WHY THIS EXISTS. After REAPER-ALERT-AUTOFILL (read-only until the administrator is in a box) a password manager still
filled the Alerts boxes once a box was entered, and that kept getting in the way of Save. The owner's fix: every box and
button that changes a destination is locked (disabled - a password manager never fills a disabled box) until that
section's Edit switch is on. The switch is a gate, never a setting: it is not saved, it is no edit, it is off whenever the
tab is built and goes off after every Save. Also: Save sends only what the page set or the administrator typed, so a fill
that came without an input event never leaves the page.

WHAT IT DOES. Runs the page's Alerts script under node with stand-in elements and checks the lock at start, the switch
(click and keyboard), that the switch is never sent, a silent fill, typing through the gate, and the lock after Save.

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
check("page: the lock and the Edit switch are there", "function alLock(ch,lock){" in al and "function alEdSw(ch,name){" in al)
check("page: the Edit switch uses the translated word Edit", al.count("`<#RLAN_33#>`") >= 2)
check("page: a locked box or button is dimmed", re.search(r"\.alch \.fld:disabled,\.alch \.btn:disabled\{opacity:", fw) is not None)
# the gate must not add a setting: the save request carries exactly the fields it carried before
sv = re.search(r"alpost\('action=save[^;]*", al)
check("page: the save request has no new field (xo: the excluded devices, 2026-12-22; xl: kept out of the firewall log too, 2026-12-31)", bool(sv) and re.findall(r"&([a-z]+)=", sv.group(0)) == ["enable", "detail", "ev", "ch", "xo", "xl", "d"], sv.group(0) if sv else "")

stub = r'''
var els={},FOCUS=null;
function mk(tag){var e={tag:tag,id:'',className:'',children:[],attrs:{},value:'',type:'',placeholder:'',textContent:'',title:'',_h:{},parentNode:null,readOnly:false,disabled:false,
  classList:{_e:null,contains:function(c){return (' '+this._e.className+' ').indexOf(' '+c+' ')>=0;},
    add:function(c){if(!this.contains(c))this._e.className=(this._e.className+' '+c).replace(/^ /,'');},
    remove:function(c){this._e.className=(' '+this._e.className+' ').replace(' '+c+' ',' ').replace(/^ | $/g,'');},
    toggle:function(c,on){if(on===undefined)on=!this.contains(c);if(on)this.add(c);else this.remove(c);return on;}},
  appendChild:function(c){c.parentNode=this;this.children.push(c);return c;},
  setAttribute:function(k,v){this.attrs[k]=''+v;},removeAttribute:function(k){delete this.attrs[k];},
  addEventListener:function(n,f){(this._h[n]=this._h[n]||[]).push(f);},
  blur:function(){if(FOCUS===this){FOCUS=null;this.fire('blur');}},
  fire:function(n,ev){(this._h[n]||[]).forEach(function(f){f(ev||{});});}};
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
/* the browser's side: nothing reaches a disabled box; a person first enters the box */
function fill(id,v){var e=$(id);if(e.disabled||e.readOnly)return 'locked';e.value=v;e.fire('input');return e.value;}
function enter(id){var e=$(id);if(e.disabled)return false;if(FOCUS&&FOCUS!==e)FOCUS.fire('blur');FOCUS=e;e.fire('focus');return true;}
function leave(){if(FOCUS)FOCUS.fire('blur');FOCUS=null;}
function type(id,v){if(!enter(id))return 'locked';var e=$(id);if(e.readOnly)return 'locked';e.value=v;e.fire('input');return e.value;}
'''
drive = r'''
var out={},CHS=['ntfy','tg','mail','hook'];
function dparam(p,k){var m=new RegExp('(?:^|&)'+k+'=([^&]*)').exec(p||'');return m?decodeURIComponent(m[1]):null;}
function locks(){var o={};CHS.forEach(function(c){o[c]=[alLk[c].length,alLk[c].filter(function(e){return e.disabled;}).length,$('al_ed_'+c).classList.contains('on'),$('al_ed_'+c).attrs['aria-checked']];});return o;}
function testBtn(c){return $('al_res_'+c).parentNode.children[0];}
function click(c){$('al_ed_'+c).parentNode.fire('click');}
alBuild();
NEXT={ok:1,enable:1,detail:0,ntp:1,now:100,ev:'',evdef:'review-change',ch:'ntfy:1:2,tg:0:1,mail:0:1,hook:0:1',
  d:{ntfy_server:'push.example',ntfy_topic:1,ntfy_token:0,tg_token:0,tg_chat:'',mail_host:'',mail_port:'',mail_sec:'tls',mail_user:'',mail_pass:0,mail_from:'',mail_to:'',hook_url:0,hook_fmt:'',hook_auth:0},status:[],queue:0,waiting:0};
alLoad();
/* 1. at start every section is locked; Test and the destination switch are not part of the lock */
out.start=locks();
out.testFree=CHS.map(function(c){return testBtn(c).disabled;});
out.swFree=alLk.ntfy.indexOf($('al_on_ntfy'))<0&&alLk.ntfy.indexOf(testBtn('ntfy'))<0;
out.fillLocked=[fill('al_ntfy_server','admin'),fill('al_ntfy_token','hunter2'),type('al_mail_pass','hunter2')];
out.lockedVals=[$('al_ntfy_server').value,$('al_ntfy_token').value,$('al_mail_pass').value];
/* 2. Edit on for ntfy only: unlocked there, no edit made */
click('ntfy');
out.open=locks();out.openDirty=alDirty;
/* 3. a fill without an input event (the box is open): Save sends the saved value, and the box shows it again */
$('al_ntfy_server').value='admin';$('al_ntfy_token').value='hunter2';
var np=posts.length;REPLY={ok:1};alSave();
var body=posts[posts.length-1];
out.silent={sent:posts.length-np,d:dparam(body,'d'),ch:dparam(body,'ch'),keys:(body.match(/(?:^|&)([a-z]+)=/g)||[]).join(''),server:$('al_ntfy_server').value,token:$('al_ntfy_token').value};
out.afterSave=locks();
/* 4. the switch is never saved and is no edit: on and off again, nothing to save, Test runs */
click('tg');click('tg');
out.flipDirty=alDirty;
np=posts.length;REPLY={ok:1};alTest('ntfy',testBtn('ntfy'));out.testSent=posts.length-np;
/* 5. keyboard: Space works the switch */
$('al_ed_mail').fire('keydown',{key:' ',preventDefault:function(){}});
out.kbd=$('al_ed_mail').classList.contains('on')&&!$('al_mail_user').disabled;
click('mail');
/* 6. typing through the gate, then Edit off before Save: the box locks (focus leaves it), the edit is kept for Save */
click('ntfy');
out.typed=type('al_ntfy_token','tk_real');out.typedDirty=alDirty;
click('ntfy');
out.offKeep={focus:FOCUS===null,disabled:$('al_ntfy_token').disabled,value:$('al_ntfy_token').value,dirty:alDirty};
REPLY={ok:1};alSave();out.saveTyped=dparam(posts[posts.length-1],'d');
out.end=locks();
/* 7. a failed Save leaves the sections as they were */
click('ntfy');type('al_ntfy_server','push2.example');leave();
REPLY={ok:0,ek:'bad'};alSave();out.failOpen=!$('al_ntfy_server').disabled&&$('al_ed_ntfy').classList.contains('on');
console.log(JSON.stringify(out));
'''
PH = set("RALR_%d" % n for n in (4, 6, 43, 46, 70, 72, 82, 86, 87, 88))
pcode = re.sub(r"<#([A-Za-z0-9_]+)#>", lambda x: x.group(1) + (" %1" if x.group(1) in PH else ""), (m.group(0) if m else "") + "\n" + al)
td = tempfile.mkdtemp(prefix="al_eg_")
open(os.path.join(td, "a.js"), "w", encoding="utf-8", newline="\n").write(stub + pcode + drive)
r = subprocess.run([NODE, os.path.join(td, "a.js")], capture_output=True, timeout=60)
shutil.rmtree(td, ignore_errors=True)
try: o = json.loads(r.stdout.decode("utf-8", "replace"))
except ValueError: o = None
check("run: the Alerts script runs under node", o is not None, (r.stdout[-200:], r.stderr[-900:]))
if o:
    want = {"ntfy": 8, "tg": 6, "mail": 10, "hook": 7}	# boxes + Generate / Find chat ID / Clear buttons + severity + Clear all
    check("every section starts locked, its Edit switch off",
          all(o["start"][c] == [want[c], want[c], False, "false"] for c in want), o["start"])
    check("Test and the destination's own switch stay usable", o["testFree"] == [False] * 4 and o["swFree"] is True, (o["testFree"], o["swFree"]))
    check("nothing gets into a locked box, neither a fill nor typing", o["fillLocked"] == ["locked"] * 3 and o["lockedVals"] == ["push.example", "", ""], (o["fillLocked"], o["lockedVals"]))
    check("Edit on unlocks that section only and is no edit",
          o["open"]["ntfy"] == [8, 0, True, "true"] and all(o["open"][c][1] == want[c] for c in ("tg", "mail", "hook")) and o["openDirty"] is False, (o["open"], o["openDirty"]))
    s = o["silent"]
    check("a fill without an input event is not saved, and the box shows the saved value again",
          s["sent"] == 1 and "admin" not in (s["d"] or "") and "hunter2" not in (s["d"] or "") and "server=push.example" in (s["d"] or "")
          and s["server"] == "push.example" and s["token"] == "", s)
    check("the Edit switch is not sent: the destinations keep their saved state and the request has no new field",
          s["ch"] == "ntfy:1:2,tg:0:1,mail:0:1,hook:0:1" and s["keys"] == "action=&enable=&detail=&ev=&ch=&xo=&xl=&d=", s)
    check("after a Save every section is locked again", all(o["afterSave"][c] == [want[c], want[c], False, "false"] for c in want), o["afterSave"])
    check("turning Edit on and off needs no Save: Test still runs", o["flipDirty"] is False and o["testSent"] == 1, (o["flipDirty"], o["testSent"]))
    check("Space works the Edit switch", o["kbd"] is True)
    check("typing through the gate is an edit", o["typed"] == "tk_real" and o["typedDirty"] is True, (o["typed"], o["typedDirty"]))
    check("Edit off locks the box and leaves it, and keeps the edit for Save",
          o["offKeep"] == {"focus": True, "disabled": True, "value": "tk_real", "dirty": True}, o["offKeep"])
    check("and Save sends it, then locks everything", "token=tk_real" in (o["saveTyped"] or "") and all(o["end"][c][1] == want[c] and o["end"][c][2] is False for c in want), (o["saveTyped"], o["end"]))
    check("a refused Save leaves the open section open", o["failOpen"] is True)
print("%d check(s) failed" % len(fails) if fails else "all checks passed")
for f in fails: print("  - " + f)
sys.exit(1 if fails else 0)
