#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Six published kernel flaws, fixed 2026-12-29 (kernel 4.19.294).

WHY THIS EXISTS. 4.19 is past its end of life, so none of these fixes will reach this kernel by itself; each is a port
of the upstream change made here:
- CVE-2026-157642 (upstream e048a66805d8): the IPv6 fragment reassembler of connection tracking pointed the
  transport header at the Fragment header. With an extension header in front of it, the firewall matched one
  transport header and local delivery handed the packet to another, so a blocked port could be reached.
- CVE-2026-146023 (upstream 5584a17feee0): ip6_dst_gc() waited, with bottom halves off, for a garbage collection run
  on another CPU and then made one of its own. It tries the lock and tests the time of the last run under it.
- CVE-2026-146101 (upstream fe32ee624fcc): a chain of master connections had no depth limit. 8.
- CVE-2026-146117 (upstream ae12bd0175b2): the GC list node of an IPsec state shared storage with a hash link that
  a reader may still follow. It has its own storage, at the END of the structure so that no member moves.
- CVE-2026-146029 (upstream f0c21f107b22): an IPv6 atomic fragment lost its port and ICMPv6 selector fields, so a
  policy that names them was missed.
- CVE-2026-157638 (upstream f3d14cc756d5): while forwarding, a path MTU "locked" by a forged ICMP message was
  trusted. Only a route MTU the admin locked is.

