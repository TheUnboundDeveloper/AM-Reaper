#!/usr/bin/env python3
"""Backups know every option (owner, 2026-10-27) and keep the DDNS hostname (field report, 2026-10-27).

WHY. The full .rbk carries every nvram value (the embedded router settings) and the whole /jffs, but the settings file
is a JSON allowlist (httpd/web.c rcfg_flags): on another model it is ALL that travels, and on the same model it is
what carries the /jffs stores. Wallguard (2026-10-21) and Dreadwatch's sources (2026-10-27) were never added, so a
settings restore brought Wallguard back switched on with no lists, rules or profiles. And rbk_make_cfg() copied
stock's "DDNS not transferred" step, blanking the hostname in both files - a no-ip name came back empty while its
login came back (Reaper has no ASUS DDNS since 2026-10-23, so every hostname is the operator's own).

WHAT IT DOES.
  - Coverage: every Reaper nvram key in shared/defaults.c (a Reaper prefix, or a defaults line whose comment marks
    it as Reaper's) is either carried by the settings file or named below as full-backup-only WITH a reason, or as
    a stock key whose default Reaper changed. A new option in neither list FAILS here - place it.
  - The table: sections contiguous (the export opens each once), every carried key exists, sources before their keys.
  - Round trip on the host: the region of web.c that holds the validators, the key store, rcfg_get and rcfg_put is
    compiled with stub nvram / files; router A's values are exported, router B (empty) imports them: nvram, the
    Warden list store, Wallguard's files and both key files come back byte for byte; a file router A never had is
    left out (router B keeps its own); bad values are refused and nothing is written.
  - DDNS: rbk_make_cfg no longer blanks ddns_hostname_x.
"""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "httpd", "web.c")):
    print("SKIP: no router source tree (argv[1] / REAPER_ROUTER_SRC)"); sys.exit(77)
rd = lambda p: open(os.path.join(SRC, p), encoding="utf-8", errors="surrogateescape").read()
web, defaults, page = rd("httpd/web.c"), rd("shared/defaults.c"), rd("www/Reaper_Backup.asp")
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:700] if detail else ""))

# ---- the settings table
m = re.search(r"rcfg_flags\[\] = \{(.*?)\n\};", web, re.S)
check("web.c: the settings table is there", m)
rows = re.findall(r'\{\s*"([a-z]+)",\s*"([A-Za-z0-9_]+)",', m.group(1)) if m else []
sects = [s for s, _ in rows]
seen, contiguous = [], True
for s in sects:
    if seen and seen[-1] == s: continue
    if s in seen: contiguous = False
    seen.append(s)
check("the sections are contiguous (the export opens each once)", contiguous, seen)
carried = {n for _, n in rows}
idx = {n: i for i, (_, n) in enumerate(rows)}
check("sources come before their keys (keys are pruned against the sources just written)",
      idx.get("rwarden_dnssrc", 99) < idx.get("rwarden_dnskeys", -1) and idx.get("wallguard_lists", 99) < idx.get("wallguard_keys", -1)
      and idx.get("rwarden_cfeeds", 99) < idx.get("rwarden_cfkeys", -1))	# 2026-11-15: the custom IP feeds' keys
# carried in the settings file's list part, not the flag table
LISTS = {"gk_rl", "reaper_pbr_rulelist", "reaper_fw_obj", "reaper_fw_grp", "reaper_fw_svc", "reaper_fw_zone",
         "reaper_fw_zpol", "reaper_fw_rules", "reaper_fw_edef", "reaper_fw_nat"}
