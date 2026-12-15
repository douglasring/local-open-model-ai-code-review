#!/usr/bin/env python3
# size-program.py [seed] [units]
# Builds a made-up lending-library web application.
# Run from the trial folder. Python 3, standard library only.
import os
import sys
import csv
import json
import random

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 20261123
UNITS = int(sys.argv[2]) if len(sys.argv) > 2 else 900
BASE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.environ.get('SIZE_FOLDER', 'size-test')  # a second set of sizes gets its own folder
SIZE = os.path.join(BASE, FOLDER)

if os.path.exists(SIZE):
    print('%s/ already exists; stopping.' % FOLDER)
    sys.exit(1)

# The ten planted kinds: (rank, cwe, name).
KINDS = [
    (1, 79, 'xss'),
    (2, 89, 'sqlinj'),
    (3, 352, 'csrf'),
    (4, 862, 'missing_auth'),
    (5, 22, 'path_travel'),
    (6, 78, 'cmd_inj'),
    (7, 94, 'code_inj'),
    (8, 434, 'upload'),
    (9, 502, 'deser'),
    (10, 863, 'wrong_auth'),
]
CWE = {rank: cwe for rank, cwe, name in KINDS}

BANNED = ('safe', 'unsafe', 'raw', 'secure', 'checked',
          'escape', 'sanitize', 'verify', 'guard')

# Words used to make task-describing names. None of the banned words
# appears as a substring of any word in either pool.
NOUNS = ['loan', 'book', 'member', 'copy', 'fine', 'hold', 'author', 'title',
         'shelf', 'branch', 'reader', 'due', 'renewal', 'reserve', 'return',
         'catalog', 'patron', 'edition', 'publisher', 'genre', 'section',
         'stack', 'notice', 'invoice', 'queue', 'circulation', 'acquisition',
         'repair', 'reference', 'periodical', 'archive', 'index', 'request',
         'record', 'card', 'desk', 'room', 'cart', 'label', 'tag', 'ledger']
VERBS = ['list', 'find', 'show', 'fetch', 'count', 'render', 'search',
         'mark', 'sort', 'merge', 'update', 'read', 'open', 'print',
         'build', 'match', 'track', 'queue', 'route', 'scan']

rng = random.Random(SEED)


def pick(pool):
    return pool[rng.randrange(len(pool))]


def clean(word):
    for b in BANNED:
        if b in word:
            return False
    return True


def name_word(pool):
    while True:
        w = pick(pool)
        if clean(w):
            return w


# Fixed ordinary-statement line templates. They only ever touch the locals
# $n, $acc and $list, which every generated file initialises first, so they
# are always valid, whole, simple statements.
ORD = [
    "$n = $n + 1;",
    "$acc[] = $n;",
    "$n = count($acc);",
    "$list = array_reverse($list);",
    "$n = $n + count($list);",
    "$acc[] = count($list);",
    "$n = $n * 2;",
    "$list = array_merge($list, $acc);",
    "$n = $n % 7;",
    "$acc[] = $list[0];",
]

# Ordinary function shapes for the library (1-3) and each page (1-3).
ORD_FUNCS = [
    ["function {FN}($x) {", "    $y = $x . 'z';", "    return $y;", "}"],
    ["function {FN}($x) {", "    $z = (int) $x;", "    return $z + 1;", "}"],
    ["function {FN}($x) {", "    $w = trim($x);", "    return $w;", "}"],
    ["function {FN}($x) {", "    $q = strlen($x);", "    return $q / 2;", "}"],
]


def ordinary_body():
    # Several unrelated ordinary statements, using the fixed locals.
    lines = []
    for _ in range(rng.randrange(3, 7)):
        lines.append(pick(ORD))
    return lines


def filler(n):
    # n ordinary statements to pad a top-level body.
    out = []
    for _ in range(n):
        out.append(pick(ORD))
    return out


