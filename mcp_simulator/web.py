"""Loopback-only demonstration UI. Not an authenticated production application."""
import argparse
import json
import os
import subprocess
import sys
from urllib.parse import quote
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from mcp_simulator.store import Store, now
from mcp_simulator.intake import Intake

ROOT = Path(__file__).resolve().parent
CLIENTS = {"demo-sowads", "demo-aurora"}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send(self, status, body, content_type="application/json; charset=utf-8", filename=None):
        payload = body if isinstance(body, bytes) else body.encode() if isinstance(body, str) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if filename:
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + quote(filename))
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def allowed(self):
        expected = f"127.0.0.1:{self.server.server_port}"
        return self.headers.get("Host") == expected and self.headers.get("Origin", f"http://{expected}") == f"http://{expected}"

    def do_GET(self):
        if not self.allowed():
            return self.send(403, {"error": "Origem local inválida."})
        url = urlparse(self.path)
        if url.path in ("/", "/briefing"):
            return self.send(200, (ROOT / "briefing.html").read_text(), "text/html; charset=utf-8")
        if url.path == "/briefing.js":
            return self.send(200, (ROOT / "briefing.js").read_text(), "text/javascript; charset=utf-8")
        if url.path == "/briefing.css":
            return self.send(200, (ROOT / "briefing.css").read_text(), "text/css; charset=utf-8")
        if url.path == "/workstream":
            return self.send(200, (ROOT / "index.html").read_text(), "text/html; charset=utf-8")
        if url.path.startswith("/api/intake"):
            query = parse_qs(url.query)
            client = query.get("client", ["demo-sowads"])[0]
            if client not in CLIENTS:
                return self.send(403, {"error": "Cliente fora do escopo."})
            intake = Intake(Store(client_id=client))
            try:
                if url.path == "/api/intake":
                    return self.send(200, intake.state())
                if url.path == "/api/intake/package":
                    kind = query.get("format", ["json"])[0]
                    version = int(query["version"][0]) if "version" in query else None
                    path = intake.package_path(kind, version)
                    mime = {"json": "application/json", "md": "text/markdown; charset=utf-8", "zip": "application/zip"}[kind]
                    return self.send(200, path.read_bytes(), mime, path.name if query.get("download") else None)
                if url.path == "/api/intake/source":
                    source = intake.source(query.get("id", [""])[0])
                    path = intake.source_path(source)
                    if query.get("download"):
                        return self.send(200, path.read_bytes(), "application/octet-stream", source["name"])
                    mime = "application/octet-stream"
                    if source["kind"] == "image" and path.suffix != ".heic":
                        from PIL import Image
                        with Image.open(path) as image:
                            mime = Image.MIME.get(image.format, mime)
                    elif source["kind"] == "audio":
                        mime = {".wav": "audio/wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".mp4": "audio/mp4", ".webm": "audio/webm", ".ogg": "audio/ogg", ".aac": "audio/aac", ".flac": "audio/flac"}.get(path.suffix, mime)
                    inline = mime.startswith(("image/", "audio/")) and not query.get("download")
                    return self.send(200, path.read_bytes(), mime, None if inline else source["name"])
            except (ValueError, OSError):
                return self.send(400, {"error": "Material indisponível ou documento desatualizado. Gere uma nova versão."})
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
            max_size = 36 * 1024 * 1024 if self.path == "/api/intake/upload" else 750000
            if size <= 0 or size > max_size:
                raise ValueError("Requisição inválida.")
            body = json.loads(self.rfile.read(size))
            client = body.get("client", "demo-sowads")
            if client not in CLIENTS:
                raise ValueError("Cliente fora do escopo.")
            store = Store(client_id=client)
            intake = Intake(store)
            if self.path == "/api/intake/text":
                result = intake.add_text(body["text"])
            elif self.path == "/api/intake/upload":
                result = intake.add_file(body["name"], body["base64"], body.get("mime", ""), body.get("origin", "upload"))
            elif self.path == "/api/intake/fields":
                result = intake.save_fields(body["fields"])
            elif self.path == "/api/intake/annotate":
                result = intake.annotate(body["source_id"], body["text"])
            elif self.path == "/api/intake/retry":
                result = intake.retry(body["source_id"])
            elif self.path == "/api/intake/generate":
                result = intake.generate(body["revision"])
            elif self.path == "/api/intake/receive":
                env = dict(os.environ, SOWADS_SIM_CLIENT=client)
                process = subprocess.run([sys.executable, "-m", "mcp_simulator.handoff"], cwd=ROOT.parent,
                    env=env, capture_output=True, text=True, timeout=60)
                if process.returncode:
                    raise ValueError("Gere o documento atualizado antes de verificar o recebimento MCP.")
                result = json.loads(process.stdout)
                def receipt(s):
                    current = s["intake"]
                    if current["revision"] != result["source_revision"]:
                        raise ValueError("O briefing mudou durante a verificação. Gere uma nova versão.")
                    current["last_receipt"] = {**result, "at": now()}
                    store.event(s, f"MCP local recebeu documento inicial v{result['version']}")
                store.mutate(receipt)
            elif self.path == "/api/approve-plan":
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
