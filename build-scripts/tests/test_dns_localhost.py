#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Names under "localhost" (and "invalid", "onion") never leave the router (REAPER-DNS-LOCALHOST, 2026-12-16).

WHY THIS EXISTS. Field report 2026-12-14: with DNSSEC on, `_grpc_config.localhost` TXT got SERVFAIL and the log said
"limit exceeded: per-query subqueries". The router sent such names to the internet (only the bare name is in /etc/hosts).
RFC 6761 6.3 says a resolver answers them itself; RFC 6761 6.4 and RFC 7686 say the same of "invalid" and "onion".

WHAT IT DOES. Reads the one text in rc/rc.h and that both configuration writers (the main DNS server, a network's own)
write it outside the dns_fwd_local switch. Then starts the STAGED DNS server (ARM, under qemu-arm-static) with that
text, DNSSEC on and an upstream that records every question it gets: A, AAAA, TXT and HTTPS for the three names and for
names under them are answered without the upstream seeing one, an ordinary name still reaches it, and a user's own
copy of the same lines (the reporter's workaround) does no harm. The same without the text is run as the control: the
upstream then sees the names.

Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router). Without a staged
DNS server or qemu-arm-static the run is left out with a note."""
import getpass, os, re, shutil, socket, struct, subprocess, sys, tempfile, threading, time

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "sdn.c")):
    print("SKIP: no router tree (argv[1] or REAPER_ROUTER_SRC)"); sys.exit(77)
FS = os.path.normpath(os.path.join(SRC, "..", "..", "src-rt-5.04behnd.4916", "targets", "96813GW", "fs"))
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)
        if detail != "": print("       " + str(detail)[:900])
def rd(*p): return open(os.path.join(SRC, *p), encoding="utf-8", errors="surrogateescape").read()

m = re.search(r'^#define REAPER_DNS_NEVER_OUT "(.*)"$', rd("rc", "rc.h"), re.M)
TEXT = m.group(1).replace("\\n", "\n") if m else ""
check("rc.h: the five lines, local= beside address=", TEXT.splitlines() == ["local=/localhost/", "address=/localhost/127.0.0.1",
      "address=/localhost/::1", "local=/invalid/", "local=/onion/"], TEXT)
sv, sd = rd("rc", "services.c"), rd("rc", "sdn.c")
for name, t, nxt in (("the main DNS server", sv, '\tif (nvram_get_int("dns_fwd_local") != 1) {\n\t\tfprintf(fp, "bogus-priv'),
                     ("a network's own DNS server", sd, '\t\tif (nvram_get_int("dns_fwd_local") != 1)\n\t\t{\n\t\t\tfprintf(fp, "bogus-priv')):
    i = t.find("fputs(REAPER_DNS_NEVER_OUT, fp);")
    check("%s writes them, once, ahead of and outside the dns_fwd_local switch" % name,
          i > 0 and t.count("REAPER_DNS_NEVER_OUT") == 1 and t[i:].split("\n", 1)[1].startswith(nxt), t[i:i + 200])
check("the user's own dnsmasq.conf.add still comes after them", sv.find("REAPER_DNS_NEVER_OUT") < sv.find('append_custom_config("dnsmasq.conf",fp)'))

DM, Q = os.path.join(FS, "usr", "sbin", "dnsmasq"), shutil.which("qemu-arm-static")
def qname(n): return b"".join(bytes([len(x)]) + x.encode() for x in n.split(".") if x) + b"\0"
def rname(b, i):
    out = []
    while b[i]: out.append(b[i + 1:i + 1 + b[i]].decode("latin1")); i += 1 + b[i]
    return ".".join(out).lower(), i + 1
class Up(threading.Thread):
    """an upstream that answers every question NOERROR, unsigned and empty (an A question gets 192.0.2.1), and keeps it"""
    def __init__(self, port):
        super().__init__(daemon=True)
        self.s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); self.s.bind(("127.0.0.1", port)); self.s.settimeout(0.2)
        self.seen, self.on = [], True
    def run(self):
        while self.on:
            try: b, a = self.s.recvfrom(4096)
            except socket.timeout: continue
            except OSError: return
            n, i = rname(b, 12); t = struct.unpack(">H", b[i:i + 2])[0]
            self.seen.append((n, t))
            ans = b"\xc0\x0c" + struct.pack(">HHIH", 1, 1, 60, 4) + b"\xc0\x00\x02\x01" if t == 1 else b""
            self.s.sendto(b[:2] + b"\x81\x80" + struct.pack(">HHHH", 1, 1 if ans else 0, 0, 0) + b[12:i + 4] + ans, a)
def ask(port, n, t):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.settimeout(6)
    try:
        s.sendto(b"\x12\x34\x01\x00" + struct.pack(">HHHH", 1, 0, 0, 0) + qname(n) + struct.pack(">HH", t, 1), ("127.0.0.1", port))
        b = s.recv(4096)
    except socket.timeout: return ("timeout", b"")
    finally: s.close()
    rc, an = b[3] & 15, struct.unpack(">H", b[6:8])[0]
    i = rname(b, 12)[1] + 4; data = b""
    if an:
        i += 2 if b[i] & 0xc0 else rname(b, i)[1] - i
        ln = struct.unpack(">H", b[i + 8:i + 10])[0]; data = b[i + 10:i + 10 + ln]
    return ({0: "NOERROR", 2: "SERVFAIL", 3: "NXDOMAIN"}.get(rc, rc), data)
def go(port, text, dnssec=True):
    td = tempfile.mkdtemp(prefix="dnslh_"); up = Up(port + 1); up.start()
    try:
        conf = os.path.join(td, "d.conf"); hosts = os.path.join(td, "hosts"); open(hosts, "w").write("127.0.0.1 localhost.localdomain localhost\n")
        L = ["port=%d" % port, "listen-address=127.0.0.1", "bind-interfaces", "no-resolv", "no-poll", "no-hosts", "addn-hosts=" + hosts, "server=127.0.0.1#%d" % (port + 1),
             "user=" + getpass.getuser(), "pid-file=" + os.path.join(td, "pid"), "domain-needed", "bogus-priv", "stop-dns-rebind"]
        if dnssec:
            L += ["dnssec", "dnssec-no-timecheck", "trust-anchor=.,20326,8,2,E06D44B80B8F1D39A95C0B0D7C65D08458E880409BBC683457104237C7F8EC8D"]
        open(conf, "w").write("\n".join(L) + "\n" + text)
        log = open(os.path.join(td, "log"), "w+")
        t = subprocess.run([Q, "-L", FS, DM, "--test", "-C", conf], capture_output=True, text=True)
        p = subprocess.Popen([Q, "-L", FS, DM, "-k", "-C", conf, "--log-facility=-"], stdout=log, stderr=subprocess.STDOUT)
        time.sleep(2.5)
        res = {}
        if p.poll() is None:
            for n in ("localhost", "_grpc_config.localhost", "a.b.localhost", "x.invalid", "abc.onion", "www.example.com"):
                for ty in (1, 28, 16, 65):
                    if n != "www.example.com" or ty == 1: res[n, ty] = ask(port, n, ty)
            p.terminate()
            try: p.wait(timeout=5)
            except subprocess.TimeoutExpired: p.kill(); p.wait()
        log.seek(0)
        return t.returncode, res, list(up.seen), log.read()
    finally:
        up.on = False; up.join(1); up.s.close(); shutil.rmtree(td, ignore_errors=True)

if os.path.isfile(DM) and Q:
    SPECIAL = ("localhost", "invalid", "onion")
    out_of = lambda seen: sorted({n for n, _ in seen if n.split(".")[-1] in SPECIAL})
    for label, text, port in (("the generated lines", TEXT, 45431), ("the same and the reporter's own copy in dnsmasq.conf.add", TEXT + "\n".join(TEXT.splitlines()[:3]) + "\n", 45435)):
        rc, res, seen, log = go(port, text)
        check("[%s] the configuration passes --test and the server answers" % label, rc == 0 and len(res) == 21 and all(r[0] != "timeout" for r in res.values()), (rc, res, log[-400:]))
        check("[%s] the upstream sees none of these names" % label, not out_of(seen), out_of(seen))
        check("[%s] localhost and every name under it: 127.0.0.1 and ::1, an empty answer for other types" % label,
              all(res.get((n, 1)) == ("NOERROR", b"\x7f\0\0\1") and res.get((n, 28)) == ("NOERROR", b"\0" * 15 + b"\1")
                  and res.get((n, 16)) == res.get((n, 65)) == ("NOERROR", b"") for n in ("localhost", "_grpc_config.localhost", "a.b.localhost")), res)
        check("[%s] invalid and onion: no such name" % label, all(res.get((n, t), ("",))[0] == "NXDOMAIN" for n in ("x.invalid", "abc.onion") for t in (1, 28, 16, 65)), res)
        check("[%s] no validation ran out of its budget" % label, "limit exceeded" not in log and "resource limit" not in log, log[-400:])
        check("[%s] an ordinary name still goes upstream" % label, ("www.example.com", 1) in seen, seen[:6])
    rc, res, seen, log = go(45439, "")
    check("[control: without the lines] the upstream sees names under localhost, invalid and onion", set(out_of(seen)) >= {"_grpc_config.localhost", "x.invalid", "abc.onion"}, out_of(seen))
    r = res.get(("_grpc_config.localhost", 16))
    print("note: control, _grpc_config.localhost TXT -> %s; log: %s" % (r and r[0], "; ".join(sorted({l.split(": ", 1)[-1] for l in log.splitlines() if "limit" in l or "validation" in l}))[:300] or "nothing about validation"))
else:
    print("note: no staged DNS server or no qemu-arm-static - checked by the source text only")
print("\n%s" % ("all checks passed" if not fails else "%d check(s) failed" % len(fails)))
sys.exit(1 if fails else 0)
