#!/usr/bin/env python3
"""Text a device sends is shown as text (review 2026-12-10: B-5, B-1, B-3, A-8, B-2 and the rule for kept stock pages).

WHY.
  B-5  A device that asks to be added to the mesh announces its own model name. get_onboardinglist printed it with a
       bare %s and the kept setup wizard wrote it with .html(): a name holding markup became markup on the admin's
       screen, and a name holding a double quote or a TAB made the reply invalid, so the Add Node window stayed empty
       while that device was near. The wizard also started a search by itself for "?flag=amas_addNode".
       (REAPER-OBLIST-ESC, REAPER-OBLIST-TEXT, REAPER-OBLIST-NOFLAG)
  B-1  The stock Network page stayed open by its address and wrote a node's location and model name as markup.
       (REAPER-SDN-NODETEXT, REAPER-STOCKDOOR, REAPER-LOC-PLAIN)
  B-3  get_cfg_clientlist left control bytes in the location and SSID fields, printed a wired client's address
       unchecked, and cut a node's record in the middle when it did not fit its buffer. (REAPER-CFGCL-ESC2)
  A-8  Two .xml pages are one raw dump of a file outsiders write into, and were served as text/xml.
       (REAPER-DUMP-PLAIN2)
  B-2  The sign-in page loaded chdom.json from the redirect name as a SCRIPT, before sign-in. (REAPER-REDIR-PROBE)
  And the rule behind them: a stock page the image keeps is judged like a CGI when the request comes from another
  site. (REAPER-XSITE-PAGE, REAPER-XSITE-XML)

WHAT IT DOES. Cuts ej_get_onboardinglist() with its helpers out of httpd/web.c, builds it on the host against the
tree's json-c and replays hostile announcements: every reply must parse as JSON and hold no '<'. Cuts the client-list
helpers and runs them with a TAB, a '%', a bad MAC address and an over-long record. Builds httpd/reaper_inject.c with
stub headers and asks reaper_kept_stock_page() about kept and not-kept names. Runs the page helpers (the wizard's name
helper, the AiMesh location check, the sign-in probe) in node when node is installed. Then the static pins.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router - or no cc)."""
import glob, json, os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "httpd", "web.c")) or not os.path.isfile(os.path.join(SRC, "httpd", "reaper_inject.c")):
    skip("no router tree with httpd/web.c (argv[1] or REAPER_ROUTER_SRC)")
CC = shutil.which("cc") or shutil.which("gcc")
if not CC:
    skip("no C compiler on the host")
NODE = shutil.which("node") or shutil.which("nodejs")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:600] if detail else ""))

def rd(*rel):
    p = os.path.join(SRC, *rel)
    return open(p, encoding="latin1").read() if os.path.isfile(p) else ""

def cut(text, start, end="\n}\n"):
    a = text.find(start)
    b = text.find(end, a + len(start)) if a >= 0 else -1
    return text[a:b + len(end)] if 0 <= a < b else ""

def run(cmd, timeout=20, **kw):
    try:
        return subprocess.run(cmd, capture_output=True, timeout=timeout, **kw)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, b"", b"TIMEOUT")

def node_json(script, arg, timeout=20):
    """run a node script with one JSON argument; its stdout is JSON"""
    r = run([NODE, "-e", script, json.dumps(arg)], timeout=timeout)
    try:
        return json.loads(r.stdout.decode("utf-8", "replace"))
    except Exception:
        return {"_error": (r.stdout + r.stderr).decode("latin1")[-400:]}

web = rd("httpd", "web.c")
hc = rd("httpd", "httpd.c")
inj = rd("httpd", "reaper_inject.c")

# ------------------------------------------------------------------------------------------------ B-5: static
a = web.find("#define AIMESH_LOG_GAP")
e = web.find("ej_get_onboardinglist(int eid, webs_t wp, int argc, char **argv){")
e = web.find("\n}\n", e) + 3 if e > 0 else -1
emitter = web[a:e] if 0 <= a < e else ""
gk_esc = cut(web, "static void\ngk_json_esc(FILE *stream, const char *s)\n{")
check("B-5: the onboarding emitter and the JSON escaper can be cut out of web.c", bool(emitter and gk_esc))
check("B-5: no string of a device's report is printed with a bare %s any more (onboarding list, all-client list)",
      'websWrite(wp, "\\"%s\\":\\"%s\\"", key, json_object_get_string(val))' not in web)
i_clean = emitter.find("reaper_ob_model_clean(modelName);")
i_map = emitter.find("replace_productid(modelName")
i_log = emitter.find('logmessage("aimesh", "onboarding: node %s (%s) seen but no parent selected')
check("B-5: the model name is cleaned before it is mapped, logged or printed",
      0 < i_clean < i_map and (i_log < 0 or i_clean < i_log), (i_clean, i_map, i_log))
check("B-5: a candidate under a key that is no MAC address is skipped, and so is a parent that is none",
      "if (!reaper_ob_mac_ok(key))" in emitter and "if (reaper_ob_mac_ok(reMac)) {" in emitter)
allc = cut(web, "ej_get_allclientlist(int eid, webs_t wp, int argc, char **argv){")
check("B-5: get_allclientlist prints a node's report through the escaper too",
      bool(allc) and 'gk_json_esc(wp, sv ? sv : "");' in allc)

