#!/usr/bin/env python3
"""Field feedback on v3.8.7 (2026-11-30, YazDHCP): Apply on the add-on's DHCP page did nothing; Devices showed no device
as pinned.

WHY THIS EXISTS.
1. REAPER-ADDON-HELPER. The add-on's DHCP page is made from the stock one. On Apply it calls AiMesh_confirm_msg(), a
   function of the stock script require/modules/amesh.js, on any router that can run AiMesh. That file stopped
   shipping with the stock UI (REAPER-UNUSED-CUT8: "its last caller left") - but an add-on page is a caller no scan of
   the image sees. The call threw, so nothing was sent: no settings, no service event. The file ships again, with the
   dictionary keys it names (off tools/reaper_dict_prune.txt), and so does images/arrow-down.gif (the page's client
   picker arrow).
2. REAPER-RESV-EXT. The add-on empties nvram dhcp_staticlist and hands dnsmasq a host file of its own
   (dhcp-hostsfile=... through /jffs/configs/dnsmasq.conf.add). Every Reaper reader of the nvram list then saw no
   reservation. shared/reaper_resv.c reads the host files the main dnsmasq config names, in dnsmasq's dhcp-host
   syntax; the Devices list, the device names, the devices a guest network may reach and the Wallguard client names
   take those records too. The Devices page shows them pinned and read-only: such a record is changed where it is
   kept, and while an add-on's DHCP page is mounted new pins are made there (one list, not two).
   rc's own dhcp-host writer still reads the nvram list alone - dnsmasq must not get a record twice.

Exit 0 pass, 1 fail, 77 skipped (no router source tree)."""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "services.c")):
    print("SKIP: no router source tree (argv[1] or REAPER_ROUTER_SRC)"); sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:400] if detail else ""))
def rd(*p):
    return open(os.path.join(SRC, *p), encoding="utf-8", errors="surrogateescape").read()
def nocomment(s):
    return re.sub(r"/\*.*?\*/", "", s, flags=re.S)

# ---------------------------------------------------------------- 1. the stock helper script ships again
mk = rd("www", "Makefile")
def unconditional_rms(text):
    out, depth = [], 0
    for line in text.split("\n"):
        if re.match(r"^(ifeq|ifneq|ifdef|ifndef)\b", line): depth += 1; continue
        if re.match(r"^endif\b", line): depth -= 1; continue
        if depth == 0:
            m = re.match(r"^\trm\s+-\w+\s+(.*)$", line)
            if m:
                out += re.findall(r"\$\(INSTALLDIR\)/www/(\S+)", m.group(1))
    return out
gone = unconditional_rms(mk)
check("www/Makefile: require/modules/amesh.js is not removed on an AiMesh build (only under the no-AiMesh condition)",
      "require/modules/amesh.js" not in gone and "require/modules" not in gone and "require" not in gone
      and mk.count("\trm -rf $(INSTALLDIR)/www/require/modules/amesh.js\n") == 1
      and mk.count("\trm -f $(INSTALLDIR)/www/require/modules/amesh.js\n") == 0)
check("www/Makefile: images/arrow-down.gif is not removed", "images/arrow-down.gif" not in gone and "images" not in gone)
am_path = os.path.join(SRC, "www", "require", "modules", "amesh.js")
am = rd("www", "require", "modules", "amesh.js") if os.path.isfile(am_path) else ""
check("the source tree has both files", bool(am) and os.path.isfile(os.path.join(SRC, "www", "images", "arrow-down.gif")))
check("amesh.js defines the functions an add-on page made from a stock page calls",
      all(("function %s(" % f) in am for f in ("AiMesh_confirm_msg", "initial_amesh_obj", "check_wl_auth_support")))
keys = sorted(set(re.findall(r"<#([A-Za-z0-9_]+)#>", am)))
prune = [l.strip() for l in rd("tools", "reaper_dict_prune.txt").split("\n") if l.strip() and not l.startswith("#")]
en = set()
for line in open(os.path.join(SRC, "www", "EN.dict"), "rb"):
    line = line.lstrip(b"\xef\xbb\xbf")
    if b"=" in line:
        en.add(line.split(b"=", 1)[0].decode("utf-8", "replace"))
