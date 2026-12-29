#!/usr/bin/env python3
"""Published flaws in packages, fixed 2026-12-11 (dnsmasq, dropbear, the kernel's SIP helper).

WHY THIS EXISTS. Each item has an upstream fix that will not reach these package versions by itself, so each is a
backport made here:
- CVE-2026-149676, dnsmasq 2.93 (upstream 295d5467055e): a child that validates DNSSEC over TCP writes records of
  several parts into the pipe to its parent, and its SIGALRM handler wrote one more record into the middle of them.
  The parent takes lengths and pointers from that stream. Upstream holds SIGALRM back around every record
  (pipe_hold_alarm); the handler still writes its record, between two others. Added here: the parent refuses a name
  length or a packet length larger than the buffer it reads into (REAPER-PIPE-BOUNDS).
- dnsmasq, sixteen later upstream fixes that no release carries yet: ea9bd30 (a repeated query answered from the
  stashed upstream query), bf80262 / cdbfb97 / 2463798 (TFTP), f90df6c and 5ef5406 (DNSSEC), baeb743 (poll array),
  738c049 + 10fbc39 (blockdata_read left bytes in the pipe when memory ran out), 9785e2e, 7d58e5d and 8c43e4d
  (DHCPv6), 34b9f91 (router advertisement), 035eaa2 + 1f203d2 (SOA), c936b17 (EDNS client subnet).
  Upstream 7a663fd is NOT taken: rc reads the host name a client supplied raw on purpose and cleans it itself.
- CVE-2026-146431, dropbear 2026.94 (upstream 851c0bd19f2b + 0a33465c653e): ECDSA signing took a time that told
  something about the secret of each signature. The loop now runs over the size of the modulus and the secret is
  blinded. A host key made by the old code is deleted once and a new one made (REAPER-SSH-ECDSA-REKEY; the old
  key is not kept, and a copy a test image set aside is removed: REAPER-SSH-OLDKEY-GONE, 2026-12-13).
- CVE-2026-143265, kernel 4.19 (upstream 7af52bda65c0): the SIP helper compared a "transport=" value with "TCP" /
  "UDP" over three bytes without looking at its length.

WHAT IT DOES. Pins each change in the source the build compiles, and runs on the host what can be run: a model of
the child / parent pipe with the tree's own pipe_hold_alarm() (and with an empty one, to show the model sees the
flaw); the tree's blockdata.c with memory running out; the TFTP path test; the host-key replacement through its
states; the SIP function on a value that ends at the last byte of a page.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import glob, os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
DM = os.path.join(SRC, "dnsmasq", "src") if SRC else ""
if not SRC or not os.path.isfile(os.path.join(DM, "dnsmasq.c")) or not os.path.isfile(os.path.join(SRC, "rc", "ssh.c")):
    skip("no router tree with dnsmasq/src and rc/ssh.c (argv[1] or REAPER_ROUTER_SRC)")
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
def run(cmd, timeout=30, **kw):
    try:
        return subprocess.run(cmd, capture_output=True, timeout=timeout, **kw)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, b"TIMEOUT", b"TIMEOUT")
def order(text, *marks):
    """every mark is in text and they stand in this order"""
    pos = -1
    for m in marks:
        pos = text.find(m, pos + 1)
        if pos < 0:
            return False
    return True

# ---------------------------------------------------------------------------------------------- dnsmasq: the pipe
FUNC = re.compile(r"^[A-Za-z_][^\n;{}()]*?\b([A-Za-z_]\w*)\s*\([^;{}]*?\)\s*\n\{", re.M)
def functions(text):
    """-> [(name, start, end)] of the functions of a dnsmasq source file (header at column 0, '{' on its own line)"""
    out = []
    for m in FUNC.finditer(text):
        e = text.find("\n}", m.end())
        out.append((m.group(1), m.start(), e if e > 0 else len(text)))
    return out
def func_at(funcs, pos):
    for name, a, b in funcs:
        if a <= pos <= b:
            return name, a, b
    return None, 0, 0
def held(body, pos):
    """is this place of a function body between a pipe_hold_alarm(1) and the pipe_hold_alarm(0) after it"""
    calls = [(m.start(), m.group(1)) for m in re.finditer(r"pipe_hold_alarm\(([01])\)", body)]
    before = [c for c in calls if c[0] < pos]
    after = [c for c in calls if c[0] > pos]
    return bool(before) and before[-1][1] == "1" and bool(after) and after[0][1] == "0"

files = {os.path.basename(f): rd(f) for f in sorted(glob.glob(os.path.join(DM, "*.c")))}
funcs = {f: functions(t) for f, t in files.items()}
dmc, cache, rfc1035 = files.get("dnsmasq.c", ""), files.get("cache.c", ""), files.get("rfc1035.c", "")

helper = cut(dmc, "void pipe_hold_alarm(int hold)\n{")
check("CVE-2026-149676: pipe_hold_alarm() is in dnsmasq.c and blocks / unblocks SIGALRM, nothing else",
      "sigaddset(&set, SIGALRM);" in helper and "sigprocmask(hold ? SIG_BLOCK : SIG_UNBLOCK, &set, NULL);" in helper
      and helper.count("sigaddset(") == 1 and "void pipe_hold_alarm(int hold);" in rd(DM, "dnsmasq.h"), helper)

# the census: every place that names the pipe is a test, an assignment, a close or a write; the writers are known
writers, unknown, unheld = {}, [], []
for f, t in files.items():
    for m in re.finditer(r"pipe_to_parent", t):
        ls, le = t.rfind("\n", 0, m.start()) + 1, t.find(";", m.start())
        stmt = t[ls:le]
        name, a, b = func_at(funcs[f], m.start())
        if re.search(r"pipe_to_parent\s*[!=]=\s*-1", stmt) or re.search(r"pipe_to_parent\s*=[^=]", stmt) or "close(daemon->pipe_to_parent)" in stmt:
            continue
        if (re.search(r"read_write\(daemon->pipe_to_parent,", stmt) and "RW_WRITE" in stmt) or \
           re.search(r"blockdata_write\([^;]*,\s*daemon->pipe_to_parent\)", stmt):
            writers.setdefault(name, []).append((f, m.start() - a, t[a:b]))
            continue
        unknown.append("%s:%s: %s" % (f, name, stmt.strip()[:80]))
check("pipe census: every use of the pipe to the parent is a test, an assignment, a close or a write this test knows",
      not unknown and len(writers) > 0, unknown)
WRITERS = ["cache_end_insert", "cache_send_ipset", "cache_update_hwm", "sig_handler", "swap_to_tcp"]
check("pipe census: the functions that write into the pipe are exactly the five the fix covers "
      "(a new writer must be listed here AND held)", sorted(writers) == WRITERS, sorted(str(w) for w in writers))
for name in ("cache_end_insert", "swap_to_tcp"):
    w = writers.get(name, [])
    bad = [rel for f, rel, body in w if not held(body, rel)]
    check("CVE-2026-149676: every write of %s() stands between hold(1) and hold(0) (%d writes)" % (name, len(w)),
          len(w) >= 5 and not bad, bad)
for name, want in (("cache_update_hwm", 2), ("cache_send_ipset", 2)):
    sites = []
    for f, t in files.items():
        for m in re.finditer(r"\b%s\(" % name, t):
            fn, a, b = func_at(funcs[f], m.start())
            if fn and fn != name:
                sites.append((f, fn, held(t[a:b], m.start() - a)))
    check("CVE-2026-149676: %s() writes a whole record and each of its %d callers holds the alarm around the call" % (name, want),
          name in writers and len(sites) == want and all(s[2] for s in sites)
          and "pipe_hold_alarm" not in (writers.get(name) or [("", 0, "pipe_hold_alarm")])[0][2], sites)
nest = []
for f, t in files.items():
    for name, a, b in funcs[f]:
        seq = "".join(re.findall(r"pipe_hold_alarm\(([01])\)", t[a:b]))
        if seq and name != "pipe_hold_alarm" and not re.fullmatch(r"(10)+", seq):
            nest.append("%s:%s:%s" % (f, name, seq))
check("CVE-2026-149676: no hold is nested and none is left on (in every function: hold, release, hold, release)",
      not nest and sum(t.count("pipe_hold_alarm(1)") for t in files.values()) == 5, nest)
h = (writers.get("sig_handler") or [("", 0, "")])[0][2]
check("CVE-2026-149676: the handler is as upstream's fix leaves it - it writes its one record and exits, and holds nothing",
      order(h, "if (sig == SIGALRM)", "unsigned char op = PIPE_OP_KILLED;", "read_write(daemon->pipe_to_parent, &op, sizeof(op), RW_WRITE);",
            "sizeof(daemon->forward_to_tcp->uid), RW_WRITE);", "_exit(0);") and "pipe_hold_alarm" not in h
      and len(writers.get("sig_handler", [])) == 6, len(writers.get("sig_handler", [])))
cei = cut(cache, "void cache_end_insert(void)\n{")
check("CVE-2026-149676: cache_end_insert() - hold, the INSERT byte, the records, the -1 end mark, release; one hold",
      order(cei, "unsigned char op = PIPE_OP_INSERT;", "pipe_hold_alarm(1);", "read_write(daemon->pipe_to_parent, &op, sizeof(op), RW_WRITE);",
            "ssize_t m = -1;", "read_write(daemon->pipe_to_parent, (unsigned char *)&m, sizeof(m), RW_WRITE);", "pipe_hold_alarm(0);")
      and cei.count("pipe_hold_alarm(1)") == 1 and cei.count("pipe_hold_alarm(0)") == 1)
stt = (writers.get("swap_to_tcp") or [("", 0, "")])[0][2]
check("CVE-2026-149676: swap_to_tcp() - hold, the RESULT record, the counters, close the pipe, forget the query, release, "
      "and only then the log is flushed",
      order(stt, "unsigned char op = PIPE_OP_RESULT;", "pipe_hold_alarm(1);", "read_write(daemon->pipe_to_parent, &op, sizeof(op), RW_WRITE);",
            "cache_update_hwm();", "close(daemon->pipe_to_parent);", "daemon->forward_to_tcp = NULL;", "pipe_hold_alarm(0);", "flush_log();", "_exit(0);"))
check("CVE-2026-149676: the plain TCP child holds the alarm around its one record too",
      order(norm(dmc), "pipe_hold_alarm(1); cache_update_hwm(); /* Sneak out possibly updated crypto HWM values. */ pipe_hold_alarm(0);",
            "close(daemon->pipe_to_parent);"))
check("CVE-2026-149676: both set-update records of rfc1035.c are sent under a hold",
      norm(rfc1035).count("{ pipe_hold_alarm(1); cache_send_ipset(PIPE_OP_IPSET, ipsets, flags, &addr); pipe_hold_alarm(0); }") == 1
      and norm(rfc1035).count("{ pipe_hold_alarm(1); cache_send_ipset(PIPE_OP_NFTSET, nftsets, flags, &addr); pipe_hold_alarm(0); }") == 1)

# the parent's two bounds
cri = cut(cache, "int cache_recv_insert(time_t now, int fd)\n{")
check("REAPER-PIPE-BOUNDS: the parent refuses a name length outside 0..MAXDNAMESTR before it reads the name",
      order(norm(cri), "if (m == -1)", "if (m < 0 || m > MAXDNAMESTR) return 0;", "read_write(fd, (unsigned char *)daemon->namebuff, m, RW_READ)"))
check("REAPER-PIPE-BOUNDS: and that bound is the buffer's (namebuff is MAXDNAMESTR+1 bytes)",
      "daemon->namebuff = safe_malloc(MAXDNAMESTR+1);" in files.get("option.c", ""))
n_pkt = norm(cri).count("ret_len > (size_t)daemon->packet_buff_sz ||")
check("REAPER-PIPE-BOUNDS: the parent refuses a packet length larger than its packet buffer before every read into it",
      n_pkt >= 1 and n_pkt == norm(cri).count("read_write(fd, (unsigned char *)daemon->packet, ret_len, RW_READ)")
      and re.search(r"ret_len > \(size_t\)daemon->packet_buff_sz \|\|[^;]*?!read_write\(fd, \(unsigned char \*\)daemon->packet, ret_len, RW_READ\)", cri, re.S) is not None
      and "daemon->packet = safe_malloc(daemon->packet_buff_sz);" in dmc, n_pkt)

# ---------------------------------------------------------------------------------------------- dnsmasq: the later fixes
fwd = norm(files.get("forward.c", ""))
RETR = "blockdata_retrieve(forward->stash, forward->stash_len, (void *)header); plen = forward->stash_len;"
i_id = fwd.find("unsigned short id = ntohs(header->id);")
i_for = fwd.find("for (src = &forward->frec_src; src; src = src->next)", i_id)
i_old = fwd.find("old_src = 1;", i_for)
i_else = fwd.find("} else {", i_old)
i_new = fwd.find("new instance is on daemon->namebuff. */", i_else)
i_ext = fwd.find("if (extract_name(header, forward->stash_len, NULL, daemon->workspacename", i_new)
check("ea9bd30: forward.c takes the stashed query back only for the source that repeats (not before the search for it)",
      0 < i_id < i_for < i_old < i_else and "blockdata_retrieve" not in fwd[i_id:i_for] and RETR in fwd[i_old:i_else], (i_id, i_for, i_old, i_else))
check("ea9bd30: and again in the branch of a new source, before the stash is read",
      0 < i_new < i_ext and RETR in fwd[i_new:i_ext], (i_new, i_ext))
tftp = norm(files.get("tftp.c", ""))
check("bf80262: tftp.c drops an abandoned transfer (free_transfer) and always allocates a new one",
      "*up = transfer->next; free_transfer(transfer); break;" in tftp and "if (tftp_cnt >= daemon->tftp_max) return;" in tftp
      and "if (!(transfer = whine_malloc(sizeof(struct tftp_transfer)))) return;" in tftp and "if (!transfer &&" not in tftp)
ft = norm(cut(files.get("tftp.c", ""), "static void free_transfer(struct tftp_transfer *transfer)\n{"))
check("cdbfb97: free_transfer() forgets a cached pointer to the transfer it frees",
      order(ft, "if (daemon->srv_save == transfer) daemon->srv_save = NULL;", "free(transfer);"))
check("2463798: the TFTP path test looks at every '/..' of the name",
      'char *suspect = namebuff;' in tftp and 'while ((suspect = strstr(suspect, "/.."))) { if (suspect[3] == \'/\' || suspect[3] == 0) goto perm; suspect += 3; }' in tftp)
dnssec = files.get("dnssec.c", "")
zs = norm(cut(dnssec, "static int zone_status(char *name, int class, char *keyname, time_t now)\n{"))
check("f90df6c: zone_status() stops at name_start <= 1 (it read before the name buffer)",
      "if (name_start <= 1) break;" in zs and "if (name_start == 0)" not in zs)
ns = norm(cut(dnssec, "static int prove_non_existence_nsec("))
check("5ef5406: an NSEC record whose next name runs past its length is a bad packet",
      "if (!extract_name(header, plen, &p, workspace2, EXTR_NAME_EXTRACT, 0) || (p - psave > rdlen)) return DNSSEC_FAIL_BADPACKET;" in ns)
poll = norm(files.get("poll.c", ""))
check("baeb743: poll_listen() keeps its array size until the larger array exists",
      order(poll, "nfds_t newsize = (arrsize == 0) ? 64 : arrsize * 2;", "whine_realloc(pollfds, newsize * sizeof(struct pollfd))",
            "pollfds = new;", "arrsize = newsize;") and "arrsize = (arrsize == 0) ? 64 : arrsize * 2;" not in poll)
blk = files.get("blockdata.c", "")
check("738c049: blockdata.c keeps one block to fall back on, so a read always takes its bytes off the stream",
      "static struct blockdata *keyblock_free, *fallback;" in blk and order(norm(blk), "if (!(fallback = new_block()))",
      'die(_("Blockdata init: no memory"), NULL, EC_MISC);', "fail = 1; block = fallback;"))
check("738c049: cache.c goes on draining the pipe when a record's data could not be stored",
      "if (flags & F_RR) { if (!(flags & F_NEG) && (flags & F_KEYTAG) && !(block = addr.rrblock.rrdata = blockdata_read(fd, addr.rrblock.datalen))) continue; }" in norm(cache))
check("10fbc39: a zero length still gives one empty block (the repair of 738c049 - both or neither)",
      "if (len == 0) return new_block();" in norm(cut(blk, "static struct blockdata *blockdata_alloc_real(int fd, char *data, size_t len)\n{")))
r6 = files.get("rfc3315.c", "")
ru = norm(cut(r6, "int relay_upstream6(int iface_index, ssize_t sz,"))
check("9785e2e: relay_upstream6() finds the header again after the options were added (CVE-2026-133730)",
      order(ru, "put_opt6(inbuff, sz); end_opt6(o);", "header = daemon->outpacket.iov_base;", "for (; relay; relay = relay->next)"))
check("7d58e5d: a DHCPv6 vendor / user class tag is linked at most once (three places, none with the reversed test)",
      r6.count("vendor->netid.next == &vendor->netid") == 3 and "vendor->netid.next != &vendor->netid" not in r6)
check("8c43e4d: a DHCPv6 relay message with more than one enclosed message is dropped",
      "for (i = 0, opt = opt6_first(opts, end); opt; opt = opt6_next(opt, end)) if (opt6_type(opt) == OPTION6_RELAY_MSG && ++i > 1) return 0;" in norm(r6))
radv = norm(files.get("radv.c", ""))
check("34b9f91: radv.c finds the advertisement header again before each of its two late writes",
      radv.count("ra = daemon->outpacket.iov_base;") == 2
      and order(radv, "ra = daemon->outpacket.iov_base;", "ra->lifetime = htons(0);", "ra = daemon->outpacket.iov_base;", "ra->flags |= 0x80;"))
soa = norm(cut(rfc1035, "static int find_soa("))
check("035eaa2: find_soa() keeps the two names of an SOA inside the record's length",
      "if (!extract_name(header, qlen, &p, daemon->workspacename, EXTR_NAME_EXTRACT, 0) || (p - psave > rdlen))" in soa)
check("1f203d2: and its five numbers too", "if (!CHECK_LEN(header, p, qlen, 20) || (p - psave + 20 > rdlen))" in soa)
edns = norm(files.get("edns0.c", ""))
check("c936b17: check_source() tests the option's length before it reads its fourth byte",
      order(edns, "if (len != calc_len) return 0; opt.scope_netmask = p[3]; if (memcmp(p, &opt, len) != 0) return 0;",
            "else if (len >= 3 && ((struct subnet_opt *)p)->source_netmask != 0)"))
check("NOT taken, on purpose (upstream 7a663fd): the host name a DHCP client supplied still reaches the lease script as sent",
      "add_extradata_opt(lease, option_find(mess, sz, OPTION_HOSTNAME, 1));" in files.get("rfc2131.c", ""))

# ---------------------------------------------------------------------------------------------- dropbear
DB = os.path.join(SRC, "dropbear")
mul = rd(DB, "libtomcrypt", "src", "pk", "ecc", "ltc_ecc_mulmod_timing.c")
check("CVE-2026-146431: ltc_ecc_mulmod() starts at the top digit of the modulus, not of the secret",
      "digidx = mp_get_digit_count(modulus) - 1;" in mul and "mp_get_digit_count(k)" not in mul)
check("CVE-2026-146431: that file is the one compiled (LTC_ECC_TIMING_RESISTANT is still defined)",
      re.search(r"^\s*#define LTC_ECC_TIMING_RESISTANT\b", rd(DB, "libtomcrypt", "src", "headers", "tomcrypt_custom.h"), re.M) is not None
      and "#ifdef LTC_ECC_TIMING_RESISTANT" in mul)
ec = rd(DB, "src", "ecdsa.c")
sign = cut(ec, "void buf_put_ecdsa_sign(buffer *buf, const ecc_key *key, const buffer *data_buf) {")
check("CVE-2026-146431: buf_put_ecdsa_sign() makes room for the random factor and the blinded key",
      "if (ltc_init_multi(&r, &s, &p, &e, &b, &d, NULL) != CRYPT_OK) {" in sign and '#include "dbrandom.h"' in ec)
check("CVE-2026-146431: the secret of the signature is multiplied by a random factor before it is inverted",
      order(sign, "gen_random_mpint(p, b);", "ltc_mp.mulmod(R_key.k, b, p, R_key.k)", "ltc_mp.invmod(R_key.k, p, R_key.k)",
            "ltc_mp.mulmod(key->k, R_key.k, p, d)", "ltc_mp.mulmod(d, r, p, s)", "ltc_mp.mulmod(e, R_key.k, p, e)", "ltc_mp.add(e, s, s)",
            "ltc_mp.mulmod(s, b, p, s)", "ecc_free(&R_key);"))
check("CVE-2026-146431: the old order (the long-term key times r, unblinded) is gone",
      "ltc_mp.mulmod(key->k, r, p, s)" not in sign and "ltc_mp.mulmod(s, R_key.k, p, s)" not in sign)
check("CVE-2026-146431: the factor and the blinded key are wiped before they are freed",
      order(norm(sign), "if (r && s && p && e && b && d) {", "m_mp_burn(d); m_mp_burn(b);", "ltc_deinit_multi(r, s, p, e, b, d, NULL);"))

ssh = rd(SRC, "rc", "ssh.c")
chk = cut(ssh, "static void check_host_keys()\n{")
check("REAPER-SSH-ECDSA-REKEY: the helper is called before the ECDSA key is made, and the mark is written after it",
      order(chk, "reaper_ssh_ecdsa_rekey(1);", 'eval("dropbearkey", "-t", "ecdsa", "-f", "/jffs/.ssh/dropbear_ecdsa_host_key");',
            'if (!ssh_ecdsa_stuck && !reaper_ssh_ecdsa_marked() && f_exists(SSH_ECDSA_KEY) &&', 'f_write_string(SSH_ECDSA_MARK, SSH_ECDSA_GEN, 0, 0600)',
            'eval("dropbearkey", "-t", "ed25519"') and chk.count("reaper_ssh_ecdsa_rekey(1);") == 1)
check("REAPER-SSH-ECDSA-REKEY: the names are the ones dropbear and the page use; the set-aside name of the test images is one dropbear never loads",
      '#define SSH_ECDSA_KEY\t"/jffs/.ssh/dropbear_ecdsa_host_key"\n' in ssh and '#define SSH_ECDSA_OLD\t"/jffs/.ssh/dropbear_ecdsa_host_key.pre-fix"\n' in ssh
      and '#define SSH_ECDSA_MARK\t"/jffs/.ssh/.reaper_ecdsa_rekey"\n' in ssh)
# REAPER-SSH-OLDKEY-GONE (owner 2026-12-13: the old key is deleted, on every router, by itself)
rk = cut(ssh, "static void reaper_ssh_ecdsa_rekey(int making)\n{")
check("REAPER-SSH-OLDKEY-GONE: the old key is never renamed any more - it is removed, and so is a copy a test image set aside",
      "rename(" not in ssh and order(rk, "unlink(SSH_ECDSA_OLD)", "unlink(SSH_ECDSA_PUBOLD)", "unlink(SSH_ECDSA_KEY);", "unlink(SSH_ECDSA_PUB);"))
check("REAPER-SSH-OLDKEY-GONE: the mark has a generation, and only a mark of this generation leaves a key alone",
      '#define SSH_ECDSA_GEN\t"2\\n"' in ssh and "b[0] == SSH_ECDSA_GEN[0];" in ssh
      and "if (f_exists(SSH_ECDSA_KEY) && !reaper_ssh_ecdsa_marked()) {" in rk and "f_exists(SSH_ECDSA_MARK)" not in ssh)
check("REAPER-SSH-OLDKEY-GONE: with SSH switched off the old key still goes (no key is made there), before start_sshd returns",
      order(ssh[ssh.find("int start_sshd(void)"):], 'if (!nvram_get_int("sshd_enable")) {', "reaper_ssh_ecdsa_rekey(0);", "return 0;", "if (getpid() != 1) {",
            "check_host_keys();"))
check("REAPER-SSH-ECDSA-REKEY: keys in RAM (no JFFS) are not touched by it",
      order(chk, 'eval("dropbearkey", "-t", "ecdsa", "-f", "/etc/dropbear/dropbear_ecdsa_host_key");', "nojffs = 1;", "if (!nojffs) {", "reaper_ssh_ecdsa_rekey(1);"))

# ---------------------------------------------------------------------------------------------- kernel
KD = sorted(glob.glob(os.path.normpath(os.path.join(SRC, "..", "..", "src-rt-5.04behnd.*", "kernel", "linux-4.19"))))
sip = rd(KD[0], "net", "netfilter", "nf_conntrack_sip.c") if KD else ""
sipf = cut(sip, "static int ct_sip_parse_transport(struct nf_conn *ct, const char *dptr,")
if sip:
    check("CVE-2026-143265: ct_sip_parse_transport() looks at the length before each three-byte compare",
          'if (matchlen >= 3 && !strncasecmp(dptr + matchoff, "TCP", 3))' in sipf
          and 'else if (matchlen >= 3 && !strncasecmp(dptr + matchoff, "UDP", 3))' in sipf and "strlen(" not in sipf, sipf[:400])
else:
    print("note: no kernel tree next to the router source - the SIP helper checks are skipped")

# ---------------------------------------------------------------------------------------------- host runs
RACE = r'''
/* A model of the dnsmasq TCP child and its parent: the child writes records of several parts into a pipe (the shape
   of cache_end_insert), its SIGALRM handler writes one more record and exits (sig_handler), the parent parses
   strictly. Around each record the child calls pipe_hold_alarm() - the function above, which is the tree's own.
   argv[1] = children. Output: clean=<n> broken=<n> nokilled=<n> */
static int pfd = -1;
static void wr(const void *p, size_t n)
{
	const unsigned char *b = p;
	while (n) {
		ssize_t r = write(pfd, b, n);
		if (r < 0) { if (errno == EINTR) continue; _exit(2); }
		b += r; n -= r;
	}
}
#define OP_INSERT 1
#define OP_KILLED 6
#define PKT 600
static void handler(int sig)
{
	unsigned char op = OP_KILLED, pkt[PKT];
	int status = 0x51515151; ssize_t plen = PKT; void *fwd = (void *)0x42424242; int uid = 0x43434343;
	(void)sig;
	memset(pkt, 0xEE, sizeof(pkt));
	wr(&op, 1); wr(&status, sizeof(status)); wr(&plen, sizeof(plen)); wr(pkt, PKT); wr(&fwd, sizeof(fwd)); wr(&uid, sizeof(uid));
	_exit(0);
}
static void child(unsigned seed)
{
	struct itimerval it; struct sigaction sa;
	char name[64]; long ttd = 0x1111111111111111L; unsigned flags = 0x22222222; unsigned char addr[16];
	memset(name, 'a', sizeof(name)); memset(addr, 0x33, sizeof(addr));
	memset(&sa, 0, sizeof(sa)); sa.sa_handler = handler; sigaction(SIGALRM, &sa, NULL);
	srand(seed);
	memset(&it, 0, sizeof(it)); it.it_value.tv_usec = 200 + rand() % 3000; setitimer(ITIMER_REAL, &it, NULL);
	for (;;) {
		unsigned char op = OP_INSERT; ssize_t m; int k;
		pipe_hold_alarm(1);
		wr(&op, 1);
		for (k = 0; k < 4; k++) {
			m = 1 + rand() % 60;
			wr(&m, sizeof(m)); wr(name, m); wr(&ttd, sizeof(ttd)); wr(&flags, sizeof(flags)); wr(addr, sizeof(addr));
		}
		m = -1; wr(&m, sizeof(m));
		pipe_hold_alarm(0);
	}
}
static int rdn(int fd, void *p, size_t n)
{
	unsigned char *b = p;
	while (n) { ssize_t r = read(fd, b, n); if (r == 0) return 0; if (r < 0) { if (errno == EINTR) continue; return 0; } b += r; n -= r; }
	return 1;
}
/* 0 = well formed and ended with one KILLED record, 1 = the framing broke, 2 = ended without KILLED */
static int parse(int fd)
{
	for (;;) {
		unsigned char op;
		if (!rdn(fd, &op, 1)) return 2;
		if (op == OP_INSERT) {
			for (;;) {
				ssize_t m, i; char name[504]; long ttd; unsigned flags; unsigned char addr[16];
				if (!rdn(fd, &m, sizeof(m))) return 1;
				if (m == -1) break;
				if (m < 1 || m > 60) return 1;
				if (!rdn(fd, name, m) || !rdn(fd, &ttd, sizeof(ttd)) || !rdn(fd, &flags, sizeof(flags)) || !rdn(fd, addr, sizeof(addr))) return 1;
				for (i = 0; i < m; i++) if (name[i] != 'a') return 1;
				if (ttd != 0x1111111111111111L || flags != 0x22222222 || addr[0] != 0x33 || addr[15] != 0x33) return 1;
			}
		} else if (op == OP_KILLED) {
			int status, uid, i; ssize_t plen; void *fwd; unsigned char pkt[PKT], extra;
			if (!rdn(fd, &status, sizeof(status)) || !rdn(fd, &plen, sizeof(plen)) || plen != PKT || !rdn(fd, pkt, PKT) ||
			    !rdn(fd, &fwd, sizeof(fwd)) || !rdn(fd, &uid, sizeof(uid))) return 1;
			for (i = 0; i < PKT; i++) if (pkt[i] != 0xEE) return 1;
			if (status != 0x51515151 || fwd != (void *)0x42424242 || uid != 0x43434343) return 1;
			return rdn(fd, &extra, 1) ? 1 : 0;
		} else
			return 1;
	}
}
int main(int argc, char **argv)
{
	int n = argc > 1 ? atoi(argv[1]) : 100, i, res[3] = {0, 0, 0};
	signal(SIGPIPE, SIG_IGN);
	for (i = 0; i < n; i++) {
		int p[2]; pid_t c;
		if (pipe(p)) return 1;
		if ((c = fork()) == 0) { close(p[0]); pfd = p[1]; child(1000 + i); }
		close(p[1]);
		if (c < 0) return 1;
		res[parse(p[0])]++;
		close(p[0]); kill(c, SIGKILL); waitpid(c, NULL, 0);
	}
	printf("clean=%d broken=%d nokilled=%d\n", res[0], res[1], res[2]);
	return 0;
}
'''
RACE_PRE = "#define _GNU_SOURCE\n#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <signal.h>\n#include <unistd.h>\n" \
           "#include <errno.h>\n#include <sys/time.h>\n#include <sys/wait.h>\n"

BLK_H = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <syslog.h>
#include <stdint.h>
#define daemon dnsmasq_daemon	/* as the real header does: daemon() is a function of the C library */
#define KEYBLOCK_LEN 40
struct blockdata { struct blockdata *next; unsigned char key[KEYBLOCK_LEN]; };
#define RW_WRITE 0
#define RW_READ 1
#define OPT_DNSSEC_VALID 1
#define EC_MISC 5
#define _(x) x
struct daemon { int cachesize; };
extern struct daemon *daemon;
int option_bool(unsigned int opt);
void *whine_malloc(size_t size);
int read_write(int fd, unsigned char *packet, int size, int rw);
void die(char *message, char *arg1, int exit_code);
void my_syslog(int priority, const char *format, ...);
void blockdata_init(void);
void blockdata_report(void);
struct blockdata *blockdata_alloc(char *data, size_t len);
int blockdata_expand(struct blockdata *block, size_t oldlen, char *data, size_t newlen);
void *blockdata_retrieve(struct blockdata *block, size_t len, void *data);
struct blockdata *blockdata_read(int fd, size_t len);
void blockdata_write(struct blockdata *block, size_t len, int fd);
void blockdata_free(struct blockdata *blocks);
'''
BLK_MAIN = r'''
#include "dnsmasq.h"
static struct daemon d; struct daemon *daemon = &d;
static int nomem;
int option_bool(unsigned int opt) { (void)opt; return 0; }
void *whine_malloc(size_t size) { return nomem ? NULL : calloc(1, size); }
void *whine_realloc(void *ptr, size_t size) { return nomem ? NULL : realloc(ptr, size); }
void die(char *message, char *arg1, int exit_code) { (void)arg1; printf("DIE %s\n", message); exit(exit_code); }
void my_syslog(int priority, const char *format, ...) { (void)priority; (void)format; }
int read_write(int fd, unsigned char *packet, int size, int rw)
{
	while (size > 0) {
		ssize_t n = rw == RW_READ ? read(fd, packet, size) : write(fd, packet, size);
		if (n == 0) return 0;
		if (n < 0) { if (errno == EINTR) continue; return 0; }
		packet += n; size -= n;
	}
	return 1;
}
/* argv[1]: zero | round | nomem | eof */
int main(int argc, char **argv)
{
	unsigned char data[104], back[104], tail[4] = {0, 0, 0, 0};
	struct blockdata *b;
	int p[2], i;

	if (argc < 2 || pipe(p)) return 2;
	for (i = 0; i < 100; i++) data[i] = (unsigned char)(i + 1);
	memcpy(data + 100, "SENT", 4);
	blockdata_init();
	if (!strcmp(argv[1], "zero")) {
		b = blockdata_alloc(NULL, 0);
		printf("%s\n", b ? "BLOCK" : "NULL");
		if (b && blockdata_expand(b, 0, (char *)data, 100) && blockdata_retrieve(b, 100, back) && !memcmp(back, data, 100)) printf("GROWN\n");
	} else if (!strcmp(argv[1], "round")) {
		if (write(p[1], data, 104) != 104) return 2;
		b = blockdata_read(p[0], 100);
		printf("%s\n", b && blockdata_retrieve(b, 100, back) && !memcmp(back, data, 100) ? "SAME" : "DIFFERENT");
		if (read(p[0], tail, 4) == 4 && !memcmp(tail, "SENT", 4)) printf("INSTEP\n");
	} else if (!strcmp(argv[1], "nomem")) {
		nomem = 1;
		while (blockdata_alloc(NULL, 0)) ;	/* use up the blocks that are already there */
		if (write(p[1], data, 104) != 104) return 2;
		b = blockdata_read(p[0], 100);
		printf("%s\n", b ? "BLOCK" : "NULL");
		if (read(p[0], tail, 4) == 4 && !memcmp(tail, "SENT", 4)) printf("INSTEP\n"); else printf("OUTOFSTEP\n");
		/* and once more: the block to fall back on is still there for the next record */
		if (write(p[1], data, 104) != 104) return 2;
		b = blockdata_read(p[0], 100);
		if (!b && read(p[0], tail, 4) == 4 && !memcmp(tail, "SENT", 4)) printf("INSTEP2\n");
	} else {
		if (write(p[1], data, 50) != 50) return 2;
		close(p[1]);
		b = blockdata_read(p[0], 100);
		printf("%s\n", b ? "BLOCK" : "NULL");
	}
	return 0;
}
'''
TFTP_C = r'''
#include <stdio.h>
#include <string.h>
static int refused(char *namebuff)
{
	const char *prefix = "/tftp";
	if (prefix)
%s
	return 0;
perm:
	return 1;
}
int main(int argc, char **argv) { int i; for (i = 1; i < argc; i++) printf("%%d", refused(argv[i])); return 0; }
'''
SSH_PRE = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/stat.h>
#include <stdarg.h>
static char ROOT[512]; static int serial, no_mkdir, no_rename, no_unlink;
static const char *mp(const char *p) { static char b[4][1024]; static int i; i = (i + 1) & 3; snprintf(b[i], sizeof(b[i]), "%s%s", ROOT, p); return b[i]; }
static int d_exists(const char *p) { struct stat s; return stat(mp(p), &s) == 0 && S_ISDIR(s.st_mode); }
static int f_exists(const char *p) { struct stat s; return stat(mp(p), &s) == 0 && S_ISREG(s.st_mode); }
static int t_mkdir(const char *p, int m) { return no_mkdir ? -1 : mkdir(mp(p), m); }
static int t_rename(const char *x, const char *y) { char xb[1024]; if (no_rename) return -1; snprintf(xb, sizeof(xb), "%s", mp(x)); return rename(xb, mp(y)); }
static int t_unlink(const char *p) { return no_unlink ? -1 : unlink(mp(p)); }
static int f_read_string(const char *p, char *b, int max) { FILE *o = fopen(mp(p), "r"); int n; if (max > 0) b[0] = 0; if (!o) return -1; n = (int)fread(b, 1, max - 1, o); fclose(o); b[n] = 0; return n; }
static int f_write_string(const char *p, const char *s, unsigned f, unsigned m) { FILE *o = fopen(mp(p), "w"); (void)f; (void)m; if (!o) return -1; fputs(s, o); fclose(o); return 0; }
#include <syslog.h>
#define reaper_log(lvl, ...) logmessage(__VA_ARGS__)
static void logmessage(const char *t, const char *f, ...) { printf("LOG %s: %s\n", t, f); }
/* eval("dropbearkey", "-t", type, "-f", path) writes a new key file; eval("ln", "-s", ...) does nothing here */
#define eval(prog, ...) t_eval(prog, __VA_ARGS__, (char *)0)
static int t_eval(const char *prog, ...)
{
	va_list ap; const char *a[6] = {0}; int n = 0; const char *x;
	va_start(ap, prog); while (n < 6 && (x = va_arg(ap, const char *))) a[n++] = x; va_end(ap);
	if (!strcmp(prog, "dropbearkey") && n == 4) { FILE *o = fopen(mp(a[3]), "w"); if (o) { fprintf(o, "%s-key-%d\n", a[1], ++serial); fclose(o); } }
	return 0;
}
#define mkdir t_mkdir
#define rename t_rename
#define unlink t_unlink
'''
SSH_MAIN = r'''
#undef mkdir
/* argv: <root> <runs> [nomkdir|norename|nounlink] */
int main(int argc, char **argv)
{
	int i, runs;
	if (argc < 3) return 2;
	snprintf(ROOT, sizeof(ROOT), "%s", argv[1]); runs = atoi(argv[2]); serial = 100;
	no_mkdir = argc > 3 && !strcmp(argv[3], "nomkdir"); no_rename = argc > 3 && !strcmp(argv[3], "norename");
	no_unlink = argc > 3 && !strcmp(argv[3], "nounlink");
	for (i = 0; i < runs; i++) { printf("RUN %d\n", i + 1); check_host_keys(); }
	return 0;
}
'''
SIP_PRE = r'''
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <unistd.h>
#include <sys/mman.h>
#include <netinet/in.h>
typedef unsigned char u8;
struct nf_conn { u8 proto; };
static unsigned int t_off, t_len; static int t_found;
static int ct_sip_parse_param(const struct nf_conn *ct, const char *dptr, unsigned int dataoff, unsigned int datalen, const char *name,
			      unsigned int *matchoff, unsigned int *matchlen)
{ (void)ct; (void)dptr; (void)dataoff; (void)datalen; (void)name; *matchoff = t_off; *matchlen = t_len; return t_found; }
static u8 nf_ct_protonum(const struct nf_conn *ct) { return ct->proto; }
'''
SIP_MAIN = r'''
/* argv: <value or "-" for no transport= at all> <the connection's protocol: tcp|udp>. The value is put at the very end
 * of a page and the page after it cannot be read: one byte too many ends the program with a signal. */
int main(int argc, char **argv)
{
	long pg = sysconf(_SC_PAGESIZE);
	char *m;
	struct nf_conn ct;
	size_t n;
	u8 proto = 0;
	int r;

	if (argc < 3) return 2;
	m = mmap(NULL, 2 * pg, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
	if (m == MAP_FAILED || mprotect(m + pg, pg, PROT_NONE)) return 2;
	memset(m, ' ', pg);
	ct.proto = !strcmp(argv[2], "tcp") ? IPPROTO_TCP : IPPROTO_UDP;
	t_found = strcmp(argv[1], "-") != 0;
	n = t_found ? strlen(argv[1]) : 0;
	memcpy(m + pg - n, argv[1], n);
	t_off = (unsigned int)(pg - n); t_len = (unsigned int)n;
	r = ct_sip_parse_transport(&ct, m, 0, (unsigned int)pg, &proto);
	printf("%d %s\n", r, proto == IPPROTO_TCP ? "tcp" : proto == IPPROTO_UDP ? "udp" : "none");
	return 0;
}
'''

if not CC:
    print("note: no C compiler on the host - the host runs are skipped")
else:
    with tempfile.TemporaryDirectory() as td:
        def build(name, code, flags=("-O1", "-w")):
            c = os.path.join(td, name + ".c"); exe = os.path.join(td, name)
            open(c, "w", encoding="latin1", newline="\n").write(code)
            r = run([CC] + list(flags) + ["-o", exe, c], timeout=120)
            return (exe, "") if r.returncode == 0 else (None, r.stderr.decode("latin1")[-900:])

        # ------------------------------------------------------------------ the pipe model
        if helper:
            exe, err = build("race_fix", RACE_PRE + helper + RACE)
            check("pipe model: builds with the tree's own pipe_hold_alarm()", bool(exe), err)
            if exe:
                out = run([exe, "400"], timeout=50).stdout.decode("latin1").strip()
                check("pipe model, the tree's helper: 400 children, no stream broken, every one still delivers its timed-out record",
                      out == "clean=400 broken=0 nokilled=0", out)
        else:
            check("pipe model: pipe_hold_alarm() can be cut out of dnsmasq.c", False)
        exe, err = build("race_none", RACE_PRE + "void pipe_hold_alarm(int hold) { (void)hold; }\n" + RACE)
        if exe:
            out = run([exe, "400"], timeout=50).stdout.decode("latin1").strip()
            m = re.fullmatch(r"clean=(\d+) broken=(\d+) nokilled=(\d+)", out)
            check("pipe model, an empty helper (2.93 as released): streams break - the model can see the flaw",
                  m is not None and int(m.group(2)) > 0, out)

        # ------------------------------------------------------------------ blockdata.c as it is, memory running out
        bd = os.path.join(td, "bd"); os.makedirs(bd)
        shutil.copy(os.path.join(DM, "blockdata.c"), os.path.join(bd, "blockdata.c"))
        open(os.path.join(bd, "dnsmasq.h"), "w", newline="\n").write(BLK_H)
        open(os.path.join(bd, "main.c"), "w", newline="\n").write(BLK_MAIN)
        exe = os.path.join(bd, "t")
        r = run([CC, "-O1", "-w", "-I", bd, "-o", exe, os.path.join(bd, "main.c"), os.path.join(bd, "blockdata.c")], timeout=120)
        check("blockdata.c builds on the host as it is", r.returncode == 0, r.stderr.decode("latin1")[-900:])
        if r.returncode == 0:
            def bl(mode):
                return run([exe, mode], timeout=20).stdout.decode("latin1").split()
            check("10fbc39 run: a zero length gives one empty block that can be added to", bl("zero") == ["BLOCK", "GROWN"], bl("zero"))
            check("blockdata run: 100 bytes read from a stream come back the same and the stream stays in step",
                  bl("round") == ["SAME", "INSTEP"], bl("round"))
            check("738c049 run: with no memory left a read fails, yet takes its 100 bytes off the stream - the next record is "
                  "read from the right place, this time and the next", bl("nomem") == ["NULL", "INSTEP", "INSTEP2"], bl("nomem"))
            check("blockdata run: a stream that ends early is a failed read, not a wait", bl("eof") == ["NULL"], bl("eof"))

        # ------------------------------------------------------------------ the TFTP path test
        t = files.get("tftp.c", "")
        a = t.find("  if (prefix)\n    {\n      char *suspect = ")
        b = t.find("\n    }\n", a) if a >= 0 else -1
        blk_txt = t[a + len("  if (prefix)\n"):b + 7] if 0 <= a < b else ""
        exe, err = build("tftp", TFTP_C % blk_txt) if blk_txt else (None, "block not found")
        check("2463798: the path test can be cut out of tftp.c and builds", bool(exe), err)
        if exe:
            NAMES = [("/tftp/boot.img", "0"), ("/tftp/..data/boot.img", "0"), ("/tftp/a..b", "0"), ("/tftp/../etc/passwd", "1"),
                     ("/tftp/x/..", "1"), ("/tftp/..data/../../etc/passwd", "1"), ("/tftp/..a/..b/../c", "1"), ("/tftp/...", "0")]
            out = run([exe] + [n[0] for n in NAMES]).stdout.decode("latin1")
            check("2463798 run: a harmless '/..name' in front no longer hides a '/../' behind it",
                  out == "".join(n[1] for n in NAMES), dict(zip([n[0] for n in NAMES], out)))

        # ------------------------------------------------------------------ the host key, through its states
        a = ssh.find("#define SSH_ECDSA_KEY")
        if a < 0:
            a = ssh.find("static void check_host_keys()")
        b = ssh.find("int start_sshd(void)")
        exe, err = build("rekey", SSH_PRE + ssh[a:b] + SSH_MAIN, ("-O1", "-Wall", "-Wno-unused-function")) if 0 <= a < b else (None, "markers not found")
        check("REAPER-SSH-ECDSA-REKEY: check_host_keys() and its helper build on the host", bool(exe), err)
        if exe:
            K = "jffs/.ssh/dropbear_ecdsa_host_key"; OLD = K + ".pre-fix"; MARK = "jffs/.ssh/.reaper_ecdsa_rekey"
            RSA = "jffs/.ssh/dropbear_rsa_host_key"; ED = "jffs/.ssh/dropbear_ed25519_host_key"; RAM = "etc/dropbear/dropbear_ecdsa_host_key"
            LOGLINE = "ECDSA host key replaced once (signing fix)"
            PUB = K + ".pub"; PUBOLD = K + ".pub.pre-fix"; NOTE = "jffs/.ssh/.reaper_ecdsa_adopt"
            LOG2 = "the old ECDSA host key that an earlier build had set aside was deleted"
            nroot = [0]
            def state(name, given, want, runs=1, mode="", jffs=True):
                nroot[0] += 1
                root = os.path.join(td, "root%d" % nroot[0])
                os.makedirs(os.path.join(root, "etc", "dropbear"))
                if jffs:
                    os.makedirs(os.path.join(root, "jffs", ".ssh"))
                else:
                    os.makedirs(os.path.join(root, "jffs"))
                for f, txt in given.items():
                    open(os.path.join(root, f), "w").write(txt)
                out = run([exe, root + "/", str(runs)] + ([mode] if mode else [])).stdout.decode("latin1")
                got = {}
                for f in (K, OLD, MARK, RSA, ED, RAM, PUB, PUBOLD, NOTE):
                    p = os.path.join(root, f)
                    got[f] = open(p).read().strip() if os.path.isfile(p) else None
                got["logs"] = [seg.count(LOGLINE) for seg in out.split("RUN ")[1:]]
                got["logs2"] = [seg.count(LOG2) for seg in out.split("RUN ")[1:]]
                ok = all((v(got.get(k)) if callable(v) else got.get(k) == v) for k, v in want.items())
                check("host key: " + name, ok, got)
            new = lambda v: v is not None and v.startswith("ecdsa-key-")
            there = lambda v: v is not None
            # 2026-12-13 (owner: the old key is deleted, by itself, on every router): nothing is set aside any more.
            state("a key from before the fix, no mark - deleted, a new key made, the mark written, the review note left, one log line, RSA and Ed25519 untouched",
                  {K: "OLDKEY", RSA: "RSA", ED: "ED"}, {K: new, OLD: None, MARK: "2", NOTE: there, "logs": [1], RSA: "RSA", ED: "ED"})
            state("the same, and then two more starts - the new key stays, nothing more is logged (once means once)",
                  {K: "OLDKEY", RSA: "RSA", ED: "ED"}, {K: "ecdsa-key-101", OLD: None, MARK: "2", "logs": [1, 0, 0]}, runs=3)
            state("the mark of this generation is there - the key is left alone, nothing logged, no note",
                  {K: "NEWKEY", MARK: "2"}, {K: "NEWKEY", MARK: "2", NOTE: None, "logs": [0], "logs2": [0]})
            state("a test image's mark (generation 1) and the copies it set aside - the key under it is replaced once more, the copies are deleted",
                  {K: "HALFFIX", MARK: "1", OLD: "OLDKEY", PUBOLD: "OLDPUB"},
                  {K: new, OLD: None, PUBOLD: None, MARK: "2", NOTE: there, "logs": [1, 0]}, runs=2)
            state("a new router (no key, no mark) - keys are made, the mark is written, nothing logged, no note",
                  {}, {K: new, OLD: None, MARK: "2", RSA: there, ED: there, NOTE: None, "logs": [0]})
            state("power lost after the old key went (a stale mark, no key) - a key is made, the mark brought up to date, nothing logged",
                  {MARK: "1"}, {K: new, MARK: "2", "logs": [0]})
            state("power lost before the mark - the key in place is replaced once more",
                  {K: "SECOND"}, {K: new, MARK: "2", "logs": [1]})
            state("a set-aside copy beside a key of this generation - the copy is deleted, the key stays, its own log line, the note left",
                  {K: "NEWKEY", MARK: "2", OLD: "OLDKEY", PUBOLD: "OLDPUB"},
                  {K: "NEWKEY", OLD: None, PUBOLD: None, NOTE: there, "logs": [0], "logs2": [1]})
            state("the key cannot be removed - it stays and gets no mark, and nothing says it was replaced: no log line, no note",
                  {K: "OLDKEY"}, {K: "OLDKEY", MARK: None, NOTE: None, "logs": [0]}, mode="nounlink")
            # 2026-12-11 (seen on a router): the public-key file beside the old key named the OLD key after the
            # replacement. dropbearkey writes <file>.pub for a new key but never over one that is there (O_EXCL), so
            # the old one is deleted with the old key and the new key gets its own (seen on a router, 2026-12-13).
            state("a public-key file beside the old key is deleted with it, so no file names a key the router no longer presents",
                  {K: "OLDKEY", PUB: "OLDPUB"}, {K: new, OLD: None, PUB: None, PUBOLD: None, "logs": [1]})
            state("with no public-key file nothing about one is made up", {K: "OLDKEY"}, {K: new, PUB: None, PUBOLD: None, "logs": [1]})
            state("JFFS cannot be written - keys are made in RAM, nothing is deleted, marked or logged about a replacement",
                  {}, {RAM: new, K: None, OLD: None, MARK: None, "logs": [0]}, mode="nomkdir", jffs=False)

        # ------------------------------------------------------------------ the SIP function at the end of a page
        if sipf:
            exe, err = build("sip", SIP_PRE + sipf + SIP_MAIN)
            check("CVE-2026-143265: ct_sip_parse_transport() can be cut out and builds on the host", bool(exe), err)
            if exe:
                def sp(val, proto):
                    r = run([exe, val, proto])
                    return r.stdout.decode("latin1").strip() if r.returncode == 0 else "signal/exit %d" % r.returncode
                got = [sp(v, "tcp") for v in ("T", "TC", "U", "UD", "t")]
                check("CVE-2026-143265 run: a value of one or two bytes at the very end of the data is refused without a read past it",
                      got == ["0 none"] * 5, got)
                got = [sp("TCP", "tcp"), sp("tcp", "tcp"), sp("UDP", "udp"), sp("udp;x", "udp"), sp("TCP", "udp"), sp("TLS", "tcp"), sp("-", "udp")]
                check("CVE-2026-143265 run: TCP and UDP are still recognised in either case, another transport is refused, "
                      "no transport means the connection's own", got == ["1 tcp", "1 tcp", "1 udp", "1 udp", "0 tcp", "0 none", "1 udp"], got)

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
