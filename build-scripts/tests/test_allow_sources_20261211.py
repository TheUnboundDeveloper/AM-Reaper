#!/usr/bin/env python3
"""Own sources as Allow lists: a copy is used only by the slot that downloaded it, and a public suffix in an allow
entry allows itself only (REAPER-SRC-ORIGIN, REAPER-SRC-SUFFIX).

WHY.
  - Each own source keeps its last good download, so a failed fetch does not empty it. The copy did not say what it
    was fetched as. A slot changed from Deny to Allow (or to another address) whose next fetch failed compiled the
    OLD copy under its NEW type: the names of a block list were suddenly allowed, for every device.
  - An allow entry covers the name and every name under it. In a list fetched from elsewhere, an entry "co.uk" or
    "github.io" allowed a whole country's commercial names, or every page anyone hosts there.

WHAT CHANGED.
  - wallguard.sh records "id kind address" (lists.src) when it accepts an own source's download, and uses a copy
    only when that record matches the slot as it is now. A copy without a record (downloaded before) is used by a
    Deny source only. A copy of another form is neither used nor counted as missing (that would keep the old table).
  - wallguardc: in an Allow source and in the @@ lines of a fetched block list, an entry that is a registry label
    under a two-letter country domain (co.uk, com.au) or a listed hosting suffix (github.io) allows that name only.
    The admin's own rules are not narrowed. The stats count the narrowed entries per source.

WHAT IT DOES. Builds wallguardc on the host and asks it for verdicts; runs the real wallguard.sh (under sh, and
busybox ash when the host has it) with stand-ins for curl and the USB store tool over a series of downloads and
slot changes. Lifts Dreadwatch's never-block function and its origin check out of rc/rwarden.c (the updater it
writes keeps the same rules: <slot>.src beside the kept <slot>.last, and the same suffix table) and runs them. Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC - no compiler, no flock)."""
import json, os, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "wallguard", "wallguard.sh")):
    print("SKIP: no router source tree (argv[1] / REAPER_ROUTER_SRC)"); sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")
if not CC or not shutil.which("flock"):
    print("SKIP: needs a host compiler and flock"); sys.exit(77)
BB = shutil.which("busybox")
if BB and subprocess.run([BB, "ash", "-c", "true"], capture_output=True, timeout=30).returncode != 0:
    BB = None
rd = lambda p: open(os.path.join(SRC, p), encoding="utf-8", errors="surrogateescape").read()
wgsh, wgc = rd("wallguard/wallguard.sh"), rd("wallguard/wallguardc.c")
SH_FILE = os.path.join(SRC, "wallguard", "wallguard.sh")
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:700] if detail else ""))

check("the suffix table exists and the compiler includes it",
      os.path.isfile(os.path.join(SRC, "wallguard", "wallguard_psl.h")) and '#include "wallguard_psl.h"' in wgc)

