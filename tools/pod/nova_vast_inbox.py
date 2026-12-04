#!/usr/bin/env python3
"""nova_vast_inbox.py -- NOVA-VAST (2026-12-04): the launcher's only way INTO a Vast.ai machine.

Why: the operator's machine has no SSH out (HTTPS only), and Vast gives plain IP:port. So the machine opens a cloudflared
quick tunnel to this server and the launcher (tools/pod/nova_vast.py) talks HTTPS to it:
  PUT  /<secret>/in/<name>   save the body as /root/in/<name>   (maya-ops code, signed Ditto links, the go file)
  POST /<secret>/run         run the body with bash (timeout 120 s), answer its output (debugging + the stop deadline)
Anything without the secret path = 404. The secret comes in as NV_SECRET (pod env, made fresh per machine by the
launcher); it is never printed. Port: NV_INBOX_PORT (default 8098).
"""
import os, subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SECRET = os.environ.get("NV_SECRET", "")
IN = "/root/in"


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _ok(self, code, body=b""):
        self.send_response(code); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def _body(self):
        return self.rfile.read(int(self.headers.get("Content-Length") or 0))

    def do_PUT(self):
        p = "/" + SECRET + "/in/"
        if not SECRET or not self.path.startswith(p): return self._ok(404)
        name = os.path.basename(self.path[len(p):])
        if not name: return self._ok(400)
        os.makedirs(IN, exist_ok=True); b = self._body()
        open(os.path.join(IN, name + ".tmp"), "wb").write(b); os.replace(os.path.join(IN, name + ".tmp"), os.path.join(IN, name))
        self._ok(200, f"saved {name} {len(b)}\n".encode())

    def do_POST(self):
        if not SECRET or self.path != "/" + SECRET + "/run": return self._ok(404)
        cmd = self._body().decode("utf-8", "replace")
        try: r = subprocess.run(["bash", "-c", cmd], capture_output=True, timeout=120); out = r.stdout + r.stderr + f"\n[rc {r.returncode}]\n".encode()
        except subprocess.TimeoutExpired: out = b"[timeout 120 s]\n"
        self._ok(200, out)

    def do_GET(self): self._ok(404)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("NV_INBOX_PORT", "8098"))), H).serve_forever()