# ------------------------------------------------------------------------------------------------ B-3: static
KEYS15 = ["alias", "icon_model_name", "ap2g_ssid", "ap5g_ssid", "ap5g1_ssid", "ap6g_ssid", "ap6g1_ssid", "pap2g_ssid",
          "pap5g_ssid", "pap6g_ssid", "ap2g_ssid_fh", "ap5g_ssid_fh", "ap5g1_ssid_fh", "ap6g_ssid_fh", "ap6g1_ssid_fh"]
bad = [k for k in KEYS15 if web.count('reaper_cfgcl_kv(wp, "%s", ' % k) != 1]
check("B-3: the location, the icon name and the thirteen SSID fields go through reaper_cfgcl_kv(), once each", not bad, bad)
bad = [k for k in KEYS15 if ('websWrite(wp, "\\"%s\\":\\"%%s\\",' % k) in web]
check("B-3: none of the fifteen is printed with a bare %s any more", not bad, bad)
cfg = cut(web, "ej_get_cfg_clientlist(int eid, webs_t wp, int argc, char **argv){")
check("B-3: the location is printed from the raw text, not from the copy with every '%' doubled",
      'reaper_cfgcl_kv(wp, "alias", strlen(alias_buf) ? alias_buf : rmac_buf);' in cfg)
i_ok = cfg.find("if (!reaper_cfgcl_mac_ok(s))")
i_pr = cfg.find('p += snprintf(p, (size_t)(macList + sizeof(macList) - p), "\\"%s\\"", s);')
check("B-3: a wired client's address is printed only after the MAC shape check, and the comma follows what was printed",
      0 < i_ok < i_pr and re.search(r"if \(!reaper_cfgcl_mac_ok\(s\)\)[^\n]*\n\s*continue;", cfg) is not None
      and 'if (p > macList + 1) p += snprintf(p, (size_t)(macList + sizeof(macList) - p), ",");' in cfg, (i_ok, i_pr))
BLOBS = ["config_buf", "capability_buf", "wired_port_buf", "plc_status_buf", "moca_status_buf", "mlo_status_buf",
         "misc_info_buf", "band_info_buf"]
bad = [b for b in BLOBS if cfg.count("reaper_cfgcl_blob(%s, sizeof(%s), " % (b, b)) != 1]
check("B-3: the eight node records are copied whole or not at all (reaper_cfgcl_blob)", not bad, bad)
check("B-3: no node record is copied with a cutting snprintf / strlcpy of json-c text any more",
      not re.search(r"(snprintf|strlcpy)\((%s),[^\n]*json_object_to_json_string_ext" % "|".join(BLOBS), cfg))
check("B-3: the band record is cleared for every node, before the test for its file",
      0 < cfg.find("memset(band_info_buf, 0, sizeof(band_info_buf));") < cfg.find("if (bandInfoObj) {"))
check("B-3: the buffer that takes the settings text with every '%' doubled holds twice its source",
      "char config_buf[4096], config_conv_buf[8192];" in cfg)

# ------------------------------------------------------------------------------------------------ A-8: static
def table_rows():
    m = re.search(r"struct mime_handler mime_handlers\[\] =\s*\{(.*?)\n\};", web, re.S)
    txt = re.sub(r'"(?:\\.|[^"\\\n])*"|/\*.*?\*/|//[^\n]*', lambda x: x.group(0) if x.group(0).startswith('"') else " ",
                 m.group(1), flags=re.S) if m else ""
    return re.findall(r'^\s*\{\s*"([^"]+)"\s*,\s*"([^"]*)"\s*,\s*\w+\s*,\s*\w+\s*,\s*(\w+)\s*,\s*(\w+)\s*\}', txt, re.M)
rows = table_rows()
names = [r[0] for r in rows]
check("A-8: mime_handlers[] found", len(rows) > 200, len(rows))
for page in ("ajax_ipsec_log.xml", "ajax_vpnserver_client_status.xml"):
    mine = [r for r in rows if r[0] == page]
    check("A-8: %s has a row of its own: text/plain, through do_ej, with sign-in" % page,
          len(mine) == 1 and mine[0][1] == "text/plain; charset=utf-8" and mine[0][2] == "do_ej" and mine[0][3] == "do_auth", mine)
    check("A-8: that row stands before the **.xml catch-all (the first match wins)",
          page in names and "**.xml" in names and names.index(page) < names.index("**.xml"))
    body = rd("www", page)
    check("A-8: %s is still one dump of one file and nothing else that runs" % page,
          len(re.findall(r"<%", body)) == 1 and re.search(r'<%\s*nvram_dump\("[A-Za-z0-9_.]+",\s*""\);\s*%>', body) is not None, body[:200])
check("A-8: the two readers take the reply as text (no responseXML in Reaper_VPNServer.asp / Reaper_VPNStatus.asp)",
      all(rd("www", p) and "responseXML" not in rd("www", p) for p in ("Reaper_VPNServer.asp", "Reaper_VPNStatus.asp")))

# ------------------------------------------------------------------------------------------------ B-5 / B-1 / B-2: pages, static
QIS = os.path.join("www", "sysdep", "FUNCTION", "QIS_V3")
wiz = rd(QIS, "QIS_wizard.htm")
plug = rd(QIS, "mobile", "js", "plugins.js")
check("B-5: QIS_wizard.htm has no 'case \"amas_addNode\"' entry; the entries Reaper uses are still there",
      bool(wiz) and 'case "amas_addNode"' not in wiz and "amas_newWindow_addNode = true" not in wiz
      and 'case "amasnode_page":' in wiz and 'case "sitesurvey_rep":' in wiz)