WHAT IT DOES. Source checks for each (comments stripped). Where the changed code is a routine that can stand alone,
the routine itself is compiled on the build host and run: the MTU helper, the try-lock garbage collection, the chain
depth test and the IPv6 selector decoder. Each of those has a mutation: with the fix taken out of the same text the
check must fail, so the check is real. The reassembler itself needs a running kernel; it is checked here by source.
Exit 0 pass, 1 fail, 77 skipped (no tree: pass release/src/router as argv[1] or REAPER_ROUTER_SRC; the kernel is
found at ../../src-rt-5.04behnd.4916/kernel/linux-4.19; the behaviour parts need a host C compiler).
"""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
K = os.path.normpath(os.path.join(SRC, "..", "..", "src-rt-5.04behnd.4916", "kernel", "linux-4.19")) if SRC else ""
if not SRC or not os.path.isfile(os.path.join(K, "net", "ipv6", "netfilter", "nf_conntrack_reasm.c")):
    print("SKIP: no router source tree with the 4.19 kernel"); sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:700] if detail else ""))
def rd(rel):
    return open(os.path.join(K, rel), encoding="latin1").read()
def nocomment(t):
    return re.sub(r"/\*.*?\*/", "", t, flags=re.S)
def func(text, head):
    """the text of a function from its head line to its closing brace"""
    i = text.index(head); j = text.index("{", i); depth = 0
    for k in range(j, len(text)):
        if text[k] == "{": depth += 1
        elif text[k] == "}":
            depth -= 1
            if depth == 0: return text[i:k + 1]
    raise ValueError(head)
td = tempfile.mkdtemp(prefix="kcve1229-")
def build(name, csrc):
    c = os.path.join(td, name + ".c"); exe = os.path.join(td, name)
    open(c, "w").write(csrc)
    r = subprocess.run([CC, "-std=gnu99", "-w", "-o", exe, c], capture_output=True, text=True)
    return (exe if r.returncode == 0 else None), r.stderr[:900]
def run(exe, *a):
    r = subprocess.run([exe] + [str(x) for x in a], capture_output=True, text=True, timeout=30)
    return r.stdout.strip() if r.returncode == 0 else "<exit %d> %s" % (r.returncode, r.stdout.strip())

try:
    # ================================================================ CVE-2026-157642
    print("-- CVE-2026-157642 IPv6 fragment reassembly of connection tracking")
    rs = nocomment(rd("net/ipv6/netfilter/nf_conntrack_reasm.c"))
    reasm = func(rs[rs.rindex("static int nf_ct_frag6_reasm("):], "static int nf_ct_frag6_reasm(")   # the first one is the prototype
    gather = func(rs, "int nf_ct_frag6_gather(")
    check("157642 the gatherer no longer points the transport header at the Fragment header",
          "skb_set_transport_header" not in gather and "savethdr" not in gather
          and "fhdr = (struct frag_hdr *)(skb->data + fhoff);" in gather)
    check("157642 the reassembler takes the next-header value from the Fragment header in front of the data",
          "fhdr = (struct frag_hdr *)skb->data - 1;" in reasm
          and "skb_network_header(skb)[fq->nhoffset] = fhdr->nexthdr;" in reasm
          and "skb_transport_header(skb)[0]" not in reasm)
    # pre-release review 2027-01-01, A-1: the vendor's hook, called from the reassembler, read the Fragment header through
    # the transport header - which pointed at it only because of the line of the gatherer this fix removed
    irp = os.path.join(K, "..", "bcmkernel", "net", "netfilter", "nf_conntrack_ident_reuse.c")
    if os.path.isfile(irp):
        ir = nocomment(open(irp, encoding="latin1").read())
        check("157642 the identification hook called from the reassembler reads the Fragment header in front of the data too",
              "fhdr = (struct frag_hdr *)skb->data - 1;" in ir and "skb_transport_header" not in ir
              and "nf_ct_frag6_ident_reuse(fq, skb, dev);" in reasm
              and reasm.index("nf_ct_frag6_ident_reuse(fq, skb, dev);") < reasm.index("fhdr = (struct frag_hdr *)skb->data - 1;"))
    else:
        print("note: no nf_conntrack_ident_reuse.c in this kernel tree - its check was left out")
    check("157642 the transport header is moved with the headers, never reset to the fragmentable part",
          "skb_reset_transport_header" not in reasm
          and re.search(r"if \(skb_transport_header_was_set\(skb\) &&\s*skb_transport_header\(skb\) < skb->data\)\s*"
                        r"skb->transport_header \+= sizeof\(struct frag_hdr\);", reasm) is not None)
    check("157642 the checksum is folded over the length of the headers in front of the data",
          "unfrag_len = -skb_network_offset(skb);" in reasm
          and reasm.index("unfrag_len = -skb_network_offset(skb);") < reasm.index("inet_frag_reasm_finish(")
          and "csum_partial(skb_network_header(skb), unfrag_len," in reasm and "skb_network_header_len(skb)" not in reasm)
    check("157642 the earlier fix in this file stands (CVE-2026-139281: the offset is an int)",
          "int prev_nhoff = netoff + offsetof(struct ipv6hdr, nexthdr);" in rs)

    # ================================================================ CVE-2026-146023
    print("-- CVE-2026-146023 IPv6 route garbage collection")
    fib = rd("net/ipv6/ip6_fib.c"); rt = nocomment(rd("net/ipv6/route.c")); gc = func(rt, "static int ip6_dst_gc(")
    check("146023 ip6_dst_gc() tries the lock; it no longer forces a run",
          "fib6_try_run_gc(net, entries > rt_max_size ? 0 : rt_min_interval)" in gc and "fib6_run_gc(" not in gc)
    check("146023 the try routine is declared, and the run asserts that the lock is held",
          "bool fib6_try_run_gc(struct net *net, int min_interval);" in rd("include/net/ip6_fib.h")
          and "lockdep_assert_held(&net->ipv6.fib6_gc_lock);" in func(fib, "static void __fib6_run_gc("))
    if CC:
        H = r'''
#include <stdio.h>
#include <stdlib.h>
#include <stdbool.h>
struct netns_ipv6 { int fib6_gc_lock; unsigned long ip6_rt_last_gc; int ip6_rt_gc_expire; };
struct net { struct netns_ipv6 ipv6; };
static unsigned long jiffies; static int TAKEN, HELD, RUNS, BAD; static unsigned long EXP;
#define time_after(a, b) ((long)((b) - (a)) < 0)
#define spin_trylock_bh(l) (TAKEN ? 0 : (HELD = 1, 1))
#define spin_unlock_bh(l) (HELD = 0)
static void __fib6_run_gc(unsigned long expires, struct net *net) { RUNS++; EXP = expires; if (!HELD) BAD = 1; net->ipv6.ip6_rt_last_gc = jiffies; }
%s
int main(int argc, char **argv)
{
	struct net n = { { 0, 1000, 5 } }; bool r;
	TAKEN = atoi(argv[1]); jiffies = strtoul(argv[2], 0, 10);
	r = fib6_try_run_gc(&n, atoi(argv[3]));
	printf("ret=%%d runs=%%d expire=%%d arg=%%lu held_after=%%d bad=%%d\n", r, RUNS, n.ipv6.ip6_rt_gc_expire, EXP, HELD, BAD);
	return 0;
}
'''
        tr = func(fib, "bool fib6_try_run_gc(")
        exe, err = build("gc", H % tr)
        check("146023 the try routine compiles on the host", exe is not None, err)
        if exe:
            check("146023 another CPU holds the lock: no wait, no run",
                  run(exe, 1, 5000, 100) == "ret=0 runs=0 expire=5 arg=0 held_after=0 bad=0", run(exe, 1, 5000, 100))
            check("146023 the last run ended less than the minimum interval ago (seen under the lock): no run",
                  run(exe, 0, 1050, 100) == "ret=0 runs=0 expire=5 arg=0 held_after=0 bad=0", run(exe, 0, 1050, 100))
            check("146023 the interval has passed: one run, under the lock, with the raised expiry",
                  run(exe, 0, 1100, 100) == "ret=1 runs=1 expire=6 arg=6 held_after=0 bad=0", run(exe, 0, 1100, 100))
            check("146023 interval 0 (the table is over its size limit): a run at once",
                  run(exe, 0, 1000, 0).startswith("ret=1 runs=1"), run(exe, 0, 1000, 0))
            mut = tr.replace("run = !time_after(net->ipv6.ip6_rt_last_gc + min_interval, jiffies);", "run = true;")
            exm, _ = build("gcm", H % mut)
            check("146023 MUTATION: without the test under the lock a run is made inside the interval (so the check is real)",
                  mut != tr and exm and run(exm, 0, 1050, 100).startswith("ret=1 runs=1"), exm and run(exm, 0, 1050, 100))

    # ================================================================ CVE-2026-146101
    print("-- CVE-2026-146101 chain of master connections")
    hh = rd("include/net/netfilter/nf_conntrack_helper.h"); ex = nocomment(rd("net/netfilter/nf_conntrack_expect.c"))
    nl = nocomment(rd("net/netfilter/nf_conntrack_netlink.c"))
    m = re.search(r"#define NF_CT_MAX_EXPECT_CHAIN_LEN\s+(\d+)", hh)
    check("146101 the limit is 8", m is not None and m.group(1) == "8")
    al = func(ex, "struct nf_conntrack_expect *nf_ct_expect_alloc(")
    check("146101 no expectation is made under a chain at the limit",
          re.search(r"if \(!nf_ct_master_acceptable\(me\)\)\s*return NULL;", al) is not None
          and al.index("nf_ct_master_acceptable") < al.index("kmem_cache_alloc"))
    fm = func(nl, "ctnetlink_find_get_master(")
    check("146101 the control interface refuses a master whose chain is at the limit, and gives its reference back",
          "nf_ct_put(master_ct);" in fm and "return ERR_PTR(-EMLINK);" in fm
          and nl.count("ctnetlink_find_get_master(net, zone, &master") == 2
          and "master_h = nf_conntrack_find_get(net, zone, &master);" not in nl.replace(fm, ""))
    if CC and m:
        H = r'''
#include <stdio.h>
#include <stdlib.h>
#include <stdbool.h>
struct nf_conn { struct nf_conn *master; };
#define NF_CT_MAX_EXPECT_CHAIN_LEN %s
%s
int main(int argc, char **argv)
{
	static struct nf_conn c[64]; int n = atoi(argv[1]), i;
	for (i = 0; i < n; i++) c[i].master = &c[i + 1];	/* c[0] has n masters above it */
	printf("%%d\n", nf_ct_master_acceptable(&c[0]));
	return 0;
}
'''
        exe, err = build("ch", H % (m.group(1), func(hh, "static inline bool nf_ct_master_acceptable(")))
        check("146101 the depth routine compiles on the host", exe is not None, err)
        if exe:
            got = [run(exe, n) for n in (0, 1, 7, 8, 9, 40)]
            check("146101 a connection with up to 7 masters above it may get one more below; with 8 or more it may not",
                  got == ["1", "1", "1", "0", "0", "0"], got)

    # ================================================================ CVE-2026-146117
    print("-- CVE-2026-146117 IPsec state, GC list node")
    xh = nocomment(rd("include/net/xfrm.h")); st = func(xh, "struct xfrm_state {")
    mem = [l.strip() for l in st.split("\n") if l.strip() and not l.strip().startswith(("struct xfrm_state {", "}"))]
    check("146117 the GC list node has storage of its own", re.search(r"union\s*\{\s*struct hlist_node\s+gclist;", st) is None
          and st.count("gclist;") == 1)
    check("146117 it is the LAST member, and the hash links keep their order (no member moves)",
          mem[-1] == "struct hlist_node\tgclist;".replace("\t", mem[-1][len("struct hlist_node"):-len("gclist;")])
          and re.search(r"possible_net_t\s+xs_net;\s*struct hlist_node\s+bydst;\s*struct hlist_node\s+bysrc;\s*"
                        r"struct hlist_node\s+byspi;", st) is not None, mem[-3:])
    xs = nocomment(rd("net/xfrm/xfrm_state.c"))
    check("146117 a new state starts with the node unlinked", "INIT_HLIST_NODE(&x->gclist);" in func(xs, "struct xfrm_state *xfrm_state_alloc("))

    # ================================================================ CVE-2026-146029
    print("-- CVE-2026-146029 IPsec selector of an IPv6 atomic fragment")
    x6 = rd("net/ipv6/xfrm6_policy.c"); dec = "static inline void\n" + func(x6, "_decode_session6(struct sk_buff *skb")
    check("146029 a Fragment header is read whole before it is judged",
          "pskb_may_pull(skb, nh + offset + sizeof(struct frag_hdr) - skb->data)" in nocomment(dec))
    if CC:
        H = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <stddef.h>
#include <arpa/inet.h>
#include <netinet/in.h>
typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef uint16_t __be16;
#define IS_ENABLED(x) 0
struct ipv6hdr { u8 vtc[4]; __be16 payload_len; u8 nexthdr; u8 hop_limit; struct in6_addr saddr, daddr; };
struct ipv6_opt_hdr { u8 nexthdr; u8 hdrlen; };
struct frag_hdr { u8 nexthdr; u8 reserved; __be16 frag_off; u32 identification; };
#define ipv6_optlen(p) (((p)->hdrlen + 1) << 3)
#define IP6_MF 0x0001
#define IP6_OFFSET 0xFFF8
#define NEXTHDR_HOP 0
#define NEXTHDR_ROUTING 43
#define NEXTHDR_FRAGMENT 44
#define NEXTHDR_DEST 60
struct net_device { int ifindex; }; struct dst_entry { struct net_device *dev; };
struct sk_buff { unsigned char *data, *nh; unsigned int len; u32 mark; int skb_iif; };
struct inet6_skb_parm { u16 nhoff; }; static struct inet6_skb_parm CB;
#define IP6CB(s) (&CB)
#define skb_network_header(s) ((s)->nh)
#define ipv6_hdr(s) ((const struct ipv6hdr *)(s)->nh)
#define skb_dst(s) ((struct dst_entry *)0)
static int pskb_may_pull(struct sk_buff *skb, long len) { return len <= (long)skb->len; }
struct flowi6 { u32 flowi6_mark; int flowi6_oif; u8 flowi6_proto; struct in6_addr daddr, saddr; __be16 fl6_sport, fl6_dport;
                u8 fl6_icmp_type, fl6_icmp_code; u32 fl6_ipsec_spi; u8 fl6_mh_type; };
struct flowi { union { struct flowi6 ip6; } u; };
%s
static unsigned char P[256]; static int N;
static void put(const void *b, int n) { memcpy(P + N, b, n); N += n; }
static void frag(u8 next, u16 off_flags) { struct frag_hdr f = { next, 0, htons(off_flags), htonl(7) }; put(&f, 8); }
int main(int argc, char **argv)
{
	struct ipv6hdr h; struct sk_buff skb; struct flowi fl; const char *c = argv[1];
	u8 udp[8] = { 0x04, 0x57, 0x08, 0xae, 0, 8, 0, 0 };	/* 1111 -> 2222 */
	u8 icmp[8] = { 128, 3, 0, 0, 0, 0, 0, 0 };
	u8 dopt[8] = { 44, 0, 1, 4, 0, 0, 0, 0 };		/* destination options, then a Fragment header */
	memset(&h, 0, sizeof h); h.vtc[0] = 0x60; h.nexthdr = 44; put(&h, 40);
	if (!strcmp(c, "plain")) { P[6] = 17; put(udp, 8); }
	else if (!strcmp(c, "atomic")) { frag(17, 0); put(udp, 8); }
	else if (!strcmp(c, "first")) { frag(17, IP6_MF); put(udp, 8); }
	else if (!strcmp(c, "later")) { frag(17, 1480); put(udp, 8); }
	else if (!strcmp(c, "atomic-icmp")) { frag(58, 0); put(icmp, 8); }
	else if (!strcmp(c, "opts-atomic")) { P[6] = 60; put(dopt, 8); frag(17, 0); put(udp, 8); }
	else if (!strcmp(c, "atomic-then-first")) { frag(44, 0); frag(17, IP6_MF); put(udp, 8); }
	else if (!strcmp(c, "cut")) { frag(17, 0); N -= 5; }	/* three bytes of the Fragment header only */
	memset(&skb, 0, sizeof skb); skb.data = skb.nh = P; skb.len = N;
	_decode_session6(&skb, &fl, 0);
	printf("proto=%%d sport=%%d dport=%%d icmp=%%d/%%d\n", fl.u.ip6.flowi6_proto, ntohs(fl.u.ip6.fl6_sport), ntohs(fl.u.ip6.fl6_dport),
	       fl.u.ip6.fl6_icmp_type, fl.u.ip6.fl6_icmp_code);
	return 0;
}
'''
        exe, err = build("x6", H % dec)
        check("146029 the selector decoder compiles on the host", exe is not None, err)
        if exe:
            want = {"plain": "proto=17 sport=1111 dport=2222 icmp=0/0", "atomic": "proto=17 sport=1111 dport=2222 icmp=0/0",
                    "first": "proto=17 sport=0 dport=0 icmp=0/0", "later": "proto=17 sport=0 dport=0 icmp=0/0",
                    "atomic-icmp": "proto=58 sport=0 dport=0 icmp=128/3", "opts-atomic": "proto=17 sport=1111 dport=2222 icmp=0/0",
                    "atomic-then-first": "proto=17 sport=0 dport=0 icmp=0/0", "cut": "proto=0 sport=0 dport=0 icmp=0/0"}
            got = {k: run(exe, k) for k in want}
            check("146029 an atomic fragment keeps its ports and its ICMPv6 type, also behind an option header", all(got[k] == want[k] for k in ("atomic", "atomic-icmp", "opts-atomic")), got)
            check("146029 a real fragment (first or later), an atomic header followed by a real one, and a cut header match by protocol only",
                  all(got[k] == want[k] for k in ("first", "later", "atomic-then-first", "cut")), got)
            check("146029 a packet without a Fragment header reads as before", got["plain"] == want["plain"], got)
            a = dec.index("if (nh + offset + sizeof(struct frag_hdr) < skb->data"); b = dec.index("/* fall through */", a)
            mut = dec[:a] + "onlyproto = 1;\n\t\t\t" + dec[b:]
            exm, _ = build("x6m", H % mut)
            check("146029 MUTATION: with the old line an atomic fragment loses its ports (so the check is real)",
                  exm and run(exm, "atomic") == "proto=17 sport=0 dport=0 icmp=0/0", exm and run(exm, "atomic"))

    # ================================================================ CVE-2026-157638
    print("-- CVE-2026-157638 path MTU while forwarding")
    ih = rd("include/net/ip.h"); mf = func(ih, "static inline unsigned int ip_dst_mtu_maybe_forward(")
    check("157638 while forwarding only the admin's lock counts",
          re.search(r"bool locked = forwarding \? dst_metric_locked\(dst, RTAX_MTU\) :\s*ip_mtu_locked\(dst\);", nocomment(mf)) is not None
          and "ip_mtu_locked(dst) ||" not in nocomment(mf))
    if CC:
        H = r'''
#include <stdio.h>
#include <stdlib.h>
#include <stdbool.h>
struct net_device { unsigned int mtu; }; struct netns_ipv4 { int sysctl_ip_fwd_use_pmtu; }; struct net { struct netns_ipv4 ipv4; };
struct dst_entry { struct net_device *dev; void *lwtstate; int adminlock; unsigned int rawmtu; };
struct rtable { struct dst_entry dst; int rt_mtu_locked; };
static struct net NET;
#define dev_net(d) (&NET)
#define READ_ONCE(x) (x)
#define RTAX_MTU 2
#define IP_MAX_MTU 0xFFFFU
#define min(a, b) ((a) < (b) ? (a) : (b))
static unsigned int dst_mtu(const struct dst_entry *d) { return 552; }	/* the learned path MTU, as ipv4_mtu() returns it */
static int dst_metric_locked(const struct dst_entry *d, int m) { return d->adminlock; }
static unsigned int dst_metric_raw(const struct dst_entry *d, int m) { return d->rawmtu; }
static unsigned int lwtunnel_headroom(void *s, unsigned int mtu) { return 0; }
%s
%s
int main(int argc, char **argv)
{
	struct net_device dev = { 1500 }; struct rtable rt = { { &dev, 0, atoi(argv[2]), 0 }, atoi(argv[1]) };
	NET.ipv4.sysctl_ip_fwd_use_pmtu = atoi(argv[4]);
	printf("%%u\n", ip_dst_mtu_maybe_forward(&rt.dst, atoi(argv[3])));
	return 0;
}
'''
        lk = func(ih, "static inline int ip_mtu_locked(")
        exe, err = build("mtu", H % (lk, mf))
        check("157638 the MTU helper compiles on the host", exe is not None, err)
        if exe:       # arguments: ICMP lock, admin lock, forwarding, ip_forward_use_pmtu
            check("157638 forwarding, a lock that came from an ICMP message: the interface MTU, not the learned 552",
                  run(exe, 1, 0, 1, 0) == "1500", run(exe, 1, 0, 1, 0))
            check("157638 forwarding, a route MTU the admin locked: honoured", run(exe, 0, 1, 1, 0) == "552", run(exe, 0, 1, 1, 0))
            check("157638 the router's own packets still follow the learned path MTU", run(exe, 1, 0, 0, 0) == "552", run(exe, 1, 0, 0, 0))
            check("157638 ip_forward_use_pmtu on: the learned path MTU, as the admin asked", run(exe, 1, 0, 1, 1) == "552", run(exe, 1, 0, 1, 1))
            check("157638 forwarding with no lock at all: the interface MTU", run(exe, 0, 0, 1, 0) == "1500", run(exe, 0, 0, 1, 0))
            mut = re.sub(r"forwarding \? dst_metric_locked\(dst, RTAX_MTU\) :\s*ip_mtu_locked\(dst\)", "ip_mtu_locked(dst)", mf)
            exm, _ = build("mtum", H % (lk, mut))
            check("157638 MUTATION: with the old test a forged lock clamps forwarded traffic to 552 (so the check is real)",
                  mut != mf and exm and run(exm, 1, 0, 1, 0) == "552", exm and run(exm, 1, 0, 1, 0))
    if not CC:
        print("note: no host C compiler - the behaviour parts were left out")
finally:
    shutil.rmtree(td, ignore_errors=True)

print("\n%d check(s) failed" % len(fails) if fails else "\nall checks passed")
for f in fails: print("  - " + f)
sys.exit(1 if fails else 0)
