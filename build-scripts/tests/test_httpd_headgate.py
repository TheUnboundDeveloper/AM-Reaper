#!/usr/bin/env python3
"""The web server is not held by connections that start a request and stop (review 2026-12-10, A-7).

WHY. httpd serves one connection at a time and read a request with blocking calls as soon as its first byte was
there. One byte and nothing more held it for 5 s; two such connections a second from one address held it for good -
with no login. The same worked with a whole request line and no empty line, with a head that announces a body and
sends none, and with a request for a large pre-login file that is never read.

WHAT CHANGED (httpd/httpd.c).
  REAPER-HTTPD-HEADGATE  plain HTTP: a connection stays in the pool until its whole head, and its body up to 64 kB,
                         is in the socket buffer (MSG_PEEK; SO_RCVLOWAT so that it waits without a busy loop).
  REAPER-HTTPD-STALL     both listeners: time a request holds the server before the login check is counted against
                         its address; 12 s of it within a minute and the address's connections are closed on
                         arrival for 30 s, doubling to 10 minutes. A remembered good login is never counted.
  (httpd/web.c)          before the login check no more than 64 kB of a body is read.

WHAT IT DOES. Cuts the pool helpers, the accept loop and the pre-login deadline out of httpd.c, text unchanged,
wraps them with stubs (the stub request handler reads and writes the socket with the calls and in the order of the
real one), builds a plain-HTTP server on loopback and attacks it. About one minute.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router - or no cc)."""
import os, re, shutil, socket, struct, subprocess, sys, tempfile, threading, time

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
web = open(os.path.join(SRC, "httpd", "web.c"), encoding="latin1").read()
lines = src.split("\n")

# ---- the source changes
check("the gate and the stall count are inside the pool block (this test and test_httpd_pool.py cut that block)",
      0 < src.find("/* REAPER-HTTPD-POOL-BEGIN") < src.find("static int reaper_head_ready(conn_item_t *item)")
      < src.find("static void reaper_stall_after(") < src.find("/* REAPER-HTTPD-POOL-END */"))
check("the gate looks without taking (MSG_PEEK | MSG_DONTWAIT) and waits through SO_RCVLOWAT",
      "MSG_PEEK | MSG_DONTWAIT" in src and src.count("SO_RCVLOWAT") >= 3)
m = re.search(r"ready = reaper_head_ready\(item\);.*?handle_request\(\);", src, re.S)
check("in the loop the gate comes before handle_request(), and only the plain-HTTP listener is gated",
      bool(m) and "if (ready && !do_ssl)" in src)
check("the handler is entered on `ready > 0` only (an expired or refused connection is reset, never handled)",
      "if (ready > 0) {\n\t\t\t\tt0 = uptime();" in src and "if (FD_ISSET(item->fd, &rfds)) {\n\t\t\t\treaper_conn_deadline_on" not in src)
check("the stall count runs after handle_request() and after the TLS handshake, both of its ways out",
      src.count("reaper_stall_after(&item->usa, t0, !x_Setting);") == 2 and
      "reaper_stall_after(&item->usa, t0, reaper_req_authed || reaper_req_session || !x_Setting);" in src)   # 2026-12-18 REAPER-STALL-SESSION
check("the login flag is cleared before each request is handled (a request that ends early cannot inherit a login)",
      re.search(r"reaper_req_authed = 0;[^\n]*\n\t+reaper_req_session = 0;[^\n]*\n\t+handle_request\(\);", src) is not None)
check("a refused address is closed on arrival, before it takes a pool place",
      0 < src.find("if (reaper_stall_held(&item->usa, tv.tv_sec)) {") < src.find("/* Add to active connections */"))
check("a remembered good login is never counted or refused",
      "static int reaper_ll_known_good(const usockaddr *u)\n{" in src and src.count("reaper_ll_known_good(u)") >= 2)
check("web.c: before the login check no more of a body is read than the gate waited for",
      "if (!reaper_req_authed && len > 65536 - got)" in web)

