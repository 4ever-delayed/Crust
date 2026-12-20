"""Run Studio locally: python3 -m studio (127.0.0.1:8040)."""
import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path

from compiler.errors import CompileError
from studio.service import dispatch, examples

BASE = Path(__file__).resolve().parent
MAX_BODY = 24576
STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
          "/studio.css": ("studio.css", "text/css; charset=utf-8"),
          "/studio.js": ("studio.js", "text/javascript; charset=utf-8"),
          "/favicon.svg": ("favicon.svg", "image/svg+xml")}
POSTS = {"/api/payment", "/api/check", "/api/run", "/api/prover", "/api/shield", "/api/edgenet"}


class LocalHandler(BaseHTTPRequestHandler):
    timeout = 10

    def origin(self):
        return f"http://127.0.0.1:{self.server.server_port}"

    def allowed(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def reply(self, status, payload, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'self'; style-src 'self'; "
                         "connect-src 'self'; img-src 'self'; base-uri 'none'; "
                         "frame-ancestors 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(payload)

    def json(self, status, payload):
        self.reply(status, json.dumps(payload, ensure_ascii=True).encode(), "application/json")

    def do_GET(self):
        if not self.allowed():
            return self.json(403, {"error": "Localhost host required."})
        if self.path == "/api/examples":
            return self.json(200, examples())
        if self.path not in STATIC:
            return self.json(404, {"error": "Unknown route."})
        file, media = STATIC[self.path]
        self.reply(200, (BASE / file).read_bytes(), media)

    def do_POST(self):
        # Browser requests must originate on this exact loopback origin.
        if not self.allowed() or self.headers.get("Origin") != self.origin():
            return self.json(403, {"error": "Same-origin localhost request required."})
        if self.path not in POSTS:
            return self.json(404, {"error": "Unknown route."})
        if self.headers.get("Content-Type") != "application/json" or self.headers.get("Transfer-Encoding"):
            return self.json(415, {"error": "Expected bounded JSON."})
        length_str = self.headers.get("Content-Length", "")
        if not length_str.isascii() or not length_str.isdecimal() or len(length_str) > 6:
            return self.json(400, {"error": "Invalid request length."})
        length = int(length_str)
        if not 1 <= length <= MAX_BODY:
            return self.json(413, {"error": "Request too large or empty."})
        try:
            body = json.loads(self.rfile.read(length))
            result = dispatch(self.path, body)
        except CompileError as exc:
            return self.json(422, {"error": exc.format("playground.crust")})
        except (ValueError, NotImplementedError, RecursionError) as exc:
            return self.json(422, {"error": str(exc)})
        except ImportError:
            return self.json(503, {"error": "Optional Shield dependency unavailable. See DEVELOPER-PREVIEW.md."})
        except OSError:
            return self.json(503, {"error": "EdgeNet read-only probe unavailable."})
        except Exception:
            return self.json(500, {"error": "Local operation failed; no verdict produced."})
        self.json(200, result)

    def log_message(self, format, *args):
        # Do not log source text or request bodies.
        return


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8040)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("port must be between 1024 and 65535")
    with HTTPServer(("127.0.0.1", args.port), LocalHandler) as server:
        print(f"Crust Studio: http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
