"""Stream-check bundled files; no downloads, graph loading or benchmark execution."""
import argparse
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--inputs-only', action='store_true')
args = parser.parse_args()
manifest = json.loads((root/'BUNDLE_MANIFEST.json').read_text())
checked = 0
for relative, expected in manifest['files'].items():
    if args.inputs_only and not relative.startswith(('data/', 'vendor/wheels/')):
        continue
    path = (root/relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise SystemExit(f'Invalid manifest path: {relative}')
    if not path.is_file():
        raise SystemExit(f'Missing file: {relative}')
    with path.open('rb') as stream:
        actual = hashlib.file_digest(stream, 'sha256').hexdigest()
    if actual != expected['sha256'] or path.stat().st_size != expected['bytes']:
        raise SystemExit(f'File verification failed: {relative}')
    checked += 1
print(f'PASS: {checked} bundled files match their SHA-256 hashes and sizes.')
