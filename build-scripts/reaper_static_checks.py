#!/usr/bin/env python3
"""reaper_static_checks.py <router-src-dir>

Build gate: eight static checks over the Reaper SOURCE tree (release/src/router),
promoting the ad-hoc checks the team runs by hand into one reaper_verify gate.
The argument is release/src/router; www is <arg>/www and the inject file is
<arg>/httpd/reaper_inject.c. Runs on SOURCE (real dict tokens, un-minified .asp),
never the staged fs.

Exit 0 = every check passed, 1 = one or more failed, 2 = bad usage.
Prints one summary line per check and a final tally.

The eight checks
  8. pbr-fwmark-regex   The `fwmark 0x[0-9a-fA-F]+/0x0*[fF]0000` rule-form regex
                        is one literal that lives at FOUR consumer sites
                        (reaper_pbr.c x2 teardown, rwatch.c heal count,
                        reaper_diag live count) and must stay byte-identical;
                        and the PRODUCER (`fwmark 0x%X0000/$MASK`, PPBR_MASK)
                        must render a string every one of them matches, in
                        both the written and the iproute2-printed mask form.
                        Change the mask nibble and every consumer silently
                        counts 0 with a green build.
  6. pbr-reassert       Every add_multi_routes() CALL in rc/*.c is followed by a
                        reaper_pbr_reassert() within REASSERT_LOOKAHEAD lines.
                        That blob opens with an unconditional IPv4 `ip rule
                        flush`; without the re-assert policy routing is left
                        FAIL-OPEN (marks set, no rule to select on, traffic
                        pinned to a tunnel egresses the WAN). A C call site
                        leaves no string in the binary, so verify_markers.txt
                        cannot express this. vpnc.c/vpnc_legacy.c are excluded:
                        their call sites are compiled out on CONFIG_BCMWL5.
  7. warden-log-prefix  Every --log-prefix rwarden.c emits is accepted by
                        fw_line_is_fwlog() in httpd/web.c (the sole filter on the
                        GUI drops viewer) and is known to others/reaper_diag.
                        A producer/consumer contract across files: both halves
                        stay valid C when it breaks, so the build stays green.
                        This is the shape that hid the v2.4.2 outbound-logging
                        regression until 2026-09-01.

  1. dict-lockstep     Every <www>/*.dict EXCEPT temp.dict has an identical line
                        count (the `wc -l *.dict | sort -u` check). Fail names the
                        outliers and their counts.
  2. www-ascii          The Reaper-authored www pages must be ASCII-only: the
                        minify step strips non-ASCII from .asp/.js and would
                        silently corrupt a non-ASCII literal. Scope = the SAME
                        page set as reaper_langcheck.py's OUR[] (parsed from the
                        langcheck script in THIS directory, so the two tools
                        cannot drift). .dict files (intentionally non-ASCII) and
                        stock ASUS pages (UTF-8 BOM) are out of scope. Fail names
                        file:line of the first offending byte per file.
  3. control-bytes      No forbidden control byte (0x00-0x08, 0x0B, 0x0C,
                        0x0E-0x1F: everything below 0x20 except TAB/LF/CR) in any
                        OUR www page or any *.dict. Fail names file:line:offset and
                        the byte in hex.
  4. js-brace-parity    For each OUR page, every inline <script> block that is NOT
                        src=-loaded must have balanced {} () []. Lightweight stand-in
                        for the by-hand node-vm parse. See balance_js() for the
                        strip method. Fail names the file/block and the depth at EOF.
  5. macro-continuation In <httpd>/reaper_inject.c, a comment line that sits inside
                        a multi-line #define but lost its trailing backslash
                        silently truncates the macro (line-splicing happens before
                        comment removal). Fail names file:line.
 10. factory-reset-fast The v3.1.0 factory-reset timing pass: prepare_restore()
                        sends stop_app only when a USB application is mounted,
                        both Restore branches use the waiting notify_rc form,
                        factory_reset() takes ACT_REBOOT before stop_wan(), and
                        the Backup page's reset poll keeps its miss latch, its
                        never-went-down cap and the RBKP_50/51 tokens that every
                        pack must carry. Three files, each valid on its own.
 11. fw-beta-channel    The v3.1.0 beta channel of the update check: the check
                        script reads the MODEL#VARIANT-beta# line only behind
                        reaper_fwbeta and offers a beta only when it beats BOTH
                        the running and the stable number, the note script
                        reads the -beta note, defaults.c registers the key, the
                        Firmware page carries the opt-in + the RFWU_54-57
                        tokens every pack must hold.
"""
import os
import re
import sys


# ---------------------------------------------------------------------------
# OUR page set: parsed from reaper_langcheck.py in THIS script's directory, so
# reaper_static_checks and reaper_langcheck can never cover a different page set.
# ---------------------------------------------------------------------------
def load_our(script_dir):
    lc = os.path.join(script_dir, "reaper_langcheck.py")
    src = open(lc, "r", encoding="utf-8", errors="replace").read()
    m = re.search(r"\bOUR\s*=\s*\[(.*?)\]", src, re.S)
    if not m:
        raise RuntimeError("could not find OUR = [...] in %s" % lc)
    # pull every quoted literal out of the list body (comments in it are ignored)
    return re.findall(r"""['"]([^'"]+\.(?:asp|htm|html))['"]""", m.group(1))


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def line_of_offset(data, off):
    """1-based line number of byte offset off in bytes `data`."""
    return data.count(b"\n", 0, off) + 1


CTRL = set(range(0x00, 0x09)) | {0x0B, 0x0C} | set(range(0x0E, 0x20))  # not TAB/LF/CR


# Keywords after which a `/` begins a regex literal, not a division.
_REGEX_KW = frozenset((
    "return", "typeof", "instanceof", "in", "of", "new", "delete", "void",
    "do", "else", "case", "yield", "throw", "await",
))
# Single chars after which a `/` begins a regex (expression / statement context).
_REGEX_PUNCT = set("(,=:[!&|?{};~^%*+-<>")


def _regex_context(js, i):
    """True if a `/` at index i begins a regex literal rather than division.

    Decided by the preceding significant token (whitespace skipped): the start of
    input, an operator/opening-punctuator, or one of the expression-context
    keywords (return, typeof, ...) all put a `/` in regex position; an identifier,
    number, string/regex close, or a closing ) ] } is a value, so `/` divides.
    """
    k = i - 1
    while k >= 0 and js[k] in " \t\r\n":
        k -= 1
    if k < 0:
        return True
    ch = js[k]
    if ch in _REGEX_PUNCT:
        return True
    if ch.isalnum() or ch in "_$":
        e = k
        while k >= 0 and (js[k].isalnum() or js[k] in "_$"):
            k -= 1
        word = js[k + 1:e + 1]
        return word in _REGEX_KW  # a plain identifier/number -> division
    return False  # ) ] } . " ' ` etc. -> value context -> division


def balance_js(js):
    """Return the net bracket-balance report for a chunk of inline JS.

    Method (conservative, documented): a single left-to-right scan removes the
    spans in which brackets are DATA rather than structure -- line comments
    (// .. EOL), block comments (/* .. */), single/double-quoted strings,
    template literals (`..`, whose ${ } are skipped wholesale with the span), and
    regex literals. Regex vs. divide is disambiguated by the preceding significant
    token (see _regex_context): start-of-input, an operator/opening punctuator, or
    an expression-context keyword (return, typeof, ...) begins a regex; an
    identifier / number / closing bracket means division. Inside a regex a
    character class [ .. ] is tracked so a `/` within it does not end it. Only the
    characters left after those spans are removed are counted, so a bracket inside
    any string, comment or regex can never unbalance the result.

    Returns (ok, detail) where detail names the first offending bracket or the
    residual stack depth at EOF.
    """
    stack = []
    pairs = {")": "(", "]": "[", "}": "{"}
    opens = set("([{")
    i = 0
    n = len(js)
    while i < n:
        c = js[i]
        nxt = js[i + 1] if i + 1 < n else ""
        # line comment
        if c == "/" and nxt == "/":
            j = js.find("\n", i)
            i = n if j < 0 else j
            continue
        # block comment
        if c == "/" and nxt == "*":
            j = js.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        # string / template literal
        if c in "'\"`":
            quote = c
            i += 1
            while i < n:
                if js[i] == "\\":
                    i += 2
                    continue
                if js[i] == quote:
                    i += 1
                    break
                i += 1
            continue
        # regex literal (context-sensitive on the preceding token)
        if c == "/" and _regex_context(js, i):
            i += 1
            in_class = False
            while i < n:
                ch = js[i]
                if ch == "\\":
                    i += 2
                    continue
                if ch == "[":
                    in_class = True
                elif ch == "]":
                    in_class = False
                elif ch == "/" and not in_class:
                    i += 1
                    break
                elif ch == "\n":
                    break  # unterminated -> bail out of the regex scan
                i += 1
            continue
        # structural brackets
        if c in opens:
            stack.append((c, i))
        elif c in pairs:
            if not stack or stack[-1][0] != pairs[c]:
                return (False, "unmatched '%s' at index %d" % (c, i))
            stack.pop()
        i += 1
    if stack:
        kinds = "".join(s[0] for s in stack)
        return (False, "%d unclosed bracket(s) at EOF: %s" % (len(stack), kinds))
    return (True, "balanced")


