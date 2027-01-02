#!/usr/bin/env python3
"""Alerts sent off the network (owner, 2026-12-09; marker REAPER-ALERTS; notes alert-notifications-2026-12-08.md).

WHY. The router finds security and change events (Security Review, login lock, firewall apply / revert, watchdog,
Gatekeeper) but only wrote them to the System Log and the dashboard: an administrator who is away learned nothing.
The Alerts tab on the Firewall page sends them out through a free service the administrator chose - ntfy, a
Telegram bot, a mailbox over SMTP, or a webhook - over an outbound TLS connection. Off by default.

WHAT IS CHECKED HERE.
  - rnotify.sh (the real script, sh and busybox ash, a fake curl that records what it is given - no service is
    ever contacted): the request each channel makes; no secret on a command line or in a log line (curl reads
    them from a root-only config file); minimal against detailed text; hostile detail text in JSON; grouping and
    counts; events switched off; the minimum severity of a channel; the hold while the clock is not set; a failed
    send is kept, retried on a schedule and dropped after 24 hours with a log line; the hourly cap; the queue
    limit; the notice of changed alert settings goes to the PREVIOUS destinations; test and tgpair.
  - shared/reaper_alert.h compiled on the host: what a C source queues, and that the script sends it.
  - httpd: the checks behind a save and a settings import, cut from web.c and compiled on the host - a valid set,
    key=* keeps a saved secret, an empty value clears it, every kind of bad line refused with nothing stored; the
    channel and event lists; what a switched-on destination must have; secrets never returned; the gate.
  - the sources: each hook queues its event (rwatch, httpd, Gatekeeper, WAN, the firmware check, the confirm timer).
  - the page: Alerts is the second tab, the Security Review card is on it and off the Status tab; the tab's script
    under node with a small DOM stand-in (fill, collect, save, test, pair, generate); the dashboard links.
  - the language packs: every string in all 25, placeholders kept.

CHANGED 2026-12-11 (the sender was hardened; tags REAPER-ALERT-* in the source). What is different in the sender,
and therefore in this test:
  - An event whose switch is off is no longer queued at all: emit and reaper_alert() read the switch first. The
    queue check expects two files; the switched-off event is then planted by hand, to keep the proof that a run
    leaves it out of the message.
  - The sender keeps its own record of the switch, the channels, the event list and the destinations, and tells
    the PREVIOUS destinations when one of them was changed behind its back. This test changes its stand-in nvram
    between runs to stand for a Save on the page, so nvset() now removes that record together with the change.
    The cases that keep the record on purpose are in test_alerts_hardening_20261211.py.
  - A critical event has an allowance of its own when the hour's 20 messages are used up. The hourly cap is
    therefore shown with two events that are not critical, and the reserved room has a check of its own.
  - Telegram pairing takes a one-time code: "tgpair <code>" answers with the chat that sent the bot exactly that
    code (id, type, name), no longer with whoever wrote last. The page shows the code at the first press of Find
    chat ID and asks the router at the second.
  - The table of events moved from web.c into shared/reaper_alert.h, so the httpd harness includes that header.
    "Many new devices at once" (device-burst) follows the switch of "a new device": like the notice of changed
    alert settings it has no switch of its own, so it is in the script and the header but not on the page.
  - A kept secret (key=*) is taken only while the server it was saved for is unchanged. The two save checks that
    changed the server beside a kept secret now leave the server as stored, and a new check asserts that the
    changed server is refused with nothing stored.
  - Three new page strings carry a %1 (RALR_86, 87, 88).
Exit 0 pass, 1 fail, 77 skipped.
"""
import json, os, re, shutil, stat, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "wallguard", "rnotify.sh")):
    print("SKIP: no router source tree with wallguard/rnotify.sh (argv[1] / REAPER_ROUTER_SRC)"); sys.exit(77)
BB = shutil.which("busybox")
if BB and subprocess.run([BB, "ash", "-c", "true"], capture_output=True).returncode != 0:
    BB = None
CC = shutil.which("gcc") or shutil.which("cc")
rd = lambda p: open(os.path.join(SRC, p), encoding="utf-8", errors="surrogateescape").read()
SH_FILE = os.path.join(SRC, "wallguard", "rnotify.sh")
rn = rd("wallguard/rnotify.sh")
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:900] if detail else ""))

SECRETS = ["TOPICSECRET0123456789abcdefABCDEF", "tk_NTFYSECRET", "TGSECRET_abc-DEF", "MAIL SEC", "HOOKSECRET", "HOOKAUTHSECRET",
           "OLDTOPICSECRET"]
DEST = ("ntfy server=ntfy.sh topic=TOPICSECRET0123456789abcdefABCDEF token=tk_NTFYSECRET\n"
        "tg token=123456:TGSECRET_abc-DEF chat=-100123\n"
        "mail host=smtp.example.com port=465 sec=tls user=me%40example.com pass=MAIL%20SEC%22RET%5C1 from=me%40example.com to=you%40example.org\n"
        "hook url=https%3A%2F%2Fhooks.example%2FHOOKSECRET%3Fa%3D1 fmt=json auth=Bearer%20HOOKAUTHSECRET\n")
ALLCH = "ntfy:1:1,tg:1:1,mail:1:1,hook:1:1"
T0 = 1765281600

FAKE_CURL = r'''#!/usr/bin/env python3
import os, re, shutil, sys
W = os.environ["FAKE_CURL_DIR"]
a = sys.argv[1:]
n = len([f for f in os.listdir(W) if f.startswith("call.")])
d = os.path.join(W, "call.%03d" % n); os.makedirs(d)
open(os.path.join(d, "argv"), "w").write("\n".join(a))
cfg = out = wfmt = None
i = 0
while i < len(a):
    if a[i] == "-K": cfg = a[i + 1]; i += 1
    elif a[i] == "-o": out = a[i + 1]; i += 1
    elif a[i] == "-w": wfmt = a[i + 1]; i += 1
    i += 1
text = ""
if cfg:
    text = open(cfg, errors="surrogateescape").read()
    open(os.path.join(d, "cfg"), "w", errors="surrogateescape").write(text)
    open(os.path.join(d, "mode"), "w").write("%o" % (os.stat(cfg).st_mode & 0o777))
m = re.search(r'^(?:data-binary = "@|upload-file = "|data-urlencode = "text@)([^"]+)"', text, re.M)
if m and os.path.isfile(m.group(1)):
    shutil.copy(m.group(1), os.path.join(d, "pay"))
    open(os.path.join(d, "paymode"), "w").write("%o" % (os.stat(m.group(1)).st_mode & 0o777))
ex, code = 0, "200"
rules = os.path.join(W, "rules")
if os.path.exists(rules):
    for l in open(rules).read().splitlines():
        p = l.split()
        if len(p) == 3 and p[0] in text:
            ex, code = int(p[1]), p[2]; break
body = os.path.join(W, "body")
if out and out != "/dev/null" and ex == 0:      # 2026-12-11: a send gives its reply to /dev/null - nothing to write
    if os.path.exists(body): shutil.copy(body, out)
    else: open(out, "w").write("{}")
if wfmt and ex == 0: sys.stdout.write(code)
sys.exit(ex)
'''