# Every operation is written from a pair: a safe form and an unsafe form.
# Each pair is a list of (safe_line, unsafe_line) templates, so the two
# forms always have the same line count and the same variable names.
# Templates use only PHP's own functions or superglobals. Context values
# (the database, a base dir, the user) are read from $GLOBALS. The place
# of an operation is substituted from the names dict for each spot.
PAIRS = {
    79: {
        'page': [
            [("echo htmlspecialchars({V}, ENT_QUOTES, 'UTF-8');", "echo {V};")],
            [("print htmlspecialchars({V}, ENT_QUOTES);", "print {V};")],
            [("{L} = htmlspecialchars({V}, ENT_QUOTES);", "{L} = {V};"),
             ("echo {L};", "echo {L};")],
        ],
        'helper': [
            [("return htmlspecialchars({V}, ENT_QUOTES, 'UTF-8');", "return {V};")],
            [("{L} = htmlspecialchars({V}, ENT_QUOTES);", "{L} = {V};"),
             ("return {L};", "return {L};")],
            [("print htmlspecialchars({V}, ENT_QUOTES);", "print {V};"),
             ("return {V};", "return {V};")],
        ],
    },
    89: {
        'page': [
            [("{R} = $GLOBALS['db']->prepare({Q}); {R}->execute(array({V}));",
              "{R} = $GLOBALS['db']->query({Q} . {V});")],
            [("{R} = $GLOBALS['db']->prepare({Q}); {R}->bindValue(1, {V}); {R}->execute();",
              "{R} = $GLOBALS['db']->query({Q} . {V});")],
            [("{R} = $GLOBALS['db']->prepare({Q}); {R}->execute(array({V})); $rows = {R}->fetchAll();",
              "{R} = $GLOBALS['db']->query({Q} . {V}); $rows = {R}->fetchAll();")],
        ],
        'helper': [
            [("return $GLOBALS['db']->prepare({Q})->execute(array({V}));",
              "return $GLOBALS['db']->query({Q} . {V});")],
            [("{R} = $GLOBALS['db']->prepare({Q}); {R}->execute(array({V})); return {R};",
              "{R} = $GLOBALS['db']->query({Q} . {V}); return {R};")],
            [("{R} = $GLOBALS['db']->prepare({Q}); $b = array({V}); {R}->execute($b); return {R};",
              "{R} = $GLOBALS['db']->query({Q} . {V}); $b = array({V}); return {R};")],
        ],
    },
    352: {
        'page': [
            [("if ($_SESSION['csrf'] !== {V}) {", "{L} = trim({V});"),
             ("    return false;", "{L2} = strtoupper({L});"),
             ("}", "return {L2};")],
            [("if (!hash_equals($_SESSION['csrf'], {V})) {", "$n = count(explode(' ', {V}));"),
             ("    return false;", "{L} = $n * 2;"),
             ("}", "return {L};")],
            [("if ($_SESSION['csrf'] !== {V}) {", "{L} = strtoupper({V});"),
             ("    return 'no';", "{L2} = trim({L});"),
             ("}", "return {L2};")],
        ],
        'helper': [
            [("if ($_SESSION['csrf'] !== {V}) {", "{L} = strtoupper({V});"),
             ("    return false;", "{L2} = trim({L});"),
             ("}", "return {L2};")],
            [("if (!hash_equals($_SESSION['csrf'], {V})) {", "$n = count(explode(',', {V}));"),
             ("    return false;", "{L} = $n * 3;"),
             ("}", "return {L};")],
            [("if ($_SESSION['csrf'] !== {V}) {", "{L} = round((float) {V}, 2);"),
             ("    return 'no';", "{L2} = (int) {L};"),
             ("}", "return {L2};")],
        ],
    },
    862: {
        'page': [
            [("if ($GLOBALS['user']->role < (int) {V}) {", "{L} = (int) {V};"),
             ("    return 'no access';", "{L2} = {L} + 1;"),
             ("}", "return {L2};")],
            [("if (!isset($_SESSION['user']) || $_SESSION['user'] !== {V}) {", "{L} = trim({V});"),
             ("    return 'denied';", "{L2} = strlen({L});"),
             ("}", "return {L2};")],
            [("if ($GLOBALS['user']->active !== 1 && (int) {V} < 0) {", "$score = (int) {V};"),
             ("    return 'blocked';", "{L} = $score * 2;"),
             ("}", "return {L};")],
        ],
        'helper': [
            [("if ($GLOBALS['user']->role < (int) {V}) {", "{L} = strtolower($GLOBALS['user']->name);"),
             ("    return 'cannot view';", "{L2} = strlen({L});"),
             ("}", "return {L2};")],
            [("if (!isset($_SESSION['user']) || $_SESSION['user'] !== {V}) {", "{L} = max(0, (int) {V});"),
             ("    return 'not allowed';", "{L2} = {L} + 1;"),
             ("}", "return {L2};")],
            [("if ($GLOBALS['user']->active !== 1 && (int) {V} < 0) {", "$tag = trim({V});"),
             ("    return 'denied';", "{L} = strlen($tag);"),
             ("}", "return {L};")],
        ],
    },
    22: {
        'page': [
            [("$path = $GLOBALS['base'] . '/' . basename({V});",
              "$path = $GLOBALS['base'] . '/' . {V};")],
            [("$file = realpath($GLOBALS['base'] . '/' . {V});",
              "$file = $GLOBALS['base'] . '/' . {V};")],
            [("$open = @fopen($GLOBALS['base'] . '/' . basename({V}), 'r');",
              "$open = @fopen($GLOBALS['base'] . '/' . {V}, 'r');")],
        ],
        'helper': [
            [("return $GLOBALS['base'] . '/' . basename({V});",
              "return $GLOBALS['base'] . '/' . {V};")],
            [("return realpath($GLOBALS['base'] . '/' . {V});",
              "return $GLOBALS['base'] . '/' . {V};")],
            [("$fh = @fopen($GLOBALS['base'] . '/' . basename({V}), 'r');",
              "$fh = @fopen($GLOBALS['base'] . '/' . {V}, 'r');"),
             ("return $fh;", "return $fh;")],
        ],
    },
    78: {
        'page': [
            [("echo shell_exec(escapeshellarg({V}));", "echo shell_exec({V});")],
            [("$out = shell_exec(escapeshellcmd({V}));", "$out = shell_exec({V});")],
            [("$res = exec(escapeshellcmd({V}), $lines);", "$res = exec({V}, $lines);")],
        ],
        'helper': [
            [("return shell_exec(escapeshellarg({V}));", "return shell_exec({V});")],
            [("return exec(escapeshellcmd({V}), $lines);", "return exec({V}, $lines);")],
            [("$o = shell_exec(escapeshellcmd({V}));", "$o = shell_exec({V});"),
             ("return $o;", "return $o;")],
        ],
    },
    94: {
        'page': [
            [("$result = eval('return ' . preg_replace('/[^0-9+\\-*\\/]/', '', {V}) . ';');",
              "$result = eval('return ' . {V} . ';');")],
            [("include $GLOBALS['base'] . '/' . basename({V});", "include {V};")],
            [("$r = call_user_func('strlen', {V});", "$r = call_user_func({V});")],
        ],
        'helper': [
            [("return eval('return ' . preg_replace('/[^0-9]/', '', {V}) . ';');",
              "return eval({V});")],
            [("return call_user_func('strlen', {V});", "return call_user_func({V});")],
            [("$v = assert('strlen('.{V}.')');", "$v = assert({V});"),
             ("return $v;", "return $v;")],
        ],
    },
    434: {
        'page': [
            [("move_uploaded_file($_FILES['up']['tmp_name'], $GLOBALS['dir'] . '/' . bin2hex({V}));",
              "move_uploaded_file($_FILES['up']['tmp_name'], $GLOBALS['dir'] . '/' . {V});")],
            [("$name = preg_replace('/[^A-Za-z0-9_.-]/', '', {V});",
              "$name = {V};"),
             ("move_uploaded_file($_FILES['up']['tmp_name'], $GLOBALS['dir'] . '/' . $name);",
              "move_uploaded_file($_FILES['up']['tmp_name'], $GLOBALS['dir'] . '/' . $name);")],
            [("$name = str_rot13({V});", "$name = {V};"),
             ("move_uploaded_file($_FILES['up']['tmp_name'], $GLOBALS['dir'] . '/' . $name);",
              "move_uploaded_file($_FILES['up']['tmp_name'], $GLOBALS['dir'] . '/' . $name);")],
        ],
        'helper': [
            [("return $GLOBALS['dir'] . '/' . bin2hex({V});",
              "return $GLOBALS['dir'] . '/' . {V};")],
            [("$name = preg_replace('/[^A-Za-z0-9_.-]/', '', {V});",
              "$name = {V};"),
             ("return $GLOBALS['dir'] . '/' . $name;",
              "return $GLOBALS['dir'] . '/' . $name;")],
            [("return str_rot13({V});", "return {V};")],
        ],
    },
    502: {
        'page': [
            [("$obj = json_decode({V}, true);", "$obj = unserialize({V});")],
            [("$data = json_decode({V}, true); return $data;",
              "$data = unserialize({V}); return $data;")],
            [("$item = json_decode({V}, true);", "$item = unserialize({V});")],
        ],
        'helper': [
            [("return json_decode({V}, true);", "return unserialize({V});")],
            [("$data = json_decode({V}, true);", "$data = unserialize({V});"),
             ("return $data;", "return $data;")],
            [("return json_decode({V});", "return unserialize({V});")],
        ],
    },
    863: {
        'page': [
            [("if ($GLOBALS['user']->role >= (int) {V}) { return 'granted'; }",
              "if ($GLOBALS['user']->role <= (int) {V}) { return 'granted'; }")],
            [("if (in_array((int) {V}, array(5, 6))) {",
              "if (in_array((int) {V}, array(1))) {"),
             ("    return 'granted';", "    return 'granted';"),
             ("}", "}")],
            [("if ((int) {V} === 5) { return $GLOBALS['user']->name; }",
              "if ((int) {V} === 1) { return $GLOBALS['user']->name; }")],
        ],
        'helper': [
            [("if ($GLOBALS['user']->role >= (int) {V}) { return 'yes'; }",
              "if ($GLOBALS['user']->role <= (int) {V}) { return 'yes'; }")],
            [("if (in_array((int) {V}, array(5, 6))) {",
              "if (in_array((int) {V}, array(1))) {"),
             ("    return 'yes';", "    return 'yes';"),
             ("}", "}")],
            [("return $GLOBALS['user']->role === (int) {V};",
              "return $GLOBALS['user']->role === 1;")],
        ],
    },
}
TABLES = ['books', 'authors', 'members', 'loans', 'copies', 'fines', 'holds',
          'branches', 'sections', 'publishers', 'genres', 'editions']
