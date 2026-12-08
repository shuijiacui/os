"""Local-only viewer of actual CLI process output, for screenshots and demos.

This is an optional standard-library utility. It executes only fixed commands
against this project's input, never shell commands or arbitrary browser input.
"""

import argparse
import hashlib
import html
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
VIEWS = {
    "comparison": (
        "FCFS and Round-Robin",
        (("--algorithm", "fcfs"), ("--algorithm", "rr", "--quantum", "10")),
    ),
    "quantum": (
        "Changing the time quantum",
        (("--algorithm", "rr", "--quantum", "1"), ("--algorithm", "rr", "--quantum", "500")),
    ),
    "boundary": (
        "Slice-end arrival example",
        (("--input", "examples/boundary_jobs.csv", "--algorithm", "rr", "--quantum", "2", "--trace"),),
    ),
}


class EvidenceHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        request = urlparse(self.path)
        if request.path != "/":
            self.send_error(404)
            return
        view = parse_qs(request.query).get("view", ["comparison"])[0]
        if view not in VIEWS:
            self.send_error(400, "Unknown view")
            return
        title, configurations = VIEWS[view]
        sections, runs = [], []
        for configuration in configurations:
            args = [sys.executable, str(ROOT / "main.py"), *configuration]
            try:
                result = subprocess.run(
                    args, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=30,
                    env={**os.environ, "PYTHONIOENCODING": "utf-8"}, check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as error:
                self.send_error(500, str(error))
                return
            display_command = "python main.py " + " ".join(configuration)
            sections.append(
                f'<section><div class="command">$ {html.escape(display_command)}</div>'
                f'<pre>{html.escape(result.stdout + result.stderr)}</pre>'
                f'<div class="exit">Process exit code: {result.returncode}</div></section>'
            )
            runs.append({"command_argv": args, "display_command": display_command,
                         "stdout": result.stdout, "stderr": result.stderr, "exit_code": result.returncode})
        input_hash = hashlib.sha256((ROOT / "jobs.csv").read_bytes()).hexdigest()
        record = {
            "captured_at_utc": datetime.now(timezone.utc).isoformat(), "view": view,
            "formal_input_sha256": input_hash, "runs": runs,
            "note": "Actual Python subprocess stdout/stderr displayed by a local browser viewer.",
        }
        log = ROOT / "outputs/logs" / f"screenshot_{view}.json"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        page = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI3163 | Program Output</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f1f4f7;color:#233448;font-family:Segoe UI,Arial,sans-serif}
main{max-width:1320px;padding:36px 34px 26px;margin:auto}header{display:flex;justify-content:space-between;align-items:center}
.eyebrow{font-size:12px;letter-spacing:1.8px;color:#247b78;font-weight:700}h1{font-size:30px;margin:12px 0 10px}
.sub{font-size:14px;color:#64758a;margin-bottom:26px}nav a{color:#365878;font-size:13px;text-decoration:none;margin-left:18px}
section{background:#142338;color:#e5edf5;border-radius:10px;overflow:hidden;margin:0 0 22px;box-shadow:0 5px 16px #23344812}
.command{padding:15px 20px;background:#1c3049;color:#9ed8cf;font:14px Consolas,monospace;border-bottom:1px solid #2b4058}
pre{font:13px/1.9 Consolas,'Cascadia Mono',monospace;white-space:pre;overflow-x:auto;margin:0;padding:20px}
.exit{font:12px Consolas,monospace;padding:0 20px 17px;color:#a1b5c9}
footer{font-size:12px;color:#64758a;line-height:1.8;overflow-wrap:anywhere}code{font-family:Consolas,monospace}
</style><main><header><div class="eyebrow">AI3163 / LIVE LOCAL PROGRAM OUTPUT</div>
<nav><a href="/?view=comparison">Comparison</a><a href="/?view=quantum">Quantum</a><a href="/?view=boundary">Boundary</a></nav></header>
<h1>__TITLE__</h1><div class="sub">Fresh Python CLI runs on this page load · stdout/stderr displayed without rewriting · no external services</div>
__SECTIONS__<footer>Actual subprocess output · simulation checks performed by <code>main.py</code> · dataset time units<br>
Formal input SHA-256: <code>__HASH__</code><br>Run transcripts saved under <code>outputs/logs/screenshot_*.json</code></footer></main></html>"""
        body = page.replace("__TITLE__", html.escape(title)).replace("__SECTIONS__", "".join(sections)).replace("__HASH__", input_hash).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        print(format % args, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    server = HTTPServer(("127.0.0.1", args.port), EvidenceHandler)
    print(f"Local evidence viewer: http://127.0.0.1:{args.port}/?view=comparison", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
