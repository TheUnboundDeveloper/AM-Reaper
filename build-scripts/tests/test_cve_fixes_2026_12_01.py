#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The fixes taken from the 2026-12-01 CVE check (CVEs published 2026-11-03..2026-12-01, plus two older open ones).

WHY THIS EXISTS. Every item has an upstream fix; none will ever reach this 4.19 kernel or these package versions by
itself, so each is a backport made here:
- CVE-2026-139281, kernel (upstream 48d522b65fb0): find_prev_fhdr() kept the offset of the IPv6 Next Header field in a
  u8. A long extension-header chain put it past byte 255; reassembly then rewrote another byte and conntrack /
  ip6tables judged a different transport header from the one delivered. int.
- CVE-2026-99283, kernel (upstream bf80e6802273): an RST that leaves a conntrack entry ESTABLISHED (inexact sequence)
  still took the 10 s CLOSE timeout. It takes the UNACK timeout; a closing RST still gets CLOSE.
- CVE-2026-99859, kernel (upstream 1e860f42f41c): ppp_ccp_peek() used its data pointer after a second
  pskb_may_pull(), which may move the data. Re-read.
- CVE-2026-99860, kernel (upstream 6fb4e32f2ce3): a reassembled packet keeps the first fragment's IPsec path, so a
  fragment that came in under another transform, or none, passed as authenticated. A fragment whose path differs from
  the queue's ends the datagram. 4.19 form: skb->sp.
- CVE-2026-100015, kernel (upstream d06ae66516e1): L2TP transmit read send_seq and the header length apart; a writer
  in between left 4 uninitialised bytes in the packet or overwrote the payload start. One snapshot per packet.
  4.19 form: l2tp_xmit_skb() takes hdr_len from its caller and calls session->build_header.
- CVE-2026-103933, netatalk 3.0.5 (upstream 7ce1448caf): get_eacontent() subtracted 8 from an int maxreply of 1..8 and
  then read the sidecar's own ea_size past the reply buffer. The native-xattr path had the same subtraction; upstream
  guards both.
- CVE-2026-62320, netatalk 3.0.5 (upstream 2128c2ba / cc0a9d16): a DSI frame longer than the server quantum was cut
  and its tail read as the next frame. Refused. NOT a plain copy of the upstream hunk: 3.0.5 reads a DSIWrite's data
  after the request block up to dsi_len, and upstream itself later relaxed its first rule for writes (the quantum
  bounds the DATA, the request block rides on top) - a plain copy would refuse a full-size write. The rule is one
  pure function, run here on the host.
- CVE-2026-125221, FFmpeg 4.4.2 (upstream 972fe1ccd326): the FLAC parser's score_header() recursed once per buffered
  header. Scored from the last header backwards instead. 4.4.2 differs from upstream (best_score starts at 0, strict
  ">"), so the backward loop is not upstream's line: this test compiles the tree's two functions and compares them
  with the old recursive scoring on random header lists, then runs 300,000 headers on a 256 KB stack.
- CVE-2026-132049, lldpd 0.9.8 (upstream f39254f3ef37 + the bounds of 5c3479463a91): the liblldpctl MED location
  getters trusted lengths a neighbour sets.

