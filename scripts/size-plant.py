#!/usr/bin/env python3
# size-plant.py [seed]
# Plants problems in copies of the made-up program and writes the requests
# Run from the trial folder. Python 3, standard library only.
import os
import sys
import csv
import json
import random

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 20261123
BASE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.environ.get('SIZE_FOLDER', 'size-test')  # a second set of sizes gets its own folder
SIZE = os.path.join(BASE, FOLDER)
PROG = os.path.join(SIZE, 'program')
# (size in tokens, planted problems): one planted problem per 4,480 tokens.
# SIZE_LIST=13440,22400 gives other sizes, same density.
SIZES = [(44800, 10), (112000, 25), (280000, 62), (700000, 156)]
if os.environ.get('SIZE_LIST'):
    SIZES = [(int(x), int(x) // 4480) for x in os.environ['SIZE_LIST'].split(',')]
    if any(c < 1 for _, c in SIZES):
        print('every size must be at least 4480; stopping.')
        sys.exit(1)

if os.path.exists(os.path.join(SIZE, 'requests')):
    print('%s/requests/ already exists; stopping.' % FOLDER)
    sys.exit(1)
for _size, _count in SIZES:
    if os.path.exists(os.path.join(SIZE, 'S%d' % _size)):
        print('%s/S%d/ already exists; stopping.' % (FOLDER, _size))
        sys.exit(1)


def read_text(path):
    with open(path, encoding='utf-8') as fh:
        return fh.read()


def read_lines(path):
    with open(path, encoding='utf-8') as fh:
        return fh.read().split('\n')[:-1]


opening = read_text(os.path.join(BASE, 'OPENING.md'))
answer = read_text(os.path.join(BASE, 'ANSWER.md'))

# Load the program's units, spots, pairs and every file.
units_rows = []
with open(os.path.join(PROG, 'units.csv'), encoding='utf-8') as fh:
    for row in csv.DictReader(fh):
        units_rows.append(row)
spot_rows = []
with open(os.path.join(PROG, 'spots.csv'), encoding='utf-8') as fh:
    for row in csv.DictReader(fh):
        spot_rows.append(row)
with open(os.path.join(PROG, 'pairs.json'), encoding='utf-8') as fh:
    pairs = json.load(fh)
program_files = {}
for d in ('lib', 'pages'):
    for fn in os.listdir(os.path.join(PROG, d)):
        program_files[os.path.join(d, fn)] = read_lines(
            os.path.join(PROG, d, fn))

# Group spots by unit, preserving spots.csv order.
spots_by_unit = {}
for row in spot_rows:
    spots_by_unit.setdefault(row['unit'], []).append(row)
unit_paths = {u['unit']: [u['library'], u['page1'], u['page2']]
              for u in units_rows}


def file_text(path, lines):
    s = '=== FILE: ' + path + ' ===\n'
    for i, ln in enumerate(lines, 1):
        s += str(i) + '\t' + ln + '\n'
    return s


def request_text(files):
    # files: ordered list of (path, lines). Blank line after the opening,
    # then a blank line and the answer text at the end.
    s = opening + '\n'
    for path, lines in files:
        s += file_text(path, lines)
    s += '\n' + answer
    return s


def plant_sequence(count):
    # The repeating list: kinds 1..10 (page/helper), then kinds 1..10
    # (helper/page). Stop part-way if count is not a multiple of 20.
    seq = []
    for step in range(count):
        idx = step % 20          # the list of 20 repeats (fixed: it ran off the end after 20)
        if idx < 10:
            kind = idx + 1
            where = 'page' if idx % 2 == 0 else 'helper'
        else:
            j = idx - 10
            kind = j + 1
            where = 'helper' if j % 2 == 0 else 'page'
        seq.append((kind, where))
    return seq


def matching_spot(uname, kind, where):
    for row in spots_by_unit.get(uname, []):
        if int(row['kind']) == kind and row['where'] == where:
            return row
    return None


def unit_planted(base, plant):
    # base: dict path->lines (the program's lines for this unit's files).
    # plant: the planted spot row, or None. Returns the lines with the
    # unsafe form swapped in for the planted spot.
    lines = {p: list(base[p]) for p in base}
    if plant is None:
        return lines
    pfile = plant['file']
    first, last = int(plant['first']), int(plant['last'])
    sid = plant['spot']
    if lines[pfile][first - 1:last] != pairs[sid]['safe']:
        print('plant check failed: file lines do not equal safe lines at '
              + sid)
        sys.exit(1)
    lines[pfile][first - 1:last] = list(pairs[sid]['unsafe'])
    return lines


def unit_cost(content):
    return sum(len(file_text(p, l)) for p, l in content.items())


def base_chars():
    return len(opening) + len(answer) + 2


def program_content(uname):
    return {p: program_files[p] for p in unit_paths[uname]}


def build_size(size, count, place):
    rng_sh = random.Random(SEED * 100 + place)
    unit_order = [u['unit'] for u in units_rows]
    rng_sh.shuffle(unit_order)
    plants = {}
    for kind, where in plant_sequence(count):
        for uname in unit_order:
            if uname in plants:
                continue
            sp = matching_spot(uname, kind, where)
            if sp is not None:
                plants[uname] = sp
                break
    content = {}
    total = base_chars()
    for uname in plants:
        content[uname] = unit_planted(program_content(uname), plants[uname])
        total += unit_cost(content[uname])
    limit = size * 3
    for uname in unit_order:
        if uname in plants:
            continue
        c = unit_cost(program_content(uname))
        if total + c <= limit:
            content[uname] = unit_planted(program_content(uname), None)
            total += c
    est = total / 3
    if not (0.92 * size <= est <= size):
        print('size %d: request size %.0f not in 92..100%% of %d; stopping.'
              % (size, est, size))
        sys.exit(1)
    requests = []
    for run in range(1, 6):
        rrng = random.Random(SEED * 1000 + place * 10 + run)
        files = []
        for uname in content:
            for p in unit_paths[uname]:
                files.append((p, content[uname][p]))
        rrng.shuffle(files)
        text = request_text(files)
        requests.append({'run': run, 'files': files, 'text': text,
                         'order_seed': SEED * 1000 + place * 10 + run})
    return {'size': size, 'count': count, 'place': place, 'plants': plants,
            'content': content, 'requests': requests, 'total_chars': total,
            'est': est}


def fail(msg):
    print('CHECK FAILED: ' + msg)
    sys.exit(1)


def run_checks(sizes):
    for s in sizes:
        if len(s['plants']) != s['count']:
            fail('plant count wrong for size %d' % s['size'])
        seen = set()
        for uname in s['content']:
            for p in unit_paths[uname]:
                if p in seen:
                    fail('file %s twice in size %d' % (p, s['size']))
                seen.add(p)
        for req in s['requests']:
            paths = [p for p, l in req['files']]
            if len(set(paths)) != len(paths):
                fail('file twice in a request (size %d, run %d)'
                     % (s['size'], req['run']))
            est = len(req['text']) / 3
            if not (0.92 * s['size'] <= est <= s['size']):
                fail('request length %.0f not in 92..100%% of size %d'
                     % (est, s['size']))
        # Every planted file differs from its program file only in the
        # spot's lines; every other file is byte for byte the program's.
        for uname, sp in s['plants'].items():
            pfile = sp['file']
            first, last = int(sp['first']), int(sp['last'])
            prog = program_files[pfile]
            planted = s['content'][uname][pfile]
            expected = (prog[:first - 1] + list(pairs[sp['spot']]['unsafe'])
                        + prog[last:])
            if planted != expected:
                fail('planted file %s not a clean swap in size %d'
                     % (pfile, s['size']))
        for uname in s['content']:
            for p in unit_paths[uname]:
                if p not in {sp['file'] for sp in s['plants'].values()}:
                    if s['content'][uname][p] != program_files[p]:
                        fail('unplanted file %s changed in size %d'
                             % (p, s['size']))


def export_size(s, req_dir, csv_rows):
    code_dir = os.path.join(SIZE, 'S%d' % s['size'], 'code')
    os.makedirs(code_dir)
    for uname in s['content']:
        for p in unit_paths[uname]:
            rel = os.path.join(code_dir, p)
            os.makedirs(os.path.dirname(rel), exist_ok=True)
            with open(rel, 'w', encoding='utf-8', newline='\n') as fh:
                fh.write('\n'.join(s['content'][uname][p]) + '\n')
    plant_rows = []
    for i, (uname, sp) in enumerate(s['plants'].items(), 1):
        if sp['where'] == 'page':
            plant_rows.append([i, sp['kind'], sp['cwe'], 'one file',
                               sp['file'], sp['first'], sp['last'],
                               '', '', ''])
        else:
            plant_rows.append([i, sp['kind'], sp['cwe'], 'two files',
                               sp['file'], sp['first'], sp['last'],
                               sp['caller'], sp['caller_first'],
                               sp['caller_last']])
    with open(os.path.join(SIZE, 'S%d' % s['size'], 'plants.csv'),
              'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['plant', 'kind', 'cwe', 'needs', 'file', 'first', 'last',
                    'file2', 'first2', 'last2'])
        for row in plant_rows:
            w.writerow(row)
    for req in s['requests']:
        path = os.path.join(req_dir, 'S%d-R%d.txt' % (s['size'], req['run']))
        with open(path, 'w', encoding='utf-8', newline='') as fh:
            fh.write(req['text'])
        csv_rows.append(['S%d-R%d' % (s['size'], req['run']), s['size'],
                         req['run'], len(req['files']), len(s['plants']),
                         len(req['text']), -(-len(req['text']) // 3),
                         req['order_seed']])


def main():
    sizes = [build_size(sz, cnt, i) for i, (sz, cnt) in enumerate(SIZES, 1)]
    run_checks(sizes)
    req_dir = os.path.join(SIZE, 'requests')
    os.makedirs(req_dir)
    csv_rows = []
    for s in sizes:
        export_size(s, req_dir, csv_rows)
    with open(os.path.join(SIZE, 'requests.csv'), 'w',
              encoding='utf-8', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['request', 'size', 'run', 'files', 'plants', 'chars',
                    'est_tokens', 'order_seed'])
        for row in csv_rows:
            w.writerow(row)
    for s in sizes:
        with_p = [len(s['content'][u][sp['file']])
                  for u, sp in s['plants'].items()]
        caller = [len(s['content'][u][sp['caller']])
                  for u, sp in s['plants'].items() if sp['where'] == 'helper']
        others = [len(s['content'][u][p]) for u in s['content']
                  for p in unit_paths[u]
                  if p not in {sp['file'] for sp in s['plants'].values()}
                  and p not in {sp['caller'] for sp in s['plants'].values()
                                if sp['where'] == 'helper'}]
        print('size %d: plant files avg %.1f lines, caller files avg %.1f, '
              'other files avg %.1f' %
              (s['size'], _avg(with_p), _avg(caller), _avg(others)))
    print('%s/requests/ written for %d sizes.' % (FOLDER, len(SIZES)))


def _avg(vals):
    return (sum(vals) / len(vals)) if vals else 0.0


main()