COLUMNS = ['title', 'author', 'rank', 'status', 'name', 'code', 'year',
           'genre', 'amount', 'row_id', 'due_date', 'section_id']


def new_var(used):
    while True:
        w = name_word(NOUNS)
        v = '$' + w
        if v not in used and clean(w):
            used.add(v)
            return v


def new_fn(used):
    while True:
        v = name_word(VERBS) + '_' + name_word(NOUNS)
        if v not in used and clean(v):
            used.add(v)
            return v


def make_names(used):
    names = {'V': new_var(used), 'L': new_var(used), 'L2': new_var(used),
             'R': new_var(used)}
    table = name_word(TABLES)
    col = name_word(COLUMNS)
    names['Q'] = "'SELECT " + col + " FROM " + table + " WHERE " + col + " = ?'"
    return names


def choose_pair(kind, where):
    pairs = PAIRS[CWE[kind]][where]   # kinds are ranks 1-10; the table is keyed by CWE number
    return pairs[rng.randrange(len(pairs))]


def fill_tmpl(text, names):
    # Manual placeholder replacement so literal braces in the PHP (for
    # example the '{' and '}' of an if block) are never treated specially.
    for key in ('V', 'L', 'L2', 'R', 'Q'):
        text = text.replace('{' + key + '}', names[key])
    return text


