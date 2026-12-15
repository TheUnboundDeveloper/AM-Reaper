#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Security Review: the firmware's own one-time Warden / Dreadwatch seed entries are not changes (REAPER-REVIEW-SEEDS).

WHY THIS EXISTS. Since REAPER-REVIEW-WATCH-MORE the review hashes /jffs/rwarden/allow and dnsallow. The seeds in
rc/rwarden.c (the country-list host, abuse.ch, Let's Encrypt, the Policy Routing list sources, Dreadwatch's names)
add a few entries to those files ONCE, when their feature is first used, so on a router with the review on each
seed showed as an unreviewed change the admin never made (backlog, review 2026-11-24).

THE RULE. A seed now records what it added in its marker file, "<list> <entries>". With a trusted baseline (sealed and
matching), a changed allow / dnsallow whose only difference from the accepted content is recorded entries AT ITS END
is adopted into the baseline, the seal follows, and one log line names the entries. Everything else stays a change:
an edit anywhere else, an entry after the seed's, a marker from before this rule ("1"), a marker for the other list,
an untrusted baseline.

2026-12-11 (REAPER-REVIEW-SEEDS-CONST). The marker files are not watched by the review, so a marker alone could name
any entry: whoever could write a marker and append to the list had the entry adopted in silence. An entry now counts
only when a marker names it AND it is one of this firmware's own constants (rc/rwarden.c rwarden_seed_tokens(), which
rc writes into the review script as RV_SEED_ALLOW / RV_SEED_DNSALLOW).

WHAT IT DOES. Lifts the review block out of rc/rwatch.c (the method of test_rwatch_review.py), runs it under sh and
busybox ash over a fixture /jffs, and checks each case; statically, that rw_seed_one writes "<list> <entries>".

Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC).
"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, time

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "rwatch.c")):
    print("SKIP: no router source tree (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)"); sys.exit(77)
SH = shutil.which("dash") or shutil.which("sh")
BB = shutil.which("busybox")
if not SH:
    print("SKIP: no POSIX sh"); sys.exit(77)

fails = []
def check(cond, what, detail=""):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        fails.append(what + ((" - " + str(detail)[:700]) if detail else ""))

def read(rel):
    with open(os.path.join(SRC, rel), encoding="utf-8", errors="replace") as f:
        return f.read()

# ---- the C-literal lifter (as test_rwatch_review.py; tests stay self-contained)
def macros_of(header):
    m = {}
    for line in header.splitlines():
        mm = re.match(r'\s*#define\s+([A-Za-z_][A-Za-z0-9_]*)\s+(.*)$', line)
        if not mm: continue
        name, rest = mm.group(1), mm.group(2)
        parts = re.findall(r'"((?:[^"\\]|\\.)*)"|([A-Za-z_][A-Za-z0-9_]*)', rest)
        if not parts or not any(s for s, _ in parts): continue
        val, okay = "", True
        for s, ident in parts:
            if ident:
                if ident in m: val += m[ident]
                else: okay = False; break
            else:
                val += s
        if okay: m[name] = val
    return m

def c_unescape(s):
    out, i = [], 0
    table = {"n": "\n", "t": "\t", '"': '"', "\\": "\\", "'": "'", "?": "?", "a": "\a", "r": "\r"}
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            nxt = s[i + 1]
            if nxt in "01234567":
                j = i + 1
                while j < len(s) and j < i + 4 and s[j] in "01234567": j += 1
                out.append(chr(int(s[i + 1:j], 8))); i = j
            else:
                out.append(table.get(nxt, "\\" + nxt)); i += 2
        else:
            out.append(c); i += 1
    return "".join(out)

def lifted_script(csrc, needle, macros):
    at = csrc.find(needle)
    start = csrc.rfind("fputs(", 0, at)
    end = csrc.find(", f);", at)
    body = csrc[start + 6:end]
    text = ""
    for m in re.finditer(r'"((?:[^"\\]|\\.)*)"|(/\*.*?\*/)|([A-Za-z_][A-Za-z0-9_]*)', body, re.S):
        if m.group(1) is not None:
            text += c_unescape(m.group(1))
        elif m.group(3) is not None:
            text += c_unescape(macros.get(m.group(3), ""))
    return text

rw = read("rc/rwatch.c")
script = lifted_script(rw, "RV_JFFS=/jffs", macros_of(read("rc/reaper_hook.h")))
a, b = script.find("RV_JFFS=/jffs\n"), script.find('[ "$1" = review ] && { _rv_run; exit 0; }\n')
block = script[a:b]
check("_rv_seeds() {" in block and '_rv_seeds; then _rw=1; fi' in block, "the review block carries _rv_seeds and calls it")

# ---- static: the seed records what it added
wa = read("rc/rwarden.c")
check('snprintf(mv, sizeof(mv), "%s %s", list, added);' in wa and 'rjf_set(mark, mv, "rwarden");' in wa
      and 'rjf_set(mark, "1", "rwarden");' in wa, "rw_seed_one writes \"<list> <entries>\" to its marker (\"1\" when nothing was added)")