# End tag as the HTML tokenizer sees it, not just `</script>`: a browser closes
# the block at `</script` followed by whitespace or `/` plus ANY attribute junk
# up to the `>`, so `</script foo="bar">` closes it too. Matching only
# `</script\s*>` would run the block body past that tag and balance-check the
# wrong text (CodeQL py/bad-tag-filter). `</scriptfoo>` is still not an end tag.
# This is a build-time reader of our OWN source pages, not a sanitizer.
SCRIPT_RE = re.compile(r"<script([^>]*)>(.*?)</script(?:>|[\s/][^>]*>)", re.S | re.I)


# ---------------------------------------------------------------------------
# the five checks -- each returns (ok: bool, summary: str, details: list[str])
# ---------------------------------------------------------------------------
def check_dict_lockstep(www):
    dicts = sorted(
        f for f in os.listdir(www)
        if f.endswith(".dict") and f != "temp.dict"
    ) if os.path.isdir(www) else []
    if not dicts:
        return (True, "no *.dict found (excluding temp.dict) -- nothing to check", [])
    counts = {}
    for d in dicts:
        data = open(os.path.join(www, d), "rb").read()
        counts[d] = data.count(b"\n")
    uniq = sorted(set(counts.values()))
    if len(uniq) <= 1:
        return (True, "%d dicts lockstep at %d lines" % (len(dicts), uniq[0]), [])
    # majority is the intended count; everything else is an outlier
    from collections import Counter
    majority = Counter(counts.values()).most_common(1)[0][0]
    outliers = ["%s=%d" % (d, c) for d, c in sorted(counts.items()) if c != majority]
    return (
        False,
        "dict line counts DIFFER (majority=%d): %s" % (majority, " ".join(outliers)),
        outliers,
    )


def check_www_ascii(www, our):
    details = []
    checked = 0
    for f in our:
        p = os.path.join(www, f)
        if not os.path.isfile(p):
            continue
        checked += 1
        data = open(p, "rb").read()
        for off, b in enumerate(data):
            if b > 0x7F:
                details.append("%s:%d first non-ASCII byte 0x%02X" %
                               (f, line_of_offset(data, off), b))
                break
    if details:
        return (False, "%d Reaper page(s) contain non-ASCII bytes" % len(details), details)
    return (True, "%d Reaper www page(s) are ASCII-only" % checked, [])


def check_control_bytes(www, our):
    details = []
    files = []
    for f in our:
        p = os.path.join(www, f)
        if os.path.isfile(p):
            files.append((f, p))
    if os.path.isdir(www):
        for d in sorted(os.listdir(www)):
            if d.endswith(".dict"):
                files.append((d, os.path.join(www, d)))
    for f, p in files:
        data = open(p, "rb").read()
        for off, b in enumerate(data):
            if b in CTRL:
                details.append("%s:%d:%d control byte 0x%02X" %
                               (f, line_of_offset(data, off), off, b))
                break
    if details:
        return (False, "%d file(s) contain forbidden control bytes" % len(details), details)
    return (True, "%d file(s) clean of control bytes" % len(files), [])


def check_js_parity(www, our):
    details = []
    pages = 0
    blocks = 0
    for f in our:
        p = os.path.join(www, f)
        if not os.path.isfile(p):
            continue
        pages += 1
        text = open(p, "r", encoding="utf-8", errors="replace").read()
        idx = 0
        for m in SCRIPT_RE.finditer(text):
            attrs, body = m.group(1), m.group(2)
            idx += 1
            if re.search(r"\bsrc\s*=", attrs, re.I):
                continue  # externally-loaded script: no inline body to balance
            blocks += 1
            ok, detail = balance_js(body)
            if not ok:
                details.append("%s block#%d: %s" % (f, idx, detail))
    if details:
        return (False, "%d inline script block(s) unbalanced" % len(details), details)
    return (True, "%d inline block(s) balanced across %d page(s)" % (blocks, pages), [])


def _looks_like_comment(s):
    s = s.strip()
    if s.startswith("/*") or s.startswith("*") or s.startswith("//"):
        return True
    if s.endswith("*/"):
        return True
    return False


def check_macro_continuation(inject_c):
    if not os.path.isfile(inject_c):
        return (True, "reaper_inject.c not present -- skipped", [])
    details = []
    lines = open(inject_c, "r", encoding="utf-8", errors="replace").read().split("\n")
    in_macro = False
    define_re = re.compile(r"^\s*#\s*define\b")
    for n, raw in enumerate(lines, 1):
        line = raw.rstrip("\r")
        ends_bs = line.endswith("\\")
        if in_macro:
            if not ends_bs:
                # terminating line of the macro. If it looks like a comment, it
                # almost certainly lost its continuation backslash and silently
                # truncated the macro.
                if _looks_like_comment(line):
                    details.append("%s:%d comment line inside a #define lost its "
                                   "trailing backslash -- macro truncated here" %
                                   (os.path.basename(inject_c), n))
                in_macro = False
            # else: still inside the macro, keep going
        elif define_re.match(line) and ends_bs:
            in_macro = True
    if details:
        return (False, "%d dropped-backslash comment(s) inside a macro" % len(details), details)
    return (True, "all multi-line #define macros continue cleanly", [])


# ---------------------------------------------------------------------------
# 6. pbr-reassert: every add_multi_routes() CALL must be followed by a
#    reaper_pbr_reassert(). A C call site leaves no string in the binary, so
#    verify_markers.txt structurally cannot express this - it has to be here.
# ---------------------------------------------------------------------------
# add_multi_routes() is the closed ASUS blob that opens with an unconditional
# IPv4 `ip rule flush`. That wipes Reaper's whole 9000-9115 policy-routing band
# while leaving the REAPER_PBR mangle chain intact, so the marks keep being set
# with no rule left to select on and IPv4 traffic pinned to a tunnel egresses the
# WAN in the clear (a BLOCK rule, realised solely as `prohibit`, stops blocking).
# Upstream re-asserts its own killswitch after every call for the same reason.
# Look-ahead is generous because the wan_up() site carries a long comment.
REASSERT_LOOKAHEAD = 25
# vpnc.c / vpnc_legacy.c call it inside `#if !defined(CONFIG_BCMWL5) &&
# defined(RTCONFIG_DUALWAN)`. CONFIG_BCMWL5 is defined on every model this tree
# builds, so those two are compiled OUT and are deliberately not required to
# re-assert. If a model ever builds without CONFIG_BCMWL5, drop this exclusion.
REASSERT_EXCLUDED = ("vpnc.c", "vpnc_legacy.c")


def _is_comment_line(line):
    s = line.strip()
    return s.startswith("/*") or s.startswith("*") or s.startswith("//")


def check_pbr_reassert(router):
    rc_dir = os.path.join(router, "rc")
    if not os.path.isdir(rc_dir):
        return (True, "rc/ not present -- skipped", [])
    call_re = re.compile(r"\badd_multi_routes\s*\(")
    def_re = re.compile(r"^\s*(?:static\s+)?(?:int|void)\s+add_multi_routes\s*\(")
    details = []
    nchecked = 0
    nexcluded = 0
    for fn in sorted(os.listdir(rc_dir)):
        if not fn.endswith(".c"):
            continue
        path = os.path.join(rc_dir, fn)
        try:
            lines = open(path, "r", encoding="utf-8", errors="replace").read().split("\n")
        except OSError:
            continue
        for i, line in enumerate(lines):
            if not call_re.search(line):
                continue
            if def_re.match(line) or _is_comment_line(line):
                continue
            if fn in REASSERT_EXCLUDED:
                nexcluded += 1
                continue
            nchecked += 1
            window = "\n".join(lines[i:i + REASSERT_LOOKAHEAD])
            # 2026-12-14 (REAPER-PBR-ONCE): the flush takes the routing rules and nothing else, so these sites
            # now call reaper_pbr_reassert_rules() (the script's routing-rules-only mode); the whole re-assert
            # still satisfies the check.
            if "reaper_pbr_reassert()" not in window and "reaper_pbr_reassert_rules()" not in window:
                details.append("%s:%d add_multi_routes() call with no "
                               "reaper_pbr_reassert() within %d lines -- the ip "
                               "rule flush would leave policy routing FAIL-OPEN"
                               % (fn, i + 1, REASSERT_LOOKAHEAD))
    # v3.1.7 (WireGuard policy-routing field report, 2026-09-14): the WireGuard
    # client start must re-assert too. The flow-cache bypass a WGC-target rule
    # needs is installed by the apply script, which skips it while the client
    # interface does not exist; VPN Director re-installs its own on every client
    # start, and start_wgc() now calls reaper_pbr_reassert() for the same reason.
    # A C call leaves no string in the binary, so it is pinned here.
    wg_path = os.path.join(rc_dir, "wireguard.c")
    if os.path.isfile(wg_path):
        wg = open(wg_path, "r", encoding="utf-8", errors="replace").read()
        s = wg.find("void start_wgc(int unit)")
        e = wg.find("void stop_wgc(int unit)", s if s >= 0 else 0)
        body = wg[s:e] if s >= 0 and e > s else ""
        body_code = "\n".join(l for l in body.split("\n") if not _is_comment_line(l))
        if "reaper_pbr_reassert();" not in body_code:
            details.append("rc/wireguard.c start_wgc() does not call reaper_pbr_reassert() -- "
                           "a WireGuard client that comes up after the policy-routing apply "
                           "never gets its flow-cache bypass")
        else:
            nchecked += 1
    if details:
        return (False, "%d unguarded call site(s)" % len(details), details)
    if nchecked == 0:
        # the call sites moving wholesale is itself a change worth stopping on
        return (False, "no add_multi_routes() call sites found -- check moved or "
                       "renamed; re-verify the flush is still guarded", [])
    return (True, "%d call site(s) re-assert PBR - every add_multi_routes() plus start_wgc() "
                  "(%d compiled-out site(s) excluded)" % (nchecked, nexcluded), [])