WHAT IT DOES. Pins each change in the source the build compiles; two host runs (above). Exit 0 pass, 1 fail, 77 skip.
"""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "netatalk-3.0.5", "libatalk", "dsi", "dsi_stream.c")):
    print("SKIP: no router source tree"); sys.exit(77)
K = os.path.normpath(os.path.join(SRC, "..", "..", "src-rt-5.04behnd.4916", "kernel", "linux-4.19"))
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:300] if detail else ""))
rd = lambda *p: open(os.path.join(*p), encoding="utf-8", errors="replace").read()
def func(text, head):
    a = text.find(head)
    return "" if a < 0 else text[a:text.find("\n}\n", a) + 3]
gcc = shutil.which("gcc") or shutil.which("cc")

# ------------------------------------------------------------------ kernel
if os.path.isdir(K):
    r = rd(K, "net", "ipv6", "netfilter", "nf_conntrack_reasm.c")
    f = func(r, "find_prev_fhdr(struct sk_buff *skb, u8 *prevhdrp, int *prevhoff, int *fhoff)")
    check("CVE-2026-139281: find_prev_fhdr() keeps the Next Header offset in an int",
          "\tint prev_nhoff = netoff + offsetof(struct ipv6hdr, nexthdr);" in f and "u8 prev_nhoff" not in r
          and "*prevhoff = prev_nhoff;" in f)

    t = rd(K, "net", "netfilter", "nf_conntrack_proto_tcp.c")
    check("CVE-2026-99283: an RST that leaves the entry ESTABLISHED takes the UNACK timeout; no blanket CLOSE timeout for RSTs",
          re.search(r"else if \(unlikely\(index == TCP_RST_SET &&\s*new_state == TCP_CONNTRACK_ESTABLISHED\)\)\s*"
                    r"timeout = timeouts\[TCP_CONNTRACK_UNACK\];", t) is not None
          and re.search(r"index == TCP_RST_SET\)\)\s*timeout = timeouts\[TCP_CONNTRACK_CLOSE\];", t) is None)
    check("CVE-2026-99283: the inexact-RST branch it relies on is there (new_state = old_state, be0502a3f2e9)",
          re.search(r"keep\s*\*?\s*established state to allow a possible challenge ACK\.\s*\*/\s*new_state = old_state;", t) is not None)

    p = func(rd(K, "drivers", "net", "ppp", "ppp_generic.c"), "\nppp_ccp_peek(struct ppp *ppp, struct sk_buff *skb, int inbound)")
    i1 = p.find("if (!pskb_may_pull(skb, len + 2))"); i2 = p.find("dp = skb->data + 2;", i1); i3 = p.find("dp += CCP_HDRLEN;")
    check("CVE-2026-99859: ppp_ccp_peek() takes dp again after the second pskb_may_pull(), before it is used",
          0 < i1 < i2 < i3 and p.count("dp = skb->data + 2;") == 2, (i1, i2, i3))

    fh = rd(K, "include", "net", "inet_frag.h"); xh = rd(K, "include", "net", "xfrm.h")
    fr = rd(K, "net", "ipv4", "inet_fragment.c")
    ins = func(fr, "int inet_frag_queue_insert(struct inet_frag_queue *q, struct sk_buff *skb,")
    se = func(xh, "secpath_equal(const struct sk_buff *skb1, const struct sk_buff *skb2)")
    check("CVE-2026-99860: its own return code, and secpath_equal() compares both paths transform by transform (true without CONFIG_XFRM)",
          "#define IPFRAG_MIXED_SECPATH\t3" in fh and "#define IPFRAG_OVERLAP\t2" in fh
          and "if (!sp1 || !sp2)\n\t\treturn sp1 == sp2;" in se and "if (sp1->len != sp2->len)\n\t\treturn false;" in se
          and "if (sp1->xvec[i] != sp2->xvec[i])" in se and "#else\n\treturn true;\n#endif" in se
          and "const struct sec_path *sp1 = skb1->sp;" in se)
    i_chk = ins.find("if (last && !secpath_equal(last, skb))\n\t\treturn IPFRAG_MIXED_SECPATH;")
    check("CVE-2026-99860: the queue refuses a fragment whose path differs from the last one queued, before anything is linked in",
          "#include <net/xfrm.h>" in fr and "struct sk_buff *last = q->fragments_tail;" in ins
          and 0 < i_chk < ins.find("skb_gso_reset(skb);") < ins.find("fragrun_create(q, skb);"), i_chk)
    v4 = rd(K, "net", "ipv4", "ip_fragment.c"); v6 = rd(K, "net", "ipv6", "reassembly.c")
    check("CVE-2026-99860: IPv4 and IPv6 count an overlap only for an overlap; the refusal still kills the queue",
          re.search(r"if \(err == IPFRAG_OVERLAP\)[^\n]*\n\t\t__IP_INC_STATS\(net, IPSTATS_MIB_REASM_OVERLAPS\);\n\terr = -EINVAL;\ndiscard_qp:\n\tinet_frag_kill\(", v4) is not None
          and re.search(r"if \(err == IPFRAG_OVERLAP\)[^\n]*\n\t\t__IP6_INC_STATS\(net, ip6_dst_idev\(skb_dst\(skb\)\),\n\t\t\t\tIPSTATS_MIB_REASM_OVERLAPS\);\n\terr = -EINVAL;\ndiscard_fq:\n\tinet_frag_kill\(", v6) is not None)
    check("CVE-2026-99860: the conntrack IPv6 reassembler (third caller) drops the queue on any code but a duplicate",
          re.search(r"err = inet_frag_queue_insert\(&fq->q, skb, offset, end\);\s*if \(err\) \{\s*if \(err == IPFRAG_DUP\) \{.*?\}\s*goto insert_error;", r, re.S) is not None)

    L = os.path.join(K, "net", "l2tp")
    lc = rd(L, "l2tp_core.c"); lh = rd(L, "l2tp_core.h")
    plain = {}
    for fn in ("l2tp_core.c", "l2tp_netlink.c", "l2tp_ppp.c", "l2tp_debugfs.c", "l2tp_eth.c"):
        s = re.sub(r"(READ|WRITE)_ONCE\(session->send_seq", "", rd(L, fn))
        n = len(re.findall(r"session->send_seq(?! = cfg->send_seq;)", s))
        if n: plain[fn] = n
    check("CVE-2026-100015: every read and write of session->send_seq goes through READ_ONCE / WRITE_ONCE (session create apart)",
          not plain, plain)
    check("CVE-2026-100015: send_seq is its own bool in the session (a bitfield cannot be read once); the config struct keeps its bitfield",
          re.search(r"\tchar\t\t\tifname\[IFNAMSIZ\];\n\tbool\t\t\tsend_seq;", lh) is not None
          and lh.count("unsigned int\t\tsend_seq:1;") == 1)
    sh = func(lc, "static void l2tp_session_set_header_len(struct l2tp_session *session, int version)")
    check("CVE-2026-100015: hdr_len is the maximum (10 for L2TPv2) and no longer follows send_seq; the setter is private to the file",
          "session->hdr_len = 10;" in sh and "send_seq" not in sh and "EXPORT_SYMBOL_GPL(l2tp_session_set_header_len)" not in lc
          and "l2tp_session_set_header_len" not in lh and lc.count("l2tp_session_set_header_len(") == 2
          and "l2tp_session_set_header_len" not in rd(L, "l2tp_ppp.c") + rd(L, "l2tp_netlink.c"))
    xs = func(lc, "int l2tp_xmit_skb(struct l2tp_session *session, struct sk_buff *skb, int hdr_len)")
    i_s = xs.find("bool send_seq = READ_ONCE(session->send_seq);"); i_l = xs.find("if (tunnel->version == L2TP_HDR_VER_2)\n\t\thdr_len = send_seq ? 10 : 6;")
    i_h = xs.find("headroom = NET_SKB_PAD"); i_b = xs.find("session->build_header(session, __skb_push(skb, hdr_len), send_seq);")
    i_u = xs.find("udp_len = uhlen + hdr_len + data_len;")
    check("CVE-2026-100015: transmit takes ONE snapshot; the same value sizes the headroom, the pushed header, what the builder writes and the UDP length",
          0 < i_s < i_l < i_h < i_b < i_u and xs.count("session->send_seq") == 1, (i_s, i_l, i_h, i_b, i_u))
    b2 = func(lc, "static int l2tp_build_l2tpv2_header(struct l2tp_session *session, void *buf,")
    b3 = func(lc, "static int l2tp_build_l2tpv3_header(struct l2tp_session *session, void *buf,")
    check("CVE-2026-100015: both header builders write from the snapshot they are handed, never from the session",
          "bool send_seq)" in b2 and b2.count("if (send_seq)") == 2 and "session->send_seq" not in b2
          and "bool send_seq)" in b3 and b3.count("if (send_seq)") == 1 and "session->send_seq" not in b3
          and "int (*build_header)(struct l2tp_session *session, void *buf, bool send_seq);" in lh)
    check("CVE-2026-100015: the L2TPv3 length never depended on send_seq, so the Ethernet pseudowire keeps passing session->hdr_len",
          "session->hdr_len = 4 + session->cookie_len;" in sh and "l2tp_xmit_skb(session, skb, session->hdr_len);" in rd(L, "l2tp_eth.c"))
else:
    print("skip the kernel checks (no kernel tree next to the router source)")

# ------------------------------------------------------------------ netatalk
N = os.path.join(SRC, "netatalk-3.0.5")
ea = func(rd(N, "libatalk", "vfs", "ea_ad.c"), "int get_eacontent(VFS_FUNC_ARGS_EA_GETCONTENT)")
i_g = ea.find("if (maxreply <= MAX_REPLY_EXTRA_BYTES) {"); i_sub = ea.find("maxreply -= MAX_REPLY_EXTRA_BYTES;")
i_g2 = ea.find("if ((size_t)maxreply < (*ea.ea_entries)[count].ea_size) {"); i_rd = ea.find("if (read(fd, rbuf, toread) != (ssize_t)toread) {")
check("CVE-2026-103933: get_eacontent() refuses a maxreply of 8 or less BEFORE the subtraction (fd closed, AFPERR_PARAM)",
      0 < i_g < i_sub and re.search(r"if \(maxreply <= MAX_REPLY_EXTRA_BYTES\) \{.*?close\(fd\);\s*ret = AFPERR_PARAM;\s*break;", ea, re.S) is not None, (i_g, i_sub))
check("CVE-2026-103933: a reply smaller than the attribute is an error, never a short copy; read() takes the attribute's size only after both tests",
      i_sub < i_g2 < ea.find("toread = (*ea.ea_entries)[count].ea_size;") < i_rd
      and "? maxreply : (*ea.ea_entries)[count].ea_size" not in ea and "if (maxreply > MAX_EA_SIZE)" in ea, (i_g2, i_rd))
es = func(rd(N, "libatalk", "vfs", "ea_sys.c"), "int sys_get_eacontent(VFS_FUNC_ARGS_EA_GETCONTENT)")
check("the native-xattr path has the same guard before its subtraction (no negative size reaches getxattr)",
      0 < es.find("if (maxreply <= MAX_REPLY_EXTRA_BYTES) {") < es.find("maxreply -= MAX_REPLY_EXTRA_BYTES;") < es.find("sys_lgetxattr(")
      and re.search(r"if \(maxreply <= MAX_REPLY_EXTRA_BYTES\) \{.*?return AFPERR_PARAM;", es, re.S) is not None)

ds = rd(N, "libatalk", "dsi", "dsi_stream.c")
rcv = func(ds, "int dsi_stream_receive(DSI *dsi)")
i_ok = rcv.find("if (!dsi_frame_len_ok(dsi->header.dsi_command, ntohl(dsi->header.dsi_len),")
check("CVE-2026-62320: dsi_stream_receive() judges the frame length before it reads the payload, and ends the read on a refusal",
      0 < i_ok < rcv.find("dsi->cmdlen = MIN(ntohl(dsi->header.dsi_len), dsi->server_quantum);") < rcv.find("dsi_stream_read(dsi, dsi->commands, dsi->cmdlen)")
      and re.search(r"ntohl\(dsi->header\.dsi_data\.dsi_doff\), dsi->server_quantum\)\) \{.*?return 0;\s*\}", rcv, re.S) is not None, i_ok)
dt = rd(N, "libatalk", "dsi", "dsi_tcp.c")
check("CVE-2026-62320: the first frame of a session (before login) longer than the quantum ends that session",
      re.search(r"if \(ntohl\(dsi->header\.dsi_len\) > dsi->server_quantum\) \{.*?exit\(EXITERR_CLNT\);\s*\}\s*/\* make sure we don't over-write our buffers\. \*/", dt, re.S) is not None)
ad = rd(N, "etc", "afpd", "afp_dsi.c")
check("CVE-2026-62320: a DSIWrite carrying an unknown AFP call has its data drained before the reply (as the spurious-command case already did)",
      re.search(r'"\(write\) bad function %x", function\);.*?dsi_writeinit\(dsi, dsi->data, DSI_DATASIZ\);\s*dsi_writeflush\(dsi\);\s*dsi->datalen = 0;', ad, re.S) is not None)
check("CVE-2026-62320: dsi_writeinit() still refuses a request block outside the bytes received (the lengths the rule lets through are ones it accepts)",
      "header > total || header > dsi->cmdlen" in rd(N, "libatalk", "dsi", "dsi_write.c"))
hm = re.search(r"\nstatic int dsi_frame_len_ok\(uint8_t command, uint32_t dsi_len, uint32_t dsi_doff, uint32_t quantum\)\n\{.*?\n\}\n", ds, re.S)
wm = re.search(r"#define DSIFUNC_WRITE\s+(\d+)", rd(N, "include", "atalk", "dsi.h"))
check("dsi_frame_len_ok() and DSIFUNC_WRITE found", hm is not None and wm is not None)
if hm and wm and gcc:
    d = tempfile.mkdtemp(prefix="cvdsi")
    c = os.path.join(d, "t.c")
    open(c, "w").write("#include <stdint.h>\n#include <stdio.h>\n#define DSIFUNC_WRITE %s\n#define DSIFUNC_CMD 2\n" % wm.group(1) + hm.group(0) + r"""
