#!/usr/bin/env python3
"""Published flaw in a package, fixed 2026-12-19 (OpenVPN).

WHY THIS EXISTS. CVE-2026-142094, OpenVPN 2.4.0 .. 2.7.9 (we ship 2.7.9): a UDP datagram from an unspecified source
address (0.0.0.0, sent to 255.255.255.255, or ::) stopped the receiving process before any authentication. On a
server the stateless HMAC reset reply went to that address and hit ASSERT(link_socket_actual_defined(...)) in
process_outgoing_link(); tls-auth / tls-crypt do not prevent it, since a replayed client reset is answered. Anyone on
the same link can send one (the WAN segment or the LAN), and an authenticated client of a TAP server through its
tunnel. Upstream 3033d1b80820 (2.7.10, cherry-picked from d8da832e5bd8) drops such a datagram right after it is read,
before any other processing; taken here unchanged.

WHAT IT DOES. Pins the check in read_incoming_link() of the source the build compiles, after the socks
post-processing and before the function returns; checks that the two helpers it uses still mean what the check
needs (proto_is_udp, link_socket_actual_defined -> addr_defined false for 0.0.0.0 and ::); and runs addr_defined()
as written in the tree on the three source addresses that matter.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
OV = os.path.join(SRC, "openvpn", "src", "openvpn") if SRC else ""
if not SRC or not os.path.isfile(os.path.join(OV, "forward.c")):
    skip("no router tree with openvpn/src/openvpn/forward.c (argv[1] or REAPER_ROUTER_SRC)")
CC = shutil.which("gcc") or shutil.which("cc")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:600] if detail else ""))

def rd(*p):
    f = os.path.join(*p)
    return open(f, encoding="latin1").read() if os.path.isfile(f) else ""
def norm(s):
    return re.sub(r"\s+", " ", s)
def cut(text, start, end="\n}\n"):
    a = text.find(start)
    b = text.find(end, a + len(start)) if a >= 0 else -1
    return text[a:b + len(end)] if 0 <= a < b else ""

fw = rd(OV, "forward.c")
fn = cut(fw, "\nread_incoming_link(struct context *c, struct link_socket *sock)\n")
check("forward.c: read_incoming_link() found", bool(fn))
guard = ("if (c->c2.buf.len > 0 && proto_is_udp(sock->info.proto) && !link_socket_actual_defined(&c->c2.from)) "
         "{ msg(D_LINK_ERRORS, \"UDP: dropping packet from unspecified source address\"); c->c2.buf.len = 0; }")
check("read_incoming_link: a datagram from an unspecified source is dropped (upstream 3033d1b80820)",
      guard in norm(fn), fn[-900:])
a = fn.find("socks_postprocess_incoming_link(c, sock);")
b = fn.find("dropping packet from unspecified source address")
check("the drop comes after the socks post-processing, at the end of the function", 0 <= a < b, (a, b))
check("forward.c: exactly one such drop", fw.count("dropping packet from unspecified source address") == 1)

su = rd(OV, "socket_util.h")
lad = cut(su, "\nlink_socket_actual_defined(const struct link_socket_actual *act)\n")
check("link_socket_actual_defined() is addr_defined() of the destination", "return act && addr_defined(&act->dest);" in lad, lad)
ad = cut(su, "\naddr_defined(const struct openvpn_sockaddr *addr)\n")
check("addr_defined(): IPv4 0.0.0.0 and IPv6 :: are not defined",
      "return addr->addr.in4.sin_addr.s_addr != 0;" in ad and "return !IN6_IS_ADDR_UNSPECIFIED(&addr->addr.in6.sin6_addr);" in ad, ad)
pu = cut(su, "\nproto_is_udp(int proto)\n")
check("proto_is_udp() exists in the tree", bool(pu))

# run the tree's addr_defined() on 0.0.0.0, :: and a real address
if CC and ad:
    body = ad[ad.find("addr_defined("):]
    prog = r'''#include <stdio.h>
#include <string.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <sys/socket.h>
struct openvpn_sockaddr { union { struct sockaddr sa; struct sockaddr_in in4; struct sockaddr_in6 in6; } addr; };
static int
''' + body + r'''
int main(void) {
    struct openvpn_sockaddr z4, z6, r4;
    memset(&z4, 0, sizeof z4); z4.addr.sa.sa_family = AF_INET;
    memset(&z6, 0, sizeof z6); z6.addr.sa.sa_family = AF_INET6;
    memset(&r4, 0, sizeof r4); r4.addr.sa.sa_family = AF_INET; inet_pton(AF_INET, "192.0.2.7", &r4.addr.in4.sin_addr);
    printf("%d %d %d\n", addr_defined(&z4) ? 1 : 0, addr_defined(&z6) ? 1 : 0, addr_defined(&r4) ? 1 : 0);
    return 0;
}
'''
    with tempfile.TemporaryDirectory() as td:
        c = os.path.join(td, "t.c"); x = os.path.join(td, "t")
        open(c, "w").write(prog)
        r = subprocess.run([CC, "-w", "-o", x, c], capture_output=True, text=True)
        if r.returncode:
            check("addr_defined() from the tree compiles on the host", False, r.stderr)
        else:
            out = subprocess.run([x], capture_output=True, text=True).stdout.split()
            check("addr_defined(): 0.0.0.0 -> 0, :: -> 0, 192.0.2.7 -> 1 (so the drop catches both families)",
                  out == ["0", "0", "1"], out)
else:
    print("note: no host compiler - the run of addr_defined() was skipped")

print()
if fails:
    print("FAILED:"); [print(" - " + f) for f in fails]; sys.exit(1)
print("all checks passed")
