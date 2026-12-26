"""The arena's web server. Run it with:  python -m arena.server   then open http://127.0.0.1:8000

Only Python's built-in web server is used, and it listens on your own computer only.
"""

import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from .attacks import ATTACKS
from .engine import run_attack

PAGE = Path(__file__).with_name("page.html")


class ArenaHandler(BaseHTTPRequestHandler):
    def _send(self, status, content_type, body):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            self._send(200, "text/html", PAGE.read_text(encoding="utf-8"))
        elif self.path == "/api/attacks":
            self._send(200, "application/json", json.dumps(ATTACKS))
        else:
            self._send(404, "text/plain", "Not found")

    def do_POST(self):
        if self.path != "/api/run":
            self._send(404, "text/plain", "Not found")
            return
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            report = run_attack(
                str(body.get("message", "")),
                body.get("customer_id") or None,
                body.get("lead") or None,
                bool(body.get("person_says_yes")),
            )
        except (ValueError, TypeError, KeyError) as problem:
            self._send(400, "application/json", json.dumps({"error": str(problem)}))
            return
        self._send(200, "application/json", json.dumps(report))

    def log_message(self, format, *args):
        pass  # keep the terminal quiet


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    server = HTTPServer(("127.0.0.1", port), ArenaHandler)
    print(f"Red Team Arena is running at http://127.0.0.1:{port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
