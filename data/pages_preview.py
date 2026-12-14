"""Serve docs/ the way GitHub Pages does, to try the clean paths (…/tech, …/live/show/…) locally.

    python3 data/pages_preview.py [port] [repo-name]   ->  http://pages.localhost:5175/namma-events/

Like Pages: the site lives under /<repo-name>/, a folder without its trailing slash gets a 301,
and anything missing gets docs/404.html with status 404. The pages switch to clean paths on any
*.github.io or *.localhost host, so open it as pages.localhost (plain localhost keeps the #/ routes).
"""
import http.server, os, sys

DOCS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs")
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 5175
PREFIX = "/" + (sys.argv[2] if len(sys.argv) > 2 else "namma-events") + "/"


class Pages(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=DOCS, **k)

    def send_head(self):
        path = self.path.split("?", 1)[0].split("#", 1)[0]
        if path == PREFIX[:-1]:
            path = PREFIX
        if not path.startswith(PREFIX):
            return self.not_found()
        rel = path[len(PREFIX):]
        full = os.path.join(DOCS, *[p for p in rel.split("/") if p not in ("", ".", "..")])
        if os.path.isdir(full):
            if not path.endswith("/"):
                self.send_response(301)
                self.send_header("Location", path + "/" + (("?" + self.path.split("?", 1)[1]) if "?" in self.path else ""))
                self.end_headers()
                return None
            full = os.path.join(full, "index.html")
        if not os.path.isfile(full):
            return self.not_found()
        self.path = "/" + os.path.relpath(full, DOCS)
        return super().send_head()

    def not_found(self):
        body = open(os.path.join(DOCS, "404.html"), "rb").read()
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        return None


if __name__ == "__main__":
    print(f"serving {DOCS} at http://pages.localhost:{PORT}{PREFIX}")
    http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Pages).serve_forever()