int main(void){
    uint32_t Q = 0x100000;
    struct { uint8_t c; uint32_t len, doff; } t[] = {
        {DSIFUNC_CMD, 0, 0}, {DSIFUNC_CMD, Q, 0}, {DSIFUNC_CMD, Q + 1, 0}, {DSIFUNC_CMD, 0xffffffffu, 0},
        {DSIFUNC_CMD, Q + 1, 12},                      /* a data offset means nothing outside a DSIWrite */
        {DSIFUNC_WRITE, Q, 12}, {DSIFUNC_WRITE, Q + 12, 12},   /* a full quantum of data after the request block */
        {DSIFUNC_WRITE, Q + 13, 12}, {DSIFUNC_WRITE, 0xffffffffu, 12},
        {DSIFUNC_WRITE, 8, 12},                        /* the offset is past the frame */
        {DSIFUNC_WRITE, 12, 12},                       /* a write with no data */
        {DSIFUNC_WRITE, Q, 0}, {DSIFUNC_WRITE, Q + 1, 0},      /* offset 0: the whole frame is the request */
        {DSIFUNC_WRITE, 2 * Q, 2 * Q}, {DSIFUNC_WRITE, Q + 5, Q + 1},  /* a request block larger than the command buffer */
        {DSIFUNC_WRITE, Q + Q, Q}, {DSIFUNC_WRITE, Q + Q + 1, Q} };
    unsigned i; for (i = 0; i < sizeof(t) / sizeof(t[0]); i++) putchar('0' + dsi_frame_len_ok(t[i].c, t[i].len, t[i].doff, Q));
    putchar('\n'); return 0; }