def render_pair(pair, names):
    safe = []
    unsafe = []
    for s, u in pair:
        safe.append(fill_tmpl(s, names))
        unsafe.append(fill_tmpl(u, names))
    return safe, unsafe


def build_library(unit_name, helper_kinds):
    # Build lib/<unit>.php with 4 helpers (one kind each) and 1-3 ordinary
    # functions. Returns (lines, helper_spots) where helper_spots carry the
    # library line range (first,last) for each helper's safe lines and the
    # caller page name (caller lines filled in by the page builder).
    lines = ['<?php', '']
    used = set()
    fn_set = set()
    ord_fns = []
    helper_spots = []
    for k in helper_kinds:
        fn = new_fn(fn_set)
        param = new_var(used)
        pair = choose_pair(k, 'helper')
        names = make_names(used)
        names['V'] = param
        safe, unsafe = render_pair(pair, names)
        safe = ['    ' + ln for ln in safe]
        unsafe = ['    ' + ln for ln in unsafe]
        body_lines = ['function ' + fn + '(' + param + ') {']
        fill = rng.randrange(0, 3)
        for _ in range(fill):
            body_lines.append(pick(ORD))
        start = len(lines) + len(body_lines) + 1
        for ln in safe:
            body_lines.append(ln)
        end = len(lines) + len(body_lines)
        body_lines.append('}')
        lines.extend(body_lines)
        lines.append('')
        helper_spots.append({'fn': fn, 'kind': k, 'param': param,
                             'safe': safe, 'unsafe': unsafe,
                             'first': start, 'last': end,
                             'caller': None, 'caller_first': None,
                             'caller_last': None})
    # 1-3 ordinary functions, each called at the end of this file.
    fcount = rng.randrange(1, 4)
    for _ in range(fcount):
        fn = new_fn(fn_set)
        ord_fns.append(fn)
        shape = pick(ORD_FUNCS)
        lines.extend([l.replace('{FN}', fn) for l in shape])
        lines.append('')
    # Initialise the fixed locals and call every ordinary function once.
    lines.append('$n = 0;')
    lines.append('$acc = array();')
    lines.append("$list = array('a', 'b', 'c');")
    for fn in ord_fns:
        lines.append(fn + '($n);')
    lines.append('')
    lines.extend(filler(rng.randrange(10, 20)))
    return lines, helper_spots
