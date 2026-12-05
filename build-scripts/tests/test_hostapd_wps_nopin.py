#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""hostapd offers the router's AP PIN to an outside registrar only while the WPS switch is on (2026-12-03).

WHY THIS EXISTS. Field report, RT-BE88U, WPS off on the page (wps_enable 0), no AiMesh node: the
AiMesh onboarding network (wl0.4 - WPA2-PSK, bridged into the main LAN) still had WPS configured in
/tmp/wl0_hapd.conf (wps_state=2, a static ap_pin), while the main network's section read disabled.
Open source: rc/init.c set_onboarding_vif_security() leaves that network's wps_mode "enabled"
whatever the WPS switch says, and ap_pin is nvram wps_device_pin, one PIN for every BSS. So an
outside registrar could run the PIN exchange against that BSS, and a right PIN returns its key,
with the switch off.

THE FIX (REAPER-WPS-NOPIN). src/ap/eap_user_db.c hostapd_get_eap_user() is the one place where the
AP PIN becomes the EAP-WSC password of a peer that identifies as a registrar. It now sets the
password only when nvram wps_enable is exactly "1". Without a password hostapd is in its own
"no AP PIN" state: eap_server_wsc.c starts the method with no PIN (M1 only) and wps_enrollee.c
refuses M2 without a device password. The enrollee identity (push button, the internal registrar:
AiMesh onboarding and the WPS page's own methods) is a different branch and is not touched. The
value is read at each exchange, so a reloaded config or a PIN set over the control interface does
not bring it back while the switch is off.

WHAT IT DOES. Reads the source: the helper, the gate, the untouched enrollee branch and the
premises the fix rests on (no other reader of ap_pin reaches a peer; libnvram is linked). Then
compiles the helper and the gate, as they stand in the source, into a host program and runs them
over the values wps_enable can hold. A negative self-test puts the stock lines back and expects
the gate check to fail.

Exit 0 pass, 1 fail, 77 skipped (no tree: release/src/router as argv[1] or REAPER_ROUTER_SRC)."""
import os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
HD = os.path.normpath(os.path.join(SRC, "..", "..", "src-rt-5.04behnd.4916", "bcmdrivers", "broadcom", "net",
                                   "wl", "impl103", "main", "components", "opensource", "router_tools",
                                   "hostapd")) if SRC else ""
EUD = os.path.join(HD, "src", "ap", "eap_user_db.c")
if not HD or not os.path.isfile(EUD):
    skip("no hostapd tree (argv[1] = release/src/router, or REAPER_ROUTER_SRC)")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:300] if detail else ""))

def rd(*parts):
    return open(os.path.join(HD, *parts), encoding="utf-8", errors="replace").read()

def nocomment(s):
    return re.sub(r"/\*.*?\*/", "", s, flags=re.S)

eud = rd("src", "ap", "eap_user_db.c")

# --- the helper ---------------------------------------------------------------------------------
mh = re.search(r"static int reaper_wps_switch_on\(void\)\n\{\n.*?\n\}\n", eud, re.S)
helper = mh.group(0) if mh else ""
check("reaper_wps_switch_on() found", bool(helper))
hc = nocomment(helper)
check("the helper reads nvram wps_enable and takes exactly \"1\" as on",
      'nvram_get("wps_enable")' in hc and "v && v[0] == '1' && v[1] == 0" in hc, hc)
check("nvram_get is declared in the file (no nvram header on the hostapd include path)",
      "extern char *nvram_get(const char *name);" in eud)

# --- the function ---------------------------------------------------------------------------------
mf = re.search(r"\nhostapd_get_eap_user\(struct hostapd_data \*hapd, const u8 \*identity,\n.*?\n#endif /\* CONFIG_WPS \*/\n",
               eud, re.S)
fn = mf.group(0) if mf else ""
check("hostapd_get_eap_user() WPS part found", bool(fn))

def gated(f):
    """the registrar's password is set in one place only, and only with the PIN present and the switch on"""
    c = nocomment(f)
    return (c.count("wsc_registrar.password =") == 1 and c.count("wsc_registrar.password_len =") == 1 and
            re.search(r"if \(conf->ap_pin && reaper_wps_switch_on\(\)\) \{\s*"
                      r"wsc_registrar\.password = \(u8 \*\) conf->ap_pin;\s*"
                      r"wsc_registrar\.password_len = os_strlen\(conf->ap_pin\);\s*\}", c) is not None)

check("the AP PIN becomes the registrar password only behind the WPS switch", gated(fn))
fc = nocomment(fn)
order = [fc.find(s) for s in ("os_memset(&wsc_registrar, 0, sizeof(wsc_registrar));",
                              "if (conf->ap_pin && reaper_wps_switch_on())",
                              "return &wsc_registrar;")]
check("the record is zeroed before the gate and returned after it (no password = NULL, length 0)",
      all(o >= 0 for o in order) and order == sorted(order), order)
me = re.search(r"WSC_ID_ENROLLEE_LEN\) == 0\) \{\n(.*?)\n\t\}\n", fc, re.S)
enr = me.group(1) if me else ""
check("the enrollee branch (push button, internal registrar) is untouched: no password, no switch test",
      bool(enr) and "password" not in enr and "reaper_" not in enr and "return &wsc_enrollee;" in enr, enr)
check("the refusal leaves a debug line that names the interface",
      'reaper: WPS: AP PIN not offered on %s' in fn and "conf->iface" in fc)

# --- premises -------------------------------------------------------------------------------------
wsc = nocomment(rd("src", "eap_server", "eap_server_wsc.c"))
check("premise: EAP-WSC takes its PIN from the user record only (cfg.pin = sm->user->password)",
      wsc.count("cfg.pin =") == 1 and "cfg.pin = sm->user->password;" in wsc and
      "sm->user == NULL || sm->user->password == NULL" in wsc)
enrl = nocomment(rd("src", "wps", "wps_enrollee.c"))
check("premise: an AP without a device password refuses the registrar's M2",
      re.search(r"if \(wps->wps->ap &&\s*\(\(wps->wps->ap_setup_locked && wps->wps->ap_setup_locked != 2\) \|\|\s*"
                r"wps->dev_password == NULL\)\) \{[^}]*wps->state = SEND_WSC_NACK;", enrl) is not None)
readers = []
for root, _dirs, files in os.walk(os.path.join(HD, "src")):
    for f in files:
        if f.endswith(".c"):
            p = os.path.join(root, f)
            t = nocomment(open(p, encoding="utf-8", errors="replace").read())
            if re.search(r"\bap_pin\b", t):
                readers.append(os.path.relpath(p, os.path.join(HD, "src")).replace(os.sep, "/"))
built = sorted(r for r in readers if not r.startswith("wps/wps_upnp"))	# the UPnP files are not built (below)
check("premise: outside the UPnP files ap_pin is read in three files only (config free, this gate, the WPS glue)",
      built == ["ap/ap_config.c", "ap/eap_user_db.c", "ap/wps_hostapd.c"], sorted(readers))
glue = nocomment(rd("src", "ap", "wps_hostapd.c"))
mu = re.search(r"#ifdef CONFIG_WPS_UPNP\n(?:(?!#endif /\* CONFIG_WPS_UPNP \*/).)*?ctx->ap_pin = os_strdup\(hapd->conf->ap_pin\);",
               glue, re.S)
check("premise: the glue hands the PIN on only in its UPnP part", bool(mu) and glue.count("os_strdup(hapd->conf->ap_pin)") == 1)
cfgf = rd("hostapd", "brcm.config")
check("premise: the build has WPS without the UPnP external-registrar part",
      re.search(r"^CONFIG_WPS=y", cfgf, re.M) is not None and re.search(r"^CONFIG_WPS_UPNP=y", cfgf, re.M) is None)
mk = rd("hostapd", "Makefile")
check("premise: hostapd links libnvram", re.search(r"^LDFLAGS \+=.*-lnvram\b", mk, re.M) is not None)

# --- behaviour: the helper and the gate as they stand in the source ---------------------------------
mg = re.search(r"\t\tif \(conf->ap_pin && reaper_wps_switch_on\(\)\) \{.*?\n\t\t\}\n(?=\t\treturn &wsc_registrar;)", fn, re.S)
gate = mg.group(0) if mg else ""
check("gate block extracted for the host run", bool(gate))
cc = shutil.which("gcc") or shutil.which("cc")
if not cc:
    check("a C compiler is available for the host run", False, "no gcc / cc")
elif helper and gate:
    prog = r'''
#include <stdio.h>
#include <string.h>
#include <stddef.h>
typedef unsigned char u8;
#define os_strlen strlen
#define MSG_DEBUG 0
static int said;
static void wpa_printf(int level, const char *fmt, ...) { (void) level; (void) fmt; said++; }
static const char *NV;
char *nvram_get(const char *name) { return strcmp(name, "wps_enable") ? NULL : (char *) NV; }
struct hostapd_eap_user { u8 *password; size_t password_len; };
struct hostapd_bss_config { char *ap_pin; char iface[17]; };
''' + helper + r'''
static struct hostapd_eap_user *get(const struct hostapd_bss_config *conf)
{
	static struct hostapd_eap_user wsc_registrar;
	memset(&wsc_registrar, 0, sizeof(wsc_registrar));
''' + gate + r'''
	return &wsc_registrar;
}
int main(void)
{
	static const char *vals[] = { NULL, "", "0", "1", "10", "1 ", "2", "on" };
	static char pin[] = "12345670";
	struct hostapd_bss_config c;
	struct hostapd_eap_user *u;
	unsigned i;
	memset(&c, 0, sizeof(c));
	strcpy(c.iface, "wl0.4");
	for (i = 0; i < sizeof(vals) / sizeof(vals[0]); i++) {
		NV = vals[i]; c.ap_pin = pin; said = 0;
		u = get(&c);
		printf("%s|%d|%d|%d\n", vals[i] ? vals[i] : "(unset)", u->password != NULL, (int) u->password_len, said);
	}
	NV = "1"; c.ap_pin = NULL; said = 0;
	u = get(&c);
	printf("nopin|%d|%d|%d\n", u->password != NULL, (int) u->password_len, said);
	return 0;
}
'''
    d = tempfile.mkdtemp(prefix="wpsnopin_")
    try:
        with open(os.path.join(d, "t.c"), "w", encoding="utf-8", newline="\n") as f:
            f.write(prog)
        r = subprocess.run([cc, "-Wall", "-Werror", "-o", os.path.join(d, "t"), os.path.join(d, "t.c")],
                           capture_output=True, text=True)
        check("the helper and the gate compile on the host without a warning", r.returncode == 0, r.stderr)
        if r.returncode == 0:
            out = subprocess.run([os.path.join(d, "t")], capture_output=True, text=True).stdout.strip().split("\n")
            got = dict((ln.split("|")[0], ln.split("|")[1:]) for ln in out if "|" in ln)
            want = {"(unset)": ["0", "0", "1"], "": ["0", "0", "1"], "0": ["0", "0", "1"], "1": ["1", "8", "0"],
                    "10": ["0", "0", "1"], "1 ": ["0", "0", "1"], "2": ["0", "0", "1"], "on": ["0", "0", "1"],
                    "nopin": ["0", "0", "0"]}
            check("switch on (\"1\"): the PIN is the registrar password, length 8, no refusal line", got.get("1") == want["1"], got.get("1"))
            off = [k for k in want if k not in ("1", "nopin")]
            check("switch off or any other value: no password, length 0, one refusal line",
                  all(got.get(k) == want[k] for k in off), dict((k, got.get(k)) for k in off))
            check("switch on with no PIN in the config: no password and no refusal line", got.get("nopin") == want["nopin"], got.get("nopin"))
    finally:
        shutil.rmtree(d, ignore_errors=True)

# --- negative self-test ---------------------------------------------------------------------------
stock = re.sub(r"\t\t/\* reaper 2026-12-03 \(field report, REAPER-WPS-NOPIN\): the AP PIN is offered only.*?"
               r"\n\t\t\}\n(?=\t\treturn &wsc_registrar;)",
               "\t\twsc_registrar.password = (u8 *) conf->ap_pin;\n"
               "\t\twsc_registrar.password_len = conf->ap_pin ?\n\t\t\tos_strlen(conf->ap_pin) : 0;\n", fn, flags=re.S)
check("self-test: the stock function fails the gate check", stock != fn and not gated(stock))

print("\n%d failure(s)" % len(fails))
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
