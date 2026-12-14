"""Render existing CTest logs for transparent browser evidence capture."""
from html import escape
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sections = []
for label, name in [
    ("Release build", "tests-final-release.log"),
    ("AddressSanitizer + UndefinedBehaviorSanitizer", "tests-final-debug.log"),
]:
    log = (root / "results/implementation" / name).read_text()
    assert "100% tests passed, 0 tests failed out of 10" in log, name
    summary = "\n".join(log.strip().splitlines()[-3:])
    sections.append(
        f'<section><h2>{escape(label)}</h2><pre class="summary">{escape(summary)}</pre>'
        f'<a href="../../results/implementation/{name}">Original log: {name}</a>'
        f'<details><summary>Show complete unmodified log text</summary><pre>{escape(log)}</pre></details></section>'
    )

page = '''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Compressed BFS: correctness test evidence</title><style>
body{margin:0;background:#edf2f5;color:#173247;font:15px Segoe UI,Arial,sans-serif}
main{max-width:1000px;margin:auto;padding:24px}header{background:#102e43;color:white;padding:24px;border-bottom:5px solid #31aaa0}
h1{font-size:27px;margin:0 0 10px}h2{font-size:20px;margin-top:0}p{line-height:1.5}
section{background:white;padding:22px;margin:20px 0;border:1px solid #dae3e9}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font:12px/1.5 Consolas,monospace}
.summary{background:#e7f6f2;padding:14px;color:#064c43}a{color:#096e76;overflow-wrap:anywhere}
details{margin-top:18px}summary{cursor:pointer}footer{font-size:13px;color:#435969;line-height:1.5}
</style><main><header><h1>Correctness test evidence</h1><div>Byte-aware compressed BFS · Actual CTest output</div></header>'''
page += "".join(sections)
page += '''<footer>These summaries are extracted from the saved CTest logs. Expand each section to inspect its complete log. Screenshots show this report as rendered in the browser; they are not screenshots of a live terminal run. Raw logs and reproducible test commands are included in the project.</footer></main></html>'''
destination = root / "evidence/screenshots/test-evidence.html"
destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_text(page)
print(destination)
