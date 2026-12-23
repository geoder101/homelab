import json
import os
import pathlib
import re
import sys
import time
import urllib.request

base, model, outfile = sys.argv[1:4]
key = os.getenv('API_KEY')
if not key:
    secret = pathlib.Path.home() / '.config/ai-station/litellm.env'
    key = next(line.split('=', 1)[1] for line in secret.read_text().splitlines() if line.startswith('LITELLM_MASTER_KEY='))
docs = pathlib.Path('/var/home/geoder101/dev/projects/geoder101/ai-station/docs')
names = ('architecture', 'automation', 'benchmark-results', 'concurrency', 'model-profile', 'opencode', 'operations', 'reasoning-profiles')
bundle = '\n\n'.join(f'FILE {name}.md\n{(docs / (name + ".md")).read_text()}' for name in names)

def ask(messages, expected):
    body = json.dumps(dict(model=model, messages=messages, temperature=0, seed=201,
                          max_tokens=1024, stream=True, stream_options={'include_usage': True})).encode()
    req = urllib.request.Request(base + '/v1/chat/completions', body,
                                {'Authorization': f'Bearer {key}', 'Content-Type': 'application/json'})
    start = time.monotonic()
    first = visible = None
    output = reasoning = ''
    usage = {}
    with urllib.request.urlopen(req, timeout=100) as stream:
        for line in stream:
            if not line.startswith(b'data: ') or line.strip() == b'data: [DONE]':
                continue
            data = json.loads(line[6:])
            usage = data.get('usage') or usage
            for entry in data.get('choices', []):
                delta = entry.get('delta', {})
                content = delta.get('content') or ''
                thought = delta.get('reasoning_content') or ''
                if first is None and (content or thought):
                    first = time.monotonic() - start
                if visible is None and content:
                    visible = time.monotonic() - start
                output += content
                reasoning += thought
    metrics = dict(pass_exact=re.fullmatch(re.escape(expected), output.strip()) is not None, output=output,
                   ttft_s=first, visible_ttft_s=visible, wall_s=time.monotonic()-start, usage=usage)
    assistant = {'role': 'assistant', 'content': output}
    if reasoning:
        assistant['reasoning_content'] = reasoning
    return metrics, assistant

history = [{'role': 'user', 'content': ('Use the documents below as reference for three questions. '
    'Answer each with the requested exact fields only.\n\n' + bundle + '\n\nQuestion 1: In the current GPU profile, '
    'what is the per-agent token context, and how many slots are there? Return digits only in the format tokens,slots.') }]
cases = [('cold', '262144,2'), ('warm', '6144'), ('side', 'Station Notes'), ('resume_after_side', '16384')]
out = {}
for name, expected in cases:
    if name == 'warm':
        history.append({'role': 'user', 'content': 'Question 2: What hard thinking ceiling does coder-medium have? Digits only, no separators.'})
    elif name == 'resume_after_side':
        history.append({'role': 'user', 'content': 'Question 3: What total token output cap, including reasoning, does OpenCode use for the current model? Digits only, no separators.'})
    messages = history if name != 'side' else [{'role': 'user', 'content': 'Give this conversation an exact title: Station Notes'}]
    try:
        result, response = ask(messages, expected)
    except Exception as exc:
        out[name] = {'error': str(exc)}
        pathlib.Path(outfile).write_text(json.dumps(out, indent=2))
        raise
    if name != 'side':
        history.append(response)
    out[name] = result
    pathlib.Path(outfile).write_text(json.dumps(out, indent=2))
print(json.dumps(out))
