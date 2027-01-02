#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quick audit fixes of 2026-12-27 (the ones with no test of their own).

WHAT IT PINS.
  REAPER-PSL-MORE   Wallguard: an allow line of a fetched list that names a storage, hosting or tunnel service opens
                    that name only (review 2026-12-20 F-4, the reviewer's own cases, run on the real compiler).
                    Open by design until allow entries are scoped to their own list: a service not in the table.
  SQLite            built without FTS5 (CVE-2026-152923, -154739 to -154742); no shipped source asks for it.
  FFmpeg 4.4.2      the two upstream length checks (CVE-2026-154756 MPEG-TS, CVE-2026-154746 AVI).
  dropbear scp      upstream 69bc83ff: setuid / setgid bits are taken off a received mode (CVE-2026-151151).
  Tweaks            the login redirect says it needs a certificate the browser trusts, in all 25 languages.
The WAN-down reassert and the Diagnostics re-sample have their own tests. Exit 0 pass, 1 fail, 77 skipped.
"""
import json, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "wallguard", "wallguard_psl.h")):
    print("SKIP: no router source tree"); sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    print("SKIP: no host compiler"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:500]) if detail and not cond else ""))
    if not cond: fails.append(name)
def rd(rel): return open(os.path.join(SRC, rel), encoding="utf-8", errors="surrogateescape").read()

# ---- Wallguard: the reviewer's lists (work/F/psl_bypass.sh of the 2026-12-20 review)
T = tempfile.mkdtemp(prefix="auditq_")
try:
    exe = os.path.join(T, "wallguardc")
    b = subprocess.run([CC, "-O1", "-I" + os.path.join(SRC, "wallguard"), "-o", exe, os.path.join(SRC, "wallguard", "wallguardc.c")],
                       capture_output=True, text=True, timeout=120)
    check("wallguardc builds on the host", b.returncode == 0, b.stderr[-400:])
    if b.returncode == 0:
        bad = ["malware-bucket.s3.amazonaws.com", "evil.blob.core.windows.net", "phish.web.core.windows.net", "c2.cloudapp.azure.com",
               "bad.ltd.uk", "bad.uk.com", "dropper.trycloudflare.com", "x.githubusercontent.com", "bad.co.uk", "bad.github.io", "bad.example.com"]
        allow = ["s3.amazonaws.com", "core.windows.net", "cloudapp.azure.com", "ltd.uk", "uk.com", "trycloudflare.com",
                 "githubusercontent.com", "co.uk", "github.io"]
        open(os.path.join(T, "threat.txt"), "w").write("".join("||%s^\n" % n for n in bad))
        open(os.path.join(T, "adlist.txt"), "w").write("||ads.example.net^\n" + "".join("@@||%s^\n" % n for n in allow) + "@@||cdn.shop.example^\n")
        r = subprocess.run([exe, "build", "--out", os.path.join(T, "db"), "--stats", os.path.join(T, "st.json"),
                            "--list", "1:threat:" + os.path.join(T, "threat.txt"), "--list", "2:adlist:" + os.path.join(T, "adlist.txt")],
                           capture_output=True, text=True, timeout=60)
        st = json.load(open(os.path.join(T, "st.json"))) if r.returncode == 0 else {}
        def verdict(n):
            o = subprocess.run([exe, "explain", "--db", os.path.join(T, "db"), n], capture_output=True, text=True, timeout=30).stdout
            try: return json.loads(o).get("verdict")
            except Exception: return "?" + o[:60]
        got = {n: verdict(n) for n in bad}
        check("an allow line for a storage, hosting or tunnel service no longer opens the names under it",
              r.returncode == 0 and all(v == "blocked" for v in got.values()), got)
        nar = [s.get("narrowed") for s in st.get("sources", []) if s.get("id") == "adlist"]
        check("each of the nine such lines is counted as narrowed, the ordinary one is not", nar == [9], st)
        check("the allow lines still allow the service's own name", verdict("trycloudflare.com") == "allowed" or verdict("trycloudflare.com") == "none", verdict("trycloudflare.com"))
finally:
    shutil.rmtree(T, ignore_errors=True)
psl = rd("wallguard/wallguard_psl.h")
host = "".join(re.findall(r'"([^"]*)"', psl[psl.find("#define WALLGUARD_PSL_HOST"):psl.find("#ifndef WALLGUARD_PSL_NO_FUNCS")])).split()
check("the table: one word per entry, no entry twice, lower case", len(host) == len(set(host)) > 80 and all(re.fullmatch(r"[a-z0-9.-]+", h) for h in host), len(host))
check("Dreadwatch takes the same table (rc/rwarden.c)", "-v host='\" WALLGUARD_PSL_HOST \"'" in rd("rc/rwarden.c"))

# ---- SQLite
mk = rd("Makefile")
a = mk.index("\nsqlite/Makefile:\n"); rule = mk[a:mk.index("\ttouch $@", a)]
check("SQLite is configured without FTS5", "--disable-fts5" in rule, rule[-200:])
# configure added the math library through its FTS5 test only; the shell (ceil, floor) and the math functions need it
check("... and still links the math library", re.search(r'LDFLAGS="[^"]* -lm"', rule) is not None, rule[:300])
users = []
for d in ("rc", "httpd", "shared", "minidlna", "wallguard", "rtrafd", "others", "rom/apps_scripts"):
    for root, _, files in os.walk(os.path.join(SRC, d)):
        if "/." in root: continue
        for f in files:
            if f.endswith((".c", ".h", ".sh")) or d == "others":
                try: t = open(os.path.join(root, f), encoding="utf-8", errors="ignore").read()
                except OSError: continue
                if re.search(r"\bfts5\b|USING\s+fts", t, re.I): users.append(os.path.join(root, f)[len(SRC) + 1:])
check("no open source of the firmware makes or queries a full-text table", not users, users[:5])

# ---- FFmpeg
check("FFmpeg: a zero-length IOD descriptor is skipped (upstream 5975149603ba)",
      "if (tag == IOD_DESCRIPTOR && len >= 2) {" in rd("ffmpeg/libavformat/mpegts.c") and "if (tag == IOD_DESCRIPTOR) {" not in rd("ffmpeg/libavformat/mpegts.c"))
avi = rd("ffmpeg/libavformat/avidec.c")
check("FFmpeg: an AVI INFO list shorter than its type field is refused (upstream f1c3f1cae1bb)",
      re.search(r"MKTAG\('I', 'N', 'F', 'O'\)\) \{\s+if \(size < 4\)\s+return AVERROR_INVALIDDATA;\s+ff_read_riff_info\(s, size - 4\);\s+\}", avi) is not None)

# ---- dropbear
scp = rd("dropbear/src/scp.c"); s = scp[scp.index("\nsink(int argc"):]
check("dropbear scp: without -p the received mode loses what the mask holds (07000 included), before the file is made",
      0 < s.index("mask |= 07000;") < s.index("if (!pflag)\n\t\t\tmode &= ~mask;") < s.index('SCREWUP("mode not delimited")') < s.index("open(np, O_WRONLY|O_CREAT"))

# ---- Tweaks page and packs
page = rd("www/Reaper_Tweaks.asp")
check("Tweaks: the note stands under the redirect switch's hint",
      '<#RTWK_24#> <span class="mono"><#Web_DOMAIN_NAME#></span><br><#RTWK_58#></div>' in page)
packs = [x for x in sorted(os.listdir(os.path.join(SRC, "www"))) if re.fullmatch(r"[A-Z]{2}\.dict", x)]
txt = {x: re.findall(r"^RTWK_58=(.+)$", rd("www/" + x), re.M) for x in packs}
n = {x: rd("www/" + x).count("\n") for x in packs}
check("25 language packs carry the note once, translated, each naming HTTPS",
      len(packs) == 25 and all(len(v) == 1 and "HTTPS" in v[0] for v in txt.values()) and len({v[0] for v in txt.values()}) == 25)
at = {x: [i for i, l in enumerate(rd("www/" + x).split("\n")) if l.startswith("RTWK_58=")] for x in packs}
check("the packs have the same number of lines and the note is on the same line in each (packs are read by line position)",
      len(set(n.values())) == 1 and all(len(v) == 1 for v in at.values()) and len({v[0] for v in at.values() if v}) == 1,
      (set(n.values()), {v[0] for v in at.values() if v}))
check("no markup or script character in a translation", not any(re.search(r"[<>`\\]", v[0]) for v in txt.values()))
login = rd("www/Main_Login.asp")
check("the login page still moves only after the https address answered (what the note says)",
      "im.onload = function(){ chdom(); };" in login and "probeRedirect(domainNameUrl);" in login)

if fails:
    print("\n%d FAILED" % len(fails)); sys.exit(1)
print("\nall checks passed")
