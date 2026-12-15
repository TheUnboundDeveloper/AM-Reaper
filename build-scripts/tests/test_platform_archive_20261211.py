#!/usr/bin/env python3
"""A platform archive holds exactly the files its list names (REAPER-PLATLIST); from 2026-12-14 so do the OpenSSL
source archive, the rtl8372 object archives and the vendor library pair (REAPER-ARCHLIST, last section).

WHY. Four models are built with their own closed objects, which arrive as overlays/<MODEL>-platform.tar.gz and are
unpacked over the patched tree. The archive's sha256 says it is the archive that was committed; it says nothing about
what is inside. tar would write any member path, so one archive could replace a source file after every gate had
read the patches.

WHAT CHANGED. ci/check_platform_archive.py compares every member with a per-file list committed beside the archive
(overlays/<MODEL>-platform.list: sha256, mode, type, path) BEFORE ci/container_build.sh runs tar: only the folders a
platform archive of that model may write, no absolute or '..' path, no setuid bit, no link that leaves the tree,
nothing missing and nothing extra, and a member that takes the place of a tracked file only where the list says so.

WHAT IT DOES. Builds small archives in a temporary folder and runs the real checker on them; checks every archive of
this repository against its list; checks the build script calls the checker before it unpacks. Needs no router
tree. Exit 0 pass, 1 fail."""
import glob, hashlib, io, os, shutil, subprocess, sys, tarfile, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BS = os.path.dirname(HERE)
REPO = os.path.dirname(BS)
CHK = os.path.join(BS, "ci", "check_platform_archive.py")
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:700] if detail else ""))

MODEL = "GT-BE98"
BASE = "release/src-rt-5.04behnd.4916/router-sysdep.gt-be98/x/"

def make(path, members):
    """members: [(name, bytes or None, mode, linkname or None)]"""
    with tarfile.open(path, "w:gz") as t:
        for name, data, mode, link in members:
            ti = tarfile.TarInfo(name)
            ti.mode = mode
            if link is not None:
                ti.type = tarfile.SYMTYPE; ti.linkname = link
                t.addfile(ti)
            else:
                ti.size = len(data)
                t.addfile(ti, io.BytesIO(data))

