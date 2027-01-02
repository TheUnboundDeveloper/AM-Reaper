#!/usr/bin/env python3
"""The DNSSEC root trust anchors the firmware writes (checked 2027-01-01, ahead of the revocation of the old root key).

The root zone's key-signing key changed: KSK-2024 (key tag 38696) signs the root key set since 2026-10-11; KSK-2017
(20326) is published with the REVOKE bit from 2027-01-11 and leaves the zone on 2027-03-22. A validator that trusts
only the old key fails every signed name. dnsmasq does not learn keys by itself (no RFC 5011): the anchors are the
lines rc writes into its configuration. This test holds them: both anchors, with the digests of IANA's root-anchors
file, in every place that switches validation on - and the new one must never be missing where the old one is.
The key set is larger than the 1232 bytes dnsmasq asks for over UDP (1414 bytes on 2027-01-01, about 1425 in the
revocation period, 1700 when that meets a ZSK change), so it is fetched over TCP: the retry must be in dnsmasq.
The revocation period was also played through in a lab with the image's own dnsmasq.
Exit 0 pass, 1 fail, 77 skipped (no router source tree)."""
import os, re, sys

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "services.c")):
    print("SKIP: no router source tree (argv[1] or REAPER_ROUTER_SRC)"); sys.exit(77)
bad = 0
def check(n, c, d=""):
    global bad
    print(("ok   " if c else "FAIL ") + n + ("" if c or not d else " - " + str(d)[:300])); bad += not c
def rd(*p):
    return open(os.path.join(SRC, *p), encoding="utf-8", errors="surrogateescape").read()
NEW = "trust-anchor=.,38696,8,2,683D2D0ACB8C9B712A1948B27F741219298D0A450D612C483AF444A4C0FB2B16"   # KSK-2024, IANA id Kmyv6jo
OLD = "trust-anchor=.,20326,8,2,E06D44B80B8F1D39A95C0B0D7C65D08458E880409BBC683457104237C7F8EC8D"   # KSK-2017, IANA id Klajeyz
for f in (("rc", "services.c"), ("rc", "sdn.c")):
    t = rd(*f)
    on = len(re.findall(r'"dnssec\\n"', t))
    check("%s: every place that switches validation on writes the new root key's anchor (%d)" % ("/".join(f), on), on >= 1 and t.count(NEW) == on, (on, t.count(NEW)))
    check("%s: no anchor line but the two known ones" % "/".join(f), len(re.findall(r"trust-anchor=", t)) == t.count(NEW) + t.count(OLD), re.findall(r"trust-anchor=[^\\\n\"]*", t))
    check("%s: the old key's anchor never stands without the new one" % "/".join(f), t.count(OLD) <= t.count(NEW))
ta = rd("dnsmasq", "trust-anchors.conf")
check("dnsmasq/trust-anchors.conf carries the new key's anchor", NEW in ta)
fw = rd("dnsmasq", "src", "forward.c")
check("dnsmasq fetches a truncated key answer again over TCP (the root key set is larger than the UDP size asked for)",
      "swap_to_tcp(" in fw and "STAT_TRUNCATED" in fw and 'fprintf(fp, "edns-packet-max=1232\\n");' in rd("rc", "services.c"))
sys.exit(1 if bad else 0)