# ---------------------------------------------------------------------------
# 7. warden-log-prefix: every LOG prefix rwarden.c emits must be accepted by the
#    GUI drops viewer's filter in web.c, and known to the diagnostics report.
# ---------------------------------------------------------------------------
# A producer/consumer contract across two files: each half is individually
# correct C, so a green build and a clean marker pass are both blind to a break.
# This is the class that hid the v2.4.2 regression for six months of rungs --
# fw_line_is_fwlog() tested for "REAPER-WARDEN " WITH a trailing space, which can
# never match "REAPER-WARDEN-OUT " (the next character is '-'), so every outbound
# Warden block was discarded server-side and the page looked like outbound
# logging had been turned off.
def check_warden_log_prefixes(router):
    rwarden = os.path.join(router, "rc", "rwarden.c")
    web_c = os.path.join(router, "httpd", "web.c")
    diag = os.path.join(router, "others", "reaper_diag")
    if not os.path.isfile(rwarden) or not os.path.isfile(web_c):
        return (True, "rwarden.c or web.c not present -- skipped", [])

    src = open(rwarden, "r", encoding="utf-8", errors="replace").read()
    # fprintf writes them escaped:  --log-prefix \"REAPER-WARDEN-OUT \"
    prefixes = set(re.findall(r'--log-prefix\s+\\"([A-Z0-9][A-Z0-9-]*)\s+\\"', src))
    # 2026-11-08: the log rules take their target from shared/reaper_fwlog.h - the prefix is an argument,
    # rfl_tgt(..., RFL_G_WARDEN, "REAPER-WARDEN-OUT ", ...); the same text reaches the NFLOG and the LOG line
    prefixes = sorted(prefixes | set(re.findall(r'RFL_G_WARDEN,\s*"([A-Z0-9][A-Z0-9-]*)\s+"', src)))
    if not prefixes:
        return (False, "no --log-prefix emissions found in rwarden.c -- the "
                       "extraction pattern no longer matches; fix this check "
                       "before trusting it", [])

    web = open(web_c, "r", encoding="utf-8", errors="replace").read()
    m = re.search(r"fw_line_is_fwlog\s*\([^)]*\)\s*\{(.*?)\n\}", web, re.S)
    if not m:
        return (False, "could not locate fw_line_is_fwlog() in web.c -- fix this "
                       "check before trusting it", [])
    accepted = re.findall(r'strstr\s*\(\s*k\s*,\s*"([^"]+)"\s*\)', m.group(1))
    if not accepted:
        return (False, "fw_line_is_fwlog() exposes no strstr literals -- fix this "
                       "check before trusting it", [])

    diag_src = ""
    if os.path.isfile(diag):
        diag_src = open(diag, "r", encoding="utf-8", errors="replace").read()

    details = []
    for p in prefixes:
        emitted = p + " "          # the literal that reaches syslog
        if not any(emitted.startswith(lit) for lit in accepted):
            details.append('web.c fw_line_is_fwlog() drops "%s": no strstr literal '
                           "is a prefix of it, so the drops viewer discards every "
                           "one of these lines" % emitted)
        if diag_src and p not in diag_src:
            details.append('others/reaper_diag does not mention "%s" -- the '
                           "sanitized report will not count these blocks" % p)
    if details:
        return (False, "%d Warden LOG prefix contract break(s)" % len(details), details)
    return (True, "all %d Warden LOG prefix(es) accepted by the drops viewer%s"
                  % (len(prefixes), " and the diag report" if diag_src else ""), [])


# ---------------------------------------------------------------------------
# 8. pbr-fwmark-regex: the rule-form regex is a producer/consumer contract
#    across three files. reaper_pbr.c WRITES `fwmark 0x<code>0000/$MASK`, and
#    the same file (teardown, twice), rwatch.c (the ip-rule heal's live
#    count) and others/reaper_diag (the FINDINGS live count) all READ it back
#    with one grep -E literal. iproute2 prints the mask with leading zeros
#    stripped (0xf0000, not 0x000F0000), which is why the literal carries
#    `0x0*[fF]0000`. If the literal drifts at one site, or the mask nibble
#    moves, that site counts 0 on a healthy box: the heal re-runs forever or the
#    diag WARNs about a fail-open that is not there - with a green build.
# ---------------------------------------------------------------------------
# v3.1.5 (review R07): reaper_pbr.c dropped from 3 to 2 - expect_rules is now the
# number of rules the apply MEANT to install (a shell counter), not a grep of the
# live table; only the two teardown sites read the literal there now.
FWMARK_SITES = (("rc/reaper_pbr.c", 2), ("rc/rwatch.c", 1), ("others/reaper_diag", 1))
FWMARK_LITERAL_RE = re.compile(r"fwmark 0x\[[^\]]+\]\+/0x[0-9A-Fa-f*\[\]]+")
PPBR_MASK_RE = re.compile(r'#define\s+PPBR_MASK\s+"(0x[0-9A-Fa-f]+)"')


def check_pbr_fwmark_regex(router):
    details = []
    found = {}
    for rel, minc in FWMARK_SITES:
        path = os.path.join(router, rel)
        if not os.path.isfile(path):
            return (True, "%s not present -- skipped" % rel, [])
        src = open(path, "r", encoding="utf-8", errors="replace").read()
        lits = FWMARK_LITERAL_RE.findall(src)
        if len(lits) < minc:
            details.append("%s: %d fwmark rule-form literal(s), expected >= %d -- a "
                           "consumer site moved or was rewritten" % (rel, len(lits), minc))
        for l in lits:
            found.setdefault(l, []).append(rel)
    if len(found) > 1:
        details.append("the literal differs between sites: %s" %
                       "; ".join("%r in %s" % (k, ",".join(sorted(set(v)))) for k, v in found.items()))
    if details:
        return (False, "fwmark rule-form regex contract broken", details)
    if not found:
        return (False, "no fwmark rule-form literal found anywhere -- check moved or renamed", [])
    literal = next(iter(found))
    try:
        rx = re.compile(literal)
    except re.error as e:
        return (False, "the literal is not a valid regex: %s" % e, [literal])
    pbr = open(os.path.join(router, "rc/reaper_pbr.c"), "r", encoding="utf-8", errors="replace").read()
    m = PPBR_MASK_RE.search(pbr)
    if not m:
        return (False, "PPBR_MASK define not found in rc/reaper_pbr.c", [])
    mask = m.group(1)
    if "fwmark 0x%X0000/$MASK" not in pbr:
        return (False, "producer format `fwmark 0x%X0000/$MASK` not found in rc/reaper_pbr.c", [])
    # the producer format hardcodes the code into bits 16-19 (`0x%X0000`), so
    # the mask MUST be exactly those bits - a moved nibble is a silent miss at
    # every consumer, and the regex alone cannot see it (it is unanchored, so
    # `0x0*[fF]0000` happily matches a PREFIX of 0x00F00000; proven 2026-09-02)
    if int(mask, 16) != 0xF0000:
        return (False, "PPBR_MASK is %s but the producer writes the code at bits 16-19 "
                       "(0xF0000) -- every consumer would count 0" % mask, [])
    # what the producer writes, and what `ip rule show` prints back (mask with
    # leading zeros stripped); every consumer must match both WHOLE, for the
    # lowest and highest rule codes
    printed = "0x" + (mask[2:].lstrip("0") or "0")
    for code in (1, 0xF):
        for mk in (mask, printed):
            sample = "fwmark 0x%X0000/%s" % (code, mk)
            if not rx.fullmatch(sample):
                details.append("consumer regex %r does not match producer form %r in full" % (literal, sample))
    if details:
        return (False, "fwmark producer/consumer mismatch", details)
    nsites = sum(len(v) for v in found.values())
    return (True, "one fwmark rule-form literal at %d site(s) in %d file(s); producer "
                  "(mask %s) matches in both forms" % (nsites, len(FWMARK_SITES), mask), [])


