#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BQ16 / BQ16 Pro: the stock "smarthaul" helper survives a node report that carries no MLO links (2026-12-30).

WHY THIS EXISTS. rc/smarthaul.c (ASUS code, built for the BQ16 and BQ16 Pro only) listens on a local socket for the
add / update / delete messages the mesh sends about each node. A node whose multi-link uplink is down reports with
no "mlo_link_info". The stock reader walked that list without a check that it exists, so the program ended on such a
message and nothing started it again (field report 2026-12-30, BQ16 mesh, MLO on). The same reader
- copied as many links as the message held into a record that holds MAX_MLO_LINKS of them;
- handed text fields of the message to snprintf() as its format;
- went on with an empty record when the message could not be used (update), and never freed its work memory;
- searched its event table with no end row, so an id that is not in the table read on past it;
- could fill its read buffer with no end byte.
The local RT-BE96U build does not compile this file, so this suite is the first check a change to it gets.

WHAT IT DOES. Compiles the REAL message code of rc/smarthaul.c on the build host (against the tree's own json-c and
stand-in headers) and sends it messages through the real receive routine:
- a normal add, update and delete still work (same records as before);
- the field case: an update for a known node without "mlo_link_info" ends cleanly and the node keeps its record;
- an add without it, without "device_info", without "CFG", without a node address, or with a list of the wrong
  type adds nothing and ends cleanly;
- nine links in one message fill four places and nothing behind the record is written;
- text fields that hold "%" conversions are copied as text; a link without "pap_bssid" is read as zeros;
- an event id that is not in the table calls nothing; text that is not JSON, and a message larger than the read
  buffer, end cleanly;
- 4000 refused and 4000 unchanged messages do not grow the heap;
- the source no longer holds the stock patterns (a message field as a format, the open-ended table search, the
  full-buffer read);
- three mutations: with one check taken out of the same source the program ends on the field message, the links
  run past the record, and the node's record is emptied (so the checks above are real).
