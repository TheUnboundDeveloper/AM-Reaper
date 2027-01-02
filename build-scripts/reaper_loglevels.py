#!/usr/bin/env python3
"""reaper_loglevels.py - every log line Reaper's own code writes, and the level it is written at.

  reaper_loglevels.py --list ROUTER_SRC          one row per log call: file, line, level now, tag, text
  reaper_loglevels.py --check ROUTER_SRC TABLE   compare the source with the table; exit 1 when they differ
  reaper_loglevels.py --apply ROUTER_SRC TABLE [--dry-run]   give every call the level the table names

ROUTER_SRC is release/src/router. A log call is
  C       logmessage("tag", "text", ...)                  level = the message_loglevel setting ("notice")
          reaper_log(LOG_ERR, "tag", "text", ...)         its own level (shared/reaper_log.h)
          a macro defined as logmessage / reaper_log with a fixed tag: the macro's level
  shell   logger [-p user.<level>] -t tag "text"          in a script, or inside a C string that rc writes out
          log "text" / loge / logw / logi "text"          the wrappers of wallguard.sh, rnotify.sh and encdns.sh
The daemons (rednsd, rflogd, rpunctd, rtrafd, rmcpd) call syslog() with a level of their own and are not listed.

TABLE (tab separated): file, level, tag, text, reason. A row is found by file, tag and text - never by line number, so
moving code does not break it. A call that has no row, a row that has no call, and a level that differs are reported.
In stock files only the calls named in the table's "stock" rows are Reaper's; --list marks every call there "stock?".
Read: Reaper's own rc/ files, the stock rc/ files in STOCK_C, the scripts in SCRIPTS and the stock files in STOCK_ELSEWHERE
(the OpenVPN import code in libovpn).
"""
import os, re, sys

LEVELS = ("error", "warning", "notice", "info")
C_LEVEL = {"LOG_ERR": "error", "LOG_WARNING": "warning", "LOG_NOTICE": "notice", "LOG_INFO": "info"}
SH_LEVEL = {"err": "error", "error": "error", "warning": "warning", "warn": "warning", "notice": "notice", "info": "info"}
WRAP = {"log": "notice", "loge": "error", "logw": "warning", "logi": "info"}

# Reaper's own files
OWN_C = re.compile(r"^rc/(reaper_\w+|encdns|gatekeeper|rdnshc|rexport|rv6names|rwarden|rwatch|wallguard)\.c$")
SCRIPTS = {"wallguard/wallguard.sh": "wallguard", "wallguard/rnotify.sh": "rnotify", "rednsd/encdns.sh": "encdns",
           "rom/webs_scripts/reaper_webs_update.sh": "", "rom/webs_scripts/reaper_webs_upgrade.sh": ""}
# stock files that also hold lines of ours
STOCK_C = ("rc/services.c", "rc/firewall.c", "rc/wan.c", "rc/qos.c", "rc/ntpd.c", "rc/ssh.c", "rc/sdn.c", "rc/lan.c",
           "rc/init.c", "rc/watchdog.c", "rc/openvpn.c", "rc/rc_ipsec.c", "rc/usb.c", "rc/jffs2.c", "rc/ubifs.c",
           "rc/common.c", "rc/rc.c", "rc/vpnc_fusion.c", "rc/wireguard.c")
# stock files outside rc/ that hold a line of ours
STOCK_ELSEWHERE = ("libovpn/openvpn_options.c",)

STR = re.compile(r'"((?:[^"\\]|\\.)*)"', re.S)


