#!/usr/bin/env python3
"""Small HTTP reverse proxy that records the JSON request seed sent to vLLM.

It is used only to verify that OpenCode's model-level `body` options (including
seed) really reach the vLLM OpenAI-compatible endpoint.  It forwards streaming
responses without buffering them.
"""
import argparse
import http.client
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def _record(self, item):
        with self.server.log_lock:
            with open(self.server.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
                f.flush()

    def _proxy(self, method):
        length = int(self.headers.get("Content-Length", "0") or 0)
        body = self.rfile.read(length) if length else None
        if body is not None:
            try:
                data = json.loads(body)
                self._record({
                    "ts": time.time(), "method": method, "path": self.path,
                    "seed": data.get("seed"), "temperature": data.get("temperature"),
                    "top_p": data.get("top_p"), "model": data.get("model"),
                    "stream": data.get("stream"),
                    "body_keys": sorted(data.keys()),
                })
            except Exception as exc:
                self._record({"ts": time.time(), "method": method, "path": self.path,
                              "parse_error": str(exc), "body_len": len(body)})
        headers = {}
        for k, v in self.headers.items():
            lk = k.lower()
            if lk in ("host", "connection", "accept-encoding", "content-length"):
                continue
            headers[k] = v
        try:
            conn = http.client.HTTPConnection("127.0.0.1", self.server.backend_port, timeout=3600)
            conn.request(method, self.path, body=body, headers=headers)
            resp = conn.getresponse()
            self.send_response(resp.status, resp.reason)
            for k, v in resp.getheaders():
                lk = k.lower()
                if lk in ("transfer-encoding", "connection", "content-length"):
                    continue
                self.send_header(k, v)
            cl = resp.getheader("Content-Length")
            if cl is not None:
                self.send_header("Content-Length", cl)
            self.send_header("Connection", "close")
            self.end_headers()
            read = getattr(resp, "read1", resp.read)
            while True:
                chunk = read(65536)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()
            self.close_connection = True
            conn.close()
        except Exception as exc:
            self._record({"ts": time.time(), "proxy_error": repr(exc), "path": self.path})
            try:
                self.send_response(502)
                self.end_headers()
                self.wfile.write(str(exc).encode())
            except Exception:
                pass

    def do_GET(self):
        self._proxy("GET")

    def do_POST(self):
        self._proxy("POST")

    def do_PUT(self):
        self._proxy("PUT")


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--listen-port", type=int, default=18001)
    ap.add_argument("--backend-port", type=int, default=8001)
    ap.add_argument("--log", default="/tmp/exp5_vllm_proxy.jsonl")
    a = ap.parse_args()
    srv = Server(("0.0.0.0", a.listen_port), Handler)
    srv.backend_port = a.backend_port
    srv.log_path = a.log
    srv.log_lock = threading.Lock()
    print(f"proxy 0.0.0.0:{a.listen_port} -> 127.0.0.1:{a.backend_port}, log {a.log}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
