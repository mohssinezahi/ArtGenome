"""Start the local visual-research API and production frontend without console windows."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent


def ready(url, expected):
    try:
        with urlopen(url, timeout=2) as response:
            return expected in response.read().decode('utf-8')
    except OSError:
        return False


def main():
    if not (ROOT/'data/embeddings/clip.npz').exists():
        raise SystemExit('Build the image index first: python -m artgenome.similarity build')
    if not (ROOT/'frontend/.next/BUILD_ID').exists():
        raise SystemExit('Build the frontend first: npm.cmd run build --prefix frontend')
    folder = ROOT/'reports/visual-search'
    folder.mkdir(parents=True, exist_ok=True)
    services = [
        ('visual-api', [sys.executable, '-m', 'uvicorn', 'artgenome.similarity_api:app',
                        '--host', '127.0.0.1', '--port', '8011'], ROOT,
         'http://127.0.0.1:8011/status', '"ready":true'),
        ('investigation-web', [shutil.which('node') or 'node',
                              str(ROOT/'frontend/node_modules/next/dist/bin/next'),
                              'start', '--hostname', '127.0.0.1', '--port', '3010'],
         ROOT/'frontend', 'http://127.0.0.1:3010', 'VISUAL INVESTIGATION LAB')]
    started = {}
    for name, command, cwd, url, expected in services:
        if not ready(url, expected):
            with (folder/(name+'.log')).open('a', encoding='utf-8') as log:
                process = subprocess.Popen(command, cwd=cwd, stdout=log, stderr=log,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0,
                    env={**os.environ, 'ARTGENOME_ROOT': str(ROOT), 'HF_HUB_OFFLINE': '1'})
            started[name] = process.pid
            for _ in range(60):
                if ready(url, expected):
                    break
                if process.poll() is not None:
                    raise RuntimeError(f'{name}: startup failed; inspect {folder/name}.log')
                time.sleep(.5)
            else:
                process.terminate()
                raise RuntimeError(f'{name}: readiness failed; inspect logs and index status')
        print(name+': ready', flush=True)
    if started:
        (folder/'services.json').write_text(json.dumps(started, indent=2), encoding='utf-8')
    print('ArtGenome: http://127.0.0.1:3010', flush=True)


if __name__ == '__main__':
    main()
