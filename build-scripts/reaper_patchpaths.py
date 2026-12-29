#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""reaper_patchpaths.py - the files and lines of a patch as git itself derives them (REAPER-PATCHGIT).

WHY. The three patch gates (ci/check_overlays.py, reaper_hiddencheck.py, reaper_piicheck.py) each read a patch with
their own small parser and judge every hunk by the 'diff --git' line above it. git does not work that way: it takes
names from '---' / '+++' lines, accepts C-quoted names, applies a plain unified diff that has no 'diff --git' line,
and 'git am' first DECODES the mail (base64, quoted-printable) and takes everything from the first '--- <name>'
line of the message as patch text. Review 2026-12-10 (F-1) walked a change past all three gates with a quoted name
and with a header-less diff; a base64 mail body does the same.

WHAT. One function for all three gates: verify(data, kind) -> (files, problems).
  kind 'am'     the file is one mail of the patch series (applied with `git am --keep-cr`)
  kind 'apply'  the file is a bare diff (an overlay, applied with `git apply --binary`)
  files     {path: (added, deleted)} - ('-', '-') for a binary block - from the strict parser below
  problems  [(line or 0, text)]; any entry means: do not trust this patch, fail the gate
Two layers, both must pass:
  1. STRICT PARSER (pure Python, no git): only the plain shape `git format-patch` / `git diff --binary` writes is
     accepted. Refused: C-quoted names, a file header or hunk outside a 'diff --git' block, '---' / '+++' names
     that differ from the 'diff --git' line, 'diff ' / 'Index:' lines that are not 'diff --git', a hunk that ends
     early, an encoded or multipart mail, more than one mail in a file, text before the first block of an overlay.
  2. GIT CROSS-CHECK: the same bytes are given to git's own parser (`git mailsplit` + `git mailinfo` for a mail,
     then `git apply --numstat -z`), with no user, system or repository configuration. git's list of files and its
     added / deleted line counts per file must equal the strict parser's, and the patch text `git am` would apply
     must be byte-for-byte the tail of the file. git missing or failing is a problem, never a pass.
Python 3.8+; needs `git` on PATH (2.25 or newer tried). No third-party module.

KEPT ANSWERS (REAPER-RPP-KEEP, 2026-12-14). Putting a patch to git costs three processes; a run that reads the series
two or three times (the personal-data gate, the hidden-character gate, a test) paid that every time. When the
environment names a folder in REAPER_RPP_CACHE, verify() keeps the answer for a patch that has NO problem, under the
sha256 of its exact bytes and its kind, and gives it back when the same bytes are asked about again. The folder holds
one sub-folder per reader: its name is the hash of this file and of `git --version`, so a changed reader or another
git starts empty (older sub-folders are removed). A patch with a problem is never kept: it is judged again every time.
No variable: nothing is kept, verify() does what it always did. CI names a folder created empty inside the job, so
no answer comes from outside the run. A folder others can write to is not used.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile

HDR = re.compile(rb'^diff --git a/(\S.*?) b/(\S.*)$')
HUNK = re.compile(rb'^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@')
EXT_HEADERS = (b'index ', b'old mode ', b'new mode ', b'new file mode ', b'deleted file mode ', b'similarity index ',
               b'dissimilarity index ', b'rename from ', b'rename to ', b'copy from ', b'copy to ')


# REAPER-PATCHBIN (review 2026-12-20, F-6): a 'GIT binary patch' block is how git carries a file it holds to be
# binary - and how ANY file can be carried by somebody who tells their own git that `*.c` is binary. `git am`
# applies such a block to the text file; the hidden-character gate, the personal-data gate and a person reading
# the patch see base85 and nothing of what it holds. So a binary block is accepted only for a file that is binary
# by its name: the kinds the series and the overlays carry today, and the closed-program folders.
BINARY_EXT = ('png', 'webp', 'jpg', 'jpeg', 'gif', 'ico', 'mp4', 'swf', 'woff', 'woff2', 'ttf', 'otf', 'gmo', 'bin',
              'gz', 'tgz', 'xz', 'bz2', 'zip', 'o', 'ko', 'a', 'so', 'itb', 'dtb', 'pdf')
_BINARY_SO = re.compile(r'\.so(\.[0-9]+)+$')


def binary_name_ok(path):
    """True when a file of this name may be changed by a binary block"""
    if isinstance(path, bytes):
        path = path.decode('utf-8', 'replace')
    base = path.rsplit('/', 1)[-1]
    if '/prebuild/' in path or '/prebuilt/' in path:
        return True
    if _BINARY_SO.search(base):
        return True
    return '.' in base and base.rsplit('.', 1)[1].lower() in BINARY_EXT


