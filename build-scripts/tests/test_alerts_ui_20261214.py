#!/usr/bin/env python3
"""Alerts tab: where its messages show, how long, and a Clear all button per destination (2026-12-14, tag
REAPER-ALERT-UI in www/Reaper_Firewall.asp).

WHY. Three requests from the owner's review of the Alerts tab:
  1. a Save refusal about one destination ("Telegram is switched on but not filled in", "the server of ntfy was
     changed", a value the router does not store) was shown beside Save at the bottom of the Events card, far from
     the destination it is about;
  2. removing an alert method meant clearing its boxes one by one;
  3. the result line beside Test / Find chat ID never cleared, and the Save line cleared after 4 s.

WHAT CHANGED (the owner's choices, 2026-12-14).
  1. A refusal that names a destination (the router's "need" / "kept" / "short", its "line N", or a value the
     browser refuses) is shown on that destination's result line, beside Test; the Save line says "Not saved: <the
     destination>". A refusal about the whole tab stays beside Save. The next Save takes the old refusal away.
  2. "Clear all" in every destination's section: empties the boxes, marks its saved secrets for removal (as Clear
     does), puts its choices and minimum severity back to the first, switches the destination off. Nothing changes on
     the router before Save. Telegram: a waiting pairing code is dropped. The text is the stock "Clear all"
     (weekSche_Clear_All), already in all 25 packs - no new pack line.
  3. The Save, Test and Find chat ID messages clear after 15 s. A pairing code (and its "no message yet" line) stays
     as long as the code is valid (10 minutes); "..." stays while a test runs. The "Last error" line in a section's
     header is the destination's state and stays. The shared showSaved() takes an optional time (other tabs: 4 s as
     before) and a newer message is no longer hidden by an older one's timer.

WHAT IT DOES. Reads the page, runs its Alerts script under node with stand-ins for the page's elements, the router's
replies and the timers (they fire only when the test says so). Reads the 25 language packs and the dictionary prune
list. Reads the guide (section 4.1.1c).
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router). node is
optional: without it only the text checks run, with a note."""
import json, os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
FW = os.path.join(SRC, "www", "Reaper_Firewall.asp") if SRC else ""
if not SRC or not os.path.isfile(FW):
    skip("no router tree with www/Reaper_Firewall.asp (argv[1] or REAPER_ROUTER_SRC)")
NODE = shutil.which("node") or shutil.which("nodejs")
HERE = os.path.dirname(os.path.abspath(__file__))
GUIDE = os.path.normpath(os.path.join(HERE, "..", "..", "docs", "REAPER-GUIDE.md"))

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:700] if detail != "" else ""))
def note(msg):
    print("note: " + msg)

fw = open(FW, encoding="latin1").read()
js0 = fw.find("/* =================== ALERTS (REAPER-ALERTS, 2026-12-09) =================== */")
js1 = fw.find("/* =================== SECURITY REVIEW (rwatch 3h, 2026-10-19) =================== */")
al = fw[js0:js1] if 0 < js0 < js1 else ""
m = re.search(r"^function showSaved\(.*$", fw, re.M)
ss = m.group(0) if m else ""

# ================================================================================== 1  the source text
check("page: the Alerts script is found between its banners", bool(al))
check("page: showSaved takes an optional time (4 s when none is given, as the other tabs had it) and stops the older timer",
      ss.startswith("function showSaved(el,ok,msg,ms){") and "clearTimeout(el._svT);el._svT=setTimeout(" in ss and "ms||4000)" in ss, ss[:200])
check("page: the Clear all text is the stock key weekSche_Clear_All", "clrall:`<#weekSche_Clear_All#>`" in al)
check("page: every destination section gets a Clear all button (al_clrall_<ch>) beside Test",
      "tb.id='al_clrall_'+c.ch;tb.onclick=function(){alClrAll(c);};act.appendChild(tb);" in al)
check("page: the Alerts messages last 15 s (AL_MSG_MS), the Save line uses it",
      "AL_MSG_MS=15000" in al and "showSaved(m,true,AL_T.savedok,AL_MSG_MS)" in al and al.count("showSaved(") == 3, al.count("showSaved("))
