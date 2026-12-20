#!/usr/bin/env python3
"""Your own sources: a list type, Deny or Allow (owner, 2026-12-09; marker REAPER-SRC-LISTTYPE).

WHY. Wallguard and Dreadwatch let the operator add up to 8 sources of their own (a list the router downloads from
an https address). Every one was a block list; the never-block side of both tools was hand-typed only. The owner
asked for a List type on the source form: Deny (the default, so nothing is unblocked by mistake) or Allow.

HOW IT IS SAVED. An Allow source is the line "allow <slot> <https-url> [options]" beside "custom <slot> ..." in
/jffs/wallguard/lists and /jffs/rwarden/dnssrc - a keyword of its own, not an option. Firmware before this passes
unknown options through and would BLOCK every name of a list meant to allow; a line it does not know it skips.

WHAT IT DOES.
  - wallguardc: --allow-list ID:FILE is an allow-only source with its own id (hosts, plain, ||name^ lines; a name
    covers its subdomains; the stats carry the id and what it allows); bad specs are refused.
  - wallguard.sh (the real script, sh and busybox ash, a fake curl): feeds kind a is fetched and compiled as an Allow
    list - a name a block list carries gets through, with its subdomains; the same list as kind c blocks; an error
    page keeps the previous copy; an Allow source alone is never "no block list could be downloaded".
  - httpd: sh_chk_list compiled on the host - "allow" lines pass and fail exactly as "custom" lines do.
  - rc: the feeds writer and the generated Dreadwatch update script know the keyword (pins; the Dreadwatch run is
    in test_dreadwatch_sources.py).
  - pages: both forms carry the List type with Deny first and selected, a new source opens on Deny, the line parser
    and writer round-trip both keywords (run under node when there is one).
  - packs: the five strings in all 25 packs.
  - downgrade: the patterns of the firmware before this do not match an "allow" line.
Exit 0 pass, 1 fail, 77 skipped.
"""
import json, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "wallguard", "wallguard.sh")):
    print("SKIP: no router source tree (argv[1] / REAPER_ROUTER_SRC)"); sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")
if not CC or not shutil.which("flock"):
    print("SKIP: needs a host compiler and flock"); sys.exit(77)
BB = shutil.which("busybox")
if BB and subprocess.run([BB, "ash", "-c", "true"], capture_output=True).returncode != 0:
    BB = None
NODE = shutil.which("node") or shutil.which("nodejs")
rd = lambda p: open(os.path.join(SRC, p), encoding="utf-8", errors="surrogateescape").read()
web, rcw, rw, wgsh, wgc = rd("httpd/web.c"), rd("rc/wallguard.c"), rd("rc/rwarden.c"), rd("wallguard/wallguard.sh"), rd("wallguard/wallguardc.c")
pgw, pgd = rd("www/Reaper_Wallguard.asp"), rd("www/Reaper_Dreadwatch.asp")
SH_FILE = os.path.join(SRC, "wallguard", "wallguard.sh")
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:700] if detail else ""))

