import ast, json, re, pathlib, collections

KEYWORDS = {
 'security': [r'\binject', r'\bcredential', r'\bhard-?coded', r'\bsecret', r'\bpassword',
              r'\bapi key', r'\bsql\b', r'\bdeseriali', r'\bsaniti'],
 'type_api': [r'\btype', r'does not exist', r"doesn't exist", r'\bnonexistent', r'\bargument',
              r'\bparameter', r'\bsignature', r'\battribute', r'instead of an? (int|str)'],
 'style':    [r'\bunused\b', r'never used', r'not used', r'\bnaming\b', r'snake_case',
              r'\bpep ?8', r'== ?true'],
 'logic':    [r'mutable default', r'default argument'],
}
FUNCS = (ast.FunctionDef, ast.AsyncFunctionDef)

def bound(scope):
    names, stack = set(), list(ast.iter_child_nodes(scope))
    while stack:
        n = stack.pop()
        if isinstance(n, FUNCS + (ast.ClassDef,)):
            continue
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            names.add(n.id)
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            names.update((a.asname or a.name).split('.')[0] for a in n.names)
        stack.extend(ast.iter_child_nodes(n))
    return names

def loaded(scope):
    return {n.id for n in ast.walk(scope)
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}

def refuted(text, tree):
    if not re.search(r'\bunused\b|never used|not used', text, re.I):
        return False
    scopes = [tree] + [n for n in ast.walk(tree) if isinstance(n, FUNCS)]
    results = []
    for name in re.findall(r"['`]([A-Za-z_]\w*)['`]", text):
        owners = [s for s in scopes if name in bound(s)]
        if owners:
            results.append(all(name in loaded(s) for s in owners))
    return bool(results) and all(results)

out_dir = pathlib.Path('experiments/matched'); out_dir.mkdir(exist_ok=True)
totals = collections.Counter()
for s in sorted(x.name for x in __import__('pathlib').Path('experiments/samples').iterdir() if x.is_dir()):
    tree = ast.parse(open(f'experiments/samples/{s}/code.py').read())
    flags = json.load(open(f'experiments/static/{s}_normalized.json'))
    for r in (1, 2, 3):
        run = f'{s}_run{r}'
        try:
            review = json.load(open(f'experiments/runs/{run}.json'))['review']
            findings = review['key_issues_to_review']
            assert isinstance(findings, list)
        except Exception:
            print(run, 'FAILED RUN'); totals['failed runs'] += 1; continue
        rows = []
        for f in findings:
            text = f"{f.get('issue_header','')} {f.get('issue_content','')}"
            try:
                a, b = int(f['start_line']), int(f['end_line'])
            except (KeyError, TypeError, ValueError):
                a, b = 0, -10
            near = [x for x in flags if a - 1 <= x['line'] <= b + 1]
            kind = [x for x in near
                    if any(re.search(p, text, re.I) for p in KEYWORDS[x['category']])]
            loc = 'confirmed' if near else 'unconfirmed'
            key = 'confirmed' if kind else 'unconfirmed'
            three = ('refuted' if refuted(text, tree)
                     else 'confirmed' if kind else 'unverifiable')
            rows.append(dict(f, location_only=loc, location_keyword=key,
                             three_way=three, evidence=kind))
            totals['findings'] += 1
            totals['location ' + loc] += 1
            totals['keyword ' + key] += 1
            totals['three-way ' + three] += 1
            print(run, f'{a}-{b}', f.get('issue_header'), '|', loc, '|', key, '|', three)
        json.dump(rows, open(out_dir / f'{run}.json', 'w'), indent=2)
print(dict(totals))
