"""A small local website with KNOWN defects, used to test the AI Engine end to end (no internet needed)."""
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PAGES = {
    "/": """<!doctype html><html><head><title>Demo Shop</title></head><body>
<nav><a href="/products">Products</a> <a href="/about">About</a> <a href="/contact">Contact us</a>
<a href="/missing-page">Old sale</a> <a href="/slow">Reports</a></nav>
<h1>Welcome</h1><h3>Skipped heading level</h3>
<img src="/logo.png"><img src="/banner.png" alt="Banner">
<button id="dead">Subscribe</button> <button>Buy now</button> <a href="/logout">Log out</a>
<input type="text" name="q" placeholder="Search">
<a href="/icon"><svg width="10" height="10"></svg></a>
</body></html>""",
    "/products": """<!doctype html><html lang="en"><head><title>Products</title></head><body><h1>Products</h1><a href="/">Home</a>
<ul><li>Pen</li><li>Book</li></ul><script>nonexistentFunction();</script></body></html>""",
    "/about": """<!doctype html><html lang="en"><head><title>About</title></head><body><h1>About us</h1><p>We sell things.</p></body></html>""",
    "/contact": """<!doctype html><html lang="en"><head><title>Contact</title></head><body><h1>Contact</h1><a href="/">Home</a>
<form action="/send" method="post"><label for="n">Name</label><input id="n" name="n" required>
<label for="e">Email</label><input id="e" type="email" name="e" required><textarea name="m"></textarea><input type="password" name="pw" aria-label="Password">
<button type="submit">Send</button></form></body></html>""",
    "/logout": """<!doctype html><html lang="en"><head><title>Bye</title></head><body><h1>Logged out</h1></body></html>""",
    "/icon": """<!doctype html><html lang="en"><head><title>Icon</title></head><body><h1>Icon page</h1><a href="/">Home</a></body></html>""",
}


class Handler(BaseHTTPRequestHandler):
    hits: list[str] = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        Handler.hits.append(self.path)
        if self.path == "/slow":
            import time
            time.sleep(0.2)
        path = self.path.split("?")[0]
        if path == "/slow":
            body, code = "<!doctype html><html lang='en'><head><title>Reports</title></head><body><h1>Reports</h1><a href='/'>Home</a></body></html>", 200
        elif path in PAGES:
            body, code = PAGES[path], 200
        elif path.endswith(".png"):
            self.send_response(404); self.end_headers(); return
        else:
            body, code = "<html><body>Not found</body></html>", 404  # error page without links back
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        Handler.hits.append("POST " + self.path)
        self.send_response(200); self.end_headers()


def start(port: int = 0):
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


if __name__ == "__main__":
    srv, url = start(8765)
    print("Sample site with deliberate defects:", url)
    threading.Event().wait()
