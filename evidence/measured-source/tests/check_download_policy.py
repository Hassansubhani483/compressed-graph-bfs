"""Exercise the approval boundary and integrity checks without real downloads."""
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
from urllib.request import Request

script = Path(__file__).resolve().parents[1]/'scripts/fetch_datasets.py'
spec = importlib.util.spec_from_file_location('fetch', script)
fetch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fetch)

class Response(io.BytesIO):
    def __init__(self, body, size):
        super().__init__(body)
        self.headers = {'Content-Length': str(size)}

def scenario(head_size, body, expected_error=None, check_cached_corruption=False):
    calls = []
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        (root/'scripts').mkdir()
        registry = [{'name':'fixture','download':True,'url':'https://example.invalid/fixture.txt.gz'}]
        (root/'scripts/datasets.json').write_text(json.dumps(registry))
        def fake_open(request, **kwargs):
            method = request.get_method() if isinstance(request, Request) else 'GET'
            calls.append(method)
            return Response(b'' if method == 'HEAD' else body, head_size)
        with patch.object(fetch,'ROOT',root), patch.object(fetch,'urlopen',fake_open), \
             patch.object(fetch.shutil,'disk_usage',return_value=SimpleNamespace(free=3*1024**3)), \
             patch('sys.argv',['fetch_datasets.py']):
            if expected_error:
                try: fetch.main()
                except RuntimeError as error: assert expected_error in str(error), str(error)
                else: raise AssertionError('expected guarded refusal')
                assert not (root/'data/raw/fixture.txt.gz').exists()
            else:
                fetch.main()
                data = (root/'data/raw/fixture.txt').read_bytes()
                record = json.loads((root/'results/datasets/downloads.json').read_text())[0]
                assert record['text_sha256'] == hashlib.sha256(data).hexdigest()
                assert record['gzip_crc'] == 'passed'
                if check_cached_corruption:
                    (root/'data/raw/fixture.txt').write_bytes(b'changed')
                    try: fetch.main()
                    except RuntimeError as error: assert 'hash mismatch' in str(error)
                    else: raise AssertionError('corrupt cache accepted')
        return calls

payload = gzip.compress(b'# fixture\n0 1\n',mtime=0)
assert scenario(500_000_001,b'',expected_error='exceeds 500 MB') == ['HEAD']
assert scenario(len(payload)-1,payload,expected_error='response exceeds approved size') == ['HEAD','GET']
assert scenario(len(payload)+1,payload,expected_error='incomplete response') == ['HEAD','GET']
assert scenario(len(payload),payload,check_cached_corruption=True) == ['HEAD','GET']
print('Download policy: PASS (over-limit HEAD-only refusal, oversize/truncated response, valid gzip, corrupt cache)')
