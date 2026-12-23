import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time

repo = pathlib.Path('/var/home/geoder101/dev/projects/geoder101/ai-station')
label, mode = sys.argv[1:3]
base = pathlib.Path(tempfile.mkdtemp(prefix=f'strata-app-{label}-', dir='/tmp/opencode'))
script = 'scripts/summarize-moe-benchmarks'
(base / 'scripts').mkdir()
shutil.copyfile(repo / script, base / script)
subprocess.run(['git', 'init', '-q', str(base)], check=True)
subprocess.run(['git', '-C', str(base), 'add', '--', script], check=True)
config = {'$schema': 'https://opencode.ai/config.json', 'share': 'disabled', 'autoupdate': False,
          'permission': {'*': 'deny', 'read': 'allow', 'edit': {'*': 'deny', script: 'allow'},
                         'glob': 'allow', 'grep': 'allow', 'list': 'allow', 'external_directory': 'deny'},
          'formatter': False, 'lsp': False}
env = dict(os.environ, OPENCODE_DISABLE_PROJECT_CONFIG='1', OPENCODE_PURE='1',
           OPENCODE_DISABLE_EXTERNAL_SKILLS='1', OPENCODE_DISABLE_CLAUDE_CODE_SKILLS='1',
           OPENCODE_DISABLE_MODELS_FETCH='1')
model = 'brain/coder-medium'
if mode != 'prod':
    server, reported_id, keyfile = sys.argv[3:6]
    env['STRATA_PILOT_KEY'] = pathlib.Path(keyfile).read_text().strip()
    model = f'strata-pilot/{reported_id}'
    config.update(enabled_providers=['strata-pilot'], small_model=model, provider={'strata-pilot': {
        'npm': '@ai-sdk/openai-compatible', 'name': 'Strata Pilot',
        'options': {'baseURL': server + '/v1', 'apiKey': '{env:STRATA_PILOT_KEY}'},
        'models': {reported_id: {'name': reported_id, 'tool_call': True, 'reasoning': True,
                                'limit': {'context': 32768 if label.startswith('large-') else 131072, 'output': 8192 if label.startswith('large-') else 16384}}}}})
else:
    config['enabled_providers'] = ['brain']
config['model'] = model
env['OPENCODE_CONFIG_CONTENT'] = json.dumps(config)
prompt = (f'Fix an interrupted-benchmark report bug in {script}. A saved runtime server_command can '
          'end with a cache-type flag without a value, or have another option immediately after it. '
          'The summary should never crash or report another option as the KV type. Select the first '
          'valid value for --cache-type-k, otherwise the first valid value for --kv-cache-dtype, '
          'otherwise None. Preserve normal rows and keep the JSON and Markdown schemas unchanged. '
          f'Only edit {script}. Apply the patch with your tools; do not run shell commands.')
stdout = pathlib.Path(f'/tmp/opencode/strata-app-{label}.jsonl')
start = time.monotonic()
with stdout.open('w') as stream, stdout.with_suffix('.stderr').open('w') as err:
    result = subprocess.run(['opencode', 'run', '--print-logs', '--dir', str(base), '--model', model, '--format', 'json', prompt],
                            cwd=base, env=env, stdout=stream, stderr=err, timeout=100)
wall = time.monotonic() - start
events = [json.loads(line) for line in stdout.read_text().splitlines() if line.startswith('{')]
tools = [e['part']['tool'] for e in events if e.get('type') == 'tool_use' and e['part']['state']['status'] == 'completed']
patch = subprocess.check_output(['git', '-C', str(base), 'diff', '--', script], text=True)
stdout.with_suffix('.diff').write_text(patch)
print(json.dumps({'model': model, 'elapsed_s': round(wall, 2), 'returncode': result.returncode,
                  'tools': tools, 'patch': bool(patch), 'fixture_dir': str(base)}))