work = tempfile.mkdtemp(prefix="alerts_")
try:
    bindir = os.path.join(work, "bin"); os.makedirs(bindir)
    def tool(name, text):
        p = os.path.join(bindir, name); open(p, "w").write(text); os.chmod(p, 0o755); return p
    CURL = tool("fakecurl", FAKE_CURL)
    NVT = tool("fakenvram", "#!/bin/sh\n[ \"$1\" = get ] || exit 0\nawk -v k=\"$2\" 'index($0, k \"=\") == 1 { print substr($0, length(k) + 2); exit }' \"$NVF\"\n")
    CRU = tool("fakecru", "#!/bin/sh\necho \"$*\" >> \"$FAKE_CURL_DIR/cru.out\"\n")
    tool("logger", "#!/bin/sh\necho \"$*\" >> \"$FAKE_CURL_DIR/logger.out\"\n")

    for shell in ["sh"] + (["busybox"] if BB else []):
        tag = "sh" if shell == "sh" else "ash"
        base = os.path.join(work, tag)
        D, J, W, NVF = (os.path.join(base, n) for n in ("d", "j", "w", "nv"))
        for p in (D, J, W): os.makedirs(p)
        os.chmod(D, 0o700)
        nvv = {}
        def nvset(**kw):
            nvv.update(kw)
            open(NVF, "w").write("".join("%s=%s\n" % (k, v) for k, v in nvv.items()))
            # 2026-12-11: a change of the switch, the channels or the event list made here stands for a Save on the
            # page. The sender now keeps its own record of them (seen, seen.dest) and would tell the previous
            # destinations about a change made behind its back - so the record goes with the change.
            if set(kw) & {"rnotify_enable", "rnotify_ch", "rnotify_ev"}:
                for f in ("seen", "seen.dest"):
                    if os.path.lexists(os.path.join(J, f)): os.unlink(os.path.join(J, f))
        def run(*a, now=T0):
            env = dict(os.environ, RNOTIFY_DIR=D, RNOTIFY_JFFS=J, RNOTIFY_NVRAM=NVT, RNOTIFY_CURL=CURL, RNOTIFY_CRU=CRU, RNOTIFY_NOW=str(now), RNOTIFY_FULL="1",
                       NVF=NVF, FAKE_CURL_DIR=W, TZ="UTC", LC_ALL="C", PATH=bindir + ":" + os.environ["PATH"])
            return subprocess.run((["sh", SH_FILE] if shell == "sh" else [BB, "ash", SH_FILE]) + list(a), capture_output=True, env=env, timeout=120)
        def calls():
            out = []
            for c in sorted(f for f in os.listdir(W) if f.startswith("call.")):
                e = {}
                for k in ("argv", "cfg", "pay", "mode", "paymode"):
                    p = os.path.join(W, c, k)
                    e[k] = open(p, "rb").read().decode("utf-8", "surrogateescape") if os.path.exists(p) else ""
                out.append(e)
            return out
        def reset():
            for f in os.listdir(W):
                p = os.path.join(W, f)
                if f.startswith("call."): shutil.rmtree(p)
                elif f in ("rules", "body"): os.unlink(p)
        def wipe():
            reset()
            for f in os.listdir(D):
                p = os.path.join(D, f)
                shutil.rmtree(p) if os.path.isdir(p) else os.unlink(p)
        def logtxt():
            p = os.path.join(W, "logger.out")
            return open(p).read() if os.path.exists(p) else ""
        def qn():
            q = os.path.join(D, "q")
            return len([f for f in os.listdir(q) if not f.startswith(".")]) if os.path.isdir(q) else 0
        def spn(ch):
            p = os.path.join(D, "sp", ch)
            return len(os.listdir(p)) if os.path.isdir(p) else 0
        def status():
            p = os.path.join(D, "status")
            if not os.path.exists(p): return {}
            return {l.split("\t")[0]: l.split("\t") for l in open(p).read().splitlines()}
        def by(cs, needle):
            return [c for c in cs if needle in c["cfg"]]
        open(os.path.join(J, "dest"), "w").write(DEST)
        nvset(rnotify_enable="0", sw_mode="1", ntp_ready="1", lan_hostname="Reaper-Lab", rnotify_detail="0", rnotify_ch=ALLCH, rnotify_ev="")

        # ---- emit
        r = run("emit", "review-change", "2 change(s)")
        check("[%s] emit while alerts are off writes nothing" % tag, r.returncode == 0 and qn() == 0, (r.stderr, os.listdir(D)))
        nvset(rnotify_enable="1")
        r = run("emit", "no-such-event")
        check("[%s] emit refuses an event it does not know" % tag, r.returncode == 1 and qn() == 0, r.stderr)
        run("emit", "review-change", "2 change(s): /jffs/scripts/x", now=T0)
        run("emit", "login-lock", "5 failed logins from 192.0.2.7", now=T0 + 1)
        run("emit", "new-device", "AA:BB:CC:00:11:22 phone", now=T0 + 2)
        q = os.path.join(D, "q")
        modes = [stat.S_IMODE(os.stat(os.path.join(q, f)).st_mode) for f in os.listdir(q)]
        check("[%s] emit queues one root-only file per event in a root-only folder; the event whose switch is off is not queued" % tag,
              qn() == 2 and modes == [0o600] * 2 and stat.S_IMODE(os.stat(q).st_mode) == 0o700, (modes, oct(os.stat(q).st_mode)))
        # 2026-12-11: the switched-off event, as a file that is in the queue all the same (written before its switch
        # was turned off) - the run below must still leave it out
        open(os.path.join(q, "%d.4242" % (T0 + 2)), "w").write("%d\tnew-device\t00:00:5e:00:53:22 phone\n" % (T0 + 2))

        # ---- run: one message per channel, the request of each
        r = run("run", now=T0 + 10)
        cs = calls()
        ntfy, tg, mail, hook = by(cs, "ntfy.sh"), by(cs, "api.telegram.org"), by(cs, "smtp"), by(cs, "hooks.example")
        check("[%s] run sends one message per channel and empties the queue" % tag,
              r.returncode == 0 and len(cs) == 4 and [len(x) for x in (ntfy, tg, mail, hook)] == [1, 1, 1, 1] and qn() == 0
              and all(spn(c) == 0 for c in ("ntfy", "tg", "mail", "hook")), (r.stderr, len(cs), qn()))
        if len(cs) == 4 and ntfy and tg and mail and hook:
            c = ntfy[0]
            check("[%s] ntfy: POST to https://<server>/<topic> with title, priority, tags and the access token; https only, no redirect" % tag,
                  'url = "https://ntfy.sh/TOPICSECRET0123456789abcdefABCDEF"' in c["cfg"]
                  and 'header = "Title: Reaper-Lab: Security Review: changes since the accepted baseline (+1 more)"' in c["cfg"]
                  and 'header = "Priority: 4"' in c["cfg"] and 'header = "Tags: warning"' in c["cfg"]
                  and 'header = "Authorization: Bearer tk_NTFYSECRET"' in c["cfg"]
                  and 'proto = "=https"' in c["cfg"] and "max-redirs = 0" in c["cfg"], c["cfg"])
            body = c["pay"].splitlines()
            check("[%s] minimal message: one line per event with its time, no detail, the event switched off is left out" % tag,
                  len(body) == 3 and re.match(r"^\d\d:\d\d Security Review: changes since the accepted baseline$", body[0] or "")
                  and re.match(r"^\d\d:\d\d Web login: failed logins caused a lockout$", body[1] or "")
                  and body[2] == "Review on the router: Firewall > Alerts."
                  and "192.0.2.7" not in c["pay"] and "/jffs/scripts" not in c["pay"] and "new device" not in c["pay"].lower(), c["pay"])
            c = tg[0]
            check("[%s] Telegram: sendMessage on the bot's URL, chat id and the text url-encoded from a file" % tag,
                  'url = "https://api.telegram.org/bot123456:TGSECRET_abc-DEF/sendMessage"' in c["cfg"]
                  and 'data-urlencode = "chat_id=-100123"' in c["cfg"] and 'data-urlencode = "text@' in c["cfg"]
                  and c["pay"].startswith("Reaper-Lab: Security Review") and "Web login" in c["pay"], (c["cfg"], c["pay"]))
            c = mail[0]
            check("[%s] email: SMTP over TLS, sender, recipient, the login escaped for curl, a message with headers and CRLF lines" % tag,
                  # 2026-12-14 (REAPER-ALERT-EHLO): the path is the name given in the greeting - the From address's domain
                  'url = "smtps://smtp.example.com:465/example.com"' in c["cfg"] and 'proto = "=smtps,smtp"' in c["cfg"]
                  and 'mail-from = "<me@example.com>"' in c["cfg"] and 'mail-rcpt = "<you@example.org>"' in c["cfg"]
                  and 'user = "me@example.com:MAIL SEC\\"RET\\\\1"' in c["cfg"]
                  and "Subject: Reaper-Lab: Security Review: changes since the accepted baseline (+1 more)\r\n" in c["pay"]
                  and "From: Reaper <me@example.com>\r\n" in c["pay"] and "To: <you@example.org>\r\n" in c["pay"]
                  and "Content-Type: text/plain; charset=UTF-8\r\n" in c["pay"] and "\r\n\r\n" in c["pay"]
                  and "Web login: failed logins caused a lockout\r\n" in c["pay"] and "\n" not in c["pay"].replace("\r\n", ""), (c["cfg"], c["pay"]))
            c = hook[0]
            try: pj = json.loads(c["pay"])
            except Exception as e: pj = {"bad": str(e)}
            check("[%s] webhook: JSON posted to the saved https URL with the Authorization value; title, message, priority, events" % tag,
                  'url = "https://hooks.example/HOOKSECRET?a=1"' in c["cfg"] and 'header = "Authorization: Bearer HOOKAUTHSECRET"' in c["cfg"]
                  and 'header = "Content-Type: application/json"' in c["cfg"]
                  and pj.get("title", "").startswith("Reaper-Lab: Security Review") and pj.get("priority") == 3 and pj.get("router") == "Reaper-Lab"
                  and [e.get("event") for e in pj.get("events", [])] == ["review-change", "login-lock"]
                  and "Web login" in pj.get("message", ""), (c["cfg"], c["pay"]))
            check("[%s] every curl config and payload is a root-only file" % tag,
                  all(x["mode"] == "600" for x in cs) and all(x["paymode"] in ("600", "") for x in cs), [(x["mode"], x["paymode"]) for x in cs])
            argv = "\n".join(x["argv"] for x in cs)
            check("[%s] no secret is on a curl command line" % tag, not [s for s in SECRETS if s in argv] and "-k" not in argv.split() and "--insecure" not in argv, argv)
            st = status()
            check("[%s] the status file names each channel with the time of its last success" % tag,
                  sorted(st) == ["hook", "mail", "ntfy", "tg"] and all(v[1] == str(T0 + 10) and v[2] == "0" for v in st.values()), st)
            left = [f for f in os.listdir(D) if f.startswith(("cfg.", "pay.", "out.", "c.", "batch"))]
            check("[%s] no config, payload or batch file is left behind" % tag, not left, left)

        # ---- detailed messages, hostile detail text
        reset(); nvset(rnotify_detail="1", rnotify_ch="hook:1:1,ntfy:1:1")
        run("emit", "review-change", 'a"b\\c\tx\ny\x01z', now=T0 + 20)
        run("run", now=T0 + 130)
        cs = calls(); hook = by(cs, "hooks.example"); ntfy = by(cs, "ntfy.sh")
        try: pj = json.loads(hook[0]["pay"])
        except Exception as e: pj = {"bad": str(e), "pay": hook[0]["pay"] if hook else ""}
        check("[%s] detailed message: the detail is added, control characters gone, and it stays valid JSON" % tag,
              len(cs) == 2 and '\n  a"b\\cxyz\n' in pj.get("message", "") and ntfy and '  a"b\\cxyz' in ntfy[0]["pay"], (pj, len(cs)))
        nvset(rnotify_detail="0")

        # ---- grouping, minimum severity, a channel that is off, events off
        reset(); nvset(rnotify_ch="ntfy:1:3,tg:0:1,hook:1:1")
        for i in range(3): run("emit", "login-lock", "x", now=T0 + 200 + i)
        run("emit", "login-new", "y", now=T0 + 203)
        run("run", now=T0 + 400)
        cs = calls(); ntfy = by(cs, "ntfy.sh"); hook = by(cs, "hooks.example")
        check("[%s] the same event three times is one line with a count; a channel gets only events at or above its minimum; a channel that is off gets nothing" % tag,
              len(cs) == 2 and ntfy and hook and "(x3)" in ntfy[0]["pay"] and "new address" not in ntfy[0]["pay"]
              and "new address" in hook[0]["pay"] and "(x3)" in hook[0]["pay"]
              and 'Title: Reaper-Lab: Web login: failed logins caused a lockout (x3)"' in ntfy[0]["cfg"], [(c["cfg"], c["pay"]) for c in cs])
        reset(); nvset(rnotify_ch=ALLCH, rnotify_ev="-")
        run("emit", "review-change", "", now=T0 + 500); run("emit", "alerts-changed", "", now=T0 + 501)
        run("run", now=T0 + 700)
        cs = calls()
        check("[%s] with every event switched off only the notice of changed alert settings is sent" % tag,
              len(cs) == 4 and all("Alert settings were changed" in c["pay"] and "Security Review" not in c["pay"] for c in cs), [c["pay"] for c in cs])
        reset(); nvset(rnotify_ev="new-device")
        run("emit", "new-device", "", now=T0 + 800); run("emit", "review-change", "", now=T0 + 801)
        run("run", now=T0 + 1000)
        cs = calls()
        check("[%s] the event list from the page decides: the listed event is sent, one not listed is not" % tag,
              len(cs) == 4 and all("A new device joined the network" in c["pay"] and "Security Review" not in c["pay"] for c in cs), [c["pay"] for c in cs])
        nvset(rnotify_ev="")

        # ---- the clock is not set: everything waits
        wipe(); nvset(ntp_ready="0")
        run("emit", "review-change", "", now=T0)
        run("run", now=T0 + 60)
        held = (len(calls()), qn())
        nvset(ntp_ready="1"); run("run", now=T0 + 120)
        check("[%s] nothing is sent while the clock is not set; the event waits and goes out once it is" % tag,
              held == (0, 1) and len(calls()) == 4 and qn() == 0, (held, len(calls()), qn()))

        # ---- a failed send: kept, retried on a schedule, the error shown; then delivered
        wipe(); open(os.path.join(W, "rules"), "w").write("ntfy.sh 6 000\nhooks.example 0 403\n")
        lg0 = len(logtxt())
        run("emit", "review-change", "", now=T0)
        run("run", now=T0 + 60)
        st = status()
        check("[%s] a send that fails is kept for its channel and the page gets the reason: curl's exit code or the HTTP status" % tag,
              spn("ntfy") == 1 and spn("hook") == 1 and spn("tg") == 0 and spn("mail") == 0
              and st.get("ntfy", [0, 0, 0, ""])[3] == "curl 6" and st.get("hook", [0, 0, 0, ""])[3] == "HTTP 403"
              and st.get("tg", [0, "0"])[1] == str(T0 + 60), (st, spn("ntfy"), spn("hook")))
        reset(); open(os.path.join(W, "rules"), "w").write("ntfy.sh 6 000\nhooks.example 0 403\n")
        run("run", now=T0 + 90)
        early = len(calls())
        run("run", now=T0 + 121)
        check("[%s] the retry waits for its time (1 minute after the first failure), then is made" % tag, early == 0 and len(calls()) == 2, (early, len(calls())))
        reset(); open(os.path.join(W, "rules"), "w").write("ntfy.sh 6 000\nhooks.example 0 403\n")
        run("run", now=T0 + 200)
        tooearly = len(calls())
        run("run", now=T0 + 242)
        check("[%s] the second retry comes 2 minutes after the first" % tag, tooearly == 0 and len(calls()) == 2, (tooearly, len(calls())))
        reset()
        run("run", now=T0 + 242 + 241)
        st = status()
        check("[%s] once the service answers the kept message is delivered and the error is cleared" % tag,
              len(calls()) == 2 and spn("ntfy") == 0 and spn("hook") == 0 and st["ntfy"][1] == str(T0 + 483) and st["ntfy"][2] == "0" and st["ntfy"][3] == "",
              (len(calls()), st))
        if tag == "sh":
            lg = logtxt()[lg0:]
            check("[sh] the log says once that an alert was not delivered, and later that it was sent - without a destination or a secret",
                  lg.count("ntfy: an alert was not delivered (curl 6)") == 1 and "ntfy: 1 alert(s) sent" in lg and not [s for s in SECRETS if s in lg]
                  and "ntfy.sh" not in lg and "hooks.example" not in lg, lg)

        # ---- dropped after 24 hours, with a log line
        wipe(); open(os.path.join(W, "rules"), "w").write("ntfy.sh 7 000\n")
        nvset(rnotify_ch="ntfy:1:1"); lg0 = len(logtxt())
        run("emit", "review-change", "", now=T0); run("run", now=T0 + 60)
        kept = spn("ntfy")
        reset(); open(os.path.join(W, "rules"), "w").write("ntfy.sh 7 000\n")
        run("run", now=T0 + 60 + 86401)
        check("[%s] a message that could not be sent for 24 hours is dropped, not tried again" % tag, kept == 1 and spn("ntfy") == 0 and len(calls()) == 0, (kept, spn("ntfy"), len(calls())))
        if tag == "sh":
            check("[sh] the drop is logged", "ntfy: one alert could not be delivered in 24 hours and was dropped" in logtxt()[lg0:], logtxt()[lg0:])

        # ---- more than 20 waiting for a channel: the oldest go
        wipe(); open(os.path.join(W, "rules"), "w").write("ntfy.sh 7 000\n")
        for i in range(22):
            run("emit", "review-change", "", now=T0 + i * 200); run("run", now=T0 + i * 200 + 5)
        check("[%s] at most 20 messages wait for one channel" % tag, spn("ntfy") == 20, spn("ntfy"))

        # ---- the hourly cap (2026-12-11: shown with two events that are not critical; a critical one has room of its own)
        wipe(); nvset(rnotify_ch=ALLCH)
        open(os.path.join(D, "sent"), "w").write("".join("%d\n" % (T0 - 100 - i) for i in range(20)))
        open(os.path.join(D, "held.room"), "w").write("%d\n" % (T0 - 10))	# review 2026-12-20 (D-7): this hour's slot is used
        run("emit", "login-new", "", now=T0); run("emit", "login-lock", "", now=T0 + 1)
        run("run", now=T0 + 60)
        capped = (len(calls()), qn())
        run("run", now=T0 + 3600)
        cs = calls()
        check("[%s] after 20 messages in an hour the events wait, then go out together as one message" % tag,
              capped == (0, 2) and len(cs) == 4 and qn() == 0 and all("new address" in c["pay"] and "caused a lockout" in c["pay"] for c in cs), (capped, len(cs), qn()))
        # review 2026-12-20 (D-7): the first held important event of an hour leaves from the critical room, once;
        # the next one waits
        wipe()
        open(os.path.join(D, "sent"), "w").write("".join("%d\n" % (T0 - 100 - i) for i in range(20)))
        run("emit", "login-lock", "", now=T0); run("run", now=T0 + 60)
        first = (len(calls()), qn())
        run("emit", "login-lock", "", now=T0 + 120); run("run", now=T0 + 180)
        sent = open(os.path.join(D, "sent")).read().splitlines()
        check("[%s] D-7: once an hour the first held important event leaves from the critical room; the next one waits" % tag,
              first == (4, 0) and (len(calls()), qn()) == (4, 1) and sent[-1] == "%d c" % (T0 + 60), (first, len(calls()), qn(), sent[-1:]))
        wipe()
        open(os.path.join(D, "sent"), "w").write("".join("%d\n" % (T0 - 100 - i) for i in range(20)))
        run("emit", "login-lock", "", now=T0); run("emit", "review-change", "", now=T0 + 1)
        run("run", now=T0 + 60)
        cs = calls(); sent = open(os.path.join(D, "sent")).read().splitlines()
        check("[%s] a critical event does not wait for the hour: it leaves at once from the room kept for it, with what else was queued, and is counted apart" % tag,
              len(cs) == 4 and qn() == 0 and all("Security Review" in c["pay"] and "caused a lockout" in c["pay"] for c in cs)
              and len(sent) == 21 and sent[-1] == "%d c" % (T0 + 60), (len(cs), qn(), sent[-2:]))

        # ---- the queue limit
        wipe(); os.makedirs(os.path.join(D, "q"))
        for i in range(200): open(os.path.join(D, "q", "%d.%d" % (T0, 1000 + i)), "w").write("%d\tlogin-lock\t\n" % T0)
        run("emit", "review-change", "", now=T0 + 5); run("emit", "review-change", "", now=T0 + 6)
        full = (qn(), open(os.path.join(D, "dropped")).read().strip() if os.path.exists(os.path.join(D, "dropped")) else "")
        run("run", now=T0 + 60)
        cs = calls()
        check("[%s] the queue holds 200 events; what arrives beyond is counted and the next message says so" % tag,
              full == (200, "2") and len(cs) == 4 and "(x200)" in cs[0]["pay"] and "2 event(s) were dropped: the queue was full" in cs[0]["pay"]
              and not os.path.exists(os.path.join(D, "dropped")), (full, len(cs), cs[0]["pay"] if cs else ""))

        # ---- a file planted in the queue is not followed and not trusted
        wipe(); os.makedirs(os.path.join(D, "q"))
        victim = os.path.join(base, "victim"); open(victim, "w").write("%d\treview-seal\tplanted\n" % T0)
        os.symlink(victim, os.path.join(D, "q", "%d.1" % T0))
        open(os.path.join(D, "q", "%d.2" % T0), "w").write("notanumber\treview-seal\t\n")
        open(os.path.join(D, "q", "%d.3" % T0), "w").write("%d\tno-such-event\t\n" % T0)
        open(os.path.join(D, "q", "evil;name"), "w").write("%d\treview-seal\t\n" % T0)
        run("run", now=T0 + 60)
        check("[%s] a link, a bad time, an unknown event and an odd file name in the queue are thrown away; the link's target is untouched" % tag,
              len(calls()) == 0 and qn() == 0 and os.path.exists(victim), (len(calls()), os.listdir(os.path.join(D, "q"))))

        # ---- changed alert settings: the notice goes to the PREVIOUS destinations first
        wipe(); nvset(rnotify_ch="ntfy:1:1")
        os.makedirs(os.path.join(D, "prev"))
        open(os.path.join(D, "prev", "dest"), "w").write("ntfy server=ntfy.sh topic=OLDTOPICSECRET\ntg token=1:OLD chat=5\n")
        open(os.path.join(D, "prev", "ch"), "w").write("ntfy:1:4,tg:0:1\n")
        open(os.path.join(D, "prev", "t"), "w").write("%d\n" % T0)
        run("emit", "alerts-changed", "", now=T0)
        run("run", now=T0 + 60)
        cs = calls(); old = by(cs, "OLDTOPICSECRET"); new = by(cs, "TOPICSECRET0123456789abcdefABCDEF")
        check("[%s] the notice is sent to the destination as it was before the Save (whatever its minimum severity), and to the new one; the kept copy is then removed" % tag,
              len(cs) == 2 and len(old) == 1 and len(new) == 1 and cs[0] is old[0]
              and 'Title: Reaper-Lab: Alert settings were changed"' in old[0]["cfg"] and "If this was not you" in old[0]["pay"]
              and not os.path.exists(os.path.join(D, "prev")), [c["cfg"] for c in cs])
        wipe(); nvset(rnotify_enable="0")
        os.makedirs(os.path.join(D, "prev"))
        open(os.path.join(D, "prev", "dest"), "w").write("ntfy server=ntfy.sh topic=OLDTOPICSECRET\n")
        open(os.path.join(D, "prev", "ch"), "w").write("ntfy:1:1\n"); open(os.path.join(D, "prev", "t"), "w").write("%d\n" % T0)
        open(os.path.join(W, "rules"), "w").write("OLDTOPICSECRET 6 000\n")
        run("run", now=T0 + 60)
        kept = (len(calls()), os.path.isdir(os.path.join(D, "prev")))
        reset(); run("run", now=T0 + 120)
        sent = (len(by(calls(), "OLDTOPICSECRET")), os.path.exists(os.path.join(D, "prev")))
        cru0 = os.path.exists(os.path.join(W, "cru.out"))
        run("run", now=T0 + 180)
        cru = open(os.path.join(W, "cru.out")).read() if os.path.exists(os.path.join(W, "cru.out")) else ""
        check("[%s] alerts switched off: the notice still goes to the previous destination, is retried while it fails, and only then does the job remove itself" % tag,
              kept == (1, True) and sent == (1, False) and not cru0 and "d rnotify" in cru, (kept, sent, cru0, cru))
        wipe(); os.unlink(os.path.join(W, "cru.out"))
        os.makedirs(os.path.join(D, "prev"))
        open(os.path.join(D, "prev", "dest"), "w").write("ntfy server=ntfy.sh topic=OLDTOPICSECRET\n")
        open(os.path.join(D, "prev", "ch"), "w").write("ntfy:1:1\n"); open(os.path.join(D, "prev", "t"), "w").write("%d\n" % T0)
        open(os.path.join(W, "rules"), "w").write("OLDTOPICSECRET 6 000\n")
        run("run", now=T0 + 3601)
        check("[%s] a previous destination that cannot be reached for an hour is given up; its copy does not stay on the router" % tag,
              not os.path.exists(os.path.join(D, "prev")), os.listdir(D))
        nvset(rnotify_enable="1", rnotify_ch=ALLCH)

        # ---- test <channel>
        wipe()
        r = run("test", "ntfy")
        cs = calls()
        check("[%s] test sends one message through the saved settings and prints ok" % tag,
              r.returncode == 0 and r.stdout.strip() == b"ok" and len(cs) == 1 and 'Title: Reaper-Lab: Test message"' in cs[0]["cfg"]
              and "Test message from the router" in cs[0]["pay"], (r.stdout, r.stderr))
        reset(); open(os.path.join(W, "rules"), "w").write("smtp 67 000\n")
        r = run("test", "mail")
        check("[%s] test prints the exact error when the send fails" % tag, r.returncode == 1 and r.stdout.strip() == b"err curl 67", r.stdout)
        r = run("test", "bogus")
        check("[%s] test refuses a channel that does not exist" % tag, r.returncode == 1 and r.stdout.strip() == b"err no such channel", r.stdout)
        reset(); nvset(rnotify_enable="0")
        r = run("test", "hook")
        check("[%s] test works before alerts are switched on" % tag, r.returncode == 0 and r.stdout.strip() == b"ok" and len(calls()) == 1, r.stdout)
        nvset(rnotify_enable="1")
        open(os.path.join(J, "dest"), "w").write("ntfy server=ntfy.sh\ntg token=bad%20token chat=5\nhook url=http%3A%2F%2Fplain.example%2Fx\nmail host=h port=25 from=a to=b\n")
        reset()
        outs = [run("test", c).stdout.strip() for c in ("ntfy", "tg", "hook", "mail")]
        check("[%s] a channel that is not filled in, a malformed token, a webhook that is not https and a bad address are not sent at all" % tag,
              outs == [b"err not set up"] * 4 and len(calls()) == 0, (outs, len(calls())))

        # ---- other formats
        open(os.path.join(J, "dest"), "w").write("hook url=https%3A%2F%2Fhooks.example%2Fd fmt=discord\nmail host=smtp.example.com port=587 sec=starttls from=a%40b.example to=c%40d.example\n")
        reset(); run("test", "hook"); run("test", "mail")
        cs = calls()
        try: pj = json.loads(cs[0]["pay"])
        except Exception as e: pj = {"bad": str(e)}
        check("[%s] Discord format posts {\"content\": ...}; no Authorization header when none is saved" % tag,
              list(pj) == ["content", "allowed_mentions"] and pj["allowed_mentions"] == {"parse": []} and "Test message" in pj["content"] and "Authorization" not in cs[0]["cfg"], (pj, cs[0]["cfg"]))
        check("[%s] STARTTLS: smtp:// with TLS required; no login line when no user is saved" % tag,
              len(cs) == 2 and re.search(r'url = "smtp://smtp\.example\.com:587/[a-z0-9.-]+\.[a-z]+"\n', cs[1]["cfg"]) is not None   # 2026-12-14: + the greeting name
              and "\nssl-reqd\n" in cs[1]["cfg"] and "user =" not in cs[1]["cfg"], cs[1]["cfg"] if len(cs) > 1 else "")
        open(os.path.join(J, "dest"), "w").write("hook url=https%3A%2F%2Fhooks.example%2Fs fmt=slack\n")
        reset(); run("test", "hook")
        try: pj = json.loads(calls()[0]["pay"])
        except Exception as e: pj = {"bad": str(e)}
        check("[%s] Slack-compatible format posts {\"text\": ..., \"mrkdwn\": false} (review 2026-12-20, D-4: no markup read)" % tag,
              list(pj) == ["text", "mrkdwn"] and pj["mrkdwn"] is False and "Test message" in pj["text"], pj)

        # ---- tgpair <code> (2026-12-11: the chat that sent the bot exactly the code the page showed, not whoever wrote last)
        open(os.path.join(J, "dest"), "w").write(DEST)
        reset(); open(os.path.join(W, "body"), "w").write('{"ok":true,"result":[{"update_id":1,"message":{"message_id":1,"from":{"id":7,"is_bot":false},"chat":{"id":4242,"type":"private"},"text":"hi"}},'
                                                           '{"update_id":2,"message":{"chat": { "id": -9001,"type":"group"},"text":"493817"}},'
                                                           '{"update_id":3,"message":{"chat":{"id":31337,"type":"private"},"text":"/start"}}]}')
        r = run("tgpair", "493817")
        cs = calls()
        check("[%s] tgpair <code> asks the bot for its updates and prints the chat that sent exactly the code, with its type - not the newest one" % tag,
              r.stdout.strip() == b"ok -9001 group" and len(cs) == 1 and 'url = "https://api.telegram.org/bot123456:TGSECRET_abc-DEF/getUpdates?offset=-100"' in cs[0]["cfg"]
              and "TGSECRET" not in cs[0]["argv"], (r.stdout, r.stderr))
        r0 = run("tgpair").stdout.strip(); n0 = len(calls())
        open(os.path.join(W, "body"), "w").write('{"ok":false,"error_code":401,"description":"Unauthorized"}')
        r1 = run("tgpair", "493817").stdout.strip()
        open(os.path.join(W, "body"), "w").write('{"ok":true,"result":[]}')
        r2 = run("tgpair", "493817").stdout.strip()
        os.unlink(os.path.join(W, "body")); open(os.path.join(W, "rules"), "w").write("api.telegram.org 28 000\n")
        r3 = run("tgpair", "493817").stdout.strip()
        check("[%s] tgpair says why there is no chat id: no code (nothing is asked of the bot), a refused token, nobody sent the code yet, or the request failed" % tag,
              (r0, n0, r1, r2, r3) == (b"err code", 1, b"err token", b"err none", b"err curl 28"), (r0, n0, r1, r2, r3))

        # ---- alerts off: the job clears what waits and removes itself
        wipe(); nvset(rnotify_enable="1"); run("emit", "review-change", "", now=T0)
        nvset(rnotify_enable="0")
        if os.path.exists(os.path.join(W, "cru.out")): os.unlink(os.path.join(W, "cru.out"))
        run("run", now=T0 + 60)
        cru = open(os.path.join(W, "cru.out")).read() if os.path.exists(os.path.join(W, "cru.out")) else ""
        check("[%s] with alerts off a run sends nothing, clears what was waiting and removes its cron job" % tag,
              len(calls()) == 0 and qn() == 0 and "d rnotify" in cru, (len(calls()), qn(), cru))

    # ---- the script itself
    check("the script is pure ASCII with unix line ends", all(ord(c) < 128 for c in rn) and "\r" not in rn)
    code = "\n".join(l for l in rn.splitlines() if not l.lstrip().startswith("#"))
    check("the script uses nothing the router's BusyBox lacks: no stat, no command builtin, no flock, no find",
          not re.search(r"(^|[;&|(\s])(stat|command|flock|find)\s", code), re.findall(r"(?:^|[;&|(\s])(?:stat|command|flock|find)\s.*", code)[:3])
    check("certificates are never switched off", not re.search(r"(^|\s)(-k|--insecure)(\s|$)", code) and "insecure" not in code)
    check("every curl call reads a config file (-K), so no secret can be an argument", len(re.findall(r"\$CURL ", code)) == 2 and all("-K " in l for l in code.splitlines() if "$CURL " in l),
          [l for l in code.splitlines() if "$CURL " in l])

    # ================= shared/reaper_alert.h: what a C source queues, and that the sender takes it =================
    web, rw, hdr = rd("httpd/web.c"), rd("rc/rwatch.c"), rd("shared/reaper_alert.h")
    if CC:
        hq = os.path.join(work, "hq"); os.makedirs(hq); os.chmod(hq, 0o700)
        csrc = os.path.join(work, "emit.c")
        open(csrc, "w").write('#include <stdlib.h>\nstatic int on;\n#define REAPER_ALERT_ON() (on)\n#include "reaper_alert.h"\n'
                              'int main(int c, char **v) { int i, n = atoi(v[2]); on = atoi(v[1]);\n'
                              ' for (i = 0; i < n; i++) reaper_alert("login-lock", "%d failed logins from %s\\twith\\ttabs\\nand a line\\001", 5, "192.0.2.9");\n'
                              ' reaper_alert(NULL, "x"); reaper_alert("", "x"); return 0; }\n')
        emit = os.path.join(work, "emit")
        b = subprocess.run([CC, "-Wall", "-Werror", "-O2", "-I", os.path.join(SRC, "shared"), '-DREAPER_ALERT_DIR="%s"' % hq, "-o", emit, csrc], capture_output=True, text=True)
        check("reaper_alert.h builds on its own, warning-free", b.returncode == 0, b.stderr[-600:])
        if b.returncode == 0:
            subprocess.run([emit, "0", "3"])
            q = os.path.join(hq, "q")
            check("reaper_alert: nothing is written while alerts are off", not os.path.exists(q) or not os.listdir(q))
            subprocess.run([emit, "1", "3"])
            fl = sorted(os.listdir(q)) if os.path.isdir(q) else []
            txt = [open(os.path.join(q, f)).read() for f in fl]
            check("reaper_alert: one root-only file per event in a root-only folder, three calls are three files, named as the sender expects",
                  len(fl) == 3 and all(re.match(r"^\d+\.\d+\.\d+$", f) for f in fl) and stat.S_IMODE(os.stat(q).st_mode) == 0o700
                  and all(stat.S_IMODE(os.stat(os.path.join(q, f)).st_mode) == 0o600 for f in fl), fl)
            check("reaper_alert: one line - time, event, detail - with tabs, line breaks and control characters taken out of the detail",
                  all(re.match(r"^\d+\tlogin-lock\t5 failed logins from 192\.0\.2\.9withtabsand a line\n$", t) for t in txt) and len(txt) == 3, txt)
            # the shell sender takes what the C side queued
            W2, J2, NVF2 = os.path.join(work, "w2"), os.path.join(work, "j2"), os.path.join(work, "nv2")
            os.makedirs(W2); os.makedirs(J2)
            open(os.path.join(J2, "dest"), "w").write("ntfy server=ntfy.sh topic=CTOPIC\n")
            open(NVF2, "w").write("rnotify_enable=1\nsw_mode=1\nntp_ready=1\nlan_hostname=Lab\nrnotify_detail=1\nrnotify_ch=ntfy:1:1\nrnotify_ev=\n")
            env = dict(os.environ, RNOTIFY_DIR=hq, RNOTIFY_JFFS=J2, RNOTIFY_NVRAM=NVT, RNOTIFY_CURL=CURL, RNOTIFY_CRU=CRU, NVF=NVF2, FAKE_CURL_DIR=W2,
                       TZ="UTC", LC_ALL="C", PATH=bindir + ":" + os.environ["PATH"])
            subprocess.run(["sh", SH_FILE, "run"], env=env, capture_output=True, timeout=60)
            pay = open(os.path.join(W2, "call.000", "pay")).read() if os.path.exists(os.path.join(W2, "call.000", "pay")) else ""
            check("an event queued by C code is sent by rnotify.sh, three of them as one line with a count",
                  "Web login: failed logins caused a lockout (x3)" in pay and "5 failed logins from 192.0.2.9withtabsand a line" in pay and not os.listdir(q), pay)
            for i in range(200): open(os.path.join(q, "%d.%d" % (T0, i)), "w").write("%d\tboot\t\n" % T0)
            subprocess.run([emit, "1", "2"])
            dr = open(os.path.join(hq, "dropped")).read().strip() if os.path.exists(os.path.join(hq, "dropped")) else ""
            check("reaper_alert: beyond 200 waiting events nothing more is queued; the ones left out are counted", len(os.listdir(q)) == 200 and dr == "2", (len(os.listdir(q)), dr))
    else:
        print("note: no host compiler - the C checks are skipped")
    check("reaper_alert.h: the file is created exclusively, never through a link, and renamed into place",
          "O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW, 0600" in hdr and "rename(tmp, dst)" in hdr and "fork" not in hdr.split("static void reaper_alert", 1)[1])

    # ================= httpd: the checks behind action=save and behind a settings import =================
    a0 = web.find("/* ================= REAPER-ALERTS (2026-12-09): Firewall > Alerts =================")
    a1 = web.find("/* The destinations as they are now, kept for the notice that they were changed")
    check("web.c: the Alerts block is there", 0 < a0 < a1)
    if CC and 0 < a0 < a1:
        hsrc, hbin = os.path.join(work, "ral.c"), os.path.join(work, "ral")
        # 2026-12-11: the events are the table of shared/reaper_alert.h now (the queue writer needs them too); the
        # harness brings the two things that header asks nvram for
        open(hsrc, "w").write("#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <ctype.h>\n"
                              '#define REAPER_ALERT_ON() 1\n#define REAPER_ALERT_EVS() ""\n#include "reaper_alert.h"\n' + web[a0:a1] + r'''
int main(int c, char **v)
{
	static char out[RALERT_DEST_MAX + 1];
	int bad = 0, r;

	if (c >= 3 && !strcmp(v[1], "clean")) {
		r = ralert_dest_clean(v[2], c > 3 ? v[3] : NULL, out, sizeof(out), &bad);
		printf("%d %d\n%s", r, bad, out);
	} else if (c == 3 && !strcmp(v[1], "ch")) printf("%d\n", ralert_ch_ok(v[2]));
	else if (c == 3 && !strcmp(v[1], "ev")) printf("%d\n", ralert_ev_ok(v[2]));
	else if (c == 4 && !strcmp(v[1], "need")) printf("%d\n", ralert_need(v[2], v[3]));
	else if (c == 2 && !strcmp(v[1], "tables")) {
		int i;
		for (i = 0; reaper_alert_evs[i].name; i++)	/* <name> <class> <own | - (always sent) | the switch it follows> */
			printf("ev %s %c %s\n", reaper_alert_evs[i].name, reaper_alert_evs[i].cls,
			       !reaper_alert_evs[i].sw ? "own" : *reaper_alert_evs[i].sw ? reaper_alert_evs[i].sw : "-");
		for (i = 0; i < RALERT_NFIELDS; i++) printf("f %s %s %d %d\n", ralert_fields[i].ch, ralert_fields[i].key, ralert_fields[i].secret, ralert_fields[i].need);
		printf("def %s\n", RALERT_EV_DEF);
	}
	return 0;
}
''')
        b = subprocess.run([CC, "-Wall", "-O2", "-I", os.path.join(SRC, "shared"), "-o", hbin, hsrc], capture_output=True, text=True)
        check("web.c: the Alerts checks build on the host", b.returncode == 0, b.stderr[-800:])
        if b.returncode == 0:
            def clean(text, cur=None):
                r = subprocess.run([hbin, "clean", text] + ([cur] if cur is not None else []), capture_output=True, text=True)
                head, _, body = r.stdout.partition("\n")
                rc, bad = (head.split() + ["?", "?"])[:2]
                return int(rc), int(bad), body
            GOOD = ("hook url=https%3A%2F%2Fhooks.example%2Fx%3Fa%3D1 fmt=discord auth=Bearer%20abc\n"
                    "ntfy server=ntfy.example:8443 topic=My_Topic-1 token=tk_abc.DEF~1+/=\n"
                    "mail host=smtp.gmail.com port=465 sec=tls user=me%40example.net pass=abcd%20efgh%22%5C from=me@example.net to=you%40example.org\n"
                    "tg token=123456:AAE-abc_DEF chat=-1001234\n")
            rc, bad, out = clean(GOOD, "")
            check("save: a full, valid set of destinations is taken; it is stored in a fixed order with every value encoded again by the router",
                  rc == 0 and out == ("ntfy server=ntfy.example%3A8443 topic=My_Topic-1 token=tk_abc.DEF~1%2B%2F%3D\n"
                                      "tg token=123456%3AAAE-abc_DEF chat=-1001234\n"
                                      "mail host=smtp.gmail.com port=465 sec=tls user=me%40example.net pass=abcd%20efgh%22%5C from=me%40example.net to=you%40example.org\n"
                                      "hook url=https%3A%2F%2Fhooks.example%2Fx%3Fa%3D1 fmt=discord auth=Bearer%20abc\n"), (rc, bad, out))
            stored = out
            # 2026-12-11: these two saves used to change the ntfy server beside the kept secrets - which handed a saved
            # token to another host. The server now stays the stored one; the changed server is the check after them.
            rc, bad, out = clean("ntfy server=ntfy.example%3A8443 topic=* token=*\ntg token=* chat=5\n", stored)
            check("save: key=* keeps the saved secret (the page never has it), other fields change",
                  rc == 0 and out == "ntfy server=ntfy.example%3A8443 topic=My_Topic-1 token=tk_abc.DEF~1%2B%2F%3D\ntg token=123456%3AAAE-abc_DEF chat=5\n", (rc, out))
            rc, bad, out = clean("ntfy server=ntfy.example%3A8443 topic= token=*\n", stored)
            check("save: an empty value clears a saved secret; a line left out removes that destination",
                  rc == 0 and out == "ntfy server=ntfy.example%3A8443 token=tk_abc.DEF~1%2B%2F%3D\n", (rc, out))
            kept = [clean(t, stored) for t in ("ntfy server=other.example topic=* token=*\ntg token=* chat=5\n", "ntfy server=other.example topic= token=*\n")]
            check("save: key=* beside ANOTHER server is refused as a whole (the answer names the channel) and nothing is stored - a kept secret stays with the server it was saved for",
                  [(k[0], k[2]) for k in kept] == [(-2, ""), (-2, "")], kept)
            rc, bad, out = clean("ntfy topic=*\n", "")
            rc2, bad2, out2 = clean("ntfy topic=* server=a.example\n")
            check("save: key=* with nothing saved, or in a settings file (no router copy to keep), is no value at all",
                  (rc, out) == (0, "") and (rc2, out2) == (0, "ntfy server=a.example\n"), (rc, out, rc2, out2))
            BAD = {
                "a channel that does not exist": "sms number=1\n",
                "the same channel twice": "ntfy topic=a\nntfy topic=b\n",
                "a key the channel does not have": "ntfy chat=5\n",
                "the same key twice": "ntfy topic=a topic=b\n",
                "a word without =": "ntfy topic\n",
                "a broken %-escape": "ntfy topic=a%2\n",
                "a line break smuggled in as %0A": "mail user=a%0Ab\n",
                "a character that is not ASCII": "mail user=caf%C3%A9\n",
                "* for a value that is no secret": "ntfy server=*\n",
                "a webhook that is not https": "hook url=http%3A%2F%2Fplain.example%2Fx\n",
                "a webhook address with a quote": "hook url=https%3A%2F%2Fa.example%2F%22x\n",
                "a webhook address with a backslash": "hook url=https%3A%2F%2Fa.example%2F%5Cx\n",
                "a webhook address with a dollar sign": "hook url=https%3A%2F%2Fa.example%2F%24APIkey\n",
                "a webhook address over 400 characters": "hook url=https%3A%2F%2Fa.example%2F" + "a" * 400 + "\n",
                "an unknown webhook format": "hook url=https%3A%2F%2Fa.example%2Fx fmt=xml\n",
                "a topic with a slash": "ntfy topic=a%2Fb\n",
                "a topic over 64 characters": "ntfy topic=" + "a" * 65 + "\n",
                "a server with a path": "ntfy server=ntfy.sh%2Fx topic=a\n",
                "a server port out of range": "ntfy server=ntfy.sh%3A70000 topic=a\n",
                "an access token with a space": "ntfy topic=a token=a%20b\n",
                "a bot token without its colon": "tg token=123456AAEabcdef chat=5\n",
                "a chat id that is not a number": "tg token=123456:AAE-abc_DEF chat=me\n",
                "a mail port of 0": "mail host=a.example port=0 from=a@b.example to=c@d.example\n",
                "a mail port over 65535": "mail host=a.example port=65536 from=a@b.example to=c@d.example\n",
                "a mail security that is not TLS": "mail host=a.example port=25 sec=none from=a@b.example to=c@d.example\n",
                "a From address without @": "mail host=a.example port=465 from=nobody to=c@d.example\n",
                "a To address with two @": "mail host=a.example port=465 from=a@b.example to=c@d@e\n",
                "a mail server with a space": "mail host=a%20b port=465 from=a@b.example to=c@d.example\n",
            }
            res = {k: clean("tg token=123456:AAE-abc_DEF chat=1\n" + v, "") for k, v in BAD.items()}
            wrong = {k: r for k, r in res.items() if not (r[0] == -1 and r[1] in (2, 3) and r[2] == "")}
            check("save: %d kinds of bad line are each refused with their line number, and nothing at all is stored" % len(BAD), not wrong, wrong)
            ok_ch = [subprocess.run([hbin, "ch", v], capture_output=True, text=True).stdout.strip() for v in
                     ("", "ntfy:1:2", "ntfy:1:1,tg:0:4,mail:1:3,hook:0:1", "hook:1:4,ntfy:0:1")]
            bad_ch = [subprocess.run([hbin, "ch", v], capture_output=True, text=True).stdout.strip() for v in
                      ("ntfy", "ntfy:2:1", "ntfy:1:0", "ntfy:1:5", "ntfy:1:1,", ",ntfy:1:1", "ntfy:1:1,ntfy:0:1", "sms:1:1", "ntfy:1:1;tg:1:1", "ntfy:1:1 ", "ntfy:1:1x")]
            check("save: the channel switches are '<channel>:<0|1>:<1-4>' joined by commas, a channel once - anything else is refused",
                  ok_ch == ["1"] * 4 and bad_ch == ["0"] * 11, (ok_ch, bad_ch))
            ok_ev = [subprocess.run([hbin, "ev", v], capture_output=True, text=True).stdout.strip() for v in ("", "-", "boot", "review-change,wan-down,wan-up,fw-update")]
            bad_ev = [subprocess.run([hbin, "ev", v], capture_output=True, text=True).stdout.strip() for v in
                      ("alerts-changed", "device-burst", "boot,", ",boot", "boot,,wan-up", "boot;reboot", "no-such", "boot wan-up", "$(reboot)")]
            check("save: the event list is empty, '-' or known event names - the notice of changed alert settings and the burst of new devices have no switch of their own",
                  ok_ev == ["1"] * 4 and bad_ev == ["0"] * 9, (ok_ev, bad_ev))
            need = [subprocess.run([hbin, "need", d, c], capture_output=True, text=True).stdout.strip() for d, c in (
                (stored, "ntfy:1:1,tg:1:1,mail:1:1,hook:1:1"), ("ntfy server=a.example\n", "ntfy:1:1"), ("ntfy server=a.example\n", "ntfy:0:1"),
                ("tg token=1%3Aabcdefgh\n", "tg:1:1"), ("mail host=a.example port=465 from=a%40b.example\n", "mail:1:1"), ("", "hook:1:1"), ("", ""))]
            check("save: a destination that is switched on must have what it cannot send without (topic; token and chat; server, port, From, To; address)",
                  need == ["-1", "0", "-1", "1", "2", "3", "-1"], need)
            tb = subprocess.run([hbin, "tables"], capture_output=True, text=True).stdout.splitlines()
            c_rows = [l.split()[1:] for l in tb if l.startswith("ev ")]
            c_ev = [r[0] for r in c_rows if r[2] == "own"]      # the events with a switch of their own: what rnotify_ev may name
            c_def = [l[4:] for l in tb if l.startswith("def ")][0]
            sh_ev = re.findall(r"^  ([a-z-]+)\)\s+EV_SEV=", rn, re.M)
            sh_def = re.search(r"^EV_DEF=(\S+)$", rn, re.M).group(1)
            NOSW = ("alerts-changed", "device-burst", "mesh-alias")   # no switch of their own: always sent / follows new-device / follows mesh-node (2026-12-20)
            check("the event names are the same in httpd and in rnotify.sh (alerts-changed, device-burst and mesh-alias, which have no switch of their own, in the script and the header's table only); the starting set too",
                  sorted(c_ev) == sorted(e for e in sh_ev if e not in NOSW) and all(e in sh_ev for e in NOSW)
                  and sorted(r[0] for r in c_rows) == sorted(sh_ev) and c_def == sh_def
                  and set(c_def.split(",")) <= set(c_ev), (sorted(c_ev), sorted(sh_ev), c_def, sh_def))
            c_fields = [tuple(l.split()[1:]) for l in tb if l.startswith("f ")]
    cgi = web[web.find("do_reaper_alerts_cgi(char *url, FILE *stream)"):web.find("\ndo_reaper_watch_cgi(char *url, FILE *stream)")]
    emitf = web[web.find("static void ralert_emit(FILE *stream)"):web.find("static const char *rbk_peer(void);\nstatic void\ndo_reaper_alerts_cgi")]
    check("httpd: the CGI is registered behind the login, and its first act is the request-token gate",
          '{ "reaper_alerts.cgi*", "application/json", no_cache, do_html_post_and_get, do_reaper_alerts_cgi, do_auth },' in web
          and re.search(r"do_reaper_alerts_cgi\(char \*url, FILE \*stream\)\n\{\n\tchar \*action = get_cgi\(\"action\"\);\n\tint why = reaper_gate\(\);\n\n\tif \(why != RGATE_OK\) \{\n\t\treaper_gate_deny\(stream, why, \"RALR\"\);\n\t\treturn;", web))
    check("httpd: get answers 1 or 0 for a secret, never its value",
          'if (ralert_fields[i].secret)\n\t\t\twebsWrite(stream, "%d", have ? 1 : 0);' in emitf and emitf.count("ralert_jstr(stream, have ? v : \"\")") == 1)
    check("httpd: a save keeps the destinations as they were for the notice BEFORE it writes; the copy is built aside and renamed; one already waiting stays",
          cgi.find("ralert_keep_prev(cur);") < cgi.find('rjf_set(RALERT_DEST, clean, "alerts")') and cgi.find("ralert_keep_prev(cur);") > 0
          and 'd_exists(REAPER_ALERT_DIR "/prev"))\n\t\treturn;' in web and 'rename(dir, REAPER_ALERT_DIR "/prev")' in web)
    # 2026-12-14 (REAPER-ALERT-JOB): test and pair no longer wait on the script (25 s, 45 s before): it is started in
    # the background and its answer asked for - test_alerts_beta_20261214.py runs that
    check("httpd: a save commits, remembers the saving address, queues the notice, audits and restarts the job; test and pair start the script in the background and do not wait on it",
          all(s in cgi for s in ('nvram_commit();', 'ralert_login_known(rbk_peer(), 1);', 'reaper_alert("alerts-changed", "from %s", rbk_peer());',
                                 'reaper_audit("alerts", "save", on ? "on" : "off");', 'notify_rc("restart_rnotify");',
                                 'doSystem("%s", cmd);', "if (ralert_job_answer(stream, id))"))
          and "reaper_popen_bounded" not in cgi and "popen(" not in cgi)
    rows = re.findall(r'\{ "alerts", "(rnotify_[a-z_]+)",', web)
    check("settings backup: the destinations and the four switches travel in the settings file, the destinations first",
          rows == ["rnotify_dest", "rnotify_enable", "rnotify_ev", "rnotify_detail", "rnotify_ch", "rnotify_wo_excl", "rnotify_wo_nolog"]
          and 'else if (!strcmp(nv, "rnotify_dest")) f = RALERT_DEST;' in web
          and "r = ralert_dest_clean(v, NULL, clean, RALERT_DEST_MAX + 1, &bad);" in web
          and "int ra = ralert_import(nv, v);\n\n\t\tif (ra)\n\t\t\treturn ra > 0 ? 0 : -1;" in web
          and 'if (!strcmp(nv, "rnotify_ev"))\n\t\treturn ralert_ev_ok(v) ? 0 : -1;\n\tif (!strcmp(nv, "rnotify_ch"))\n\t\treturn ralert_ch_ok(v) ? 0 : -1;\n\tif (!strcmp(nv, "rnotify_wo_excl"))\n\t\treturn ralert_xo_ok(v) ? 0 : -1;' in web
          and web.find("ralert_keep_prev(cur);\n\t\tmkdir(\"/jffs/reaper\", 0700);\n\t\tr = *clean ? rjf_set(RALERT_DEST, clean, \"alerts\")") > 0
          and '{ "alerts", RCFG_T_ALERT }' in web and 'RCFG_SVC(1, "restart_rnotify");' in web, rows)

    # ================= the sources: each one queues its event =================
    dfl, gkd, wan, wdg, cc, rcn, svc = rd("shared/defaults.c"), rd("gkd/gkd.c"), rd("rc/wan.c"), rd("rc/watchdog.c"), rd("rc/reaper_cc.h"), rd("rc/rnotify.c"), rd("rc/services.c")
    check("defaults: alerts are off, no channel is on, no detail; the event list is empty (= the security set)",
          all('{ "%s", "%s", ' % kv in dfl for kv in (("rnotify_enable", "0"), ("rnotify_ev", ""), ("rnotify_detail", "0"), ("rnotify_ch", ""))))
    check("rwatch: events are queued through the guarded switch read, in the background; the tick never waits for an alert",
          '"_ntf() { [ -x $RV_NTF ] && [ \\"$(_nv rnotify_enable)\\" = 1 ] || return 0; ( $RV_NTF emit \\"$1\\" \\"$2\\" >/dev/null 2>&1 & ); return 0; }\\n"' in rw)
    for ev, n in (("login-fail", 2), ("review-seal", 2), ("review-change", 1), ("watch-critical", 2), ("watch-fail", 3), ("watch-ok", 1)):   # watch-fail: +2 on 2026-12-11, a Reaper daemon that died and was started again (or keeps dying)
        check("rwatch: queues %s" % ev, rw.count("_ntf %s " % ev) == n, rw.count("_ntf %s " % ev))
    check("rwatch: a critical finding is one alert per change of the finding, not one per tick",
          '[ \\"$CRIT\\" = \\"$(cat /tmp/reaper/ntf.crit 2>/dev/null)\\" ] || { echo \\"$CRIT\\" > /tmp/reaper/ntf.crit; _ntf watch-critical \\"$CRIT\\"; }; else rm -f /tmp/reaper/ntf.crit; fi' in rw)
    cron = re.search(r'eval\("cru", "a", "rnotify", "(\* \* \* \* \* )" RNOTIFY_SH " run"\);', rcn)
    check("rc: the job runs rnotify.sh every minute, and the Security Review knows that cron line as the firmware's own",
          cron is not None and '#define RNOTIFY_SH\t"/usr/sbin/rnotify.sh"' in rcn and "rnotify) echo '/usr/sbin/rnotify.sh run';;" in rw)
    check("rc: the job is started with the services, stopped with them, and restarted by its own service name",
          "\tstart_rnotify();" in svc and "\tstop_rnotify();" in svc and 'strcmp(script, "rnotify") == 0' in svc and "is_router_mode()" in rcn)
    check("the Security Review watches the alert switches, and the destinations as one hashed item",
          " rnotify_enable rnotify_ev rnotify_detail rnotify_ch rnotify_wo_excl'" in rw and "printf 'N\\\\talert_dest\\\\t%s\\\\n' \\\"$_ad\\\"" in rw
          and "md5sum < $RV_JFFS/reaper/notify/dest" in rw)
    check("the wording of the Security Review's log lines names the Alerts tab", "Firewall page, Status tab" not in rw and rw.count("Firewall page, Alerts tab") == 6
          and "Firewall page, Status tab" not in web and "Firewall page, Status tab" not in rd("others/reaper_diag"))
    # 2026-12-11 (review 2026-12-10, REAPER-FW-DEADLINE): the watcher no longer queues the event itself - queued there
    # it went out even when Keep had won and nothing was reverted. It hands the event's name to the revert script
    # (RCC_EV), and the revert script queues it right after it took the arm token, in the background, and only for a
    # name of lower-case letters and dashes. A revert asked from the page sets no name and sends none here.
    _fw = rd("rc/reaper_fw.c")
    _arm = "fprintf(f, \"rmdir \" RFW_ARMED \" 2>/dev/null || { logger -t reaper_fw 'commit-confirm: nothing is awaiting confirmation - revert skipped'; exit 0; }\\n\");"
    _emit = ("fprintf(f, \"case \\\"$RCC_EV\\\" in ''|*[!a-z-]*) ;; *) [ -x /usr/sbin/rnotify.sh ] && ( /usr/sbin/rnotify.sh emit \\\"$RCC_EV\\\" "
             "'the confirm time ran out' >/dev/null 2>&1 & );; esac\\n\");")
    check("firewall confirm timer: the watcher hands the revert event to the revert script for the rules engine only; the script queues it once it holds the arm token, in the background",
          'fprintf(f, "RCC_EV=%s sh %s\\n", ev, rollback);' in cc and 'fprintf(f, "sh %s\\n", rollback);' in cc and "rnotify.sh" not in cc
          and _arm in _fw and _emit in _fw and _fw.index(_arm) < _fw.index(_emit) < _fw.index('fprintf(f, "rm -rf " REAPER_FW_DRAFT_DIR "\\n");', _fw.index(_arm))
          and _fw.count("the confirm time ran out") == 1 and "RCC_EV" not in rd("rc/reaper_pbr.c")
          and 'reaper_cc_gen(RFW_CC, RFW_ARMED, RFW_DEADLINE, RFW_ROLLBACK, "fw-revert");' in _fw
          and "reaper_cc_gen(PPBR_CC, PPBR_ARMED, PPBR_DEADLINE, PPBR_ROLLBACK, NULL);" in rd("rc/reaper_pbr.c"))
    check("httpd: the audit trail queues firewall apply and revert as their own events and every other change as one low event without its detail",
          'reaper_alert("fw-apply", "%s", detail ? detail : "");' in web and 'reaper_alert("fw-revert", "by an administrator");' in web
          and 'reaper_alert("setting-change", "%s %s", feat, act);' in web)
    check("httpd: both login locks queue an event; a good login from an address not among the 16 last seen queues one, only while alerts are on",
          web.count('reaper_alert("login-lock", ') == 2 and "reaper_alert_login(temp_ip_str, cur_login_ip_type ? 1 : 0);" in web
          and 'if (!ip || !nvram_match("rnotify_enable", "1"))\n\t\treturn;\n\tif (!ralert_login_known(ip, 1))\n\t\treaper_alert("login-new", ' in web
          and "for (p = buf; n >= 16 && (e = strchr(p, '\\n')); n--)" in web)
    check("Gatekeeper: a new device queues an event beside its log line (same gate: gk_notify)",
          gkd.count('reaper_alert("new-device", ') == 1 and gkd.find('if (nvram_match("gk_notify", "0")) return;') < gkd.find('reaper_alert("new-device", '))
    check("WAN: down and back are queued once per change, and only for a unit that was up before",
          'reaper_alert("wan-up", "WAN %d", unit);' in wan and 'reaper_alert("wan-down", "WAN %d", unit);' in wan
          and '} else if (!strncmp(ws, "up", 2)) {' in wan and 'if (!strncmp(ws, "down", 4))' in wan)
    check("firmware check: a new version queues an event", 'reaper_alert("fw-update", "version %s.%s.%s_%s", base, version, revision, build);' in wdg)
    check("install: the script ships as /usr/sbin/rnotify.sh", "install -D -m 0755 rnotify.sh $(INSTALLDIR)/usr/sbin/rnotify.sh" in rd("wallguard/Makefile"))

    # ================= the page: the Alerts tab and the Security Review card on it =================
    fw, dash, inj = rd("www/Reaper_Firewall.asp"), rd("www/Main_ReaperDash.asp"), rd("httpd/reaper_inject.c")
    wins = re.findall(r'<div class="win" data-t="([a-z]+)">', fw)
    tabs = re.search(r"var TABS=\[([^\]]+)\];", fw).group(1).replace("'", "").split(",")
    check("page: Alerts is the second tab of the strip, after Status, and the tab switch knows it", wins[:3] == ["status", "alerts", "witness"] and tabs == wins and len(wins) == 13, (wins, tabs))
    p_st, p_al, p_wt, p_rv = fw.find('<div class="tab" id="tab_status">'), fw.find('<div class="tab" id="tab_alerts">'), fw.find('<div class="tab" id="tab_witness">'), fw.find('<div class="card" id="rv_card">')
    check("page: the Security Review card is on the Alerts tab, once, and no longer on the Status tab",
          0 < p_st < p_al < p_rv < p_wt and fw.count('id="rv_card"') == 1 and 'id="rv_' not in fw[p_st:p_al], (p_st, p_al, p_rv, p_wt))
    check("page: entering the Alerts tab loads the alert settings and the review and starts their 30 s refresh; leaving it stops both; a hidden page polls nothing",
          "if(t==='alerts'){alLoad();rvLoad();rvLoadRules();rvLoadLog();alStart();}else{alStop();}" in fw
          # 2026-12-14 (REAPER-ALERT-ONETIMER): one timer for both, where there were two side by side
          and "function alTick(){alLoad();rvLoad();}" in fw
          and "function alStart(){if(!alTimer)alTimer=setInterval(alTick,30000);}" in fw
          and "function alStop(){if(alTimer){clearInterval(alTimer);alTimer=null;}}" in fw
          and fw.count("setInterval(alLoad") == 0 and fw.count("setInterval(rvLoad") == 0 and "rvTimer" not in fw
          and "if(document.hidden){stopAuto();alStop();stopWitAuto();}" in fw and "if($('tab_alerts').classList.contains('on'))alStart();" in fw)
    js0, js1 = fw.find("/* =================== ALERTS (REAPER-ALERTS, 2026-12-09) =================== */"), fw.find("/* =================== SECURITY REVIEW (rwatch 3h, 2026-10-19) =================== */")
    al = fw[js0:js1]
    check("page: the Alerts script is there, sends http_id on both callers, and never assigns innerHTML",
          0 < js0 < js1 and "xhr('/reaper_alerts.cgi?'+q+'&http_id='+encodeURIComponent(REAPER_HTTPID)" in al
          and "x.open('POST','/reaper_alerts.cgi?http_id='+encodeURIComponent(REAPER_HTTPID)" in al and "innerHTML" not in al and "document.write" not in al)
    check("page: a secret box is a password box that the browser does not fill; an empty one keeps the saved value (key=*), Clear drops it",
          "inp.type=f.sec?'password':'text'" in al and "inp.setAttribute('autocomplete',f.sec?'new-password':'off');" in al
          and "else if(f.sec&&alSaved[key]&&!alClr[key]){parts.push(f.k+'=*');real=true;}" in al and "alClr[key]=1;alVal(inp,'');" in al
          and "alGuard(inp);" in al)   # 2026-12-17 REAPER-ALERT-AUTOFILL: the attribute alone did not keep a password manager out (test_alerts_autofill_20261217.py)
    check("page: Test and Find chat ID refuse to run over unsaved changes; a new topic comes from the browser's random source only",
          al.count("if(alDirty){alRes(") == 2 and "if(!(window.crypto&&window.crypto.getRandomValues))return;" in al and "Math.random" not in al)
    pg_fields, cur_ch = [], None
    for ln in al[al.find("var AL_CH=["):al.find("var AL_EVS=[")].splitlines():
        m = re.search(r"\{ch:'([a-z]+)'", ln)
        if m: cur_ch = m.group(1)
        m = re.search(r"\{k:'([a-z]+)',", ln)
        if m: pg_fields.append((cur_ch, m.group(1), "1" if "sec:1" in ln else "0"))
    if CC and b.returncode == 0:
        check("page and httpd agree on every destination field and on which ones are secrets",
              pg_fields == [(c, k, s) for c, k, s, n in c_fields] and len(pg_fields) == 15, (pg_fields, c_fields))
        pg_ev = [x for ids in re.findall(r"ids:\[([^\]]+)\]", al) for x in ids.replace("'", "").split(",")]
        check("page and httpd agree on the event names (the page lists the events with a switch of their own: not alerts-changed, not device-burst)",
              sorted(pg_ev) == sorted(c_ev) and not set(pg_ev) & set(NOSW), (sorted(pg_ev), sorted(c_ev)))
    check("dashboard: the review bar and the posture row open the Alerts tab; the stock notification page leads there too",
          'href="/reaper_shell.asp#Reaper_Firewall.asp?t=alerts"' in dash and 'data-go="Reaper_Firewall.asp?t=alerts"' in dash and "?t=status" not in dash
          and '{ "advanced_notification_content.asp", "Reaper_Firewall.asp?t=alerts", 0 },' in inj)
    used = sorted(set(int(n) for n in re.findall(r"<#RALR_(\d+)#>", fw)))
    check("page: the RALR strings it uses are one unbroken run from 0", used == list(range(len(used))) and len(used) >= 80, used)
    NODE = shutil.which("node") or shutil.which("nodejs")
    PH = set("RALR_%d" % n for n in (4, 6, 43, 46, 70, 72, 82, 86, 87, 88, 95))    # the strings with a %1 (86-88: 2026-12-11; 95: 2026-12-16)
    if NODE and 0 < js0 < js1:
        stub = r'''
var els={};
function mk(tag){var e={tag:tag,id:'',className:'',children:[],attrs:{},value:'',type:'',placeholder:'',textContent:'',_h:{},parentNode:null,
  classList:{_e:null,contains:function(c){return (' '+this._e.className+' ').indexOf(' '+c+' ')>=0;},
    add:function(c){if(!this.contains(c))this._e.className=(this._e.className+' '+c).replace(/^ /,'');},
    remove:function(c){this._e.className=(' '+this._e.className+' ').replace(' '+c+' ',' ').replace(/^ | $/g,'');},
    toggle:function(c,on){if(on===undefined)on=!this.contains(c);if(on)this.add(c);else this.remove(c);return on;}},
  appendChild:function(c){c.parentNode=this;this.children.push(c);return c;},
  setAttribute:function(k,v){this.attrs[k]=''+v;},
  addEventListener:function(n,f){(this._h[n]=this._h[n]||[]).push(f);},
  fire:function(n,ev){(this._h[n]||[]).forEach(function(f){f(ev||{});});}};
  e.classList._e=e;return e;}
function reg(e){if(e.id)els[e.id]=e;e.children.forEach(reg);}
function $(id){reg(root);if(!els[id])throw new Error('no element '+id);return els[id];}
var root=mk('div');
['al_chs','al_evs','al_state','al_warn','al_msg','al_save'].forEach(function(i){var e=mk('div');e.id=i;root.appendChild(e);});
['al_en','al_detail'].forEach(function(i){var w=mk('span'),t=mk('span');t.id=i;t.className='tg';w.appendChild(t);root.appendChild(w);});
var ReaperNames={refresh:function(){},byMac:function(m,d){return d;},macs:function(){return [];}};   // REAPER-ALERT-WOEXCL: the excluded devices' picker
var document={createElement:mk},window={crypto:{getRandomValues:function(a){for(var i=0;i<a.length;i++)a[i]=(i*37+11)&255;}}};
var REAPER_HTTPID='tok',rvTimer=null,posts=[],gets=[],AL_SRC={warden:'1',self:'1',dir:'both',dread:'1'};
function rvLoad(){}
function tgSet(el,on){el.classList.toggle('on',!!on);}
function showSaved(el,ok,msg){el.textContent=(ok?'OK ':'ERR ')+msg;}
function setTimeout(){return 0;}function clearTimeout(){}   // REAPER-ALERT-UI: the page's message timers never fire here (node would wait them out)
function xhr(u,cb){gets.push(u);cb(NEXT);}
var ReaperBusy={start:function(){return function(){};},startLast:function(){return function(){};}};
function XMLHttpRequest(){this.open=function(m,u){this.u=u;};this.setRequestHeader=function(){};this.send=function(b){posts.push(b);this.readyState=4;this.status=200;this.responseText=JSON.stringify(REPLY);this.onreadystatechange();};}
var NEXT=null,REPLY={ok:1};
'''
        # a token becomes its own name; the strings that carry %1 keep one (PH is checked against EN.dict below)
        code = re.sub(r"<#([A-Za-z0-9_]+)#>", lambda m: m.group(1) + (" %1" if m.group(1) in PH else ""), al)
        drive = r'''
var out={};
alBuild();
NEXT={ok:1,enable:1,detail:0,ntp:1,now:100,ev:'',evdef:'review-change,login-lock',ch:'ntfy:1:3,mail:0:1',
  d:{ntfy_server:'',ntfy_topic:1,ntfy_token:0,tg_token:1,tg_chat:'-5',mail_host:'smtp.example',mail_port:'587',mail_sec:'starttls',mail_user:'a b',mail_pass:1,mail_from:'a@b.example',mail_to:'c@d.example',hook_url:0,hook_fmt:'',hook_auth:0},
  status:[{ch:'ntfy',ok:50,err:0,why:''},{ch:'mail',ok:0,err:60,why:'curl 67'}],queue:1,waiting:2};
alLoad();
out.filled={en:alOn('al_en'),ntfyOn:alOn('al_on_ntfy'),min:$('al_min_ntfy').value,topicVal:$('al_ntfy_topic').value,topicType:$('al_ntfy_topic').type,
  topicPh:$('al_ntfy_topic').placeholder,sec:$('al_mail_sec').value,evOn:[alOn('al_ev_review-change'),alOn('al_ev_login-lock'),alOn('al_ev_boot')],
  state:$('al_state').textContent,mailSt:$('al_st_mail').textContent,mailCls:$('al_st_mail').className,dirty:alDirty,clrShown:!$('al_ntfy_topic_clr').classList.contains('hidden')};
out.c1=alCollect();
/* typing: the value and the page's record of what was typed (alTyped keeps it in _v; since 2026-12-18 REAPER-ALERT-EDITGATE
   a value without that record is a fill and is put back before a save) */
function ty(id,v){var e=$(id);e.value=v;e._v=v;}
ty('al_mail_user','  me@x.example ');ty('al_mail_pass',' p w"\\ ');$('al_tg_token_clr').onclick.call($('al_tg_token_clr'));
ty('al_hook_url','https://h.example/a?b=1&c=2');$('al_ev_boot').parentNode.fire('click');$('al_on_hook').parentNode.fire('click');
out.c2=alCollect();
ty('al_mail_user','caf\u00e9');out.c3bad=alCollect().bad;ty('al_mail_user','me');
alGen();out.gen={v:$('al_ntfy_topic').value,type:$('al_ntfy_topic').type,sub:$('al_sub').textContent,dirty:alDirty};
alTest('ntfy',mk('button'));out.testDirty=$('al_res_ntfy').textContent;
REPLY={ok:1,changed:1};alSave();out.saved={msg:$('al_msg').textContent,post:posts[posts.length-1],dirty:alDirty};
REPLY={ok:0,why:'HTTP 403'};alTest('ntfy',mk('button'));out.test403=$('al_res_ntfy').textContent+'|'+$('al_res_ntfy').className;
var np=posts.length;alPair(mk('button'));
out.pair1={res:$('al_res_tg').textContent,posted:posts.length-np,code:alCode,chat:$('al_tg_chat').value,dirty:alDirty};
REPLY={ok:1,v:'-9001'};alPair(mk('button'));out.pair={chat:$('al_tg_chat').value,res:$('al_res_tg').textContent,dirty:alDirty,post:posts[posts.length-1],code:alCode};
alDirty=false;alPair(mk('button'));REPLY={ok:1,v:'4242 private Ann (@annx)'};alPair(mk('button'));out.pairWho={chat:$('al_tg_chat').value,res:$('al_res_tg').textContent};
alDirty=false;alPair(mk('button'));REPLY={ok:1,v:'<img src=x> private x'};alPair(mk('button'));out.pairBad=$('al_tg_chat').value;
out.why=[alWhy('curl 6'),alWhy('curl 60'),alWhy('curl 67'),alWhy('HTTP 404'),alWhy('not set up'),alWhy('weird $& thing')];
out.fmt=alFmt('a %1 b','$&x');
console.log(JSON.stringify(out));
'''
        jsf = os.path.join(work, "al.js")
        open(jsf, "w").write(stub + code + drive)
        r = subprocess.run([NODE, jsf], capture_output=True, text=True, timeout=60)
        try: o = json.loads(r.stdout)
        except Exception: o = {}
        check("page (node): the Alerts script runs: forms and switches are built from the schema", bool(o), (r.stdout[-300:], r.stderr[-900:]))
        if o:
            f = o["filled"]
            check("page (node): a reply fills the form - switches, minimum severity, choices; a saved secret shows only that it is saved, with Clear beside it",
                  f["en"] and f["ntfyOn"] and f["min"] == "3" and f["topicVal"] == "" and f["topicType"] == "password" and f["topicPh"] == "RALR_45"
                  and f["sec"] == "starttls" and f["evOn"] == [True, True, False] and not f["dirty"] and f["clrShown"], f)
            check("page (node): the state line and a destination's last error come from the reply (the code is kept beside the words)",
                  f["state"].startswith("RALR_4 ") and f["state"].endswith(" RALR_6 3") and f["mailSt"].startswith("RALR_82 RALR_80 (curl 67) - ") and f["mailCls"] == "alst err", f)
            c1 = o["c1"]
            check("page (node): saving an untouched form sends key=* for every saved secret and the same switches back",
                  c1["d"] == "ntfy topic=*\ntg token=* chat=-5\nmail host=smtp.example port=587 sec=starttls user=a%20b pass=* from=a%40b.example to=c%40d.example"
                  and c1["ch"] == "ntfy:1:3,tg:0:1,mail:0:1,hook:0:1" and c1["ev"] == "review-change,login-lock" and c1["enable"] == "1" and c1["bad"] is None, c1)
            c2 = o["c2"]
            check("page (node): typed values are %-encoded (a password keeps its spaces, other boxes are trimmed), a cleared secret is left out, new switches are sent",
                  "tg chat=-5\n" in c2["d"] and "token" not in c2["d"].split("\n")[1] and "user=me%40x.example pass=%20p%20w%22%5C%20 " in c2["d"]
                  and "hook url=https%3A%2F%2Fh.example%2Fa%3Fb%3D1%26c%3D2 fmt=json" in c2["d"] and c2["ch"].endswith("hook:1:1") and c2["ev"].endswith(",boot"), c2)
            check("page (node): a value with a character the router does not store is refused in the browser", o["c3bad"] == "RALR_9", o["c3bad"])
            g = o["gen"]
            check("page (node): Generate makes a 32-character topic, shows it and where to subscribe, and marks the form changed",
                  re.match(r"^[A-Za-z0-9_-]{32}$", g["v"] or "") and g["type"] == "text" and g["sub"] == "RALR_46 https://ntfy.sh/" + g["v"] and g["dirty"], g)
            check("page (node): Test over unsaved changes sends nothing and says to save first", o["testDirty"] == "RALR_44", o["testDirty"])
            sv = o["saved"]
            check("page (node): Save posts the settings url-encoded and clears the changed mark",
                  sv["msg"].startswith("OK RALR_69") and sv["post"].startswith("action=save&enable=1&detail=0&ev=") and "&d=ntfy%20topic%3D" in sv["post"] and not sv["dirty"], sv)
            check("page (node): a failed test shows the reason in words with the router's code", o["test403"] == "RALR_43 RALR_80 (HTTP 403)|saved err", o["test403"])
            # 2026-12-11: two presses - the first shows a one-time code and asks the router nothing, the second posts it
            p1 = o["pair1"]
            check("page (node): the first press of Find chat ID shows a 6-digit code to send to the bot; nothing is posted and the box is not touched",
                  re.match(r"^RALR_87 \d{6}$", p1["res"] or "") and p1["posted"] == 0 and re.match(r"^\d{6}$", p1["code"] or "") and p1["chat"] == "-5" and not p1["dirty"], p1)
            check("page (node): the second press posts the code; Find chat ID fills the box with a number only, and asks for Save by marking the form changed",
                  o["pair"]["post"] == "action=tgpair&code=" + p1["code"] and o["pair"]["code"] == ""
                  and o["pair"]["chat"] == "-9001" and o["pair"]["res"] == "RALR_83" and o["pair"]["dirty"]
                  and o["pairWho"] == {"chat": "4242", "res": "RALR_88 private Ann (@annx)"} and o["pairBad"] == "4242", (o["pair"], o["pairWho"], o["pairBad"]))
            check("page (node): error codes map to words; text from the router is never read as a replace pattern",
                  o["why"][0].startswith("RALR_79 (curl 6)") and o["why"][1].startswith("RALR_81") and o["why"][2].startswith("RALR_80") and o["why"][3].startswith("RALR_80")
                  and o["why"][4] == "RALR_77" and o["why"][5] == "RALR_84 (weird $& thing)" and o["fmt"] == "a $&x b", (o["why"], o["fmt"]))
    else:
        print("note: no node - the page's script is checked by its text only")

    # ================= the language packs =================
    packs = sorted(f for f in os.listdir(os.path.join(SRC, "www")) if re.match(r"^[A-Z]{2}\.dict$", f))
    need_n = len(used)
    missing = {}
    for pk in packs:
        t = open(os.path.join(SRC, "www", pk), encoding="utf-8", errors="surrogateescape").read()
        rows_ = dict(re.findall(r"^RALR_(\d+)=(.*)$", t, re.M))
        if sorted(int(k) for k in rows_) != list(range(need_n)) or any(not v.strip() or "`" in v or "${" in v for v in rows_.values()):
            missing[pk] = len(rows_)
    check("packs: all 25 carry the RALR strings the page uses, none empty, none with a backtick or ${ (they sit in script template text)",
          len(packs) == 25 and not missing, (len(packs), missing))
    en = dict(re.findall(r"^RALR_(\d+)=(.*)$", open(os.path.join(SRC, "www", "EN.dict"), encoding="utf-8").read(), re.M))
    ph = {}
    for pk in packs:
        t = open(os.path.join(SRC, "www", pk), encoding="utf-8", errors="surrogateescape").read()
        for k, v in re.findall(r"^RALR_(\d+)=(.*)$", t, re.M):
            if k in en and v.count("%1") != en[k].count("%1"): ph.setdefault(pk, []).append(k)
    check("packs: every translation keeps the %1 of its English string", bool(en) and not ph, ph)
    check("packs: the English strings with a %1 are the ones the page fills in", set("RALR_" + k for k, v in en.items() if "%1" in v) == PH,
          sorted(k for k, v in en.items() if "%1" in v))
finally:
    shutil.rmtree(work, ignore_errors=True)

if fails:
    print("\n%d FAILED:" % len(fails))
    for f in fails: print("  - " + f)
    sys.exit(1)
print("\nall alerts checks passed")