def _lines(data):
    for i, raw in enumerate(data.split(b'\n'), 1):
        yield i, (raw[:-1] if raw.endswith(b'\r') else raw)


def strict_parse(data, kind):
    """-> (files {path bytes: [added, deleted, binary]}, problems, line number of the first 'diff --git' or 0)"""
    files, problems = {}, []
    state = 'pre'            # pre | head | hunk | binary | after (the mail's signature)
    cur = a = b = None
    old = new = 0
    first = 0
    froms = 0
    in_mail_hdr = (kind == 'am')
    sep_seen = False         # the '---' line that ends the commit message of a mail
    for i, raw in _lines(data):
        if kind == 'am' and not (state == 'hunk' and (old > 0 or new > 0)) and re.match(rb'^From [0-9a-f]{40,64} ', raw):
            froms += 1
            if froms > 1:
                problems.append((i, 'a second mail starts here: one patch file is one mail'))
        if kind == 'am' and state == 'pre':
            if in_mail_hdr:
                if raw == b'':
                    in_mail_hdr = False
                else:
                    low = raw.lower()
                    if low.startswith(b'content-transfer-encoding:') and low.split(b':', 1)[1].strip() not in (b'7bit', b'8bit'):
                        problems.append((i, 'the mail body is encoded (%s): git am decodes it, the gates would read the encoded text'
                                         % raw.split(b':', 1)[1].strip().decode('ascii', 'replace')))
                    if low.startswith(b'content-type:') and b'multipart' in low:
                        problems.append((i, 'a multipart mail: git am takes the patch from its parts'))
                    if low.startswith(b'mime-version:') or low.startswith(b'content-'):
                        pass
        if state == 'hunk' and (old > 0 or new > 0):
            c = raw[:1]
            if c == b' ' or raw == b'':
                old -= 1
                new -= 1
            elif c == b'-':
                old -= 1
                cur[1] += 1
            elif c == b'+':
                new -= 1
                cur[0] += 1
            elif c != b'\\':
                problems.append((i, 'a hunk ends before its line count is reached'))
                old = new = 0
            continue
        if raw.startswith(b'diff --git '):
            m = HDR.match(raw)
            if not m or b'"' in raw:
                problems.append((i, "a 'diff --git' line with a quoted or unreadable name: %s" % raw[:80].decode('utf-8', 'replace')))
                state = 'head'
                a = b = None
                cur = [0, 0, False]
                continue
            a, b = m.group(1), m.group(2)
            if not first:
                first = i
            cur = files.setdefault(b, [0, 0, False])
            if a != b:
                files.setdefault(a, [0, 0, False])
            state = 'head'
            continue
        if raw.startswith(b'diff ') or raw.startswith(b'Index: '):
            problems.append((i, "a '%s' line that is not 'diff --git': git reads it as the start of a patch"
                             % raw.split(b' ')[0].decode('ascii', 'replace')))
            continue
        if state == 'pre':
            if kind == 'am':
                if raw == b'---' and not sep_seen:
                    sep_seen = True
                    continue
                if raw.startswith(b'---') and len(raw) > 3 and (raw[3:4] == b' ' and raw[4:5] not in (b'', b' ', b'\t') or not raw[3:].strip()):
                    problems.append((i, "a '--- <name>' line in the message part: git am takes everything from here as patch text"))
                if raw.startswith(b'+++ ') or raw.startswith(b'@@ -'):
                    problems.append((i, "a '%s' line outside a 'diff --git' block" % raw[:3].decode('ascii', 'replace')))
            else:
                if raw.strip():
                    problems.append((i, "text before the first 'diff --git' line of a bare diff: %s" % raw[:60].decode('utf-8', 'replace')))
            continue
        hm = HUNK.match(raw)
        if hm:
            if state == 'binary':
                problems.append((i, 'a text hunk inside a binary block'))
            if state == 'after' or a is None:
                problems.append((i, "a hunk outside a 'diff --git' block"))
            old = 1 if hm.group(1) is None else int(hm.group(1))
            new = 1 if hm.group(2) is None else int(hm.group(2))
            state = 'hunk'
            continue
        if raw.startswith(b'--- ') or raw.startswith(b'+++ '):
            if state != 'head' or a is None:
                problems.append((i, "a file header line outside a 'diff --git' block (%s)" % raw[:60].decode('utf-8', 'replace')))
                continue
            p = raw[4:].split(b'\t')[0]
            want = (b'a/' + a) if raw.startswith(b'--- ') else (b'b/' + b)
            if p != b'/dev/null' and p != want:
                problems.append((i, "the 'diff --git' line names %s, this line names %s: git changes the second"
                                 % (want[2:].decode('utf-8', 'replace'), p.decode('utf-8', 'replace'))))
            continue
        if raw.startswith(b'GIT binary patch') or raw.startswith(b'Binary files '):
            if state != 'head':
                problems.append((i, 'a binary block outside a file header'))
            elif b is not None and not binary_name_ok(b):
                problems.append((i, "a binary block for %s: a text file changed as a binary block is read by no gate "
                                    "and by no reviewer (only files that are binary by their name may come this way)"
                                 % b.decode('utf-8', 'replace')))
            if cur is not None:
                cur[2] = True
            state = 'binary'
            continue
        if state == 'head':
            if raw.startswith(EXT_HEADERS):
                if b'"' in raw and raw.startswith((b'rename ', b'copy ')):
                    problems.append((i, 'a quoted name in a rename / copy line'))
                continue
            if raw == b'':
                continue
            if raw == b'-- ':            # the signature of git format-patch after a block without hunks (a mode change)
                state = 'after'
                a = b = cur = None
                continue
            problems.append((i, 'an unknown line in a file header: %s' % raw[:60].decode('utf-8', 'replace')))
    if not first and not problems:
        problems.append((0, "no 'diff --git' block found"))
    return files, problems, first