""")
    b = subprocess.run([gcc, "-Wall", "-Werror", "-o", os.path.join(d, "t"), c], capture_output=True, text=True)
    out = subprocess.run([os.path.join(d, "t")], capture_output=True, text=True).stdout.strip() if b.returncode == 0 else b.stderr[-300:]
    shutil.rmtree(d, ignore_errors=True)
    check("dsi_frame_len_ok (host run): a command frame up to the quantum; a write whose DATA is up to the quantum with its request "
          "block on top (a full-size Time Machine write passes); longer, an offset past the frame or past the command buffer refused",
          out == "11000" + "1100" + "0" + "1" + "10" + "00" + "10", out)
elif not gcc:
    print("note: no gcc - the DSI rule run is skipped")

# ------------------------------------------------------------------ FFmpeg
fp = rd(SRC, "ffmpeg", "libavcodec", "flac_parser.c")
sh_ = re.search(r"\nstatic int score_header\(FLACParseContext \*fpc, FLACHeaderMarker \*header\)\n\{.*?\n\}\n", fp, re.S)
ss_ = re.search(r"\nstatic void score_sequences\(FLACParseContext \*fpc\)\n\{.*?\n\}\n", fp, re.S)
check("CVE-2026-125221: score_header() / score_sequences() found", sh_ is not None and ss_ is not None)
check("CVE-2026-125221: headers are scored from the last one backwards over a prev link, kept up wherever the list changes",
      ss_ is not None and "for (curr = last; curr; curr = curr->prev) {" in ss_.group(0)
      and "struct FLACHeaderMarker *prev;" in fp and "(*end_handle)->prev   = prev;" in fp and "prev = *end_handle;" in fp
      and "best_child->prev   = NULL;\n        fpc->headers       = best_child;" in fp
      and "fpc->headers = fpc->best_header->next;\n        if (fpc->headers)\n            fpc->headers->prev = NULL;" in fp
      and len(re.findall(r"fpc->headers\s*=[^=]", fp)) == 3 and fp.count("fpc->headers = NULL;") == 1)   # the two above + close
if sh_ and ss_ and gcc:
    defs = "\n".join("#define %s %s" % m for m in re.findall(r"(?m)^#define (FLAC_(?:MAX_SEQUENTIAL_HEADERS|HEADER_BASE_SCORE|HEADER_NOT_PENALIZED_YET|HEADER_NOT_SCORED_YET))\s+(\S+)", fp))
    d = tempfile.mkdtemp(prefix="cvflac")
    c = os.path.join(d, "t.c")
    open(c, "w").write("#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#define AV_LOG_DEBUG 48\n" + defs + r"""
