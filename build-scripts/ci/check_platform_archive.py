#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_platform_archive.py - an archive under overlays/ holds exactly the files its list names (REAPER-PLATLIST, F-8;
REAPER-ARCHLIST 2026-12-14: the same check for the OpenSSL source, the rtl8372 object and the vendor library pair).

Usage:  check_platform_archive.py [--kind KIND] <NAME> <archive.tar.gz> <archive.list> [--tracked FILE] [--relist]
  KIND  platform (the default)  NAME is the MODEL; list overlays/<MODEL>-platform.list
        openssl                 the OpenSSL 3.5 source; list overlays/openssl-3.5-source.list
        rtl8372                 the one u-boot switch object; list overlays/uboot-rtl8372-<name>.list
        wlcsm                   the vendor library pair, unpacked into a scratch folder; list overlays/wlcsm-42015-blobs.list
  For the last three NAME is only the word the messages carry.
  The list has one line per member that is not a directory:
      <sha256>  <mode>  f  <path>            a regular file
      <64 dashes>  <mode>  l  <path> -> <target>   a symbolic link (platform archives only)
  and, after the path, the word  replaces-tracked  on a file of a platform archive that takes the place of a file
  the patched tree already tracks (allowed only when the list says so).
Checked WITHOUT unpacking, before container_build.sh runs tar:
  1. every member is a regular file, a directory or (platform only) a symbolic link; no absolute path, no '..';
  2. every path lies where an archive of that kind may write (PLACES below), or - platform only - is marked
     replaces-tracked; a symbolic link points inside the tree;
  3. no setuid / setgid / sticky bit;
  4. members and list agree exactly: path, type, mode, sha256 (or link target); nothing missing, nothing extra;
  5. platform, with --tracked (the output of `git ls-files` in the patched tree): a member whose path the tree tracks
     must be marked replaces-tracked, and a marked member must be tracked;
  6. rtl8372: exactly one member.
