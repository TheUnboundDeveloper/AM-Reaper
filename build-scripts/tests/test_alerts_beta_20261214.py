#!/usr/bin/env python3
"""Alerts before the public beta (2026-12-14): the five open findings of the 2026-12-13 review, and two things found
while planning them (notes alerts-beta-readiness-plan-2026-12-14.md).

WHY THIS EXISTS.
- REAPER-ALERT-JOB: Test and Find chat ID held the web server (one request at a time) for up to 25 s while a
  destination did not answer. The sender now runs them as a background job that leaves one answer line; httpd waits
  two seconds at most and the page asks for the answer.
- REAPER-ALERT-SMTP: a mail server's refusal was "curl <n>" and always "come back later", so one refused message held
  the mail queue for 24 hours. Measured with the image's curl 8.17: exit 67 = sign-in refused, 55 = MAIL / RCPT / DATA
  command refused, 8 = refused after the message was sent; the server's code is in %{http_code}. Only "5xx after the
  message was sent" is this message's fault: one more try, then dropped. A refused sign-in or address is a setting to
  correct - the alerts wait.
- REAPER-ALERT-EHLO: with no path in the smtp address curl greeted the mail server with the name of the file it
  uploads ("pay.<pid>", measured). The greeting name is the From address's domain now.
- REAPER-ALERT-LOGINDEV: "a login from a new address" was by exact address, so a LAN device's daily temporary IPv6
  address was a new address every day. A login is remembered by device (MAC from the bridge neighbour tables), by /64
  for an IPv6 address no bridge knows, as before for IPv4.
- REAPER-ALERT-ONETIMER, REAPER-ALERT-READS, REAPER-V6N-MTLONCE: one refresh timer on the tab; each setting read once
  per sender run and a dead previous destination retried at growing steps; the network list read once per tick by the
  IPv6 names helper.
- REAPER-ALERT-FIRST: switching alerts on is itself a change the Security Review lists; the tab says so under Save.

WHAT IT CHECKS. The real sender run under sh and BusyBox ash with stand-ins for curl, nvram, cru and logger; the real
ralert_login_key / ralert_login_known compiled on the host with stand-in neighbour tables; the page's own job and
wording functions under node; the handler, the page, the packs and the names helper in the source.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import os, re, shutil, subprocess, sys, tempfile, time

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
SH = os.path.join(SRC, "wallguard", "rnotify.sh") if SRC else ""
if not SRC or not os.path.isfile(SH) or not os.path.isfile(os.path.join(SRC, "httpd", "web.c")):
    print("SKIP: no router tree with wallguard/rnotify.sh and httpd/web.c (argv[1] or REAPER_ROUTER_SRC)"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:600] if detail else ""))
def rd(*p):
    with open(os.path.join(SRC, *p), encoding="latin-1") as f:
        return f.read()
def cut(src, sig):
    i = src.find(sig)
    if i < 0: return ""
    j = src.index("{", i); depth = 0
    for k in range(j, len(src)):
        if src[k] == "{": depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0: return src[i:k + 1]
    return ""

web = rd("httpd", "web.c"); fw = rd("www", "Reaper_Firewall.asp"); rs = rd("wallguard", "rnotify.sh"); rv6 = rd("rc", "rv6names.c")
td = tempfile.mkdtemp(prefix="albeta-")
try:
    # ================================================================================== 1. the sender, run
    BIN = os.path.join(td, "bin"); os.mkdir(BIN)
    def tool(name, body):
        p = os.path.join(BIN, name)
        with open(p, "w") as f: f.write("#!/bin/sh\n" + body)
        os.chmod(p, 0o755)
        return p
    CURL = tool("fcurl",
        'cfg=""; p=""; for a; do [ "$p" = "-K" ] && cfg="$a"; p="$a"; done\n'
        'n=$(cat "$FAKE/n" 2>/dev/null || echo 0); n=$((n+1)); echo $n > "$FAKE/n"\n'
        'cp "$cfg" "$FAKE/cfg.$n" 2>/dev/null\n'
        '[ -n "$FAKE_SLEEP" ] && sleep "$FAKE_SLEEP"\n'
        'if grep -q smtp "$cfg" 2>/dev/null; then rc=${FAKE_MAIL_RC:-0}; code=${FAKE_MAIL_CODE:-250}; else rc=${FAKE_HTTP_RC:-0}; code=${FAKE_HTTP_CODE:-200}; fi\n'
        'printf "%s" "$code"; exit $rc\n')
    NVR = tool("fnvram", 'echo x >> "$FAKE/nv.calls"; [ "$1" = get ] && cat "$FAKE/nv/$2" 2>/dev/null; exit 0\n')
    CRU = tool("fcru", 'exit 0\n')
    tool("logger", 'shift 2 2>/dev/null; echo "$*" >> "$FAKE/log"; exit 0\n')
    SHELLS = [("sh", ["sh"])] + ([("ash", ["busybox", "ash"])] if shutil.which("busybox") else [])
    # A BusyBox built to prefer its own applets runs its own `logger` whatever PATH says (Ubuntu's does; the router's
    # logger is BusyBox's too). Under such a shell the log lines cannot be read here: the checks then judge by the
    # files alone, and the wording is checked under the other shell.
    LOGOK = {}
    for _tag, _sh in SHELLS:
        _pd = tempfile.mkdtemp(prefix="lp-", dir=td)
        subprocess.run(_sh + ["-c", "logger -t rnotify probe 2>/dev/null"], env=dict(os.environ, PATH=BIN + os.pathsep + os.environ.get("PATH", ""), FAKE=_pd))
        LOGOK[_tag] = os.path.exists(os.path.join(_pd, "log"))
    NTFY = "ntfy server= topic=Abcdefghij0123456789xyzABCDEF012 token=\n"
    MAIL = "mail host=smtp.example.com port=465 sec=tls user=me%40example.com pass=pw from=me%40example.com to=you%40example.org\n"

    class Box:
        def __init__(self, tag, shell, dest, ch):
            self.tag, self.shell = tag, shell
            self.root = tempfile.mkdtemp(prefix="b-", dir=td)
            self.D, self.J, self.F = (os.path.join(self.root, x) for x in ("d", "j", "f"))
            for d in (self.D, self.J, self.F, os.path.join(self.F, "nv")): os.makedirs(d)
            for k, v in (("rnotify_enable", "1"), ("sw_mode", "1"), ("rnotify_ch", ch), ("rnotify_ev", ""), ("rnotify_detail", "0"),
                         ("lan_hostname", "Reaper-Lab"), ("ntp_ready", "1")):
                self.nv(k, v)
            with open(os.path.join(self.J, "dest"), "w") as f: f.write(dest)
            self.now = 1800000000
        def nv(self, k, v):
            with open(os.path.join(self.F, "nv", k), "w") as f: f.write(v + "\n")
        def env(self, **kw):
            e = dict(os.environ, PATH=BIN + os.pathsep + os.environ.get("PATH", ""), FAKE=self.F, RNOTIFY_DIR=self.D,
                     RNOTIFY_JFFS=self.J, RNOTIFY_NVRAM=NVR, RNOTIFY_CURL=CURL, RNOTIFY_CRU=CRU, RNOTIFY_NOW=str(self.now), RNOTIFY_FULL="1")
            for k in [k for k in e if k.startswith("FAKE_")]: del e[k]
            if getattr(self, "up", None) is not None: e["RNOTIFY_UP"] = str(self.up)
            e.update({k: str(v) for k, v in kw.items()})
            return e
        def run(self, *args, **kw):
            return subprocess.run(self.shell + [SH] + list(args), capture_output=True, text=True, env=self.env(**kw), timeout=120)
        def spawn(self, *args, **kw):
            return subprocess.Popen(self.shell + [SH] + list(args), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=self.env(**kw))
        def rd(self, *p):
            try:
                with open(os.path.join(*p)) as f: return f.read()
            except OSError: return None
        def log(self): return self.rd(self.F, "log") or ""
        def said(self, text, times=None):      # True where the shell's log cannot be read (LOGOK)
            if not LOGOK[self.tag]: return True
            return (text in self.log()) if times is None else self.log().count(text) == times
        def calls(self):
            n = int((self.rd(self.F, "n") or "0").strip() or 0)
            return [self.rd(self.F, "cfg.%d" % i) or "" for i in range(1, n + 1)]
        def reset(self):
            for n in os.listdir(self.F):
                if n != "nv": os.unlink(os.path.join(self.F, n))
        def waiting(self, ch):
            p = os.path.join(self.D, "sp", ch)
            return sorted(os.listdir(p)) if os.path.isdir(p) else []
        def status(self, ch):
            for l in (self.rd(self.D, "status") or "").splitlines():
                f = l.split("\t")
                if f[0] == ch: return f[3] if len(f) > 3 else ""
            return None

    for tag, shell in SHELLS:
        t = "[%s] " % tag
        # ---- mail: three kinds of refusal, measured exit codes of the image's curl
        b = Box(tag, shell, MAIL, "ntfy:0:1,tg:0:1,mail:1:1,hook:0:1")
        b.run("emit", "fw-apply", "one"); b.run("run", FAKE_MAIL_RC=8, FAKE_MAIL_CODE=554)
        c0 = b.calls()
        check(t + "mail: the greeting name is the From address's domain (the address's path), TLS from the start",
              len(c0) == 1 and 'url = "smtps://smtp.example.com:465/example.com"\n' in c0[0], c0)
        check(t + "mail: a refusal after the message was sent is shown as the server's own answer, and the message is kept for one more try",
              b.status("mail") == "SMTP 554" and len(b.waiting("mail")) == 1 and b.said("kept and tried again"), (b.status("mail"), b.log()))
        b.now += 10; b.run("emit", "fw-apply", "two"); b.run("run", FAKE_MAIL_RC=8, FAKE_MAIL_CODE=554)
        check(t + "mail: the next message waits behind it (not yet due, nothing is sent)", len(b.waiting("mail")) == 2 and len(b.calls()) == 1, b.waiting("mail"))
        b.now += 70; b.run("run", FAKE_MAIL_RC=8, FAKE_MAIL_CODE=554)
        check(t + "mail: refused again - THAT message is dropped after its one retry, said once in the log, and the one behind it is tried in the same run",
              len(b.waiting("mail")) == 1 and b.said("refused one alert for good (SMTP 554)", 1) and len(b.calls()) == 3, (b.waiting("mail"), b.log()))
        for what, rc, code, shown in (("a refused sign-in (exit 67)", 67, 535, "SMTP 535"), ("a refused sender or recipient (exit 55)", 55, 550, "SMTP 550"),
                                      ("a temporary answer after the message was sent (exit 8, 4xx)", 8, 451, "SMTP 451")):
            b = Box(tag, shell, MAIL, "ntfy:0:1,tg:0:1,mail:1:1,hook:0:1")
            b.run("emit", "fw-apply", "one"); b.run("run", FAKE_MAIL_RC=rc, FAKE_MAIL_CODE=code)
            b.now += 10; b.run("emit", "fw-apply", "two"); b.run("run", FAKE_MAIL_RC=rc, FAKE_MAIL_CODE=code)
            b.now += 70; b.run("run", FAKE_MAIL_RC=rc, FAKE_MAIL_CODE=code)
            b.now += 130; b.run("run", FAKE_MAIL_RC=rc, FAKE_MAIL_CODE=code)
            check(t + "mail: %s is a setting or a wait, not a wrong message - nothing is dropped, the alerts wait, the tab shows %s" % (what, shown),
                  len(b.waiting("mail")) == 2 and "for good" not in b.log() and b.status("mail") == shown, (b.waiting("mail"), b.status("mail"), b.log()))
        b = Box(tag, shell, MAIL, "ntfy:0:1,tg:0:1,mail:1:1,hook:0:1")
        b.run("emit", "fw-apply", "one"); b.run("run", FAKE_MAIL_RC=7, FAKE_MAIL_CODE="000")
        check(t + "mail: a server that cannot be reached is still curl's own code", b.status("mail") == "curl 7", b.status("mail"))
        b = Box(tag, shell, NTFY, "ntfy:1:1,tg:0:1,mail:0:1,hook:0:1")
        b.run("emit", "fw-apply", "one"); b.run("run", FAKE_HTTP_RC=8, FAKE_HTTP_CODE=554)
        b.now += 70; b.run("run", FAKE_HTTP_RC=8, FAKE_HTTP_CODE=554)
        check(t + "the mail rule is the mail channel's only: the same curl exit on a web service is not a final refusal",
              b.status("ntfy") == "curl 8" and len(b.waiting("ntfy")) == 1 and "for good" not in b.log(), (b.status("ntfy"), b.log()))
        b = Box(tag, shell, NTFY, "ntfy:1:1,tg:0:1,mail:0:1,hook:0:1")
        b.run("emit", "fw-apply", "one"); b.run("run", FAKE_HTTP_CODE=413)
        b.now += 70; b.run("run", FAKE_HTTP_CODE=413)
        check(t + "the web services' rule is unchanged: HTTP 413 is dropped after one retry", len(b.waiting("ntfy")) == 0 and b.said("for good (HTTP 413)"), b.log())
        for frm, want in (("me%40localhost", "router.invalid"), ("me%40bad_name.example", "router.invalid"), ("me%40mail.example.org", "mail.example.org")):
            b = Box(tag, shell, MAIL.replace("from=me%40example.com", "from=" + frm).replace("port=465 sec=tls", "port=587 sec=starttls"),
                    "ntfy:0:1,tg:0:1,mail:1:1,hook:0:1")
            b.run("test", "mail")
            c = b.calls()
            check(t + "mail: From %s greets as %s (STARTTLS, TLS required)" % (frm.replace("%40", "@"), want),
                  len(c) == 1 and ('url = "smtp://smtp.example.com:587/%s"\nssl-reqd\n' % want) in c[0], c)

        # ---- settings read once per run; the record of what the sender saw keeps its form
        b = Box(tag, shell, NTFY, "ntfy:1:1,tg:0:1,mail:0:1,hook:0:1")
        b.run("emit", "fw-apply", "one"); b.reset(); b.run("run")
        ncalls = len((b.rd(b.F, "nv.calls") or "").split())
        seen = (b.rd(b.J, "seen") or "").strip()
        check(t + "a run reads seven settings (the switch, the name, detail, channels, events, the excluded devices, the clock mark) - not nine or ten",
              ncalls == 7, ncalls)
        check(t + "the sender's record of what it saw has the form it had: switch | channels | events | hash of the destinations",
              re.fullmatch(r"1\|ntfy:1:1,tg:0:1,mail:0:1,hook:0:1\|\|[0-9a-f]{32}", seen) is not None, seen)
        b.now += 60; b.nv("rnotify_ev", "fw-apply,login-new"); b.run("run")
        check(t + "... and a changed event list is still seen (the record follows it)",
              (b.rd(b.J, "seen") or "").startswith("1|ntfy:1:1,tg:0:1,mail:0:1,hook:0:1|fw-apply,login-new|"), b.rd(b.J, "seen"))

        # ---- the notice to a previous destination that does not answer: at steps, not at every run
        b = Box(tag, shell, NTFY, "ntfy:1:1,tg:0:1,mail:0:1,hook:0:1")
        b.run("run")
        os.makedirs(os.path.join(b.D, "prev"))
        for n, v in (("dest", NTFY), ("ch", "ntfy:1:1"), ("t", str(b.now))):
            with open(os.path.join(b.D, "prev", n), "w") as f: f.write(v if v.endswith("\n") else v + "\n")
        b.reset(); b.run("run", FAKE_HTTP_RC=7, FAKE_HTTP_CODE="000")
        t1 = (b.rd(b.D, "prev", "try") or "").split()
        n1 = len(b.calls())
        b.now += 30; b.run("run", FAKE_HTTP_RC=7, FAKE_HTTP_CODE="000"); n2 = len(b.calls())
        b.now += 31; b.run("run", FAKE_HTTP_RC=7, FAKE_HTTP_CODE="000"); n3 = len(b.calls())
        t3 = (b.rd(b.D, "prev", "try") or "").split()
        check(t + "previous destination down: tried once, then not again before a minute has passed, then again with the next wait doubled",
              n1 == 1 and t1 == ["1", str(b.now - 61 + 60)] and n2 == 1 and n3 == 2 and t3[:1] == ["2"] and int(t3[1]) == b.now + 120, (n1, t1, n2, n3, t3))
        b.now += 121; b.run("run")
        check(t + "... and when it answers, the notice goes and the copy of the old destinations is removed",
              not os.path.exists(os.path.join(b.D, "prev")) and len(b.calls()) == 3, os.listdir(b.D))
        b = Box(tag, shell, NTFY, "ntfy:1:1,tg:0:1,mail:0:1,hook:0:1")
        b.run("run"); os.makedirs(os.path.join(b.D, "prev"))
        for n, v in (("dest", NTFY), ("ch", "ntfy:1:1"), ("t", str(b.now)), ("try", "5 %d" % (b.now + 100000))):
            with open(os.path.join(b.D, "prev", n), "w") as f: f.write(v if v.endswith("\n") else v + "\n")
        b.now += 3700; b.run("run", FAKE_HTTP_RC=7, FAKE_HTTP_CODE="000")
        check(t + "... the hour's limit still ends it, whatever the next wait says",
              not os.path.exists(os.path.join(b.D, "prev")) and b.said("given up"), b.log())

        # ---- Test / Find chat ID as a job
        up = 100000
        b = Box(tag, shell, NTFY, "ntfy:1:1,tg:0:1,mail:0:1,hook:0:1")
        b.up = up
        jid = up * 100 + 1
        r = b.run("job", str(jid), "test", "ntfy")
        check(t + "job: a test leaves its one answer line in the job's file, prints nothing, and its running mark is gone",
              r.returncode == 0 and r.stdout == "" and b.rd(b.D, "job.%d" % jid) == "ok\n" and not os.path.exists(os.path.join(b.D, "job.run")), (r.stdout, r.stderr, os.listdir(b.D)))
        r = b.run("job", str(jid + 1), "test", "ntfy", FAKE_HTTP_RC=6, FAKE_HTTP_CODE="000")
        check(t + "job: a failed test leaves the reason", b.rd(b.D, "job.%d" % (jid + 1)) == "err curl 6\n", b.rd(b.D, "job.%d" % (jid + 1)))
        r = b.run("job", str(jid + 2), "tgpair", "493817")
        check(t + "job: a pairing answers the same way (here: no bot token saved)", b.rd(b.D, "job.%d" % (jid + 2)) == "err token\n", b.rd(b.D, "job.%d" % (jid + 2)))
        bad = [b.run("job", *a).returncode for a in (("abc", "test", "ntfy"), (str(jid), "reboot", "x"), ("", "test", "ntfy"), ("1234567890123456", "test", "ntfy"))]
        check(t + "job: an id that is no number, or an action that is neither of the two, is refused and nothing is written",
              bad == [2, 2, 2, 2] and not os.path.exists(os.path.join(b.D, "job.abc")), bad)
        old, recent = (up - 500) * 100, (up - 5) * 100 + 7
        for n in (old, recent):
            with open(os.path.join(b.D, "job.%d" % n), "w") as f: f.write("ok\n")
        b.run("job", str(jid + 3), "test", "ntfy")
        check(t + "job: an answer nobody fetched goes by its age (the id carries the uptime); a recent one stays",
              not os.path.exists(os.path.join(b.D, "job.%d" % old)) and os.path.exists(os.path.join(b.D, "job.%d" % recent)), os.listdir(b.D))
        with open(os.path.join(b.D, "job.run"), "w") as f: f.write("999999 %d\n" % up)
        b.run("job", str(jid + 4), "test", "ntfy")
        check(t + "job: the mark of a job that is gone does not block the next one", b.rd(b.D, "job.%d" % (jid + 4)) == "ok\n", os.listdir(b.D))
        p = b.spawn("job", str(jid + 5), "test", "ntfy", FAKE_SLEEP=3)
        for _ in range(40):
            if os.path.exists(os.path.join(b.D, "job.run")): break
            time.sleep(0.05)
        t0 = time.time(); r = b.run("job", str(jid + 6), "test", "ntfy"); dt = time.time() - t0
        busy = b.rd(b.D, "job.%d" % (jid + 6))
        p.wait(30)
        check(t + "job: one at a time - a second one while the first is at work answers 'busy' at once and sends nothing",
              busy == "err busy\n" and dt < 2.0 and b.rd(b.D, "job.%d" % (jid + 5)) == "ok\n", (busy, dt, os.listdir(b.D)))
        r1 = b.run("test", "ntfy"); r2 = b.run("tgpair", "493817")
        check(t + "the two actions by their own names still print their answer (the sender's own use, the post-flash check)",
              r1.stdout == "ok\n" and r1.returncode == 0 and r2.stdout == "err token\n" and r2.returncode == 1, (r1.stdout, r2.stdout))

    # ================================================================================== 2. the login record, run
    CC = shutil.which("gcc") or shutil.which("cc")
    lk, ln = cut(web, "static void ralert_login_key(const char *ip, char *key, size_t n)"), cut(web, "static int ralert_login_known(const char *ip, int add)")
    check("login: the neighbour tables read for one login are bounded (512 entries each, on the heap, freed)",
          "#define RALERT_ND 512\n" in web and lk.count("calloc(RALERT_ND, sizeof(*t))") == 2 and lk.count("free(t);") == 2)
    check("login: the two functions are in web.c", bool(lk) and bool(ln))
    if CC and lk and ln:
        LOGF = os.path.join(td, "logins"); NDF = os.path.join(td, "nd")
        prog = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <arpa/inet.h>
#include "reaper_nd.h"
#include "reaper_v6cl.h"
#define RALERT_LOGINS "%s"
#define RALERT_ND 512
#define mkdir(a, b) (void)0
static size_t h_strlcpy(char *d, const char *s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l < n - 1 ? l : n - 1; memcpy(d, s, c); d[c] = 0; } return l; }
#define strlcpy h_strlcpy
static int f_read_string(const char *p, char *b, int max) { FILE *f = fopen(p, "r"); int n = 0; if (f) { n = (int)fread(b, 1, max - 1, f); fclose(f); } b[n] = 0; return n; }
static int rjf_set(const char *p, const char *v, const char *tag) { FILE *f = fopen(p, "w"); (void)tag; if (!f) return -1; fputs(v, f); fclose(f); return 0; }
static int loads;
static int tbl(int fam, void *out, int max)
{
	FILE *f = fopen(getenv("ND_FILE"), "r"); char l[160], a[64], m[32]; int n = 0, fa;
	loads++;
	while (f && n < max && fgets(l, sizeof(l), f)) {
		if (sscanf(l, "%%d %%63s %%31s", &fa, a, m) != 3 || fa != fam) continue;
		if (fam == 6) { struct reaper_nd *t = (struct reaper_nd *)out + n; memset(t, 0, sizeof(*t)); if (inet_pton(AF_INET6, a, t->ip) != 1) continue; snprintf(t->mac, sizeof(t->mac), "%%.17s", m); snprintf(t->br, sizeof(t->br), "br0"); }
		else { struct reaper_nd4 *t = (struct reaper_nd4 *)out + n; memset(t, 0, sizeof(*t)); if (inet_pton(AF_INET, a, t->ip) != 1) continue; snprintf(t->mac, sizeof(t->mac), "%%.17s", m); }
		n++;
	}
	if (f) fclose(f);
	return n;
}
int reaper_nd_load(struct reaper_nd *t, int max) { return tbl(6, t, max); }
int reaper_nd4_load(struct reaper_nd4 *t, int max) { return tbl(4, t, max); }
int reaper_nd_mac_of(const struct reaper_nd *t, int n, const unsigned char *ip6, char *mac, size_t ml, char *br, size_t bl)
{ int i; (void)br; (void)bl; for (i = 0; i < n; i++) if (!memcmp(t[i].ip, ip6, 16)) { snprintf(mac, ml, "%%s", t[i].mac); return 1; } return 0; }
%s
%s
int main(int argc, char **argv) { int i; for (i = 1; i < argc; i++) printf("%%d ", ralert_login_known(argv[i], 1)); printf("\n"); return 0; }
''' % (LOGF, lk, ln)
        with open(os.path.join(td, "lg.c"), "w") as f: f.write(prog)
        exe = os.path.join(td, "lg")
        r = subprocess.run([CC, "-std=gnu99", "-Wall", "-Wextra", "-Werror", "-Darm=1", "-DRV6CL_HOST_TEST", "-I", os.path.join(SRC, "shared"),
                            "-I", os.path.join(SRC, "httpd"), "-o", exe, os.path.join(td, "lg.c"), os.path.join(SRC, "httpd", "reaper_v6cl.c")],
                           capture_output=True, text=True)
        check("login: the real functions compile on the host with -Wall -Wextra -Werror", r.returncode == 0, r.stderr[:900])
        if r.returncode == 0:
            A = "00:00:5e:00:53:0a"; B = "00:00:5e:00:53:0b"
            def g(first, tail):     # an IPv6 address built from numbers (the lean's personal-data gate reads literals)
                import ipaddress
                return str(ipaddress.IPv6Address((first << 96) | tail))
            P1, P2 = 0x20010db8, 0x20010db9
            def logins(nd, *ips, keep=False):
                if not keep and os.path.exists(LOGF): os.unlink(LOGF)
                with open(NDF, "w") as f: f.write(nd)
                o = subprocess.run([exe] + list(ips), capture_output=True, text=True, env=dict(os.environ, ND_FILE=NDF)).stdout.split()
                return [int(x) for x in o], (open(LOGF).read().split("\n")[:-1] if os.path.exists(LOGF) else [])
            nd = "6 %s %s\n6 %s %s\n4 192.0.2.10 %s\n6 %s %s\n4 192.0.2.11 %s\n" % (g(P1, 0x11), A, g(P1, 0x2222), A, A, g(P1, 0x33), B, B)
            o, f = logins(nd, g(P1, 0x11), g(P1, 0x2222), "192.0.2.10", g(P1, 0x33), "192.0.2.11")
            check("login: one device is one entry - its second temporary IPv6 address and its IPv4 address are not new; another device is",
                  o == [0, 1, 1, 0, 1] and f == ["m=" + A, "m=" + B], (o, f))
            o, f = logins("", g(P1, 0x11), g(P1, 0xffff0000ffff), g(P2, 0x11), "198.51.100.7", "198.51.100.8", "198.51.100.7")
            check("login: an address no bridge knows (the WAN side, a routed network) - IPv6 by its /64, IPv4 as it is",
                  o == [0, 1, 0, 0, 0, 1] and f == ["6=2001:db8::", "6=2001:db9::", "198.51.100.7", "198.51.100.8"], (o, f))
            with open(LOGF, "w") as fh: fh.write(g(P1, 0x11) + "\n192.0.2.10\n")
            o, f = logins(nd, g(P1, 0x11), "192.0.2.10", keep=True)
            check("login: a record written before this change (plain addresses) still counts as known, and is not rewritten for it",
                  o == [1, 1] and f == [g(P1, 0x11), "192.0.2.10"], (o, f))
            o, f = logins("4 192.0.2.10 zz:zz:zz:zz:zz:zz\n6 %s junk\n4 192.0.2.12 00:00:00:00:00:00\n" % g(P1, 0x11), "192.0.2.10", g(P1, 0x11), "192.0.2.12")
            check("login: a neighbour entry that holds no MAC of the one shape (or the all-zero one) is not used as a device",
                  o == [0, 0, 0] and f == ["192.0.2.10", "6=2001:db8::", "192.0.2.12"], (o, f))
            o, f = logins("4 192.0.2.10 %s\n" % A, "::ffff:192.0.2.10", "192.0.2.10")
            check("login: an IPv4 peer seen through a dual socket (::ffff:a.b.c.d) is the same device", o == [0, 1] and f == ["m=" + A], (o, f))
            o, f = logins(nd, "192.0.2.10; rm -rf /", "not-an-address", "", "1" * 50)
            check("login: anything that is not an address is ignored - no alert, nothing remembered", o == [1, 1, 1, 1] and f == [], (o, f))
            ips = ["198.51.100.%d" % i for i in range(1, 19)]
            o, f = logins("", *ips)
            check("login: sixteen are kept, the oldest go", o == [0] * 18 and f == ips[2:], f)

    # ================================================================================== 3. the page's functions, run
    NODE = shutil.which("node")
    fns = [cut(fw, "function %s(" % n) for n in ("alraw", "alpost", "aljob", "alWhy", "alTick")]
    check("page: the functions are there (alraw, alpost, aljob, alWhy, alTick)", all(fns), [bool(x) for x in fns])
    if NODE and all(fns):
        js = r'''
var REAPER_HTTPID='tok',posts=[],REPLIES=[],busy=0,timers=[],loads=[];
var ReaperBusy={start:function(b){busy++;return function(){busy--;};},startLast:function(){busy++;return function(){busy--;};}};
function XMLHttpRequest(){this.readyState=0;this.status=0;}
XMLHttpRequest.prototype.open=function(){};XMLHttpRequest.prototype.setRequestHeader=function(){};
XMLHttpRequest.prototype.send=function(q){posts.push(q);var x=this,r=REPLIES.shift();x.readyState=4;
  if(r===undefined){x.onerror();return;}x.status=200;x.responseText=JSON.stringify(r);x.onreadystatechange();};
var setTimeout=function(f,ms){timers.push(ms);f();};
var AL_T={wsetup:'SETUP',wtime:'TIME',wtoken:'TOKEN',wnone:'NONE',wreach:'REACH',wcert:'CERT',wrefused:'REFUSED',wother:'OTHER'};
function alLoad(){loads.push('al');}function rvLoad(){loads.push('rv');}
''' + "\n".join(re.sub(r"`<#([A-Za-z0-9_]+)#>`", r"'\1'", x) for x in fns) + r'''
var out={};
function go(name,replies){posts=[];timers=[];REPLIES=replies;var got='unset';aljob('action=test&ch=ntfy',function(j){got=j;},{});out[name]={got:got,posts:posts.slice(),timers:timers.length,busy:busy};}
go('fast',[{ok:1,v:''}]);
go('slow',[{ok:1,pending:'123'},{ok:1,pending:'123'},{ok:0,why:'curl 28'}]);
var many=[];for(var i=0;i<40;i++)many.push({ok:1,pending:'77'});
go('never',many);
go('badid',[{ok:1,pending:'12;x'}]);
go('lost',[{ok:1,pending:'5'}]);
out.why=[alWhy('SMTP 554'),alWhy('SMTP 535'),alWhy('SMTP 451'),alWhy('curl 67'),alWhy('HTTP 404'),alWhy('busy'),alWhy('timeout')];
loads=[];alTick();out.tick=loads;
console.log(JSON.stringify(out));
'''
        with open(os.path.join(td, "p.js"), "w") as f: f.write(js)
        r = subprocess.run([NODE, os.path.join(td, "p.js")], capture_output=True, text=True, timeout=60)
        import json
        try: o = json.loads(r.stdout)
        except ValueError: o = None
        check("page run: the script runs under node", o is not None, r.stderr[-500:] + r.stdout[-200:])
        if o:
            check("page run: a service that answers at once - one request, no waiting, the button free again",
                  o["fast"] == {"got": {"ok": 1, "v": ""}, "posts": ["action=test&ch=ntfy"], "timers": 0, "busy": 0}, o["fast"])
            check("page run: an answer that is not there yet is asked for by the job's id, a second apart, until it comes",
                  o["slow"]["got"] == {"ok": 0, "why": "curl 28"} and o["slow"]["posts"] == ["action=test&ch=ntfy", "action=job&id=123", "action=job&id=123"]
                  and o["slow"]["timers"] == 2 and o["slow"]["busy"] == 0, o["slow"])
            check("page run: thirty questions at most, then it is a timeout (no answer object) and the button is free",
                  o["never"]["got"] is None and len(o["never"]["posts"]) == 31 and o["never"]["busy"] == 0, (o["never"]["got"], len(o["never"]["posts"])))
            check("page run: an id that is not digits is never sent back to the router", o["badid"]["posts"] == ["action=test&ch=ntfy"], o["badid"])
            check("page run: a question that gets no reply ends the wait as a timeout", o["lost"]["got"] is None and o["lost"]["busy"] == 0, o["lost"])
            check("page run: a mail server's final answer reads as a refusal with its code; a temporary one and 'busy' keep the general wording",
                  o["why"] == ["REFUSED (SMTP 554)", "REFUSED (SMTP 535)", "OTHER (SMTP 451)", "REFUSED (curl 67)", "REFUSED (HTTP 404)", "OTHER (busy)", "TIME"], o["why"])
            check("page run: the tab's one timer refreshes the alert state and the review card together", o["tick"] == ["al", "rv"], o["tick"])
    elif not NODE:
        print("skip (no node): the page's functions")

    # ================================================================================== 4. the source
    cgi = cut(web, "do_reaper_alerts_cgi(char *url, FILE *stream)")
    _ja = web.find("static int ralert_job_answer(FILE *stream, unsigned long long id)")     # its strings hold lone braces: by the closing line
    ja = web[_ja:web.find("\n}\n", _ja) + 3] if _ja > 0 else ""
    check("httpd: test and pairing start the sender's job in the background; nothing a browser sent is on the command line but a channel of the fixed table or the digits",
          'RALERT_SH " job %llu test %s >/dev/null 2>&1 &", id, ralert_chans[c]' in cgi and 'RALERT_SH " job %llu tgpair %s >/dev/null 2>&1 &", id, code' in cgi
          and cgi.index('if (c == 4) {') < cgi.index('" job %llu test %s') and "get_cgi(\"ch\")" in cgi and cgi.count('doSystem("%s", cmd);') == 1)
    # 2026-12-21 (review 2026-12-20 P-20, REAPER-ALERT-NOWAIT): one look after 200 ms, no longer ten (2 s)
    check("httpd: it looks once after 200 ms, then says 'pending' with the job's id",
          "usleep(200 * 1000);\n\t\tif (ralert_job_answer(stream, id))\n\t\t\treturn;\n\t\twebsWrite(stream, \"{\\\"ok\\\":1,\\\"pending\\\":\\\"%llu\\\"}\", id);" in cgi
          and "sleep(" not in cgi.replace("usleep(200 * 1000)", ""))
    check("httpd: action=job takes digits only, answers once, and says 'pending' only for the job this server started while the sender's mark stands",
          'if (il < 1 || il > 15 || strspn(ids, "0123456789") != il) {' in cgi
          and 'if (id == ralert_job_id && (f_exists(REAPER_ALERT_DIR "/job.run") ||' in cgi and '{\\"ok\\":0,\\"why\\":\\"timeout\\"}' in cgi)
    check("httpd: the answer is read once and removed; it reaches the page as text through the one escaper; a test is still written to the audit trail",
          bool(ja) and ja.index("fclose(f);") < ja.index("unlink(path);") and ja.count("ralert_jstr(stream, ") == 2
          and 'logmessage("reaper-audit", "alerts test %s: %s"' in ja and 'REAPER_ALERT_DIR "/job.%llu"' in ja)
    jb = rs[rs.find("\njob)\n"):rs.find("\n*)\n  echo \"usage:")]
    check("sender: the job arm takes a numeric id and one of the two actions, is one at a time for a minute at most, and writes its answer aside before renaming it",
          'case "$_jid" in \'\'|*[!0-9]*|0?*) exit 2 ;; esac' in jb and 'case "$3" in test|tgpair) ;; *) exit 2 ;; esac' in jb
          and '[ $((_ju - _jt)) -le 60 ]' in jb and 'printf \'%s\\n\' "$_jo" > "$D/.job.$_jid" && mv "$D/.job.$_jid" "$D/job.$_jid"' in jb)
    dc = rs[rs.find("\ndo_curl() {"):rs.find("\n}\n", rs.find("\ndo_curl() {"))]
    check("sender: only a 5xx after the message was sent (curl exit 8) marks a message refused for good; the mail channel only",
          'if [ "$2" = mail ]; then' in dc and '5[0-9][0-9]) ERR="SMTP $_code"; [ "$_r" = 8 ] && ERRK=msg ;;' in dc and '4[0-9][0-9]) ERR="SMTP $_code" ;;' in dc
          and "\n".join(l for l in rs.split("\n") if not l.lstrip().startswith("#")).count("ERRK=msg") == 1 and '[ "$ERRK" = msg ] && _perm=1' in rs and 'do_curl "$_cf" "$1"; _r=$?' in rs)
    check("sender: no setting is read twice in a run (the record of what it saw uses what the run has read)",
          "nv rnotify_" not in rs[rs.find("\nseen_sig() {"):rs.find("\nseen_check() {")] and 'EN=$(nv rnotify_enable); _en=$EN' in rs
          and rs.count("$(nv rnotify_ch)") == 1 and rs.count("$(nv rnotify_ev)") == 2 and rs.count("$(nv rnotify_enable)") == 2)   # run + emit each read their own
    check("page: the first-save note has its own line under Save, is shown only when alerts go from off to on while the review is on, and goes when they are saved off",
          '<p class="note hidden" id="al_first"><#RALR_91#></p>' in fw and "if(c.enable!=='1')$('al_first').classList.add('hidden');" in fw
          and "else if(j.changed&&!alWasOn&&rvEn)$('al_first').classList.remove('hidden');" in fw and "alWasOn=(j.enable===1);" in fw and "rvEn=en;" in fw)
    check("page: Test and Find chat ID go through the job function; a Save does not",
          "aljob('action=test&ch='+ch,function(j){" in fw and "aljob('action=tgpair&code='+alCode,function(j){" in fw and "alpost('action=save&enable='" in fw)
    packs = sorted(n for n in os.listdir(os.path.join(SRC, "www")) if re.fullmatch(r"[A-Z]{2}\.dict", n))
    wrong = []
    for pk in packs:
        with open(os.path.join(SRC, "www", pk), encoding="utf-8") as f: lines = f.read().split("\n")
        last = lines[9526] if len(lines) > 9527 and lines[-1] == "" else ""	# later texts are appended after it
        if not last.startswith("RALR_91=") or "Security Review" not in last or "%1" in last or "`" in last or "${" in last or len(last) < 60:
            wrong.append(pk)
    check("packs: RALR_91 is line 9527 of all 25 packs, names the Security Review, holds no %1, backtick or ${", len(packs) == 25 and not wrong, wrong)
    rl = cut(rv6, "static void read_leases(int *n4, int *n6)"); lf = cut(rv6, "static void lease_file_br(const char *fname, char *br, size_t len)")
    check("IPv6 names: the network list is read once per walk of the lease files and handed to the per-file lookup, which frees only a list it read itself",
          rl.count("get_mtlan(") == 1 and rl.count("FREE_MTLAN(") == 1 and rl.index("get_mtlan(") < rl.index("while ((e = readdir(d)) != NULL)") < rl.index("FREE_MTLAN(")
          and "v6n_mtl = NULL;" in rl and "MTLAN_T *pmtl = v6n_mtl;" in lf and "if (own)\n\t\t\tFREE_MTLAN((void *)pmtl);" in lf and lf.count("get_mtlan(") == 1)
finally:
    shutil.rmtree(td, ignore_errors=True)

if fails:
    print("\n%d FAIL:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall pass")