typedef struct { int v; } FLACFrameInfo;
typedef struct FLACHeaderMarker { int offset; int link_penalty[FLAC_MAX_SEQUENTIAL_HEADERS]; int max_score; FLACFrameInfo fi;
    struct FLACHeaderMarker *next, *prev, *best_child; } FLACHeaderMarker;
typedef struct { FLACHeaderMarker *headers, *best_header; int last_fi_valid; FLACFrameInfo last_fi; } FLACParseContext;
static int PEN = 7;
static int check_header_fi_mismatch(FLACParseContext *fpc, FLACFrameInfo *a, FLACFrameInfo *b, int lvl){ (void)fpc; (void)lvl; return a->v == b->v ? 0 : PEN; }
static int check_header_mismatch(FLACParseContext *fpc, FLACHeaderMarker *h, FLACHeaderMarker *c, int lvl){ (void)fpc; (void)lvl;
    return ((h->fi.v * 31 + c->fi.v * 17) % 5) * PEN; }
""" + sh_.group(0) + ss_.group(0) + r"""
/* the scoring as 4.4.2 shipped it: recursive, forward, strictly greater than a best score that starts at 0 */
static int ref_header(FLACParseContext *fpc, FLACHeaderMarker *header){
    FLACHeaderMarker *child; int dist, child_score, base_score = FLAC_HEADER_BASE_SCORE;
    if (header->max_score != FLAC_HEADER_NOT_SCORED_YET) return header->max_score;
    if (fpc->last_fi_valid) base_score -= check_header_fi_mismatch(fpc, &fpc->last_fi, &header->fi, AV_LOG_DEBUG);
    header->max_score = base_score;
    child = header->next;
    for (dist = 0; dist < FLAC_MAX_SEQUENTIAL_HEADERS && child; dist++) {
        if (header->link_penalty[dist] == FLAC_HEADER_NOT_PENALIZED_YET)
            header->link_penalty[dist] = check_header_mismatch(fpc, header, child, AV_LOG_DEBUG);
        child_score = ref_header(fpc, child) - header->link_penalty[dist];
        if (FLAC_HEADER_BASE_SCORE + child_score > header->max_score) { header->best_child = child; header->max_score = base_score + child_score; }
        child = child->next; }
    return header->max_score; }
