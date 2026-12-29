#!/usr/bin/env python3
"""The firmware's own one-time SSH host key replacement is not a Security Review change (REAPER-SSH-REKEY-ADOPT).

WHY THIS EXISTS. v4.1.0 replaces the router's ECDSA host key once (the dropbear signing fix, rc/ssh.c): the key in
place is deleted and a new one is generated (test images set the old key aside as <name>.pre-fix; since 2026-12-13
that copy is deleted as well - owner: "delete the old ssh key ... automatically for users"). The Security Review
watches /jffs/.ssh/*, so on every upgraded router it reported a changed host key - a critical alert for something
the firmware did itself (surface review of 2026-12-13; owner decision: accept it silently, once). rc leaves a note
beside the keys when it really replaced or removed one; the review takes the key in place, and the absence of a
set-aside key or of a public-key file beside either, into its baseline as they stand, and removes the note the first
time it sees it - adopted or not, so the note is never a pass for a later change. Nothing else is adopted with it.

WHAT IT CHECKS. The review block lifted out of rc/rwatch.c, run under sh (and busybox ash when present) on a
scratch /jffs: the replacement with the note; the same without it; a second key change after the note is gone; a
change to another file in the same pass; a note with nothing to adopt; a note that is a link; no accepted baseline.
And the source of rc/ssh.c: the note is written only when the old key really went, and the "replaced" line with it.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, time

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "rwatch.c")) or not os.path.isfile(os.path.join(SRC, "rc", "ssh.c")):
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

# ---- the C-literal lifter (as test_review_seed_adopt.py; tests stay self-contained)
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
ssh = read("rc/ssh.c")
script = lifted_script(rw, "RV_JFFS=/jffs", macros_of(read("rc/reaper_hook.h")))
a, b = script.find("RV_JFFS=/jffs\n"), script.find('[ "$1" = review ] && { _rv_run; exit 0; }\n')
block = script[a:b]
NOTE = ".reaper_ecdsa_adopt"
check("$RV_JFFS/.ssh/" + NOTE in block and '#define SSH_ECDSA_ADOPT\t"/jffs/.ssh/' + NOTE + '"' in ssh,
      "rc/ssh.c and the review block name the same note file")

# ---- static: rc writes the note, and says "replaced", only when the old key really went
fn = ssh[ssh.index("static void reaper_ssh_ecdsa_rekey(int making)"):ssh.index("static void check_host_keys()")]
# review 2026-12-20 (E-B4): with SSH off the key is deleted and no new one is made - the line says so; the mark write
# is checked
check("reaper_ssh_ecdsa_rekey(1);" in ssh and "reaper_ssh_ecdsa_rekey(0);" in ssh
      and ssh.count("reaper_ssh_ecdsa_rekey(") == 3,
      "E-B4: the rekey is told whether a key is made right after (1 in check_host_keys, 0 with SSH off)")
i_on, i_off = fn.find('if ((gone & 2) && making)'), fn.find('"ECDSA host key made before the signing fix deleted; SSH is off, a new key is made when SSH is switched on"')
check(0 < i_on < fn.find('"ECDSA host key replaced once') < i_off,
      "E-B4: \"replaced\" only when a key is made; with SSH off the line says the key was deleted and when a new one comes")
ck = ssh[ssh.index("static void check_host_keys()"):ssh.index("int start_sshd(void)")]
check("f_write_string(SSH_ECDSA_MARK, SSH_ECDSA_GEN, 0, 0600) != (int)strlen(SSH_ECDSA_GEN)" in ck
      and '"the ECDSA host key mark could not be written - the key will be replaced again at the next start"' in ck,
      "E-B4: the mark write is checked and a failure is said once")
i_gone = fn.find("if (f_exists(SSH_ECDSA_KEY)) {")
i_ret = fn.find("return;", i_gone)
i_note = fn.find('f_write_string(SSH_ECDSA_ADOPT, "1\\n", 0, 0600);')
i_log = fn.find('"ECDSA host key replaced once')
check(0 < i_gone < i_ret < i_note < i_log and "could not be replaced" in fn[i_gone:i_ret],
      "rekey: a key that is still in place ends the function with its own line - no note, no \"replaced\" line", (i_gone, i_ret, i_note, i_log))
check(fn.count("SSH_ECDSA_ADOPT") == 1 and ssh.count("SSH_ECDSA_ADOPT") == 2,
      "rekey: the note is written in one place only")

SEALNV = "rwatch_review_seal"
def fingerprint(base_bytes, rules_bytes):
    return hashlib.sha256(b"reaper-review-seal-1\nbaseline %d\n" % len(base_bytes) + base_bytes
                          + b"\nrules %d\n" % len(rules_bytes) + rules_bytes + b"\n").hexdigest()

NVS = c_unescape(macros_of(read("rc/reaper_nv.h").replace("\\\n", ""))["REAPER_NVS_HELPER"])
NVRAM = ('nvram() { case "$1" in show) for f in "$NVDIR"/*; do [ -f "$f" ] || continue; printf "%s=" "${f##*/}"; cat "$f"; echo; done;; '
         'get) cat "$NVDIR/$2" 2>/dev/null;; set) printf "%s" "${2#*=}" > "$NVDIR/${2%%=*}";; unset) rm -f "$NVDIR/$2";; commit) :;; esac; }\n')
ADOPT_LOG = "replaced the SSH ECDSA host key once"

class Box:
    """a scratch router: /jffs with three host keys and an accepted, sealed baseline"""
    def __init__(self, shell, accept=True):
        self.shell = shell
        self.work = tempfile.mkdtemp(prefix="rvssh_")
        self.jffs = os.path.join(self.work, "jffs"); self.tmpd = os.path.join(self.work, "tmp"); self.nvd = os.path.join(self.work, "nv")
        self.sshd = os.path.join(self.jffs, ".ssh"); self.logf = os.path.join(self.work, "log")
        for d in (self.sshd, self.tmpd, self.nvd, os.path.join(self.jffs, "reaper", "review"), os.path.join(self.jffs, "rwarden")):
            os.makedirs(d, exist_ok=True)
        self.setnv("rwatch_review", "1")
        self.key = os.path.join(self.sshd, "dropbear_ecdsa_host_key")
        self.put(self.key, "OLD ECDSA KEY\n")
        self.put(os.path.join(self.sshd, "dropbear_ed25519_host_key"), "ED25519 KEY BYTES\n")
        self.put(os.path.join(self.sshd, "dropbear_rsa_host_key"), "RSA KEY BYTES, LONGER\n")
        self.put(os.path.join(self.sshd, "authorized_keys"), "ssh-ed25519 AAAA admin\n")
        self.base = os.path.join(self.jffs, "reaper", "review", "baseline")
        head = ('_nv() { cat "$NVDIR/$1" 2>/dev/null; }\n_nvc() { _nv "$1"; }\n' + NVRAM + 'usleep() { sleep 0.02; }\n'
                'logger() { printf "%s\\n" "$*" >> "$LOGF"; }\ncru() { return 0; }\n' + NVS
                + "RV_SEED_ALLOW=''\nRV_SEED_DNSALLOW=''\n")
        tail = '\nRV_JFFS="%s"\nRV_TMP="%s"\nRV_BASE="%s"\n_rv_run\n' % (self.jffs, self.tmpd, self.base)
        self.sp = os.path.join(self.work, "run.sh"); open(self.sp, "w").write(head + block + tail)
        self.env = dict(os.environ, NVDIR=self.nvd, LOGF=self.logf, LC_ALL="C", RV_WWT_ROOTS=os.path.join(self.work, "none"), RV_SEAL_WAIT="0")
        self.run()
        if accept:
            shutil.copyfile(os.path.join(self.tmpd, "review.inv"), self.base)
            self.setnv(SEALNV, "%s %d test" % (fingerprint(open(self.base, "rb").read(), b""), int(time.time())))
        if os.path.exists(self.logf): os.unlink(self.logf)
    def setnv(self, k, v): open(os.path.join(self.nvd, k), "w").write(v)
    def put(self, p, text, mode=0o600):
        with open(p, "w") as f: f.write(text)
        os.chmod(p, mode)
    def run(self):
        cmd = [SH, self.sp] if self.shell == "sh" else [BB, "ash", self.sp]
        p = subprocess.run(cmd, capture_output=True, text=True, env=self.env, cwd=self.work, timeout=60)
        if p.returncode != 0:
            raise RuntimeError(p.stderr[-600:])
        return json.load(open(os.path.join(self.tmpd, "review.json")))
    def rekey(self, note=True, text="NEW ECDSA KEY, ANOTHER LENGTH\n"):
        """what rc/ssh.c does: the key in place, a copy a test image set aside and a public-key file beside either are
        deleted, a new key is made, the note is left"""
        for p in (self.key, self.key + ".pre-fix", self.key + ".pub", self.key + ".pub.pre-fix"):
            if os.path.exists(p): os.unlink(p)
        self.put(self.key, text)
        if note: self.put(os.path.join(self.sshd, NOTE), "1\n")
    def look(self):
        j = self.run()
        logs = open(self.logf).read().splitlines() if os.path.exists(self.logf) else []
        unrev = [(it["st"], os.path.basename(it["k"])) for it in j["items"] if it["st"] not in ("baseline", "rule")]
        sealed = os.path.exists(os.path.join(self.nvd, SEALNV)) and os.path.exists(self.base) and \
            open(os.path.join(self.nvd, SEALNV)).read().split()[0] == fingerprint(open(self.base, "rb").read(), b"")
        return unrev, logs, sealed
    def note(self): return os.path.lexists(os.path.join(self.sshd, NOTE))
    def close(self): shutil.rmtree(self.work, ignore_errors=True)

def scen(shell):
    t = "[%s] " % shell
    # 1. the firmware's own replacement, with the note
    b = Box(shell)
    try:
        b.rekey()
        unrev, logs, sealed = b.look()
        check(unrev == [] and any(ADOPT_LOG in l for l in logs) and sealed and not b.note(),
              t + "the firmware's replacement: nothing to review, one log line, the baseline sealed again, the note gone",
              {"unrev": unrev, "logs": logs, "sealed": sealed, "note": b.note()})
        base = open(b.base).read()
        check(base.count(b.key + "\t") == 1 and (b.key + ".pre-fix") not in base and not os.path.exists(b.key + ".pre-fix"),
              t + "the baseline holds the new key once; no old key is kept, on disk or in the baseline", base)
        if os.path.exists(b.logf): os.unlink(b.logf)
        unrev, logs, sealed = b.look()
        check(unrev == [] and not any(ADOPT_LOG in l for l in logs), t + "the next pass is quiet", (unrev, logs))
        # 2. a later change of the same key, no note: reported
        b.put(b.key, "SOMEONE ELSE'S KEY\n")
        unrev, logs, sealed = b.look()
        check(("changed", "dropbear_ecdsa_host_key") in unrev and not any(ADOPT_LOG in l for l in logs),
              t + "a later change of the host key is reported - the note was good for one pass", (unrev, logs))
    finally:
        b.close()
    # 3. the same replacement without the note: reported in full
    b = Box(shell)
    try:
        b.rekey(note=False)
        unrev, logs, sealed = b.look()
        check(unrev == [("changed", "dropbear_ecdsa_host_key")] and not any(ADOPT_LOG in l for l in logs),
              t + "without the note the same replacement is reported as a changed host key", (unrev, logs))
    finally:
        b.close()
    # 4. another file changed in the same pass: only the key files are adopted
    b = Box(shell)
    try:
        b.rekey()
        b.put(os.path.join(b.sshd, "authorized_keys"), "ssh-ed25519 AAAA admin\nssh-ed25519 BBBB someone\n")
        b.put(os.path.join(b.sshd, "dropbear_rsa_host_key"), "RSA KEY SWAPPED\n")
        unrev, logs, sealed = b.look()
        check(sorted(unrev) == [("changed", "authorized_keys"), ("changed", "dropbear_rsa_host_key")] and any(ADOPT_LOG in l for l in logs),
              t + "a login key added and another host key swapped in the same pass are still reported", (unrev, logs))
    finally:
        b.close()
    # 5. a public-key file beside the key is deleted with it (rc/ssh.c): adopted with the rest
    b = Box(shell, accept=False)
    try:
        b.put(b.key + ".pub", "ecdsa-sha2-nistp256 AAAA old\n", 0o644)
        b.run()
        shutil.copyfile(os.path.join(b.tmpd, "review.inv"), b.base)
        b.setnv(SEALNV, "%s %d test" % (fingerprint(open(b.base, "rb").read(), b""), int(time.time())))
        if os.path.exists(b.logf): os.unlink(b.logf)
        b.rekey()
        unrev, logs, sealed = b.look()
        check(unrev == [] and any(ADOPT_LOG in l for l in logs) and sealed and (b.key + ".pub") not in open(b.base).read(),
              t + "a public-key file deleted with the key is adopted with it (a removed file and a changed one)", (unrev, logs, sealed))
    finally:
        b.close()
    # 5b. a router that ran a test image: the baseline holds the key AND the copies set aside. The next image deletes
    # the copies and replaces the key once more - all of it adopted; without the note all of it is reported.
    for note in (True, False):
        b = Box(shell, accept=False)
        try:
            b.put(b.key + ".pre-fix", "THE FIRST OLD KEY\n")
            b.put(b.key + ".pub.pre-fix", "ecdsa-sha2-nistp256 AAAA old\n", 0o644)
            b.run()
            shutil.copyfile(os.path.join(b.tmpd, "review.inv"), b.base)
            b.setnv(SEALNV, "%s %d test" % (fingerprint(open(b.base, "rb").read(), b""), int(time.time())))
            if os.path.exists(b.logf): os.unlink(b.logf)
            b.rekey(note=note)
            unrev, logs, sealed = b.look()
            if note:
                base = open(b.base).read()
                check(unrev == [] and any(ADOPT_LOG in l for l in logs) and sealed and ".pre-fix" not in base and base.count(b.key + "\t") == 1,
                      t + "after a test image: the deleted set-aside copies and the new key are adopted, the baseline no longer lists the copies",
                      (unrev, logs, sealed))
            else:
                check(sorted(unrev) == [("changed", "dropbear_ecdsa_host_key"), ("removed", "dropbear_ecdsa_host_key.pre-fix"),
                                        ("removed", "dropbear_ecdsa_host_key.pub.pre-fix")] and not any(ADOPT_LOG in l for l in logs),
                      t + "after a test image, without the note: the same three differences are reported", (unrev, logs))
        finally:
            b.close()
    # 6. a note with nothing to adopt: it goes, nothing is logged
    b = Box(shell)
    try:
        b.put(os.path.join(b.sshd, NOTE), "1\n")
        unrev, logs, sealed = b.look()
        check(unrev == [] and not any(ADOPT_LOG in l for l in logs) and not b.note() and sealed,
              t + "a note with no key change behind it is removed and says nothing; the baseline and its seal are untouched",
              (unrev, logs, b.note(), sealed))
        b.put(b.key, "SWAPPED AFTERWARDS\n")
        unrev, logs, sealed = b.look()
        check(("changed", "dropbear_ecdsa_host_key") in unrev, t + "and a key change after that pass is reported", unrev)
    finally:
        b.close()
    # 7. a note that is a link is not a note
    b = Box(shell)
    try:
        b.rekey(note=False)
        os.symlink(b.key, os.path.join(b.sshd, NOTE))
        unrev, logs, sealed = b.look()
        check(("changed", "dropbear_ecdsa_host_key") in unrev and not any(ADOPT_LOG in l for l in logs) and b.note(),
              t + "a link in the note's place adopts nothing and is left where it is", (unrev, logs, b.note()))
    finally:
        b.close()
    # 8. no accepted baseline: nothing is adopted into one, the note still goes
    b = Box(shell, accept=False)
    try:
        b.rekey()
        unrev, logs, sealed = b.look()
        check(not any(ADOPT_LOG in l for l in logs) and not b.note() and not os.path.exists(b.base),
              t + "without an accepted baseline none is written, and the note is removed all the same",
              (logs, b.note(), os.path.exists(b.base)))
    finally:
        b.close()

scen("sh")
if BB:
    scen("ash")
else:
    print("note: no busybox on this host - the review block ran under %s only" % SH)

# ---- static: the adoption sits with the other two, after the seeds and before the settings, under the same gate
i_seed = block.find("_rv_seeds; then _rw=1; fi")
i_note = block.find("rm -f $RV_JFFS/.ssh/" + NOTE)
i_set = block.find('now watching $_an setting(s) this baseline predates')
gate = block[i_note:block.find("_rw=1", i_note)]
check(0 < i_seed < i_note < i_set and 'if [ "$_ra" = 1 ] && awk' in gate and "[ ! -L $RV_JFFS/.ssh/" + NOTE + " ]" in block[i_seed:i_note],
      "review: the note is removed first, then the adoption needs an accepted baseline in the ok state; a link is not taken")
check(gate.count('"$RV_BASE.tmp" && chmod 600 "$RV_BASE.tmp" && mv -f "$RV_BASE.tmp" "$RV_BASE"') == 1,
      "review: the baseline is replaced through a 0600 temporary file, as the other adoptions do")

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
