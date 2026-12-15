#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_boardid_window.py IMAGE.pkgtb MODEL - would stock firmware's board-id check accept this image?

Stock ASUS firmware built with the upload board-id check (GT-BE98, GT-BE98 Pro and BQ16 Pro today) reads the
unit's board id, builds the name "fdt_<board id>" and looks for it in the uploaded image, at start offsets 0 to
16383 only (the closed function check_pkgtb_boardid: one loop, `cmp r4, #16384`). A prefix match counts. The names
it finds are the device-tree entries of the boot image list at the front of the file; that list grows by about 210
bytes with every device tree the image carries, and the names are in alphabetical order, so the RT-BE96U's come
last. Once a model's name starts at 16384 or later, a unit on stock firmware refuses the image ("install Reaper
from stock" stops working for that model) and nothing in the build says so. Found by the driver check of the
published v4.0.0 images, 2026-12-07: last name at 14712, room for about 7 more device trees.

This repeats the same search on the built image for every board id of MODEL.
Exit 0: every board of the model is inside the window (last line = summary, with the bytes to spare).
Exit 3: nothing judged (a model with no board list here) - the caller warns.
Exit 1: a board of the model is missing from the image or starts outside the window.
Exit 2: usage / unreadable image.
"""
import re, sys

WINDOW = 16384		# start offsets the closed check tries
ROOM_WARN = 424		# two more device-tree entries (about 212 bytes each) would not fit: say so
# model -> the stem of its board ids; a board id is the stem itself or the stem + "_" + a suffix
BOARDS = {
    "RT-BE96U": ("RT-BE96U",), "RT-BE86U": ("RT-BE86U",), "RT-BE88U": ("RT-BE88U",),
    "GT-BE98_PRO": ("GT-BE98PRO",), "GT-BE98": ("GT-BE98",), "GT-BE19000": ("GT-BE19000",),
    # the two BQ16 models share one family of board ids (BQ16_2556*, BQ16_2566*): both must find all of them
    "BQ16": ("BQ16",), "BQ16_PRO": ("BQ16",),
}


def main(argv):
    if len(argv) != 3:
        print("usage: check_boardid_window.py IMAGE.pkgtb MODEL"); return 2
    try:
        with open(argv[1], "rb") as f:
            head = f.read(WINDOW + 65536)
    except OSError as e:
        print("cannot read the image: %s" % e); return 2
    model = argv[2]
    stems = BOARDS.get(model)
    if not stems:
        print("no board-id list for model %s - the upload board-id window was not judged" % model); return 3
    names = sorted(set(m.group(1).decode() for m in re.finditer(rb"fdt_([A-Za-z0-9][A-Za-z0-9_-]*)", head)))
    mine = [n for n in names if any(n == s or n.startswith(s + "_") for s in stems)]
    if not mine:
        print("no device tree of %s (fdt_%s*) is named in the first %d bytes of the image" % (model, stems[0], len(head)))
        return 1
    bad, last = [], 0
    for n in mine:
        at = head.find(b"fdt_" + n.encode())	# the closed check: first place the name matches, as a prefix
        if at < 0 or at >= WINDOW:
            bad.append("%s at %d" % (n, at))
        last = max(last, at)
    if bad:
        print("board id(s) outside the first %d bytes: %s" % (WINDOW, ", ".join(bad)))
        print("stock firmware with the board-id check would refuse this image on those units")
        return 1
    room = WINDOW - 1 - last
    msg = "%d board id(s) of %s inside the %d-byte window (%s; last at %d, %d bytes to spare)" % (
        len(mine), model, WINDOW, ", ".join(mine), last, room)
    if room < ROOM_WARN:
        print(msg + " - fewer than two more device trees fit"); return 3
    print(msg); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