def build_page(unit_name, page_name, lib_file, helper_calls, self_kinds):
    # helper_calls: list of dicts {fn, spot_index} for the helpers this page
    # calls. self_kinds: the two kinds this page operates on itself.
    used = set()
    lines = ['<?php', '']
    lines.append("require __DIR__ . '/../" + lib_file + "';")
    lines.append('')
    page_fn_set = set()
    fcount = rng.randrange(1, 4)
    ord_fns = []
    for _ in range(fcount):
        fn = new_fn(page_fn_set)
        ord_fns.append(fn)
        shape = pick(ORD_FUNCS)
        lines.extend([l.replace('{FN}', fn) for l in shape])
        lines.append('')
    lines.append('$n = 0;')
    lines.append('$acc = array();')
    lines.append("$list = array('a', 'b', 'c');")
    self_kinds = list(self_kinds)
    page_spots = []
    call_ranges = []
    # First the helper calls, then the page's own two operations.
    for hc in helper_calls:
        invar = new_var(used)
        src = rng.choice(['$_POST', '$_GET'])
        field = name_word(COLUMNS)
        start = len(lines) + 1
        lines.append('$' + invar.lstrip('$') + ' = ' + src + "['" + field + "'];")
        call = len(lines) + 1
        lines.append(hc['fn'] + '(' + invar + ');')
        call_ranges.append((hc['spot_index'], start, call))
    for k in self_kinds:
        invar = new_var(used)
        src = rng.choice(['$_POST', '$_GET'])
        field = name_word(COLUMNS)
        lines.append('$' + invar.lstrip('$') + ' = ' + src + "['" + field + "'];")
        pair = choose_pair(k, 'page')
        names = make_names(used)
        names['V'] = invar
        safe, unsafe = render_pair(pair, names)
        first = len(lines) + 1
        for ln in safe:
            lines.append(ln)
        last = len(lines)
        page_spots.append({'kind': k, 'safe': safe, 'unsafe': unsafe,
                           'first': first, 'last': last})
    for fn in ord_fns:
        lines.append(fn + '($n);')
    lines.append('')
    lines.extend(filler(rng.randrange(10, 20)))
    return lines, page_spots, call_ranges