mine = sorted(glob.glob(os.path.join(SRC, "www", "Reaper_*.asp")) + glob.glob(os.path.join(SRC, "www", "reaper", "*.js"))
              + [os.path.join(SRC, "www", "reaper_shell.asp"), os.path.join(SRC, "www", "Main_ReaperDash.asp")])
named = [os.path.basename(p) for p in mine if os.path.isfile(p) and "amas_addNode" in open(p, encoding="latin1").read()]
check("B-5: no Reaper page or script names the removed flag", len(mine) > 50 and not named, named or len(mine))
helper = cut(plug, "function handle_ui_model_name(_model_name, _ui_model_name){")
check("B-5: the wizard's name helper can be cut out of plugins.js, and its three callers still go through it",
      bool(helper) and "handle_ui_model_name(nodeInfo.name, nodeInfo.ui_model_name)" in plug)

sdn = rd("www", "sysdep", "FUNCTION", "SDN", "SDN", "sdn.js")
check("B-1: sdn.js encodes the model name it puts into the hint line",
      '.replace("#MODELLIST", htmlEnDeCode.htmlEncode(get_model_name(node_info)))' in sdn
      and '.replace("#MODELLIST", get_model_name(node_info))' not in sdn)
check("B-1: sdn.js encodes a location that is no preset",
      "result.loc_text = htmlEnDeCode.htmlEncode(loc_text);" in sdn and "result.loc_text = loc_text;" not in sdn)
aim = rd("www", "Reaper_AiMesh.asp")
loc = cut(aim, "function locCheck(v){")
check("B-1: the AiMesh page's location check refuses angle brackets and control bytes (REAPER-LOC-PLAIN)",
      "if (/[<>]/.test(v)) return" in loc and r"if (/[\x00-\x1f\x7f]/.test(v)) return" in loc, loc[:300])

login = rd("www", "Main_Login.asp")
code = re.sub(r"/\*.*?\*/", " ", login, flags=re.S)	# the comment that tells the story may name the old file
check("B-2: the sign-in page probes the redirect address with probeRedirect(domainNameUrl), once",
      code.count("probeRedirect(domainNameUrl);") == 1 and "function probeRedirect(base){" in code)
check("B-2: it makes no script element and loads no chdom.json",
      bool(login) and "createElement('script')" not in login and 'createElement("script")' not in login
      and "chdom.json" not in code and "loadScript(" not in code)
check("B-2: the move itself and its time limit are the stock ones (chdom, loadScriptTimeout)",
      "var chdom = function(){" in code and "var loadScriptTimeout = false;" in code)

# ------------------------------------------------------------------------------------------------ the rule: static
check("rule: handle_request asks reaper_kept_stock_page() for the row being served, before the cross-site guard",
      hc.count("reaper_xsite_page = reaper_kept_stock_page(handler, file);") == 1
      and 0 < hc.find("reaper_xsite_page = reaper_kept_stock_page(handler, file);")
      < hc.find("reaper_xsite_cgi_refused(url, file, method, sec_fetch_site, useragent, do_ssl)"))
check("rule: a refused kept stock page is answered with the shell, anything else with the 403",
      re.search(r"if \(!reaper_xsite_page\) \{\s*send_error\( 403, \"Forbidden\", \(char\*\) 0, \"Cross-site request refused\.\" \);\s*"
                r"\} else \{[^\n]*\n\s*send_page\( 200, \"OK\", \(char\*\) 0, \"<script>top\.location\.replace\('/reaper_shell\.asp'\);</script>",
                hc) is not None)
guard = cut(hc, "static int reaper_xsite_cgi_refused(const char *url, const char *file, const char *method, const char *sfs, const char *ua, int tls)\n{")
check("rule: inside the guard a kept stock page and every .xml name are judged",
      "if (!hit && reaper_xsite_page)" in guard and 'hit = ext && !strcasecmp(ext, ".xml");' in guard)
check("B-1: httpd tells reaper_inject.c once per request whether the app opt-in applies",
      hc.count("reaper_inject_app(reaper_req_app);") == 1)

# ------------------------------------------------------------------------------------------------ builds and runs
JSONC = next((d for d in (os.path.join(SRC, "json-c"), os.environ.get("REAPER_JSONC_DIR", ""))
              if d and os.path.isfile(os.path.join(d, "json_object.c")) and os.path.isfile(os.path.join(d, "config.h"))), "")
JSRCS = ("arraylist.c", "debug.c", "json_c_version.c", "json_object.c", "json_object_iterator.c", "json_tokener.c",
         "json_util.c", "linkhash.c", "printbuf.c", "random_seed.c")

