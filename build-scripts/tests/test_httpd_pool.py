#!/usr/bin/env python3
"""The web server's connection pool cannot be held by connections that send nothing (review 2026-11-30, A-1).

WHY. httpd keeps up to 128 accepted connections that have not sent a request yet. The stock loop stopped polling its
listeners while that pool was full and ran its expiry pass only on a turn where some socket was readable. 128
connections that sent nothing were therefore never closed and nobody else was accepted: one host could stop the web
interface for as long as it held them, without a login.

WHAT CHANGED (httpd/httpd.c, REAPER-HTTPD-POOL). The expiry pass runs on every turn of the loop; the listeners are
always polled; one peer (an IPv4 address or an IPv6 /64) holds at most REAPER_POOL_PER_PEER waiting connections; when
the pool is full the newcomer takes the place of the oldest waiting connection of the peer that holds the most.

WHAT IT DOES. Cuts the real accept loop and the pool helpers out of httpd.c, wraps them with stubs, builds the result
on the host as a plain-HTTP server on loopback and attacks it: (1) 128 silent connections from one address - a normal
client from another address is answered at once and the pool never holds more than the per-peer limit of them;
(2) 128 silent connections from 128 different addresses - a normal client is answered at once, and after the
connection timeout the pool is empty again. Also pins the three source changes.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router - or no cc)."""
import os, re, shutil, socket, subprocess, sys, tempfile, time

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
HC = os.path.join(SRC, "httpd", "httpd.c") if SRC else ""
if not HC or not os.path.isfile(HC):
    skip("no router tree with httpd/httpd.c (argv[1] or REAPER_ROUTER_SRC)")
CC = shutil.which("cc") or shutil.which("gcc")
if not CC:
    skip("no C compiler on the host")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:700] if detail else ""))

src = open(HC, encoding="latin1").read()
lines = src.split("\n")

# ---- the source changes
check("the pool helpers are there, once", src.count("/* REAPER-HTTPD-POOL-BEGIN") == 1 and src.count("/* REAPER-HTTPD-POOL-END */") == 1)
check("the listeners are polled whatever the pool holds", "if (pool.count < MAX_CONN_ACCEPT) {" not in src)
check("no early return to the wait on a quiet turn (the expiry pass runs every time)",
      not re.search(r"if \(count == 0\)\s*\n\s*continue;", src))
check("a newcomer makes room before it is added",
      0 < src.find("reaper_pool_victim(&pool, &item->usa)") < src.find("/* Add to active connections */"))
mlim = re.search(r"#define REAPER_POOL_PER_PEER\s+(\d+)", src)
check("a per-peer limit below the pool size", bool(mlim) and 0 < int(mlim.group(1)) < 128, mlim and mlim.group(0))
LIMIT = int(mlim.group(1)) if mlim else 24

# ---- cut the loop and the helpers
try:
    start = next(i for i, l in enumerate(lines) if "Loop forever handling requests" in l)
    assert lines[start + 1].strip() == "for (;;) {", lines[start + 1]
    depth, end = 0, None
    for i in range(start + 1, len(lines)):
        depth += lines[i].count("{") - lines[i].count("}")
        if depth == 0:
            end = i; break
    loop = "\n".join(lines[start + 1:end + 1])
    a = src.index("/* REAPER-HTTPD-POOL-BEGIN"); b = src.index("/* REAPER-HTTPD-POOL-END */")
    helpers = src[a:b]
except Exception as e:
    check("the accept loop and the helpers can be cut out of httpd.c", False, repr(e)); loop = helpers = ""