work = tempfile.mkdtemp(prefix="allowsrc_")
try:
    SC = os.path.join(work, "wallguardc")
    b = subprocess.run([CC, "-O2", "-o", SC, os.path.join(SRC, "wallguard", "wallguardc.c")], capture_output=True, text=True, timeout=120)
    check("wallguardc builds", b.returncode == 0, b.stderr[-400:])
    def verdict(db, name):
        r = subprocess.run([SC, "explain", "--db", db, name], capture_output=True, text=True, timeout=30)
        try: return json.loads(r.stdout).get("verdict")
        except Exception: return "?" + r.stdout[:80]
    def w(name, text):
        p = os.path.join(work, name); open(p, "w").write(text); return p
    db, js = os.path.join(work, "t.db"), os.path.join(work, "t.json")

    # ---- the compiler: an Allow source with suffix entries
    blk = w("blk.txt", "||evil.co.uk^\n||shop.com.au^\n||site.github.io^\n||ads.example.co.uk^\n||sub.example.com^\n||page.foo.github.io^\n")
    alw = w("alw.txt", "co.uk\ncom.au\ngithub.io\nexample.co.uk\nfoo.github.io\nexample.com\n")
    r = subprocess.run([SC, "build", "--out", db, "--stats", js, "--list", "2:one:" + blk, "--allow-list", "custom3:" + alw], capture_output=True, text=True, timeout=60)
    st = json.load(open(js)) if r.returncode == 0 and os.path.exists(js) else {}
    mine = [s for s in st.get("sources", []) if s.get("id") == "custom3"]
    check("Allow source: built; the stats count three suffix entries kept to the name alone",
          r.returncode == 0 and len(mine) == 1 and mine[0].get("narrowed") == 3 and mine[0].get("allows") == 6, (r.stderr, mine))
    names = ("co.uk", "evil.co.uk", "shop.com.au", "github.io", "site.github.io", "ads.example.co.uk", "sub.example.com", "page.foo.github.io")
    got = [verdict(db, n) for n in names]
    check("Allow source: co.uk, com.au and github.io allow themselves only - the names under them stay blocked; "
          "example.co.uk, example.com and foo.github.io still allow their subdomains",
          got == ["allowed", "blocked", "blocked", "allowed", "blocked", "allowed", "allowed", "allowed"], list(zip(names, got)))

    # ---- @@ lines of a fetched block list are narrowed the same way
    b2 = w("b2.txt", "@@||co.uk^\n@@||ok.example^\n")
    b3 = w("b3.txt", "||x.co.uk^\n||y.ok.example^\n")
    r = subprocess.run([SC, "build", "--out", db, "--stats", js, "--list", "2:two:" + b2, "--list", "3:three:" + b3], capture_output=True, text=True, timeout=60)
    st = json.load(open(js)) if r.returncode == 0 and os.path.exists(js) else {}
    two = [s for s in st.get("sources", []) if s.get("id") == "two"]
    check("@@ lines of a fetched block list: @@||co.uk^ no longer allows x.co.uk; @@||ok.example^ still allows y.ok.example",
          r.returncode == 0 and verdict(db, "x.co.uk") == "blocked" and verdict(db, "y.ok.example") == "allowed"
          and two and two[0].get("narrowed") == 1, (verdict(db, "x.co.uk"), verdict(db, "y.ok.example"), two))

    # ---- the admin's own never-block entries are the admin's choice: not narrowed
    own = w("own.txt", "co.uk\n")
    r = subprocess.run([SC, "build", "--out", db, "--list", "3:three:" + b3, "--allow", own], capture_output=True, text=True, timeout=60)
    check("the admin's own never-block entry co.uk is kept whole (x.co.uk allowed)", r.returncode == 0 and verdict(db, "x.co.uk") == "allowed", verdict(db, "x.co.uk"))

    # ---- what counts as a suffix: exactly two labels with a registry label under a two-letter domain, or a listed one
    t = w("t.txt", "com.example\nco.museum\nexample.uk\ncom.de\n")
    t2 = w("t2.txt", "||a.com.example^\n||a.co.museum^\n||a.example.uk^\n||a.com.de^\n")
    r = subprocess.run([SC, "build", "--out", db, "--list", "2:blk:" + t2, "--allow-list", "c4:" + t], capture_output=True, text=True, timeout=60)
    got = [verdict(db, n) for n in ("a.com.example", "a.co.museum", "a.example.uk", "a.com.de")]
    check("not a suffix: com.example (no country domain), co.museum (three-letter), example.uk (no registry label); com.de is one",
          got == ["allowed", "allowed", "allowed", "blocked"], got)

    # ---- wallguard.sh: the origin of a copy
    RS0 = os.path.join(work, "rstore0")
    r = subprocess.run([CC, "-std=gnu99", "-I", os.path.join(SRC, "shared"), '-DRSTORE_TRUST_MNT="%s"' % work, '-DRSTORE_TRUST_JFFS="%s"' % work,
                        "-DRSTORE_NEED_MOUNT=0", "-o", RS0, os.path.join(SRC, "wallguard", "rstore.c")], capture_output=True, text=True, timeout=120)
    check("rstore builds for the host", r.returncode == 0, r.stderr[-300:])
    bindir, srv = os.path.join(work, "bin"), os.path.join(work, "srv")
    os.makedirs(bindir); os.makedirs(srv)
    def tool(name, text):
        p = os.path.join(bindir, name); open(p, "w").write(text); os.chmod(p, 0o755); return p
    tool("curl", "#!/bin/sh\nout=; url=\nwhile [ $# -gt 0 ]; do case \"$1\" in -o) out=$2; shift;; --version) exit 0;; https://*) url=$1;; esac; shift; done\n"
                 "f=%s/${url#https://test/}\n[ -f \"$f\" ] || exit 22\ncp \"$f\" \"$out\"\n" % srv)
    SCW = tool("wallguardc-test", "#!/bin/sh\n[ \"$1\" = resolve ] && exit 0\nexec %s \"$@\"\n" % SC)
    tool("logger", "#!/bin/sh\necho \"$*\" >> %s/logger.out\n" % work)
    tool("flock", "#!/bin/sh\nfor a; do case \"$a\" in -w|-w*|--wait|--timeout) echo 'flock: invalid option' >&2; exit 1;; esac; done\nexec %s \"$@\"\n" % shutil.which("flock"))
    tool("usleep", "#!/bin/sh\nexec sleep 0.2\n")
    for shell in ["sh"] + (["busybox"] if BB else []):
        tag = "sh" if shell == "sh" else "ash"
        D, J = os.path.join(work, tag, "d"), os.path.join(work, tag, "j")
        os.makedirs(D); os.makedirs(J)
        env = dict(os.environ, WALLGUARD_DIR=D, WALLGUARD_JFFS=J, WALLGUARDC=SCW, WALLGUARD_WAN="1", WALLGUARD_KEYTMP=os.path.join(work, tag),
                   PATH=bindir + ":" + os.environ["PATH"], LC_ALL="C", RSTORE=RS0)
        def run(*a):
            return subprocess.run((["sh", SH_FILE] if shell == "sh" else [BB, "ash", SH_FILE]) + list(a), capture_output=True, text=True, env=env, timeout=120)
        def state():
            p = os.path.join(D, "state")
            return {l.split()[0]: l.split() for l in open(p).read().splitlines()} if os.path.exists(p) else {}
        def srcrec():
            p = os.path.join(J, "lists.src")
            return open(p).read().splitlines() if os.path.exists(p) else []
        def feeds(text):
            open(os.path.join(D, "feeds"), "w").write(text)
        dbp = os.path.join(D, "db")
        open(os.path.join(D, "safe"), "w").write("router.lan\n")
        open(os.path.join(srv, "one.txt"), "w").write("||ads.example^\n||evil2.example^\n")
        open(os.path.join(srv, "mine.txt"), "w").write("||evil2.example^\n||only.example^\n")
        # 1. a Deny source: its download is recorded with its kind and address
        feeds("2 one https://test/one.txt p\n22 custom3 https://test/mine.txt c\n")
        r = run("update")
        check("[%s] an own source's accepted download is recorded: id, kind, address" % tag,
              r.returncode == 0 and "custom3 c https://test/mine.txt" in srcrec() and verdict(dbp, "only.example") == "blocked", (srcrec(), state()))
        # 2. the dangerous direction: the slot becomes an Allow source and its next fetch fails
        os.unlink(os.path.join(srv, "mine.txt"))
        feeds("2 one https://test/one.txt p\n22 custom3 https://test/mine.txt a\n")
        r = run("update")
        check("[%s] Deny -> Allow with a failed fetch: the old block list is NOT compiled as an allow list (evil2.example stays blocked), and the slot reads missing" % tag,
              verdict(dbp, "evil2.example") == "blocked" and verdict(dbp, "only.example") != "allowed" and state().get("custom3", ["", ""])[1] == "missing",
              (verdict(dbp, "evil2.example"), verdict(dbp, "only.example"), state()))
        # 3. the fetch works again: the new copy is recorded under its new kind and used
        open(os.path.join(srv, "mine.txt"), "w").write("||ads.example^\n")
        r = run("update")
        check("[%s] the next good fetch is recorded as an Allow copy and used (ads.example allowed)" % tag,
              "custom3 a https://test/mine.txt" in srcrec() and verdict(dbp, "ads.example") == "allowed", (srcrec(), verdict(dbp, "ads.example")))
        # 4. same kind, another address, failed fetch: the copy of the old address is not used
        feeds("2 one https://test/one.txt p\n22 custom3 https://test/other.txt a\n")
        r = run("update")
        check("[%s] Allow source moved to another address whose fetch fails: the old address's copy is not used (ads.example blocked again)" % tag,
              verdict(dbp, "ads.example") == "blocked" and state().get("custom3", ["", ""])[1] == "missing", (verdict(dbp, "ads.example"), state()))
        # 5. copies from before the record: used by a Deny source, not by an Allow source
        feeds("2 one https://test/one.txt p\n22 custom3 https://test/mine.txt a\n")
        run("update")
        os.unlink(os.path.join(J, "lists.src"))
        os.unlink(os.path.join(srv, "mine.txt"))
        r = run("build")
        check("[%s] an Allow copy with no record (downloaded before this version) is not used" % tag, verdict(dbp, "ads.example") == "blocked", verdict(dbp, "ads.example"))
        open(os.path.join(srv, "mine.txt"), "w").write("||only.example^\n")
        feeds("2 one https://test/one.txt p\n22 custom3 https://test/mine.txt c\n")
        run("update")
        os.unlink(os.path.join(J, "lists.src"))
        os.unlink(os.path.join(srv, "mine.txt"))
        r = run("build")
        check("[%s] a Deny copy with no record is still used (only.example blocked)" % tag, verdict(dbp, "only.example") == "blocked", verdict(dbp, "only.example"))
    check("wallguard.sh: the record is written only for own sources (kinds c and a), with the accepted download",
          '{ [ "$kind" = c ] || [ "$kind" = a ]; } && src_set "$id" "$kind" "$url"' in wgsh
          and wgsh.find('mv "$L/$id.new" "$L/$id"') < wgsh.find('src_set "$id" "$kind" "$url"') < wgsh.find('offload "$id"\n      echo "$id ok'))
    # ---- Dreadwatch (rc/rwarden.c): the same two rules, lifted out of the updater it writes
    import re
    rwc = rd("rc/rwarden.c")
    def lit_fn(name):
        """the shell function `name` from the C string literals of rwarden.c"""
        i = rwc.find('"%s() {\\n"' % name)
        if i < 0:
            return ""
        out = []
        for ln in rwc[i:].split("\n"):
            m = re.match(r'\s*"((?:[^"\\]|\\.)*)"', ln)
            if not m:
                break
            t = m.group(1)
            t = re.sub(r'"\s*WALLGUARD_PSL_REG\s*"', "", t)
            out.append(t)
            if t == "}\\n":
                break
        txt = "".join(out)
        txt = txt.replace('\\"', '"').replace("\\\\", "\\").replace("\\n", "\n")
        return txt
    # the two suffix lists are macros inside the literal: put their values in
    psl = rd("wallguard/wallguard_psl.h")
    REG = re.search(r'#define WALLGUARD_PSL_REG "([^"]*)"', psl).group(1)
    HOST = "".join(re.findall(r'"([^"]*)"', psl[psl.find("#define WALLGUARD_PSL_HOST"):psl.find("\n\n", psl.find("#define WALLGUARD_PSL_HOST"))]))
    raw = rwc[rwc.find('"rw_dexempt() {\\n"'):]
    raw = raw[:raw.find('"}\\n"') + 6]
    raw = raw.replace('" WALLGUARD_PSL_REG "', REG).replace('" WALLGUARD_PSL_HOST "', HOST)
    dex = "".join(re.findall(r'^\s*"((?:[^"\\]|\\.)*)"', raw, re.M)).replace('\\"', '"').replace("\\\\", "\\").replace("\\n", "\n")
    dor = lit_fn("rw_dorigin")
    check("Dreadwatch: the never-block function and the origin check can be lifted", "rw_dexempt() {" in dex and "rw_dorigin() {" in dor, (dex[:120], dor[:120]))
    if dex and dor:
        dw = os.path.join(work, "dw"); os.makedirs(dw)
        logf = os.path.join(dw, "log")
        open(os.path.join(dw, "dnsallow"), "w").write("co.uk\n")     # the operator's own: not narrowed
        open(os.path.join(dw, "c3.last"), "w").write("co.uk\ngithub.io\nexample.co.uk\nfoo.github.io\n")
        open(os.path.join(dw, "cs"), "w").write("")
        pre = ("_nv() { :; }\nlogger() { shift 2; echo \"$*\" >> '%s'; }\nTMP='%s/t'\nRW_DNSA='%s/dnsallow'\nRW_DNSC='%s'\nRW_DALW_CAP=100\n"
               "DALW=' c3 '\nDF=' c3 '\ncp '%s/cs' $TMP.cs\n" % (logf, dw, dw, os.path.join(dw, "dc"), dw))
        # the kept downloads live at $RW_DNSC.<slot>.last
        shutil.copy(os.path.join(dw, "c3.last"), os.path.join(dw, "dc.c3.last"))
        names = "a.co.uk\nshop.github.io\nads.example.co.uk\npage.foo.github.io\nevil.example\n"
        def dexempt(dnsallow):
            open(os.path.join(dw, "dnsallow"), "w").write(dnsallow)
            r = subprocess.run(["sh", "-c", pre + dex + "\nrw_dexempt"], input=names, capture_output=True, text=True, timeout=60)
            return r.stdout.split(), r.stderr
        out, err = dexempt("")
        check("Dreadwatch: an Allow source's co.uk and github.io exempt themselves only - names under them stay blockable; "
              "example.co.uk and foo.github.io still cover their subdomains",
              out == ["a.co.uk", "shop.github.io", "evil.example"], (out, err[-300:]))
        out, err = dexempt("co.uk\n")
        check("Dreadwatch: the operator's own never-block entry co.uk still covers a.co.uk (not narrowed)",
              out == ["shop.github.io", "evil.example"], (out, err[-300:]))
        def origin(slot_kind, rec, url="https://test/x.txt"):
            last, src = os.path.join(dw, "dc.c4.last"), os.path.join(dw, "dc.c4.src")
            open(last, "w").write("only.example\n")
            if rec is None:
                if os.path.exists(src): os.unlink(src)
            else:
                open(src, "w").write(rec + "\n")
            dalw = " c4 " if slot_kind == "a" else " "
            r = subprocess.run(["sh", "-c", pre.replace("DALW=' c3 '", "DALW='%s'" % dalw) + dor + "\nrw_dorigin c4 '%s'; echo \"$_dsk\"" % url],
                               capture_output=True, text=True, timeout=60)
            return os.path.exists(last), r.stdout.strip()
        check("Dreadwatch origin: a copy recorded for the same kind and address is kept", origin("c", "c https://test/x.txt") == (True, "c https://test/x.txt"))
        check("Dreadwatch origin: a block copy read by a slot now saved as Allow is removed (never-block names never come from a block list)",
              origin("a", "c https://test/x.txt") == (False, "a https://test/x.txt"))
        check("Dreadwatch origin: a copy of another address is removed", origin("c", "c https://test/old.txt")[0] is False)
        check("Dreadwatch origin: a copy with no record serves a block slot, not an Allow slot",
              origin("c", None)[0] is True and origin("a", None)[0] is False)
        check("Dreadwatch origin: a good fetch writes the record beside the copy",
              'mv -f $TMP.p $RW_DNSC.$1.last; echo \\"$_dsk\\" > $RW_DNSC.$1.src;' in rwc
              and 'elif rw_dorigin \\"$1\\" \\"$2\\"; _why=$(rw_dsrc' in rwc)
finally:
    shutil.rmtree(work, ignore_errors=True)

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