def _run(args, cwd, env, stdin=None):
    p = subprocess.run(args, cwd=cwd, env=env, input=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return p.returncode, p.stdout, p.stderr


def git_numstat(data, kind):
    """-> ({path bytes: (added, deleted) | ('-', '-')}, problems). git's own reading of the same bytes."""
    git = shutil.which('git')
    if not git:
        return {}, [(0, 'git is not on PATH: the cross-check with git could not run')]
    tmp = tempfile.mkdtemp(prefix='rpp_')
    try:
        env = dict(os.environ)
        for k in list(env):
            if k.startswith('GIT_'):
                del env[k]
        env.update({'HOME': tmp, 'XDG_CONFIG_HOME': tmp, 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CEILING_DIRECTORIES': os.path.dirname(tmp),
                    'LC_ALL': 'C', 'GIT_CONFIG_GLOBAL': os.devnull})
        src = os.path.join(tmp, 'in.patch')
        with open(src, 'wb') as f:
            f.write(data)
        problems = []
        patch = src
        if kind == 'am':
            sp = os.path.join(tmp, 'split')
            os.mkdir(sp)
            rc, out, err = _run([git, 'mailsplit', '--keep-cr', '-o' + sp, src], tmp, env)
            n = out.strip()
            if rc != 0 or n != b'1':
                return {}, [(0, 'git mailsplit finds %s mail(s) in the file (exactly one is allowed)%s'
                             % (n.decode('ascii', 'replace') or '?', (': ' + err.decode('utf-8', 'replace').strip()) if err.strip() else ''))]
            mail = os.path.join(sp, sorted(os.listdir(sp))[0])
            patch = os.path.join(tmp, 'am.patch')
            with open(mail, 'rb') as f:
                rc, out, err = _run([git, 'mailinfo', os.path.join(tmp, 'am.msg'), patch], tmp, env, stdin=f.read())
            if rc != 0:
                return {}, [(0, 'git mailinfo refuses the mail: ' + err.decode('utf-8', 'replace').strip()[:200])]
            applied = open(patch, 'rb').read()
            if not applied:
                return {}, [(0, 'git mailinfo finds no patch in the mail')]
            if not data.endswith(applied):
                problems.append((0, 'the patch text git am would apply is not the text at the end of this file (the mail is encoded or rewritten)'))
        rc, out, err = _run([git, 'apply', '--numstat', '-z', patch], tmp, env)
        if rc != 0:
            return {}, problems + [(0, 'git apply cannot read the patch: ' + err.decode('utf-8', 'replace').strip()[:200])]
        res, toks, i = {}, out.split(b'\0'), 0
        while i < len(toks) and toks[i] != b'':
            parts = toks[i].split(b'\t', 2)
            if len(parts) != 3:
                return {}, problems + [(0, 'unexpected answer of git apply --numstat')]
            cnt = (b'-', b'-') if parts[0] == b'-' else (int(parts[0]), int(parts[1]))
            if parts[2] == b'':                      # rename / copy: source and destination follow
                src_p, dst_p = toks[i + 1], toks[i + 2]
                i += 3
                res.setdefault(src_p, (0, 0))
                names = [dst_p]
            else:
                names = [parts[2]]
                i += 1
            for nm in names:
                if nm in res and res[nm] != (0, 0) and cnt != (b'-', b'-') and res[nm] != (b'-', b'-'):
                    cnt = (res[nm][0] + cnt[0], res[nm][1] + cnt[1])     # a path in two blocks (type change)
                res[nm] = cnt
        return res, problems
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


_KEEP = {'dir': None, 'tried': False}


def _keep_dir():
    """the sub-folder of REAPER_RPP_CACHE for this reader and this git, or None (no variable, or not usable)"""
    if _KEEP['tried']:
        return _KEEP['dir']
    _KEEP['tried'] = True
    root = os.environ.get('REAPER_RPP_CACHE', '')
    git = shutil.which('git')
    if not root or not git:
        return None
    try:
        os.makedirs(root, mode=0o700, exist_ok=True)
        st = os.stat(root)
        if os.name == 'posix' and (st.st_uid != os.getuid() or st.st_mode & 0o022):
            return None                              # a folder another account can write to: its answers are not ours
        ver = subprocess.run([git, '--version'], stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout
        with open(os.path.abspath(__file__), 'rb') as f:
            stamp = hashlib.sha256(f.read() + b'\0' + ver).hexdigest()[:24]
        d = os.path.join(root, stamp)
        os.makedirs(d, mode=0o700, exist_ok=True)
        for other in os.listdir(root):               # answers of another reader or another git: gone
            if other != stamp and re.match(r'^[0-9a-f]{24}$', other):
                shutil.rmtree(os.path.join(root, other), ignore_errors=True)
        _KEEP['dir'] = d
    except OSError:
        _KEEP['dir'] = None
    return _KEEP['dir']


def _keep_key(data, kind):
    return hashlib.sha256(kind.encode() + b'\0' + data).hexdigest()


def verify(data, kind):
    """-> (files {path str: (added, deleted) or ('-', '-')}, problems [(line, text)])"""
    if kind not in ('am', 'apply'):
        raise ValueError('kind is am or apply')
    kd = _keep_dir()
    kf = os.path.join(kd, _keep_key(data, kind) + '.json') if kd else None
    if kf and shutil.which('git'):                   # no git now = no answer: "git missing is a problem, never a pass" holds for a kept answer too
        try:
            with open(kf, encoding='utf-8') as f:
                kept = json.load(f)
            return dict((p, tuple(v)) for p, v in kept['files'].items()), []
        except (OSError, ValueError, KeyError, TypeError):
            pass                                     # not kept, or not readable: ask again
    out, problems = _verify(data, kind)
    if kf and not problems:
        try:
            tmp = '%s.%d.tmp' % (kf, os.getpid())
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump({'files': out}, f)
            os.replace(tmp, kf)
        except OSError:
            pass
    return out, problems


def _verify(data, kind):
    files, problems, _first = strict_parse(data, kind)
    mine = {}
    for p, (ad, de, binary) in files.items():
        mine[p] = (b'-', b'-') if binary else (ad, de)
    theirs, gp = git_numstat(data, kind)
    problems += gp
    if not gp or theirs:
        for p in sorted(set(mine) | set(theirs)):
            if p not in theirs:
                if mine[p] != (0, 0):
                    problems.append((0, 'git does not change %s, the patch names it' % p.decode('utf-8', 'replace')))
            elif p not in mine:
                problems.append((0, 'git changes %s, which no plain header of the patch names' % p.decode('utf-8', 'replace')))
            elif mine[p] != theirs[p]:
                problems.append((0, 'for %s git counts %s line(s) added / %s removed, the patch reader %s / %s: a part of it is hidden from the gates'
                                 % (p.decode('utf-8', 'replace'), _s(theirs[p][0]), _s(theirs[p][1]), _s(mine[p][0]), _s(mine[p][1]))))
    out = {}
    for p, v in mine.items():
        out[p.decode('utf-8', 'surrogateescape')] = ('-', '-') if v == (b'-', b'-') else v
    return out, problems


def _s(v):
    return v.decode() if isinstance(v, bytes) else str(v)


def kind_of(path, data):
    """'am' for a mail of the series (git format-patch shape), 'apply' for a bare diff"""
    return 'am' if data[:5] == b'From ' else 'apply'


if __name__ == '__main__':
    import sys
    bad = 0
    for path in sys.argv[1:]:
        d = open(path, 'rb').read()
        f, pr = verify(d, kind_of(path, d))
        for ln, why in pr:
            bad = 1
            print('%s:%s: %s' % (path, ln or '-', why))
    sys.exit(bad)