PRE = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <errno.h>
#include <unistd.h>
#include <signal.h>
#include <time.h>
#include <sys/types.h>
#include <sys/socket.h>
#include <sys/select.h>
#include <sys/sysinfo.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include "queue.h"
#define MAX_CONN_ACCEPT 128
#define MAX_CONN_TIMEOUT 5
#define REAPER_CONN_PREAUTH 15
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#define max(a, b) ((a) > (b) ? (a) : (b))
#define HTTPD_DBG(...) do { } while (0)
typedef struct usockaddr { union { struct sockaddr sa; struct sockaddr_in sa_in; }; socklen_t sa_len; } usockaddr;
typedef struct conn_item { TAILQ_ENTRY(conn_item) entry; int fd; usockaddr usa; time_t deadline; FILE *fp; unsigned char looks; } conn_item_t;
typedef struct conn_list { TAILQ_HEAD(, conn_item) head; int count; } conn_list_t;
static const struct linger linger = { 1, 0 };
static FILE *conn_fp;
static conn_list_t pool;
static int check_alive_flag;
static struct timeval alarm_tv;
static long served;
static int reaper_req_authed, x_Setting = 1;	/* review 2026-12-10 A-7: read by the stall count in the loop */
static int reaper_req_session __attribute__((unused));	/* 2026-12-18 REAPER-STALL-SESSION: also read there (test_httpd_session_hostnote_20261218.py) */
static int reaper_ll_known_good(const usockaddr *u) { (void)u; return 0; }
static long uptime(void) { struct sysinfo si; sysinfo(&si); return si.uptime; }
static void reaper_conn_deadline_on(int fd, int s) { (void)fd; (void)s; }
static void reaper_conn_deadline_off(void) { }
static void http_login_cache(usockaddr *u) { (void)u; }
static void logmessage(const char *tag, const char *fmt, ...) { (void)tag; (void)fmt; }
static void handle_request(void)
{
	char line[512];
	if (fgets(line, sizeof(line), conn_fp)) {
		int n = snprintf(line, sizeof(line), "HTTP/1.0 200 OK\r\n\r\nserved %ld pool %d\n", ++served, pool.count);
		if (write(fileno(conn_fp), line, n) != n) { }
	}
}
'''
MAIN = r'''
int main(int argc, char **argv)
{
	int listen_fd[3] = { -1, -1, -1 }, i, int_1 = 1;
	fd_set active_rfds;
	struct sockaddr_in a;

	memset(&a, 0, sizeof(a));
	a.sin_family = AF_INET; a.sin_port = htons(atoi(argv[1])); a.sin_addr.s_addr = htonl(INADDR_ANY);
	listen_fd[0] = socket(AF_INET, SOCK_STREAM, 0);
	setsockopt(listen_fd[0], SOL_SOCKET, SO_REUSEADDR, &int_1, sizeof(int_1));
	if (bind(listen_fd[0], (struct sockaddr *)&a, sizeof(a)) || listen(listen_fd[0], MAX_CONN_ACCEPT)) { perror("bind"); return 1; }
	signal(SIGPIPE, SIG_IGN);
	FD_ZERO(&active_rfds);
	TAILQ_INIT(&pool.head);
	pool.count = 0;
	(void)argc;
'''
POST = "\n\treturn 0;\n}\n"

def ask(port, src_ip="127.0.0.1", timeout=4):
    s = socket.socket(); s.settimeout(timeout)
    try:
        s.bind((src_ip, 0)); s.connect(("127.0.0.1", port))
        s.sendall(b"GET / HTTP/1.0\r\n\r\n")
        d = s.recv(200)
        return d.decode("latin1").strip().split("\n")[-1] if d else "closed, no answer"
    except Exception as e:
        return "NO ANSWER (%s)" % type(e).__name__
    finally:
        s.close()

def silent(port, src_ip):
    s = socket.socket(); s.settimeout(4); s.bind((src_ip, 0)); s.connect(("127.0.0.1", port)); return s

def pool_of(answer):
    m = re.search(r"pool (\d+)", answer); return int(m.group(1)) if m else -1

if loop and helpers:
    with tempfile.TemporaryDirectory() as td:
        c = os.path.join(td, "pool.c"); exe = os.path.join(td, "pool")
        open(c, "w").write(PRE + helpers + MAIN + loop + POST)
        r = subprocess.run([CC, "-O1", "-w", "-I", os.path.join(SRC, "httpd"), "-o", exe, c], capture_output=True, text=True)
        check("the real loop and helpers build on the host", r.returncode == 0, r.stderr[-900:])
        if r.returncode == 0:
            sk = socket.socket(); sk.bind(("127.0.0.1", 0)); port = sk.getsockname()[1]; sk.close()
            srv = subprocess.Popen([exe, str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                time.sleep(0.5)
                first = ask(port)
                check("a normal request is served", first.startswith("served"), first)
                # (1) one address, 128 silent connections
                held = [silent(port, "127.0.0.2") for _ in range(128)]
                time.sleep(0.3)
                t0 = time.time(); a1 = ask(port); dt = time.time() - t0
                check("128 silent connections from one address: a normal client elsewhere is answered at once",
                      a1.startswith("served") and dt < 3, (a1, dt))
                check("... and that address holds no more than its limit (%d)" % LIMIT, 0 <= pool_of(a1) <= LIMIT, a1)
                oks = sum(ask(port).startswith("served") for _ in range(5))
                check("... five more normal requests in a row are all answered", oks == 5, oks)
                for s in held: s.close()
                time.sleep(0.5)
                # (2) 128 addresses, one silent connection each
                held = [silent(port, "127.0.%d.%d" % (1 + i // 200, 2 + i % 200)) for i in range(128)]
                time.sleep(0.3)
                t0 = time.time(); a2 = ask(port); dt = time.time() - t0
                check("128 silent connections from 128 addresses (pool full): a normal client is answered at once",
                      a2.startswith("served") and dt < 3, (a2, dt))
                time.sleep(11)       # two connection timeouts: the expiry pass must have run on quiet turns
                a3 = ask(port)
                check("... and connections that never send anything are closed after the timeout (pool empty again)",
                      a3.startswith("served") and pool_of(a3) == 0, a3)
                for s in held: s.close()
            finally:
                srv.kill(); srv.wait()

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