def run(*args):
    r = subprocess.run([sys.executable, CHK] + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr

check("the checker is in the repository", os.path.isfile(CHK))
with tempfile.TemporaryDirectory() as td:
    ar = os.path.join(td, "a.tar.gz"); lst = os.path.join(td, "a.list")
    good = [(BASE + "a.o", b"object one", 0o644, None)]
    make(ar, good)
    rc, o = run(MODEL, ar, lst, "--relist")
    check("--relist writes the list", rc == 0 and os.path.isfile(lst), o)
    line = open(lst, encoding="utf-8").read().strip()
    check("a list line is: sha256, mode, type, path",
          line.split() == [hashlib.sha256(b"object one").hexdigest(), "0644", "f", BASE + "a.o"], line)
    rc, o = run(MODEL, ar, lst)
    check("an unchanged archive matches its list", rc == 0 and "matches its list" in o, o)

    make(ar, [(BASE + "a.o", b"object two", 0o644, None)])
    rc, o = run(MODEL, ar, lst)
    check("one object replaced by another build: refused", rc == 1 and "differs from the list" in o, o)

    make(ar, good + [(BASE + "b.o", b"more", 0o644, None)])
    rc, o = run(MODEL, ar, lst)
    check("one object added: refused", rc == 1 and "in the archive, not in the list" in o, o)

    make(ar, [])
    rc, o = run(MODEL, ar, lst)
    check("one object missing: refused", rc == 1, o)

    make(ar, good + [("release/src/router/rc/services.c", b"int main(){}", 0o644, None)])
    rc, o = run(MODEL, ar, lst)
    check("a source file of the patched tree added: refused", rc == 1 and "rc/services.c" in o, o)
    # even when the list names it: the folder is not one a platform archive may write
    lst2 = os.path.join(td, "b.list")
    run(MODEL, ar, lst2, "--relist")
    rc, o = run(MODEL, ar, lst2)
    check("a source file is refused even when the list names it", rc == 1 and "rc/services.c" in o, o)

    make(ar, [(BASE + "a.o", b"object one", 0o4755, None)])
    lst3 = os.path.join(td, "c.list"); run(MODEL, ar, lst3, "--relist")
    rc, o = run(MODEL, ar, lst3)
    check("a setuid bit: refused", rc == 1 and "setuid" in o, o)

    make(ar, good + [(BASE + "l", None, 0o777, "/etc/passwd")])
    lst4 = os.path.join(td, "d.list"); run(MODEL, ar, lst4, "--relist")
    rc, o = run(MODEL, ar, lst4)
    check("a link that leaves the tree: refused", rc == 1 and "leaves the tree" in o, o)

    make(ar, [("../outside.o", b"x", 0o644, None)])
    lst5 = os.path.join(td, "e.list"); run(MODEL, ar, lst5, "--relist")
    rc, o = run(MODEL, ar, lst5)
    check("a path with '..': refused", rc == 1, o)

    make(ar, [("/abs/outside.o", b"x", 0o644, None)])
    lst6 = os.path.join(td, "f.list"); run(MODEL, ar, lst6, "--relist")
    rc, o = run(MODEL, ar, lst6)
    check("an absolute path: refused", rc == 1, o)

    # a member that takes the place of a tracked file: only with the mark, and the mark only on a tracked file
    make(ar, good)
    tr = os.path.join(td, "tracked"); open(tr, "w", encoding="utf-8", newline="\n").write(BASE + "a.o\n")
    rc, o = run(MODEL, ar, lst, "--tracked", tr)
    check("a member that replaces a tracked file without the mark: refused", rc == 1, o)
    marked = os.path.join(td, "m.list")
    open(marked, "w", encoding="utf-8", newline="\n").write(open(lst, encoding="utf-8").read().rstrip("\n") + "  replaces-tracked\n")
    rc, o = run(MODEL, ar, marked, "--tracked", tr)
    check("the same member with the mark: accepted", rc == 0 and "1 marked replaces-tracked" in o, o)
    open(tr, "w", encoding="utf-8", newline="\n").write("some/other/file\n")
    rc, o = run(MODEL, ar, marked, "--tracked", tr)
    check("a mark on a file the tree does not track: refused", rc == 1, o)

# ---- every platform archive of this repository has a list, and matches it
n = 0
for ar in sorted(glob.glob(os.path.join(REPO, "overlays", "*-platform.tar.gz"))):
    model = os.path.basename(ar)[:-len("-platform.tar.gz")]
    lst = os.path.join(REPO, "overlays", model + "-platform.list")
    n += 1
    if not os.path.isfile(lst):
        check("%s: the archive has a per-file list" % model, False); continue
    rc, o = run(model, ar, lst)
    check("%s: the committed archive matches its list" % model, rc == 0 and "matches its list" in o, o[-500:])
check("this repository has platform archives to check (%d)" % n, n >= 4)

# ---- the build script runs the checker before tar, and stops when it fails or the list is missing
cb = open(os.path.join(BS, "ci", "container_build.sh"), encoding="utf-8").read()
a = cb.find('LIST="$REPO_DIR/overlays/${MODEL}-platform.list"')
b = cb.find('check_platform_archive.py" "$MODEL" "$PLAT" "$LIST" --tracked')
c = cb.find('tar -xzf "$PLAT"')
check("container_build.sh: the list is required, the checker runs, then tar", 0 < a < b < c, (a, b, c))
check("container_build.sh: a missing list stops the build", 'has no per-file list ($LIST) -- refusing to unpack it"; exit 1; }' in cb)
check("container_build.sh: a failed check stops the build", '--tracked "$OUT_DIR/.tracked-$MODEL" || exit 1' in cb)
check("container_build.sh: the sha256 of the archive is still compared first",
      0 < cb.find("refusing to unpack an unverified archive") < a)
bash = shutil.which("bash")
if bash:
    r = subprocess.run([bash, "-n", os.path.join(BS, "ci", "container_build.sh")], capture_output=True, text=True)
    check("container_build.sh parses (bash -n)", r.returncode == 0, r.stderr[:500])

# ============================================================ 2026-12-14 (REAPER-ARCHLIST): the other archives
# The OpenSSL source, the rtl8372 object and the vendor library pair were unpacked after a check of the archive's own
# hash only. The same checker now reads them, each kind with its own rule for where it may write.
OS = "release/src/router/openssl-3.5/"
RTL = "release/src-rt-5.04behnd.4916/bootloaders/u-boot-2019.07/drivers/net/bcmbca/rtl8372/RTL_OBJS.o"
def kind_case(kind, members, td, name):
    ar = os.path.join(td, name + ".tar.gz"); lst = os.path.join(td, name + ".list")
    make(ar, members)
    run("--kind", kind, "t", ar, lst, "--relist")
    return run("--kind", kind, "t", ar, lst)
with tempfile.TemporaryDirectory() as td:
    rc, o = kind_case("openssl", [(OS + "crypto/a.c", b"int a;", 0o644, None), (OS + "VERSION.dat", b"PATCH=10", 0o644, None)], td, "o1")
    check("openssl: files under the OpenSSL folder match their list", rc == 0 and "openssl archive (t): 2 member(s), matches its list" in o, o)
    rc, o = kind_case("openssl", [(OS + "a.c", b"x", 0o644, None), ("release/src/router/rc/services.c", b"y", 0o644, None)], td, "o2")
    check("openssl: a file outside the OpenSSL folder is refused, listed or not", rc == 1 and "rc/services.c: outside the folders" in o, o)
    rc, o = kind_case("openssl", [(OS + "a.c", b"x", 0o644, None), ("release/src/router/openssl-3.5x/b.c", b"y", 0o644, None)], td, "o3")
    check("openssl: a folder whose name only starts like the OpenSSL folder is refused", rc == 1 and "openssl-3.5x/b.c" in o, o)
    rc, o = kind_case("openssl", [(OS + "a.c", b"x", 0o644, None), (OS + "l", None, 0o777, "a.c")], td, "o4")
    check("openssl: a symbolic link is refused (files only)", rc == 1 and "holds files only" in o, o)
    ar = os.path.join(td, "o5.tar.gz"); lst = os.path.join(td, "o5.list")
    make(ar, [(OS + "a.c", b"one", 0o644, None)]); run("--kind", "openssl", "t", ar, lst, "--relist")
    make(ar, [(OS + "a.c", b"two", 0o644, None)])
    rc, o = run("--kind", "openssl", "t", ar, lst)
    check("openssl: a changed byte is refused", rc == 1 and "differs from the list" in o, o)
    mk = os.path.join(td, "o5m.list")
    open(mk, "w", encoding="utf-8", newline="\n").write(open(lst, encoding="utf-8").read().rstrip("\n") + "  replaces-tracked\n")
    make(ar, [(OS + "a.c", b"one", 0o644, None)])
    rc, o = run("--kind", "openssl", "t", ar, mk)
    check("openssl: the replaces-tracked mark is refused (it is for platform archives)", rc == 1 and "platform archive only" in o, o)
    rc, o = run("--kind", "openssl", "t", ar, lst, "--tracked", lst)
    check("openssl: --tracked is refused", rc != 0 and "--tracked is for a platform archive" in o, o)

    rc, o = kind_case("rtl8372", [(RTL, b"object", 0o644, None)], td, "r1")
    check("rtl8372: the one object at its one path matches", rc == 0 and "1 member(s), matches its list" in o, o)
    rc, o = kind_case("rtl8372", [(RTL, b"object", 0o644, None), (RTL + ".bak", b"second", 0o644, None)], td, "r2")
    check("rtl8372: a second member is refused", rc == 1 and "exactly one object" in o, o)
    rc, o = kind_case("rtl8372", [(RTL.replace("RTL_OBJS.o", "other.o"), b"object", 0o644, None)], td, "r3")
    check("rtl8372: another path is refused", rc == 1 and "outside the folders" in o, o)
    rc, o = kind_case("rtl8372", [(RTL, b"object", 0o4755, None)], td, "r4")
    check("rtl8372: a setuid bit is refused", rc == 1 and "setuid" in o, o)

    rc, o = kind_case("wlcsm", [("wlcsm-42015/libnvram.so", b"n", 0o644, None), ("wlcsm-42015/libwlcsm.so", b"w", 0o644, None)], td, "w1")
    check("wlcsm: the pair in its folder matches", rc == 0 and "matches its list" in o, o)
    rc, o = kind_case("wlcsm", [("wlcsm-42015/libnvram.so", b"n", 0o644, None), ("etc/passwd", b"w", 0o644, None)], td, "w2")
    check("wlcsm: a member outside its folder is refused", rc == 1 and "etc/passwd" in o, o)
    rc, o = run("--kind", "nothing", "t", ar, lst)
    check("an unknown kind is refused", rc != 0 and "--kind is one of" in o, o)

# every archive of this repository has a list and matches it - none is left unchecked
OV = os.path.join(REPO, "overlays")
seen = set(os.path.basename(a) for a in glob.glob(os.path.join(OV, "*-platform.tar.gz")))
for kind, label, pat in (("openssl", "openssl-3.5", "openssl-3.5-source.tar.gz"), ("rtl8372", None, "uboot-rtl8372-*.tar.gz"),
                         ("wlcsm", "wlcsm-42015", "wlcsm-42015-blobs.tar.gz")):
    for ar in sorted(glob.glob(os.path.join(OV, pat))):
        seen.add(os.path.basename(ar))
        lst = ar[:-len(".tar.gz")] + ".list"
        if not os.path.isfile(lst):
            check("%s: the archive has a per-file list" % os.path.basename(ar), False); continue
        rc, o = run("--kind", kind, label or os.path.basename(ar)[len("uboot-rtl8372-"):-len(".tar.gz")], ar, lst)
        check("%s: the committed archive matches its list" % os.path.basename(ar), rc == 0 and "matches its list" in o, o[-500:])
every = set(os.path.basename(a) for a in glob.glob(os.path.join(OV, "*.tar.gz")))
check("no archive under overlays/ is without a kind and a list (%d archive(s))" % len(every), every == seen and len(every) >= 9, sorted(every - seen))

# the build script: each of the three unpack sites requires the list and runs the checker before tar
for var, lvar, kind, tarline in (("OSSL_TGZ", "OSSL_LIST", "openssl", 'tar -xzf "$OSSL_TGZ"'), ("RTL_TGZ", "RTL_LIST", "rtl8372", 'tar -xzf "$RTL_TGZ"'),
                                 ("BLOB_TGZ", "BLOB_LIST", "wlcsm", 'tar -xzf "$BLOB_TGZ"')):
    a = cb.find('[ -f "$%s" ] || { echo "::error::' % lvar)
    b = cb.find('check_platform_archive.py" --kind %s ' % kind)
    c = cb.find(tarline)
    check("container_build.sh: the %s archive - list required, checker, then tar" % kind, 0 < a < b < c and cb[b:c].count("|| exit 1") >= 1, (a, b, c))
check("container_build.sh: the platform archive is not read a third time for its file count",
      'tar -tzf "$PLAT"' not in cb and "grep -c '^[0-9a-f-]' \"$LIST\"" in cb)
wf = open(os.path.join(REPO, ".github", "workflows", "public-build.yml"), encoding="utf-8").read()
i = wf.find("- name: Archives match their per-file lists"); j = wf.find("\n  toolchain:", i)
stp = wf[i:j] if 0 < i < j else ""
check("public-build.yml: the first job checks every archive against its list, and counts that none was left out",
      all(x in stp for x in ("overlays/*-platform.tar.gz", "--kind openssl", "--kind rtl8372", "--kind wlcsm", 'if [ "$t" != "$n" ]; then'))
      and wf.find("- name: Assert overlays carry identity only") < i < wf.find("\n  build:"), stp[:300])

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