# ---------------------------------------------------------------------------
# firstboot-wifi (v3.1.0): the first-boot box must stay wired end to end.
# Reaper_WiFiSetup.asp replaced the stock Wireless page as the banner's Wi-Fi
# target and sets SSID + key on every radio through reaper_wifisetup.cgi, then
# fires the credential apply chained with restart_wireless. Each piece lives in
# a different file (page, web.c, reaper_inject.c, 25 dicts) and any one of them
# regressing silently returns a factory box to the clunky path or, worse, ships
# a CGI that writes a weak auth mode or an unbounded key. Lock the contract:
#   page   : exists, calls the CGI with http_id, uses httpApi.chpass, enforces
#            the 8..63 key bound client-side, fires the exact action_script chain
#            (ending in reboot since v3.3.1: the main network is built only at
#            boot by closed init_apg -> check_mwl_convert, gated on x_Setting=1)
#   web.c  : the CGI exists, gates BEFORE any nvram write, writes auth_mode_x
#            only as "sae"/"psk2sae", enforces 8..63, turns Smart Connect on,
#            sets x_Setting=1 before it commits (v3.3.1), commits,
#            never restarts services itself, registered with do_auth
#   inject : the banner CTA points at the page; the page is in reaper_skip[] (bounce no)
#            and reaper_banner_only[] (banner yes); since REAPER-CUT8 (2026-11-26) it carries
#            its own copy of the stock-skin rules it used, and reaper_css_only[] is gone
#   dicts  : every pack carries the same RWFS_ set as EN; the page uses only those
# ---------------------------------------------------------------------------
def check_firstboot_wifi(router):
    www = os.path.join(router, "www")
    page_p = os.path.join(www, "Reaper_WiFiSetup.asp")
    web_p = os.path.join(router, "httpd", "web.c")
    inj_p = os.path.join(router, "httpd", "reaper_inject.c")
    bad = []
    if not os.path.isfile(page_p):
        return (False, "www/Reaper_WiFiSetup.asp missing", ["the first-boot box page is not in the tree"])
    page = open(page_p, encoding="utf-8", errors="replace").read()
    for needle, why in [
        ("/reaper_wifisetup.cgi", "page does not call reaper_wifisetup.cgi"),
        ("http_id=", "page does not send http_id to the CGI"),
        ("httpApi.chpass(", "page does not change the login password through httpApi.chpass"),
        ('"saveNvram;restart_chpass;reboot"', "page does not fire the saveNvram;restart_chpass;reboot chain (the main network is created only at boot)"),
        ('"saveNvram;restart_chpass"', "page has no password-only fallback apply (rule 28)"),
        ('current_page" value="Reaper_WiFiSetup.asp"', "form current_page is not the page itself"),
    ]:
        if needle not in page:
            bad.append(why)
    if not re.search(r"length\s*<\s*8\s*\|\|\s*v\.length\s*>\s*63", page):
        bad.append("page does not enforce the 8..63 Wi-Fi key bound client-side")
    # v3.3.2 (GT-BE98 field report): a browser pairs a saved router login with the
    # first visible password field in the SAME form, which was the Wi-Fi password -
    # picking a saved login set the Wi-Fi key to the router password. The Wi-Fi
    # inputs must sit outside the credential form, the two new-password fields
    # must say so, nothing may be prepopulated, and the apply must end in the
    # REBOOTING overlay with the model's reboot time, not a 0 s hidden-frame bounce.
    fpos = page.find('<form method="post" name="form"')
    if fpos < 0:
        bad.append("page has no start_apply form")
    else:
        for wid in ('id="wifi_ssid"', 'id="wifi_psk"'):
            wpos = page.find(wid)
            if wpos < 0 or wpos > fpos:
                bad.append("%s is inside the credential form (saved-login autofill can land in it)" % wid)
    if len(re.findall(r'<input[^>]*autocomplete="new-password"', page)) != 2:
        bad.append("the Wi-Fi key and the new login password are not both autocomplete=new-password")
    if 'value="<% nvram_get("http_username"); %>"' in page:
        bad.append("the login name is prepopulated from nvram (must start empty)")
    # 2026-11-15 (v3.7.9 field report: "only accepts lowercase letters"): the
    # v3.3.2 lowercase-only rule was an owner preference with no technical need
    # (httpd compares http_username exactly; stock Main_Password.asp accepts A-Z).
    # The box now takes stock's rule; it must neither fold the name nor narrow it.
    if "lowerLogin" in page or '"^[a-z0-9][a-z0-9' in page:
        bad.append("the login name is folded or limited to lowercase again (stock accepts A-Z)")
    if '"^[a-zA-Z0-9][a-zA-Z0-9\\-\\_]+$"' not in page:
        bad.append("the login name is not validated with stock's chkLoginId rule (^[a-zA-Z0-9][a-zA-Z0-9-_]+$)")
    if 'name="action_wait" value="<% get_default_reboot_time(); %>"' not in page:
        bad.append("action_wait is not the model's reboot time (the hidden frame bounces back at 0)")
    if 'id="reboot_overlay"' not in page or "/httpd_check.xml" not in page:
        bad.append("the REBOOTING overlay (reboot_overlay + httpd_check.xml poll) is missing")
    if re.search(r"'[^'\n]*<#[A-Za-z_0-9]+#>[^'\n]*'", page):
        bad.append("a <#token#> sits inside a single-quoted JS string (rule 29)")

    web = open(web_p, encoding="utf-8", errors="replace").read()
    m = re.search(r"\ndo_reaper_wifisetup_cgi\(char \*url, FILE \*stream\)\n\{(.*?)\n\}\n", web, re.S)
    if not m:
        bad.append("web.c has no do_reaper_wifisetup_cgi")
    else:
        body = m.group(1)
        g = body.find("reaper_gate()")
        writes = [x for x in (body.find("nvram_set"), body.find("nvram_pf_set")) if x >= 0]
        first_write = min(writes) if writes else len(body)
        if g < 0 or g > first_write:
            bad.append("CGI does not gate (reaper_gate) before its first nvram write")
        auths = re.findall(r'auth\s*=\s*"([a-z0-9]+)"', body)
        if not auths or any(a not in ("sae", "psk2sae") for a in auths):
            bad.append("CGI auth modes are not limited to sae/psk2sae: %r" % auths)
        if 'nvram_pf_set(prefix, "auth_mode_x", auth)' not in body:
            bad.append("CGI does not write auth_mode_x from the checked auth value")
        if not re.search(r"len\s*<\s*8\s*\|\|\s*len\s*>\s*63", body):
            bad.append("CGI does not enforce the 8..63 key bound")
        if 'nvram_set("smart_connect_x", "1")' not in body:
            bad.append("CGI does not turn Smart Connect on")
        if "nvram_commit()" not in body:
            bad.append("CGI does not commit")
        # v3.3.1: without x_Setting=1 the boot-time init_apg -> check_mwl_convert
        # never builds the main network, a factory box keeps the lone DEFAULT
        # sdn_rl row and the Network page's main card cannot be opened.
        xs = body.find('nvram_set("x_Setting", "1")')
        if xs < 0 or xs > body.find("nvram_commit()"):
            bad.append("CGI does not set x_Setting=1 before its commit (the main network is never created)")
        if "notify_rc(" in body:
            bad.append("CGI restarts services itself (the page must chain the restart behind the password apply)")
    if not re.search(r'\{\s*"reaper_wifisetup\.cgi\*",[^\n]*do_reaper_wifisetup_cgi,\s*do_auth\s*\}', web):
        bad.append("reaper_wifisetup.cgi is not registered in mime_handlers with do_auth")

    inj = open(inj_p, encoding="utf-8", errors="replace").read()
    if 'href=\\"Reaper_WiFiSetup.asp\\"' not in inj:
        bad.append("banner Wi-Fi CTA does not point at Reaper_WiFiSetup.asp")
    if 'href=\\"Advanced_Wireless_Content.asp\\"' in inj:
        bad.append("banner still links the stock Wireless page")
    def in_list(name):
        i = inj.find("static const char *%s[] = {" % name)
        if i < 0:
            return False
        j = inj.find("NULL", i)
        return '"Reaper_WiFiSetup.asp"' in inj[i:j]
    if not in_list("reaper_skip"):
        bad.append("Reaper_WiFiSetup.asp is not in reaper_skip[] (it would be bounced into the shell)")
    if not in_list("reaper_banner_only"):
        bad.append("Reaper_WiFiSetup.asp is not in reaper_banner_only[] (no security banner on the first-boot box)")
    if "static const char *reaper_css_only[]" in inj:
        bad.append("reaper_css_only[] is back (the stock skin left in stage 5, REAPER-CUT8)")
    try:
        wfs = open(os.path.join(www, "Reaper_WiFiSetup.asp"), encoding="utf-8", errors="replace").read()
    except OSError:
        wfs = ""
    if "REAPER-CUT8" not in wfs or ".button{background:linear-gradient(180deg,#1a1a1f,#101014)!important" not in wfs:
        bad.append("Reaper_WiFiSetup.asp lacks its own copy of the skin rules (REAPER-CUT8 style block)")

    langs = "BR CN CZ DA DE EN ES FI FR HU IT JP KR MS NL NO PL RO RU SL SV TH TR TW UK".split()
    def rwfs(lang):
        p = os.path.join(www, lang + ".dict")
        try:
            return set(re.findall(r"^(RWFS_\d+)=", open(p, encoding="utf-8", errors="replace").read(), re.M))
        except OSError:
            return None
    en_keys = rwfs("EN") or set()
    if not en_keys:
        bad.append("EN.dict has no RWFS_ tokens")
    for L in langs:
        keys = rwfs(L)
        if keys is None:
            bad.append("%s.dict missing" % L)
        elif keys != en_keys:
            bad.append("%s.dict RWFS_ set differs from EN (%d vs %d)" % (L, len(keys), len(en_keys)))
    used = set(re.findall(r"<#(RWFS_\d+)#>", page))
    if used - en_keys:
        bad.append("page uses undefined tokens: %s" % sorted(used - en_keys))
    if bad:
        return (False, "%d contract break(s)" % len(bad), bad)
    return (True, "box page + gated CGI + banner CTA + %d RWFS_ tokens x 25 packs consistent" % len(en_keys), [])

