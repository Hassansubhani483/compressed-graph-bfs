"""Recreate the bundled Python environment without any network access."""
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
from urllib.parse import urlparse
import venv

root = Path(__file__).resolve().parents[1]
if sys.version_info[:2] != (3, 12) or platform.system() != 'Linux' or platform.machine() != 'x86_64':
    raise SystemExit('Use Ubuntu 24.04 x86_64 (native Linux or WSL2), with Python 3.12.')
manifest = json.loads((root/'results/environment/python-wheels.json').read_text())
for entry in manifest:
    path = root/'vendor/wheels'/Path(urlparse(entry['url']).path).name
    if not path.is_file() or path.stat().st_size != entry['bytes']:
        raise SystemExit(f'Missing or incomplete bundled wheel: {path.name}')
    with path.open('rb') as stream:
        actual = hashlib.file_digest(stream, 'sha256').hexdigest()
    if actual != entry['sha256']:
        raise SystemExit(f'Bundled wheel hash mismatch: {path.name}')
print(f'All {len(manifest)} bundled Python wheels verified; no downloads.', flush=True)
venv.EnvBuilder(with_pip=True, symlinks=True).create(root/'.venv')
python = str(root/'.venv/bin/python')
subprocess.run([python, '-m', 'pip', '--isolated', 'install', '--no-index',
                '--no-cache-dir', '--disable-pip-version-check', '--only-binary=:all:',
                '--find-links', str(root/'vendor/wheels'), '--require-hashes',
                '-r', str(root/'requirements.lock.txt')], check=True)
subprocess.run([python, '-m', 'pip', 'check'], check=True)