work = tempfile.mkdtemp(prefix="srctype_")
try:
    # ---- wallguardc
    SC = os.path.join(work, "wallguardc")
    b = subprocess.run([CC, "-O2", "-o", SC, os.path.join(SRC, "wallguard", "wallguardc.c")], capture_output=True, text=True)
    check("wallguardc builds", b.returncode == 0, b.stderr[-400:])
    def verdict(db, name):
        r = subprocess.run([SC, "explain", "--db", db, name], capture_output=True, text=True)
        try: return json.loads(r.stdout).get("verdict")
        except Exception: return "?" + r.stdout[:80]
    blk, alw, db, js = (os.path.join(work, n) for n in ("blk.txt", "alw.txt", "t.db", "t.json"))
    open(blk, "w").write("||ads.example^\n0.0.0.0 host.example\nkeep.example\ndeep.plain.example\n")
    open(alw, "w").write("# an allow list in three forms\n0.0.0.0 ads.example\n||host.example^\nplain.example\n")
    r = subprocess.run([SC, "build", "--out", db, "--stats", js, "--list", "2:one:" + blk, "--allow-list", "custom3:" + alw], capture_output=True, text=True)
    st = json.load(open(js)) if r.returncode == 0 and os.path.exists(js) else {}
    mine = [s for s in st.get("sources", []) if s.get("id") == "custom3"]
    check("wallguardc --allow-list: built; the stats carry the source by its id, as an allow-only source with what it allows",
          r.returncode == 0 and len(mine) == 1 and mine[0]["bit"] == -1 and mine[0]["allows"] == 3 and mine[0]["names"] == 0 and st.get("allow") == 3,
          (r.stderr, st))
    check("wallguardc --allow-list: hosts, ||name^ and plain lines all allow; a name covers its subdomains; other names stay blocked",
          [verdict(db, n) for n in ("ads.example", "host.example", "x.host.example", "deep.plain.example", "keep.example")]
          == ["allowed", "allowed", "allowed", "allowed", "blocked"],
          [verdict(db, n) for n in ("ads.example", "host.example", "x.host.example", "deep.plain.example", "keep.example")])
    r = subprocess.run([SC, "build", "--out", db, "--list", "2:one:" + blk, "--list", "3:custom3:" + alw], capture_output=True, text=True)
    check("the same file as a block list blocks its names (what a Deny source does)", r.returncode == 0 and verdict(db, "plain.example") == "blocked")
    bad = [subprocess.run([SC, "build", "--out", db, "--allow-list", spec], capture_output=True, text=True).returncode
           for spec in ("nocolon", ":" + alw, "custom3:", "x" * 80 + ":" + alw)]
    check("wallguardc --allow-list: a spec without an id, without a file or with an over-long id is refused", bad == [2, 2, 2, 2], bad)
    check("wallguardc: the usage line names the option", "[--allow-list ID:F]..." in wgc)

    # ---- wallguard.sh, the real script
    RS0 = os.path.join(work, "rstore0")
    r = subprocess.run([CC, "-std=gnu99", "-I", os.path.join(SRC, "shared"), '-DRSTORE_TRUST_MNT="%s"' % work, '-DRSTORE_TRUST_JFFS="%s"' % work,
                        "-DRSTORE_NEED_MOUNT=0", "-o", RS0, os.path.join(SRC, "wallguard", "rstore.c")], capture_output=True, text=True)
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
        def logtxt():
            p = os.path.join(work, "logger.out")
            return open(p).read() if os.path.exists(p) else ""
        dbp = os.path.join(D, "db")
        open(os.path.join(srv, "one.txt"), "w").write("||ads.example^\n||track.example^\n0.0.0.0 sub.host.example\n")
        open(os.path.join(srv, "alw.txt"), "w").write("0.0.0.0 ads.example\n||host.example^\nonly.example\n")
        open(os.path.join(D, "safe"), "w").write("router.lan\n")
        ALLOW = "2 one https://test/one.txt p\n22 custom3 https://test/alw.txt a name=My%20allow\n"
        open(os.path.join(D, "feeds"), "w").write(ALLOW)
        r = run("update")
        bj = json.load(open(os.path.join(D, "build.json"))) if os.path.exists(os.path.join(D, "build.json")) else {}
        src3 = [s for s in bj.get("sources", []) if s.get("id") == "custom3"]
        check("[%s] an Allow source (feeds kind a, with options) is fetched and compiled as an allow-only source under its id" % tag,
              r.returncode == 0 and state().get("custom3", ["", ""])[1] == "ok" and len(src3) == 1 and src3[0]["bit"] == -1 and src3[0]["allows"] == 3,
              (r.stderr[-300:], state(), bj))
        got = [verdict(dbp, n) for n in ("ads.example", "www.ads.example", "sub.host.example", "track.example")]
        check("[%s] a name a block list carries gets through when an Allow source has it, with its subdomains; the rest stays blocked" % tag,
              got == ["allowed", "allowed", "allowed", "blocked"], got)
        open(os.path.join(srv, "alw.txt"), "w").write("<html><body>503 Service Unavailable</body></html>\n")
        r = run("update")
        check("[%s] an error page served for an Allow source is refused: state failed, the previous copy stays in force" % tag,
              state().get("custom3", ["", ""])[1] == "failed" and verdict(dbp, "ads.example") == "allowed", (state(), logtxt()[-300:]))
        open(os.path.join(srv, "alw.txt"), "w").write("0.0.0.0 ads.example\n||host.example^\nonly.example\n")
        open(os.path.join(D, "feeds"), "w").write("2 one https://test/one.txt p\n22 custom3 https://test/alw.txt c name=My%20allow\n")
        r = run("update")
        got = [verdict(dbp, n) for n in ("ads.example", "only.example")]
        check("[%s] the same source saved as Deny (kind c) blocks its names" % tag, r.returncode == 0 and got == ["blocked", "blocked"], got)
        # an Allow source alone, and its download fails: owed, but never "no block list"
        for f in ("db", "state", "build.json", "pending", "tries"):
            p = os.path.join(D, f)
            if os.path.exists(p): os.unlink(p)
        shutil.rmtree(os.path.join(D, "lists"), ignore_errors=True)
        if os.path.exists(os.path.join(work, "logger.out")): os.unlink(os.path.join(work, "logger.out"))
        open(os.path.join(D, "feeds"), "w").write("23 custom4 https://test/nothere.txt a\n")
        r = run("update")
        lg = logtxt()
        # (busybox ash runs its own logger applet, not the stub on PATH: the log wording is judged under sh only)
        check("[%s] an Allow source alone that cannot be downloaded is owed (tried again), and is not called a block list" % tag,
              r.returncode == 0 and state().get("custom4", ["", ""])[1] == "missing" and os.path.exists(os.path.join(D, "pending"))
              and (tag != "sh" or ("list(s) custom4 still owed" in lg and "no block list could be downloaded" not in lg)), (state(), lg[-400:]))
        open(os.path.join(D, "feeds"), "w").write("2 one https://test/one.txt p name=x\n22 custom3 https://test/alw.txt a name=ok\n")
        r = run("update")
        check("[%s] options stay refused on a built-in list's line (only kinds c and a carry them)" % tag,
              "one" not in state() and state().get("custom3", ["", ""])[1] == "ok", state())
    check("wallguard.sh: kind a goes to the compiler as --allow-list, never as --list (build and the download check)",
          'if [ "$kind" = a ]; then args="$args --allow-list $id:$p"; else args="$args --list $bit:$id:$p"; fi' in wgsh
          and '[ "$3" = a ] && { _ga=--allow-list; _gs="$1:$2"; }' in wgsh and 'why=$(list_gate "$id" "$L/$id.new" "$kind")' in wgsh)

    # ---- httpd: sh_chk_list on the host
    def cfun(name):
        m = re.search(r"\nstatic [a-z ]+\*?%s\([^)]*\)\n\{.*?\n\}\n" % name, web, re.S)
        return m.group(0) if m else ""
    names = ("sh_whole", "sh_url", "sh_hex", "sh_pct", "sh_chk_opts", "sh_chk_list")
    fns = [cfun(n) for n in names]
    pre = re.search(r"static const char \*(?:const )?sh_presets\[\] = \{[^}]*\};", web)
    check("httpd: sh_chk_list and what it needs are there", all(fns) and pre, [n for n, f in zip(names, fns) if not f])
    if all(fns) and pre:
        c = os.path.join(work, "t.c")
        open(c, "w").write("#define _GNU_SOURCE\n#include <stdio.h>\n#include <string.h>\n#include <stdlib.h>\n#include <ctype.h>\n"
                           + pre.group(0) + "\n" + "".join(fns) +
                           "int main(int argc, char **argv) { char b[4096]; int i;\n"
                           "  for (i = 1; i < argc; i++) { snprintf(b, sizeof(b), \"%s\", argv[i]); printf(\"%d\", sh_chk_list(b)); }\n"
                           "  printf(\"\\n\"); return 0; }\n")
        exe = os.path.join(work, "t")
        r = subprocess.run([CC, "-Wall", "-o", exe, c], capture_output=True, text=True)
        check("httpd: sh_chk_list compiles on its own", r.returncode == 0, r.stderr[-800:])
        if r.returncode == 0:
            good = ["allow 1 https://lists.example/allow.txt", "allow 8 https://lists.example/l name=My%20list fmt=list",
                    "allow 2 https://api.example/v1/ name=A fmt=json:host method=post body=%7B%7D hdr=Auth-Key",
                    "allow 7 https://lists.example/x/$APIkey/allow.txt", "custom 1 https://lists.example/hosts.txt"]
            badl = ["allow 9 https://a.example/l", "allow 0 https://a.example/l", "allow 1 http://a.example/l", "allow 1 https://a.example/l junk",
                    "allow 1 https://a.example/l type=allow", "allow1 https://a.example/l", "allow", "allow 1", "allow 3 https://$APIkey.example/l",
                    "custom 1 https://a.example/l type=allow", "deny 1 https://a.example/l"]
            r = subprocess.run([exe] + good, capture_output=True, text=True)
            check("httpd: every good line passes - an Allow source takes the options a Deny source takes", r.stdout.strip() == "1" * len(good), list(zip(good, r.stdout.strip())))
            r = subprocess.run([exe] + badl, capture_output=True, text=True)
            check("httpd: every bad line is refused (a bad slot, http, junk, an unknown option, an unknown keyword)", r.stdout.strip() == "0" * len(badl), list(zip(badl, r.stdout.strip())))
    check("httpd: an Allow source's slot counts when the saved keys are pruned (its API key is kept)",
          '(sscanf(ln, "custom %d", &slot) == 1 || sscanf(ln, "allow %d", &slot) == 1) && slot >= 1 && slot <= 8' in web)
    check("httpd: Dreadwatch's line check takes the keyword too", '!strncmp(l, "custom ", 7) ? l + 7 : !strncmp(l, "allow ", 6) ? l + 6 : NULL' in web)

    # ---- rc
    check("rc/wallguard.c: an allow line becomes a feeds line of kind a, one source per slot, its host seeded like a Deny source's",
          'alw = !strncmp(line, "allow ", 6) && sscanf(line, "allow %d %511s%n", &slot, url, &n) == 2;' in rcw and "!(cseen & (1u << slot))" in rcw
          and '"%d custom%d %s %c%s%s\\n", SH_CUSTOM_BIT0 + slot - 1, slot, url, alw ? \'a\' : \'c\'' in rcw
          and 'sscanf(line, "custom %d %511s", &slot, url) == 2 || sscanf(line, "allow %d %511s", &slot, url) == 2' in rcw)
    check("rc/rwarden.c: the update script reads the keyword, keeps Allow sources out of the block merges and adds their names to never-block",
          "'custom '[1-8]|'allow '[1-8])" in rw and '[ \\"$_k\\" = allow ] && DALW=\\"${DALW}custom$_s \\"' in rw
          and "for _id in $RW_DPRIO $DCB; do" in rw and "for _id in $RW_DIDS $DCB; do [ -s $RW_DNSC.$_id.last ] && sort -u" in rw
          and "for _id in $RW_DPRIO $DCUST; do" not in rw and "head -n $RW_DALW_CAP $RW_DNSC.$_i.last" in rw and '"RW_DALW_CAP=100000\\n"' in rw)

    # ---- the pages
    for nm, pg, pfx in (("Wallguard", pgw, "sh"), ("Dreadwatch", pgd, "dw")):
        sel = re.search(r'<select id="sf_type"[^>]*>(.*?)</select>', pg)
        check("%s page: the List type select - Deny first and selected, then Allow; the warning line starts hidden" % nm,
              bool(sel) and re.match(r'<option value="deny" selected><#RSHD_228#></option><option value="allow"><#RSHD_229#></option>$', sel.group(1)) is not None
              and "<#RSHD_227#><select" in pg and 'id="sf_typew" style="display:none;' in pg and "<#RSHD_230#>" in pg, sel.group(0) if sel else "")
        check("%s page: a new source opens on Deny, the warning follows the choice, OK saves the type" % nm,
              "$('sf_type').value = s.type === 'allow' ? 'allow' : 'deny';" in pg
              and "$('sf_typew').style.display = $('sf_type').value === 'allow' ? '' : 'none';" in pg
              and "type: $('sf_type').value === 'allow' ? 'allow' : 'deny', name:" in pg)
        check("%s page: both keywords are read, the writer picks the keyword, the row says Allow" % nm,
              "/^(custom|allow) " in pg and "var o = [s.type === 'allow' ? 'allow' : 'custom', s.slot, s.url];" in pg
              and "`<#RSHD_231#>`" in pg and ".srcalw{" in pg and "var(--cb-ok-rgb,79,178,134)" in pg)
        check("%s page: pure ASCII, no dictionary token inside a single-quoted string on the new lines" % nm,
              all(ord(ch) < 0x7f for ch in pg) and not re.search(r"'<#RSHD_2(2[7-9]|3[01])#>'", pg))
        if NODE:
            def jsfun(name):
                m = re.search(r"\nfunction %s\([^\n]*\}\n" % name, pg)        # a one-line function
                if m and m.group(0).count("{") == m.group(0).count("}"): return m.group(0)
                m = re.search(r"\nfunction %s\(.*?\n\}\n" % name, pg, re.S)
                return m.group(0) if m else ""
            fn = [jsfun(pfx + n) for n in ("Dec", "Enc", "ParseSrc", "SrcLine")]
            js = "".join(fn) + r'''
var lines = ["allow 3 https://a.example/l name=My%%20list", "custom 2 https://b.example/v1/ name=B fmt=json:ioc method=post body=%%7B%%7D hdr=Auth-Key",
             "allow 5 https://c.example/k/$APIkey/l", "custom 1 https://d.example/l"], out = [];
lines.forEach(function(l){ var m = /^(custom|allow) (\d) (\S+)(?: (.*))?$/.exec(l); var s = %sParseSrc(+m[2], m[3], m[4], m[1]); out.push(s.type + '|' + %sSrcLine(s)); });
var n = %sParseSrc(1, 'https://e.example/l', '');
console.log(JSON.stringify({out: out, lines: lines, fresh: n.type}));
''' % (pfx, pfx, pfx)
            jp = os.path.join(work, pfx + ".js"); open(jp, "w").write(js)
            r = subprocess.run([NODE, jp], capture_output=True, text=True)
            try: j = json.loads(r.stdout)
            except Exception: j = {}
            check("%s page (node): both keywords round-trip through the parser and the writer; a source parsed without a keyword is Deny" % nm,
                  all(fn) and j.get("out") == [("allow|" if l.startswith("allow") else "deny|") + l for l in j.get("lines", ["x"])] and j.get("fresh") == "deny",
                  (r.stderr[-300:], j))
    check("Wallguard page: an Allow source takes no place in the per-profile list pickers (it applies to every profile)",
          # REAPER-WG-SRC-OFF (2026-12-17): an unticked source (off <slot>) is left out too
          "cfg.customs.forEach(function(s){ if(s.type !== 'allow' && !cfg.off[s.slot]) out.push({id: 'custom' + s.slot, bit: 19 + s.slot" in pgw)
    check("Wallguard page: the type select is wired in the page's own script, no inline handler",
          "$('sf_type').addEventListener('change', shSrcShow);" in pgw and 'id="sf_type" on' not in pgw)
    check("Dreadwatch page: an Allow source shows what it allows, from the names it downloaded",
          "`<#RSHD_184#>`.replace('%1', dwNum(m.raw))" in pgd)

    # ---- the packs
    packs = "BR CN CZ DA DE EN ES FI FR HU IT JP KR MS NL NO PL RO RU SL SV TH TR TW UK".split()
    miss, risky, n = [], [], set()
    for pk in packs:
        d = rd("www/%s.dict" % pk)
        n.add(d.count("\n"))
        for k in range(227, 232):
            m = re.search(r"^RSHD_%d=(.+)$" % k, d, re.M)
            if not m: miss.append("%s RSHD_%d" % (pk, k))
            elif "`" in m.group(1) or "${" in m.group(1) or "<" in m.group(1): risky.append("%s RSHD_%d" % (pk, k))
    check("RSHD_227-231 in all 25 packs, packs in lockstep", not miss and len(n) == 1, (miss, sorted(n)))
    check("no backtick, ${ or < in the new strings (they sit in markup and in a template literal)", not risky, risky)
    en = rd("www/EN.dict")
    check("EN: the options name what each type does; the warning names Never block",
          "RSHD_228=Deny - block the names on this list" in en and "RSHD_229=Allow - never block the names on this list" in en
          and re.search(r"^RSHD_230=.*Never block.*trust", en, re.M) is not None)

    # ---- downgrade: what the firmware before this does with an "allow" line
    old_c = os.path.join(work, "old.c")
    open(old_c, "w").write('#include <stdio.h>\nint main(void) { int slot = 0, n = 0; char url[512];\n'
                           '  printf("%d %d\\n", sscanf("allow 3 https://a.example/l", "custom %d %511s%n", &slot, url, &n), '
                           'sscanf("allow 3 https://a.example/l", "custom %d", &slot)); return 0; }\n')
    r = subprocess.run([CC, "-w", "-o", os.path.join(work, "old"), old_c], capture_output=True, text=True)
    r = subprocess.run([os.path.join(work, "old")], capture_output=True, text=True) if r.returncode == 0 else r
    check("downgrade: the older rc / httpd patterns (custom %d ...) do not match an allow line - the list is not used", r.stdout.strip() == "0 0", r.stdout)
    r = subprocess.run(["sh", "-c", "case \"allow 3\" in 'hidden basics'|'off '[1-8]|'custom '[1-8]) echo hit ;; *) echo skip ;; esac"], capture_output=True, text=True)
    check("downgrade: the older Dreadwatch update script's case skips the line", r.stdout.strip() == "skip", r.stdout)
    check("downgrade: the older pages' line patterns do not read it as a source",
          re.match(r"^custom (\d) (\S+)(?: (.*))?$", "allow 3 https://a.example/l") is None
          and re.match(r"^custom ([1-8]) (\S+)(?: (.*))?$", "allow 3 https://a.example/l") is None)
finally:
    shutil.rmtree(work, ignore_errors=True)
print("%d failure(s)" % len(fails))
for f in fails: print("  " + f)
sys.exit(1 if fails else 0)