check("every dictionary key amesh.js names is in the source pack and off the prune list (%d keys)" % len(keys),
      len(keys) >= 10 and not [k for k in keys if k not in en or k in prune], [k for k in keys if k not in en or k in prune])
web = rd("httpd", "web.c")
hooks = sorted(set(re.findall(r"<%\s*([A-Za-z0-9_]+)\(", am)))
check("every hook amesh.js names is still registered in httpd (%s)" % ", ".join(hooks),
      hooks and all(re.search(r'\{\s*"%s"\s*,' % h, web) for h in hooks))
check("a script is served through the page engine (the keys and hooks in amesh.js are filled in)",
      re.search(r'\{ "\*\*\.js", "text/javascript", [a-z_A-Z0-9]+, [a-z_A-Z0-9]+, do_ej, do_auth \},', web) is not None)

# ---------------------------------------------------------------- 2. the records dnsmasq has from outside the own list
resv_p = os.path.join(SRC, "shared", "reaper_resv.c")
resv = rd("shared", "reaper_resv.c") if os.path.isfile(resv_p) else ""
check("shared/reaper_resv.c is in the tree, built into libshared and declared in shared.h",
      bool(resv) and rd("shared", "Makefile").count("OBJS += reaper_resv.o") == 1
      and all(s in rd("shared", "shared.h") for s in ("extern const char *reaper_resv_ext(void);", "extern char *reaper_resv_all(void);",
                                                       "extern int reaper_resv_has(const char *list, const char *mac);")))
code = nocomment(resv)
check("the helper only reads: no write, create, rename or unlink anywhere in it",
      not re.search(r"O_WRONLY|O_RDWR|O_CREAT|\bfopen\s*\(|\brename\s*\(|\bunlink\s*\(|\bwrite\s*\(|\bsystem\s*\(|\bpopen\s*\(", code))
check("it follows the main dnsmasq config, never an add-on by name", '"/etc/dnsmasq.conf"' in resv and not re.search(r"(?i)yazdhcp", code))

