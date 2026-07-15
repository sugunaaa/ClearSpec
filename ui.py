#!/usr/bin/env python3
"""ClearSpec web UI — a zero-dependency local server.

Serves a single-page interface (ui/index.html) and a small JSON API backed by
the same analyze() pipeline the CLI uses. Uses only the Python standard library,
so it runs with no installs:

    python3 ui.py
    # then open http://127.0.0.1:8000

Endpoints:
    GET  /            -> the UI page
    GET  /doctypes    -> [{id, name}] for the document-type dropdown
    GET  /health      -> {"status": "ok"}
    POST /analyze     -> {text, doctype, glossary, provider} -> report JSON
"""

from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from clearspec.config_loader import load_doctypes
from clearspec.dotenv import load_env
from clearspec.llm import LLMError
from clearspec.pipeline import analyze

_HERE = os.path.dirname(os.path.abspath(__file__))
_INDEX = os.path.join(_HERE, "ui", "index.html")


class Handler(BaseHTTPRequestHandler):
    server_version = "ClearSpecUI/1.0"

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj), "application/json; charset=utf-8")

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            try:
                with open(_INDEX, "rb") as fh:
                    self._send(200, fh.read(), "text/html; charset=utf-8")
            except OSError:
                self._json(500, {"error": "UI page not found at {}".format(_INDEX)})
        elif self.path == "/doctypes":
            dts = load_doctypes()
            self._json(200, [{"id": k, "name": v.get("name", k)} for k, v in dts.items()])
        elif self.path == "/health":
            self._json(200, {"status": "ok"})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/analyze":
            self._json(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
        except (TypeError, ValueError):
            length = 0
        raw = self.rfile.read(length) if length else b"{}"
        try:
            req = json.loads(raw.decode("utf-8"))
        except ValueError:
            self._json(400, {"error": "Request body was not valid JSON."})
            return

        text = (req.get("text") or "").strip()
        if not text:
            self._json(400, {"error": "Please paste a document to review."})
            return

        try:
            report = analyze(
                text,
                doctype=req.get("doctype") or "feature_prd",
                glossary=(req.get("glossary") or None),
                provider=(req.get("provider") or None),
            )
        except LLMError as exc:
            self._json(502, {"error": "Model error: {}".format(exc)})
            return
        except ValueError as exc:
            self._json(400, {"error": str(exc)})
            return
        self._json(200, report.to_dict())

    def log_message(self, *args):  # keep the console quiet
        pass


def main():
    load_env()
    port = int(os.environ.get("CLEARSPEC_UI_PORT", "8000"))
    host = os.environ.get("CLEARSPEC_UI_HOST", "127.0.0.1")
    server = ThreadingHTTPServer((host, port), Handler)
    url = "http://{}:{}".format(host, port)
    print("ClearSpec UI running at {}".format(url))
    print("Provider default: {} (change it in the page or in .env)".format(
        os.environ.get("CLEARSPEC_PROVIDER", "mock")))
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
