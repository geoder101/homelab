"""Render and select Brain's installed GPU deployment."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time
from urllib.request import build_opener, ProxyHandler


ROOT = Path(__file__).resolve().parents[1]
CONFIG = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
INSTALLED = CONFIG / 'containers/systemd'
CLIENT = CONFIG / 'opencode/opencode.jsonc'
STATE = Path.home() / '.local/share/ai-station'
SERVICES = {'nemochonk': 'strata-nemo', 'ornith': 'llama-coder'}
MANAGED = ('strata-nemo.container', 'llama-coder.container', 'litellm.container')
ALIASES = ('coder', 'coder-off', 'coder-low', 'coder-medium', 'coder-xhigh')


def selected_backend():
    gateway = INSTALLED / 'litellm.container'
    if not gateway.exists():
        gateway = ROOT / 'quadlets/litellm.container'
    text = gateway.read_text()
    for backend, name in (('nemochonk', 'litellm-strata.yaml'), ('ornith', 'litellm-config.yaml')):
        if f'/config/{name}:/app/config.yaml:' in text:
            return backend
    raise ValueError(f'Unrecognized gateway routing in {gateway}')


def render_units(backend):
    units = {p.name: p.read_bytes() for p in (ROOT / 'quadlets').iterdir() if p.is_file()}
    for service in SERVICES.values():
        name = f'{service}.container'
        unit = re.sub(rb'(?m)^\[Install\]\nWantedBy=default\.target\n?', b'', units[name]).rstrip()
        units[name] = unit + (b'\n\n[Install]\nWantedBy=default.target\n'
                              if service == SERVICES[backend] else b'\n')
    if backend == 'ornith':
        units['litellm.container'] = (units['litellm.container']
            .replace(b' strata-nemo.container', b' llama-coder.container')
            .replace(b'/config/litellm-strata.yaml:', b'/config/litellm-config.yaml:')
            .replace(b'Secret=ai-station-strata-key,type=env,target=STRATA_API_KEY\n', b''))
    return units


def run(*command, **kwargs):
    return subprocess.run(command, check=True, **kwargs)


def ctl(action, *services):
    run('systemctl', '--user', action, *services)


def active(service):
    return subprocess.run(('systemctl', '--user', 'is-active', '--quiet', service)).returncode == 0


def validate(units):
    with tempfile.TemporaryDirectory(prefix='ai-station-quadlets-') as directory:
        for name, data in units.items():
            (Path(directory) / name).write_bytes(data)
        run('/usr/lib/systemd/system-generators/podman-system-generator', '--user', '--dryrun',
            env=dict(os.environ, QUADLET_UNIT_DIRS=directory), stdout=subprocess.DEVNULL)


def write(path, data, mode=0o600):
    fd, name = tempfile.mkstemp(prefix=f'.{path.name}-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            os.fchmod(stream.fileno(), mode)
            stream.write(data)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def install_units(units):
    INSTALLED.mkdir(mode=0o700, parents=True, exist_ok=True)
    for name, data in units.items():
        path = INSTALLED / name
        if not path.exists() or path.read_bytes() != data:
            write(path, data)


def client_config(text, backend):
    # Brain's managed JSONC lays each model out as a multiline object. Preserve
    # all unrelated settings, formatting and comments; refuse unfamiliar layouts.
    def once(pattern, replacement, source):
        result, count = re.subn(pattern, replacement, source, flags=re.MULTILINE)
        if count != 1:
            raise ValueError('Brain OpenCode model layout is not recognized; no switch made')
        return result

    context, attachment, inputs = ((524288, 'false', '["text"]') if backend == 'nemochonk'
                                   else (262144, 'true', '["text", "image"]'))

    def change_model(match):
        body = once(r'^(\s*"attachment"\s*:\s*)(?:true|false)(\s*,)',
                    rf'\g<1>{attachment}\2', match['body'])
        body = once(r'^(\s*"modalities"\s*:\s*\{\s*"input"\s*:\s*)\[[^\]\n]*\]',
                    rf'\g<1>{inputs}', body)
        body = once(r'^(\s*"limit"\s*:\s*\{\s*"context"\s*:\s*)\d+',
                    rf'\g<1>{context}', body)
        return match['head'] + body + match['end']

    def change_provider(match):
        body = match['body']
        for alias in ALIASES:
            body = once(rf'(?P<head>^(?P<i>[ \t]*)"{alias}"\s*:\s*\{{[^\S\n]*\n)'
                        r'(?P<body>[\s\S]*?)(?P<end>^(?P=i)\})', change_model, body)
        return match['head'] + body + match['end']

    return once(r'(?P<head>^(?P<p>[ \t]*)"brain"\s*:\s*\{[^\S\n]*\n)'
                r'(?P<body>[\s\S]*?)(?P<end>^(?P=p)\})', change_provider, text)


def wait_for(check, description, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(2)
    raise RuntimeError(f'Timed out waiting for {description}')


def ready(service):
    command = (('podman', 'healthcheck', 'run', 'ai-station-strata-nemo')
               if service == 'strata-nemo' else ('podman', 'exec', 'ai-station-llama-coder',
                   'curl', '-fsS', '--max-time', '3', 'http://127.0.0.1:8000/health'))
    return subprocess.run(command, capture_output=True).returncode == 0


def gateway_ready():
    try:
        with build_opener(ProxyHandler({})).open('http://127.0.0.1:4000/health/liveliness', timeout=3):
            return True
    except OSError:
        return False


def profile_status():
    run(sys.executable, str(ROOT / 'scripts/switch-coder-profile'), '--status')


def start(backend):
    service = SERVICES[backend]
    ctl('start', service)
    wait_for(lambda: ready(service), service, 240)
    ctl('restart', 'litellm')
    wait_for(gateway_ready, 'LiteLLM', 90)


def switch(target):
    previous = selected_backend()
    if active('vllm-coder') or subprocess.run(('podman', 'inspect', '--format', '{{.State.Running}}',
            'ai-station-coder-candidate'), capture_output=True, text=True).stdout.strip() == 'true':
        raise RuntimeError('Stop the alternative/candidate GPU backend first')
    client_before = CLIENT.read_bytes()
    client_after = client_config(client_before.decode(), target).encode()
    mode = stat.S_IMODE(CLIENT.stat().st_mode)

    if previous == target and active(SERVICES[target]) and active('litellm'):
        profile_status()
        if client_after != client_before:
            write(CLIENT, client_after, mode)
            print('OpenCode updated; restart running OpenCode sessions.')
        print(f'{target} is already selected.')
        return

    print(f'Switching {previous} → {target}; local inference will pause while the model loads.', flush=True)
    units = render_units(target)
    reference = next(line[6:] for line in units[f'{SERVICES[target]}.container'].decode().splitlines()
                     if line.startswith('Image='))
    run('podman', 'image', 'exists', reference)
    if target == 'nemochonk':
        run('podman', 'secret', 'exists', 'ai-station-strata-key')
        if not (STATE / 'strata-nemochonk-trial/NemoChonk-Nano-95B-A7B-Ultra.strata').is_file():
            raise RuntimeError('NemoChonk Ultra model pack is missing')
    run(sys.executable, str(ROOT / 'scripts/preflight'))
    validate(units)
    before = {name: (INSTALLED / name).read_bytes() for name in MANAGED}
    try:
        ctl('stop', 'litellm', 'llama-fallback', *SERVICES.values())
        install_units({name: units[name] for name in MANAGED})
        ctl('daemon-reload')
        start(target)
        profile_status()
        result = run('bash', str(ROOT / 'scripts/smoke-test'), capture_output=True, text=True)
        message = json.loads(result.stdout)['choices'][0]['message']['content']
        if not message or not message.strip():
            raise RuntimeError('Gateway smoke test returned no answer')
        write(CLIENT, client_after, mode)
    except (Exception, KeyboardInterrupt) as error:
        print(f'Switch failed ({error}); restoring {previous}.', file=sys.stderr, flush=True)
        ctl('stop', 'litellm', *SERVICES.values())
        install_units(before)
        ctl('daemon-reload')
        start(previous)
        raise
    print(f'{target} is active; gateway smoke passed. Restart running OpenCode sessions.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=(*SERVICES, 'install', 'service'))
    action = parser.parse_args().action
    if action == 'service':
        print(SERVICES[selected_backend()])
        return
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / 'tune-concurrency.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('Another profile switch or concurrency experiment is active') from None
        if action == 'install':
            backend = selected_backend()
            units = render_units(backend)
            validate(units)
            install_units(units)
            print(f'Installed {backend} Quadlets in {INSTALLED}. Run systemctl --user daemon-reload.')
        else:
            switch(action)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, KeyboardInterrupt) as error:
        sys.exit(f'Coder backend: {error}')
