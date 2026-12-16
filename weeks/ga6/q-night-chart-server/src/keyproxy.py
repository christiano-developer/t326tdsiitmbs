#!/usr/bin/env python3
"""GA6 key proxy: the only process that holds your exam EMAIL and QUIZ_SIGN.

The watcher and the AI agent talk to the exam site through this proxy on 127.0.0.1 and use placeholders
(__GA6_EMAIL__, __GA6_SIGN__) wherever the site expects your email or sign-in token:

  request:  placeholders in the path, query or body are replaced with the real values, then sent upstream
  response: the real values (and your roll number) are replaced with placeholders, and links to the exam site
            are rewritten to point back at this proxy, so pages and their scripts keep working

So the token never reaches the watcher, the AI, its browser, its logs or anything it publishes.

Run by systemd as its own user (`ga6key`) with the secrets in /etc/tds-ga6/keyproxy.env (root-only):
  GA6_EMAIL=...  GA6_QUIZ_SIGN=...  [GA6_PROXY_PORT=8765]  [GA6_UPSTREAM=https://exam.sanand.workers.dev]
Health check: http://127.0.0.1:8765/__keyproxy_health__
"""
import gzip, os, sys, urllib.error, urllib.parse, urllib.request, zlib
from http import server as httpserver

PH_EMAIL, PH_SIGN, PH_USER = "__GA6_EMAIL__", "__GA6_SIGN__", "__GA6_USER__"
UPSTREAM_DEFAULT = "https://exam.sanand.workers.dev"
TEXT_TYPES = ("text/", "javascript", "json", "xml", "svg", "x-www-form-urlencoded")
HOP = {"host", "connection", "keep-alive", "proxy-connection", "te", "trailer", "transfer-encoding", "upgrade",
       "content-length", "accept-encoding"}
DROP_RESP = {"connection", "keep-alive", "transfer-encoding", "content-length", "content-encoding",
             "strict-transport-security", "alt-svc"}


def forms(value):
    """The ways a value can appear in a page or URL: raw, %-encoded, +-encoded, JSON-escaped."""
    out = {value, urllib.parse.quote(value, safe=""), urllib.parse.quote_plus(value), value.replace("/", "\\/")}
    return sorted((f for f in out if f), key=len, reverse=True)


def make_handler(upstream, email, sign):
    upstream = upstream.rstrip("/")
    up = urllib.parse.urlsplit(upstream)
    user = email.split("@")[0]
    # longest first, so the email is replaced before its own local part (the roll number)
    secret_pairs = [(f, PH_EMAIL) for f in forms(email)] + [(f, PH_SIGN) for f in forms(sign)]
    if len(user) >= 6:                                # the roll number; skip if too short to be unique
        secret_pairs += [(f, PH_USER) for f in forms(user)] + [(f, PH_USER) for f in forms(user.upper())]
    secret_pairs.sort(key=lambda p: len(p[0]), reverse=True)

    def to_upstream(text, quoted):
        q = (lambda v: urllib.parse.quote(v, safe="@")) if quoted else (lambda v: v)
        return text.replace(PH_EMAIL, q(email)).replace(PH_SIGN, q(sign)).replace(PH_USER, q(user))

    def scrub(text, local_origin):
        for real, ph in secret_pairs:
            text = text.replace(real, ph)
        host = up.netloc
        for a, b in ((f"{up.scheme}://{host}", local_origin), (f"{up.scheme}:\\/\\/{host}", local_origin.replace("/", "\\/")),
                     (f"//{host}", "//" + local_origin.split("://", 1)[1])):
            text = text.replace(a, b)
        return text

    class Handler(httpserver.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "ga6-keyproxy"

        def log_message(self, fmt, *args):            # never log paths: they could carry values
            sys.stderr.write(f"{self.command} {self.path.split('?')[0][:80]} -> {getattr(self, '_code', '?')}\n")

        def _send(self, code, headers, body):
            self._code = code
            self.send_response(code)
            for k, v in headers:
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _proxy(self):
            if self.path == "/__keyproxy_health__":
                return self._send(200, [("Content-Type", "text/plain")], b"ok\n")
            if not self.path.startswith("/") or self.path.startswith("//"):
                return self._send(400, [("Content-Type", "text/plain")], b"bad path\n")
            local_origin = f"http://{self.headers.get('Host') or '127.0.0.1'}"
            url = upstream + to_upstream(self.path, quoted=True)
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n) if n else None
            if body:
                ctype = (self.headers.get("Content-Type") or "").lower()
                body = to_upstream(body.decode("utf-8", "replace"), quoted="urlencoded" in ctype).encode()
            headers = {}
            for k, v in self.headers.items():
                if k.lower() in HOP:
                    continue
                if k.lower() in ("origin", "referer"):
                    v = v.replace(local_origin, upstream)
                headers[k] = to_upstream(v, quoted=k.lower() in ("referer",))
            headers["Accept-Encoding"] = "identity"
            req = urllib.request.Request(url, data=body, headers=headers, method=self.command)
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    code, rh, raw = r.status, r.getheaders(), r.read()
            except urllib.error.HTTPError as e:
                code, rh, raw = e.code, e.headers.items(), e.read()
            except Exception as e:
                return self._send(502, [("Content-Type", "text/plain")], f"upstream error: {type(e).__name__}\n".encode())
            enc = next((v.lower() for k, v in rh if k.lower() == "content-encoding"), "")
            if enc == "gzip":
                raw = gzip.decompress(raw)
            elif enc == "deflate":
                raw = zlib.decompress(raw)
            ctype = next((v.lower() for k, v in rh if k.lower() == "content-type"), "")
            if any(t in ctype for t in TEXT_TYPES) or not ctype:
                try:
                    raw = scrub(raw.decode("utf-8"), local_origin).encode("utf-8")
                except UnicodeDecodeError:
                    pass
            out = [(k, scrub(v, local_origin)) for k, v in rh if k.lower() not in DROP_RESP]
            self._send(code, out, raw)

        do_GET = do_POST = do_HEAD = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = _proxy

    return Handler


def make_server(upstream, email, sign, port=0):
    """A ready-to-serve proxy on 127.0.0.1 (port 0 = any free port). Used by the service and by --test."""
    if not email or not sign:
        raise SystemExit("GA6_EMAIL and GA6_QUIZ_SIGN must be set")
    return httpserver.ThreadingHTTPServer(("127.0.0.1", port), make_handler(upstream, email, sign))


def main():
    srv = make_server(os.environ.get("GA6_UPSTREAM", UPSTREAM_DEFAULT), os.environ.get("GA6_EMAIL", ""),
                      os.environ.get("GA6_QUIZ_SIGN", ""), int(os.environ.get("GA6_PROXY_PORT", "8765")))
    for k in ("GA6_EMAIL", "GA6_QUIZ_SIGN"):
        os.environ.pop(k, None)                       # child processes (none expected) never inherit them
    sys.stderr.write(f"ga6-keyproxy on 127.0.0.1:{srv.server_port}\n")
    srv.serve_forever()


if __name__ == "__main__":
    main()
