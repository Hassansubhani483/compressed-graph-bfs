#!/usr/bin/env python3
"""Recreate the measured Python 3.12/Linux environment using hashed wheels."""
import json
from pathlib import Path
import platform
import subprocess
import sys
from urllib.request import Request, urlopen
import venv

root = Path(__file__).resolve().parents[1]
if sys.version_info[:2] != (3, 12) or platform.system() != 'Linux' or platform.machine() != 'x86_64':
    raise SystemExit('This lock is verified for Python 3.12 on Linux x86_64. Resolve a new lock for another platform.')
manifest = json.loads((root / 'results/environment/python-wheels.json').read_text())
total = 0
for wheel in manifest:
    with urlopen(Request(wheel['url'], method='HEAD'), timeout=30) as response:
        size = int(response.headers['Content-Length'])
    if size != wheel['bytes']:
        raise SystemExit(f'Wheel size changed: {wheel["name"]}; inspect before installing.')
    total += size
if total > 500_000_000:
    raise SystemExit(f'Download is {total} bytes, over 500 MB. Ask the user before proceeding.')
print(f'Checked total wheel download: {total / 1e6:.2f} MB (limit: 500 MB).', flush=True)
venv.EnvBuilder(with_pip=True, symlinks=True).create(root / '.venv')
subprocess.run([str(root / '.venv/bin/python'), '-m', 'pip', 'install',
                '--no-cache-dir', '--only-binary=:all:', '--require-hashes',
                '-r', str(root / 'requirements.lock.txt')], check=True)
subprocess.run([str(root / '.venv/bin/python'), '-m', 'pip', 'check'], check=True)