if CC and resv:
    w = tempfile.mkdtemp(prefix="y1_")
    try:
        open(os.path.join(w, "t.c"), "w").write(r'''#define REAPER_RESV_HOSTTEST 1
#include "%s"
int main(int argc, char **argv)
{
	char mac[18], ip[16], name[64], *l;
	if (argc < 3) return 2;
	if (!strcmp(argv[1], "line")) {
		if (reaper_resv_parse_line(argv[2], mac, ip, name, sizeof(name))) printf("1|%%s|%%s|%%s\n", mac, ip, name);
		else printf("0|%%s|%%s|%%s\n", mac, ip, name);
	} else if (!strcmp(argv[1], "ext")) {
		l = reaper_resv_ext_from(argv[2]); printf("%%s\n", l ? l : "(null)"); free(l);
	} else if (!strcmp(argv[1], "merge") && argc > 3) {
		l = reaper_resv_merge(argv[2], argv[3]); printf("%%s\n", l ? l : "(null)"); free(l);
	} else if (!strcmp(argv[1], "has") && argc > 3)
		printf("%%d\n", reaper_resv_has(argv[2], argv[3]));
	return 0;
}
''' % resv_p.replace("\\", "/"))
        exe = os.path.join(w, "t")
        r = subprocess.run([CC, "-Wall", "-Wextra", "-Werror", "-O2", "-o", exe, os.path.join(w, "t.c")], capture_output=True, text=True)
        check("reaper_resv.c compiles on the host with no warning", r.returncode == 0, r.stderr[-700:])
        if r.returncode == 0:
            def T(*a):
                return subprocess.run([exe] + list(a), capture_output=True, text=True).stdout.rstrip("\n")
            L = lambda s: T("line", s)
            check("a host-file line in the add-on's form (tags, MAC, address, name)",
                  L("set:br0,aa:bb:cc:dd:ee:01,set:aa:bb:cc:dd:ee:01,192.168.50.10,nas") == "1|AA:BB:CC:DD:EE:01|192.168.50.10|nas")
            check("MAC and address alone: bound, no name", L("AA:BB:CC:DD:EE:02 , 192.168.50.11") == "1|AA:BB:CC:DD:EE:02|192.168.50.11|")
            check("a client id, a lease time and a trailing comment are stepped over",
                  L("id:01:aa:bb,aa:bb:cc:dd:ee:03,192.168.50.12,cam-1,12h # garage") == "1|AA:BB:CC:DD:EE:03|192.168.50.12|cam-1"
                  and L("aa:bb:cc:dd:ee:03,192.168.50.12,infinite,cam") == "1|AA:BB:CC:DD:EE:03|192.168.50.12|cam")
            check("the address is kept in plain form (leading zeros dropped)", L("aa:bb:cc:dd:ee:08,192.168.050.014") == "1|AA:BB:CC:DD:EE:08|192.168.50.14|")
            notbound = ["aa:bb:cc:dd:ee:04,ignore", "aa:bb:cc:dd:ee:04,192.168.50.9,ignore", "# aa:bb:cc:dd:ee:05,192.168.50.13",
                        "aa:bb:cc:dd:ee:06,[::10]", "aa:bb:cc:dd:ee:07,192.168.50.300", "aa:bb:cc:dd:ee:07,0x0a.1.1.1",
                        "aa:bb:cc:dd:ee:07,192.168.50", "nas,192.168.50.10", "aa:bb:cc:dd:ee:zz,192.168.50.10",
                        "aa-bb-cc-dd-ee-07,192.168.50.10", "*:*:*:*:*:01,192.168.50.10", "aa:bb:cc:dd:ee:07", ""]
            bad = [s for s in notbound if not L(s).startswith("0||")]
            check("not a reservation: ignore, a comment, IPv6 only, a bad address, no MAC, a junk or wildcard MAC, nothing", not bad, bad)
            check("a name that is not a host name is dropped, the record kept",
                  L("aa:bb:cc:dd:ee:09,192.168.50.15,<b>x") == "1|AA:BB:CC:DD:EE:09|192.168.50.15|"
                  and L("aa:bb:cc:dd:ee:09,192.168.50.15," + "n" * 64) == "1|AA:BB:CC:DD:EE:09|192.168.50.15|")
            h1 = os.path.join(w, "hosts1"); h2 = os.path.join(w, "hosts2"); conf = os.path.join(w, "dnsmasq.conf")
            os.mkdir(os.path.join(w, "adir"))
            open(h1, "w").write("set:br0,aa:bb:cc:dd:ee:01,set:aa:bb:cc:dd:ee:01,192.168.50.10,nas\n\n# note\r\nAA:BB:CC:DD:EE:02,192.168.50.11\r\n"
                                "aa:bb:cc:dd:ee:01,192.168.50.99,second-record-of-the-same-mac\n")
            open(h2, "w").write("aa:bb:cc:dd:ee:03,192.168.50.12,cam\naa:bb:cc:dd:ee:02,192.168.50.77,dup-in-second-file\n")
            open(conf, "w").write("user=nobody\ndhcp-host=11:22:33:44:55:66,192.168.50.99\naddn-hosts=%s\n#dhcp-hostsfile=%s\n"
                                  "dhcp-hostsfile=%s #YazDHCP_staticlist#\n  dhcp-hostsfile=relative/hosts\ndhcp-hostsfile=%s\n"
                                  "dhcp-hostsfile=%s\ndhcp-hostsfile=%s\r\ndhcp-hostsfile=%s\n"
                                  % (h2, h2, h1, os.path.join(w, "missing"), os.path.join(w, "adir"), h2, h1))
            want = "<AA:BB:CC:DD:EE:01>192.168.50.10>>nas<AA:BB:CC:DD:EE:02>192.168.50.11>><AA:BB:CC:DD:EE:03>192.168.50.12>>cam"
            # REAPER-RESV-DNSMASQ (review 2026-11-30 D-5): a dhcp-host line of the config that is not the router's own
            # (no set: tag repeating its MAC) is in force, so it counts - first, in config order
            check("the host files the config names, in order: one record per MAC (the first), CRLF and a tagged line read; a "
                  "commented line, a relative path, a missing file, an empty folder and addn-hosts are not taken; the config's "
                  "own dhcp-host line that is not the router's is",
                  T("ext", conf) == "<11:22:33:44:55:66>192.168.50.99>>" + want, T("ext", conf))
            check("no config, or a config with no host file: nothing", T("ext", os.path.join(w, "none")) == "" and T("ext", h1) == "")
            own = "<AA:BB:CC:DD:EE:01>192.168.50.50>>own<11:22:33:44:55:66>192.168.50.60>1.1.1.1>pc"
            check("merge: the own list as it is, then the outside records of the MACs it does not hold (any case)",
                  T("merge", own, want.lower()) == own + "<aa:bb:cc:dd:ee:02>192.168.50.11>><aa:bb:cc:dd:ee:03>192.168.50.12>>cam"
                  and T("merge", "", want) == want and T("merge", own, "") == own)
            check("has: by whole MAC, any case", T("has", want, "aa:bb:cc:dd:ee:03") == "1" and T("has", want, "AA:BB:CC:DD:EE:04") == "0"
                  and T("has", want, "aa:bb:cc:dd:ee") == "0" and T("has", "", "aa:bb:cc:dd:ee:03") == "0")
    finally:
        shutil.rmtree(w, ignore_errors=True)
