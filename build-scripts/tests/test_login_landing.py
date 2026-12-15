#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The page login returns to is a page the browser navigated to (2026-11-03, owner metal report).

WHY THIS EXISTS. httpd's send_login_page() records the URL of whatever request failed auth as login_url, and
Main_Login.asp sends the browser there after a good login (it only checks the name holds .asp or .htm). A page's
background requests fail auth too: the security banner's loader GETs /Reaper_SecBanner.asp on every top-level
page, and pages poll ajax_*.asp. When one of those was the last refused request, login opened the FRAGMENT as the
top page - hidden spans only, a white screen (v3.7.0 on the owner's BE96U; reproduced with two curl requests).

WHAT IT DOES. (1) Static: httpd.c parses Sec-Fetch-Dest into reaper_sfd, clears it per request before the header
loop, and send_login_page() records url only when reaper_login_landing(url) says so (else the index page, file
NULL). (2) Compiles reaper_login_landing() out of httpd.c on the host and runs it: navigations (document, iframe,
frame, or no header) land; empty/cors-style destinations, the banner fragment and ajax_ polls never do.
Exit 0 pass, 1 fail, 77 skipped.
"""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
H = os.path.join(SRC, "httpd", "httpd.c") if SRC else ""
if not H or not os.path.isfile(H):
    print("SKIP: no router source tree"); sys.exit(77)

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:300] if detail else ""))

src = open(H, encoding="utf-8", errors="replace").read()
m = re.search(r"static int reaper_login_landing\(const char \*u\)\n\{.*?\n\}\n", src, re.S)
check("reaper_login_landing() exists", m is not None)
slp = src[src.find("\nsend_login_page(int fromapp_flag"):]
slp = slp[:slp.find("\n}\n")]
check("send_login_page records url only through reaper_login_landing (else indexpage, file NULL)",
      re.search(r"if\(url == NULL \|\| !reaper_login_landing\(url\)\) \{[^}]*strl?n?cpy\(login_url, indexpage[^}]*file = NULL;\s*\} else\s*strl?n?cpy\(login_url, url",
                slp) is not None)
hr = src[src.find("\nhandle_request(void)"):]
i_reset = hr.find("reaper_sfd[0] = '\\0';")
i_parse = hr.find('strncasecmp( cur, "Sec-Fetch-Dest:", 15 )')
check("handle_request clears reaper_sfd before the header loop and parses Sec-Fetch-Dest",
      0 <= i_reset < i_parse, (i_reset, i_parse))
check("the parse copies into reaper_sfd with a bound and trims at whitespace",
      "strlcpy(reaper_sfd, cp, sizeof(reaper_sfd));" in hr and
      "reaper_sfd[strcspn(reaper_sfd, \"\\r\\n \\t\")] = '\\0';" in hr)

CC = shutil.which("gcc") or shutil.which("cc")
if m and CC and sys.platform.startswith("linux"):
    d = tempfile.mkdtemp()
    cf = os.path.join(d, "t.c")
    open(cf, "w").write("#include <stdio.h>\n#include <string.h>\n#include <strings.h>\n"
                        "static char reaper_sfd[16];\n" + m.group(0) +
                        "int main(int c, char **v){ strncpy(reaper_sfd, v[1], sizeof(reaper_sfd)-1);"
                        " printf(\"%d\\n\", reaper_login_landing(v[2])); return 0; }\n")
    exe = os.path.join(d, "t")
    r = subprocess.run([CC, "-std=gnu99", "-Wall", "-Werror", "-o", exe, cf], capture_output=True, text=True)
    check("the helper compiles", r.returncode == 0, r.stderr)
    if r.returncode == 0:
        def land(dest, url):
            return subprocess.run([exe, dest, url], capture_output=True, text=True).stdout.strip() == "1"
        cases = [("document", "Advanced_LAN_Content.asp", True), ("iframe", "Advanced_LAN_Content.asp", True),
                 ("frame", "Reaper_Samba.asp", True), ("", "Main_ReaperDash.asp", True),
                 ("DOCUMENT", "reaper_shell.asp", True),
                 ("empty", "Reaper_SecBanner.asp", False), ("empty", "Advanced_LAN_Content.asp", False),
                 ("script", "state.js", False), ("", "Reaper_SecBanner.asp", False),
                 ("", "/Reaper_SecBanner.asp", False), ("", "Reaper_SecBanner.asp?x=1", False),
                 ("document", "Reaper_SecBanner.asp", False), ("", "ajax_coretmp.asp", False),
                 ("", "ajax_dms_status.asp", False)]
        bad = [(a, b, e) for a, b, e in cases if land(a, b) != e]
        check("navigations land; background requests, the fragment and ajax_ polls never do", not bad, bad)
    shutil.rmtree(d, ignore_errors=True)
else:
    print("skip the compiled cases (no host compiler on Linux)")

# ---- 2026-11-20 (item 9, REAPER-DUT-REDIR): the redirect goes to the address the admin typed on Tweaks
LP = os.path.join(SRC, "www", "Main_Login.asp")
lp = open(LP, encoding="utf-8", errors="replace").read() if os.path.isfile(LP) else ""
blk = lp[lp.find("REAPER-DUT-REDIR"):lp.find("var chdom = function()")]
check("login page: the address comes from the reaper_dut_redir_js hook (printed only while the redirect is on), never nvram_get",
      "[<% reaper_dut_redir_js(); %>][0] || {}" in blk and 'nvram_get_js("reaper_dut_redir_' not in blk and "nvram_get(" not in blk
      and 'nvram_get_js("https_lanport")' in blk and 'nvram_get_js("http_lanport")' in blk)
check("login page: only a name of httpd's shape replaces the stock one (labels, 57 characters, no IP), proto http/https, port 1-65535",
      "h.length <= 57" in blk and "/^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$/" in blk and "!/^[0-9]+$/.test(h.split('.').pop())" in blk
      and "(pr !== 'http' && pr !== 'https')" in blk and "if (!/^[1-9][0-9]{0,4}$/.test(pt) || +pt > 65535)" in blk
      and "ROUTERHOSTNAME = h;" in blk)
# 2026-12-11 (REAPER-REDIR-PROBE): the probe is an image asked for over https, never a script
check("login page: the probe still decides (an address that does not answer never moves the browser), and loads nothing that can run",
      "probeRedirect(domainNameUrl);" in lp and lp.find("REAPER-DUT-REDIR") < lp.find("probeRedirect(domainNameUrl);")
      and "createElement('script')" not in lp and "/chdom.json?" not in lp
      and "if (String(base).toLowerCase().indexOf('https://') !== 0) return;" in lp and "im.onload = function(){ chdom(); };" in lp)
# review 2026-11-24 (REAPER-DUT-REDIR-SELF): and only while the redirect is on
check("httpd: the typed name counts as this router in the cross-site check (exact, any case, checked again) while the redirect is on",
      re.search(r'const char \*dh = nvram_safe_get\("reaper_dut_redir_host"\);\n\n(\t\t/\*[^\n]*\*/\n)?\t\tif \(!strcmp\(nvram_safe_get\("http_dut_redir"\), "1"\) && dh\[0\] && rdr_host_ok\(dh\) && !strcasecmp\(h, dh\)\)\n\t\t\treturn 1;', src) is not None)

if fails:
    print("\n".join("FAILED: " + f for f in fails)); sys.exit(1)
print("all checks passed")
# 2026-11-20 (owner): the hook prints the address only while the redirect is on, after the shared validators
WEBC = open(os.path.join(SRC, "httpd", "web.c"), encoding="utf-8", errors="replace").read() if os.path.isfile(os.path.join(SRC, "httpd", "web.c")) else ""
hk = WEBC[WEBC.find("static int ej_reaper_dut_redir_js("):WEBC.find("static int ej_reaper_main_radius(")]
check("httpd: reaper_dut_redir_js prints {} unless the redirect is on and every part passes the shared checks",
      'nvram_match("http_dut_redir", "1")' in hk and "rdr_host_ok(h)" in hk and "rdr_proto_ok(pr)" in hk and "rdr_port_ok(pt)" in hk
      and 'websWrite(wp, "{}")' in hk and '{ "reaper_dut_redir_js", ej_reaper_dut_redir_js},' in WEBC)