SEALNV = "rwatch_review_seal"
def fingerprint(base_bytes, rules_bytes):
    return hashlib.sha256(b"reaper-review-seal-1\nbaseline %d\n" % len(base_bytes) + base_bytes
                          + b"\nrules %d\n" % len(rules_bytes) + rules_bytes + b"\n").hexdigest()

NVS = c_unescape(macros_of(read("rc/reaper_nv.h").replace("\\\n", ""))["REAPER_NVS_HELPER"])
NVRAM = ('nvram() { case "$1" in show) for f in "$NVDIR"/*; do [ -f "$f" ] || continue; printf "%s=" "${f##*/}"; cat "$f"; echo; done;; '
         'get) cat "$NVDIR/$2" 2>/dev/null;; set) printf "%s" "${2#*=}" > "$NVDIR/${2%%=*}";; unset) rm -f "$NVDIR/$2";; commit) :;; esac; }\n')

# ---- static: the constants rc hands the script, and the script's use of them (REAPER-REVIEW-SEEDS-CONST)
check("const char *rwarden_seed_tokens(int which)\n{\n\treturn which == 0 ? RW_GEO_HOST_IP \" \" RW_ABUSECH_IPS \" \" RW_LE_IPS \" \" RW_LISTSRC_IPS\n" in wa
      and ": RW_DNSALLOW_SEED \" \" RW_LISTSRC_NAMES;" in wa,
      "rwarden.c names every entry a seed of this firmware can add, per list")
check("fprintf(f, \"RV_SEED_ALLOW='%s'\\nRV_SEED_DNSALLOW='%s'\\n\", rwarden_seed_tokens(0), rwarden_seed_tokens(1));" in rw
      and rw.find('fputs("#!/bin/sh\\n", f);') < rw.find("RV_SEED_ALLOW='%s'") < rw.find('"# generated by start_rwatch - do not edit\\n"'),
      "rc writes the two lists at the top of the review script, after the interpreter line")
check('case \\"$_l\\" in allow) _fw=$RV_SEED_ALLOW;; dnsallow) _fw=$RV_SEED_DNSALLOW;; *) _fw=\'\';; esac' in rw
      and '[ -n \\"$_fw\\" ] || continue' in rw and 'case \\" $_fw \\" in *\\" $_w \\"*) ;; *) break;; esac' in rw,
      "the review takes an entry only when the firmware's own list holds it; with no such list nothing is adopted")

ALLOW0 = "10.0.0.0/8 192.0.2.7"
LISTSRC = "193.0.6.150 45.33.65.164"
NAMES = "ripe.net hackertarget.com"
FW_ALLOW = LISTSRC + " 172.65.32.248"          # the fixture's "constants of this firmware" for the allow list
FW_NAMES = NAMES

def case(shell, name, setup, expect_adopt, expect_log=None):
    work = tempfile.mkdtemp(prefix="rvseed_")
    try:
        jffs = os.path.join(work, "jffs"); tmpd = os.path.join(work, "tmp"); nvd = os.path.join(work, "nv")
        rwd = os.path.join(jffs, "rwarden"); logf = os.path.join(work, "log")
        for d in (rwd, tmpd, nvd, os.path.join(jffs, "reaper", "review")):
            os.makedirs(d, exist_ok=True)
        def setnv(k, v): open(os.path.join(nvd, k), "w").write(v)
        setnv("rwatch_review", "1")
        open(os.path.join(rwd, "allow"), "w").write(ALLOW0)
        base = os.path.join(jffs, "reaper", "review", "baseline")
        head = ('_nv() { cat "$NVDIR/$1" 2>/dev/null; }\n_nvc() { _nv "$1"; }\n' + NVRAM + 'usleep() { sleep 0.02; }\n'
                'logger() { printf "%s\\n" "$*" >> "$LOGF"; }\ncru() { return 0; }\n' + NVS
                + "RV_SEED_ALLOW='%s'\nRV_SEED_DNSALLOW='%s'\n" % (FW_ALLOW, FW_NAMES))   # what rc writes at the top of the script
        tail = '\nRV_JFFS="%s"\nRV_TMP="%s"\nRV_BASE="%s"\n_rv_run\n' % (jffs, tmpd, base)
        sp = os.path.join(work, "run.sh"); open(sp, "w").write(head + block + tail)
        env = dict(os.environ, NVDIR=nvd, LOGF=logf, LC_ALL="C", RV_WWT_ROOTS=os.path.join(work, "none"), RV_SEAL_WAIT="0")
        def run():
            cmd = [SH, sp] if shell == "sh" else [BB, "ash", sp]
            p = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=work, timeout=60)
            if p.returncode != 0:
                raise RuntimeError(p.stderr[-600:])
            return json.load(open(os.path.join(tmpd, "review.json")))
        run()                                                   # inventory
        shutil.copyfile(os.path.join(tmpd, "review.inv"), base)  # Accept: baseline + seal
        setnv(SEALNV, "%s %d test" % (fingerprint(open(base, "rb").read(), b""), int(time.time())))
        if os.path.exists(logf): os.unlink(logf)
        setup(rwd, setnv)
        j = run()
        logs = open(logf).read().splitlines() if os.path.exists(logf) else []
        unrev = [it for it in j["items"] if it["st"] not in ("baseline", "rule")]
        lists = [it for it in unrev if "/rwarden/" in it["k"]]
        sealed = open(os.path.join(nvd, SEALNV)).read().split()[0] == fingerprint(open(base, "rb").read(), b"")
        adopted = not lists and any("one-time entries" in l for l in logs)
        good = (adopted == expect_adopt) and (not expect_adopt or sealed)
        if expect_log and good:
            good = any(expect_log in l for l in logs)
        if not expect_adopt:
            good = good and not any("one-time entries" in l for l in logs) and bool(lists)
        check(good, "[%s] %s" % (shell, name), {"lists": [(i["st"], i["k"]) for i in lists], "logs": logs, "sealed": sealed})
    finally:
        shutil.rmtree(work, ignore_errors=True)