check("page: a test that is still running keeps its '...' (no timer); a pairing code lives as long as the code",
      al.count("' ...',0)") == 2 and al.count(",alCodeLeft())") == 2)
check("page: the header state line (alStatus) has no timer of its own",
      "setTimeout" not in (al[al.find("function alStatus("):al.find("function alLoad(")] if "function alStatus(" in al else "x"))

# ================================================================================== 2  the packs and the prune list
wdir = os.path.join(SRC, "www")
packs = sorted(f for f in os.listdir(wdir) if re.match(r"^[A-Z]{2}\.dict$", f))
bad = []
for pk in packs:
    t = open(os.path.join(wdir, pk), "rb").read().decode("utf-8", "replace")
    mm = re.search(r"^weekSche_Clear_All=(.*)$", t, re.M)
    if not mm or not mm.group(1).strip() or "`" in mm.group(1) or "${" in mm.group(1):
        bad.append(pk)
check("packs: weekSche_Clear_All has a text in all 25 packs, with no backtick or ${ (the page puts it in a template string)",
      len(packs) == 25 and not bad, (len(packs), bad))
pl = os.path.join(SRC, "tools", "reaper_dict_prune.txt")
plist = open(pl, encoding="latin1").read().split() if os.path.isfile(pl) else None
check("packs: the dictionary prune does not drop weekSche_Clear_All from the shipped packs",
      plist is not None and "weekSche_Clear_All" not in plist, "no prune list" if plist is None else "listed")

# ================================================================================== 3  the guide
if os.path.isfile(GUIDE):
    g = open(GUIDE, encoding="utf-8").read()
    i, j = g.find("#### 4.1.1c Alerts"), g.find("#### 4.1.2 ")
    sec = g[i:j] if 0 <= i < j else ""
    check("guide 4.1.1c: Clear all, where a Save refusal shows and the 15 s are described",
          "Clear all" in sec and "15 seconds" in sec and "Last error" in sec)
else:
    note("no guide beside the tests (%s) - its part is left out" % GUIDE)

