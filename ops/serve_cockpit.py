"""Serve the editable cockpit directory to the cloud reverse proxy."""
import argparse
from errno import EADDRNOTAVAIL
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
import time


class CockpitHandler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map,
                      ".js": "text/javascript", ".css": "text/css",
                      ".webp": "image/webp", ".woff2": "font/woff2"}

    def log_message(self, format, *args):
        if sys.stderr is not None:
            super().log_message(format, *args)

    def list_directory(self, path):
        self.send_error(HTTPStatus.NOT_FOUND)

    def send_head(self):
        root = Path(self.directory)
        requested = Path(self.translate_path(self.path)).resolve()
        if not requested.is_relative_to(root) or any(p.startswith(".") for p in requested.relative_to(root).parts):
            self.send_error(HTTPStatus.NOT_FOUND)
            return None
        return super().send_head()


class OriginServer(ThreadingHTTPServer):
    def verify_request(self, request, client_address):
        return client_address[0] in self.allowed_peers


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--bind", required=True)
    parser.add_argument("--peer", required=True)
    parser.add_argument("--port", type=int, required=True)
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    if not (root / "cockpit.js").is_file() or not (root / "index.html").is_file():
        parser.error("--root must point to the cockpit website")
    handler = partial(CockpitHandler, directory=str(root))
    while True:
        try:
            server = OriginServer((args.bind, args.port), handler)
            break
        except OSError as exc:
            # On boot the Tailscale service may still be configuring its address.
            if exc.errno != EADDRNOTAVAIL and getattr(exc, "winerror", None) != 10049:
                raise
            time.sleep(5)
    with server:
        server.allowed_peers = {args.bind, args.peer}
        server.serve_forever()


if __name__ == "__main__":
    main()
