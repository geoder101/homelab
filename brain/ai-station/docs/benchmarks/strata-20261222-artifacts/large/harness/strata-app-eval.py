import json
import pathlib
import runpy
import shutil
import sys
import tempfile

source = pathlib.Path(sys.argv[1])
cases = [
    (['--cache-type-k'], None),
    (['--cache-type-k', '--flash-attn', 'on'], None),
    (['--cache-type-k', '--cache-type-k', 'q4_0'], 'q4_0'),
    (['--cache-type-k', '--kv-cache-dtype', 'fp8'], 'fp8'),
    (['--kv-cache-dtype', 'fp8', '--cache-type-k', 'q8_0'], 'q8_0'),
    (['--kv-cache-dtype', 'fp8'], 'fp8'),
    (['--other', 'value'], None),
]
with tempfile.TemporaryDirectory() as tmp:
    root = pathlib.Path(tmp)
    (root / 'scripts').mkdir()
    command = root / 'scripts/summarize-moe-benchmarks'
    shutil.copyfile(source, command)
    results = {f'case_{i}': {'runtime': {'server_command': args}}
               for i, (args, _) in enumerate(cases)}
    status = root / 'docs/benchmarks/moe-20261107/status.json'
    status.parent.mkdir(parents=True)
    status.write_text(json.dumps({'results': results}))
    runpy.run_path(str(command))['summarize']()
    dest = root / 'docs/benchmarks/moe-20261107-queue'
    rows = json.loads((dest / 'SUMMARY.json').read_text())['configurations']
    markdown = (dest / 'SUMMARY.md').read_text()
    assert set(r['model'] for r in rows) == set(results)
    assert ' | KV | Warm tok/s | ' in markdown
    passed = 0
    for row in rows:
        expected = cases[int(row['model'].split('_')[1])][1]
        ok = row['kv'] == expected
        passed += ok
        print(row['model'], row['kv'], expected, 'PASS' if ok else 'FAIL')
    print(f'{passed}/{len(cases)}')
    sys.exit(passed != len(cases))
