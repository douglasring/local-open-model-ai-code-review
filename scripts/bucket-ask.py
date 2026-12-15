#!/usr/bin/env python3
"""Follow-up buckets built from the answers of one finished pass.

Usage (from the trial folder):

    python3 bucket-ask.py PASS CAP NAME [NAME...]

    PASS    the pass number whose answers are read (1, 2 or 3)
    CAP     the most tokens a follow-up bucket may hold; a file's tokens
            are its bytes divided by 3, rounded up
    NAME    a run label; run NAME's folder is ../review-grading/run-NAME/

Reads groups/files.csv and groups/buckets.csv, the saved answers of one
finished pass, and every earlier groups/asks-pass<N>.csv. It never sends
anything. Writes groups/asks-pass<PASS>.csv and
groups/asks-pass<PASS>-log.csv, and refuses to run if either exists.

Python 3, standard library only. Same inputs, same bytes out.
"""

import csv
import math
import os
import re
import sys

GROUPS = 'groups'
FILES_CSV = 'files.csv'
BUCKETS_CSV = 'buckets.csv'
RUN_DIR = os.path.join('..', 'review-grading')
REPLIES_DIR = 'replies'
TOOBIG_DIR = 'toobig'
ASK_FMT = 'asks-pass%d.csv'
ASK_LOG_FMT = 'asks-pass%d-log.csv'

WORD_RE = re.compile(r'[A-Za-z0-9_./-]+')

SORT = 'asked for'
ROLE_ASKED = 'asked for'
ROLE_FINDING = 'finding file'

DECISIONS = ('borrowed', 'already together', 'asked in an earlier pass',
             'too big together', 'new bucket', 'no such file',
             'more than one file fits')


def die(message):
    sys.exit('bucket-ask.py: ' + message)


def parse_args(argv):
    """PASS CAP NAME [NAME...]; see the module docstring."""
    if len(argv) < 4:
        die('usage: python3 bucket-ask.py PASS CAP NAME [NAME...]')
    try:
        pass_no = int(argv[1])
    except ValueError:
        die('PASS must be a whole number, got %r' % argv[1])
    if pass_no not in (1, 2, 3):
        die('PASS must be 1, 2 or 3, got %d' % pass_no)
    try:
        cap = int(argv[2])
    except ValueError:
        die('CAP must be a whole number of tokens, got %r' % argv[2])
    if cap < 1:
        die('CAP must be at least 1 token, got %d' % cap)
    return pass_no, cap, argv[3:]


def read_files():
    """Read groups/files.csv.

    Returns (owners, listed, bytes_of, endings):
      owners   the own file paths (label `own`)
      listed   every file path (every row)
      bytes_of path -> bytes
      endings  the text after the last `.` of each listed path that has one
    """
    owners = set()
    listed = set()
    bytes_of = {}
    endings = set()
    with open(os.path.join(GROUPS, FILES_CSV), newline='',
              encoding='utf-8') as handle:
        for row in csv.DictReader(handle):
            path = row['file']
            listed.add(path)
            bytes_of[path] = int(row['bytes'])
            if row['label'] == 'own':
                owners.add(path)
            if '.' in path:
                endings.add(path.rsplit('.', 1)[1])
    return owners, listed, bytes_of, endings


def tokens_of(path, bytes_of):
    """A file's tokens: its bytes divided by 3, rounded up."""
    return math.ceil(bytes_of[path] / 3)


def trim_run(run):
    """Drop a leading `./` or `/` as many times as one is there, then
    trailing `.` characters likewise; the rest is what is compared."""
    while run.startswith('./'):
        run = run[2:]
    while run.startswith('/'):
        run = run[1:]
    while run.endswith('.'):
        run = run[:-1]
    return run


def kept_runs(lines, endings):
    """The kept runs of one block's lines, in order.

    A word that could be a file is a longest run of the allowed characters.
    After trimming, keep it only if it ends with `.` followed by an ending
    that some listed file has.
    """
    text = '\n'.join(lines)
    runs = []
    for match in WORD_RE.finditer(text):
        run = trim_run(match.group())
        if not run or '.' not in run:
            continue
        if run.rsplit('.', 1)[1] in endings:
            runs.append(run)
    return runs


_SUFFIX_INDEX = {}


def named_files(run, candidates):
    """The candidate paths a run names: equal to the run, or ending with a
    slash and the run. Case must match exactly.

    The answer is looked up in an index of every path's endings-after-a-slash,
    built once per set of candidates (the plain scan took hours on a
    real run's answers).
    """
    key = id(candidates)
    index = _SUFFIX_INDEX.get(key)
    if index is None:
        index = {}
        for path in candidates:
            parts = path.split('/')
            for i in range(len(parts)):
                index.setdefault('/'.join(parts[i:]), []).append(path)
        _SUFFIX_INDEX[key] = index
    return index.get(run, [])


