#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stock data addresses for clients that sign in as the ASUS Router app (REAPER-APPDATA, 2026-12-28, test image _r16).

WHY THIS EXISTS. Field report, RT-BE88U on v4.2.0 with "Allow the app (home network only)" on: the AsusRouter
integration for Home Assistant signed in and read clients, CPU, ports and WAN state, but found no AiMesh list
(ajax_onboarding.asp), no firmware state (detect_firmware.asp) and no per-interface counters (update.cgi). All three
had been removed on purpose, under the rule "no shipped page, open code or closed program calls it" - a third-party
client was outside that rule. Owner, 2026-12-28: bring them back for the app opt-in only, with a new update.cgi that
does one thing; bring the OpenVPN client status file back the same way; leave the two ASUS DDNS actions out.

WHAT IT PINS.
  the gate       reaper_inject.c holds the list (three files) and the one handler row; httpd.c counts a listed file as
                 "not there" unless the request earned the opt-in, and passes over the row before match(); so with the
                 switch off, and for every browser, each address answers as it did while it was absent.
  the files      www/Makefile installs the three files again; detect_firmware.asp keeps its row to the Firmware page.
  update.cgi     one handler that answers output=netdev and nothing else: it reads no argument from the request, walks
                 no hook table, and "netdev" is not a page hook again. The stock generic reader stays removed.
  the list       every address the integration reads or acts on (its public endpoint list, read 2026-12-28) still has
                 its file or its handler row, so a later cleanup fails here instead of on a user's router.
The list function is also compiled on the host and driven with look-alike names.