static void ref_sequences(FLACParseContext *fpc){
    FLACHeaderMarker *curr; int best_score = 0;
    for (curr = fpc->headers; curr; curr = curr->next) curr->max_score = FLAC_HEADER_NOT_SCORED_YET;
    for (curr = fpc->headers; curr; curr = curr->next) if (ref_header(fpc, curr) > best_score) { fpc->best_header = curr; best_score = curr->max_score; } }
static FLACHeaderMarker *mk(int n, unsigned *seed, int spread){
    FLACHeaderMarker *a = calloc(n, sizeof(*a)); int i, j;
    for (i = 0; i < n; i++) { *seed = *seed * 1103515245u + 12345u; a[i].fi.v = (*seed >> 16) % spread;
        a[i].next = i + 1 < n ? &a[i + 1] : NULL; a[i].prev = i ? &a[i - 1] : NULL;
        for (j = 0; j < FLAC_MAX_SEQUENTIAL_HEADERS; j++) a[i].link_penalty[j] = FLAC_HEADER_NOT_PENALIZED_YET; }
    return a; }
int main(int argc, char **argv){
    unsigned seed = 20261201u, s2; int trial, n, i, bad = 0, picked = 0, none = 0;
    if (argc > 1) {                                  /* deep / deepref: one long list */
        FLACParseContext f; memset(&f, 0, sizeof(f)); n = 300000; f.headers = mk(n, &seed, 3);
        if (!strcmp(argv[1], "deepref")) ref_sequences(&f); else score_sequences(&f);
        printf("deep %d\n", f.best_header ? (int)(f.best_header - f.headers) : -1); return 0; }
    for (trial = 0; trial < 4000; trial++) {
        FLACParseContext a, b; FLACHeaderMarker *x, *y;
        memset(&a, 0, sizeof(a)); memset(&b, 0, sizeof(b));
        n = 1 + trial % 37; PEN = (trial % 3 == 0) ? 60 : (trial % 3 == 1) ? 7 : 0;   /* 60: scores at or under 0; 0: all ties */
        s2 = seed; x = mk(n, &seed, 1 + trial % 4); y = mk(n, &s2, 1 + trial % 4);
        a.headers = x; b.headers = y; a.last_fi_valid = b.last_fi_valid = trial & 1; a.last_fi.v = b.last_fi.v = 1;
        score_sequences(&a); ref_sequences(&b);
        if ((a.best_header ? a.best_header - x : -1) != (b.best_header ? b.best_header - y : -1)) bad++;
        for (i = 0; i < n; i++) if (x[i].max_score != y[i].max_score || (x[i].best_child ? x[i].best_child - x : -1) != (y[i].best_child ? y[i].best_child - y : -1)) { bad++; break; }
        if (a.best_header) picked++; else none++;
        free(x); free(y); }
    printf("bad %d picked %d none %d\n", bad, picked, none); return 0; }