# ================================================================================== 4  the script, run
PH = set("RALR_%d" % n for n in (4, 6, 43, 46, 70, 72, 82, 86, 87, 88))     # the strings with a %1
if NODE and al and ss:
    stub = r'''
var els={};
function mk(tag){var e={tag:tag,id:'',className:'',children:[],attrs:{},value:'',type:'',placeholder:'',textContent:'',title:'',_h:{},parentNode:null,
  classList:{_e:null,contains:function(c){return (' '+this._e.className+' ').indexOf(' '+c+' ')>=0;},
    add:function(c){if(!this.contains(c))this._e.className=(this._e.className+' '+c).replace(/^ /,'');},
    remove:function(c){this._e.className=(' '+this._e.className+' ').replace(' '+c+' ',' ').replace(/^ | $/g,'');},
    toggle:function(c,on){if(on===undefined)on=!this.contains(c);if(on)this.add(c);else this.remove(c);return on;}},
  appendChild:function(c){c.parentNode=this;this.children.push(c);return c;},
  setAttribute:function(k,v){this.attrs[k]=''+v;},removeAttribute:function(k){delete this.attrs[k];if(k==='title')this.title='';},
  addEventListener:function(n,f){(this._h[n]=this._h[n]||[]).push(f);},
  fire:function(n,ev){(this._h[n]||[]).forEach(function(f){f(ev||{});});}};
  e.classList._e=e;return e;}
function reg(e){if(e.id)els[e.id]=e;e.children.forEach(reg);}
function $(id){reg(root);if(!els[id])throw new Error('no element '+id);return els[id];}
var root=mk('div');
['al_chs','al_evs','al_state','al_warn','al_msg','al_save','al_first'].forEach(function(i){var e=mk('div');e.id=i;root.appendChild(e);});
['al_en','al_detail'].forEach(function(i){var w=mk('span'),t=mk('span');t.id=i;t.className='tg';w.appendChild(t);root.appendChild(w);});
var ReaperNames={refresh:function(){},byMac:function(m,d){return d;},macs:function(){return [];}};   // REAPER-ALERT-WOEXCL: the excluded devices' picker
var document={createElement:mk},window={crypto:{getRandomValues:function(a){for(var i=0;i<a.length;i++)a[i]=(i*37+11)&255;}}};
var REAPER_HTTPID='tok',rvTimer=null,rvEn=false,posts=[],gets=[],AL_SRC={warden:'1',self:'1',dir:'both',dread:'1'};
function rvLoad(){}
function tgSet(el,on){el.classList.toggle('on',!!on);}
function xhr(u,cb){gets.push(u);cb(NEXT);}
var ReaperBusy={start:function(){return function(){};},startLast:function(){return function(){};}};
function XMLHttpRequest(){this.open=function(m,u){this.u=u;};this.setRequestHeader=function(){};this.send=function(b){posts.push(b);this.readyState=4;this.status=200;this.responseText=JSON.stringify(REPLY);this.onreadystatechange();};}
var NEXT=null,REPLY={ok:1};
/* timers fire only when the test says so */
var T=[],tid=0;
function setTimeout(f,ms){T.push({id:++tid,f:f,ms:ms,live:true});return tid;}
function clearTimeout(id){T.forEach(function(t){if(t.id===id)t.live=false;});}
function live(){return T.filter(function(t){return t.live;}).map(function(t){return t.ms;});}
function fire(){T.forEach(function(t){if(t.live){t.live=false;t.f();}});}
'''
    pcode = re.sub(r"<#([A-Za-z0-9_]+)#>", lambda m: m.group(1) + (" %1" if m.group(1) in PH else ""), ss + "\n" + al)
    drive = r'''
var out={};
function res(ch){var r=$('al_res_'+ch);return r.classList.contains('hidden')?'(hidden)':r.textContent+(r.className.indexOf('err')>=0?' [err]':'');}
function msg(){var r=$('al_msg');return r.classList.contains('hidden')?'(hidden)':r.textContent+(r.className.indexOf('err')>=0?' [err]':'');}
function dparam(p){var m=/(?:^|&)d=([^&]*)/.exec(p||'');return m?decodeURIComponent(m[1]):null;}
alBuild();
var STATE={ok:1,enable:1,detail:0,ntp:1,now:100,ev:'',evdef:'review-change,login-lock',ch:'ntfy:1:3,tg:1:2,mail:1:1,hook:0:1',
  d:{ntfy_server:'push.example',ntfy_topic:1,ntfy_token:1,tg_token:1,tg_chat:'-5',mail_host:'smtp.example',mail_port:'587',mail_sec:'starttls',mail_user:'a b',mail_pass:1,mail_from:'a@b.example',mail_to:'c@d.example',hook_url:0,hook_fmt:'',hook_auth:0},
  status:[{ch:'ntfy',ok:50,err:0,why:''},{ch:'mail',ok:0,err:60,why:'curl 67'}],queue:0,waiting:0};
function reload(){alDirty=false;NEXT=STATE;alLoad();}
reload();
out.btns=AL_CH.map(function(c){var b=$('al_clrall_'+c.ch);return b.textContent+'|'+b.type+'|'+(b.parentNode===$('al_res_'+c.ch).parentNode);});

/* ---- 2. Clear all ---- */
$('al_ntfy_topic').value='typed-but-not-saved';
var np0=posts.length;alClrAll(AL_CH[0]);out.clrPosted=posts.length-np0;
var c=alCollect();
out.clr={dirty:alDirty,on:alOn('al_on_ntfy'),min:$('al_min_ntfy').value,server:$('al_ntfy_server').value,topic:$('al_ntfy_topic').value,
  marked:[!!alClr.ntfy_topic,!!alClr.ntfy_token],clrBtns:[$('al_ntfy_topic_clr').classList.contains('hidden'),$('al_ntfy_token_clr').classList.contains('hidden')],
  ph:$('al_ntfy_topic').placeholder,type:$('al_ntfy_topic').type,d:c.d,ch:c.ch,lc:c.lc};
var np=posts.length;
REPLY={ok:1,changed:1};alSave();
out.clrSave={posted:posts.length-np,d:dparam(posts[posts.length-1])};
reload();
alClrAll(AL_CH[2]);c=alCollect();
out.clrMail={sec:$('al_mail_sec').value,host:$('al_mail_host').value,to:$('al_mail_to').value,on:alOn('al_on_mail'),hasMail:/(^|\n)mail /.test(c.d),pass:!!alClr.mail_pass};
reload();
alPair(mk('button'));var code=alCode;out.codeShown=res('tg');
alClrAll(AL_CH[1]);
out.clrTg={code:alCode,res:res('tg'),chat:$('al_tg_chat').value,tok:!!alClr.tg_token,on:alOn('al_on_tg'),ntfyOn:alOn('al_on_ntfy')};
reload();
out.reloaded={ntfyOn:alOn('al_on_ntfy'),clr:Object.keys(alClr).length,tgOn:alOn('al_on_tg')};

/* ---- 1. where a Save refusal shows ---- */
REPLY={ok:0,ek:'need',ch:'tg'};alSave();out.need={msg:msg(),tg:res('tg'),ntfy:res('ntfy')};
REPLY={ok:1,changed:0};alSave();out.needGone={msg:msg(),tg:res('tg')};
REPLY={ok:0,ek:'kept',ch:'mail'};alSave();out.kept={msg:msg(),mail:res('mail')};
REPLY={ok:0,ek:'short',ch:'ntfy'};alSave();out.short={msg:msg(),ntfy:res('ntfy'),mail:res('mail')};
c=alCollect();out.lc=c.lc;
REPLY={ok:0,ek:'line',line:3};alSave();out.line3={msg:msg(),mail:res('mail'),ntfy:res('ntfy')};
REPLY={ok:0,ek:'line',line:1};alSave();out.line1={msg:msg(),ntfy:res('ntfy'),mail:res('mail')};
REPLY={ok:0,ek:'line',line:7};alSave();out.line7={msg:msg(),ntfy:res('ntfy')};
REPLY={ok:0,ek:'bad'};alSave();out.bad={msg:msg(),all:AL_CH.map(function(x){return res(x.ch);})};
REPLY={ok:0,ek:'need',ch:'zz<b>'};alSave();out.unknown={msg:msg(),all:AL_CH.map(function(x){return res(x.ch);})};
REPLY=null;alSave();out.noreply={msg:msg()};
/* typed: the value and the page's record of it (_v); a value without that record is a fill (REAPER-ALERT-EDITGATE, 2026-12-18) */
np=posts.length;$('al_mail_user').value=$('al_mail_user')._v='café';alSave();
out.local={posted:posts.length-np,msg:msg(),mail:res('mail')};$('al_mail_user').value=$('al_mail_user')._v='a b';
/* a Test result after a refusal in the same section is not taken away by the next Save */
REPLY={ok:0,ek:'need',ch:'tg'};alSave();alDirty=false;REPLY={ok:1};alTest('tg',mk('button'));
REPLY={ok:1,changed:0};alSave();out.testKept=res('tg');

/* ---- 3. the 15 seconds ---- */
reload();T=[];
REPLY={ok:1};alTest('ntfy',mk('button'));out.testT={res:res('ntfy'),live:live()};
fire();out.testFired=res('ntfy');
T=[];REPLY={ok:1,changed:1};alSave();alSave();out.saveT={msg:msg(),live:live()};
fire();out.saveFired=msg();
T=[];REPLY={ok:0,ek:'need',ch:'tg'};alSave();out.refT=live();fire();out.refFired={msg:msg(),tg:res('tg')};
/* "..." while the router works on a test: no timer */
T=[];REPLY={ok:1,pending:'42'};alTest('mail',mk('button'));out.pend={res:res('mail'),live:live()};
/* the pairing code */
T=[];alDirty=false;alCode='';alPair(mk('button'));var lv=live();out.pairT={res:res('tg'),n:lv.length,ms:lv[0]};
T=[];REPLY={ok:0,why:'none'};alPair(mk('button'));lv=live();out.noneT={n:lv.length,ms:lv[0],res:res('tg')};
/* the header state line stays */
fire();out.header=$('al_st_mail').textContent+'|'+$('al_st_mail').className;
/* a newer line is not cleared by the older line's timer */
T=[];alRes('ntfy',true,'one');var first=T[T.length-1];alRes('ntfy',false,'two');out.older={firstLive:first.live,res:res('ntfy')};
console.log(JSON.stringify(out));
'''
    td = tempfile.mkdtemp(prefix="al_ui_")
    jsf = os.path.join(td, "al.js")
    with open(jsf, "w", encoding="utf-8", errors="surrogateescape", newline="\n") as f:
        f.write(stub + pcode.encode("latin1").decode("utf-8", "surrogateescape") + drive)
    r = subprocess.run([NODE, jsf], capture_output=True, timeout=60)
    shutil.rmtree(td, ignore_errors=True)
    try: o = json.loads(r.stdout.decode("utf-8", "replace"))
    except ValueError: o = None
    check("run: the Alerts script runs under node", o is not None, (r.stdout[-300:], r.stderr[-900:]))
    if o:
        check("Clear all: every section has the button, with the stock text, beside Test and its result line",
              o["btns"] == ["weekSche_Clear_All|button|true"] * 4, o["btns"])
        k = o["clr"]
        check("Clear all (ntfy): the boxes are empty (a typed value too), the saved topic and token are marked for removal, their Clear "
              "buttons go, the placeholder is back, the destination is off with the default minimum, the form is marked changed",
              k["dirty"] and not k["on"] and k["min"] == "1" and k["server"] == "" and k["topic"] == "" and k["marked"] == [True, True]
              and k["clrBtns"] == [True, True] and k["ph"] == "" and k["type"] == "password", k)
        check("Clear all (ntfy): what Save would send has no ntfy line and ntfy off; the other destinations are as they were (saved secrets kept with *)",
              not re.search(r"(^|\n)ntfy ", k["d"]) and k["ch"].startswith("ntfy:0:1,tg:1:2,mail:1:1") and "tg token=* chat=-5" in k["d"]
              and "mail " in k["d"] and "pass=*" in k["d"] and k["lc"] == ["tg", "mail"], k)
        check("Clear all: nothing is sent to the router by the button; Save then sends the destinations without it",
              o["clrPosted"] == 0 and o["clrSave"]["posted"] == 1 and o["clrSave"]["d"] is not None
              and not re.search(r"(^|\n)ntfy ", o["clrSave"]["d"]), o["clrSave"])
        cm = o["clrMail"]
        check("Clear all (Email): the security choice is back to the first, boxes empty, the saved password marked, off, no mail line",
              cm == {"sec": "tls", "host": "", "to": "", "on": False, "hasMail": False, "pass": True}, cm)
        ct = o["clrTg"]
        check("Clear all (Telegram): a waiting pairing code is dropped and its line hidden; the chat box is empty, the token marked; other destinations untouched",
              o["codeShown"].startswith("RALR_87 ") and ct == {"code": "", "res": "(hidden)", "chat": "", "tok": True, "on": False, "ntfyOn": True}, (o["codeShown"], ct))
        check("Clear all: reloading the page (no Save) brings the saved settings back",
              o["reloaded"] == {"ntfyOn": True, "clr": 0, "tgOn": True}, o["reloaded"])

        check("place: 'need' for Telegram shows its reason on the Telegram line; the Save line names Telegram; the other sections are untouched",
              o["need"] == {"msg": "RALR_70 Telegram [err]", "tg": "RALR_70 RALR_72 Telegram [err]", "ntfy": "(hidden)"}, o["need"])
        check("place: the next Save takes the old refusal away", o["needGone"] == {"msg": "RALR_69", "tg": "(hidden)"}, o["needGone"])
        check("place: 'kept' goes to the destination the router names (Email)",
              o["kept"] == {"msg": "RALR_70 RALR_9 [err]", "mail": "RALR_70 RALR_86 RALR_9 [err]"}, o["kept"])
        check("place: 'short' goes to ntfy, and the Email refusal before it is gone",
              o["short"] == {"msg": "RALR_70 ntfy [err]", "ntfy": "RALR_70 RALR_90 [err]", "mail": "(hidden)"}, o["short"])
        check("place: the router's 'line N' (from 1) goes to the destination of that line; a number past the lines stays beside Save",
              o["lc"] == ["ntfy", "tg", "mail"] and o["line3"] == {"msg": "RALR_70 RALR_9 [err]", "mail": "RALR_70 RALR_71 [err]", "ntfy": "(hidden)"}
              and o["line1"] == {"msg": "RALR_70 ntfy [err]", "ntfy": "RALR_70 RALR_71 [err]", "mail": "(hidden)"}
              and o["line7"] == {"msg": "RALR_70 RALR_71 [err]", "ntfy": "(hidden)"}, (o["lc"], o["line3"], o["line1"], o["line7"]))
        check("place: a refusal about the whole tab ('bad', no reply) stays beside Save and touches no section",
              o["bad"] == {"msg": "RALR_70 RALR_71 [err]", "all": ["(hidden)"] * 4} and o["noreply"] == {"msg": "RALR_70 RALR_73 [err]"}, (o["bad"], o["noreply"]))
        check("place: a destination name the page does not know is never used as an element id - the message stays beside Save, as text",
              o["unknown"] == {"msg": "RALR_70 RALR_72 zz<b> [err]", "all": ["(hidden)"] * 4}, o["unknown"])
        check("place: a value the router does not store is refused in the browser, on the line of its destination; nothing is sent",
              o["local"] == {"posted": 0, "msg": "RALR_70 RALR_9 [err]", "mail": "RALR_70 RALR_71 (RALR_9) [err]"}, o["local"])
        check("place: a Test result that replaced a refusal stays when the next Save goes through", o["testKept"] == "RALR_42", o["testKept"])

        check("15 s: a Test result has one 15 s timer, and it hides the line",
              o["testT"] == {"res": "RALR_42", "live": [15000]} and o["testFired"] == "(hidden)", (o["testT"], o["testFired"]))
        check("15 s: the Save line shows 15 s; two Saves leave one timer (the older one stopped); then it is hidden",
              o["saveT"] == {"msg": "RALR_69", "live": [15000]} and o["saveFired"] == "(hidden)", (o["saveT"], o["saveFired"]))
        check("15 s: a refusal in a section and its Save line both go after 15 s",
              o["refT"] == [15000, 15000] and o["refFired"] == {"msg": "(hidden)", "tg": "(hidden)"}, (o["refT"], o["refFired"]))
        check("15 s: '...' while the router runs a test has no timer", o["pend"]["res"] == " ..." and 15000 not in o["pend"]["live"], o["pend"])
        p, nn = o["pairT"], o["noneT"]
        check("15 s: a pairing code stays as long as the code is valid (10 minutes), the 'no message yet' line with it",
              p["res"].startswith("RALR_87 ") and p["n"] == 1 and 590000 < p["ms"] <= 600000
              and nn["n"] == 1 and 590000 < nn["ms"] <= 600000 and nn["res"].endswith("RALR_75 [err]"), (p, nn))
        check("15 s: the 'Last error' line in the section header is the destination's state and stays",
              o["header"].startswith("RALR_82 ") and o["header"].endswith("|alst err"), o["header"])
        check("15 s: a newer line is not hidden by the older line's timer", o["older"] == {"firstLive": False, "res": "two [err]"}, o["older"])
elif not NODE:
    note("node is not installed - the page's script is checked by its text only")

print()
if fails:
    print("FAILED %d:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("PASS")
sys.exit(0)