# ---------------------------------------------------------------------------
# factory-reset-fast (v3.1.0): the factory-reset timing pass lives in three
# files and each half stays valid C/JS when the other regresses:
#   web.c      : prepare_restore() sends stop_app only when a USB application
#                is mounted (apps_dev + apps_mounted_path, stop_app()'s own
#                precondition), and both Restore branches use the waiting
#                notify_rc_and_wait_2min() form so a busy rc cannot drop the
#                reset after 15 s (the plain macro gives up silently)
#   services.c : factory_reset() takes ACT_REBOOT (after wait_action_idle)
#                BEFORE stop_wan(), the way the "reboot" handler does, so
#                shutdn() never spins 30 s on a stale action lock; and keeps
#                its three syslog timers (the only wall-clock evidence)
#   page       : Reaper_Backup.asp's reset poll latches "down" only after
#                consecutive misses, caps the never-went-down wait, shows the
#                RBKP_50 rejoin hint and the RBKP_51 not-accepted line, which
#                every pack must carry (missing key = raw token, no fallback)
# ---------------------------------------------------------------------------
def check_factory_reset_fast(router):
    www = os.path.join(router, "www")
    web_p = os.path.join(router, "httpd", "web.c")
    svc_p = os.path.join(router, "rc", "services.c")
    page_p = os.path.join(www, "Reaper_Backup.asp")
    for p in (web_p, svc_p, page_p):
        if not os.path.isfile(p):
            return (False, "%s missing" % os.path.relpath(p, router), [])
    bad = []
    web = open(web_p, encoding="utf-8", errors="replace").read()
    m = re.search(r"\nprepare_restore\(webs_t wp\)\{(.*?)\n\}\n", web, re.S)
    if not m:
        bad.append("web.c: prepare_restore() body not found")
    else:
        body = m.group(1)
        if 'nvram_safe_get("apps_dev")' not in body or 'nvram_safe_get("apps_mounted_path")' not in body:
            bad.append("web.c: prepare_restore() no longer gates stop_app on apps_dev + apps_mounted_path")
        if 'notify_rc_and_wait_2min("stop_app")' not in body:
            bad.append("web.c: prepare_restore() lost the stop_app send")
    for ev in ("resetdefault", "resetdefault_erase"):
        if 'notify_rc_and_wait_2min("%s")' % ev not in web:
            bad.append("web.c: apply_cgi does not send %s in the waiting form" % ev)
    if re.search(r"prepare_restore\(wp\);\s*\n\s*sys_default(_erase)?\(\);", web):
        bad.append("web.c: a Restore branch fell back to the 15-s sys_default() macro")
    svc = open(svc_p, encoding="utf-8", errors="replace").read()
    m = re.search(r"\nvoid factory_reset\(void\)\n\{(.*?)\n\}\n", svc, re.S)
    if not m:
        bad.append("services.c: factory_reset() body not found")
    else:
        body = m.group(1)
        i_act = body.find("set_action(ACT_REBOOT)")
        i_wan = body.find("stop_wan()")
        if i_act < 0:
            bad.append("services.c: factory_reset() does not take ACT_REBOOT")
        elif i_wan >= 0 and i_act > i_wan:
            bad.append("services.c: factory_reset() takes ACT_REBOOT after stop_wan()")
        if "wait_action_idle(10)" not in body:
            bad.append("services.c: factory_reset() does not wait_action_idle(10) before ACT_REBOOT")
        if body.count('logmessage("reaper", "factory reset:') < 3:
            bad.append("services.c: factory_reset() lost its syslog timers")
    page = open(page_p, encoding="utf-8", errors="replace").read()
    for needle, why in [
        ("run >= 5", "page: pollBack no longer latches down on consecutive misses"),
        ("pollBack(0, 0, 90,", "page: factoryReset() has no never-went-down cap"),
        ("`<#RBKP_50#>`", "page: reset hint token RBKP_50 not used (or not in backticks)"),
        ("`<#RBKP_51#>`", "page: never-restarted token RBKP_51 not used (or not in backticks)"),
        ('id="st_fd"', "page: factory card has no st_fd status line"),
    ]:
        if needle not in page:
            bad.append(why)
    npacks = 0
    for fn in sorted(os.listdir(www)):
        if not fn.endswith(".dict") or fn == "temp.dict":
            continue
        npacks += 1
        d = open(os.path.join(www, fn), encoding="utf-8", errors="replace").read()
        for k in ("RBKP_50", "RBKP_51"):
            if "\n%s=" % k not in d:
                bad.append("%s lacks %s" % (fn, k))
    if bad:
        return (False, "%d contract break(s)" % len(bad), bad)
    return (True, "stop_app gated, waiting resetdefault x2, ACT_REBOOT before stop_wan, page latch + cap, 2 tokens x %d packs" % npacks, [])

# ---------------------------------------------------------------------------
# fw-beta-channel (v3.1.0): the beta channel is a contract across five files.
# A router older than v3.1.0 anchors its grep on "VARIANT#" and never sees the
# beta line; a router on v3.1.0+ must (a) read it only when the admin opted in,
# (b) offer it only when it is newer than both the running version and the
# stable line - the rule the owner set - and (c) label it. Each file stays
# valid when another regresses, so only a check catches the drift.
# ---------------------------------------------------------------------------
def check_fw_beta_channel(router):
    www = os.path.join(router, "www")
    upd_p = os.path.join(router, "rom", "webs_scripts", "reaper_webs_update.sh")
    note_p = os.path.join(router, "rom", "webs_scripts", "reaper_webs_note.sh")
    def_p = os.path.join(router, "shared", "defaults.c")
    page_p = os.path.join(www, "Reaper_Firmware.asp")
    dash_p = os.path.join(www, "Main_ReaperDash.asp")
    for p in (upd_p, note_p, def_p, page_p, dash_p):
        if not os.path.isfile(p):
            return (False, "%s missing" % os.path.relpath(p, router), [])
    bad = []
    upd = open(upd_p, encoding="utf-8", errors="replace").read()
    for needle, why in [
        ('grep "^${model}#${variant}-beta#"', "update script does not read the MODEL#VARIANT-beta# line"),
        ('BETA_EN="$(nvram get reaper_fwbeta)"', "update script does not gate the beta line on reaper_fwbeta"),
        ('[ "$b_n" -gt "$cur_n" ] 2>/dev/null && [ "$b_n" -gt "$s_n" ] 2>/dev/null', "update script lost the beta rule (newer than running AND newer than stable)"),
        ('nvram set webs_state_channel=beta', "update script does not mark a beta offer in webs_state_channel"),
        ('nvram set webs_state_channel=""', "update script does not clear webs_state_channel at the start of a check"),
    ]:
        if needle not in upd:
            bad.append("reaper_webs_update.sh: " + why)
    # the beta line must be consulted only when the stable branch did not fire
    i_stable = upd.find('if [ "$s_n" -gt "$cur_n" ] 2>/dev/null; then')
    i_beta = upd.find('elif [ -n "$beta_line" ]; then')
    if i_stable < 0 or i_beta < 0 or i_beta < i_stable:
        bad.append("reaper_webs_update.sh: the beta branch is not the elif of the stable branch")
    note = open(note_p, encoding="utf-8", errors="replace").read()
    if 'Reaper_v${ver}-beta.txt' not in note or 'nvram get webs_state_channel' not in note:
        bad.append("reaper_webs_note.sh: does not read the -beta note for a beta offer")
    defs = open(def_p, encoding="utf-8", errors="replace").read()
    if '{ "reaper_fwbeta", "0",' not in defs:
        bad.append("defaults.c: reaper_fwbeta not registered (saveNvram would refuse it)")
    page = open(page_p, encoding="utf-8", errors="replace").read()
    for needle, why in [
        ('id="betaChk"', "page has no beta opt-in checkbox"),
        ("reaper_fwbeta: v", "page does not save reaper_fwbeta"),
        ("'webs_state_channel'", "page does not read webs_state_channel after a check"),
        ('id="betaTag"', "page has no beta label on the offer"),
    ]:
        if needle not in page:
            bad.append("Reaper_Firmware.asp: " + why)
    for k in ("RFWU_54", "RFWU_55", "RFWU_56", "RFWU_57"):
        if "<#%s#>" % k not in page:
            bad.append("Reaper_Firmware.asp: token %s not used" % k)
    dash = open(dash_p, encoding="utf-8", errors="replace").read()
    if 'nvram_get_js("webs_state_channel")' not in dash:
        bad.append("Main_ReaperDash.asp: the update badge does not label a beta")
    npacks = 0
    for fn in sorted(os.listdir(www)):
        if not fn.endswith(".dict") or fn == "temp.dict":
            continue
        npacks += 1
        d = open(os.path.join(www, fn), encoding="utf-8", errors="replace").read()
        for k in ("RFWU_54", "RFWU_55", "RFWU_56", "RFWU_57"):
            if "\n%s=" % k not in d:
                bad.append("%s lacks %s" % (fn, k))
    if bad:
        return (False, "%d contract break(s)" % len(bad), bad)
    return (True, "beta line gated + ruled in the check script, beta note, key registered, page opt-in + label, 4 tokens x %d packs" % npacks, [])

