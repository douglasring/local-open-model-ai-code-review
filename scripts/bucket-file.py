#!/usr/bin/env python3
"""One bucket per file, built from the notes.

Usage (from the trial folder):

    python3 bucket-file.py CAP CORE_SHARE [ratio]

    CAP         the most tokens a bucket may hold (a whole number)
    CORE_SHARE  a number between 0 and 1; the share of pages whose include
                chain must hold a file for it to be core. It has no default.
    ratio       characters per token (default 3); a file's tokens are its
                bytes divided by the ratio, rounded up

Reads only the notes: groups/files.csv, groups/facts.csv,
groups/facts-more.csv and groups/unresolved.csv. It never opens the code.
It uses only the facts of kind `calls`, `uses`, `defines`, `sends-to` and
`page`. Writes groups/buckets.csv, groups/bucket-sizes.csv,
groups/bucket-same.csv, groups/bucket-left-out.csv and groups/core.csv,
and refuses to run if any of them already exists.

Each own file is reviewed in its own bucket. Other own files join it as
context: the files it includes (nearest first), then the own files that
define what it calls, then the pages it sends data to, until the bucket is
at CAP.

Python 3, standard library only. Same notes in, same bytes out.
"""

import csv
import math
import os
import sys
from collections import deque

GROUPS = 'groups'
FILES_CSV = 'files.csv'
FACTS_CSV = 'facts.csv'
FACTS_MORE_CSV = 'facts-more.csv'
UNRESOLVED_CSV = 'unresolved.csv'
BUCKETS_CSV = 'buckets.csv'
BUCKET_SIZES_CSV = 'bucket-sizes.csv'
BUCKET_SAME_CSV = 'bucket-same.csv'
BUCKET_LEFT_OUT_CSV = 'bucket-left-out.csv'
CORE_CSV = 'core.csv'

SORT = 'a file under review'
ROLE_UNDER_REVIEW = 'under review'
ROLE_INCLUDED = 'included'
ROLE_DEFINES = 'defines what it calls'
ROLE_SENT_TO = 'sent to'
KINDS = ('calls', 'uses', 'defines', 'sends-to', 'page')


def die(message):
    sys.exit('bucket-file.py: ' + message)


def parse_args(argv):
    """CAP CORE_SHARE [ratio]; see the module docstring."""
    if len(argv) < 3 or len(argv) > 4:
        die('usage: python3 bucket-file.py CAP CORE_SHARE [ratio]')
    try:
        cap = int(argv[1])
    except ValueError:
        die('CAP must be a whole number of tokens, got %r' % argv[1])
    if cap < 1:
        die('CAP must be at least 1 token, got %d' % cap)
    try:
        core_share = float(argv[2])
    except ValueError:
        die('CORE_SHARE must be a number, got %r' % argv[2])
    if not 0 <= core_share <= 1:
        die('CORE_SHARE must be between 0 and 1, got %r' % argv[2])
    ratio = 3.0
    if len(argv) > 3:
        try:
            ratio = float(argv[3])
        except ValueError:
            die('ratio must be a number, got %r' % argv[3])
    if ratio <= 0:
        die('ratio must be positive, got %r' % argv[3])
    return cap, core_share, ratio


def norm(name):
    """Two names are the same when their last \\ part, made lower case,
    matches; nothing else is done to a name."""
    return name.split('\\')[-1].lower()


def read_notes():
    """Read the four notes files; never the code.

    Returns (files, calls, uses, defines, sends, pages, unresolved):
      files: path -> {'label', 'bytes'}
      calls/uses/defines/sends: path -> set of normalized names
      pages: set of paths with a `page` fact
      unresolved: list of {'file', 'kind', 'text'}
    """
    files = {}
    with open(os.path.join(GROUPS, FILES_CSV), newline='', encoding='utf-8') as handle:
        for row in csv.DictReader(handle):
            files[row['file']] = {'label': row['label'], 'bytes': int(row['bytes'])}
    calls, uses, defines, sends = {}, {}, {}, {}
    pages = set()
    note_kinds = {'calls': calls, 'uses': uses,
                  'defines': defines, 'sends-to': sends}
    for name in (FACTS_CSV, FACTS_MORE_CSV):
        with open(os.path.join(GROUPS, name), newline='', encoding='utf-8') as handle:
            for row in csv.DictReader(handle):
                kind = row['kind']
                file = row['file']
                if kind == 'page':
                    pages.add(file)
                    continue
                if kind not in note_kinds:
                    continue
                # a file path is matched exactly; only a function or class name is folded
                value = row['name'] if kind in ('calls', 'sends-to') else norm(row['name'])
                note_kinds[kind].setdefault(file, set()).add(value)
    unresolved = []
    with open(os.path.join(GROUPS, UNRESOLVED_CSV), newline='', encoding='utf-8') as handle:
        for row in csv.DictReader(handle):
            unresolved.append({'file': row['file'], 'kind': row['kind'],
                               'text': row['text']})
    return files, calls, uses, defines, sends, pages, unresolved