""")
    b = subprocess.run([gcc, "-O0", "-Wall", "-o", os.path.join(d, "t"), c], capture_output=True, text=True)
    if b.returncode != 0:
        check("FLAC scoring harness builds", False, b.stderr[-300:])
    else:
        import resource
        small = lambda: resource.setrlimit(resource.RLIMIT_STACK, (262144, 262144))
        o = subprocess.run([os.path.join(d, "t")], capture_output=True, text=True).stdout.strip()
        m = re.match(r"bad (\d+) picked (\d+) none (\d+)$", o)
        check("FLAC scoring (host run, 4,000 random header lists): the backward loop picks the same best header, scores and children as "
              "the recursive 4.4.2 code, with ties and with no header above 0",
              m is not None and m.group(1) == "0" and int(m.group(2)) > 500 and int(m.group(3)) > 20, o)
        dn = subprocess.run([os.path.join(d, "t"), "deep"], capture_output=True, text=True, preexec_fn=small)
        dr = subprocess.run([os.path.join(d, "t"), "deepref"], capture_output=True, text=True, preexec_fn=small)
        check("FLAC scoring: 300,000 buffered headers on a 256 KB stack finish (the recursive scoring dies there)",
              dn.returncode == 0 and dn.stdout.startswith("deep ") and dr.returncode != 0, (dn.returncode, dr.returncode))
    shutil.rmtree(d, ignore_errors=True)
elif not gcc:
    print("note: no gcc - the FLAC scoring run is skipped")

# ------------------------------------------------------------------ lldpd
md = rd(SRC, "lldpd-0.9.8", "src", "lib", "atoms", "med.c")
check("CVE-2026-132049: every coordinate getter (2 integer, 5 string) reads only a 16-byte location",
      len(re.findall(r"if \(m->location->format != LLDP_MED_LOCFORMAT_COORD \|\|\n\t\t    m->location->data_len != 16\)\n\t\t\treturn SET_ERROR", md)) == 2
      and len(re.findall(r"if \(m->location->format != LLDP_MED_LOCFORMAT_COORD \|\|\n\t\t    m->location->data_len != 16\)\n\t\t\tbreak;", md)) == 5
      and "!= LLDP_MED_LOCFORMAT_COORD) break;" not in md and "!= LLDP_MED_LOCFORMAT_COORD)\n\t\t\treturn SET_ERROR" not in md)
it = func(md, "_lldpctl_atom_iter_med_caelements_list(lldpctl_atom_t *atom)")
check("CVE-2026-132049: the civic-address walk starts only when the stored location holds the length its first byte claims",
      "plist->parent->location->data_len < 4 ||" in it and "*(uint8_t*)plist->parent->location->data < 3 ||" in it
      and re.search(r"\*\(uint8_t\*\)plist->parent->location->data >\s*plist->parent->location->data_len - 1 \|\|", it) is not None
      and it.find("return NULL;") < it.find("iter->data = ") and "struct ca_iter *iter = _lldpctl_alloc_in_atom" not in it)
check("CVE-2026-132049: the country getter needs the 4 bytes it copies from",
      "if (m->location->format != LLDP_MED_LOCFORMAT_CIVIC) break;\n\t\tif (m->location->data_len < 4) return NULL;" in md)

if fails:
    print("\n%d FAILED:" % len(fails))
    for f in fails: print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