else:
    print("note: no host C compiler - reaper_resv.c was not run")

# ---- the readers
i4 = web.find("/* 4. dhcp_staticlist reservations: <MAC>IP>DNS>HOST */"); i4a = web.find("/* 4a. REAPER-RESV-EXT"); i4b = web.find("/* 4b. IPv6 A3:")
blk = web[i4a:i4b] if 0 <= i4 < i4a < i4b else ""
check("Devices list: the outside records are marked after the own list, never over an own record, and flagged resv_ext",
      "buf = strdup(reaper_resv_ext());" in blk and "if (idx < 0 || dev[idx].resv) continue;" in blk
      and "dev[idx].resv_ext = 1;" in blk and "\tint  resv_ext;" in web)
check("Devices status: resv_ext per device, resv_addon while an add-on's DHCP page is mounted",
      '\\"resv\\":%d,\\"resv_ext\\":%d,\\"resv_in_pool\\":%d,",' in web and "d->resv ? 1 : 0, d->resv_ext ? 1 : 0, rin);" in web
      and 'websWrite(stream, "\\"resv_addon\\":%d,", reaper_overlay_is("Advanced_DHCP_Content.asp") ? 1 : 0);' in web)
a = web.find('if (!strcmp(action, "set_reserve") || !strcmp(action, "unpin")) {'); b = web.find('nvram_set("dhcp_staticlist", out);', a)
act = web[a:b] if 0 <= a < b else ""
ref = 'if (pin ? (ext || reaper_overlay_is("Advanced_DHCP_Content.asp")) : (ext && !own)) {'
check("pin / unpin: refused (RDEVE_20) for an outside record, and a new pin while an add-on's DHCP page is mounted; an own "
      "record can always be unpinned; decided before anything is written",
      act.count(ref) == 1 and '\\"ek\\":\\"RDEVE_20\\"' in act and 0 < act.find(ref) < act.find("\t\tif (pin) {\n\t\t\tu = rdev_ip2u(ip);")
      and "int ext = rx && reaper_resv_has(rx, umac), own = reaper_resv_has(slist, umac);" in act)
check("pin: an address an outside record holds counts as taken", "sl = reaper_resv_merge(slist, reaper_resv_ext());" in act and "sl = strdup(slist);" not in act)
inj = rd("httpd", "reaper_inject.c")
check("httpd: reaper_overlay_is() = not a node, a page that no longer ships, a file from another filesystem",
      "int reaper_overlay_is(const char *name)\n{\n\treturn name && !reaper_is_node() && reaper_gone_target(name, 0) != NULL && reaper_from_outside(name);\n}" in inj
      and "int reaper_overlay_is(const char *name);" in rd("httpd", "reaper_inject.h"))
dn = rd("httpd", "reaper_devname.c")
check("device names: the own list's reservation name first, then an outside record's",
      'return rdn_list_field(nvram_safe_get("dhcp_staticlist"), 0, 3, mac, out, n) ||\n\t       rdn_list_field(reaper_resv_ext(), 0, 3, mac, out, n);' in dn)
g = rd("rc", "reaper_guest.c")
check("guest allowed devices: the list and its switch are loaded in one statement, the resolver called in the next",
      "rg_resv_load();" in g and 'g[n].ndev = rg_dev_resolve(nvram_safe_get(key), rg_resv_l ? rg_resv_l : "",' in g
      and 'rg_resv_on, nvram_safe_get("lan_ipaddr"),' in g and g.find("static void rg_resv_load(void)") < g.find("static void rg_resv_sig("))