Exit 0 pass, 1 fail, 77 skipped (pass release/src/router as argv[1] or REAPER_ROUTER_SRC; needs a host C compiler).
"""
import json, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
SH = os.path.join(SRC, "rc", "smarthaul.c") if SRC else ""
JC = os.path.join(SRC, "json-c") if SRC else ""
if not SRC or not os.path.isfile(SH) or not os.path.isfile(os.path.join(JC, "json_object.c")):
    print("SKIP: no router source tree with rc/smarthaul.c and json-c"); sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    print("SKIP: no host C compiler"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:700] if detail else ""))

text = open(SH, encoding="utf-8", errors="replace").read()
A = text.find("#define SH_ROUNDUP")
B = text.find("\nvoid sh_add_dev2list(")
if A < 0 or B < A:
    print("FAIL the message code was not found in rc/smarthaul.c (anchors moved)"); sys.exit(1)
REGION = text[A:B] + "\n"

# Stand-ins for the headers of the router build. The json-c ones are used only when the tree was never configured.
STUBS = {
    "libasuslog.h": "#define asusdebuglog(...) do { } while (0)\n#define LOG_CUSTOM 0\n#define LOG_SHOWTIME 0\n",
    "config.h": "#define HAVE_INTTYPES_H 1\n#define HAVE_STDINT_H 1\n#define HAVE_STDLIB_H 1\n#define HAVE_STRING_H 1\n"
                "#define HAVE_STRINGS_H 1\n#define HAVE_UNISTD_H 1\n#define HAVE_FCNTL_H 1\n#define HAVE_LIMITS_H 1\n"
                "#define HAVE_STDARG_H 1\n#define HAVE_SYS_TYPES_H 1\n#define HAVE_SYS_STAT_H 1\n#define HAVE_LOCALE_H 1\n"
                "#define HAVE_OPEN 1\n#define HAVE_SNPRINTF 1\n#define HAVE_VSNPRINTF 1\n#define HAVE_VASPRINTF 1\n"
                "#define HAVE_STRDUP 1\n#define HAVE_STRNCASECMP 1\n#define HAVE_STRCASECMP 1\n#define HAVE_SETLOCALE 1\n"
                "#define HAVE_DECL_ISNAN 1\n#define HAVE_DECL_ISINF 1\n#define HAVE_DECL_NAN 1\n#define HAVE_DECL_INFINITY 1\n"
                "#define STDC_HEADERS 1\n#define VERSION \"0.12.1\"\n",
    "json_config.h": "#define JSON_C_HAVE_INTTYPES_H 1\n",
}

HARNESS = r'''
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <errno.h>
#include <unistd.h>
#include <malloc.h>
#include <syslog.h>
#include <sys/time.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <pthread.h>
typedef unsigned char uint8;
typedef unsigned short uint16;
typedef unsigned int uint32;
typedef unsigned int uint;
typedef int bool;
#define TRUE 1
#define FALSE 0
#define ETHER_ADDR_LEN 6
struct ether_addr { uint8 octet[ETHER_ADDR_LEN]; };
#define MACF "%%02x:%%02x:%%02x:%%02x:%%02x:%%02x"
#define ETHER_TO_MACF(ea) (ea).octet[0], (ea).octet[1], (ea).octet[2], (ea).octet[3], (ea).octet[4], (ea).octet[5]
#define eacmp(a, b) memcmp((a), (b), ETHER_ADDR_LEN)
#define eacopy(s, d) memcpy((d), (s), ETHER_ADDR_LEN)
static void _dprintf(const char *fmt, ...) { (void)fmt; }
static void logmessage(const char *tag, const char *fmt, ...) { (void)tag; (void)fmt; }
static int safe_atoi(const char *s) { return s ? (int)strtol(s, NULL, 10) : 0; }
/* the two routines of shared/shutils.c, same text */
static int ether_atoe(const char *a, unsigned char *e)
{
	char *c = (char *) a;
	int i = 0;

	memset(e, 0, ETHER_ADDR_LEN);
	for (;;) {
		e[i++] = (unsigned char) strtoul(c, &c, 16);
		if (!*c++ || i == ETHER_ADDR_LEN)
			break;
	}
	return (i == ETHER_ADDR_LEN);
}
static char *ether_etoa(const unsigned char *e, char *a)
{
	char *c = a;
	int i;

	for (i = 0; i < ETHER_ADDR_LEN; i++) {
		if (i)
			*c++ = ':';
		c += sprintf(c, "%%02X", e[i] & 0xff);
	}
	return a;
}
#include "smarthaul.h"
#include <json.h>
void dump_sh(smarthaul_t *smarthaul);
#include "%s"
/* what the message code calls outside itself */
static int sh_ls_prep_1(struct sh_mbh *m) { (void)m; return 0; }
static int sh_ls_expand_score_1(struct sh_mbh *m, uint8 l) { (void)m; (void)l; return 0; }
static int sh_ls_reduce_score_1(struct sh_mbh *m, uint8 l) { (void)m; (void)l; return 0; }
static int sh_ls_prep_2(struct sh_mbh *m) { (void)m; return 0; }
static int sh_ls_expand_score_2(struct sh_mbh *m, uint8 l) { (void)m; (void)l; return 0; }
static int sh_ls_reduce_score_2(struct sh_mbh *m, uint8 l) { (void)m; (void)l; return 0; }
void dump_sh(smarthaul_t *smarthaul) { (void)smarthaul; }
static int quiet;
static void show(const char *what, const struct ether_addr *mac, const sh_mlo_info_t *mi)
{
	char m[18], p[18];
	int i;

	if (quiet) return;
	printf("%%s mac=%%s links=%%d", what, ether_etoa(mac->octet, m), mi->mlo_num_links);
	for (i = 0; i < mi->mlo_num_links && i < MAX_MLO_LINKS; i++)
		printf(" [%%d:%%s]", mi->mlo_link_info[i].wlc_unit, ether_etoa(mi->mlo_link_info[i].pap_bssid.octet, p));
	printf("\n");
}
void sh_add_dev2list(smarthaul_t *smarthaul, sh_dev_info_t *new_dev)
{
	sh_root_info_t *root = (sh_root_info_t *)smarthaul->dev_info;
	sh_repeater_node_t *n = calloc(1, sizeof(*n));

	show("ADD", &new_dev->self_mac, &new_dev->mlo_info);
	memcpy(&n->mlo_info, &new_dev->mlo_info, sizeof(sh_mlo_info_t));
	memcpy(&n->self_mac, &new_dev->self_mac, ETHER_ADDR_LEN);
	n->next = root->rpt_list;
	root->rpt_list = n;
	root->num_repeaters++;
}
int sh_activate_bh(smarthaul_t *s, sh_repeater_node_t *n, sh_dev_info_t *l) { (void)s; (void)l; if (!quiet) printf("ACT\n"); return 0; }
void sh_deactivate_bh(smarthaul_t *s, sh_repeater_node_t *n) { (void)s; (void)n; if (!quiet) printf("DEACT\n"); }

static char msg[8192];
static smarthaul_t sm;
static sh_root_info_t root;

static void deliver(const char *m, size_t len)
{
	int fd[2];

	if (socketpair(AF_UNIX, SOCK_STREAM, 0, fd) < 0) { printf("ERR socketpair\n"); exit(3); }
	if (write(fd[0], m, len) != (ssize_t)len) { printf("ERR write\n"); exit(3); }
	shutdown(fd[0], SHUT_WR);
	sh_ipc_receive(&sm, fd[1]);
	close(fd[0]);
	close(fd[1]);
}

int main(int argc, char **argv)
{
	FILE *f;
	size_t len;
	sh_repeater_node_t *n;
	int i;

	if (argc < 3 || !(f = fopen(argv[2], "rb"))) return 2;
	len = fread(msg, 1, sizeof(msg) - 1, f);
	fclose(f);
	setvbuf(stdout, NULL, _IONBF, 0);
	sm.dev_info = &root;
	if (strstr(argv[1], "node")) {	/* one node already known, three links */
		n = calloc(1, sizeof(*n));
		ether_atoe("02:00:00:00:00:01", n->self_mac.octet);
		ether_atoe("02:00:00:00:00:0C", n->mlo_info.self_mld_addr.octet);
		n->mlo_info.mlo_num_links = 3;
		for (i = 0; i < 3; i++) {
			n->mlo_info.mlo_link_info[i].wlc_unit = i;
			n->mlo_info.mlo_link_info[i].link_id = i;
			n->mlo_info.mlo_link_info[i].pap_bssid.octet[0] = 0x02;
			n->mlo_info.mlo_link_info[i].pap_bssid.octet[5] = 0xA0 + i;
		}
		root.rpt_list = n;
		root.num_repeaters = 1;
	}
	if (strstr(argv[1], "direct")) {	/* the reader alone, with marked bytes behind the record */
		struct { sh_dev_info_t d; unsigned char guard[96]; } box;
		int r, bad = 0;

		memset(&box, 0, sizeof(box));
		memset(box.guard, 0xA5, sizeof(box.guard));
		r = sh_process_ipc_data(&box.d, msg);
		for (i = 0; i < (int)sizeof(box.guard); i++)
			if (box.guard[i] != 0xA5) bad++;
		printf("RET=%%d NUM=%%d GUARD=%%s\n", r, box.d.mlo_info.mlo_num_links, bad ? "bad" : "ok");
	} else if (strstr(argv[1], "loop")) {	/* the same message many times: the heap must not grow */
		struct mallinfo a, b;

		quiet = 1;
		for (i = 0; i < 50; i++) deliver(msg, len);
		a = mallinfo();
		for (i = 0; i < 4000; i++) deliver(msg, len);
		b = mallinfo();
		printf("GROW=%%d\n", (int)(b.uordblks - a.uordblks));
	} else
		deliver(msg, len);
	for (n = root.rpt_list; n; n = n->next)
		{ quiet = 0; show("NODE", &n->self_mac, &n->mlo_info); }
	printf("COUNT=%%d\nDONE\n", root.num_repeaters);
	return 0;
}
'''

td = tempfile.mkdtemp(prefix="shipc_")
try:
    inc = os.path.join(td, "inc"); os.makedirs(inc)
    for f, body in STUBS.items():
        open(os.path.join(inc, f), "w").write(body)
    shutil.copy(os.path.join(SRC, "rc", "smarthaul.h"), inc)
    open(os.path.join(inc, "rc.h"), "w").write("")
    open(os.path.join(inc, "ethernet.h"), "w").write("")
    # the tree's json-c, built for the host; objects go to the work folder, nothing is written into the tree
    objs = []
    jerr = ""
    for f in ("arraylist", "debug", "json_c_version", "json_object", "json_object_iterator", "json_tokener",
              "json_util", "linkhash", "printbuf", "random_seed"):
        o = os.path.join(td, f + ".o")
        r = subprocess.run([CC, "-std=gnu99", "-w", "-O1", "-D_GNU_SOURCE", "-I" + JC, "-I" + inc, "-c",
                            os.path.join(JC, f + ".c"), "-o", o], capture_output=True, text=True)
        if r.returncode != 0: jerr += r.stderr[:400]
        objs.append(o)
    if jerr:
        print("SKIP: the tree's json-c does not build on this host: " + jerr[:300].replace("\n", " ")); sys.exit(77)

    def build(name, region):
        src = os.path.join(td, name + "_region.c"); open(src, "w", encoding="utf-8").write(region)
        c = os.path.join(td, name + ".c"); open(c, "w").write(HARNESS % src.replace("\\", "/"))
        exe = os.path.join(td, name)
        r = subprocess.run([CC, "-std=gnu99", "-w", "-O1", "-I" + inc, "-I" + JC, "-o", exe, c] + objs + ["-lm", "-lpthread"],
                           capture_output=True, text=True)
        return (exe if r.returncode == 0 else None), r.stderr[:1500]

    nmsg = [0]
    def run(exe, mode, message):
        nmsg[0] += 1
        p = os.path.join(td, "m%d.txt" % nmsg[0])
        data = message if isinstance(message, bytes) else message.encode()
        open(p, "wb").write(data)
        try:
            r = subprocess.run([exe, mode, p], capture_output=True, text=True, timeout=60)
            return r.returncode, r.stdout
        except subprocess.TimeoutExpired:
            return 999, "<timeout>"
    def ended_clean(res): return res[0] == 0 and res[1].rstrip().endswith("DONE")
    def nodes(res): return re.findall(r"^NODE (.*)$", res[1], re.M)
    def adds(res): return re.findall(r"^ADD (.*)$", res[1], re.M)

    N1 = "02:00:00:00:00:01"
    KNOWN = "mac=02:00:00:00:00:01 links=3 [0:02:00:00:00:00:A0] [1:02:00:00:00:00:A1] [2:02:00:00:00:00:A2]"
    def links(n, first=0xB0):
        return dict((str(i), {"pap_bssid": "02:00:00:00:00:%02X" % (first + i)}) for i in range(n))
    def m(eid, re_mac=N1, dev=None, **extra):
        cfg = {"eid": str(eid)}
        if re_mac is not None: cfg["re_mac"] = re_mac
        if dev is not None: cfg["device_info"] = dev
        cfg.update(extra)
        return json.dumps({"CFG": cfg})
    def dev(n=3, mld="02:00:00:00:00:0D", **kw):
        d = {"map_unit": "2"}
        if mld is not None: d["mld_mac"] = mld
        if n is not None: d["mlo_link_info"] = links(n)
        d.update(kw)
        return d

    exe, err = build("fix", REGION)
    check("the real message code of rc/smarthaul.c compiles on the host", exe is not None, err)
    if exe:
        print("-- ordinary messages")
        r = run(exe, "empty", m(1, "02:00:00:00:00:02", dev(3)))
        check("add: the node is added with its three links",
              ended_clean(r) and adds(r) == ["mac=02:00:00:00:00:02 links=3 [0:02:00:00:00:00:B0] [1:02:00:00:00:00:B1] [2:02:00:00:00:00:B2]"], r)
        r = run(exe, "node", m(2, N1, dev(2)))
        check("update: a known node takes the new link list",
              ended_clean(r) and nodes(r) == ["mac=02:00:00:00:00:01 links=2 [0:02:00:00:00:00:B0] [1:02:00:00:00:00:B1]"] and not adds(r), r)
        r = run(exe, "node", m(2, "02:00:00:00:00:03", dev(3)))
        check("update: a node that is not known is added", ended_clean(r) and len(adds(r)) == 1 and "COUNT=2" in r[1], r)
        r = run(exe, "node", m(3, N1))
        check("delete: the node leaves the list", ended_clean(r) and nodes(r) == [] and "COUNT=0" in r[1], r)

        print("-- the field case and its relatives")
        r = run(exe, "node", m(2, N1, dev(None)))
        check("update without mlo_link_info: ends cleanly, the node keeps its record, nothing is switched",
              ended_clean(r) and nodes(r) == [KNOWN] and not adds(r) and "ACT" not in r[1], r)
        r = run(exe, "empty", m(1, N1, dev(None)))
        check("add without mlo_link_info: ends cleanly, nothing added", ended_clean(r) and not adds(r) and "COUNT=0" in r[1], r)
        for label, message in (
                ("without device_info", m(1, N1)),
                ("without CFG", json.dumps({"OTHER": {"eid": "1"}})),
                ("with CFG that is a text", json.dumps({"CFG": "1"})),
                ("without a node address", m(1, None, dev(3))),
                ("with a node address that is not one", m(1, "not-a-mac", dev(3))),
                ("with a link list that is a text", m(1, N1, dev(None, mlo_link_info="0"))),
                ("with a link list that is an array", m(1, N1, dev(None, mlo_link_info=[1, 2]))),
                ("with a link list that is a number", m(1, N1, dev(None, mlo_link_info=7))),
                ("with device_info that is a number", m(1, N1, 5))):
            for eid, mode in ((1, "empty"), (2, "node")):
                r = run(exe, mode, message.replace('"eid": "1"', '"eid": "%d"' % eid))
                want = [KNOWN] if mode == "node" else []
                check("%s %s: ends cleanly, list unchanged" % ("add" if eid == 1 else "update", label),
                      ended_clean(r) and nodes(r) == want and not adds(r), r)
        r = run(exe, "empty", m(1, N1, dev(3, mld=None)))
        check("add without mld_mac: accepted, the MLD address stays empty", ended_clean(r) and len(adds(r)) == 1, r)
        r = run(exe, "node", m(3, None))
        check("delete without a node address: ends cleanly, list unchanged", ended_clean(r) and nodes(r) == [KNOWN], r)

        print("-- size limits")
        r = run(exe, "direct", m(1, N1, dev(9)))
        check("nine links: four are read and nothing behind the record is written",
              ended_clean(r) and "RET=4 NUM=4 GUARD=ok" in r[1], r)
        r = run(exe, "empty", m(1, N1, dev(9)))
        check("nine links through the receive routine: the node is added with four", ended_clean(r) and adds(r) and "links=4" in adds(r)[0], r)
        r = run(exe, "direct", m(1, N1, dev(4)))
        check("four links: all four are read", ended_clean(r) and "RET=4 NUM=4 GUARD=ok" in r[1], r)
        big = m(1, N1, dev(3))
        big = big[:-1] + ", " + '"pad": "' + "x" * 4000 + '"}'
        r = run(exe, "empty", big)
        check("a message larger than the read buffer ends cleanly, nothing added", ended_clean(r) and not adds(r), r)
        r = run(exe, "empty", b"{" + b" " * 2047)
        check("a read buffer full of text with no end ends cleanly", ended_clean(r) and not adds(r), r)

        print("-- text that looks like a format")
        PCT = "%s%s%s%s%s%s%n%n"
        r = run(exe, "empty", m(1, PCT, dev(3)))
        check("node address made of conversions: refused, ends cleanly", ended_clean(r) and not adds(r), r)
        r = run(exe, "empty", m(1, N1, dev(3, mld=PCT)))
        check("mld_mac made of conversions: copied as text, ends cleanly", ended_clean(r) and len(adds(r)) == 1, r)
        d = dev(3); d["mlo_link_info"]["1"]["pap_bssid"] = PCT
        r = run(exe, "empty", m(1, N1, d))
        check("pap_bssid made of conversions: copied as text, ends cleanly", ended_clean(r) and len(adds(r)) == 1 and "links=3" in adds(r)[0], r)
        r = run(exe, "node", m(3, PCT))
        check("delete with a node address made of conversions: ends cleanly, list unchanged", ended_clean(r) and nodes(r) == [KNOWN], r)
        d = dev(3); del d["mlo_link_info"]["0"]["pap_bssid"]; d["mlo_link_info"]["2"] = 5
        r = run(exe, "empty", m(1, N1, d))
        check("a link without pap_bssid and a link that is a number are read as zeros",
              ended_clean(r) and adds(r) == ["mac=02:00:00:00:00:01 links=3 [0:00:00:00:00:00:00] [1:02:00:00:00:00:B1] [2:00:00:00:00:00:00]"], r)

        print("-- events and junk")
        for eid in ("0", "4", "9", "-1", "65536", "abc", ""):
            r = run(exe, "node", m(eid, N1, dev(2)))
            check("event id '%s' is not in the table: nothing is called" % eid, ended_clean(r) and nodes(r) == [KNOWN] and not adds(r), r)
        r = run(exe, "node", json.dumps({"CFG": {"re_mac": N1}}))
        check("a message with no event id calls nothing", ended_clean(r) and nodes(r) == [KNOWN], r)
        for label, junk in (("plain text", "hello"), ("half a message", '{"CFG": {"eid": "2", "re_mac"'), ("an array", "[1,2,3]")):
            r = run(exe, "node", junk)
            check("%s ends cleanly, list unchanged" % label, ended_clean(r) and nodes(r) == [KNOWN], r)

        print("-- memory")
        def grow(res):
            g = re.search(r"^GROW=(-?\d+)$", res[1], re.M); return int(g.group(1)) if g else 10 ** 9
        r = run(exe, "loop node", m(2, N1, dev(None)))
        check("4000 refused updates do not grow the heap (%d bytes)" % grow(r), ended_clean(r) and grow(r) < 16384, r)
        r = run(exe, "loop empty", m(1, N1, dev(None)))
        check("4000 refused adds do not grow the heap (%d bytes)" % grow(r), ended_clean(r) and grow(r) < 16384, r)
        same = {"map_unit": "2", "mld_mac": "02:00:00:00:00:0C",
                "mlo_link_info": dict((str(i), {"pap_bssid": "02:00:00:00:00:%02X" % (0xA0 + i)}) for i in range(3))}
        r = run(exe, "loop node", m(2, N1, same))
        check("4000 updates that change nothing do not grow the heap (%d bytes)" % grow(r),
              ended_clean(r) and grow(r) < 16384 and nodes(r) == [KNOWN], r)

    print("-- the source")
    check("no message field is used as a format",
          not re.search(r"snprintf\s*\([^;]*,\s*json_object_get_string\s*\(", REGION), "")
    check("the event table is searched inside its own size", "handler->event_id > 0; handler++" not in REGION
          and "sizeof(SH_CFG_EVENTS) / sizeof(SH_CFG_EVENTS[0])" in REGION)
    check("the read keeps one byte for the end of the text", "read(sockfd, buf, sizeof(buf) - 1)" in REGION
          and "read(sockfd, buf, sizeof(buf))" not in REGION)

    print("-- mutations")
    G1 = "mlo_link_infoObj == NULL || !json_object_is_type(mlo_link_infoObj, json_type_object)"
    G2 = "if (cnt >= MAX_MLO_LINKS)"
    G3 = "    if (!sh_process_ipc_data(new_dev, data)) {\n        free(new_dev);\n        return 0;\n    }\n"
    check("the three checks are in the source once each", REGION.count(G1) == 1 and REGION.count(G2) == 1 and REGION.count(G3) == 1,
          (REGION.count(G1), REGION.count(G2), REGION.count(G3)))
    if REGION.count(G1) == 1 and REGION.count(G2) == 1 and REGION.count(G3) == 1:
        e1, err = build("mut1", REGION.replace(G1, "0"))
        r = run(e1, "node", m(2, N1, dev(None))) if e1 else (0, err)
        check("MUTATION: without the check for the link list the field message ends the program", e1 is not None and r[0] < 0 and "DONE" not in r[1], r)
        e2, err = build("mut2", REGION.replace(G2, "if (0)"))
        r = run(e2, "direct", m(1, N1, dev(9))) if e2 else (0, err)
        check("MUTATION: without the link limit the links run past the record", e2 is not None and ("GUARD=bad" in r[1] or r[0] != 0), r)
        e3, err = build("mut3", REGION.replace(G3, "    sh_process_ipc_data(new_dev, data);\n"))
        r = run(e3, "node", m(2, N1, dev(None))) if e3 else (0, err)
        check("MUTATION: with the result ignored the known node loses its links", e3 is not None and nodes(r) != [KNOWN], r)
finally:
    shutil.rmtree(td, ignore_errors=True)

print("\n%d check(s) failed" % len(fails) if fails else "\nall checks passed")
for f in fails: print("  - " + f)
sys.exit(1 if fails else 0)