def blocks_of_answer(lines):
    """The answer's blocks as (finding_file, lines) in order.

    The first block has finding_file None. Each later block's finding_file
    comes from its `FINDING |` line, and that line is left out of the
    block's lines.
    """
    blocks = []
    pending_file = None
    pending = []
    for line in lines:
        if line.startswith('FINDING |'):
            blocks.append((pending_file, pending))
            pending_file = line[len('FINDING |'):].split('|')[0].strip()
            pending = []
        else:
            pending.append(line)
    blocks.append((pending_file, pending))
    return blocks


def block_file(block, bucket):
    """A for a block: the finding file when it names exactly one of the
    bucket's files, else the bucket's file under review."""
    finding_file, _lines = block
    if finding_file is not None:
        matched = named_files(finding_file, bucket['files'])
        if len(matched) == 1:
            return matched[0]
    return bucket['name']


def read_main_buckets(owners):
    """Read groups/buckets.csv, grouped and validated.

    Returns a list of bucket dicts with 'number' (int), 'name' (file under
    review) and 'files' (sorted paths). Stops if any main bucket has more
    than one piece, holds a file that is not an own file, or has a name that
    is not one of its own files.
    """
    by_number = {}
    with open(os.path.join(GROUPS, BUCKETS_CSV), newline='',
              encoding='utf-8') as handle:
        for row in csv.DictReader(handle):
            number = int(row['bucket'])
            if int(row['pieces']) > 1:
                die('bucket %d has more than one piece' % number)
            if row['file'] not in owners:
                die('bucket %d holds a file that is not an own file: %s'
                    % (number, row['file']))
            bucket = by_number.setdefault(
                number, {'number': number, 'name': row['name'], 'files': []})
            bucket['files'].append(row['file'])
    buckets = []
    for number in sorted(by_number):
        bucket = by_number[number]
        bucket['files'] = sorted(bucket['files'])
        if bucket['name'] not in bucket['files']:
            die('bucket %d has a name that is not one of its files: %s'
                % (number, bucket['name']))
        buckets.append(bucket)
    return buckets


def read_earlier(pass_no):
    """The earlier batches as (pass number, bucket dicts), for each N smaller
    than PASS whose asks-pass<N>.csv exists.
    """
    earlier = []
    for n in range(1, pass_no):
        path = os.path.join(GROUPS, ASK_FMT % n)
        if not os.path.exists(path):
            continue
        by_number = {}
        with open(path, newline='', encoding='utf-8') as handle:
            for row in csv.DictReader(handle):
                number = int(row['bucket'])
                by_number.setdefault(number, []).append(row['file'])
        buckets = [{'number': number, 'files': sorted(paths)}
                   for number, paths in sorted(by_number.items())]
        earlier.append((n, buckets))
    return earlier


def read_answer(path):
    """The saved answer as a list of lines; bad bytes replaced, `\\r` before a
    line end dropped, lines split at `\\n`.
    """
    with open(path, newline='', encoding='utf-8', errors='replace') as handle:
        text = handle.read()
    return text.replace('\r\n', '\n').split('\n')


_WHERE = {}


def decide(A, run, bucket, main_buckets, earlier, cap, owners, listed,
           bytes_of):
    """Decide one (A, run) of one answer.

    Returns (decision, detail, X, pair): decision is None when nothing is
    recorded; X is the named file, or None; pair is (A, X) for `new bucket`.
    """
    matched = named_files(run, listed)
    if not matched:
        return ('no such file', '', None, None)
    if len(matched) > 1:
        return ('more than one file fits', '', None, None)
    X = matched[0]
    if X in bucket['files']:
        return (None, '', X, None)
    if X not in owners:
        return ('borrowed', '', X, None)
    if X == A:
        return (None, '', X, None)
    where = _WHERE.get(id(main_buckets))
    if where is None:            # file -> the main buckets that hold it, built once
        where = {}
        for b in main_buckets:
            for path in b['files']:
                where.setdefault(path, set()).add(b['number'])
        _WHERE[id(main_buckets)] = where
    holding = where.get(A, set()) & where.get(X, set())
    if holding:
        return ('already together', str(min(holding)), X, None)
    for n, batch in earlier:
        for earlier_bucket in batch:
            if set(earlier_bucket['files']) == {A, X}:
                return ('asked in an earlier pass', str(n), X, None)
    if tokens_of(A, bytes_of) + tokens_of(X, bytes_of) > cap:
        return ('too big together', '', X, None)
    return ('new bucket', '', X, (A, X))