ld = g[g.find("static void rg_resv_load(void)"):g.find("static void rg_resv_sig(")]
check("...the own list counts only while dhcp_static_x is 1; an outside record is in force either way",
      'int st = nvram_get_int("dhcp_static_x") == 1;' in ld and "rg_resv_l = st ? reaper_resv_all() : strdup(reaper_resv_ext());" in ld
      and "rg_resv_on = st || (rg_resv_l && *rg_resv_l);" in ld)
sig = g[g.find("static void rg_resv_sig("):g.find("void reaper_guest_gen(void)")]
check("...and the change signature covers the outside records (unchanged when there are none)",
      "p = reaper_resv_ext();\n\tif (*p) {" in sig)
wg = rd("rc", "wallguard.c")
check("Wallguard client names: the outside records' names after the own list's",
      0 < wg.find('nv = strdup(nvram_safe_get("dhcp_staticlist"));') < wg.find("nv = strdup(reaper_resv_ext());") < wg.find('fopen("/var/lib/misc/dnsmasq.leases", "r")'))
svc = rd("rc", "services.c")
check("the name store's reservation-name test reads both", "char *b = reaper_resv_all(), *rec, *sv = NULL;" in svc)
check("rc's own dhcp-host writer still reads the nvram list alone (dnsmasq never gets a record twice)",
      nocomment(svc).count("reaper_resv_all(") == 1 and "reaper_resv_ext(" not in nocomment(svc) and "reaper_resv_merge(" not in nocomment(svc)
      and nocomment(svc).count('nvram_safe_get("dhcp_staticlist")') >= 2)

# ---- the Devices page
dv = rd("www", "Reaper_Devices.asp")
check("Devices page: the refusal text is mapped", "RDEVE_20:`<#RDEVE_20#>`," in dv)
check("Devices page: a notice with a link to the add-on's page, shown only while resv_addon",
      dv.count('<div class="resvext" id="resvext" style="display:none"><#RDEV_104#> <a href="/reaper_shell.asp#Advanced_DHCP_Content.asp" target="_top"><#RLAN_60#></a></div>') == 1
      and "document.getElementById('resvext').style.display = D.resv_addon ? '' : 'none';" in dv)
check("Devices page: an outside record's Unpin is disabled with the reason; Pin is disabled while an add-on's page is mounted",
      "d.resv_ext ? '<button class=\"btng btnsm\" disabled title=\"' + esc(DERR.RDEVE_20) + '\">'" in dv
      and "(D.resv_addon ? ' disabled title=\"' + esc(DERR.RDEVE_20) + '\"' : (D.store.used/D.store.cap > .95 ?" in dv)
check("Devices page: the attention list never offers to remove an outside record",
      "return d.orphan && !d.resv_ext;" in dv and "x.resv_ip===d.resv_ip && !x.resv_ext;" in dv)
check("Devices page: the notice follows the colour-blind palette rule (no bare colour)",
      ".resvext{margin:0 0 12px;padding:9px 12px;border:1px solid rgba(var(--cb-warn-rgb,217,164,65),var(--hc-edge,.4));" in dv and ".resvext a{color:var(--amber)}" in dv)
packs = sorted(f for f in os.listdir(os.path.join(SRC, "www")) if f.endswith(".dict") and f != "temp.dict")
bad = []
for f in packs:
    t = open(os.path.join(SRC, "www", f), "rb").read().decode("utf-8", "replace")
    for k in ("RDEV_104", "RDEVE_20"):
        m = re.findall(r"^%s=(.+)$" % k, t, re.M)
        if len(m) != 1 or not m[0].strip() or "`" in m[0] or "${" in m[0] or "<" in m[0] or "\\" in m[0]:
            bad.append(f + ":" + k)
check("the two texts are in every language pack, safe inside a template string and inside the page (%d packs)" % len(packs),
      len(packs) >= 20 and not bad, bad)

print("\n%d failure(s)" % len(fails))
for f in fails:
    print("  " + f)
sys.exit(1 if fails else 0)