Exit 0 pass, 1 fail, 77 skipped (no router source tree).
"""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "httpd", "reaper_inject.c")):
    print("SKIP: no router source tree"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:400]) if detail and not cond else ""))
    if not cond: fails.append(name)
def rd(*rel):
    with open(os.path.join(SRC, *rel), encoding="utf-8", errors="surrogateescape") as f:
        return f.read()
def nocomment_c(text):
    return re.sub(r'"(?:\\.|[^"\\\n])*"|/\*.*?\*/|//[^\n]*',
                  lambda m: m.group(0) if m.group(0).startswith('"') else " ", text, flags=re.S)

inj, hc, web, mk = rd("httpd", "reaper_inject.c"), rd("httpd", "httpd.c"), rd("httpd", "web.c"), rd("www", "Makefile")
injh = rd("httpd", "reaper_inject.h")
TAG = "REAPER-APPDATA"
FILES = ["ajax_onboarding.asp", "detect_firmware.asp", "ajax_openvpn_client_status.xml"]

# ---------------------------------------------------------------- the list and the row (reaper_inject.c)
m = re.search(r"static const char \*const reaper_appdata\[\] = \{(.*?)\n\};", inj, re.S)
lst = m.group(1) if m else ""
check("reaper_inject.c: the list is there under its tag", bool(lst) and TAG in inj)
check("the list holds the three files and ends in NULL", re.findall(r'"([^"]+)"', lst) == FILES and re.search(r"\n\tNULL\s*$", lst) is not None,
      re.findall(r'"([^"]+)"', lst))
check("ajax_onboarding.asp is not gated where the node roll-back pages need it (web.c AiMesh_whitelists)",
      '#ifndef RTCONFIG_ROLLBACKFW\n\t"ajax_onboarding.asp",\n#endif\n' in lst
      and re.search(r'#ifdef RTCONFIG_ROLLBACKFW\n(?:(?!#endif).)*?\{"ajax_onboarding\.asp", NULL\},', web, re.S) is not None)
check("both functions are declared for httpd.c", "int reaper_appdata_file(const char *file);" in injh and "int reaper_appdata_row(const char *pattern);" in injh)
check("the row function knows one pattern", re.search(r'int reaper_appdata_row\(const char \*pattern\)\n\{\n\treturn pattern && strcmp\(pattern, "update\.cgi\*"\) == 0;\n\}', inj) is not None)
check("reaper_output(): the image's own listed file is served for the opt-in, before the stand-in test",
      "\t\t\telse if (gone) {\n\t\t\t\tif (reaper_inj_app && reaper_appdata_file(file))\n\t\t\t\t\t;" in inj
      and inj.index("if (reaper_inj_app && reaper_appdata_file(file))") < inj.index("else if (!reaper_from_outside(file))\n\t\t\t\t\tto = gone;"))
check("detect_firmware.asp keeps its row to the Firmware page (the answer without the opt-in)",
      '\t{ "detect_firmware.asp", "Reaper_Firmware.asp", 0 },\n' in inj)

# ---------------------------------------------------------------- httpd.c: "not there" without the opt-in
check("httpd.c: reaper_file_there() = on disk AND (the opt-in OR not a listed file)",
      "static int reaper_file_there(const char *path)\n{\n\treturn check_if_file_exist(path) && (reaper_req_app || !reaper_appdata_file(path));\n}" in hc)
code = nocomment_c(hc)
check("both file tests of handle_request() go through it (the stub test and the 404 test)",
      "reaper_gone_page(file_path) && !reaper_file_there(file_path)" in code
      and '!(strstr(file_path,".log")) && !reaper_file_there(file_path)' in code
      and "check_if_file_exist(file_path)" not in code)
loop = code.find("for (handler = &mime_handlers[0]; handler->pattern; handler++) {")
skip = code.find("if (!reaper_req_app && reaper_appdata_row(handler->pattern))", loop)
mat = code.find("if (match(handler->pattern, url) || customized_match(handler->pattern, url))", loop)
check("the handler loop passes over the app-only row before match(), with a plain continue",
      0 <= loop < skip < mat and re.match(r"if \(!reaper_req_app && reaper_appdata_row\(handler->pattern\)\)\s*continue;\s*if \(match\(", code[skip:mat + 12]) is not None)
check("httpd.c holds no copy of the handler's name", '"update.cgi' not in code)
dec = code.find("reaper_req_app = reaper_app_exempt(fromapp);")
check("the opt-in is decided before the handler loop", 0 <= dec < loop)

# ---------------------------------------------------------------- update.cgi: the narrow reader
mime = re.search(r"struct mime_handler mime_handlers\[\] =\s*\{(.*?)\n\};", web, re.S)
ej = re.search(r"struct ej_handler ej_handlers\[\] =\s*\{(.*?)\n\};", web, re.S)
rows = nocomment_c(mime.group(1)) if mime else ""
hooks = nocomment_c(ej.group(1)) if ej else ""
check("web.c: one update.cgi* row, signed-in only, to the narrow handler",
      rows.count('"update.cgi*"') == 1
      and '{ "update.cgi*", "text/javascript", no_cache, do_html_post_and_get, do_reaper_netdev_cgi, do_auth },' in rows)
hm = re.search(r"\nstatic void do_reaper_netdev_cgi\(char \*url, FILE \*stream\)\n\{\n(.*?)\n\}\n", web, re.S)
body = nocomment_c(hm.group(1)) if hm else ""
check("the handler is found", bool(body))
check("it answers only with the opt-in and only for output=netdev, then calls ej_netdev() with no argument of the request",
      re.sub(r"\s+", " ", body).strip() ==
      'const char *out = get_cgi("output"); if (!reaper_req_app || !out || strcmp(out, "netdev") != 0) return; ej_netdev(0, stream, 0, NULL);',
      re.sub(r"\s+", " ", body).strip())
wcode = nocomment_c(web)
check("the generic hook reader is not back: nothing reads argN from a request, nothing looks a hook up by a request's name",
      '"arg%d"' not in wcode and "do_update_cgi" not in wcode and wcode.count('get_cgi("output")') == 1
      and re.search(r"strcmp\(handler->pattern,\s*pattern\)", wcode) is None)
check('"netdev" is not a page hook: no row in ej_handlers[]', bool(hooks) and re.search(r'\{\s*"netdev"\s*,', hooks) is None)
calls = re.findall(r"(?<![A-Za-z0-9_])ej_netdev\(", wcode)
check("ej_netdev() has one definition and one caller", len(calls) == 2 and "static int ej_netdev(int eid, webs_t wp, int argc, char_t **argv)" in wcode, len(calls))

# ---------------------------------------------------------------- www/Makefile installs the files
for f in FILES:
    check("www/%s is in the source" % f, os.path.isfile(os.path.join(SRC, "www", f)))
def depth_of(lines, i):
    d = 0
    for l in lines[:i]:
        s = l.strip()
        if re.match(r"(ifeq|ifneq|ifdef|ifndef)\b", s): d += 1
        elif re.match(r"endif\b", s): d -= 1
    return d
ml = mk.split("\n")
ref = [i for i, l in enumerate(ml) if l == "\trm -f $(INSTALLDIR)/www/multi_vts_rule.asp"]
check("www/Makefile: the reference line of an unconditional removal is found", len(ref) == 1)
base = depth_of(ml, ref[0]) if ref else 0
def removed_always(name):
    rx = re.compile(r"^\trm (-f|-rf) \$\(INSTALLDIR\)/www/%s\s*$" % re.escape(name))
    return [i + 1 for i, l in enumerate(ml) if rx.match(l) and depth_of(ml, i) <= base]
for f in FILES:
    check("www/Makefile no longer removes %s on every build" % f, not removed_always(f), removed_always(f))
    check("...and says why (%s)" % TAG, re.search(r"# %s \(2026-12-28\): %s installs again" % (TAG, re.escape(f)), mk) is not None)

# ---------------------------------------------------------------- the integration's addresses stay served
READ_FILES = ["update_clients.asp", "ajax_status.xml", "detect_firmware.asp", "release_note0.asp", "ajax_onboarding.asp",
              "ajax_ethernet_ports.asp", "ajax_sysinfo.asp", "ajax_coretmp.asp", "ajax_openvpn_client_status.xml",
              "ajax_vpn_status.asp", "start_apply.htm", "Logout.asp"]
ROWS = ["appGet.cgi", "get_diag_active_client.cgi", "get_diag_content_data.cgi", "netool.cgi", "get_port_status.cgi",
        "get_diag_sta_traffic.cgi", "get_diag_eth_traffic.cgi", "get_diag_wifi_traffic.cgi", "update.cgi", "chpass.cgi",
        "applyapp.cgi", "dns_ping.cgi", "ookla_speedtest_exe.cgi", "set_ledg.cgi", "set_ookla_speedtest_start_time.cgi",
        "ookla_speedtest_write_history.cgi", "login.cgi"]
gone = [f for f in READ_FILES if not os.path.isfile(os.path.join(SRC, "www", f)) or removed_always(f)]
check("every file the AsusRouter integration reads is in www and is not removed on every build (12)", not gone, gone)
norow = [r for r in ROWS if re.search(r'\{\s*"%s\*?"\s*,' % re.escape(r), rows) is None]
check("every request address it uses has a row in mime_handlers[] (17)", not norow, norow)
check("left out on purpose: the two ASUS DDNS actions have no row",
      re.search(r'\{\s*"(clean_ddns|unreg_ASUSDDNS)\.cgi\*?"\s*,', rows) is None)

# ---------------------------------------------------------------- the list function, compiled
gcc = shutil.which("gcc")
a = inj.find("static const char *const reaper_appdata[] = {")
b = inj.find("/* REAPER-STOCKDOOR: is this the address of a shipped = 2 row */", a)
if not gcc:
    print("note: no gcc on this machine - the compiled part is skipped")
elif a < 0 or b < a:
    check("the block to compile is found", False)
else:
    CASES = [("ajax_onboarding.asp", 1), ("/www/ajax_onboarding.asp", 1), ("AJAX_ONBOARDING.ASP", 1), ("ajax_onboarding.asp?x=1", 1),
             ("detect_firmware.asp", 1), ("a/b/ajax_openvpn_client_status.xml", 1), ("ajax_onboarding.aspx", 0),
             ("xajax_onboarding.asp", 0), ("ajax_status.xml", 0), ("ajax_onboarding.asp/x", 0), ("", 0), ("update.cgi", 0),
             ("detect_firmware.as", 0)]
    src = "#include <stdio.h>\n#include <string.h>\n#include <strings.h>\n" + inj[a:b] + \
          "int main(int c, char **v) { int i; for (i = 1; i < c; i++) putchar('0' + reaper_appdata_file(v[i]));\n" \
          " printf(\" %d%d%d%d\\n\", reaper_appdata_file(NULL), reaper_appdata_row(\"update.cgi*\"),\n" \
          "  reaper_appdata_row(\"set_security_update.cgi*\"), reaper_appdata_row(NULL)); return 0; }\n"
    d = tempfile.mkdtemp(prefix="appdata_")
    try:
        open(os.path.join(d, "t.c"), "w").write(src)
        for name, flags, onb in (("the list function", [], 1), ("...with the roll-back pages built", ["-DRTCONFIG_ROLLBACKFW"], 0)):
            exe = os.path.join(d, "t" + str(onb))
            r = subprocess.run([gcc, "-Wall", "-Werror", "-o", exe, os.path.join(d, "t.c")] + flags, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            check("%s compiles on the host without a warning" % name, r.returncode == 0, r.stdout.decode("utf-8", "replace")[-300:])
            if r.returncode:
                continue
            o = subprocess.run([exe] + [c[0] for c in CASES], stdout=subprocess.PIPE).stdout.decode().strip()
            want = "".join(str(w if (onb or "onboarding" not in n.lower()) else 0) for n, w in CASES) + " 0100"
            check("%s: 13 names (path, case, query, look-alikes), NULL, and the row pattern" % name, o == want, (o, want))
    finally:
        shutil.rmtree(d, ignore_errors=True)

print("\n%s: %d failed" % ("FAIL" if fails else "PASS", len(fails)))
sys.exit(1 if fails else 0)
