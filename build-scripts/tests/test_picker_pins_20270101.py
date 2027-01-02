#!/usr/bin/env python3
"""The Wi-Fi channel picker each model ships (v4.5.1, field report of 2026-12-31).

On a ZenWiFi BQ16 the channel picker stopped with a fault a few seconds after a radar detection on a 5 GHz
radio. The system restarted it, and a freshly started picker chooses a channel for every radio again, so all
four radios moved at once and an AiMesh node lost its links. The picker was the ASUS GPL 102_39256 build that
v4.2.0c had put back on the BQ16 and the BQ16 Pro. v4.5.1 returns both models to the 102_39442 build, the
release their other closed objects come from.

The pickers are closed ASUS programs; this test only reads the sha256 pins of the platform archive lists
(and, with the router source, the copies in the tree). Checks:
  - each of the four platform lists pins one picker and one command tool under its own model directory;
  - the BQ16 and the BQ16 Pro pin the same pair, and it is the 102_39442 pair;
  - no model pins one of the older builds that hold the routine. The GT-BE19000 is the one exception on
    record: ASUS published no GPL for it after 102_39274, so it keeps that build until the owner decides
    where a newer one may come from; the test prints that as a note and fails when the pin changes to any
    other build on the list.
With the router source (argv[1] or REAPER_ROUTER_SRC = release/src/router) also:
  - the picker of every model built from the tree's own copy is not one of the older builds.
Exit 0 pass, 1 fail.
"""
import hashlib, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LEAN = os.path.dirname(os.path.dirname(HERE))
OV = os.path.join(LEAN, "overlays")
PRE = "bcmdrivers/broadcom/net/wl/impl103/main/components/apps/acsdv2/prebuilt"

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:400] if detail else ""))

# sha256 of the 102_39442 pair (one pair for both BQ16 models)
PICKER_39442 = "71394aeb6fb4302b8dcb2747ed825d71d095b89236a6ea70551c4d821345bf93"
TOOL_39442 = "3358f2711b2fad5976214be95edad9f020ff92411de316130be9c703930bf153"
# older picker builds that hold the routine, by the model directory they came in
OLDER = {
    "09d2bf602a2254da74e937d78b21b67cb525d784b92f6adabc1a787e40c8b03b": "BQ16 / BQ16 Pro, ASUS GPL 102_39256",
    "35dfa36b2b969b72585d4c04aafbec5e5f42555bfe461a1ba80e47c1850666ae": "GT-BE98, 3006.102.8 line",
    "134504d7f331fb28297e925e9e4a0c484e3d0592083406d64d20674edeec045f": "GT-BE19000, ASUS GPL 102_39274",
    "0b7823922a0ae2b21f633f58428686af33d76d7fc1f839193fe7ed5e709e81f9": "RT-BE96U / RT-BE86U / RT-BE88U, 3006.102.8 line",
    "a94c3d3f7ea66584a0e55644290d80196e50264bff4111ce8460181f9643ced8": "GT-BE98 Pro, 3006.102.8 line",
}
GT19K_ON_RECORD = "134504d7f331fb28297e925e9e4a0c484e3d0592083406d64d20674edeec045f"
ARCHIVE_MODELS = ("BQ16", "BQ16_PRO", "GT-BE98", "GT-BE19000")
TREE_MODELS = ("RT-BE96U", "RT-BE86U", "RT-BE88U", "GT-BE98_PRO")

pins = {}
for m in ARCHIVE_MODELS:
    got = {"acsd2": [], "acs_cli2": []}
    with open(os.path.join(OV, "%s-platform.list" % m), encoding="utf-8") as fh:
        for line in fh:
            f = line.split()
            if len(f) < 4:
                continue
            for n in got:
                if f[-1].endswith("/%s/%s/%s" % (PRE, m, n)):
                    got[n].append(f[0])
    check("%s: the list pins one picker and one command tool of its own" % m,
          len(got["acsd2"]) == 1 and len(got["acs_cli2"]) == 1, got)
    pins[m] = (got["acsd2"][0] if got["acsd2"] else "", got["acs_cli2"][0] if got["acs_cli2"] else "")

check("the BQ16 and the BQ16 Pro pin the same pair", pins["BQ16"] == pins["BQ16_PRO"], (pins["BQ16"], pins["BQ16_PRO"]))
check("that pair is the ASUS GPL 102_39442 pair", pins["BQ16"] == (PICKER_39442, TOOL_39442), pins["BQ16"])
for m in ("BQ16", "BQ16_PRO", "GT-BE98"):
    check("%s: the picker is not one of the older builds" % m, pins[m][0] not in OLDER, OLDER.get(pins[m][0]))
if pins["GT-BE19000"][0] == GT19K_ON_RECORD:
    print("note GT-BE19000: still the 102_39274 picker (the exception on record, see the text above)")
else:
    check("GT-BE19000: the picker is not one of the older builds", pins["GT-BE19000"][0] not in OLDER,
          OLDER.get(pins["GT-BE19000"][0]))

src = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if src and os.path.isdir(src):
    base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(src))), "src-rt-5.04behnd.4916", PRE)
    for m in TREE_MODELS:
        p = os.path.join(base, m, "acsd2")
        if not os.path.isfile(p):
            check("%s: the tree holds its picker" % m, False, p)
            continue
        with open(p, "rb") as fh:
            h = hashlib.sha256(fh.read()).hexdigest()
        check("%s: the tree's picker is not one of the older builds" % m, h not in OLDER, OLDER.get(h))
else:
    print("note no router source given: the tree's own pickers were not read")

print()
if fails:
    print("%d check(s) FAILED" % len(fails))
    for f in fails:
        print("  " + f)
    sys.exit(1)
print("picker pins: all checks ok")