# ---- cut
try:
    start = next(i for i, l in enumerate(lines) if "Loop forever handling requests" in l)
    assert lines[start + 1].strip() == "for (;;) {", lines[start + 1]
    depth, end = 0, None
    for i in range(start + 1, len(lines)):
        depth += lines[i].count("{") - lines[i].count("}")
        if depth == 0:
            end = i; break
    loop = "\n".join(lines[start + 1:end + 1])
    helpers = src[src.index("/* REAPER-HTTPD-POOL-BEGIN"):src.index("/* REAPER-HTTPD-POOL-END */")]
    d0 = next(i for i, l in enumerate(lines) if l.startswith("#define REAPER_CONN_PREAUTH"))
    d1 = next(i for i, l in enumerate(lines) if "reaper-conn-deadline: end" in l)
    deadline = "\n".join(lines[d0:d1 + 1])
except Exception as e:
    check("the loop, the pool block and the pre-login deadline can be cut out of httpd.c", False, repr(e)); loop = helpers = deadline = ""

PRE = r'''
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <errno.h>
#include <unistd.h>
#include <signal.h>
#include <time.h>
#include <stdarg.h>
#include <sys/types.h>
#include <sys/socket.h>
#include <sys/select.h>
#include <sys/sysinfo.h>
#include <sys/time.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include "queue.h"
#define MAX_CONN_ACCEPT 128
#define MAX_CONN_TIMEOUT 5
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#define max(a, b) ((a) > (b) ? (a) : (b))
#define HTTPD_DBG(...) do { } while (0)
typedef struct usockaddr { union { struct sockaddr sa; struct sockaddr_in sa_in; }; socklen_t sa_len; } usockaddr;
typedef struct conn_item { TAILQ_ENTRY(conn_item) entry; int fd; usockaddr usa; time_t deadline; FILE *fp; unsigned char looks; } conn_item_t;
typedef struct conn_list { TAILQ_HEAD(, conn_item) head; int count; } conn_list_t;
static const int int_1 = 1;
static const struct linger linger = { 1, 0 };
static FILE *conn_fp;
static conn_list_t pool;
static int check_alive_flag;
static struct timeval alarm_tv;
static long served;
static int reaper_req_authed, x_Setting = 1;
static int reaper_req_session;	/* 2026-12-18 REAPER-STALL-SESSION */
static struct in_addr cur_peer, good_peer;
static long uptime(void) { struct sysinfo si; sysinfo(&si); return si.uptime; }
static void logmessage(const char *tag, const char *fmt, ...)
{
	va_list ap; (void)tag;
	va_start(ap, fmt); fprintf(stderr, "[log] "); vfprintf(stderr, fmt, ap); fprintf(stderr, "\n"); fflush(stderr); va_end(ap);
}
static void http_login_cache(usockaddr *u) { cur_peer = u->sa_in.sin_addr; }
static int reaper_ll_known_good(const usockaddr *u) { return good_peer.s_addr && u->sa_in.sin_addr.s_addr == good_peer.s_addr; }
@@DEADLINE@@
/* the socket calls of handle_request(), in its order: request line, header lines to the empty line, then - as
 * do_html_post_and_get() - one fgets of up to Content-Length bytes and the bounded drain, then the answer */
static void handle_request(void)
{
	static char line[10000], body[65535], pad[65536];
	char *cur, first[256];
	int cl = 0, n, i;

	reaper_req_authed = 0;
	if (fgets(line, sizeof(line), conn_fp) == NULL)
		return;
	snprintf(first, sizeof(first), "%s", line);
	cur = line + strlen(line) + 1;
	while (cur < line + sizeof(line) && fgets(cur, line + sizeof(line) - cur, conn_fp) != NULL) {
		if (*cur == '\0' || strcmp(cur, "\n") == 0 || strcmp(cur, "\r\n") == 0)
			break;
		if (strncasecmp(cur, "Content-Length:", 15) == 0)
			cl = strtoul(cur + 15, NULL, 0);
		cur += strlen(cur);
	}
	if (!strchr(first, '\n') || !strchr(first, ' ')) {
		fputs("HTTP/1.0 400 Bad Request\r\n\r\n", conn_fp);
		return;
	}
	if (fgets(body, cl + 1 < (int)sizeof(body) ? cl + 1 : (int)sizeof(body), conn_fp)) {
		int len = cl - (int)strlen(body);
		if (!reaper_req_authed && len > 65536 - (int)strlen(body)) len = 65536 - (int)strlen(body);
		while (len-- > 0 && fgetc(conn_fp) != EOF)
			;
	}
	if (strstr(first, " /login"))
		good_peer = cur_peer;
	n = snprintf(line, sizeof(line), "HTTP/1.0 200 OK\r\n\r\nserved %ld pool %d\n", ++served, pool.count);
	if (fwrite(line, 1, n, conn_fp) != (size_t)n)
		return;
	if (strstr(first, " /big"))		/* a pre-login file larger than the send buffer */
		for (i = 0; i < 64; i++)
			if (fwrite(pad, 1, sizeof(pad), conn_fp) != sizeof(pad) || fflush(conn_fp))
				break;
}
'''
MAIN = r'''
int main(int argc, char **argv)
{
	int listen_fd[3] = { -1, -1, -1 }, i;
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

def ask(port, timeout=4, src_ip="127.0.0.1", parts=(b"GET / HTTP/1.0\r\n\r\n",), gap=0.0, halfclose=False):
    s = socket.socket(); s.settimeout(timeout); t = time.time()
    try:
        s.bind((src_ip, 0)); s.connect(("127.0.0.1", port))
        for k, p in enumerate(parts):
            if k:
                time.sleep(gap)
            s.sendall(p)
        if halfclose:
            s.shutdown(socket.SHUT_WR)
        d = s.recv(200)
        r = d.decode("latin1").strip().split("\n")[-1] if d else "closed, no answer"
    except Exception as e:
        r = "NO ANSWER (%s)" % type(e).__name__
    finally:
        s.close()
    return r, time.time() - t

class Attack(threading.Thread):
    """`rate` new connections a second from `naddr` addresses 127.0.1.N, each sends `payload` and then nothing"""
    def __init__(self, port, payload, rate, naddr):
        super().__init__(daemon=True)
        self.port, self.payload, self.rate, self.naddr, self.stop, self.held = port, payload, rate, naddr, False, []
    def run(self):
        n = 0
        while not self.stop:
            try:
                s = socket.socket(); s.settimeout(3); s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
                s.bind(("127.0.1.%d" % (1 + n % self.naddr), 0)); s.connect(("127.0.0.1", self.port)); s.sendall(self.payload)
                self.held.append(s)
            except Exception:
                pass
            n += 1
            time.sleep(1.0 / self.rate)
    def end(self):
        self.stop = True; self.join(3)
        for s in self.held:
            try: s.close()
            except Exception: pass

class ShortStall(threading.Thread):
    """review 2026-12-20 A-1: one address, a few connections at a time. Each asks for /big, takes the first bytes (the
    server has begun to answer it), reads nothing for `stall` seconds, resets and opens the next. No single request
    holds the server for long; together they held it for good, and nothing was counted (whole seconds, from 4 s on)."""
    def __init__(self, port, src_ip, stall):
        super().__init__(daemon=True)
        self.port, self.src_ip, self.stall, self.stop = port, src_ip, stall, False
    def run(self):
        while not self.stop:
            try:
                s = socket.socket(); s.settimeout(60); s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
                s.bind((self.src_ip, 0)); s.connect(("127.0.0.1", self.port)); s.sendall(b"GET /big HTTP/1.0\r\n\r\n")
                if s.recv(64):
                    time.sleep(self.stall)
                s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0)); s.close()
            except Exception:
                time.sleep(0.2)

def cpu(pid):
    f = open("/proc/%d/stat" % pid).read().rsplit(")", 1)[1].split()
    return (int(f[11]) + int(f[12])) / os.sysconf("SC_CLK_TCK")

if loop and helpers and deadline:
    with tempfile.TemporaryDirectory() as td:
        c = os.path.join(td, "gate.c"); exe = os.path.join(td, "gate"); logf = os.path.join(td, "log")
        open(c, "w", encoding="latin1").write(PRE.replace("@@DEADLINE@@", deadline) + helpers + MAIN + loop + POST)
        r = subprocess.run([CC, "-O1", "-w", "-I", os.path.join(SRC, "httpd"), "-o", exe, c], capture_output=True, text=True)
        check("the real loop, pool block and deadline build on the host", r.returncode == 0, r.stderr[-900:])
        if r.returncode == 0:
            sk = socket.socket(); sk.bind(("127.0.0.1", 0)); port = sk.getsockname()[1]; sk.close()
            srv = subprocess.Popen([exe, str(port)], stdout=subprocess.DEVNULL, stderr=open(logf, "w"))
            try:
                time.sleep(0.5)
                a, dt = ask(port)
                check("a normal request is served", a.startswith("served"), a)
                a, dt = ask(port, parts=(b"GET / HT", b"TP/1.0\r\nHost: x\r\n\r\n"), gap=1.0)
                check("a head that arrives in two segments a second apart is served", a.startswith("served") and dt < 2.5, (a, dt))
                a, dt = ask(port, parts=(b"POST /a.cgi HTTP/1.0\r\nContent-Length: 11\r\n\r\n", b"hello=world"), gap=1.0)
                check("a POST whose body follows its head a second later is served", a.startswith("served") and dt < 2.5, (a, dt))
                c0 = cpu(srv.pid)
                a, dt = ask(port, parts=(b"G",), halfclose=True)
                check("one byte, then the client closes its side: answered at once (no wait, no busy loop)", dt < 1.0 and "served" not in a, (a, dt))
                # (1) reviewer A's attack: one address, two connections a second, one byte each
                at = Attack(port, b"G", 2, 1); at.start(); time.sleep(6)       # past the 5 s one such connection used to cost
                res = [ask(port, timeout=3) for _ in range(4)]
                at.end()
                check("one-byte connections, 2 a second from one address: four normal requests in a row are answered at once",
                      all(x[0].startswith("served") and x[1] < 2 for x in res), res)
                # (2) a head that announces a body and sends none, from 30 addresses, 10 a second
                at = Attack(port, b"POST /x.cgi HTTP/1.0\r\nContent-Length: 100\r\n\r\n", 10, 30); at.start(); time.sleep(6)
                res = [ask(port, timeout=3) for _ in range(4)]
                at.end()
                check("heads without their body, 10 a second from 30 addresses: four normal requests in a row are answered at once",
                      all(x[0].startswith("served") and x[1] < 2 for x in res), res)
                check("waiting connections cost no processor time (no busy loop on a half-sent request)", cpu(srv.pid) - c0 < 1.0, cpu(srv.pid) - c0)
                # (3) what the gate cannot see: a whole request for a large pre-login file that is never read
                at = Attack(port, b"GET /big HTTP/1.0\r\n\r\n", 2, 1); at.start()
                t0 = time.time(); closed = False
                while time.time() - t0 < 30 and not closed:
                    time.sleep(1)
                    closed = "are closed on arrival for 30 s" in open(logf).read()
                check("answers that are never read, from one address: its connections are closed on arrival within 30 s (one log line)",
                      closed and open(logf).read().count("closed on arrival") == 1, open(logf).read()[-300:])
                res = [ask(port, timeout=3) for _ in range(4)]
                check("... and while that attack goes on, four normal requests in a row are answered at once",
                      all(x[0].startswith("served") and x[1] < 2 for x in res), res)
                a, dt = ask(port, src_ip="127.0.1.1")
                check("... a request from the refused address is not served", not a.startswith("served"), a)
                at.end()
                # (4) review 2026-12-20 A-1: stalls of 2.8 s each, six at a time, from one OTHER address. Counted in
                # milliseconds now: the address is refused once its holds add up to the budget, and the server is free.
                ss = [ShortStall(port, "127.0.2.9", 2.8) for _ in range(6)]
                for t in ss: t.start()
                t0 = time.time(); closed = False
                while time.time() - t0 < 45 and not closed:
                    time.sleep(1)
                    closed = "connections from 127.0.2.9 are closed on arrival" in open(logf).read()
                check("short stalls of 2.8 s, six at a time from one address: the address is refused (one log line of its own)",
                      closed and open(logf).read().count("connections from 127.0.2.9 are closed on arrival") == 1, (time.time() - t0, open(logf).read()[-300:]))
                res = [ask(port, timeout=3) for _ in range(4)]
                check("... and while that attack goes on, four normal requests in a row are answered at once",
                      all(x[0].startswith("served") and x[1] < 2 for x in res), res)
                for t in ss: t.stop = True
            finally:
                srv.kill(); srv.wait()

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