def blank_comments(s):
    """C comments to spaces, newlines kept, strings left alone"""
    def r(m):
        t = m.group(0)
        return t if t[0] in "\"'" else re.sub(r"[^\n]", " ", t)
    return re.sub(r'"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'|/\*.*?\*/|//[^\n]*', r, s, flags=re.S)


def call_args(s, at):
    """the argument text of the call whose '(' is at s[at], and its top-level pieces"""
    depth, i, start, out = 0, at, at + 1, []
    while i < len(s):
        c = s[i]
        if c == '"' or c == "'":
            i += 1
            while i < len(s) and s[i] != c:
                i += 2 if s[i] == "\\" else 1
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if not depth:
                out.append(s[start:i])
                return out, i
        elif c == "," and depth == 1:
            out.append(s[start:i])
            start = i + 1
        i += 1
    return out, i


def literal(piece):
    """a piece of C as text: its string literals joined, macros kept by name"""
    t = re.sub(r'"((?:[^"\\]|\\.)*)"', lambda m: "\x01" + m.group(1) + "\x01", piece, flags=re.S)
    t = "".join(p if i % 2 else re.sub(r"\s+", " ", p).strip() and "{" + re.sub(r"\s+", " ", p).strip() + "}"
                for i, p in enumerate(t.split("\x01")))
    return re.sub(r"\s+", " ", t).strip()


SH_CALL = re.compile(r'(?<![\w/-])logger\s+((?:-p\s+\S+\s+|-t\s+\S+\s+|-s\s+|--\s+)*)')


def sh_text(rest):
    """the message of a logger / log call: the quoted word, else up to the end of the command"""
    rest = rest.lstrip()
    if rest[:1] in "\"'":
        q, i, depth = rest[0], 1, 0
        while i < len(rest) and (rest[i] != q or depth):        # a quote inside $( ) does not end the word
            if q == '"' and rest.startswith("$(", i):
                depth += 1
                i += 1
            elif depth and rest[i] in "()":
                depth += 1 if rest[i] == "(" else -1
            elif rest[i] == "\\" and q == '"':
                i += 1
            i += 1
        return rest[1:i]
    return re.split(r"\s*(?:;|\||&&|>|\n)", rest, 1)[0]


def sh_calls(text, line0, deftag, wrappers, offsets=False):
    where = (lambda at: at) if offsets else (lambda at: line0 + text.count("\n", 0, at))
    for m in SH_CALL.finditer(text):
        opts = m.group(1)
        p, t = re.search(r"-p\s+(\S+)", opts), re.search(r"-t\s+(\S+)", opts)
        lvl = SH_LEVEL.get(p.group(1).split(".")[-1], "?") if p else "notice"
        msg = sh_text(text[m.end():])
        if msg in ("$*", "$1", "$@", "lists: $*") or (not opts and not msg):
            continue        # the wrapper itself
        yield where(m.start()), lvl, (t.group(1).strip("\"'") if t else deftag), msg
    if wrappers:
        for m in re.finditer(r"(?:^|\\n|[;&|{()]|\bthen|\bdo|\belse)\s*(log[ewi]?)\s+(?=[\"'])", text, re.M):
            yield where(m.start(1)), WRAP[m.group(1)], deftag, sh_text(text[m.end():])


def norm(t):
    return re.sub(r"\s+", " ", t.replace("\\n", " ").replace('\\"', '"').replace("\t", " ")).strip()


LOG_MACRO = re.compile(r'#define\s+(\w+)\(\.\.\.\)[^\n]*?\b(logmessage|reaper_log)\(\s*(LOG_\w+\s*,\s*)?"([^"]+)"\s*,\s*__VA_ARGS__\s*\)')


def c_calls(src, spans=False):
    """(line, level, tag, text) for every log call; spans=True adds the kind ('c', 'macro', 'sh') and, for 'c', the
    offsets of the name and of the format: s[name_start:fmt_start] is what --apply rewrites"""
    s = blank_comments(src)
    macro = {}
    for m in LOG_MACRO.finditer(s):          # a macro that logs with a fixed tag (and level): rc/reaper_fw.c's RFW_*LOG
        macro[m.group(1)] = (C_LEVEL.get((m.group(3) or "").strip(" ,"), "notice"), m.group(4))
    names = "|".join(["logmessage(?:_normal)?", "reaper_log"] + [re.escape(k) for k in macro])
    for m in re.finditer(r"(?<![\w.])(%s)\s*\(" % names, s):
        if s[s.rfind("\n", 0, m.start()) + 1:m.start()].lstrip().startswith("#"):
            continue        # a #define or #undef line
        a, _ = call_args(s, m.end() - 1)
        line = s.count("\n", 0, m.start()) + 1
        if "__VA_ARGS__" in "".join(a) or not a:
            continue
        if m.group(1) in macro:
            lvl, tag = macro[m.group(1)]
            out = (line, lvl, tag, literal(a[0]))
            yield out + (("macro", None),) if spans else out
            continue
        if m.group(1) == "reaper_log":
            if len(a) < 3 or re.match(r"\s*(const\s+)?(int|char)\b", a[0]):
                continue
            out, fmt = (line, C_LEVEL.get(a[0].strip(), "?"), literal(a[1]), literal(a[2])), 2
        elif len(a) >= 2 and not re.match(r"\s*(const\s+)?char\b", a[0]):
            out, fmt = (line, "notice", literal(a[0]), literal(a[1])), 1
        else:
            continue
        if spans:
            at = m.end() + sum(len(x) + 1 for x in a[:fmt - 1])   # the tag argument starts here
            out += (("c", (m.start(), at)),)
        yield out
    # shell that rc writes out: the string literals, joined the way the compiler joins them; a macro between two of
    # them (a path, a chain name) stays in the text by its name
    for run in literal_runs(s):
        joined, lines = "", []
        for at, text, is_str in run:
            lines.append((len(joined), s.count("\n", 0, at) + 1))
            joined += text.replace('\\"', '"').replace("\\\\", "\\") if is_str else "{%s}" % text
        own_log = re.search(r'\blog[ewi]?(?:\(\)| ")', joined)
        if "logger " not in joined and not own_log:
            continue
        # a generated script with a log function of its own: rc/reaper_fw.c's country / ASN lists
        for pos, lvl, tag, msg in sh_calls(joined, 0, "reaper_fw", bool(own_log), offsets=True):
            out = (max(l for o, l in lines if o <= pos), lvl, tag, msg)
            yield out + (("sh", None),) if spans else out


RUN_TOK = re.compile(r'"((?:[^"\\\n]|\\.)*)"|\'(?:[^\'\\\n]|\\.)*\'|([A-Za-z_]\w*)|(\s+)|(.)', re.S)


def literal_runs(s):
    """runs of string literals with nothing but white space and upper-case macro names between them"""
    run, held = [], []
    for m in RUN_TOK.finditer(s):
        if m.group(1) is not None:
            run += held + [(m.start(), m.group(1), True)]
            held = []
        elif m.group(3):
            continue
        elif run and m.group(2) and m.group(2).upper() == m.group(2):
            held.append((m.start(), m.group(2), False))
        else:
            if run:
                yield run
            run, held = [], []
    if run:
        yield run


def collect(src):
    rows = []
    rc = os.path.join(src, "rc")
    files = sorted("rc/" + f for f in os.listdir(rc) if f.endswith(".c"))
    for f in files:
        own = bool(OWN_C.match(f))
        if not own and f not in STOCK_C:
            continue
        with open(os.path.join(src, f), encoding="utf-8", errors="replace") as h:
            for line, lvl, tag, msg in c_calls(h.read()):
                rows.append((f, line, lvl, norm(tag), norm(msg), own))
    for f in STOCK_ELSEWHERE:
        p = os.path.join(src, f)
        if not os.path.isfile(p):
            continue
        with open(p, encoding="utf-8", errors="replace") as h:
            for line, lvl, tag, msg in c_calls(h.read()):
                rows.append((f, line, lvl, norm(tag), norm(msg), False))
    for f, tag in SCRIPTS.items():
        p = os.path.join(src, f)
        if not os.path.isfile(p):
            continue
        with open(p, encoding="utf-8", errors="replace") as h:
            t = re.sub(r"(?m)^[ \t]*#.*$", "", h.read())
        for line, lvl, tg, msg in sh_calls(t, 1, tag, tag != ""):
            rows.append((f, line, lvl, norm(tg), norm(msg), True))
    return rows


def read_table(path):
    out = {}
    with open(path, encoding="utf-8") as h:
        for n, l in enumerate(h, 1):
            l = l.rstrip("\n")
            if not l or l.startswith("#"):
                continue
            c = l.split("\t")
            if len(c) != 5 or c[1] not in LEVELS:
                sys.exit("%s:%d: not a row: %s" % (path, n, l[:120]))
            out[(c[0], c[2], c[3])] = (c[1], c[4])
    return out


def check(src, table):
    want, seen, bad = read_table(table), set(), []
    for f, line, lvl, tag, msg, own in collect(src):
        k = (f, tag, msg)
        if k not in want:
            if own:
                bad.append("%s:%d: no row in the table: [%s] %s" % (f, line, tag, msg[:110]))
            continue
        seen.add(k)
        if want[k][0] != lvl:
            bad.append("%s:%d: written at %s, the table says %s: [%s] %s" % (f, line, lvl, want[k][0], tag, msg[:90]))
    bad += ["%s: the table's line is gone from the source: [%s] %s" % (k[0], k[1], k[2][:110]) for k in want if k not in seen]
    return bad, len(seen)


LOGGER_P = {"error": "user.err", "warning": "user.warning", "info": "user.info"}
WRAP_OF = {"notice": "log", "error": "loge", "warning": "logw", "info": "logi"}


def apply(src, table, dry=False):
    """rewrite every call whose level differs from the table; returns (changed files, problems)"""
    want, done, bad = read_table(table), {}, []
    for f in sorted({k[0] for k in want}):
        p = os.path.join(src, f)
        if not os.path.isfile(p):
            bad.append("%s: not found" % f)
            continue
        with open(p, encoding="utf-8", errors="surrogateescape", newline="") as h:
            text = h.read()
        if f.endswith(".c"):
            calls = list(c_calls(text, spans=True))
        else:
            calls = [c + (("sh", None),) for c in sh_calls(re.sub(r"(?m)^[ \t]*#.*$", "", text), 1, SCRIPTS.get(f, ""), SCRIPTS.get(f, "") != "")]
        cuts, lines, todo = [], text.split("\n"), {}
        for line, lvl, tag, msg, (kind, span) in calls:
            k = (f, norm(tag), norm(msg))
            if k not in want or want[k][0] == lvl:
                continue
            to = want[k][0]
            if kind == "c":
                cuts.append((span[0], span[1], "logmessage(" if to == "notice" else "reaper_log(%s, " % {v: k for k, v in C_LEVEL.items()}[to]))
            elif kind == "sh":
                todo.setdefault((line, msg), []).append(to)
            else:
                bad.append("%s:%d: a macro logs at %s, the table says %s - change the macro: [%s] %s" % (f, line, lvl, to, tag, msg[:80]))
        # C calls: from the end, so the offsets stay right
        for a, b, new in sorted(cuts, reverse=True):
            text = text[:a] + new + text[b:]
        lines = text.split("\n")
        # shell calls: on their line, found by their text; the logger or the log function before it gets the level
        for (line, msg), tos in sorted(todo.items(), reverse=True):
            l = lines[line - 1]
            esc = msg.replace("\\", "\\\\").replace('"', '\\"') if f.endswith(".c") else msg
            hits = []
            for n in range(len(esc), min(len(esc), 12) - 1, -1):     # the whole text first, then shorter, never under 12
                hits = [m.start() for m in re.finditer(re.escape(esc[:n]), l)]
                if len(hits) == len(tos):
                    break
            if len(hits) != len(tos):
                bad.append("%s:%d: the text was not found on its line once a call: %s" % (f, line, msg[:90]))
                continue
            for at, to in sorted(zip(hits, tos), reverse=True):
                calls_before = list(re.finditer(r'(?<![\w/-])logger\s+((?:-p\s+\S+\s+)?)|(?<![\w-])(log[ewi]?)(?=\s+\\?["\'])', l[:at]))
                if not calls_before:
                    bad.append("%s:%d: no logger before the text: %s" % (f, line, msg[:90]))
                    continue
                c = calls_before[-1]
                if c.group(2):
                    l = l[:c.start(2)] + WRAP_OF[to] + l[c.end(2):]
                else:
                    o = c.start(1)
                    l = l[:o] + ("" if to == "notice" else "-p %s " % LOGGER_P[to]) + l[c.end(1):]
            lines[line - 1] = l
        new = "\n".join(lines)
        if new != (open(p, encoding="utf-8", errors="surrogateescape", newline="").read()):
            done[f] = 1
            if not dry:
                with open(p, "w", encoding="utf-8", errors="surrogateescape", newline="") as h:
                    h.write(new)
    return sorted(done), bad


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) == 3 and sys.argv[1] == "--list":
        for f, line, lvl, tag, msg, own in collect(sys.argv[2]):
            print("\t".join((f, str(line), lvl, tag, msg, "own" if own else "stock?")))
    elif len(sys.argv) == 4 and sys.argv[1] == "--check":
        b, n = check(sys.argv[2], sys.argv[3])
        print("\n".join(b + ["log levels: %d line(s) as the table says, %d problem(s)" % (n, len(b))]))
        sys.exit(1 if b else 0)
    elif len(sys.argv) in (4, 5) and sys.argv[1] == "--apply":
        files, b = apply(sys.argv[2], sys.argv[3], len(sys.argv) == 5 and sys.argv[4] == "--dry-run")
        print("\n".join(b + ["changed: %s" % (" ".join(files) or "nothing")]))
        sys.exit(1 if b else 0)
    else:
        sys.exit(__doc__)