# not nvram: a /jffs file or the Warden list store, named in the table
STORE = {"rwarden_ban", "rwarden_allow", "rwarden_dnsallow", "rwarden_dnsexempt", "rwarden_dnssrc", "rwarden_dnskeys", "rwarden_cfkeys", "rdev_dhcp6",
         "rwatch_rules", "rlog_filter", "rlog_presets", "wallguard_lists", "wallguard_block", "wallguard_allow", "wallguard_profiles",
         "wallguard_assign", "wallguard_services", "wallguard_sched", "wallguard_safe", "wallguard_rewrite", "wallguard_keys",
         "wallguard_adv",	# 2026-11-06: Advanced rules (/jffs/wallguard/adv)
         "rnotify_dest"}	# 2026-12-09 (REAPER-ALERTS): where alerts go (/jffs/reaper/notify/dest)
FULL_ONLY = {   # in the full .rbk (all nvram + /jffs) only, on purpose
    "amas_bh_park": "AiMesh: this mesh's backhaul", "amas_chanfit": "AiMesh: this mesh's node channels",
    "reaper_adtbw": "AiMesh: this mesh's backhaul (BQ16 only, 2026-12-22)",
    "firmware_check_hour": "spread per router (one shared minute would hit the manifest host at once)",
    "qos_cake_rtt": "QoS: extends the stock QoS settings (router settings only)", "qos_class_names": "QoS: as above",
    "qos_dscp_trust": "QoS: as above", "qos_ipolicer": "QoS: as above", "qos_minrates": "QoS: as above",
    "qos_pshaper": "QoS: as above", "qos_sched": "QoS: as above",
    # 2026-12-06 (REAPER-PQ-IPSEC): ML-KEM as an additional IKEv2 key exchange - one switch beside the stock IPsec
    # server profiles, which only the router settings carry
    "ipsec_pqc": "IPsec: extends the stock IPsec server settings (router settings only)",
    # 2027-01-01 (REAPER-IPSEC-DH): whether the IPsec server still accepts the 1024-bit key exchange group - one switch
    # beside the stock IPsec server profiles, as the one above
    "ipsec_dh_legacy": "IPsec: as above",
    "reaper_fw_active": "state", "reaper_fw_armed": "state", "reaper_fw_err": "state",
    "vpn_upload_skip": "state",   # 2027-01-01: the names of the lines the last OpenVPN import left out (beside vpn_upload_state)
    "reaper_pbr_active": "state", "reaper_pbr_armed": "state", "reaper_pbr_err": "state",
    "reaper_fwsig_override": "one-shot confirm, cleared by its consumer", "reaper_upg_fail": "state",
    "rwarden_lastupd": "state",
    "reaper_mlo_coldboot_owed": "state of this boot (rc/reaper_mloboot.c sets it every boot)",	# 2026-11-20
    # 2026-11-21: the seal of the Security Review's accepted baseline (httpd writes it on Accept; no defaults row). It
    # describes ONE file, /jffs/reaper/review/baseline, which only the full .rbk carries - alone in a settings file it
    # would vouch for a baseline that file does not bring
    "rwatch_review_seal": "state: travels with the /jffs baseline it seals",
    "reaper_ledns_state": "state", "reaper_ledns_err": "state", "reaper_ledns_when": "state",
    "reaper_store": "this router's USB store", "reaper_store_ds": "this router's USB store",
    "reaper_store_vid": "this router's USB volume pin", "reaper_store_vname": "this router's USB volume pin",
    "rtraf_path": "a USB path on this router",
    "reaper_wanbounce_enable": "this router's WAN port",
    "wl_bwfloor": "radio tuning", "wl_punct": "radio tuning", "wl_rmit": "radio tuning",
    # review 2026-11-11 (B-C4): it must travel WITH the stock portal secret it describes (cp_uamsecret, in the router
    # settings of both files); carried alone it could say "your own" next to a random secret
    "reaper_cp_secret_own": "Guest Portal: travels with the stock portal secret",
    # 2026-11-19: a guest network's chosen main-network devices and discovery types (apgN_rg_devs / apgN_rg_mdns) belong
    # to that network's stock settings object and its index; carried alone they would name a different network
    "apg_rg_devs": "travels with the stock network lists", "apg_rg_mdns": "travels with the stock network lists",
    # 2026-11-19: a network's AP Isolation choice (apgN_ap_isolate_lan: Wi-Fi only / Wi-Fi and LAN ports) - same reason
    "apg_ap_isolate_lan": "travels with the stock network lists",
    # REAPER-APP-OPTIN (2026-11-28): the ASUS Router app exemption relaxes a protection - it is switched on per router,
    # on its page, and never arrives with a settings file from another router
    "reaper_app_allow": "a security opt-in: switched on per router, never imported",
}
STOCK = {   # stock keys whose default Reaper changed: the router settings carry them like any stock setting
    "ASUS_EULA", "ASUS_NEW_EULA", "computer_name", "dns_norebind", "enable_samba", "enable_samba_tuxera",
    "http_enable",   # 2 on every model since the 2026-12-20 review (G-3)
    "http_dut_redir", "message_loglevel", "nf_ftp", "qos_enable", "smbd_cpage", "smbd_cset", "smbd_enable", "st_max_user",
    "upnp_pinhole_enable", "wrs_cc_enable", "wrs_mals_enable", "wrs_protect_enable", "x_Setting",
}
PREFIX = ("reaper_", "rwarden_", "wallguard_", "gk_", "rwatch_", "rtraf_", "rmcp_", "rchq_", "rconn_", "rdev_", "rlog_",
          "rdns", "renc", "rexport_")
