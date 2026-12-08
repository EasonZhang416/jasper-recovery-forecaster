"""Local static server that gzips text files the way GitHub Pages does, so Lighthouse sees realistic sizes.
Usage: python tests/site/serve_gzip.py [port]  (serves site/)"""
import gzip, http.server, os, sys

ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "site")
TEXT = (".html", ".js", ".css", ".json", ".geojson", ".svg", ".txt")


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=ROOT, **k)

    def send_head(self):
        path = self.translate_path(self.path)
        if os.path.isdir(path):
            path = os.path.join(path, "index.html")
        if path.endswith(TEXT) and "gzip" in self.headers.get("Accept-Encoding", "") and os.path.isfile(path):
            with open(path, "rb") as f:
                body = gzip.compress(f.read(), 6)
            self.send_response(200)
            self.send_header("Content-Type", self.guess_type(path))
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            import io
            return io.BytesIO(body)
        return super().send_head()


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8001
    http.server.ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