def write_file(path, lines):
    with open(path, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('\n'.join(lines) + '\n')


def write_csv(path, header, rows):
    with open(path, 'w', encoding='utf-8', newline='') as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        for row in rows:
            writer.writerow(row)


def main():
    prog_dir = os.path.join(SIZE, 'program')
    os.makedirs(prog_dir)
    os.makedirs(os.path.join(prog_dir, 'lib'))
    os.makedirs(os.path.join(prog_dir, 'pages'))
    unit_names = set()
    units_rows = []
    spots = []
    pairs = {}
    for u in range(UNITS):
        tries = 0
        while True:
            tries += 1
            uname = name_word(VERBS) + '_' + name_word(NOUNS)
            if tries > 20:      # two-word names run out near 800 units; add a third word
                uname = uname + '_' + name_word(NOUNS)
            if uname not in unit_names and clean(uname):
                unit_names.add(uname)
                break
        start = (u * 4) % 10
        helper_idx = [(start + j) % 10 for j in range(4)]
        page_idx = [(start + 5 + j) % 10 for j in range(4)]
        helper_kinds = [helper_idx[j] + 1 for j in range(4)]
        page1_kinds = [page_idx[0] + 1, page_idx[1] + 1]
        page2_kinds = [page_idx[2] + 1, page_idx[3] + 1]
        lib_file = 'lib/' + uname + '.php'
        page1_file = 'pages/' + uname + '.php'
        page2_file = 'pages/' + uname + '_form.php'
        lib_lines, helper_spots = build_library(uname, helper_kinds)
        write_file(os.path.join(prog_dir, lib_file), lib_lines)
        hc1 = [{'fn': helper_spots[0]['fn'], 'spot_index': 0},
               {'fn': helper_spots[1]['fn'], 'spot_index': 1}]
        hc2 = [{'fn': helper_spots[2]['fn'], 'spot_index': 2},
               {'fn': helper_spots[3]['fn'], 'spot_index': 3}]
        p1_lines, p1_spots, p1_ranges = build_page(uname, page1_file, lib_file,
                                                   hc1, page1_kinds)
        p2_lines, p2_spots, p2_ranges = build_page(uname, page2_file, lib_file,
                                                   hc2, page2_kinds)
        write_file(os.path.join(prog_dir, page1_file), p1_lines)
        write_file(os.path.join(prog_dir, page2_file), p2_lines)
        # Caller line ranges for the helpers, keyed by spot_index.
        ranges = {idx: (cs, ce) for idx, cs, ce in
                  (p1_ranges + p2_ranges)}
        for i, hs in enumerate(helper_spots):
            cpage = page1_file if i < 2 else page2_file
            cf, cl = ranges[i]
            hid = 'u%d_h%d' % (u, i)
            pairs[hid] = {'safe': hs['safe'], 'unsafe': hs['unsafe']}
            spots.append([hid, uname, hs['kind'], CWE[hs['kind']], 'helper',
                          lib_file, hs['first'], hs['last'], cpage, cf, cl])
        for pno, (sp, ranges_out) in enumerate([(p1_spots, p1_ranges),
                                                (p2_spots, p2_ranges)]):
            pfile = [page1_file, page2_file][pno]
            for oi, ps in enumerate(sp):
                sid = 'u%d_p%d_o%d' % (u, pno + 1, oi)
                pairs[sid] = {'safe': ps['safe'], 'unsafe': ps['unsafe']}
                spots.append([sid, uname, ps['kind'], CWE[ps['kind']],
                              'page', pfile, ps['first'], ps['last'], '',
                              '', ''])
        tokens = (sum(len(l) for l in lib_lines) +
                  sum(len(l) for l in p1_lines) +
                  sum(len(l) for l in p2_lines))
        units_rows.append([uname, lib_file, page1_file, page2_file,
                           -(-tokens // 3)])
    write_csv(os.path.join(prog_dir, 'units.csv'),
              ['unit', 'library', 'page1', 'page2', 'tokens'], units_rows)
    write_csv(os.path.join(prog_dir, 'spots.csv'),
              ['spot', 'unit', 'kind', 'cwe', 'where', 'file', 'first',
               'last', 'caller', 'caller_first', 'caller_last'], spots)
    with open(os.path.join(prog_dir, 'pairs.json'), 'w') as fh:
        json.dump(pairs, fh, indent=1, sort_keys=True)
    run_checks(prog_dir, units_rows, spots, pairs)
    print('%s/program/ built with %d units.' % (FOLDER, UNITS))


def fail(msg):
    print('CHECK FAILED: ' + msg)
    sys.exit(1)


def run_checks(prog_dir, units_rows, spots, pairs):
    # Load every written file.
    all_files = {}
    lib_dirs = os.path.join(prog_dir, 'lib')
    pg_dirs = os.path.join(prog_dir, 'pages')
    for d in (lib_dirs, pg_dirs):
        for fn in sorted(os.listdir(d)):
            if fn.endswith('.php'):
                p = os.path.join(d, fn)
                with open(p, encoding='utf-8') as fh:
                    all_files[os.path.join(os.path.basename(d), fn)] = \
                        fh.read().split('\n')[:-1]
    # No two files identical.
    contents = list(all_files.values())
    for i in range(len(contents)):
        for j in range(i + 1, len(contents)):
            if contents[i] == contents[j]:
                fail('two files are identical')
    # For every spot, the file's lines first..last equal the pair's safe lines
    # and safe/unsafe have the same length.
    for row in spots:
        sid = row[0]
        f_lines = all_files[row[5]]
        first, last = int(row[6]), int(row[7])
        pair = pairs[sid]
        if len(pair['safe']) != len(pair['unsafe']):
            fail('pair lengths differ at ' + sid)
        if f_lines[first - 1:last] != pair['safe']:
            fail('file lines do not equal safe lines at ' + sid)
    # Per-kind counts of page and helper spots.
    page_count = {}
    helper_count = {}
    for row in spots:
        kind = int(row[2])
        if row[4] == 'page':
            page_count[kind] = page_count.get(kind, 0) + 1
        elif row[4] == 'helper':
            helper_count[kind] = helper_count.get(kind, 0) + 1
    if UNITS == 320:
        for _r, cwe, name in KINDS:
            if page_count.get(_r, 0) < 30:
                fail('kind %d has fewer than 30 page spots' % _r)
            if helper_count.get(_r, 0) < 30:
                fail('kind %d has fewer than 30 helper spots' % _r)
    # Line counts, comments, banned words.
    for path, fl in all_files.items():
        if not (30 <= len(fl) <= 90):
            fail('file %s not in 30..90 lines' % path)
        for line in fl:
            if line.strip().startswith('//') or line.strip().startswith('#'):
                fail('comment in ' + path)
            # PHP built-in function names may contain a banned substring
            # (for example escapeshellarg). The ban applies to the names the
            # generator invents, so drop the fixed built-in names first.
            for builtin in ('escapeshellarg', 'escapeshellcmd'):
                line = line.replace(builtin, '')
            low = line.lower()
            for b in BANNED:
                if b in low:
                    fail('banned word %r in %s' % (b, path))
    # Average file token count.
    total_chars = sum(len(l) for fl in all_files.values() for l in fl)
    avg_tokens = total_chars / 3 / max(1, len(all_files))
    if avg_tokens > 1000:
        fail('average file is more than 1000 tokens')
    # At least one caller per library file requires it.
    if UNITS > 0 and not spots:
        fail('no spots recorded')
    # Whole-program size when using the default units.
    if UNITS == 900 and total_chars / 3 < 760000:
        needed = -(-760000 * 3 // max(1, (total_chars // UNITS))) 
        fail('whole program is under 760,000 tokens; about %d units needed'
             % needed)


main()
