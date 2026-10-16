"""Loopback-only demonstration UI. Not an authenticated production application."""
import argparse
import json
import os
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from mcp_simulator.store import Store

ROOT = Path(__file__).resolve().parent
CLIENTS = {"demo-sowads", "demo-aurora"}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send(self, status, body, content_type="application/json; charset=utf-8"):
        payload = body.encode() if isinstance(body, str) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(payload)

    def allowed(self):
        expected = f"127.0.0.1:{self.server.server_port}"
        return self.headers.get("Host") == expected and self.headers.get("Origin", f"http://{expected}") == f"http://{expected}"

    def do_GET(self):
        if not self.allowed():
            return self.send(403, {"error": "Origem local inválida."})
        url = urlparse(self.path)
        if url.path == "/":
            return self.send(200, (ROOT / "index.html").read_text(), "text/html; charset=utf-8")
        if url.path == "/api/state":
            client = parse_qs(url.query).get("client", ["demo-sowads"])[0]
            if client not in CLIENTS:
                return self.send(403, {"error": "Cliente fora do escopo."})
            return self.send(200, Store(client_id=client).snapshot())
        return self.send(404, {"error": "Rota não encontrada."})

    def do_POST(self):
        if not self.allowed() or self.headers.get("Content-Type") != "application/json":
            return self.send(403, {"error": "Use a interface local com JSON."})
        try:
            size = int(self.headers.get("Content-Length", 0))
            if size <= 0 or size > 20000:
                raise ValueError("Requisição inválida.")
            body = json.loads(self.rfile.read(size))
            client = body.get("client", "demo-sowads")
            if client not in CLIENTS:
                raise ValueError("Cliente fora do escopo.")
            store = Store(client_id=client)
            if self.path == "/api/approve-plan":
                result = store.approve_plan(body["version"])
            elif self.path == "/api/review":
                result = store.review(body["item_id"], body["version"], body["decision"], body.get("feedback", ""))
            elif self.path == "/api/simulate":
                env = dict(os.environ, SOWADS_SIM_CLIENT=client)
                process = subprocess.run([sys.executable, "-m", "mcp_simulator.demo"],
                    cwd=ROOT.parent, env=env, capture_output=True, text=True, timeout=45)
                if process.returncode:
                    raise ValueError("Não foi possível executar. Aprove o plano e confira tarefas já reservadas.")
                result = json.loads(process.stdout)
            else:
                return self.send(404, {"error": "Rota não encontrada."})
            self.send(200, result)
        except (ValueError, KeyError, subprocess.TimeoutExpired) as error:
            self.send(400, {"error": str(error)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    Store()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Simulador: http://127.0.0.1:{args.port}", flush=True)
    server.serve_forever()