def prepare(files):
    """Split the files into own and borrowed, and index names by form.

    Returns (own, by_norm): own is path -> bytes for label `own`; by_norm
    maps a normalized name to the list of listed file paths matching it.
    """
    own = {}
    by_norm = {}
    for path, info in files.items():
        if info['label'] == 'own':
            own[path] = info['bytes']
        by_norm.setdefault(path, []).append(path)
    return own, by_norm


def targets(facts, file, by_norm, own):
    """The named files of one file's facts of one kind.

    Returns (own paths, borrowed paths, unlisted names):
      own paths      the named files that are rows of files.csv and own
      borrowed paths the named files that are rows of files.csv and borrowed
      unlisted names the names that are not a row of files.csv
    """
    listed = set()
    unlisted = set()
    for name in facts.get(file, ()):
        matched = by_norm.get(name, ())
        if not matched:
            unlisted.add(name)
        else:
            listed.update(matched)
    own_paths = {path for path in listed if path in own}
    return own_paths, listed - own_paths, unlisted


def include_chain(start, calls, by_norm, own):
    """Every own file reached by following `calls` from `start`, through own
    files only, to the end; each file counts once (loops are harmless), and
    the start itself is not in its own chain."""
    reached = set()
    stack = [start]
    while stack:
        cur = stack.pop()
        own_paths, _, _ = targets(calls, cur, by_norm, own)
        for path in own_paths:
            if path == start or path in reached:
                continue
            reached.add(path)
            stack.append(path)
    return reached


def tokens_of(path, ratio, own):
    """A file's tokens: its bytes divided by the ratio, rounded up."""
    return math.ceil(own[path] / ratio)


def find_core(own, calls, by_norm, pages, core_share):
    """(core set, core rows). With no pages there is no core.

    A page is an own file with a `page` fact. Its include chain is every own
    file reached by following `calls`, through own files only, once each,
    without the page itself. An own file is core when it is in the include
    chain of more than CORE_SHARE of the pages. Rows are in path order:
    (file, pages that hold it, share to four decimal places).
    """
    page_files = [path for path in sorted(own) if path in pages]
    if not page_files:
        return set(), []
    counts = {path: 0 for path in own}
    for page in page_files:
        for path in include_chain(page, calls, by_norm, own):
            counts[path] += 1
    core = {path for path in own
            if counts[path] > core_share * len(page_files)}
    rows = [(path, counts[path], format(counts[path] / len(page_files), '.4f'))
            for path in sorted(core)]
    return core, rows