# ---------------------------------------------------------------------------
# wg-blog-proc (v3.1.2): /proc/blog/skip_wireguard_* must be safe to READ.
#
# The stock Broadcom handlers built the listing with sprintf() straight into the
# `char __user *buf` the syscall handed them - a kernel-mode store to a user
# address. This kernel sets CONFIG_ARM64_PAN=y and CONFIG_ARM64_SW_TTBR0_PAN=y,
# so that faults at EL1; CONFIG_PANIC_ON_OOPS=y turns the oops into a panic and
# CONFIG_PANIC_TIMEOUT=5 reboots the box five seconds later. It only fired once
# the table held an entry, and nothing upstream ever reads these files - stock
# code only WRITES them - so the bug sat there until Reaper's Policy Routing
# became the first reader in the system: every WireGuard-target rule rebooted
# the router shortly after Apply. That is the whole of the "PBR reboot" report.
#
# The same handlers also copy_from_user() an unbounded `cnt` into a 128-byte
# stack buffer, which is a stack smash reachable by any writer of the file.
#
# Both are fixed in the kernel source we ship, so this check exists for one
# reason: a sibling model is ported by replaying our tree onto a different
# platform tree, and a kernel file that is NOT under release/src/router is
# exactly the kind of thing a port silently leaves behind. A marker cannot
# express it either - the fix leaves no string in any binary.
# ---------------------------------------------------------------------------
def check_wg_blog_proc(router):
    # router is <tree>/release/src/router
    tree = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(router))))
    rel = os.path.join(tree, "release")
    if not os.path.isdir(rel):
        return (True, "no release/ dir -- skipped", [])
    paths = []
    for d in sorted(os.listdir(rel)):
        if not d.startswith("src-rt"):
            continue
        p = os.path.join(rel, d, "kernel", "bcmkernel", "net", "core", "blog.c")
        if os.path.isfile(p):
            paths.append(p)
    if not paths:
        return (True, "no bcmkernel blog.c in this tree -- skipped", [])
    bad = []
    for p in paths:
        name = os.path.relpath(p, tree)
        src = open(p, "r", encoding="utf-8", errors="replace").read()
        if "skip_wg_network_proc_read" not in src:
            # a platform without the WireGuard bypass at all: nothing to assert
            continue
        # (a) the listing must never be built into the __user pointer
        if re.search(r"sprintf\s*\(\s*buf\s*\+", src):
            bad.append("%s: sprintf() into the __user buffer is back -- reading "
                       "the proc file will panic the router (PAN -> oops -> "
                       "PANIC_ON_OOPS)" % name)
        # (b) both readers must hand the text over properly
        n_srb = len(re.findall(r"simple_read_from_buffer\s*\(", src))
        if n_srb < 2:
            bad.append("%s: %d of 2 proc read handlers use simple_read_from_buffer()"
                       % (name, n_srb))
        # (c) both writers must bound the copy into proc_data[128]
        n_bound = len(re.findall(r"cnt\s*>=\s*sizeof\s*\(\s*proc_data\s*\)", src))
        if n_bound < 2:
            bad.append("%s: %d of 2 proc write handlers bound cnt against "
                       "sizeof(proc_data) -- the rest are a kernel stack smash"
                       % (name, n_bound))
        if re.search(r"^\s*copy_from_user\s*\(\s*proc_data", src, re.M):
            bad.append("%s: an unchecked copy_from_user(proc_data, ...) remains "
                       "(its return value must be tested)" % name)
    if bad:
        return (False, "%d contract break(s)" % len(bad), bad)
    return (True, "%d blog.c: proc readers use copy_to_user, writers bound cnt"
                  % len(paths), [])


# ---------------------------------------------------------------------------
# warden-outbound-log (2026-09-10): the OUTBOUND block-logging path, end to end.
#
# The owner's report was "Warden does not log and/or drop outbound blocks any
# more - and I'm sure we have fixed this several times". That is accurate, and
# the reason it kept coming back is that the existing `warden-log-prefix` check
# cannot see the regression: it takes whatever prefixes rwarden.c happens to
# emit and asserts the viewer accepts them. Nothing anywhere REQUIRED the
# outbound prefix to exist. Delete the RW_ODROP chain, point RW_OUT's drops back
# at the shared RW_DROP, and every existing gate stays green - the code is still
# valid C, the build is clean, the markers hold, and the only symptom is a
# silence that looks exactly like "nothing matched".
#
# So this check pins the CONTRACT rather than the prose, in the five places it
# can break independently:
#   1. rwarden.c emits a DISTINCT outbound prefix (that is the whole point of
#      the v2.4.4 split - "REAPER-WARDEN " and "REAPER-WARDEN-OUT " must not be
#      the same string, or an operator cannot tell inbound from outbound);
#   2. RW_ODROP logs BEFORE it drops, under the same rwarden_log gate as
#      inbound (a LOG after the DROP is dead code; a different gate means
#      turning logging on lights up half the traffic);
#   3. RW_ODROP is REACHABLE - the dst group targets it and REAPER_WARDEN jumps
#      to RW_OUT - because an unreachable chain logs nothing and looks fine;
#   4. the counters bank AND zero RW_ODROP together (miss the read and the
#      blocks vanish from the total; miss the zero and the same packets are
#      re-banked every checkpoint);
#   5. the GUI drops viewer TELLS THE THREE APART. This is the half that
#      regressed most recently: classOf() matched only the common stem, so all
#      three prefixes rendered as one "WARDEN" badge and the v2.4.4 split was
#      undone on the page while syslog was still correct.
# ---------------------------------------------------------------------------
WARDEN_PREFIX_IN = "REAPER-WARDEN "
WARDEN_PREFIX_OUT = "REAPER-WARDEN-OUT "
WARDEN_PREFIX_SELF = "REAPER-WARDEN-SELF "


