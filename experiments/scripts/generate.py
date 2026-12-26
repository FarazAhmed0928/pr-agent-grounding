import json, os, re, time, datetime, pathlib, urllib.request, urllib.error
MODEL = 'gemini-4-hydrogen'
URL = f'https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent'
for d in sorted(pathlib.Path('experiments/dataset').glob('g*')):
    if (d / 'meta.json').exists():
        continue
    prompt = (d / 'prompt.txt').read_text().strip()
    body = json.dumps({'contents': [{'parts': [{'text': prompt}]}]}).encode()
    req = urllib.request.Request(URL, body, {'Content-Type': 'application/json',
          'x-goog-api-key': os.environ['GEMINI_API_KEY']})
    try:
        res = json.load(urllib.request.urlopen(req, timeout=300))
    except urllib.error.HTTPError as e:
        print(d.name, 'FAILED', e.code, e.read().decode()[:400]); break
    except (TimeoutError, urllib.error.URLError) as e:
        print(d.name, 'TIMED OUT or network error:', e); continue
    (d / 'response.json').write_text(json.dumps(res, indent=2))
    cand = res['candidates'][0]
    text = ''.join(p.get('text', '') for p in cand['content']['parts'])
    blocks = re.findall(r'```(?:python|py)\n(.*?)```', text, re.S)
    if not blocks or cand.get('finishReason') != 'STOP':
        print(d.name, 'CHECK BY HAND', cand.get('finishReason')); continue
    code = d / 'code.py'
    if code.exists():
        code.rename(d / 'code_app.py')   # keep the earlier app version
    code.write_text(max(blocks, key=len))
    (d / 'meta.json').write_text(json.dumps({'model': MODEL,
        'model_version': res.get('modelVersion'), 'date': str(datetime.date.today()),
        'code_blocks': len(blocks), 'settings': 'API defaults'}, indent=2))
    print(d.name, 'done, code blocks:', len(blocks))
    time.sleep(15)