def seed_allow(marker="allow " + LISTSRC, extra=""):
    def f(rwd, setnv):
        open(os.path.join(rwd, "allow"), "w").write(ALLOW0 + " " + LISTSRC + extra)
        open(os.path.join(rwd, ".seed_listsrc"), "w").write(marker)
    return f

shells = ["sh"] + (["ash"] if BB else [])
for sh in shells:
    case(sh, "a seed appended its recorded entries: adopted, sealed, one log line naming them", seed_allow(),
         True, "list 'allow' adopted, not a change: " + LISTSRC)
    case(sh, "a marker from before this rule (\"1\"): stays a change", seed_allow(marker="1"), False)
    case(sh, "the admin added an entry after the seed's: stays a change", seed_allow(extra=" 198.51.100.9"), False)
    def edit_then_seed(rwd, setnv):
        open(os.path.join(rwd, "allow"), "w").write("10.0.0.0/8 " + LISTSRC)          # 192.0.2.7 removed, seed appended
        open(os.path.join(rwd, ".seed_listsrc"), "w").write("allow " + LISTSRC)
    case(sh, "an edit earlier in the list plus a seed: stays a change", edit_then_seed, False)
    case(sh, "a marker for the OTHER list: stays a change", seed_allow(marker="dnsallow " + LISTSRC), False)
    def partial(rwd, setnv):                                                         # only part of the seed was missing
        open(os.path.join(rwd, "allow"), "w").write(ALLOW0 + " 45.33.65.164")
        open(os.path.join(rwd, ".seed_listsrc"), "w").write("allow 45.33.65.164")
    case(sh, "a seed that added one of its entries: adopted", partial, True)
    def two_seeds(rwd, setnv):
        open(os.path.join(rwd, "allow"), "w").write(ALLOW0 + " " + LISTSRC + " 172.65.32.248")
        open(os.path.join(rwd, ".seed_listsrc"), "w").write("allow " + LISTSRC)
        open(os.path.join(rwd, ".seed_letsencrypt"), "w").write("allow 172.65.32.248")
    case(sh, "two seeds since the Accept: adopted together", two_seeds, True)
    def new_file(rwd, setnv):
        open(os.path.join(rwd, "dnsallow"), "w").write(NAMES)
        open(os.path.join(rwd, ".seed_listsrc_dns"), "w").write("dnsallow " + NAMES)
    case(sh, "the never-block list created by a seed: adopted", new_file, True, "list 'dnsallow' adopted")
    def untrusted(rwd, setnv):
        seed_allow()(rwd, setnv)
        setnv(SEALNV, "0" * 64 + " 1 someone")
    case(sh, "the baseline's seal does not match: nothing adopted", untrusted, False)
    # REAPER-REVIEW-SEEDS-CONST: a marker cannot name an entry of its own
    def forged(rwd, setnv):
        open(os.path.join(rwd, "allow"), "w").write(ALLOW0 + " 203.0.113.66")
        open(os.path.join(rwd, ".seed_made_up"), "w").write("allow 203.0.113.66")
    case(sh, "a marker that names an entry the firmware never seeds: stays a change", forged, False)
    def forged_mixed(rwd, setnv):
        open(os.path.join(rwd, "allow"), "w").write(ALLOW0 + " " + LISTSRC + " 203.0.113.66")
        open(os.path.join(rwd, ".seed_listsrc"), "w").write("allow " + LISTSRC + " 203.0.113.66")
    case(sh, "a real seed's marker with one more entry written into it: stays a change", forged_mixed, False)
    def forged_names(rwd, setnv):
        open(os.path.join(rwd, "dnsallow"), "w").write(NAMES + " evil.example")
        open(os.path.join(rwd, ".seed_listsrc_dns"), "w").write("dnsallow " + NAMES + " evil.example")
    case(sh, "the same for the never-block list: stays a change", forged_names, False)

print("\n%d failing" % len(fails) if fails else "\nall checks passed")
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