def build_bucket(F, cap, ratio, own, calls, uses, defin, sends,
                 by_norm, core, unresolved):
    """One bucket for the own file F.

    Returns (rows, tokens, oversize, lefts):
      rows      [(path, role, why)] with F first, then the candidates that fit
      tokens    the bucket's tokens
      oversize  True when F alone is larger than CAP
      lefts     [(file, tier, reason)] written down as left out, in order
    """
    f_tokens = tokens_of(F, ratio, own)
    oversize = f_tokens > cap
    lefts = []
    seen_lefts = set()

    def add_left(file, tier, reason):
        entry = (file, tier, reason)
        if entry not in seen_lefts:
            seen_lefts.add(entry)
            lefts.append(entry)

    # The own files that define each name F uses.
    chain_f = include_chain(F, calls, by_norm, own)

    # Tier b: pick, for each name F uses, the one own file that defines it.
    definers = {}
    for name in uses.get(F, ()):
        defs = defin.get(name, ())
        if not defs or F in defs:
            continue
        if len(defs) == 1:
            definers[name] = next(iter(defs))
        else:
            in_chain = defs & chain_f
            if len(in_chain) == 1:
                definers[name] = next(iter(in_chain))
            else:
                for path in defs:
                    add_left(path, 'b', 'more than one file defines ' + name)

    # The names each definer file defines, in name order.
    names_of = {}
    for name, path in definers.items():
        names_of.setdefault(path, []).append(name)
    for path in names_of:
        names_of[path].sort()

    # Tier a: walk `calls` outward from F through own non-core files. A
    # file's distance is the fewest steps that reach it. Core files and
    # borrowed files are not candidates and the walk does not go through
    # them; names that are not a row of files.csv add nothing.
    dist = {}
    queue = deque([(F, 0)])
    while queue:
        cur, distance = queue.popleft()
        own_paths, borrowed, unlisted = targets(calls, cur, by_norm, own)
        for path in own_paths:
            if path == F or path in dist:
                continue
            if path in core:
                add_left(path, 'a', 'core')
                continue
            dist[path] = distance + 1
            queue.append((path, distance + 1))
        for path in borrowed:
            add_left(path, 'a', 'borrowed')
        for name in unlisted:
            add_left(name, 'a', 'not a listed file')

    # The candidates in order: tier a (distance, path), then tier b (fewest
    # names, path), then tier c (path). A file is a candidate once, in the
    # first tier that names it; F is never its own candidate.
    candidates = [(path, 'a', dist[path], names_of.get(path, []))
                  for path in sorted(dist, key=lambda p: (dist[p], p))]
    tier_b = []
    for path in set(definers.values()):
        if path in dist:
            continue
        tier_b.append((path, len(names_of.get(path, []))))
    tier_b.sort(key=lambda item: (-item[1], item[0]))
    for path, _ in tier_b:
        if path in core:
            seen_lefts.discard((path, 'a', 'core'))
            lefts = [entry for entry in lefts if entry != (path, 'a', 'core')]
        candidates.append((path, 'b', None, names_of.get(path, [])))
    own_sent, borrowed_sent, unlisted_sent = targets(sends, F, by_norm, own)
    already = set(dist) | set(definers.values())
    for path in sorted(own_sent):
        if path != F and path not in already:
            candidates.append((path, 'c', None, []))
    for path in borrowed_sent:
        add_left(path, 'c', 'borrowed')
    for name in unlisted_sent:
        add_left(name, 'c', 'not a listed file')

    # Step 3: take the candidates in order; add a candidate when the bucket
    # stays at CAP. Otherwise write it down as left out. When F alone is over
    # the cap, no candidate fits and each is written with that reason.
    rows = [(F, ROLE_UNDER_REVIEW, '')]
    in_bucket = {F}
    tokens = f_tokens
    for path, tier, distance, names in candidates:
        if path in in_bucket:
            continue
        size = tokens_of(path, ratio, own)
        if oversize:
            add_left(path, tier, 'file under review is over the cap')
            continue
        if tokens + size <= cap:
            tokens += size
            in_bucket.add(path)
            if tier == 'a':
                why = 'distance %d' % distance
                if names:
                    why += '; defines: ' + '; '.join(names)
                rows.append((path, ROLE_INCLUDED, why))
            elif tier == 'b':
                rows.append((path, ROLE_DEFINES, 'defines: ' + '; '.join(names)))
            else:
                rows.append((path, ROLE_SENT_TO, ''))
        else:
            add_left(path, tier, 'no room')

    # Step 4: each unresolved row for F whose kind is calls or sends-to is
    # written down as left out, with the reason and its text.
    for row in unresolved:
        if row['file'] == F and row['kind'] in ('calls', 'sends-to'):
            lefts.append((row['text'], '', 'could not be followed'))
    return rows, tokens, oversize, lefts


