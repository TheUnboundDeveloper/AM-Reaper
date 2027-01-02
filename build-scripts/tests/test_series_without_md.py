#!/usr/bin/env python3
"""A package's build must not need its .md files: the patch series does not carry them (2027-01-01).

WHY. The published patches leave every *.md file out. curl's makefiles make its manual pages from about 900 of them, so a
curl update reached the clean build with new makefiles and the old pages: "No rule to make target 'httpsig-algo.md',
needed by 'curl.1'". The maintainer's own build never showed it, because the files are there. None of the pages ships.

WHAT IT DOES. Checks that the router Makefile configures curl with --disable-docs, and that curl's own configure script
still knows the switch and keeps the manual pages behind it.
Exit 0 pass, 1 fail, 77 skipped (no router source tree)."""
import os, re, sys

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "curl", "configure.ac")):
    print("SKIP: no router source tree (argv[1] or REAPER_ROUTER_SRC)"); sys.exit(77)
fails = 0
def check(name, cond):
    global fails
    print(("ok   " if cond else "FAIL ") + name); fails += not cond
def rd(*p):
    return open(os.path.join(SRC, *p), encoding="utf-8", errors="surrogateescape").read()

mk = rd("Makefile"); rule = mk[mk.index("\ncurl/Makefile: curl/configure"):]; rule = rule[:rule.index("\n\n")]
check("curl is configured without its documents", re.search(r"(?<!\S)--disable-docs(?!\S)", rule) is not None)
ac = rd("curl", "configure.ac")
check("curl's configure script knows the switch", "AC_ARG_ENABLE(docs," in ac and "AM_CONDITIONAL(BUILD_DOCS" in ac)
am = rd("curl", "docs", "cmdline-opts", "Makefile.am")
check("the page that is made from the .md files is made only with the documents on",
      re.search(r"if BUILD_DOCS\n(?:(?!endif)[^\n]*\n)*all: \$\(MANPAGE\)", am) is not None
      and not re.search(r"^all:", re.sub(r"if BUILD_DOCS\n.*?\nendif", "", am, flags=re.S), re.M))
print("\n%d failure(s)" % fails if fails else "\nall checks passed"); sys.exit(1 if fails else 0)