dl = defaults.split("\n")
reaper_keys = set()
all_keys = set()
for i, l in enumerate(dl):
    mm = re.match(r'\s*\{ "([A-Za-z0-9_]+)"', l)
    if not mm: continue
    k = mm.group(1); all_keys.add(k)
    ctx = " ".join(dl[max(0, i - 3):i + 1])
    if k.startswith(PREFIX) or re.search(r"[Rr]eaper|20\d\d-\d\d-\d\d|\bv[23]\.\d", ctx) or k in FULL_ONLY:
        reaper_keys.add(k)
placed = carried | LISTS | set(FULL_ONLY) | STOCK
check("every Reaper option is placed: carried by the settings file, full-backup-only with a reason, or stock",
      not (reaper_keys - placed), sorted(reaper_keys - placed))
check("nothing is both carried and full-backup-only", not (carried & set(FULL_ONLY)), sorted(carried & set(FULL_ONLY)))
# 2026-11-19 (Image 2): the Firewall page's zone switch is a setting of this router's rules engine - in the settings
# file; the two per-network keys are templates of the stock network lists (full backup only, above)
check("reaper_fw_zpol_guest (Zone policies may open one-way paths into guest networks) is carried by the settings file",
      "reaper_fw_zpol_guest" in carried and "reaper_fw_zpol_guest" in all_keys)
check("apg_rg_devs / apg_rg_mdns are template rows in defaults.c and full-backup-only",
      {"apg_rg_devs", "apg_rg_mdns"} <= all_keys and {"apg_rg_devs", "apg_rg_mdns"} <= set(FULL_ONLY) and not ({"apg_rg_devs", "apg_rg_mdns"} & carried))
# 2026-11-19: AP Isolation per network - the main network's choice is a setting of this router (settings file); the
# per-network template row travels with the stock network lists (full backup only, above)
check("reaper_ap_isolate_lan (main network: Wi-Fi only / Wi-Fi and LAN ports) is carried by the settings file",
      "reaper_ap_isolate_lan" in carried and "reaper_ap_isolate_lan" in all_keys)
check("apg_ap_isolate_lan is a template row in defaults.c and full-backup-only",
      "apg_ap_isolate_lan" in all_keys and "apg_ap_isolate_lan" in FULL_ONLY and "apg_ap_isolate_lan" not in carried)
