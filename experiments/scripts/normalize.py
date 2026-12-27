import json
PYLINT = {'no-member':'type_api', 'no-value-for-parameter':'type_api',
  'unexpected-keyword-arg':'type_api', 'undefined-variable':'type_api',
  'unused-import':'style', 'unused-variable':'style', 'invalid-name':'style',
  'singleton-comparison':'style', 'dangerous-default-value':'logic'}
MYPY = {c:'type_api' for c in ['attr-defined','arg-type','operator','call-arg',
  'name-defined','return-value','assignment','index']}

for s in sorted(x.name for x in __import__('pathlib').Path('experiments/samples').iterdir() if x.is_dir()):
    p = f'experiments/static/{s}'; out = {}
    def add(tool, line, rule, cat, msg):
        if cat is None:
            print(s, 'dropped', tool, line, rule); return
        out[(tool, line, rule)] = dict(tool=tool, line=line, rule=rule,
                                       category=cat, message=msg)
    for x in json.load(open(p + '_pylint.json')):
        add('pylint', x['line'], x['symbol'], PYLINT.get(x['symbol']), x['message'])
    for x in json.load(open(p + '_bandit.json'))['results']:
        add('bandit', x['line_number'], x['test_id'], 'security', x['issue_text'])
    for l in open(p + '_mypy.jsonl'):
        if l.startswith('{'):
            x = json.loads(l)
            add('mypy', x['line'], x['code'], MYPY.get(x['code']), x['message'])
    json.dump(list(out.values()), open(p + '_normalized.json', 'w'), indent=2)
    print(s, 'kept', len(out))