OB_PRE = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <stdarg.h>
#include "json.h"
typedef FILE *webs_t;
#define websWrite(wp, ...) fprintf(wp, __VA_ARGS__)
#define RTCONFIG_ODMPID 1
#define ONBOARDING_FILE_LOCK "onboarding"
#define ONBOARDING_LIST_JSON_PATH "onboarding.json"
#define FROM_WIRELESS 0x1
#define FROM_ETHERNET 0x2
static size_t strlcpy(char *d, const char *s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l >= n ? n - 1 : l; memcpy(d, s, c); d[c] = 0; } return l; }
static int nvram_get_int(const char *k) { (void)k; return 0; }
static long uptime(void) { return 1000; }
static int file_lock(const char *t) { (void)t; return 1; }
static void file_unlock(int l) { (void)l; }
static void logmessage(const char *tag, const char *fmt, ...) { va_list ap; fprintf(stderr, "LOG %s: ", tag); va_start(ap, fmt); vfprintf(stderr, fmt, ap); va_end(ap); fputc('\n', stderr); }
static void replace_productid(char *in, char *out, int n) { snprintf(out, n, "%s", in); }	/* closed code: a stand-in, same bytes */
'''
OB_MAIN = r'''
/* A stand-in for the mesh daemon: the announced bytes go into a JSON text with a bare %s, that text is parsed, and the
 * record is stored with json_object_new_string / json_object_to_file - the same json-c the router runs. */
static int daemon_store(const char *model, const char *misc)
{
	char msg[1024];
	json_object *root, *m, *file, *re, *nre;
	const char *mn;

	snprintf(msg, sizeof(msg), "{\"status\":2,\"00:00:5E:00:53:01\":{\"model_name\":\"%s\",\"tcode\":\"US/01\"}}", model);
	root = json_tokener_parse(msg);
	if (!root)
		return 0;	/* the daemon's own parser dropped the announcement */
	json_object_object_get_ex(root, "00:00:5E:00:53:01", &m);
	json_object_object_get_ex(m, "model_name", &m);
	mn = json_object_get_string(m);
	file = json_object_new_object(); re = json_object_new_object(); nre = json_object_new_object();
	{ char b[32]; snprintf(b, sizeof(b), "%s", mn ? mn : ""); json_object_object_add(nre, "model_name", json_object_new_string(b)); }
	json_object_object_add(nre, "rssi", json_object_new_int(-40));
	json_object_object_add(nre, "source", json_object_new_int(1));
	json_object_object_add(nre, "ts_eth", json_object_new_int64(0));
	json_object_object_add(nre, "tcode", json_object_new_string("US/01"));
	json_object_object_add(nre, "type", json_object_new_int(0));
	if (misc) json_object_object_add(nre, "misc_info", json_tokener_parse(misc));
	json_object_object_add(re, "00:00:5E:00:53:99", nre);
	json_object_object_add(file, "00:00:5E:00:53:01", re);
	json_object_to_file(ONBOARDING_LIST_JSON_PATH, file);
	json_object_put(file); json_object_put(root);
	return 1;
}
/* argv: dev <announced model name> <misc record text or empty>   |   raw <text of the list file> */
int main(int argc, char **argv)
{
	if (argc < 3) return 2;
	if (!strcmp(argv[1], "raw")) {
		FILE *f = fopen(ONBOARDING_LIST_JSON_PATH, "w");
		if (!f) return 2;
		fputs(argv[2], f); fclose(f);
	} else if (!daemon_store(argv[2], argc > 3 && argv[3][0] ? argv[3] : NULL))
		return 3;
	ej_get_onboardinglist(0, stdout, 0, NULL);
	return 0;
}
'''
CL_PRE = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include "json.h"
typedef FILE *webs_t;
#define websWrite(wp, ...) fprintf(wp, __VA_ARGS__)
static size_t strlcpy(char *d, const char *s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l >= n ? n - 1 : l; memcpy(d, s, c); d[c] = 0; } return l; }
'''
CL_MAIN = r'''
/* argv: kv <location> <ssid>   |   mac <text>...   |   blob <buffer size> <length of the string inside the record> */
int main(int argc, char **argv)
{
	int i;

	if (argc < 3) return 2;
	if (!strcmp(argv[1], "kv")) {
		printf("{");
		reaper_cfgcl_kv(stdout, "alias", argv[2]);
		reaper_cfgcl_kv(stdout, "ap2g_ssid", argc > 3 ? argv[3] : "");
		printf("\"end\":1}");
	} else if (!strcmp(argv[1], "mac")) {
		for (i = 2; i < argc; i++)
			printf("%d", reaper_cfgcl_mac_ok(argv[i]));
		printf("%d", reaper_cfgcl_mac_ok(NULL));
	} else if (argc > 3) {
		size_t n = (size_t)atoi(argv[2]);
		int len = atoi(argv[3]);
		char *dst = malloc(n + 16), *big = calloc(1, (size_t)len + 1);
		json_object *o = json_object_new_object();

		memset(dst, 'Z', n + 16);	/* a byte written past the buffer shows */
		memset(big, 'A', (size_t)len);
		json_object_object_add(o, "p", json_object_new_string(big));
		reaper_cfgcl_blob(dst, n, o);
		for (i = 0; i < 16; i++)
			if (dst[n + i] != 'Z') { printf("OVERRUN"); return 1; }
		printf("{\"wired_port\":%s}", strlen(dst) ? dst : "{}");	/* as the caller prints it */
		dst[0] = 'x';
		reaper_cfgcl_blob(dst, n, NULL);
		printf("\n%d", (int)strlen(dst));
	}
	return 0;
}
'''
INJ_MAIN = r'''
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "httpd.h"
#include "reaper_inject.h"
char *nvram_get(const char *n) { (void)n; return ""; }
int nvram_match(const char *n, const char *v) { const char *e = getenv("NODE"); return !strcmp(n, "re_mode") && e && !strcmp(e, "1") && !strcmp(v, "1"); }
int reaper_req_authed = 1;
static void out(char *file, FILE *f) { (void)file; fputs("<html><head></head><body>STOCK</body></html>", f); }
/* argv: kept <name>...   |   page|app <name> */
int main(int argc, char **argv)
{
	struct mime_handler h = { "**.htm*", "text/html", NULL, NULL, out, NULL }, x = { "**.xml", "text/xml", NULL, NULL, out, NULL },
			   c = { "**.cgi", "text/html", NULL, NULL, out, NULL };
	int i;

	if (argc < 3) return 2;
	if (!strcmp(argv[1], "kept")) {
		for (i = 2; i < argc; i++)
			printf("%d", reaper_kept_stock_page(strstr(argv[i], ".xml") ? &x : strstr(argv[i], ".cgi") ? &c : &h, argv[i]));
		printf("%d%d", reaper_kept_stock_page(NULL, "QIS_wizard.htm"), reaper_kept_stock_page(&h, NULL));
		return 0;
	}
	reaper_inject_app(!strcmp(argv[1], "app"));
	reaper_output(&h, argv[2], stdout);
	return 0;
}
'''

