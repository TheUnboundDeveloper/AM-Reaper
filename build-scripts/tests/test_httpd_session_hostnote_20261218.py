#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Web server: a signed-in session is not counted as a slow client; a foreign host name is noted (2026-12-18).

WHY THIS EXISTS. Two small changes in httpd/httpd.c.
REAPER-STALL-SESSION (review 2026-12-13, C4c): a page's style sheets, fonts and images are served with no login
check, so a signed-in browser on a slow link collected "slow client" time and could get its address shut out of its
own admin pages. The login check is closed code; the session list it keeps is readable. reaper_session_valid() looks
the request's cookie up in that list - read only - and its answer is used by the stall count alone.
REAPER-HOST-NAME-LOG (review 2026-11-30, A-3, first half): a request whose Host header is a NAME that is none of the
router's is noted in the log (one line per name per hour, 16 lines an hour at most). Nothing is refused yet.

WHAT IT DOES. Takes the two marked blocks (and reaper_hostpart, and the session struct from httpd.h) out of the
source, builds them for this machine with small stand-ins for the router's helpers, and runs the cases. Pins the call
sites. Exit 0 pass, 1 fail, 77 skipped (no router tree, or no gcc).
"""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "httpd", "httpd.c")):
    print("SKIP: no router source tree"); sys.exit(77)
if not shutil.which("gcc"):
    print("SKIP: no gcc"); sys.exit(77)
src = open(os.path.join(SRC, "httpd", "httpd.c"), encoding="utf-8", errors="replace").read()
hdr = open(os.path.join(SRC, "httpd", "httpd.h"), encoding="utf-8", errors="replace").read()

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:300]) if detail and not cond else ""))
    if not cond: fails.append(name)

def block(tag):
    a, b = src.find("/* %s: begin" % tag), src.find("/* %s: end */" % tag)
    return src[a:b] if 0 <= a < b else ""
sess, note = block("REAPER-STALL-SESSION"), block("REAPER-HOST-NAME-LOG")
check("both marked blocks are in httpd.c", bool(sess) and bool(note))
m = re.search(r"static void reaper_hostpart\(const char \*s, char \*out, size_t outsz\)\n\{.*?\n\}\n", src, re.S)
st = re.search(r"typedef struct asus_token_table asus_token_t;\nstruct asus_token_table\{.*?\n\};", hdr, re.S)
check("reaper_hostpart and the session struct are found", bool(m) and bool(st))
if fails:
    print("\n%d FAILED" % len(fails)); sys.exit(1)

# ---- the call sites -------------------------------------------------------------------------------------------
check("the session answer is read once per request, right after the peer address is known",
      'snprintf(reaper_client_ip, sizeof(reaper_client_ip), "%s", temp_ip_str ? temp_ip_str : "");\n\treaper_req_session = reaper_session_valid(cookies, reaper_client_ip);' in src
      and src.count("reaper_session_valid(") == 2)
check("it is reset before every request and used by the stall count only",
      "reaper_req_session = 0;" in src and "reaper_stall_after(&item->usa, t0, reaper_req_authed || reaper_req_session || !x_Setting);" in src
      and len(re.findall(r"\breaper_req_session\b", src)) == 4 and "static int reaper_req_session = 0;" in src)
a = src.find("reaper_req_session = 0;\t/* REAPER-STALL-SESSION: nor"); b = src.find("handle_request();", a)
check("... the reset comes before handle_request()", 0 < a < b < a + 200)
check("the two calls for a connection that never sent a request are unchanged (it still counts)",
      src.count("reaper_stall_after(&item->usa, t0, !x_Setting);") == 2)
check("the session block writes nothing: no assignment to the list, no call into the closed object",
      not re.search(r"head\s*=[^=]|->next\s*=[^=]|->token\[[^\]]*\]\s*=[^=]|last_login_timestamp\s*=", sess)
      and not re.search(r"\b(add_token_to_list|create_list|search_timeout_in_list|check_token_timeout_in_list|auth_check)\(", sess))
c = src.find("send_page( 200, \"OK\", (char*) 0, (char *)reaper_gk_wait_page(), 0);"); d = src.find("reaper_foreign_host_note(reaper_client_ip);")
check("the host note runs after Gatekeeper's waiting page (a held device's requests carry other names by design)",
      0 < c < d < c + 200 and src.count("reaper_foreign_host_note(") == 2)
check("the note refuses nothing: no send_error, no send_page, no return of a status in the block",
      "send_error" not in note and "send_page" not in note)

# ---- build the two blocks for this machine ------------------------------------------------------------------------
HARNESS = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <stdarg.h>
#include <ctype.h>
%(struct)s
asus_token_t *head;
static char host_name[64];
enum { NAT_STATE_INITIALIZING, NAT_STATE_REDIRECT, NAT_STATE_NORMAL };
static const char *nv_ddns = "", *nv_ddns_on = "0", *nv_nat = "2";
static long now_s = 1000; static int nlog; static char last[512];
static const char *nvram_safe_get(const char *k) { if (!strcmp(k, "ddns_hostname_x")) return nv_ddns; if (!strcmp(k, "ddns_enable_x")) return nv_ddns_on; if (!strcmp(k, "nat_state")) return nv_nat; return ""; }
static int nvram_get_int(const char *k) { return atoi(nvram_safe_get(k)); }
static long uptime(void) { return now_s; }
static size_t strlcpy(char *d, const char *s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l >= n ? n - 1 : l; memcpy(d, s, c); d[c] = 0; } return l; }
static void logmessage(const char *tag, const char *fmt, ...) { va_list ap; (void)tag; va_start(ap, fmt); vsnprintf(last, sizeof(last), fmt, ap); va_end(ap); nlog++; }
static int reaper_host_is_self(const char *h) { return !strcasecmp(h, "192.168.50.1") || !strcasecmp(h, "router.asus.com") || !strcasecmp(h, "myrouter") || !strcasecmp(h, "myrouter.lan"); }
%(hostpart)s
%(sess)s
%(note)s
static asus_token_t *add(const char *tok, const char *ip) { asus_token_t *t = calloc(1, sizeof(*t)); strcpy(t->token, tok); strcpy(t->ipaddr, ip); t->next = head; head = t; return t; }
static void host(const char *h, const char *peer) { int before = nlog; strlcpy(host_name, h, sizeof(host_name)); reaper_foreign_host_note(peer); printf("H|%%s|%%d|%%s\n", h, nlog - before, nlog - before ? last : ""); }
#define A "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
#define B "B1b2B3b4B5b6B7b8B9b0B1b2B3b4B5b6"
#define C "cccccccccccccccccccccccccccccccc"
int main(void)
{
	char ck[400]; int i;
	printf("S01=%%d\n", reaper_session_valid("asus_token=" A, "192.168.50.97"));          /* empty list */
	add(C, "2001:db8::5"); add(B, ""); add(A, "192.168.50.97");
	printf("S02=%%d\n", reaper_session_valid("asus_token=" A, "192.168.50.97"));
	printf("S03=%%d\n", reaper_session_valid("asus_token=" A, "192.168.50.98"));
	printf("S04=%%d\n", reaper_session_valid("foo=1; asus_token=" A "; x=y", "192.168.50.97"));
	printf("S05=%%d\n", reaper_session_valid("xasus_token=" A, "192.168.50.97"));
	printf("S06=%%d\n", reaper_session_valid("asus_token=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "192.168.50.97"));
	printf("S07=%%d\n", reaper_session_valid("asus_token=" A "a", "192.168.50.97"));
	printf("S08=%%d\n", reaper_session_valid(NULL, "192.168.50.97"));
	printf("S09=%%d\n", reaper_session_valid("asus_token=" A, ""));
	printf("S10=%%d\n", reaper_session_valid("asus_token=" B, "10.9.8.7"));
	printf("S11=%%d\n", reaper_session_valid("asus_token=dddddddddddddddddddddddddddddddd", "192.168.50.97"));
	printf("S12=%%d\n", reaper_session_valid("asus_token=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaab", "192.168.50.97"));
	printf("S13=%%d\n", reaper_session_valid("asus_token=" C, "2001:db8::5"));
	printf("S14=%%d\n", reaper_session_valid("a=asus_token=" A, "192.168.50.97"));
	printf("S15=%%d\n", reaper_session_valid("xasus_token=zz; asus_token=" A, "192.168.50.97"));
	snprintf(ck, sizeof(ck), "asus_token=%%s\r\n", A);
	printf("S16=%%d\n", reaper_session_valid(ck, "192.168.50.97"));
	for (i = 0; i < 300; i++) add("eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee", "");
	printf("S17=%%d\n", reaper_session_valid("asus_token=" A, "192.168.50.97"));          /* beyond 256 entries */
	printf("S18=%%d\n", reaper_session_valid("asus_token=eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee", "1.2.3.4"));

	host("192.168.50.1", "192.168.50.97"); host("192.168.50.1:8443", "p"); host("[fe80::1]:8443", "p"); host("", "p");
	host("router.asus.com", "p"); host("ROUTER.ASUS.COM.", "p"); host("myrouter.lan:8443", "p"); host("localhost", "p");
	host("evil.example", "192.168.50.97"); host("evil.example", "p"); host("EVIL.example.", "p");
	now_s += 3601; host("evil.example", "p");
	host("1.2.3.4.example", "p"); host("ev\"il<x>.example", "p");
	nv_ddns = "home.example.net"; host("home.example.net", "p"); nv_ddns_on = "1"; now_s += 3601; host("home.example.net", "p");
	nv_nat = "1"; host("other.example", "p"); nv_nat = "2";
	now_s += 3601;
	{ int before = nlog; char nm[32]; for (i = 0; i < 20; i++) { snprintf(nm, sizeof(nm), "n%%d.example", i); strlcpy(host_name, nm, sizeof(host_name)); reaper_foreign_host_note("p"); } printf("FLOOD=%%d\n", nlog - before); }
	return 0;
}
'''
T = tempfile.mkdtemp(prefix="hsn_")
try:
    c_path = os.path.join(T, "t.c")
    open(c_path, "w", encoding="utf-8").write(HARNESS % {"struct": st.group(0), "hostpart": m.group(0), "sess": sess, "note": note})
    r = subprocess.run(["gcc", "-O1", "-Wall", "-Wextra", "-o", os.path.join(T, "t"), c_path], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    check("the two blocks build for this machine with no warning", r.returncode == 0 and not r.stdout.strip(), r.stdout.decode("utf-8", "replace"))
    if r.returncode == 0:
        out = subprocess.run([os.path.join(T, "t")], stdout=subprocess.PIPE).stdout.decode("utf-8", "replace").splitlines()
        S = dict(l.split("=", 1) for l in out if l.startswith("S"))
        H = [l.split("|", 3)[1:] for l in out if l.startswith("H|")]
        def s(n, want, what): check("session: " + what, S.get(n) == str(want), S.get(n))
        s("S01", 0, "an empty list: no")
        s("S02", 1, "the token of a session, from that session's address: yes")
        s("S03", 0, "the same token from another address: no")
        s("S04", 1, "the cookie among others: yes")
        s("S05", 0, "a cookie whose NAME only ends in asus_token: no")
        s("S06", 0, "a token one character short: no")
        s("S07", 0, "a token one character long: no")
        s("S08", 0, "no cookie at all: no")
        s("S09", 0, "no peer address: no")
        s("S10", 1, "a session entry that holds no address: the token decides")
        s("S11", 0, "a token that is in no session: no")
        s("S12", 0, "a token that differs in its last character: no")
        s("S13", 1, "an IPv6 session from its address: yes")
        s("S14", 0, "the name inside another cookie's value: no")
        s("S15", 1, "a look-alike cookie first, the real one after it: yes")
        s("S16", 1, "the cookie at the end of the header line: yes")
        s("S17", 0, "the walk stops after 256 entries (a damaged list cannot hold the server)")
        s("S18", 1, "an entry inside the first 256: yes")
        hd = {h[0]: (int(h[1]), h[2]) for h in H}
        seq = [(h[0], int(h[1])) for h in H]
        for name in ("192.168.50.1", "192.168.50.1:8443", "[fe80::1]:8443", "", "router.asus.com", "ROUTER.ASUS.COM.", "myrouter.lan:8443", "localhost"):
            check("host note: %r is never noted (an address, or one of the router's names)" % name, hd.get(name, (9, ""))[0] == 0)
        ev = [n for h, n in seq if h.lower().rstrip(".") == "evil.example"]
        check("host note: a foreign name is noted once, not again inside the hour (any case, trailing dot), again after it", ev == [1, 0, 0, 1], ev)
        first = [h[2] for h in H if h[0] == "evil.example" and h[1] == "1"][0]
        check("host note: the line names the host and the peer and says nothing was refused",
              first == 'reaper: a request named the host "evil.example" from 192.168.50.97 - not one of this router\'s names (noted only, nothing was refused)', first)
        check("host note: a name that starts with digits is still a name", hd.get("1.2.3.4.example", (0, ""))[0] == 1)
        odd = [h[2] for h in H if h[0].startswith("ev\"il")]
        check("host note: characters that are not a host name's are written as ?", bool(odd) and '"ev?il?x?.example"' in odd[0], odd)
        dd = [n for h, n in seq if h == "home.example.net"]
        check("host note: the DDNS name is noted while DDNS is off, not while it is on", dd == [1, 0], dd)
        check("host note: nothing is noted while the WAN-down redirect page is up", hd.get("other.example", (9, ""))[0] == 0)
        fl = [l for l in out if l.startswith("FLOOD=")]
        check("host note: twenty new names in one hour write sixteen lines", fl == ["FLOOD=16"], fl)
finally:
    shutil.rmtree(T, ignore_errors=True)

if fails:
    print("\n%d FAILED" % len(fails)); sys.exit(1)
print("\nall checks passed")