# 2026-11-21: the Security Review seal - in the full backup (router settings + /jffs together), never in the settings
# file, and not a factory default (nvram restore takes it without one: its name contains the rwatch_review row's)
check("rwatch_review_seal is full-backup-only: no settings-file row, no defaults row, written by httpd; the baseline's rules stay carried",
      "rwatch_review_seal" in FULL_ONLY and "rwatch_review_seal" not in carried and "rwatch_review_seal" not in all_keys
      and '#define RVIEW_SEAL_NV\t\t"rwatch_review_seal"' in web and "nvram_set(RVIEW_SEAL_NV, v);" in web
      and "rwatch_rules" in carried and "rwatch_review" in carried and "rwatch_review" in all_keys)
check("every carried nvram key exists in defaults.c (a typo would carry nothing)",
      not (carried - STORE - all_keys), sorted(carried - STORE - all_keys))
fields = re.findall(r'\{ "([a-z]+)", SH_JFFS "/\1", sh_chk_[a-z]+ \}', web)
check("every Wallguard settings file (sh_files) is in the settings file",
      len(fields) == 9 and all("wallguard_" + f in carried for f in fields), fields)   # 2026-11-05: + rewrite (DNS rewrites)
check("the Wallguard page's save and the import share sh_files", "for (i = 0; i < SH_NFILES; i++) {" in web
      and "char *v = get_cgi((char *)sh_files[i].field);" in web and "static const struct { const char *field, *file; int (*check)(char *); } F[]" not in web)
sect_rst = {"wallguard": "restart_wallguard;start_wallguard_update", "dns": "restart_dnsmasq;restart_rdnshc", "encdns": "restart_rednsd",
            "watch": "restart_rwatch", "traffic": "restart_rtraf", "export": "restart_rexport", "misc": "restart_upnp",
            "cert": "restart_reaper_ledns"}
check("an import restarts each section's service, in ONE notify_rc", all(v in web for v in sect_rst.values())
      and "rcfg_restart(touch_gk, touch_warden, dw_any, touch);" in web and 'if (touch_gk) notify_rc("restart_gk");' not in web)
check("an import commits every section that writes nvram (pbr / fw keep their own Keep)",
      "if (touch_gk || touch_warden || touch) nvram_commit();" in web and '{ "pbr", 0 }, { "fw", 0 }' in web)

# ---- DDNS
mk = re.search(r"\nstatic int rbk_make_cfg\(const char \*path\)\n\{.*?\n\}\n", web, re.S)
check("rbk_make_cfg keeps the DDNS hostname (no blanking, no stash)", mk and 'nvram_set("ddns_hostname_x", "")' not in mk.group(0)
      and "ddns_hostname_tmp" not in mk.group(0) and "sys_download((char *)path);" in mk.group(0))
check("page: the same-model restore takes up to 512 KB of settings, another model keeps the 60 KB form limit",
      "jsonBlob.size > 524288" in page and page.count("jsonBlob.size > 60000") == 1
      and page.find("jsonBlob.size > 60000") > page.find("if(cfg && String(j.model) === MODEL){"))
check("httpd: the pending settings half may be 512 KB", "#define RCFG_PENDING_MAX\t(512 * 1024)" in web)

# ---- round trip on the host
CC = shutil.which("gcc") or shutil.which("cc")
def cfun(name):
    mm = re.search(r"\nstatic [a-z_ ]+\*?%s\([^)]*\)\n\{.*?\n\}\n" % name, web, re.S)
    return mm.group(0) if mm else ""