KEPT = ["QIS_wizard.htm", "QIS_wizard.htm?flag=amas_addNode", "mobile/pages/amassearch_page.html", "aimesh/aimesh_led_sched.html",
        "AiMesh_Node_FirmwareUpgrade.asp", "start_apply.htm"]
NOT_KEPT = ["reaper_shell.asp", "Main_ReaperDash.asp", "Reaper_Firewall.asp", "Reaper_QoS.asp", "Main_Login.asp", "Main_Password.asp",
            "blocking.asp", "error_page.htm", "user3.asp", "ext/x.htm", "user/y.asp", "Advanced_Wireless_Content.asp", "index.asp",
            "SDN/sdn.html", "SDN/mlo.html", "internet_speed.html", "ajax_status.xml", "netool.cgi", "state.js"]

with tempfile.TemporaryDirectory() as td:
    # -------------------------------------------------------------------------------------------- json-c, once
    jobjs = []
    if JSONC:
        srcs = [os.path.join(JSONC, x) for x in JSRCS if os.path.isfile(os.path.join(JSONC, x))]
        r = run([CC, "-w", "-O1", "-I" + JSONC, "-c"] + srcs, timeout=120, cwd=td)
        jobjs = sorted(glob.glob(os.path.join(td, "*.o")))
        check("the tree's json-c builds on the host", r.returncode == 0 and len(jobjs) == len(srcs), r.stderr.decode("latin1")[-600:])
        if r.returncode != 0:
            jobjs = []
    else:
        print("note: no json-c source next to the tree (or REAPER_JSONC_DIR) - the two runs that need it are skipped")

    # -------------------------------------------------------------------------------------------- B-5: the emitter, run
    if jobjs and emitter and gk_esc:
        c = os.path.join(td, "ob.c"); exe = os.path.join(td, "ob")
        open(c, "w", encoding="latin1", newline="\n").write(OB_PRE + gk_esc + "\n" + emitter + OB_MAIN)
        r = run([CC, "-w", "-O1", "-I" + JSONC, "-o", exe, c] + jobjs + ["-lm"], timeout=120)
        check("B-5: the cut onboarding emitter builds on the host", r.returncode == 0, r.stderr.decode("latin1")[-900:])
        if r.returncode == 0:
            def emit(*args):
                """-> (the reply parsed or None, the reply text, exit code)"""
                r = run([exe] + list(args), cwd=td)
                out = r.stdout.decode("latin1")
                try:
                    j = json.loads(out, strict=True)
                except Exception:
                    j = None
                return j, out, r.returncode
            def cand(j):
                try:
                    return j["00:00:5E:00:53:01"]["00:00:5E:00:53:99"]
                except Exception:
                    return {}
            NONMAC = '{"00:00:5E:00:53:01":{"<b>k</b>\\"":{"model_name":"X","ts_eth":0,"rssi":-40,"source":1,"type":0}}}'
            NONPAR = '{"p\\"<i>":{"00:00:5E:00:53:99":{"model_name":"X","ts_eth":0,"rssi":-40,"source":1,"type":0}}}'
            CASES = [  # what, argv, the model name the page must get (None: no candidate at all)
                ("an honest candidate", ["dev", "RT-AX88U_PRO", ""], "RT-AX88U_PRO"),
                ("a real name with '+', '.', brackets and a space", ["dev", "RT-AC1200G+ (v2.1)", ""], "RT-AC1200G+ (v2.1)"),
                ("markup, 31 bytes", ["dev", "<img src=x onerror=__h.push(1)>", ""], " img src x onerror __h.push(1) "),
                ("a script loader", ["dev", "<script src=//h.example></scr>", ""], " script src   h.example   scr "),
                ("an escaped double quote", ["dev", 'a\\"b', ""], "a b"),
                ("a u-escape of '<'", ["dev", "\\u003cb\\u003ex", ""], " b x"),
                ("a TAB", ["dev", "RT\tX", ""], "RT X"),
                ("a bare double quote (the daemon's own parser drops it)", ["dev", 'RT"X', ""], None),
                ("a misc record holding markup", ["dev", "RT-AX58U", '{"1":"<img src=x>&"}'], "RT-AX58U"),
                ("a misc record that does not parse", ["dev", "RT-AX58U", '{"1":"abc'], "RT-AX58U"),
                ("a misc record longer than the 256-byte buffer it is copied into", ["dev", "RT-AX58U", '{"1":"%s"}' % ("A" * 300)], "RT-AX58U"),
                ("a list file whose candidate key is no MAC address", ["raw", NONMAC], None),
                ("a list file whose parent key is no MAC address", ["raw", NONPAR], None),
            ]
            for what, args, want in CASES:
                j, out, rc = emit(*args)
                dropped = rc == 3 and out == ""
                got = cand(j).get("model_name") if j else None
                check("B-5 run: %s - the reply is JSON, holds no '<', and the name is %r" % (what, want),
                      (dropped and want is None) or (rc == 0 and isinstance(j, dict) and "<" not in out and got == want
                                                     and cand(j).get("ui_model_name") == want), out[:300] or rc)
            j, out, rc = emit("dev", "RT-AX58U", '{"1":"<img src=x>&"}')
            check("B-5 run: markup inside a misc record leaves as u-escapes and comes back as the same text",
                  "\\u003cimg src=x\\u003e\\u0026" in out and cand(j).get("misc_info") == {"1": "<img src=x>&"}, out[:300])
            for what, misc in (("does not parse", '{"1":"abc'), ("is longer than its buffer", '{"1":"%s"}' % ("A" * 300))):
                j, out, rc = emit("dev", "RT-AX58U", misc)
                check("B-5 run: a misc record that %s is an empty record, never a missing value" % what,
                      j is not None and cand(j).get("misc_info") == {} and ",}" not in out, out[-120:])
            j, out, rc = emit("raw", NONMAC)
            check("B-5 run: the record under a key that is no MAC address is left out whole", j == {}, out[:200])
            j, out, rc = emit("dev", "RT-AX88U_PRO", "")
            check("B-5 run: an honest candidate keeps every field (rssi, source, tcode, type, misc_info)",
                  cand(j).get("rssi") == -40 and cand(j).get("source") == 1 and cand(j).get("tcode") == "US/01"
                  and cand(j).get("type") == 0 and cand(j).get("misc_info") == {}, out[:300])

    # -------------------------------------------------------------------------------------------- B-3: the helpers, run
    kv = cut(web, "static void reaper_cfgcl_kv(webs_t wp, const char *key, const char *val)\n{")
    mac = cut(web, "static int reaper_cfgcl_mac_ok(const char *s)\n{")
    blob = cut(web, "static void reaper_cfgcl_blob(char *dst, size_t n, json_object *o)\n{")
    check("B-3: the client-list helpers can be cut out of web.c (reaper_cfgcl_kv, _mac_ok, _blob)", bool(kv and mac and blob))
    if jobjs and gk_esc and kv and mac and blob:
        c = os.path.join(td, "cl.c"); exe = os.path.join(td, "cl")
        open(c, "w", encoding="latin1", newline="\n").write(CL_PRE + gk_esc + "\n" + kv + "\n" + mac + "\n" + blob + CL_MAIN)
        r = run([CC, "-w", "-O1", "-I" + JSONC, "-o", exe, c] + jobjs + ["-lm"], timeout=120)
        check("B-3: the cut helpers build on the host", r.returncode == 0, r.stderr.decode("latin1")[-900:])
        if r.returncode == 0:
            def clrun(*args):
                return run([exe] + list(args), cwd=td).stdout.decode("latin1")
            for what, alias, ssid in (("an honest location", "Living Room", "HomeNet"),
                                      ("a TAB in the location", "Living\tRoom", "HomeNet"),
                                      ("a '%' in the location and the SSID (it stays one '%')", "50% off", "100%WiFi"),
                                      ("markup, quotes and a backslash in the location, a control byte in the SSID", '<b>"x"</b>\\', "Net\x01")):
                out = clrun("kv", alias, ssid)
                try:
                    j = json.loads(out, strict=True)
                except Exception:
                    j = None
                check("B-3 run: %s - the reply is JSON, holds no '<', and both texts come back as sent" % what,
                      j is not None and "<" not in out and j.get("alias") == alias and j.get("ap2g_ssid") == ssid and j.get("end") == 1, out[:200])
            MACS = [("00:00:5E:00:53:21", "1"), ("00:00:5e:00:53:af", "1"), ('x","y":"<i>', "0"), ("00:00:5E:00:53:2", "0"),
                    ("00:00:5E:00:53:211", "0"), ("00-00-5E-00-53-21", "0"), ("00:00:5E:00:53:2g", "0"), ("0:000:5E:00:53:21", "0"), ("", "0")]
            out = clrun("mac", *[m[0] for m in MACS])
            check("B-3 run: the wired-address check takes a MAC address and nothing else",
                  out == "".join(m[1] for m in MACS) + "0", out)
            out = clrun("blob", "512", "620").split("\n")
            check("B-3 run: a record longer than its buffer is left out whole - the reply holds {} and stays JSON",
                  out[0] == '{"wired_port":{}}' and out[-1] == "0", out)
            out = clrun("blob", "512", "20").split("\n")
            check("B-3 run: a record that fits is copied whole",
                  out[0] == '{"wired_port":{"p":"%s"}}' % ("A" * 20) and out[-1] == "0", out)
            fit = 512 - len('{"p":""}')		# the text is exactly as long as the buffer: its end byte would not fit
            a, b = clrun("blob", "512", str(fit)).split("\n")[0], clrun("blob", "512", str(fit - 1)).split("\n")[0]
            check("B-3 run: the edge - a text one byte too long is left out, one byte shorter is kept",
                  a == '{"wired_port":{}}' and b.startswith('{"wired_port":{"p":"AAAA') and json.loads(b)["wired_port"]["p"] == "A" * (fit - 1), (a[:40], b[:40]))

    # -------------------------------------------------------------------------------------------- the rule + B-1: reaper_inject.c, run
    inc = os.path.join(td, "inc"); os.makedirs(inc)
    open(os.path.join(inc, "bcmnvram.h"), "w").write("char *nvram_get(const char *n);\nint nvram_match(const char *n, const char *v);\n")
    open(os.path.join(inc, "httpd.h"), "w").write(
        "#include <stdio.h>\nstruct mime_handler { char *pattern; char *mime_type; char *extra_header;\n"
        "  void (*input)(char *, FILE *, int, char *); void (*output)(char *, FILE *); void (*auth)(char *, char *, char *); };\n")
    shutil.copy(os.path.join(SRC, "httpd", "reaper_inject.h"), inc)
    open(os.path.join(td, "inj.c"), "w", newline="\n").write(INJ_MAIN)
    www = os.path.join(td, "www"); os.makedirs(os.path.join(www, "SDN"))
    for f in ("SDN/sdn.html", "SDN/mlo.html", "internet_speed.html", "other.html"):
        open(os.path.join(www, f), "w").write("x")
    exes = {}
    for tag, defs in (("full", ["-DRTCONFIG_MULTILAN_CFG", "-DRTCONFIG_OOKLA"]), ("plain", [])):
        exe = os.path.join(td, "inj_" + tag)
        r = run([CC, "-std=gnu99", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", "-Wno-unused-parameter"] + defs +
                ["-I", inc, "-o", exe, os.path.join(td, "inj.c"), os.path.join(SRC, "httpd", "reaper_inject.c")], timeout=120)
        check("rule: reaper_inject.c builds on the host with reaper_kept_stock_page() and reaper_inject_app() (%s build, -Werror)"
              % ("Network page + speed test" if defs else "plain"), r.returncode == 0, r.stderr.decode("latin1")[-700:])
        exes[tag] = exe if r.returncode == 0 else None
    def injrun(tag, args, node=False):
        if not exes.get(tag):
            return "(not built)"
        env = dict(os.environ); env["NODE"] = "1" if node else "0"
        return run([exes[tag]] + args, cwd=www, env=env).stdout.decode("latin1")
    if exes.get("full"):
        out = injrun("full", ["kept"] + KEPT)
        check("rule run: the setup wizard (with any query), its documents and the node pages are kept stock pages",
              out == "1" * len(KEPT) + "00", dict(zip(KEPT, out)))
        out = injrun("full", ["kept"] + NOT_KEPT)
        check("rule run: the shell, the dashboard, Reaper pages, sign-in and notice pages, add-on pages, addresses that only "
              "bounce to a Reaper page, .xml, .cgi and script names are not", out == "0" * len(NOT_KEPT) + "00", dict(zip(NOT_KEPT, out)))
        out = injrun("full", ["kept"] + KEPT + NOT_KEPT, node=True)
        check("rule run: on an AiMesh node no page is one (a node serves its stock pages as before)",
              out == "0" * (len(KEPT) + len(NOT_KEPT) + 2), out)
        STUB = 'top.location.replace("/reaper_shell.asp#%s"'
        for page, to in (("SDN/sdn.html", "Reaper_Network.asp"), ("SDN/mlo.html", "Reaper_MLO.asp"), ("internet_speed.html", "Reaper_Speed.asp")):
            o_b, o_a, o_n = injrun("full", ["page", page]), injrun("full", ["app", page]), injrun("full", ["page", page], node=True)
            check("B-1 run: %s - a browser goes to %s, the app's web view and an AiMesh node keep the stock document" % (page, to),
                  STUB % to in o_b and "STOCK" not in o_b and "STOCK" in o_a and "top.location.replace" not in o_a and "STOCK" in o_n,
                  (o_b[:160], o_a[:80], o_n[:80]))
        check("B-1 run: any other .html is served as before", "STOCK" in injrun("full", ["page", "other.html"]))
    if exes.get("plain"):
        check("B-1 run: a build without the Network page and the speed test has no such rows (the files are served)",
              "STOCK" in injrun("plain", ["page", "SDN/sdn.html"]) and "STOCK" in injrun("plain", ["page", "internet_speed.html"]))

    # -------------------------------------------------------------------------------------------- the page helpers, in node
    if not NODE:
        print("note: node is not installed - the three page-helper runs are skipped")
    else:
        if helper:
            JS = ("var a = JSON.parse(process.argv[1]), out = [], i;\n" + helper +
                  "\nfor (i = 0; i < a.length; i++) out.push(handle_ui_model_name(a[i][0] === null ? undefined : a[i][0], a[i][1] === null ? undefined : a[i][1]));\n"
                  "console.log(JSON.stringify(out));\n")
            IN = [["RT-AX88U_PRO", None], ["RT-AX88U_PRO", ""], ["RT-AX88U", "RT-AX88U Pro"], ["<img src=x onerror=__h.push(1)>", None],
                  ["x", "<script src=//h.example></script>"], ["a\"b'c&d", None], [None, None], [5, None]]
            out = node_json(JS, IN)
            check("B-5 node: the wizard's name helper hands an honest name back unchanged and prefers the display name",
                  isinstance(out, list) and out[:3] == ["RT-AX88U_PRO", "RT-AX88U_PRO", "RT-AX88U Pro"], out)
            check("B-5 node: a name holding markup comes back as text - no '<', '>', quote or bare '&' in it",
                  isinstance(out, list) and len(out) == len(IN)
                  and out[3] == "&#60;img src=x onerror=__h.push(1)&#62;" and out[4] == "&#60;script src=//h.example&#62;&#60;/script&#62;"
                  and out[5] == "a&#34;b&#39;c&#38;d" and not [o for o in out if re.search(r"[<>\"']|&(?!#\d+;)", o)], out)
            check("B-5 node: no name at all is an empty text, a number is its digits",
                  isinstance(out, list) and out[6:] == ["", "5"], out)
        if loc:
            JS = ("var a = JSON.parse(process.argv[1]), out = [], i;\nfunction sup(){ return true; }\n"
                  "function utf8len(s){ return unescape(encodeURIComponent(s)).length; }\n" + loc +
                  "\nfor (i = 0; i < a.length; i++) out.push(locCheck(a[i]));\nconsole.log(JSON.stringify(out));\n")
            IN = ["Living Room", "Kids & guests 50%", "a<b>", "x>y", "a\tb", "a\x7f", "a\nb", 'say "hi"', ""]
            out = node_json(JS, IN)
            check("B-1 node: the location check takes plain text ('&' and '%' too)", isinstance(out, list) and out[:2] == ["", ""], out)
            check("B-1 node: it refuses '<', '>', a TAB, a line break, DEL - and still the double quote and the empty text",
                  isinstance(out, list) and len(out) == len(IN) and all(out[2:]) and out[2].startswith("< > ") and out[3].startswith("< > "), out)
        a, b = login.find("var loadScriptTimeout = false;"), login.find("var header_info")
        if 0 <= a < b:
            JS = (r'''
var bases = JSON.parse(process.argv[1]), res = [];
var made = { script: 0, other: 0, img: [], moved: 0, timers: 0 };
var document = { createElement: function(t){ if (String(t).toLowerCase() === 'script') made.script++; else made.other++; return {}; },
                 head: { appendChild: function(){} } };
function Image(){ made.img.push(this); }
function setTimeout(){ made.timers++; return 0; }
function chdom(){ made.moved++; }
''' + login[a:b] + r'''
var probe = (typeof probeRedirect === 'function') ? probeRedirect : function(u){ loadScript(u + '/chdom.json?hostname=192.0.2.1'); };
bases.forEach(function(base){
	made.script = 0; made.other = 0; made.img = []; made.moved = 0;
	probe(base);
	var asked = made.img.map(function(i){ return String(i.src).replace(/\?_=.*/, ''); });
	var before = made.moved;
	made.img.forEach(function(i){ if (typeof i.onload === 'function') i.onload(); });
	res.push({ script: made.script, other: made.other, asked: asked, moved_before_answer: before, moved_on_answer: made.moved });
});
console.log(JSON.stringify(res));
''')
            IN = ["http://router.example.net:80", "https://router.example.net:8443", "HTTPS://router.example.net", "//router.example.net", "javascript:alert(1)//https://"]
            out = node_json(JS, IN)
            ok = isinstance(out, list) and len(out) == len(IN)
            check("B-2 node: the probe makes no script element (or any other element) for any address",
                  ok and all(o["script"] == 0 and o["other"] == 0 for o in out), out)
            check("B-2 node: over https it asks for the router's icon at that address as an image, and moves only when it loads",
                  ok and out[1]["asked"] == ["https://router.example.net:8443/favicon.ico"] and out[2]["asked"] == ["HTTPS://router.example.net/favicon.ico"]
                  and all(o["moved_before_answer"] == 0 for o in out) and out[1]["moved_on_answer"] == 1, out)
            check("B-2 node: an address that is not https asks for nothing and never moves the browser",
                  ok and all(out[i]["asked"] == [] and out[i]["moved_on_answer"] == 0 for i in (0, 3, 4)), out)
        else:
            check("B-2 node: the probe block can be cut out of Main_Login.asp", False)

# ---- the whole client list of the mesh: its keys are escaped like its values (REAPER-OBLIST-ESC-KEYS)
_f = web[web.find("\nej_get_allclientlist(int eid, webs_t wp, int argc, char **argv){"):]
_f = _f[:_f.find("\nstatic int is_wireless_client(char *mac)")]
check("get_allclientlist: no key is printed as it came (four levels through the escape helper)",
      bool(_f) and 'websWrite(wp, "\\"%s\\":' not in _f and _f.count("gk_json_esc(wp, key);") == 4, _f.count("gk_json_esc(wp, key);"))

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
