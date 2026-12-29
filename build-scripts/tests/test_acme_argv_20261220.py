#!/usr/bin/env python3
"""acme.sh hands curl its request headers and the address in a root-only config file, never as arguments
(review 2026-12-20, D-1, REAPER-ARGV).

WHY. A DNS provider's token is in a request header (Cloudflare, deSEC) or in the address (DuckDNS). acme.sh passed
both to curl as arguments, and the arguments of a running program can be read by every local account
(/proc/<pid>/cmdline) - while every certificate request, not only the DNS method, goes through the same two
functions, _post and _get.

WHAT IT DOES. Sources the tree's acme.sh (without its last line) and calls _post / _get 88 times - five methods,
with and without a body, a content type and base64, two addresses, header values with a quote, a backslash and a
blank - against a stand-in curl that records what it was given. For every call: exactly one curl call; the request
(method, headers, address, body) is the one asked for; no canary secret is among curl's arguments; the config file
was mode 0600 and is gone afterwards. Run under the host's sh and, when the staged image and qemu-arm-static are
there, under the image's own BusyBox ash. REAPER_ACME_OLD=<an older acme.sh> also compares every request with the
one that file made.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import json, os, shlex, subprocess, sys, tempfile, itertools, stat
def skip(msg):
    print("SKIP: " + msg); sys.exit(77)
SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
new = os.path.join(SRC, "acme.sh", "acme.sh") if SRC else ""
if not new or not os.path.isfile(new):
    skip("no router tree with acme.sh/acme.sh (argv[1] or REAPER_ROUTER_SRC)")
old = os.environ.get("REAPER_ACME_OLD") or None      # an older acme.sh to compare request by request (optional)
shell = "sh"
import shutil
_FS = os.path.normpath(os.path.join(SRC, "..", "..", "src-rt-5.04behnd.4916", "targets", "96813GW", "fs"))
_Q = shutil.which("qemu-arm-static")
SHELLS = ["sh"] + (["%s -L %s %s ash" % (_Q, _FS, os.path.join(_FS, "bin", "busybox"))] if _Q and os.path.isfile(os.path.join(_FS, "bin", "busybox")) else [])

STUB = r'''#!/usr/bin/env python3
import json, os, sys
a = sys.argv[1:]
if "--help" in a or "--version" in a:
    print("curl 8.0.0 (stand-in)\n --retry-all-errors\n -g, --globoff\n --connect-timeout"); sys.exit(0)
req = {"X": None, "I": False, "H": [], "url": None, "data": None, "ua": None, "flags": [], "argv": a}
def unq(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
        o, i, v = "", 0, v[1:-1]
        while i < len(v):
            if v[i] == "\\" and i + 1 < len(v): o += {"t": "\t", "n": "\n", "r": "\r", "v": "\v"}.get(v[i + 1], v[i + 1]); i += 2
            else: o += v[i]; i += 1
        return o
    return v
i = 0
while i < len(a):
    x = a[i]
    if x in ("-H",): req["H"].append(a[i + 1]); i += 2
    elif x == "-X": req["X"] = a[i + 1]; i += 2
    elif x == "--data": req["data"] = a[i + 1]; i += 2
    elif x == "--user-agent": req["ua"] = a[i + 1]; i += 2
    elif x in ("--dump-header", "--connect-timeout", "--cacert", "--capath", "--trace-ascii", "--retry"): req["flags"].append(x + ("=" + a[i + 1] if x == "--connect-timeout" else "")); i += 2
    elif x == "-K":
        st = os.stat(a[i + 1]); req["kmode"] = oct(st.st_mode & 0o777)
        for line in open(a[i + 1], encoding="utf-8", errors="replace").read().split("\n"):
            if " = " not in line: continue
            k, v = line.split(" = ", 1)
            if k == "header": req["H"].append(unq(v))
            elif k == "url": req["url"] = unq(v)
        i += 2
    elif x == "-I": req["I"] = True; i += 1
    elif x.startswith("-"): req["flags"].append(x); i += 1
    else: req["url"] = x; i += 1
req["H"] = sorted(h for h in req["H"] if h)
req["flags"] = sorted(req["flags"])
open(os.environ["CAP"], "a").write(json.dumps(req) + "\n")
sys.stdout.write("answer-body")
'''
CAN = ("CANARYhdr", "CANARYurl")
H1 = 'Authorization: Bearer CANARYhdr"q\\x y'
URLS = ["https://api.example.com/client/v4/zones?name=example.org&per_page=50",
        "https://www.example.org/update?domains=a&token=CANARYurl&txt=x%20y&clear=[1]"]
def run(script, func_call, env_extra):
    T = tempfile.mkdtemp(prefix="acmerp_")
    os.mkdir(os.path.join(T, "bin")); os.mkdir(os.path.join(T, "home"))
    sp = os.path.join(T, "bin", "curl"); open(sp, "w").write(STUB); os.chmod(sp, 0o755)
    lib = os.path.join(T, "lib.sh")
    src = open(script, encoding="utf-8", errors="replace").read().rstrip("\n").split("\n")
    assert src[-1].strip() == 'main "$@"', src[-1]
    open(lib, "w", encoding="utf-8").write("\n".join(src[:-1]) + "\n")
    drv = os.path.join(T, "drv.sh")
    open(drv, "w").write(". %s\n_H1=%s\n_H2='X-Auth-Email: a@example.com'\n_H3=''\n_H4=''\n_H5='Accept: application/json'\n%s\necho \"rc=$?\"\n"
                         % (shlex.quote(lib), shlex.quote(H1), func_call))
    cap = os.path.join(T, "cap")
    env = {"PATH": os.path.join(T, "bin") + ":/usr/bin:/bin", "HOME": os.path.join(T, "home"), "CAP": cap,
           "LE_WORKING_DIR": os.path.join(T, "home"), "LE_CONFIG_HOME": os.path.join(T, "home")}
    env.update(env_extra)
    r = subprocess.run(shlex.split(shell) + [drv], env=env, capture_output=True, text=True, timeout=120)
    reqs = [json.loads(l) for l in open(cap).read().split("\n") if l] if os.path.exists(cap) else []
    left = [f for f in os.listdir(os.path.join(T, "home")) if f.startswith(".acme-curl")]
    return reqs, r.stdout, r.stderr, left
def canon(q):
    return {k: q.get(k) for k in ("X", "I", "H", "url", "data", "ua", "flags")}
fails = 0; n = 0
def check(name, cond, detail=""):
    global fails, n
    n += 1
    if not cond:
        fails += 1; print("FAIL " + name + (" - " + str(detail)[:500] if detail else ""))
cases = []
for url, method, b64, body, ctype in itertools.product(URLS, ("", "POST", "PUT", "DELETE", "HEAD"), ("", "1"), ("", '{"type":"TXT","content":"a b\\"c"}'), ("", "application/json")):
    cases.append(("_post %s %s %s %s %s" % tuple(shlex.quote(x) for x in (body, url, b64, method, ctype)), url, method or "POST", body, ctype))
for url, oh, t in itertools.product(URLS, ("", "1"), ("", "5")):
    cases.append(("_get %s %s %s" % tuple(shlex.quote(x) for x in (url, oh, t)), url, "GET", "", ""))
for shell in SHELLS:
    for call, url, method, body, ctype in cases:
        rn, out, err, left = run(new, call, {})
        check("[%s] one curl call: " % shell.split()[-1] + call, len(rn) == 1, (len(rn), err[-300:]))
        if len(rn) != 1: continue
        q = rn[0]
        want_h = sorted(h for h in (H1, "X-Auth-Email: a@example.com", "Accept: application/json") + (("Content-Type: " + ctype,) if ctype and call.startswith("_post") else ()))
        check("the request is the one asked for: " + call, q["url"] == url and q["H"] == want_h and (q["data"] or "") == body, (q["url"], q["H"], q["data"]))
        check("no secret among curl's arguments: " + call, not any(c in a for c in CAN for a in q["argv"]), [a for a in q["argv"] if any(c in a for c in CAN)])
        check("the config file was readable by root only and is gone afterwards: " + call, q.get("kmode") == "0o600" and not left, (q.get("kmode"), left))
        if old:
            ro, _, erro, _ = run(old, call, {})
            check("same request as the older file made: " + call, len(ro) == 1 and canon(ro[0]) == canon(q),
                  (canon(ro[0]) if ro else erro[-200:], canon(q)))
print("%d checks, %d failed (%d calls x %d shell(s)%s)" % (n, fails, len(cases), len(SHELLS), ", compared with the older file" if old else ""))
sys.exit(1 if fails else 0)