def process_answer(name, name_index, bucket, answer_path, main_buckets,
                   earlier, pass_no, cap, owners, listed, bytes_of, endings):
    """Process one answer file.

    Returns (log_rows, new_requests); each request carries which file was the
    named X of its pair.
    """
    lines = read_answer(answer_path)
    job = 'B%d-P1-R%d' % (bucket['number'], pass_no)
    log_rows = []
    new_requests = []
    seen = set()
    for block in blocks_of_answer(lines):
        A = block_file(block, bucket)
        for run in kept_runs(block[1], endings):
            key = (A, run)
            if key in seen:
                continue
            seen.add(key)
            decision, detail, X, pair = decide(
                A, run, bucket, main_buckets, earlier, cap, owners, listed,
                bytes_of)
            if decision is None:
                continue
            log_rows.append({
                'name': name, 'name_index': name_index,
                'bucket_number': bucket['number'], 'job': job,
                'finding_file': A, 'named': X if X is not None else run,
                'decision': decision, 'detail': detail})
            if pair is not None:
                new_requests.append((name_index, bucket['number'], name, job,
                                     frozenset(pair), pair[1]))
    return log_rows, new_requests


def write_csv(name, header, rows):
    with open(os.path.join(GROUPS, name), 'w', newline='',
              encoding='utf-8') as handle:
        writer = csv.writer(handle, lineterminator='\n')
        writer.writerow(header)
        writer.writerows(rows)


def main(argv):
    pass_no, cap, names = parse_args(argv)
    ask_name = ASK_FMT % pass_no
    ask_log_name = ASK_LOG_FMT % pass_no
    existing = [name for name in (ask_name, ask_log_name)
                if os.path.exists(os.path.join(GROUPS, name))]
    if existing:
        die('refusing to overwrite ' + ', '.join(existing)
            + '; move the old ones aside first')
    owners, listed, bytes_of, endings = read_files()
    buckets = read_main_buckets(owners)
    missing = 0
    answers_read = 0
    too_big = 0
    for name in names:
        for bucket in buckets:
            answer = os.path.join(RUN_DIR, 'run-%s' % name, REPLIES_DIR,
                                  'B%d-P1-R%d.txt' % (bucket['number'], pass_no))
            toobig = os.path.join(RUN_DIR, 'run-%s' % name, TOOBIG_DIR,
                                  'B%d-P1-R%d.txt' % (bucket['number'], pass_no))
            if os.path.exists(answer):
                answers_read += 1
            elif os.path.exists(toobig):
                too_big += 1
            else:
                missing += 1
    if missing:
        die('%d answer file(s) missing' % missing)
    earlier = read_earlier(pass_no)
    log_rows = []
    new_requests = []
    for name_index, name in enumerate(names):
        for bucket in buckets:
            answer = os.path.join(RUN_DIR, 'run-%s' % name, REPLIES_DIR,
                                  'B%d-P1-R%d.txt' % (bucket['number'], pass_no))
            if not os.path.exists(answer):
                continue
            rows, requests = process_answer(
                name, name_index, bucket, answer, buckets, earlier, pass_no,
                cap, owners, listed, bytes_of, endings)
            log_rows.extend(rows)
            new_requests.extend(requests)
    log_rows.sort(key=lambda row: (row['name_index'], row['bucket_number'],
                                   row['finding_file'], row['named'],
                                   row['decision']))
    pairs = {}
    for name_index, bucket_number, name, job, pset, X in new_requests:
        entry = pairs.setdefault(pset, {'xset': set(), 'req': []})
        entry['xset'].add(X)
        entry['req'].append((name_index, bucket_number, name, job))
    ordered = sorted(pairs.items(), key=lambda item: sorted(item[0]))
    ask_rows = []
    for index, (pset, entry) in enumerate(ordered, start=1):
        low, high = sorted(pset)
        _index, _bucket_number, why_name, why_job = min(entry['req'])
        why = '%s %s' % (why_name, why_job)
        joined = '%s + %s' % (low, high)
        ask_rows.append([str(index), SORT, joined, '1', '1', low,
                         ROLE_ASKED if low in entry['xset'] else ROLE_FINDING,
                         why])
        ask_rows.append([str(index), SORT, joined, '1', '1', high,
                         ROLE_ASKED if high in entry['xset'] else ROLE_FINDING,
                         why])
    ask_rows.sort(key=lambda row: (int(row[0]), row[5]))
    log_out = [[row['name'], row['job'], row['finding_file'], row['named'],
                row['decision'], row['detail']] for row in log_rows]
    write_csv(ask_name, ['bucket', 'sort', 'name', 'piece', 'pieces', 'file',
                         'role', 'why'], ask_rows)
    write_csv(ask_log_name, ['run', 'job', 'finding_file', 'named',
                             'decision', 'detail'], log_out)
    counts = {}
    for row in log_rows:
        counts[row['decision']] = counts.get(row['decision'], 0) + 1
    print('%d answers read, %d buckets skipped as too big to send' % (answers_read, too_big))
    for decision in DECISIONS:
        print('%s: %d' % (decision, counts.get(decision, 0)))
    print('%d follow-up buckets' % len(ordered))


if __name__ == '__main__':
    main(sys.argv)