def build_buckets(cap, ratio, own, calls, uses, defines, sends,
                  by_norm, core, unresolved):
    """One bucket per own file, in path order. A bucket set aside because it
    holds the same files as an earlier one keeps its number."""
    buckets = []
    defin = {}          # name -> the own files that define it (worked out once)
    for path in own:
        for name in defines.get(path, ()):
            defin.setdefault(name, set()).add(path)
    for path in sorted(own):
        rows, tokens, oversize, lefts = build_bucket(
            path, cap, ratio, own, calls, uses, defin, sends,
            by_norm, core, unresolved)
        buckets.append({'number': len(buckets) + 1, 'name': path,
                        'rows': rows, 'tokens': tokens,
                        'oversize': oversize, 'lefts': lefts})
    seen = {}
    for bucket in buckets:
        mark = frozenset(path for path, _role, _why in bucket['rows'])
        if mark in seen:
            bucket['same_as'] = seen[mark]
        else:
            seen[mark] = bucket['number']
            bucket['same_as'] = None
    return buckets


def write_csv(name, header, rows):
    with open(os.path.join(GROUPS, name), 'w', newline='', encoding='utf-8') as handle:
        writer = csv.writer(handle, lineterminator='\n')
        writer.writerow(header)
        writer.writerows(rows)


def bucket_rows(buckets):
    rows = []
    for bucket in buckets:
        if bucket['same_as'] is not None:
            continue
        for path, role, why in sorted(bucket['rows'], key=lambda row: row[0]):
            rows.append([str(bucket['number']), SORT, bucket['name'], '1', '1',
                         path, role, why])
    rows.sort(key=lambda row: (int(row[0]), row[5]))
    return rows


def size_rows(buckets):
    rows = []
    for bucket in buckets:
        if bucket['same_as'] is not None:
            continue
        rows.append([str(bucket['number']), SORT, bucket['name'], '1',
                     str(len(bucket['rows'])), str(bucket['tokens']),
                     'yes' if bucket['oversize'] else ''])
    return rows


def same_rows(buckets):
    rows = []
    for bucket in buckets:
        if bucket['same_as'] is not None:
            rows.append([str(bucket['number']), bucket['name'],
                         str(bucket['same_as'])])
    return rows


def left_out_rows(buckets):
    rows = []
    for bucket in buckets:
        for file, tier, reason in bucket['lefts']:
            rows.append([str(bucket['number']), bucket['name'], file, tier, reason])
    rows.sort(key=lambda row: (int(row[0]), row[3], row[2], row[4]))
    return rows


def main(argv):
    cap, core_share, ratio = parse_args(argv)
    existing = [name for name in (BUCKETS_CSV, BUCKET_SIZES_CSV, BUCKET_SAME_CSV,
                                  BUCKET_LEFT_OUT_CSV, CORE_CSV)
                if os.path.exists(os.path.join(GROUPS, name))]
    if existing:
        die('refusing to overwrite ' + ', '.join(existing)
            + '; move the old ones aside first')
    files, calls, uses, defines, sends, pages, unresolved = read_notes()
    own, by_norm = prepare(files)
    core, core_rows = find_core(own, calls, by_norm, pages, core_share)
    buckets = build_buckets(cap, ratio, own, calls, uses, defines, sends,
                            by_norm, core, unresolved)
    write_csv(BUCKETS_CSV,
              ['bucket', 'sort', 'name', 'piece', 'pieces', 'file', 'role', 'why'],
              bucket_rows(buckets))
    write_csv(BUCKET_SIZES_CSV,
              ['bucket', 'sort', 'name', 'piece', 'files', 'tokens', 'oversize'],
              size_rows(buckets))
    write_csv(BUCKET_SAME_CSV, ['bucket', 'name', 'same-as'], same_rows(buckets))
    write_csv(BUCKET_LEFT_OUT_CSV,
              ['bucket', 'name', 'file', 'tier', 'reason'], left_out_rows(buckets))
    write_csv(CORE_CSV, ['file', 'pages', 'share'], core_rows)
    kept = sum(1 for bucket in buckets if bucket['same_as'] is None)
    set_aside = len(buckets) - kept
    oversize = sum(1 for bucket in buckets if bucket['oversize'])
    left_out = sum(len(bucket['lefts']) for bucket in buckets)
    print('%d buckets kept, %d set aside, %d oversize, %d core files, '
          '%d rows left out' % (kept, set_aside, oversize, len(core), left_out))


if __name__ == '__main__':
    main(sys.argv)