a = web.find("static const char *sh_presets[]")
b = web.find("static void fw_json_frag(FILE *stream, const char *s);", a)
region = web[a:b] if a > 0 and b > a else ""
tbl = re.search(r"static const struct \{ const char \*sect; const char \*nv; size_t max; \} rcfg_flags\[\] = \{.*?\n\};\n#define RCFG_NFLAGS[^\n]*\n", web, re.S)
fns = [cfun(n) for n in ("rcfg_rw_list", "rcfg_ok", "rcfg_flag_ok", "rcfg_wg_file", "rcfg_get", "rcfg_put")]
check("the import / export region lifts", region and tbl and all(fns), [n for n, f in zip(("rcfg_rw_list", "rcfg_ok", "rcfg_flag_ok", "rcfg_wg_file", "rcfg_get", "rcfg_put"), fns) if not f])
if CC and region and tbl and all(fns):
    w = tempfile.mkdtemp(prefix="bkcov_")
    try:
        STUB = r'''#define _GNU_SOURCE
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <ctype.h>
#include <errno.h>
#include <unistd.h>
#include <sys/stat.h>
#include <arpa/inet.h>
#include <reaper_rewrite.h>	/* 2026-11-05: Wallguard's DNS rewrite check (sh_chk_rewrite) */
#include <reaper_dut_redir.h>	/* 2026-11-20: the login redirect's address (rcfg_put) */
/* the router's /jffs is the working directory (router A exports, router B imports) */
#define SH_JFFS "./wallguard"
#define SH_LIST_MAX 16384
#define SH_CATALOG "./services"
#define REAPER_RW_DIR "./rwarden"
#define RDW_SRC REAPER_RW_DIR "/dnssrc"
#define RDW_KEYS REAPER_RW_DIR "/dnskeys"
#define RW_CFKEYS REAPER_RW_DIR "/cfkeys"
#define RDW_SRC_MAX 16384
/* 2026-12-09 (REAPER-ALERTS): the Alerts values; the real checks run in test_alerts_20261209.py */
#define RALERT_DEST "./reaper/notify_dest"
#define RALERT_DEST_MAX 4096
static int rjf_set(const char *p, const char *v, const char *tag);
static int ralert_import(const char *nv, const char *v) { if (strcmp(nv, "rnotify_dest")) return 0; return rjf_set(RALERT_DEST, v, "alerts") == 0 ? 1 : -1; }
#define REAPER_DHCP6_FILE "./reaper/dhcp6_static"
#define RVIEW_RULES "./reaper/review/rules"
#define RVIEW_RULES_BYTES 8192
#define RLOGF_FILE "./reaper/logfilter"
#define RLOGF_BYTES 4096
#define RLOGP_FILE "./reaper/logpresets"
#define RLOGP_BYTES 8192
static char rjbuf[65536];
static char *rjf_get(const char *p, int *ex) { FILE *f = fopen(p, "r"); size_t n = 0; rjbuf[0] = 0; *ex = f != NULL;
  if (f) { n = fread(rjbuf, 1, sizeof(rjbuf) - 1, f); rjbuf[n] = 0; fclose(f); while (n && rjbuf[n-1] == '\n') rjbuf[--n] = 0; } return rjbuf; }
static int rjf_set(const char *p, const char *v, const char *tag) { FILE *f = fopen(p, "w"); (void)tag; if (!f) return -1; fputs(v, f); fclose(f); return 0; }
static char *rw_list_get(const char *n) { char p[600]; int ex; snprintf(p, sizeof(p), "./rwarden/%s", n); return strdup(rjf_get(p, &ex)); }
static int rw_list_set(const char *n, const char *v) { char p[600]; snprintf(p, sizeof(p), "./rwarden/%s", n); return rjf_set(p, v, "rwarden"); }
#define RDW_EXEMPT_MAX 16	/* v3.8.4 (REAPER-DREAD-EXEMPT): the real check runs in test_dreadwatch_exempt.py */
static int rdw_exempt_clean(const char *in, char *out, size_t osz) { snprintf(out, osz, "%s", in ? in : ""); return 0; }
static char *rview_slurp(const char *p, size_t max) { int ex; char *v = rjf_get(p, &ex); (void)max; return ex ? strdup(v) : NULL; }
static int rview_rules_ok(const char *v) { return strchr(v, '`') ? -1 : 0; }
static void rview_alog(const char *a, const char *b) { (void)a; (void)b; }
static int rlogf_ok(const char *v) { return strchr(v, '`') ? -1 : 0; }
static int rlogp_ok(const char *v) { return strchr(v, '`') ? -1 : 0; }
static int rlogp_store(const char *v) { return *v ? rjf_set(RLOGP_FILE, v, "log") : (unlink(RLOGP_FILE), 0); }
static int rdev_dhcp6_import(const char *v) { return rjf_set(REAPER_DHCP6_FILE, v, "dev"); }
static int gk_valid_mac(const char *s) { int i; if (strlen(s) != 17) return 0; for (i = 0; i < 17; i++) if (i % 3 == 2 ? s[i] != ':' : !isxdigit((unsigned char)s[i])) return 0; return 1; }
static char NK[256][64], NV[256][300]; static int nn;
static char *nvram_safe_get(const char *k) { int i; for (i = 0; i < nn; i++) if (!strcmp(NK[i], k)) return NV[i]; return ""; }
static int nvram_set(const char *k, const char *v) { int i; for (i = 0; i < nn; i++) if (!strcmp(NK[i], k)) break;
  if (i == nn) { if (nn == 256) return -1; snprintf(NK[nn++], 64, "%s", k); } snprintf(NV[i], 300, "%s", v); return 0; }
'''
        MAIN = r'''
static void hexout(const char *s) { for (; *s; s++) printf("%02x", (unsigned char)*s); }
static char *unhex(const char *h) { size_t n = strlen(h) / 2, i; char *o = malloc(n + 1); for (i = 0; i < n; i++) { unsigned v; sscanf(h + 2 * i, "%2x", &v); o[i] = (char)v; } o[n] = 0; return o; }
int main(int argc, char **argv) {
  char line[200000]; int i;
  if (!strcmp(argv[1], "export")) {
    /* nvram comes from stdin as k=hexvalue lines */
    while (fgets(line, sizeof(line), stdin)) { char *e = strchr(line, '='); if (!e) continue; *e = 0; line[strcspn(e + 1, "\n") + (e + 1 - line)] = 0; nvram_set(line, unhex(e + 1)); }
    for (i = 0; i < RCFG_NFLAGS; i++) { int have; char *v = rcfg_get(i, &have); if (!have) continue; printf("%s=", rcfg_flags[i].nv); hexout(v); printf("\n"); free(v); }
    return 0;
  }
  while (fgets(line, sizeof(line), stdin)) {
    char *e = strchr(line, '='); if (!e) continue; *e = 0; e[strcspn(e + 1, "\n") + 1] = 0;
    for (i = 0; i < RCFG_NFLAGS; i++) if (!strcmp(rcfg_flags[i].nv, line)) { printf("PUT %s %d\n", line, rcfg_put(i, unhex(e + 1))); break; }
  }
  for (i = 0; i < nn; i++) { printf("NV %s=", NK[i]); hexout(NV[i]); printf("\n"); }
  return 0;
}
'''
        c = os.path.join(w, "t.c")
        open(c, "w").write(STUB + region + "\n" + fns[0] + fns[1] + tbl.group(0) + "".join(fns[2:]) + MAIN)
        exe = os.path.join(w, "t")
        r = subprocess.run([CC, "-Wall", "-Wno-unused-function", "-I", os.path.join(SRC, "shared"), "-o", exe, c], capture_output=True, text=True)
        check("the region compiles on its own", r.returncode == 0, r.stderr[-1500:])
        if r.returncode == 0:
            A, B = os.path.join(w, "A"), os.path.join(w, "B")
            for root in (A, B):
                for d in ("wallguard", "rwarden", "reaper/review"): os.makedirs(os.path.join(root, d))
                open(os.path.join(root, "services"), "w").write("tiktok social TikTok\nroblox gaming Roblox\n")
            fa = lambda rel, v: open(os.path.join(A, rel), "w").write(v)
            fa("wallguard/lists", "hagezi_normal\nhidden oisd_small\ncustom 2 https://api.example/v1/ name=TFox fmt=json:ioc hdr=Auth-Key\n")
            fa("wallguard/block", "ads.example\n")
            fa("wallguard/rewrite", "nas.home.arpa 192.168.50.20\nlab.test fd00::3 sub\nwww.home.arpa nas.home.arpa\n")
            fa("wallguard/profiles", "kids 7fffffff Kids\n")
            fa("wallguard/keys", "2 WgKEY-1\n")
            fa("rwarden/dnssrc", "hidden basics\ncustom 1 https://lists.example/hosts.txt name=My%20list\noff 1\n")
            fa("rwarden/dnskeys", "1 DwKEY-9\n")
            fa("rwarden/ban", "203.0.113.0/24\n")
            # 2026-11-15: a custom IP feed that sends an API key ($APIkey in its address) and its key
            fa("rwarden/cfeeds", "<Keyed>https://k.example/ips?token=$APIkey><Plain>https://p.example/ips.txt>")
            fa("rwarden/cfkeys", "1 CfKEY-7\n")
            fa("reaper/logfilter", "dhcp\n")
            NVA = {"wallguard_enable": "1", "wallguard_mode": "nx", "reaper_dot_srv": "1", "reaper_dnshc_target": "10.20.0.98",
                   "reaper_export_url": "https://splunk.example:8088/services/collector?x=1&y=2", "reaper_export_token": "Tok-123/abc=",
                   "rwatch_iv": "5", "rconn_names": "1", "rmcp_client": "192.168.50.97", "rwarden_reset": "7d", "rtraf_probe": "1.1.1.1",
                   # 2026-11-20 (item 9): the login redirect's address, three parts
                   "reaper_dut_redir_proto": "https", "reaper_dut_redir_host": "router.example.net", "reaper_dut_redir_port": "8443"}
            r = subprocess.run([exe, "export"], cwd=A, input="".join("%s=%s\n" % (k, v.encode().hex()) for k, v in NVA.items()), capture_output=True, text=True)
            exp = dict(l.split("=", 1) for l in r.stdout.split("\n") if "=" in l)
            dec = {k: bytes.fromhex(v).decode() for k, v in exp.items()}
            check("export: Wallguard's files and keys, Dreadwatch's sources and keys, the new switches",
                  dec.get("wallguard_lists", "").startswith("hagezi_normal") and dec.get("wallguard_keys") == "2 WgKEY-1"
                  and dec.get("rwarden_dnssrc", "").startswith("hidden basics") and dec.get("rwarden_dnskeys") == "1 DwKEY-9"
                  and dec.get("wallguard_enable") == "1" and dec.get("reaper_dot_srv") == "1" and dec.get("reaper_export_token") == "Tok-123/abc=",
                  {k: dec.get(k) for k in ("wallguard_lists", "wallguard_keys", "rwarden_dnssrc", "rwarden_dnskeys", "wallguard_enable")})
            check("export: a file router A never had is left out (allow, assign, services, sched, safe)",
                  all(k not in dec for k in ("wallguard_allow", "wallguard_assign", "wallguard_services", "wallguard_sched", "wallguard_safe")), sorted(dec))
            # router B already has its own Wallguard allow file and a stale key: the restore must leave allow alone
            open(os.path.join(B, "wallguard/allow"), "w").write("keep.example\n")
            open(os.path.join(B, "rwarden/dnskeys"), "w").write("5 StaleKEY\n")
            open(os.path.join(B, "rwarden/cfkeys"), "w").write("2 StaleCfKEY\n")
            r = subprocess.run([exe, "import"], cwd=B, input="".join("%s=%s\n" % (k, v) for k, v in exp.items()), capture_output=True, text=True)
            puts = dict(l.split()[1:3] for l in r.stdout.split("\n") if l.startswith("PUT "))
            nvb = {l[3:].split("=", 1)[0]: bytes.fromhex(l[3:].split("=", 1)[1]).decode() for l in r.stdout.split("\n") if l.startswith("NV ")}
            rb = lambda rel: open(os.path.join(B, rel)).read() if os.path.exists(os.path.join(B, rel)) else None
            ra = lambda rel: open(os.path.join(A, rel)).read()
            check("import: every exported value was taken", puts and all(v == "0" for v in puts.values()), {k: v for k, v in puts.items() if v != "0"})
            check("import: Wallguard's files and Dreadwatch's sources come back as written",
                  rb("wallguard/lists") == ra("wallguard/lists") and rb("wallguard/block") == ra("wallguard/block")
                  and rb("wallguard/rewrite") == ra("wallguard/rewrite")
                  and rb("wallguard/profiles") == ra("wallguard/profiles") and rb("rwarden/dnssrc") == ra("rwarden/dnssrc")
                  and rb("rwarden/ban") in (ra("rwarden/ban"), ra("rwarden/ban").rstrip("\n")),
                  [rb("wallguard/lists"), rb("rwarden/dnssrc")])
            check("import: both key files are the backup's (router B's stale key is gone)",
                  rb("wallguard/keys") == "2 WgKEY-1\n" and rb("rwarden/dnskeys") == "1 DwKEY-9\n", [rb("wallguard/keys"), rb("rwarden/dnskeys")])
            check("export + import: the custom IP feeds travel with their API key; router B's stale feed key is gone",
                  dec.get("rwarden_cfkeys") == "1 CfKEY-7" and "$APIkey" in dec.get("rwarden_cfeeds", "")
                  and (rb("rwarden/cfeeds") or "").rstrip("\n") == ra("rwarden/cfeeds") and rb("rwarden/cfkeys") == "1 CfKEY-7\n",
                  [dec.get("rwarden_cfkeys"), rb("rwarden/cfeeds"), rb("rwarden/cfkeys")])
            check("import: a file the backup did not carry is left as router B had it", rb("wallguard/allow") == "keep.example\n")
            check("import: the switches land in nvram, URL and token included",
                  all(nvb.get(k) == v for k, v in NVA.items()), {k: (nvb.get(k), v) for k, v in NVA.items() if nvb.get(k) != v})
            # refusals: nothing written
            bad = {"wallguard_block": "not a name!\n", "rwarden_dnssrc": "custom 9 https://x.example/l\n",
                   "reaper_export_url": 'https://x.example/"q', "wallguard_keys": "2 has space", "reaper_dot_srv": "1;reboot",
                   "wallguard_lists": "custom 1 http://plain.example/\n",
                   "wallguard_rewrite": "nas.home.arpa 192.168.50.20,1.2.3.4\n",   # a comma would split a host-record
                   # 2026-11-20 (item 9): the login redirect's parts through the Tweaks page's own check
                   "reaper_dut_redir_proto": "ftp", "reaper_dut_redir_host": "192.168.50.1", "reaper_dut_redir_port": "0"}
            before = {rel: rb(rel) for rel in ("wallguard/block", "rwarden/dnssrc", "wallguard/keys", "wallguard/lists", "wallguard/rewrite")}
            r = subprocess.run([exe, "import"], cwd=B, input="".join("%s=%s\n" % (k, v.encode().hex()) for k, v in bad.items()), capture_output=True, text=True)
            puts = dict(l.split()[1:3] for l in r.stdout.split("\n") if l.startswith("PUT "))
            check("import: a bad value in any store is refused", len(puts) == len(bad) and all(v == "-1" for v in puts.values()), puts)
            check("import: a refused value writes nothing", all(rb(rel) == v for rel, v in before.items()), {rel: rb(rel) for rel in before})
            nvb2 = {l[3:].split("=", 1)[0] for l in r.stdout.split("\n") if l.startswith("NV ")}
            check("import: a refused login redirect part is not stored (item 9)", not ({"reaper_dut_redir_proto", "reaper_dut_redir_host", "reaper_dut_redir_port"} & nvb2), nvb2)
    finally:
        shutil.rmtree(w, ignore_errors=True)
print("%d failure(s)" % len(fails))
for f in fails: print("  " + f)
sys.exit(1 if fails else 0)