def check_warden_outbound_log(router):
    rwarden = os.path.join(router, "rc", "rwarden.c")
    page = os.path.join(router, "www", "Reaper_Firewall.asp")
    rwatch = os.path.join(router, "rc", "rwatch.c")
    if not os.path.isfile(rwarden):
        return (True, "rwarden.c not present -- skipped", [])
    src = open(rwarden, "r", encoding="utf-8", errors="replace").read()
    bad = []

    # -- 1. a distinct outbound prefix actually exists ----------------------
    emitted = set(re.findall(r'--log-prefix\s+\\"([A-Z0-9][A-Z0-9-]*\s*)\\"', src))
    emitted = set(x for x in emitted)
    # 2026-11-08: the helper form, rfl_tgt(..., RFL_G_WARDEN, "<prefix> ", ...) (shared/reaper_fwlog.h)
    emitted |= set(re.findall(r'RFL_G_WARDEN,\s*"([A-Z0-9][A-Z0-9-]*\s*)"', src))
    if not emitted:
        return (False, "no --log-prefix emissions found in rwarden.c -- the "
                       "extraction pattern no longer matches; fix this check "
                       "before trusting it", [])
    if WARDEN_PREFIX_OUT not in emitted:
        bad.append('rwarden.c no longer emits "%s" -- outbound blocks are '
                   "indistinguishable from inbound ones in syslog, which is the "
                   "exact regression this check exists for (v2.4.2, v2.4.4)"
                   % WARDEN_PREFIX_OUT.strip())
    if WARDEN_PREFIX_OUT in emitted and WARDEN_PREFIX_IN in emitted \
            and WARDEN_PREFIX_OUT.strip() == WARDEN_PREFIX_IN.strip():
        bad.append("the inbound and outbound LOG prefixes are the same string")

    # -- 2/3. RW_ODROP logs before it drops, gated, and is reachable --------
    for ipt in ("iptables", "ip6tables"):
        # 2026-11-07: every firewall LOG rule carried REAPER_LOG_LIMIT (rc/rc.h) between the
        # chain and -j LOG; 2026-11-08: the target comes from rfl_tgt() (shared/reaper_fwlog.h,
        # NFLOG or the limited LOG); later the same day the target is chosen when apply.sh runs
        # (rfl_sh_rule). Accept any of these forms.
        m_log = re.search(r'%s -A RW_ODROP(?: (?:(?:" REAPER_LOG_LIMIT ")?-j LOG|%%s\\n", rfl_tgt\()|", RFL_G_WARDEN,)' % ipt, src)
        i_log = m_log.start() if m_log else -1
        i_drop = src.find('%s -A RW_ODROP -j DROP' % ipt)
        if i_drop < 0:
            bad.append("%s: no `-A RW_ODROP -j DROP` emission -- the outbound "
                       "drop target is gone" % ipt)
            continue
        if i_log < 0:
            bad.append("%s: RW_ODROP drops but never logs -- outbound blocks "
                       "would be silent in syslog" % ipt)
        elif i_log > i_drop:
            bad.append("%s: the RW_ODROP LOG rule is appended AFTER the DROP, "
                       "so it can never match" % ipt)
        else:
            # the log must sit under the same nvram gate inbound uses
            window = src[max(0, i_log - 400):i_log]
            if 'nvram_match("rwarden_log", "1")' not in window:
                bad.append("%s: the RW_ODROP LOG is not gated on rwarden_log "
                           "like the inbound one -- the page switch would light "
                           "up only half the traffic" % ipt)
    if "RW_ODROP" not in src:
        bad.append("rwarden.c does not mention RW_ODROP at all")
    else:
        # EVERY dst-group call for RW_OUT must target RW_ODROP, and there must be
        # one per stack. Checking that *a* call is right is not enough: reverting
        # only the iptables call leaves IPv4 outbound blocks logged under the
        # inbound prefix while IPv6 stays correct - a half-regression that reads
        # in syslog exactly like the whole one, and that a "does any call match"
        # test waves straight through. (Found by the scenario suite, not by
        # review - the first version of this check missed it.)
        calls = re.findall(
            r'rw_emit_dst_group\s*\(\s*\w+\s*,\s*([^,]+?)\s*,\s*"([^"]+)"\s*,\s*"([^"]+)"',
            src)
        out_calls = [c for c in calls if c[1] == "RW_OUT"]
        if not out_calls:
            bad.append("no rw_emit_dst_group() call builds RW_OUT -- the "
                       "destination-side group is gone entirely")
        for ipt, chain, drop in out_calls:
            if drop != "RW_ODROP":
                bad.append("rw_emit_dst_group(%s, \"%s\", \"%s\") no longer targets "
                           "RW_ODROP -- those outbound drops fall back to the "
                           "shared inbound target and lose their own prefix and "
                           "counter" % (ipt.strip(), chain, drop))
        if len(out_calls) < 2:
            bad.append("only %d rw_emit_dst_group() call(s) build RW_OUT -- one "
                       "stack (iptables/ip6tables) has lost its outbound "
                       "destination rules" % len(out_calls))
        if not re.search(r'-A REAPER_WARDEN -j RW_OUT', src):
            bad.append("REAPER_WARDEN no longer jumps to RW_OUT -- the whole "
                       "outbound group is unreachable")

    # -- 4. counters: banked and zeroed together ---------------------------
    if "RW_ODROP" in src:
        # 2026-09-20: the readers take ONE whole-table listing per stack and
        # select RW_ODROP by chain section in awk (ch=="RW_ODROP"), so either
        # the per-chain listing or the section test proves the chain is read.
        if not re.search(r'-nvxL RW_ODROP', src) and 'ch==\\"RW_ODROP\\"' not in src:
            bad.append("the statistics reader does not list RW_ODROP -- outbound "
                       "blocks would be missing from the total")
        for m in re.finditer(r'for C in ([A-Z_ ]+); do', src):
            chains = m.group(1).split()
            tail = src[m.end():m.end() + 200]
            if "-Z " in tail and "RW_ODROP" not in chains:
                bad.append("a counter-zeroing loop omits RW_ODROP (`%s`) -- its "
                           "packets would be re-banked on every checkpoint"
                           % " ".join(chains))
        # 2026-12-20 (REAPER-WARDEN-NOZERO, review C-B2): no Warden script zeroes a
        # rule counter any more - fold.sh banks the difference to its last read.
        # A `-Z` put back into a generated script (a string-literal line, not a
        # comment) would rewrite the filter table outside the firewall lock and
        # be read by every reader as "the chains were built anew".
        if "REAPER-WARDEN-NOZERO" in src:
            for ln in src.split("\n"):
                if ln.lstrip().startswith('"') and re.search(r'ip6?tables -Z\b', ln):
                    bad.append("a Warden script zeroes rule counters again (`%s`) -- "
                               "the statistics are banked as differences; nothing "
                               "may write the table for them" % ln.strip()[:60])
                    break
            if 'ch==\\"RW_DROP\\"||ch==\\"RW_SDROP\\"||ch==\\"RW_ODROP\\"' not in src:
                bad.append("the shared counter reader's total no longer takes "
                           "RW_ODROP -- outbound blocks would be missing from the "
                           "total while still counted as outbound")

    # -- 5. the GUI viewer tells the three prefixes apart -------------------
    if os.path.isfile(page):
        pg = open(page, "r", encoding="utf-8", errors="replace").read()
        m = re.search(r"function classOf\s*\([^)]*\)\s*\{(.*?)\n\}", pg, re.S)
        if not m:
            bad.append("Reaper_Firewall.asp: classOf() not found -- fix this "
                       "check before trusting it")
        else:
            body = m.group(1)
            # Look for the actual TEST, not a mention: the explanatory comment
            # above these lines names all three prefixes, and matching on bare
            # substrings made this check fail on its own documentation. Position
            # is only meaningful for real code, so comments come out first.
            body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
            body = re.sub(r"//[^\n]*", "", body)
            pos = {}
            for name, lit in (("out", "REAPER-WARDEN-OUT"),
                              ("self", "REAPER-WARDEN-SELF"),
                              ("in", "REAPER-WARDEN")):
                # the bare stem must be matched as a WHOLE literal, or the
                # longer two would satisfy it and the ordering test would be
                # meaningless
                test = re.search(r"""indexOf\(\s*['"]%s['"]\s*\)""" % re.escape(lit),
                                 body)
                if not test:
                    bad.append('Reaper_Firewall.asp: classOf() does not test for '
                               '"%s" -- the drops viewer renders it as the same '
                               "badge as everything else, which undoes the "
                               "separate prefixes on the page even though syslog "
                               "is correct" % lit)
                else:
                    pos[name] = test.start()
            # the bare stem is a prefix of the other two: testing it first wins
            # every time and silently swallows them
            if "in" in pos:
                for longer in ("out", "self"):
                    if longer in pos and pos[longer] > pos["in"]:
                        bad.append('Reaper_Firewall.asp: classOf() tests the bare '
                                   '"REAPER-WARDEN" before "REAPER-WARDEN-%s"; '
                                   "the stem matches first, so the longer prefix "
                                   "can never be reached" % longer.upper())

    # -- the watchdog that reports the outbound state ----------------------
    if os.path.isfile(rwatch):
        rw = open(rwatch, "r", encoding="utf-8", errors="replace").read()
        if "RW_ODROP" not in rw:
            bad.append("rc/rwatch.c no longer inspects RW_ODROP -- the box loses "
                       "the one line that says WHY no outbound blocks are being "
                       "logged, which is what made this class hard to diagnose")

    if bad:
        return (False, "%d outbound-logging contract break(s)" % len(bad), bad)
    return (True, "distinct outbound prefix, logged before the drop under the "
                  "shared gate, chain reachable, counters banked+zeroed, viewer "
                  "tells all three apart", [])


# -- 14. qis-no-entry: the stock QIS wizard is reachable from AiMesh only -------
# 2026-10-12. ASUS's QIS_V3 wizard ships because the AiMesh add-node flow runs
# inside it, and that is the ONLY flow Reaper keeps. Every other path into it was
# closed: QIS_default.cgi lands on "/", wanduck runs no first-use captive portal,
# the LAN-subnet-change landing goes to "/", the Instant Guard site-to-site flow
# stays compiled out, the dead menu entry is gone, the ASUS "dashboard" bundle is
# stripped at install, and the Reaper palette is appended to the wizard's own
# stylesheet. A GPL merge, a sibling port or a new page can re-open any of them
# with a green build; this check is the tripwire. The allow-list names every file
# that may still carry the wizard's name today (dead references behind the retired
# Network Map, the wizard's own install lines, comments); anything new fails.
QIS_ALLOWED_FILES = {
    "aimesh/aimesh_topology.html",          # THE AiMesh add-node entry
    "Advanced_OperationMode_Content.asp",   # AiMesh node + Repeater only (sub-check 7 pins the flags)
    "Reaper_OpMode.asp",                    # the kit chooser that replaces it (2026-11-25): the same flows, the same pin
    "Makefile",                             # the wizard's own install lines
    "reaper_qis.css",                       # the theme sheet's comment
    "state.js", "start_apply.htm", "start_apply2.htm", "detect.js", "help.js",
    "popup.js", "index.asp", "Restarting.asp", "Main_Password.asp",
    "js/asus_policy.js", "js/https_redirect/https_redirect.js",
    "require/modules/menuTree.js", "require/menuTrees/menuTree.js",
    "require/menuTrees/menuTree_v4.js", "require/menuTrees/menuTree_GS.js",
    "require/menuTrees/menuTree_BUSINESS.js", "require/menuTrees/menuTree_ROG.js",
    "require/menuTrees/menuTree_TUF.js",
    "device-map/router.asp", "device-map/internet.asp",
}
QIS_ALLOWED_DIRS = ("dashboard/", "sysdep/")
QIS_SCAN_EXT = (".asp", ".htm", ".html", ".js", ".css")


def _strip_c_comments(s):
    """Drop /* */ and // comments: the reaper comments at the closed sites QUOTE
    the removed stock code, and a literal grep would read them as the code."""
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    return "\n".join(l for l in s.splitlines() if not l.lstrip().startswith("//"))


