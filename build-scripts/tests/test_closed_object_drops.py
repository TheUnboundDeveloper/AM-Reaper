#!/usr/bin/env python3
"""overlays/closed-object-drops.tsv: the one record of which ASUS GPL drop each model's closed objects come from
(review 2026-12-20 G-2 (a) / G-B4, BA8 2026-12-21).

Before it, the drop of a model's closed objects was written in three places that disagreed: target.mak said 102_39256
for the BQ16 pair, the compatibility shim and the overlay commit subjects said 102_39442. Checks:
  - the table has one row per model the overlay gate knows, plus the RT-BE96U, with a drop of the form 102_NNNNN (or
    'unrecorded' for the retired RT-BE92U), a WHERE of canon / archive and a LEGACY of yes / no;
  - a model whose objects come from an archive has its platform archive; a canon model has none;
  - LEGACY yes is exactly the models older than the tree's level (102_40585);
  - the G-2 (c) reading of the four closed functions is recorded.
With the router source (argv[1] or REAPER_ROUTER_SRC = release/src/router) also:
  - LEGACY yes is exactly the models whose target.mak block sets REAPER_LEGACY_BLOBS=y;
  - target.mak's comment and the shim's header name each legacy model's drop as the table does, and neither still
    names 102_39256 as the BQ16 pair's drop.
Exit 0 pass, 1 fail.
"""
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LEAN = os.path.dirname(os.path.dirname(HERE))
OV = os.path.join(LEAN, "overlays")
sys.path.insert(0, os.path.join(LEAN, "build-scripts", "ci"))
import check_overlays as co

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:400] if detail else ""))

TREE_LEVEL = "102_40585"
text = open(os.path.join(OV, "closed-object-drops.tsv"), encoding="utf-8").read()
rows, head = {}, None
for line in text.splitlines():
    if not line.strip() or line.startswith("#"):
        continue
    f = line.split("\t")
    if head is None:
        head = f
        continue
    rows[f[0]] = dict(zip(head, f))

check("the header names the five columns", head == ["MODEL", "DROP", "WHERE", "LEGACY", "NOTE"], head)
want = set(co.MODEL_BANNER) | {"RT-BE96U"}
check("one row per model the overlay gate knows, plus the RT-BE96U", set(rows) == want, sorted(set(rows) ^ want))
bad = [m for m, r in rows.items() if not (re.fullmatch(r"102_\d{5}", r["DROP"]) or (m == "RT-BE92U" and r["DROP"] == "unrecorded"))
       or r["WHERE"] not in ("canon", "archive") or r["LEGACY"] not in ("yes", "no") or not r["NOTE"].strip()]
check("every row has a drop of the form 102_NNNNN, a WHERE, a LEGACY and a note", not bad, bad)
arch = {m for m in rows if os.path.exists(os.path.join(OV, "%s-platform.tar.gz" % m))}
check("WHERE = archive exactly for the models with a platform archive",
      arch == {m for m, r in rows.items() if r["WHERE"] == "archive"}, sorted(arch))
older = {m for m, r in rows.items() if re.fullmatch(r"102_\d{5}", r["DROP"]) and r["DROP"] < TREE_LEVEL}
legacy = {m for m, r in rows.items() if r["LEGACY"] == "yes"}
check("LEGACY yes exactly for the models whose drop is older than the tree (%s)" % TREE_LEVEL, older == legacy,
      (sorted(older), sorted(legacy)))
check("the BQ16 pair is on 102_39442 (it moved off 102_39256)",
      rows.get("BQ16", {}).get("DROP") == "102_39442" and rows.get("BQ16_PRO", {}).get("DROP") == "102_39442")
check("the G-2 (c) reading of the four closed functions is recorded",
      all(("#  %s (" % f) in text for f in ("safe_atoi", "app_auth", "httpd_oauth_check", "gen_random_string_v2")))

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
TM = os.path.normpath(os.path.join(SRC, "..", "..", "src-rt", "target.mak")) if SRC else ""
SHIM = os.path.join(SRC, "rc", "reaper_legacy_blobs_shim.c") if SRC else ""
if TM and os.path.isfile(TM) and os.path.isfile(SHIM):
    tm = open(TM, encoding="utf-8", errors="replace").read()
    set_legacy = {m for m in rows if re.search(r"(?m)^export %s \+= REAPER_LEGACY_BLOBS=y\s*$" % re.escape(m), tm)}
    check("target.mak sets REAPER_LEGACY_BLOBS=y exactly for the LEGACY models", set_legacy == legacy,
          (sorted(set_legacy), sorted(legacy)))
    i = tm.find("# reaper: the models whose closed objects come from an older ASUS GPL drop")
    note = tm[i:i + 600] if i >= 0 else ""
    check("target.mak's legacy comment names each legacy model's drop as the table does, and the table",
          i >= 0 and "GT-BE19000: %s" % rows["GT-BE19000"]["DROP"] in note
          and "BQ16 and BQ16 Pro: %s" % rows["BQ16"]["DROP"] in note and "closed-object-drops.tsv" in note, note[:300])
    shim = open(SHIM, encoding="utf-8", errors="replace").read()[:1200]
    check("the rc shim's header names the same drops",
          "%s for the GT-BE19000" % rows["GT-BE19000"]["DROP"] in shim and "%s for the two BQ16s" % rows["BQ16"]["DROP"] in shim,
          shim[:400])
    check("neither still names 102_39256 as the BQ16 pair's drop",
          "BQ16 and BQ16 Pro: 102_39256" not in tm and "102_39256 for the two BQ16s" not in shim)
else:
    print("note: no router source (argv[1] or REAPER_ROUTER_SRC) - the target.mak and shim checks are skipped")

if fails:
    print("FAILED %d check(s):" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("all checks passed: one record of each model's closed-object drop, and the comments agree with it")
