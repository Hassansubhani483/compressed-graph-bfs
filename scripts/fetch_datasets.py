#!/usr/bin/env python3
"""Stream the four selected SNAP archives; never silently exceed 500 MB."""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import shutil
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 500_000_000  # Decimal MB, per the user's download threshold.

def digest(path):
    sha = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            sha.update(block)
    return sha.hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline', action='store_true', help='verify cached data without any network requests')
    args = parser.parse_args()
    registry = json.loads((ROOT/'scripts/datasets.json').read_text())
    dest = ROOT/'data/raw'
    logs = ROOT/'results/datasets'
    dest.mkdir(parents=True, exist_ok=True)
    logs.mkdir(parents=True, exist_ok=True)
    inventory_path = logs/'downloads.json'
    previous = {r['name']: r for r in json.loads(inventory_path.read_text())} if inventory_path.exists() else {}
    inventory = []
    for dataset in registry:
        if not dataset['download']:
            continue
        name = dataset['name']
        archive = dest/dataset['url'].rsplit('/',1)[1]
        raw = archive.with_suffix('')
        old = previous.get(name)
        if old and archive.exists() and raw.exists():
            if digest(archive) != old['archive_sha256'] or digest(raw) != old['text_sha256']:
                raise RuntimeError(f'{name}: cached file hash mismatch; inspect before replacing')
            inventory.append(old)
            print(f'{name}: verified cached archive/text SHA-256', flush=True)
            continue
        if args.offline:
            raise RuntimeError(f'{name}: verified local cache is incomplete')
        if archive.exists() or raw.exists():
            raise RuntimeError(f'{name}: unrecorded file exists; inspect before replacement')
        with urlopen(Request(dataset['url'], method='HEAD'), timeout=30) as response:
            size = int(response.headers['Content-Length'])
        if size > LIMIT:
            raise RuntimeError(f'{name}: {size} bytes exceeds 500 MB. Ask the user before downloading.')
        if 'compressed_bytes_head' in dataset and size != dataset['compressed_bytes_head']:
            raise RuntimeError(f'{name}: server file size changed; review the plan first')
        # Guest virtual-disk free space is not a substitute for host disk space.
        host_disk = Path('/mnt/c') if Path('/mnt/c').is_mount() else ROOT
        if min(shutil.disk_usage(ROOT).free, shutil.disk_usage(host_disk).free) < 2 * 1024**3:
            raise RuntimeError('less than 2 GiB physical/guest disk headroom')
        temporary = archive.with_name(archive.name + '.part')
        if temporary.exists():
            raise RuntimeError(f'inspect incomplete download first: {temporary}')
        received = 0
        sha = hashlib.sha256()
        with urlopen(dataset['url'], timeout=60) as response, temporary.open('xb') as handle:
            for block in iter(lambda: response.read(1024 * 1024), b''):
                received += len(block)
                if received > min(size, LIMIT):
                    raise RuntimeError(f'{name}: response exceeds approved size')
                handle.write(block)
                sha.update(block)
        if received != size:
            raise RuntimeError(f'{name}: incomplete response {received}/{size}')
        raw_tmp = raw.with_name(raw.name + '.part')
        expanded = 0
        raw_sha = hashlib.sha256()
        # Reading through EOF verifies gzip CRC/trailer as well as decompression.
        with gzip.open(temporary, 'rb') as source, raw_tmp.open('xb') as target:
            for block in iter(lambda: source.read(1024 * 1024), b''):
                expanded += len(block)
                if expanded > 300_000_000:
                    raise RuntimeError(f'{name}: expanded text exceeds the reviewed 300 MB bound')
                target.write(block)
                raw_sha.update(block)
        temporary.rename(archive)
        raw_tmp.rename(raw)
        item = dict(name=name, url=dataset['url'], downloaded_at_utc=datetime.now(timezone.utc).isoformat(),
                    archive_path=str(archive.relative_to(ROOT)), text_path=str(raw.relative_to(ROOT)),
                    archive_bytes=received, text_bytes=expanded, archive_sha256=sha.hexdigest(),
                    text_sha256=raw_sha.hexdigest(), gzip_crc='passed')
        inventory.append(item)
        # Save each completed download so an interrupted later download is recoverable.
        inventory_path.write_text(json.dumps(inventory, indent=2)+'\n')
        print(f'{name}: archive={received:,} bytes; text={expanded:,} bytes; gzip CRC passed', flush=True)
    inventory_path.write_text(json.dumps(inventory, indent=2)+'\n')

if __name__ == '__main__':
    main()
