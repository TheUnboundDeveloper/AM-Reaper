#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Post-quantum key exchange where the firmware's own services can use it (2026-12-06, owner request).

WHY THIS EXISTS. The image ships OpenSSL 3.5 (ML-KEM, the hybrid X25519MLKEM768), and SSH, OpenVPN and the encrypted
DNS services already used it. Four things did not, or did not say so:
  1. REAPER-PQ-HTTPS   mssl.c pinned the web interface's key exchange to ONE curve (P-256): a browser offering the
                       hybrid was answered with classic P-256. From OpenSSL 3.5 the list is named, hybrid first.
  2. REAPER-PQ-DIAG    reaper_diag had no section that says what is built in and what is switched on (new 14i).
  3. REAPER-PQ-WGPSK   WireGuard has no post-quantum key exchange; its pre-shared key is the protection. A server
                       that was never set up now starts with the switch on (an existing setup is never changed), and
                       both VPN pages say what the key is for.
  4. REAPER-PQ-IPSEC   strongSwan 6 can add ML-KEM to IKEv2 (RFC 9370) but rc wrote classic proposals only. New
                       setting ipsec_pqc (2 = the two servers only since 2027-01-01, a switch on the page): two proposals with ML-KEM in front
                       of the ones a profile has, IKEv2 only.