def check_qis_entries(router):
    www = os.path.join(router, "www")
    bad = []

    def rd(rel, code=False):
        p = os.path.join(router, rel)
        if not os.path.isfile(p):
            bad.append("%s missing" % rel)
            return ""
        s = open(p, "r", encoding="utf-8", errors="replace").read()
        return _strip_c_comments(s) if code else s

    # -- 1. the LAN-subnet-change landing goes to "/" ------------------------
    for rel in ("www/error_page.htm", "www/updateSubnet.htm"):
        s = rd(rel)
        if not s:
            continue
        if "QIS_wizard.htm" in s or "QIS_default.cgi" in s:
            bad.append("%s: still sends the browser into the wizard after a "
                       "LAN-subnet change" % rel)
        # 2026-11-26 (native-UI cutover stage 4): the Reaper error page has no detect_router() (the stock one was never called);
        # the address-change page keeps the rule
        if 'new_lan_ip)+"/";' not in s and not (rel == "www/error_page.htm" and "detect_router" not in s):
            bad.append("%s: detect_router() does not land on the new address's /"
                       % rel)

    # -- 2. wanduck: no first-use captive, no first-use direct-rule hold ------
    wd = rd("rc/wanduck.c", code=True)
    if wd:
        if "if(0 && isFirstUse){" not in wd:
            bad.append("rc/wanduck.c: the first-use captive redirect branch is live "
                       "again (every HTTP request on a factory box -> the stock wizard)")
        if re.search(r"cross_state == CONNED && isFirstUse\)\s*\{", wd):
            bad.append("rc/wanduck.c: the CONNED first-use direct-rule arm is back")
        if "cross_state == DISCONN || isFirstUse" in wd:
            bad.append("rc/wanduck.c: the load-balance first-use hold is back")
        if "reaper: no first-use captive" not in wd:
            bad.append("rc/wanduck.c: the init-site marker string is missing")

    # -- 3. QIS_default.cgi lands on "/" ---------------------------------------
    web = rd("httpd/web.c", code=True)
    if web:
        m = re.search(r"\ndo_qis_default\(char \*url, FILE \*stream\)\n\{(.*?)\n\}\n",
                      web, re.S)
        if not m:
            bad.append("httpd/web.c: do_qis_default() not found")
        else:
            body = m.group(1)
            if "QIS_wizard.htm" in body:
                bad.append("httpd/web.c: do_qis_default() redirects into the wizard")
            if 'websRedirect(stream, "/")' not in body:
                bad.append("httpd/web.c: do_qis_default() does not land on /")
        if '{ "QIS_default.cgi", "text/html"' not in web:
            bad.append("httpd/web.c: the QIS_default.cgi row is gone (the wizard's "
                       "keep-alive POST needs a 200 path)")

    # -- 4. the Instant Guard site-to-site flow stays compiled out -------------
    cfg_p = os.path.join(router, ".config")
    if os.path.isfile(cfg_p):
        cfg = open(cfg_p, "r", encoding="utf-8", errors="replace").read()
        if re.search(r"^RTCONFIG_IG_SITE2SITE=y", cfg, re.M):
            bad.append(".config: RTCONFIG_IG_SITE2SITE=y compiles ig_s2s_link.cgi, "
                       "which meta-refreshes into QIS_wizard.htm?flag=site2site "
                       "(an ASUS cloud ticket flow)")

    # -- 5. no new www file names the wizard ----------------------------------
    if os.path.isdir(www):
        for dp, dns, fns in os.walk(www):
            rel_dir = os.path.relpath(dp, www).replace(os.sep, "/")
            rel_dir = "" if rel_dir == "." else rel_dir + "/"
            if rel_dir.startswith(QIS_ALLOWED_DIRS):
                dns[:] = []
                continue
            for fn in fns:
                if not (fn.endswith(QIS_SCAN_EXT) or fn == "Makefile"):
                    continue
                rel = rel_dir + fn
                try:
                    data = open(os.path.join(dp, fn), "rb").read()
                except OSError:
                    continue
                if b"QIS_wizard.htm" in data and rel not in QIS_ALLOWED_FILES:
                    bad.append("www/%s names QIS_wizard.htm and is not on the "
                               "allow-list (a new way into the stock wizard?)" % rel)
        mt = rd("www/require/menuTrees/menuTree.js")
        if mt and re.search(r'index:\s*"menu_QIS"', mt):
            bad.append("www/require/menuTrees/menuTree.js: the menu_QIS entry is back")

    # -- 7. rung B/C (2026-10-15): AP, Media Bridge and Router go to the native
    # step page; the chooser may name the wizard only for Repeater and AiMesh
    # Node; the MLO page's "Get started" goes to the Wireless console. mlo.js
    # sits under sysdep/ (skipped by sub-check 5), so it is read here by name.
    om = rd("www/Advanced_OperationMode_Content.asp", code=True)
    if om:
        for fl in sorted(set(re.findall(r"QIS_wizard\.htm\?flag=([A-Za-z0-9_]+)", om))):
            if fl not in ("amasnode_page", "sitesurvey_rep", "sitesurvey_exp2", "sitesurvey_exp5"):
                bad.append("www/Advanced_OperationMode_Content.asp: flag=%s goes to the stock "
                           "wizard again (Reaper_ModeSetup.asp owns AP / Media Bridge / Router)" % fl)
        for m in ("ap", "mb", "rt"):
            if "/Reaper_ModeSetup.asp?mode=%s'" % m not in om:
                bad.append("www/Advanced_OperationMode_Content.asp: no jump to "
                           "Reaper_ModeSetup.asp?mode=%s" % m)
    # 2026-11-25 (native-UI cutover): the kit chooser, Reaper_OpMode.asp, is held to the same rule
    ko = rd("www/Reaper_OpMode.asp", code=True)
    if ko:
        for fl in sorted(set(re.findall(r"QIS_wizard\.htm\?flag=([A-Za-z0-9_]+)", ko))):
            if fl not in ("amasnode_page", "sitesurvey_rep", "sitesurvey_exp2", "sitesurvey_exp5"):
                bad.append("www/Reaper_OpMode.asp: flag=%s goes to the stock wizard "
                           "(Reaper_ModeSetup.asp owns AP / Media Bridge / Router)" % fl)
        if "/Reaper_ModeSetup.asp?mode=" not in ko:
            bad.append("www/Reaper_OpMode.asp: no jump to Reaper_ModeSetup.asp")
    # 2026-11-26 (native-UI cutover, stage 4a): Add node runs in the kit AiMesh page itself
    ka = rd("www/Reaper_AiMesh.asp", code=True)
    if ka and "QIS_wizard" in ka:
        bad.append("www/Reaper_AiMesh.asp: names the stock wizard again (Add node is the page's own dialog)")
    mlo = rd("www/sysdep/FUNCTION/SDN/SDN/mlo.js", code=True)
    if mlo and "QIS_wizard.htm" in mlo:
        bad.append("www/sysdep/FUNCTION/SDN/SDN/mlo.js: the MLO button goes to the stock wizard again")
    if not os.path.isfile(os.path.join(www, "Reaper_ModeSetup.asp")):
        bad.append("www/Reaper_ModeSetup.asp missing")
    inj = rd("httpd/reaper_inject.c", code=True)
    if inj and '"Reaper_ModeSetup.asp",' not in inj:
        bad.append("httpd/reaper_inject.c: Reaper_ModeSetup.asp is not skip-listed "
                   "(it would be bounced into the shell)")

    # -- 6. install hooks: dashboard bundle stripped, theme sheet appended -----
    mk = rd("www/Makefile")
    if mk:
        if "rm -rf $(INSTALLDIR)/www/dashboard" not in mk:
            bad.append("www/Makefile: the ASUS dashboard bundle is no longer stripped")
        if ('echo "" | cat - $(TOP)/www/reaper_qis.css >> '
                '$(INSTALLDIR)/www/mobile/css/qis.css') not in mk:
            bad.append("www/Makefile: reaper_qis.css is not appended to the wizard's qis.css")
    sheet_p = os.path.join(www, "reaper_qis.css")
    if not os.path.isfile(sheet_p):
        bad.append("www/reaper_qis.css missing (the AiMesh wizard renders ASUS-blue)")
    else:
        raw = open(sheet_p, "rb").read()
        if any(b >= 0x80 for b in raw):
            bad.append("www/reaper_qis.css is not ASCII-only")
        if b"007aff" in raw.lower():
            bad.append("www/reaper_qis.css names the ASUS blue it exists to replace")

    if bad:
        return (False, "%d way(s) into the stock wizard outside AiMesh" % len(bad), bad)
    return (True, "wizard reachable from AiMesh add-node only; QIS_default.cgi -> /, "
                  "no first-use captive, subnet landing -> /, site2site off, "
                  "dashboard stripped, theme sheet appended", [])


# ---------------------------------------------------------------------------
def main(argv):
    if len(argv) != 2:
        sys.stderr.write("usage: reaper_static_checks.py <router-src-dir>\n")
        return 2
    router = argv[1]
    if not os.path.isdir(router):
        sys.stderr.write("error: not a directory: %s\n" % router)
        return 2
    www = os.path.join(router, "www")
    inject_c = os.path.join(router, "httpd", "reaper_inject.c")
    script_dir = os.path.dirname(os.path.abspath(__file__))
    try:
        our = load_our(script_dir)
    except Exception as e:
        sys.stderr.write("error: %s\n" % e)
        return 2

    checks = [
        ("dict-lockstep",      check_dict_lockstep(www)),
        ("www-ascii",          check_www_ascii(www, our)),
        ("control-bytes",      check_control_bytes(www, our)),
        ("js-brace-parity",    check_js_parity(www, our)),
        ("macro-continuation", check_macro_continuation(inject_c)),
        ("pbr-reassert",       check_pbr_reassert(router)),
        ("warden-log-prefix",  check_warden_log_prefixes(router)),
        ("pbr-fwmark-regex",   check_pbr_fwmark_regex(router)),
        ("firstboot-wifi",     check_firstboot_wifi(router)),
        ("factory-reset-fast", check_factory_reset_fast(router)),
        ("fw-beta-channel",    check_fw_beta_channel(router)),
        ("wg-blog-proc",       check_wg_blog_proc(router)),
        ("warden-outbound-log", check_warden_outbound_log(router)),
        ("qis-no-entry",       check_qis_entries(router)),
    ]

    npass = 0
    nfail = 0
    for name, (ok, summary, details) in checks:
        tag = "PASS" if ok else "FAIL"
        print("[%s] %-19s %s" % (tag, name, summary))
        if not ok:
            for d in details[:50]:
                print("        %s" % d)
        if ok:
            npass += 1
        else:
            nfail += 1
    print("reaper_static_checks: %d pass, %d fail (of %d checks)" %
          (npass, nfail, len(checks)))
    return 1 if nfail else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