--relist writes the list from the archive (for a deliberate change: review the diff of the list, commit both).
Exit 0 pass, 1 fail."""
import hashlib
import posixpath
import sys
import tarfile

S = 'release/src-rt-5.04behnd.4916/'
RTL_OBJ = S + 'bootloaders/u-boot-2019.07/drivers/net/bcmbca/rtl8372/RTL_OBJS.o'
# where an archive of each kind may write: (path prefix, exact) - exact: the member must BE that path
PLACES = {
    'openssl': [('release/src/router/openssl-3.5/', False)],
    'rtl8372': [(RTL_OBJ, True)],
    'wlcsm': [('wlcsm-42015/', False)],
}
KINDS = ('platform',) + tuple(sorted(PLACES))


def prefixes(model):
    m = model.lower()
    W = S + 'bcmdrivers/broadcom/net/wl/impl103/'
    return [
        (S + 'router-sysdep.%s/' % m, None),
        ('release/src/router/', '/prebuild/%s' % model), ('release/src/router/', '/prebuilt/%s' % model),
        ('release/src/router/www/sysdep/%s/' % model, None),
        (W + 'main/components/apps/', '/prebuilt/%s/' % model),
        (W + 'sys/src/dongle/sysdeps/%s/' % model, None),
        (S + 'bootloaders/obj.%s/' % m, None),
        (S + 'hostTools/prebuilt/%s/' % model, None),          # programs the BUILD HOST runs: pinned by hash like the rest
    ]


def allowed(model, path, kind='platform'):
    if kind != 'platform':
        for head, exact in PLACES[kind]:
            if (path == head) if exact else (path.startswith(head) and len(path) > len(head)):
                return True
        return False
    for head, mid in prefixes(model):
        if not path.startswith(head):
            continue
        if mid is None:
            return True
        rest = path[len(head) - 1:]                 # keeps the '/' before the first folder below head
        if mid.endswith('/'):
            if mid in rest:
                return True
        elif (mid + '/') in rest or rest.endswith(mid):     # .../prebuild/<MODEL>/x, or the link .../prebuilt/<MODEL>
            return True
    return False


def read_archive(src, kind='platform'):
    rows, problems = {}, []
    with tarfile.open(src, 'r:gz') as t:
        for m in t:
            name = m.name
            if name.startswith('/') or '..' in name.split('/') or '\n' in name or '  ' in name:
                problems.append('%s: an absolute, dot-dot or unlistable path' % name)
                continue
            if m.isdir():
                continue
            mode = m.mode & 0o7777
            if mode & 0o7000:
                problems.append('%s: setuid / setgid / sticky bit (mode %04o)' % (name, mode))
            if m.isreg():
                h = hashlib.sha256()
                f = t.extractfile(m)
                for chunk in iter(lambda: f.read(1 << 20), b''):
                    h.update(chunk)
                row = (h.hexdigest(), '%04o' % mode, 'f', '')
            elif m.issym():
                tgt = posixpath.normpath(posixpath.join(posixpath.dirname(name), m.linkname))
                if kind != 'platform':
                    problems.append('%s: a symbolic link (an archive of this kind holds files only)' % name)
                elif m.linkname.startswith('/') or tgt.startswith('..') or not tgt.startswith('release/'):
                    problems.append('%s: a link that leaves the tree (-> %s)' % (name, m.linkname))
                row = ('-' * 64, '%04o' % mode, 'l', m.linkname)
            else:
                problems.append('%s: not a file, a folder or a symbolic link' % name)
                continue
            if name in rows:
                problems.append('%s: twice in the archive' % name)
            rows[name] = row
    return rows, problems


def read_list(path):
    rows, marked = {}, set()
    for ln, line in enumerate(open(path, encoding='utf-8'), 1):
        line = line.rstrip('\n')
        if not line or line.startswith('#'):
            continue
        p = line.split('  ', 3)
        if len(p) != 4 or p[2] not in ('f', 'l'):
            raise SystemExit('%s:%d: not a list line' % (path, ln))
        name, tgt = p[3], ''
        if name.endswith('  replaces-tracked'):
            name = name[:-len('  replaces-tracked')]
            marked.add(name)
        if p[2] == 'l':
            name, _, tgt = name.partition(' -> ')
        rows[name] = (p[0], p[1], p[2], tgt)
    return rows, marked


def main(argv):
    relist = '--relist' in argv
    tracked = None
    kind = 'platform'
    if '--kind' in argv:
        i = argv.index('--kind')
        if i + 1 >= len(argv) or argv[i + 1] not in KINDS:
            raise SystemExit('--kind is one of: %s' % ', '.join(KINDS))
        kind = argv[i + 1]
    if '--tracked' in argv:
        if kind != 'platform':
            raise SystemExit('--tracked is for a platform archive: an archive of kind %s never replaces a tracked file by a mark' % kind)
        tracked = set(l.rstrip('\n') for l in open(argv[argv.index('--tracked') + 1], encoding='utf-8', errors='surrogateescape'))
    args = [a for i, a in enumerate(argv) if not a.startswith('--') and (i == 0 or argv[i - 1] not in ('--tracked', '--kind'))]
    if len(args) != 3:
        raise SystemExit(__doc__)
    model, src, lst = args
    what = 'platform archive' if kind == 'platform' else '%s archive' % kind
    have, problems = read_archive(src, kind)
    if relist:
        old_marked = set()
        try:
            old_marked = read_list(lst)[1]
        except (OSError, SystemExit):
            pass
        with open(lst, 'w', encoding='utf-8', newline='\n') as f:
            for name in sorted(have):
                h, mode, typ, tgt = have[name]
                f.write('%s  %s  %s  %s%s%s\n' % (h, mode, typ, name, (' -> ' + tgt) if typ == 'l' else '',
                                              '  replaces-tracked' if name in old_marked and kind == 'platform' else ''))
        print('%s: %d line(s) written to %s' % (model, len(have), lst))
        return 1 if problems else 0
    want, marked = read_list(lst)
    for name in sorted(set(have) | set(want)):
        if name not in want:
            problems.append('%s: in the archive, not in the list' % name)
        elif name not in have:
            problems.append('%s: in the list, not in the archive' % name)
        elif have[name] != want[name]:
            problems.append('%s: differs from the list (archive %s %s %s, list %s %s %s)'
                            % (name, have[name][2], have[name][1], have[name][0][:12] or have[name][3],
                               want[name][2], want[name][1], want[name][0][:12] or want[name][3]))
    if kind != 'platform' and marked:
        problems.append('%d line(s) marked replaces-tracked: the mark is for a platform archive only' % len(marked))
    if kind == 'rtl8372' and len(have) != 1:
        problems.append('%d member(s): an rtl8372 archive holds exactly one object' % len(have))
    for name in sorted(have):
        if not allowed(model, name, kind) and not (kind == 'platform' and name in marked):
            problems.append('%s: outside the folders a %s %s may write' % (name, model, what))
        if tracked is not None:
            if name in tracked and name not in marked:
                problems.append('%s: takes the place of a file the patched tree tracks and is not marked replaces-tracked' % name)
            if name in marked and name not in tracked:
                problems.append('%s: marked replaces-tracked, but the tree does not track it' % name)
    for p in problems[:40]:
        print('::error title=%s %s::%s' % (model, what, p))
    if kind == 'platform':
        print('%s platform archive: %d member(s), %d marked replaces-tracked, %s'
              % (model, len(have), len(marked), 'FAIL (%d problem(s))' % len(problems) if problems else 'matches its list'))
    else:
        print('%s archive (%s): %d member(s), %s'
              % (kind, model, len(have), 'FAIL (%d problem(s))' % len(problems) if problems else 'matches its list'))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