WHAT IT DOES. Reads the sources for the four changes, compiles the IPsec helper cut out of rc_ipsec.c and runs it,
runs diag section 14i under sh (and busybox ash) against stand-in commands for five cases, and checks the three new
texts in all 25 language packs.

Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC)."""
import os, re, shutil, subprocess, sys, tempfile, time

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isdir(os.path.join(SRC, "rc")):
    print("SKIP: no router source tree (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)"); sys.exit(77)

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + ((" - " + str(detail)[:700]) if detail else ""))
def rd(rel):
    with open(os.path.join(SRC, rel), encoding="utf-8", errors="replace") as f:
        return f.read()

# ------------------------------------------------------------------ 1. the web interface
ms = rd("mssl/mssl.c")
a = ms.find("#if OPENSSL_VERSION_NUMBER >= 0x30500000L\n#define MSSL_GROUPS_SERVER")
b = ms.find("#else", a); c = ms.find("#endif\t/* REAPER-PQ-HTTPS", b)
check("mssl: from OpenSSL 3.5 the key exchange list is named, the hybrid first, classic groups after it",
      0 < a < b < c and '#define MSSL_GROUPS_SERVER "X25519MLKEM768:X25519:secp256r1:secp384r1"' in ms[a:b]
      and "SSL_CTX_set1_groups_list(ctx, server ? MSSL_GROUPS_SERVER : MSSL_GROUPS_CLIENT)" in ms[a:b])
check("mssl: as a client it sends a key share for the hybrid AND for X25519 (no extra round trip with an older server)",
      '#define MSSL_GROUPS_CLIENT "*X25519MLKEM768:*X25519:secp256r1:secp384r1"' in ms[a:b])
check("mssl: the one-curve pin exists only for a library older than 3.5",
      ms.count("SSL_CTX_set_tmp_ecdh(ctx, ecdh);") == 1 and b < ms.find("SSL_CTX_set_tmp_ecdh(ctx, ecdh);") < c)
check("mssl: a refused list leaves the library's defaults in force (never fatal, never the pin)",
      "the TLS library's defaults stay in use" in ms[a:b] and "return 0" not in ms[a:b])

# ------------------------------------------------------------------ 4. IPsec (before the diag: it is the C part)
ri, df = rd("rc/rc_ipsec.c"), rd("shared/defaults.c")
check("defaults: ipsec_pqc exists; 2 = the two servers of the VPN Server page only (2027-01-01, was 0)", re.search(r'\{ "ipsec_pqc",\s*"2", CKN_STR1,', df) is not None)
ha, hb = ri.find("#define RC_IPSEC_PQ_IKE"), ri.find("void ipsec_conf_phase1_set(FILE *fp")
check("rc_ipsec: the helper sits before the two writers", 0 < ha < hb)
check("rc_ipsec: both ike= writers go through it, and only they",
      ri.count("rc_ipsec_pq_ike(") == 3 and 'fprintf(fp, "  ike=%s%s!\\n", rc_ipsec_pq_ike(prof[prof_type][prof_idx].ike, 0),' in ri
      and 'fprintf(fp, "  ike=%s%s%s%s%s!\\n", rc_ipsec_pq_ike(ike, server),' in ri)
gcc = shutil.which("gcc") or shutil.which("cc")
if gcc and 0 < ha < hb:
    with tempfile.TemporaryDirectory() as td:
        src = ('#include <stdio.h>\n#include <string.h>\nenum { IKE_TYPE_V1 = 1, IKE_TYPE_V2 = 2 };\nstatic int NV;\n'
               'static int nvram_get_int(const char *k) { return strcmp(k, "ipsec_pqc") ? 7 : NV; }\n' + ri[ha:hb] +
               'int main(void) { NV = 1; printf("%s|%s|", rc_ipsec_pq_ike(IKE_TYPE_V2, 0), rc_ipsec_pq_ike(IKE_TYPE_V1, 1));'
               ' NV = 0; printf("%s|", rc_ipsec_pq_ike(IKE_TYPE_V2, 1)); NV = 3; printf("%s|", rc_ipsec_pq_ike(IKE_TYPE_V2, 1));'
               ' NV = 2; printf("%s|%s|%s|", rc_ipsec_pq_ike(IKE_TYPE_V2, 0), rc_ipsec_pq_ike(IKE_TYPE_V1, 1), rc_ipsec_pq_ike(IKE_TYPE_V2, 1));'
               ' NV = 1; printf("%s\\n", rc_ipsec_pq_ike(IKE_TYPE_V2, 1)); return 0; }\n')
        open(os.path.join(td, "t.c"), "w").write(src)
        r = subprocess.run([gcc, "-Wall", "-Werror", "-Darm=1", "-o", os.path.join(td, "t"), os.path.join(td, "t.c")], capture_output=True, text=True)
        check("rc_ipsec: the helper compiles without a warning", r.returncode == 0, r.stderr[:500])
        if r.returncode == 0:
            out = subprocess.run([os.path.join(td, "t")], capture_output=True, text=True).stdout.strip().split("|")
            props = [p for p in out[0].split(",") if p]
            check("rc_ipsec: IKEv2 with the switch on gets two proposals, each ending in a comma for the ones that follow",
                  len(props) == 2 and out[0].endswith(","), out)
            check("rc_ipsec: one AEAD proposal and one with a separate integrity algorithm (strongSwan mixes neither)",
                  len(props) == 2 and "gcm16" in props[0] and "prfsha" in props[0] and "gcm" not in props[1] and "-sha256-" in props[1], props)
            check("rc_ipsec: both carry ML-KEM as the ADDITIONAL exchange beside a classic one, never instead of it",
                  all(re.search(r"-(x25519|ecp\d+)-.*ke1_mlkem768", p) and "ke1_mlkem1024" in p and not re.search(r"(^|-)mlkem", p.replace("ke1_mlkem", "")) for p in props), props)
            check("rc_ipsec: IKEv1, the switch off, or any other value: nothing is added", out[1:4] == ["", "", ""], out)
            check("rc_ipsec: the value 2 (the default) adds them for a server only - not for an outgoing profile, not for IKEv1; 1 adds them for both",
                  len(out) == 8 and out[4:6] == ["", ""] and out[6] == out[0] and out[7] == out[0], out)
            check("rc_ipsec: the words are the ones strongSwan's proposal parser knows (ke1_ prefix, mlkem768 / mlkem1024)",
                  all(w in rd("strongswan/src/libstrongswan/crypto/proposal/proposal_keywords_static.txt") for w in ("mlkem768,", "mlkem1024,", "x25519,", "aes256gcm16,", "prfsha384,"))
                  and 'sprintf(ake_prefix, "KE%d_"' in rd("strongswan/src/libstrongswan/crypto/proposal/proposal.c"))
else:
    check("rc_ipsec: a C compiler to run the helper with", False, "no gcc")
check("strongSwan: the openssl plugin carries its ML-KEM source (built when the library is 3.5 or newer)",
      "openssl_kem.c" in rd("strongswan/src/libstrongswan/plugins/openssl/Makefile.am"))

# ------------------------------------------------------------------ 3 + 4. the pages
sv, cl = rd("www/Reaper_VPNServer.asp"), rd("www/Reaper_VPNClient.asp")
check("server page: a WireGuard server never set up shows the pre-shared key ON; one that is on or was saved shows what it has",
      "if (WG.enable !== '1' && WG.psk === '') WGDEF.psk = '1';" in sv and "psk: '0' };" in sv)
check("server page: the seed at first enable still writes the value shown (the existing rule carries the new default)",
      "if (c.wgs_enable === '1' && NV.wgs_enable !== '1') WGKEYS.forEach(" in sv)
check("both pages say what the pre-shared key is for", '<#RVSV_68#> <#RVSV_163#>' in sv and '<div class="fh"><#RVSV_163#></div>' in cl)
check("server page: the IPsec switch is read, shown, and saved as its own setting",
      'id="t_ippq"' in sv and "<#RVSV_164#>" in sv and "<#RVSV_165#>" in sv
      and """pq: (function(v){ return (v === '1' || v === '2') ? v : '0'; })(U('<% nvram_char_to_ascii("","ipsec_pqc"); %>')),""" in sv and "NV.ipsec_pqc = IP.pq;" in sv
      and "q('t_ippq').checked = IP.pq !== '0';" in sv and "c.ipsec_pqc = tog('t_ippq', NV.ipsec_pqc, '1', '0');" in sv)
check("server page: the switch does not rebuild the two fixed profiles", "'t_ippq'" not in sv[sv.find("IPCTL = ["):sv.find("];", sv.find("IPCTL = ["))])

packs = ["BR", "CN", "CZ", "DA", "DE", "EN", "ES", "FI", "FR", "HU", "IT", "JP", "KR", "MS", "NL", "NO", "PL", "RO",
         "RU", "SL", "SV", "TH", "TR", "TW", "UK"]
V = {}
for p in packs:
    lines = open(os.path.join(SRC, "www", p + ".dict"), encoding="utf-8").read().splitlines()
    V[p] = {k: [(i, l[len(k) + 1:]) for i, l in enumerate(lines) if l.startswith(k + "=")] for k in ("RVSV_163", "RVSV_164", "RVSV_165")}
check("packs: RVSV_163 - 165 once in each of the 25 packs, on the same lines (lockstep)",
      all(len(V[p][k]) == 1 for p in packs for k in V[p]) and all(len({V[p][k][0][0] for p in packs}) == 1 for k in V["EN"]))
check("packs: translated in the 24 other languages",
      all(V[p][k][0][1] and V[p][k][0][1] != V["EN"][k][0][1] for p in packs if p != "EN" for k in V[p]))
check("packs: no quote, backtick, backslash, markup or '=' in any of the 75 values",
      not any(ch in V[p][k][0][1] for p in packs for k in V[p] for ch in "\"'`\\<>="))
check("packs: the names that must stay as they are do", all("WireGuard" in V[p]["RVSV_163"][0][1] and "ML-KEM" in V[p]["RVSV_165"][0][1]
      and "IKEv2" in V[p]["RVSV_165"][0][1] and "strongSwan 6" in V[p]["RVSV_165"][0][1] for p in packs))

# ------------------------------------------------------------------ 2. the diag section, run
dg = rd("others/reaper_diag")
sa, sb = dg.find('sec "14i. POST-QUANTUM READINESS'), dg.find("# REAPER-PQ-DIAG-END")
check("diag: 14i sits between 14h and 15", dg.find("# REAPER-DIAG-14H-END") < sa < sb < dg.find('sec "15. DATAPLANE ACCELERATOR'))
SH = shutil.which("dash") or shutil.which("sh")
BB = shutil.which("busybox")
SECRET = "PSKVALUEthatMUSTneverBEprinted0000000000000="
def run14i(shell, mode, mssl=True):
    with tempfile.TemporaryDirectory() as td:
        stub = r'''
sec() { echo "#### $1 ####"; }
have() { return 0; }
finding() { echo "FINDING [$1] $2"; }
nvram() { case "$2" in https_lanport) echo 8443;; http_enable) echo 1;; sshd_enable) echo 2;; wgs1_psk) echo 1;; ipsec_server_enable) echo 1;; ipsec_pqc) echo 1;; esac; }
wg() { printf 'wgs1\tPEERKEYAAAA=\t%s\nwgs1\tPEERKEYBBBB=\t(none)\nwgc5\tPEERKEYCCCC=\t%s\n' "$SECRET" "$SECRET"; }
openssl() {
  case "$1" in
    list) [ "$MODE" = nolib ] || echo "  X25519MLKEM768 @ default";;
    version) echo "OpenSSL 3.5.9 29 Sep 2026 (Library: OpenSSL 3.5.9 29 Sep 2026)";;
    s_client) case "$MODE" in
        pq) echo "Negotiated TLS1.3 group: X25519MLKEM768";;
        classic) echo "Peer Temp Key: ECDH, prime256v1, 256 bits";;
        x25519) echo "Peer Temp Key: X25519, 253 bits";;
        hang) sleep 30;;
      esac;;
  esac
}
'''
        body = dg[sa:sb]
        if mssl:   # the two absolute paths the section greps are pointed at files of the test
            open(os.path.join(td, "libmssl.so"), "w").write("xx X25519MLKEM768:X25519:secp256r1:secp384r1 xx\n")
            open(os.path.join(td, "dropbearmulti"), "w").write("mlkem768x25519-sha256\n")
        open(os.path.join(td, "ipsec.conf"), "w").write("  ike=a-ke1_mlkem768,b-ke1_mlkem768,c\n")
        body = (body.replace("/usr/lib/libmssl.so", os.path.join(td, "libmssl.so")).replace("/usr/bin/dropbearmulti", os.path.join(td, "dropbearmulti"))
                    .replace("/etc/ipsec.conf", os.path.join(td, "ipsec.conf")))
        sp = os.path.join(td, "s.sh"); open(sp, "w").write(stub + body)
        env = dict(os.environ, MODE=mode, SECRET=SECRET, SCR=td)
        t0 = time.time()
        p = subprocess.run(([BB, "ash", sp] if shell == "ash" else [SH, sp]), capture_output=True, text=True, env=env, timeout=40)
        return p.stdout + p.stderr, time.time() - t0, os.listdir(td)
for shell in (["sh"] + (["ash"] if BB else [])):
    if not SH:
        break
    o, dt, left = run14i(shell, "pq")
    check("[%s] diag 14i: a handshake that gets the hybrid is reported by name, no finding" % shell,
          "live handshake with a post-quantum client: X25519MLKEM768" in o and "FINDING" not in o and "built in=1" in o and "offers the hybrid=1" in o, o)
    check("[%s] diag 14i: WireGuard peers are counted, a key is never printed" % shell,
          "peers with a pre-shared key: 2 of 3" in o and SECRET not in o and "PEERKEY" not in o, o)
    check("[%s] diag 14i: SSH, IPsec and the count of proposals in the live config" % shell,
          "post-quantum key exchange built in=1" in o and "ML-KEM option ipsec_pqc=1" in o and "proposals carrying it in" in o and ": 1\n" in o.split("proposals carrying it in")[1][:40] + "\n", o)
    check("[%s] diag 14i: its temporary file is removed" % shell, not any(n.startswith(".rdiag_pq") for n in left), left)
    o, dt, left = run14i(shell, "classic")
    check("[%s] diag 14i: a classic answer is named (the curve, not 'ECDH') and is an INFO finding" % shell,
          "post-quantum client: prime256v1" in o and "FINDING [INFO] the web interface answered a post-quantum-capable client with the classic key exchange prime256v1" in o, o)
    o, dt, left = run14i(shell, "x25519")
    check("[%s] diag 14i: X25519 is named too" % shell, "post-quantum client: X25519\n" in o and "FINDING [INFO]" in o, o)
    o, dt, left = run14i(shell, "hang")
    check("[%s] diag 14i: a handshake that never answers is stopped after 5 s and said so, no finding (%.1f s)" % (shell, dt),
          dt < 12 and "no answer in 5 s" in o and "FINDING" not in o and not any(n.startswith(".rdiag_pq") for n in left), o)
    o, dt, left = run14i(shell, "nolib", mssl=False)
    check("[%s] diag 14i: a library without the hybrid: no handshake is tried, everything reads 0" % shell,
          "built in=0" in o and "not measured" in o and "offers the hybrid=0" in o and "FINDING" not in o, o)

print("\n%d failing" % len(fails) if fails else "\nall checks passed")
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
