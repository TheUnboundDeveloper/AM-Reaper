#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ASUS DDNS (asuscomm.com, WWW.ASUS.COM / WWW.ASUS.COM.CN) is unreachable on Reaper.

WHY THIS EXISTS. Owner decision 2026-10-23: asuscomm is removed fully (de-cloud). The stock DDNS page
already hid the option, but rc still ran it, so a box with it saved could not be edited, and the ASUS
app's remote-control switch (enable_remote_control.cgi) silently created <name>.asuscomm.com.

WHAT IT CHECKS (static, against the router source tree):
  - rc/init.c clears a saved WWW.ASUS.COM or WWW.ASUS.COM.CN at boot (DDNS off, server + hostname
    empty) and logs it;
  - rc/services.c start_ddns() refuses any WWW.ASUS.COM* server before the update is built - this
    also covers the AiDisk register path, which hard-codes the server;
  - httpd/web.c enable_remote_control.cgi is gone (v3.8.4: row and handler removed with the unused app addresses);
  - unreg_ASUSDDNS.cgi (row and handler) is gone.
2026-11-13 (owner): the dead code behind these paths is deleted - asusddns_unregister() and its service
handlers, the token client rc/asus_ddns.c and its call / declaration / link, the watchdog's ASUS branches,
Warden's ASUS DDNS seed; the inadyn asuscomm plugins compile to nothing. The boot clean-up and start_ddns()'s
refusal stay: they are what handles an old backup that still carries an ASUS DDNS setup.
Exit 0 pass, 1 fail, 77 skipped (no router source tree - argv[1] or REAPER_ROUTER_SRC).
"""
import os, re, sys

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "services.c")):
    skip("no router source tree (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:300] if detail else ""))

def rd(rel):
    return open(os.path.join(SRC, rel), encoding="utf-8", errors="replace").read()

def compiled_out(text, needle):
    """True when every occurrence of needle sits inside an #if 0 block"""
    out = []
    for m in re.finditer(re.escape(needle), text):
        depth0, stack = False, []
        for line in text[:m.start()].split("\n"):
            s = line.strip()
            if re.match(r"#\s*if", s):
                stack.append(bool(re.match(r"#\s*if\s+0\b", s)))
            elif re.match(r"#\s*endif", s) and stack:
                stack.pop()
        out.append(any(stack))
    return bool(out) and all(out)

init = rd("rc/init.c")
i = init.find('if(!strncmp(nvram_safe_get("ddns_server_x"), "WWW.ASUS.COM", 12)){')
blk = init[i:init.find("\t}\n", i)]
check("boot clears any saved WWW.ASUS.COM* setup, with a log line",
      i >= 0 and 'nvram_set("ddns_enable_x", "0");' in blk and 'nvram_set("ddns_server_x", "");' in blk
      and 'nvram_set("ddns_hostname_x", "");' in blk and "reaper_log(LOG_WARNING, " in blk)

sv = rd("rc/services.c")
a = sv.find("start_ddns(char *caller, int isAidisk)")
body = sv[a:sv.find("\n}\n", a)]
g = body.find('if (strncmp(server, "WWW.ASUS.COM", 12) == 0) {')
check("start_ddns refuses WWW.ASUS.COM* right after the server is chosen (AiDisk path included)",
      g >= 0 and body.find('server = "WWW.ASUS.COM";') < g and "return -1;" in body[g:g + 300]
      and g < body.find("inadyn"))

web = rd("httpd/web.c")
# v3.8.4 (REAPER-UNUSED-V384B): the address and its handler are gone - no page called it and the phone app is not a
# supported client - so nothing is left that could write an ASUS DDNS setup from a request. Before v3.8.4 this
# test read the handler's body (never WWW.ASUS.COM, DDNS on only for another provider with a hostname).
check("enable_remote_control.cgi (row and handler) is gone: no request can switch remote access and DDNS on",
      '"enable_remote_control.cgi"' not in web.replace('REAPER-UNUSED-V384B: "enable_remote_control.cgi"', "")
      and "do_enable_remote_control_cgi(char *url, FILE *stream)" not in web
      and 'nvram_set("ddns_server_x", "WWW.ASUS.COM")' not in web)
check("unreg_ASUSDDNS.cgi row and handler are deleted (were compiled out until 2026-11-13)",
      "unreg_ASUSDDNS" not in web)

# ---- 2026-11-13: the dead code itself is deleted (owner: "remove it fully")
svc = rd("rc/services.c")
check("asusddns_unregister() and its two service handlers are gone",
      "asusddns_unregister" not in svc and '"aidisk_asusddns_register"' not in svc)
check("the ASUS DDNS token client and every call / declaration / link of it are gone",
      not os.path.exists(os.path.join(SRC, "rc", "asus_ddns.c")) and "update_asus_ddns_token" not in svc
      and "update_asus_ddns_token" not in rd("rc/rc.c") and "update_asus_ddns_token" not in rd("rc/rc.h")
      and "asus_ddns" not in rd("rc/Makefile"))
check("the watchdog has no ASUS DDNS branch left", "WWW.ASUS.COM" not in rd("rc/watchdog.c"))
check("Warden's ASUS DDNS seed is gone (the Let's Encrypt seed stays)",
      "RW_ASUSDDNS_IP" not in rd("rc/rwarden.c") and "RW_LE_IPS" in rd("rc/rwarden.c"))
for pl in ("asuscomm.c", "asuscommv2.c"):
    t = rd(os.path.join("inadyn", "plugins", pl))
    check("inadyn %s compiles to nothing (its body inside #ifdef REAPER_ASUSCOMM_PLUGIN, never defined)" % pl,
          t.startswith("/* reaper 2026-11-13: ASUS DDNS") and "#ifdef REAPER_ASUSCOMM_PLUGIN\n" in t[:600]
          and t.rstrip().endswith("#endif /* REAPER_ASUSCOMM_PLUGIN */"))
check("nothing in the router tree defines REAPER_ASUSCOMM_PLUGIN",
      "REAPER_ASUSCOMM_PLUGIN" not in rd("Makefile") and "REAPER_ASUSCOMM_PLUGIN" not in rd(os.path.join("inadyn", "src", "Makefile.in")))

if fails:
    print("\n".join("FAIL: " + f for f in fails)); sys.exit(1)
print("PASS test_asuscomm_removed")
