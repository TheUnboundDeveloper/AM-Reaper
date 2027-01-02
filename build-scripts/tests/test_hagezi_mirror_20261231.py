#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The HaGeZi lists come from their author's mirror, then from the author's GitLab copy (REAPER-HAGEZI-MIRROR, 2026-12-31).

WHY THIS EXISTS. GitHub suspended HaGeZi's account: every address under it answers 404. Five built-in Wallguard lists
(one of them the only list a new setup subscribes) and the Encrypted DNS address list pointed there.

WHAT IT DOES. Reads the shipped addresses out of shared/reaper_lists.h and rednsd/encdns.sh, puts a fake curl first on
PATH that knows only the two real servers and writes down each address it is asked for, and runs the real scripts under
sh and busybox ash: first server up (the second is never asked), first server down, first server answering with an error
page, both down (the previous copy stays), and an own source with the mirror's address (never sent to another server).
Exit 0 pass, 1 fail, 77 skipped (no router source tree, compiler or flock).
"""
import os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:500] if detail else ""))

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
WG, ED = os.path.join(SRC, "wallguard", "wallguard.sh"), os.path.join(SRC, "rednsd", "encdns.sh")
if not SRC or not os.path.isfile(WG) or not os.path.isfile(ED):
    skip("no router source tree with wallguard/wallguard.sh and rednsd/encdns.sh")
CC = shutil.which("gcc") or shutil.which("cc")
if not CC or not shutil.which("flock"):
    skip("needs a host compiler and flock")
BB = shutil.which("busybox")
if BB and subprocess.run([BB, "ash", "-c", "true"], capture_output=True).returncode != 0:
    BB = None
rd = lambda *p: open(os.path.join(SRC, *p), encoding="utf-8", errors="surrogateescape").read()

A = "https://hagezi-mirror.dnsbunker.org/"
B = "https://gitlab.com/hagezi/mirror/-/raw/main/dns-blocklists/"
hdr = rd("shared", "reaper_lists.h")
urls = dict(re.findall(r'^#define\s+RWG_URL_HAGEZI_([A-Z]+)\s+"([^"]+)"', hdr, re.M))
FILES = {"LIGHT": "light", "NORMAL": "multi", "PRO": "pro", "PROPLUS": "pro.plus", "TIF": "tif.medium"}
check("the header: five HaGeZi lists, each on the author's mirror", urls == {k: A + "adblock/%s.txt" % v for k, v in FILES.items()}, urls)
for f in (("shared", "reaper_lists.h"), ("rc", "wallguard.c"), ("wallguard", "wallguard.sh"), ("rednsd", "encdns.sh")):
    check("%s names no address of the suspended account" % "/".join(f), "hagezi/dns-blocklists/main" not in rd(*f))

work = tempfile.mkdtemp(prefix="hzmirror_")
try:
    exe = {}
    for n, extra in (("wallguardc", []), ("rstore", ["-std=gnu99", "-I", os.path.join(SRC, "shared"), '-DRSTORE_TRUST_MNT="%s"' % work,
                                                     '-DRSTORE_TRUST_JFFS="%s"' % work, "-DRSTORE_NEED_MOUNT=0"])):
        exe[n] = os.path.join(work, n)
        r = subprocess.run([CC, "-O1"] + extra + ["-o", exe[n], os.path.join(SRC, "wallguard", n + ".c")], capture_output=True, text=True)
        check(n + " builds for the host", r.returncode == 0, r.stderr[-300:])
    bindir, srv = os.path.join(work, "bin"), os.path.join(work, "srv")
    os.makedirs(bindir)
    for d in ("a/adblock", "a/ips", "b/adblock", "b/ips"): os.makedirs(os.path.join(srv, d))
    asked, logf = os.path.join(work, "asked"), os.path.join(work, "log")
    # srv/a = the mirror, srv/b = GitLab; <server>.down = curl's 22; <server>.page = 200 with an error page
    tools = {"curl": "#!/bin/sh\nout=; url=\nwhile [ $# -gt 0 ]; do case \"$1\" in -o) out=$2; shift;; --version) exit 0;; https://*) url=$1;; esac; shift; done\n"
                     "case \"$url\" in %s*) s=a; f=${url#%s};; %s*) s=b; f=${url#%s};; *) exit 6;; esac\n"
                     "echo \"$url\" >> %s\n[ -f %s/$s.down ] && exit 22\n[ -f %s/$s.page ] && { echo '<!DOCTYPE html><title>Just a moment</title>' > \"$out\"; exit 0; }\n"
                     "[ -f \"%s/$s/$f\" ] || exit 22\ncp \"%s/$s/$f\" \"$out\"\n" % (A, A, B, B, asked, srv, srv, srv, srv),
             "logger": "#!/bin/sh\necho \"$*\" >> %s\n" % logf,
             "ipset": "#!/bin/sh\ncase \"$1\" in restore) cat > /dev/null;; list) exit 1;; esac\nexit 0\n",
             "usleep": "#!/bin/sh\nexec sleep 0.2\n"}
    for n, t in tools.items():
        open(os.path.join(bindir, n), "w").write(t); os.chmod(os.path.join(bindir, n), 0o755)
    for v in FILES.values():
        open(os.path.join(srv, "a/adblock/%s.txt" % v), "w").write("[Adblock Plus]\n! t\n||mirror.example^\n")
        open(os.path.join(srv, "b/adblock/%s.txt" % v), "w").write("[Adblock Plus]\n! t\n||gitlab.example^\n")
    open(os.path.join(srv, "a/ips/doh.txt"), "w").write("8.8.8.8\n")
    open(os.path.join(srv, "b/ips/doh.txt"), "w").write("9.9.9.9\n")
    def state(a="", b=""):
        for s, v in (("a", a), ("b", b)):
            for k in ("down", "page"):
                p = os.path.join(srv, s + "." + k)
                if os.path.exists(p): os.remove(p)
            if v: open(os.path.join(srv, s + "." + v), "w").close()
        for p in (asked, logf): open(p, "w").close()
    txt = lambda p: open(p).read() if os.path.exists(p) else ""

    for tag, sh in [("sh", ["sh"])] + ([("ash", [BB, "ash"])] if BB else []):
        D, J = os.path.join(work, tag, "d"), os.path.join(work, tag, "j")
        os.makedirs(D); os.makedirs(J)
        env = dict(os.environ, WALLGUARD_DIR=D, WALLGUARD_JFFS=J, WALLGUARDC=exe["wallguardc"], RSTORE=exe["rstore"], WALLGUARD_WAN="1",
                   WALLGUARD_KEYTMP=work, EDNS_DIR=D, EDNS_JFFS=J, EDNS_SEED=os.path.join(work, "seed"),
                   PATH=bindir + ":" + os.environ["PATH"], LC_ALL="C")
        for k in ("EDNS_URL", "EDNS_URL2"): env.pop(k, None)
        open(os.path.join(work, "seed"), "w").write("1.1.1.1\n")
        # busybox may run its own logger applet whatever PATH says: a shell function comes before both
        SRCD = 'logger() { echo "$*" >> %s; }; . "$HZ_F"' % logf
        def run(f, *a): return subprocess.run(sh + ["-c", SRCD, f] + list(a), capture_output=True, text=True, env=dict(env, HZ_F=f), timeout=60)
        def feeds(*rows): open(os.path.join(D, "feeds"), "w").write("".join(r + "\n" for r in rows))
        copy = lambda i: txt(os.path.join(D, "lists", i))
        st = lambda i: ([l.split()[1] for l in txt(os.path.join(D, "state")).splitlines() if l.split()[0] == i] or [""])[0]
        T = "[%s] " % tag

        allp = ["%d hz_%s %s p" % (n + 1, k.lower(), u) for n, (k, u) in enumerate(sorted(urls.items()))]
        feeds(*allp); state(); r = run(WG, "update")
        check(T + "first server up: all five lists from it, the second never asked",
              all(st("hz_" + k.lower()) == "ok" and "mirror.example" in copy("hz_" + k.lower()) for k in urls) and B not in txt(asked), (txt(asked), r.stderr))
        for how in ("down", "page"):
            state(a=how); run(WG, "update")
            check(T + "first server %s: all five lists from the second, one log line each" % how,
                  all(st("hz_" + k.lower()) == "ok" and "gitlab.example" in copy("hz_" + k.lower()) for k in urls)
                  and sorted(u for u in txt(asked).split() if u.startswith(B)) == sorted(u.replace(A, B) for u in urls.values())
                  and txt(logf).count("its first server did not deliver it - downloaded from the second") == 5, (txt(asked), txt(logf)))
        for a, b in (("down", "down"), ("page", "page"), ("down", "page")):
            state(a, b); run(WG, "update")
            check(T + "first %s, second %s: failed, the previous copy stays, no \"downloaded\" line" % (a, b),
                  all(st("hz_" + k.lower()) == "failed" and "gitlab.example" in copy("hz_" + k.lower()) for k in urls)
                  and "downloaded from the second" not in txt(logf) and "previous copy kept" in txt(logf), (txt(os.path.join(D, "state")), txt(logf)))
        feeds("20 custom1 %s c" % urls["PRO"], "21 custom2 %s a" % urls["LIGHT"]); state(a="down"); run(WG, "update")
        check(T + "an own source with the mirror's address is never asked for at another server",
              st("custom1") == "missing" and st("custom2") == "missing" and B not in txt(asked) and A in txt(asked), txt(asked))

        ips = lambda: txt(os.path.join(J, "doh.ips")).split()
        state(); r = run(ED, "update")
        check(T + "Encrypted DNS: first server up, the second never asked", ips() == ["8.8.8.8"] and txt(asked).split() == [A + "ips/doh.txt"], (txt(asked), r.stderr))
        for how in ("down", "page"):
            state(a=how); run(ED, "update")
            check(T + "Encrypted DNS: first server %s, the second is used" % how, ips() == ["9.9.9.9"] and txt(asked).split() == [A + "ips/doh.txt", B + "ips/doh.txt"], (txt(asked), ips()))
        state("down", "page"); run(ED, "update")
        check(T + "Encrypted DNS: neither delivers, the saved list stays and the log says so",
              ips() == ["9.9.9.9"] and txt(os.path.join(D, "doh.state")).startswith("failed") and "the previous list stays in use" in txt(logf), txt(logf))
finally:
    shutil.rmtree(work, ignore_errors=True)

# 2027-01-01 (pre-release review B-7, B-4)
_ws = open(os.path.join(SRC, "wallguard", "wallguard.sh"), encoding="utf-8").read(); _es = open(os.path.join(SRC, "rednsd", "encdns.sh"), encoding="utf-8").read()
check("list downloads give up on a server that takes no connection after 20 s (all three command lines)",
      _ws.count("--connect-timeout 20 --max-time") == 2 and _es.count("--connect-timeout 20 --max-time") == 1)
check("a failed download asks Warden about the second server too, so the hint names the one that is dropped",
      '{ wr=$(warden_why "$url") && [ -n "$wr" ]; } || { [ -n "$au" ] && wr=$(warden_why "$au") && [ -n "$wr" ]; } && {' in _ws)

print("\n%d failure(s)" % len(fails) if fails else "\nall checks passed")
if fails:
    print("\n".join(fails)); sys.exit(1)
