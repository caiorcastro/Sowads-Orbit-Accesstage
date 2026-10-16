"""One transactional state store shared by the MCP server and local review UI."""
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

DEFAULT_DB = Path(__file__).resolve().parents[1] / "output/mcp-simulator/state.sqlite3"


def now():
    return datetime.now(timezone.utc).isoformat()


class Store:
    def __init__(self, path=None, client_id=None):
        self.path = Path(path or os.environ.get("SOWADS_SIM_DB", DEFAULT_DB))
        self.client_id = client_id or os.environ.get("SOWADS_SIM_CLIENT", "demo-sowads")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS clients (id TEXT PRIMARY KEY, state TEXT NOT NULL)")
            for key, name in [("demo-sowads", "Sowads · cliente fictício"), ("demo-aurora", "Aurora · cliente fictício")]:
                db.execute("INSERT OR IGNORE INTO clients VALUES (?, ?)", (key, json.dumps(self.seed(key, name))))
        self.snapshot()  # Fail closed for unknown scopes.

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def seed(client_id, name):
        items = [
            ("blog-01", "blog", "Como organizar o planejamento de conteúdo", "2026-11-04T09:00:00-03:00"),
            ("blog-02", "blog", "Como transformar um objetivo em pauta", "2026-11-11T09:00:00-03:00"),
            ("image-01", "image", "Conceito visual da campanha", "2026-11-06T09:00:00-03:00"),
            ("video-01", "video", "Apresentação da proposta em 30 segundos", "2026-11-13T09:00:00-03:00"),
        ]
        tasks = []
        for item_id, kind, title, date in items:
            stages = {"blog": [("research", "editorial.research"), ("write", "editorial.write"), ("review", "editorial.review")],
                      "image": [("concept", "visual.direction"), ("brief", "visual.image_brief")],
                      "video": [("script", "video.script"), ("storyboard", "video.storyboard")]}[kind]
            previous = None
            for stage, skill in stages:
                task_id = f"{item_id}:{stage}"
                tasks.append({"id": task_id, "item_id": item_id, "kind": kind, "stage": stage,
                              "skill": skill, "depends_on": [previous] if previous else [],
                              "state": "pending", "owner": None, "claim_token": None, "result": None})
                previous = task_id
        return {"simulation": True, "client_id": client_id, "brand": {"name": name, "version": 1,
                "tone": "Claro, próximo e profissional", "audience": "Pequenas empresas",
                "restrictions": ["Não inventar fatos ou resultados", "Não publicar em canais reais"]},
                "briefing": {"version": 1, "objective": "Demonstrar uma operação de conteúdo por cliente",
                "source": "Fixture fictícia do simulador; não extraída de sites reais"},
                "plan": {"version": 1, "state": "pending_approval", "timezone": "America/Sao_Paulo",
                         "quantity": {"blog": 2, "image_brief": 1, "video_storyboard": 1},
                         "items": [{"id": i, "kind": k, "title": t, "publish_at": d} for i, k, t, d in items]},
                "tasks": tasks, "deliverables": [], "events": [],
                "limits": {"publication": "disabled", "generation": "deterministic_fixture",
                           "media": "Brief e storyboard apenas; nenhum arquivo de imagem ou vídeo é gerado"}}

    def snapshot(self):
        with self.connect() as db:
            row = db.execute("SELECT state FROM clients WHERE id=?", (self.client_id,)).fetchone()
        if not row:
            raise ValueError("Cliente fora do escopo desta conexão MCP.")
        state = json.loads(row[0])
        # Capability tokens never leave the owning claim response.
        for task in state["tasks"]:
            task.pop("claim_token", None)
        return state

    def mutate(self, action):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT state FROM clients WHERE id=?", (self.client_id,)).fetchone()
            if not row:
                raise ValueError("Cliente fora do escopo.")
            state = json.loads(row[0])
            result = action(state)
            db.execute("UPDATE clients SET state=? WHERE id=?", (json.dumps(state), self.client_id))
            return result

    @staticmethod
    def event(state, label):
        state["events"].append({"at": now(), "label": label})

    def approve_plan(self, version):
        def action(s):
            if version != s["plan"]["version"]:
                raise ValueError("O plano mudou. Recarregue antes de aprovar.")
            if s["plan"]["state"] != "approved":
                s["plan"]["state"] = "approved"
                self.event(s, "Plano fictício aprovado pela interface local")
            return {"approved": True, "version": version}
        return self.mutate(action)

    def claim(self, task_id, owner):
        if not owner.strip() or len(owner) > 120:
            raise ValueError("Informe um executor com até 120 caracteres.")
        def action(s):
            if s["plan"]["state"] != "approved":
                raise ValueError("Aprove o plano na interface local antes de iniciar a produção.")
            task = next((t for t in s["tasks"] if t["id"] == task_id), None)
            if not task:
                raise ValueError("Tarefa não encontrada neste cliente.")
            if task["state"] != "pending":
                raise ValueError("Tarefa já reservada ou concluída. Consulte o Workstream.")
            if any(t["state"] != "completed" for t in s["tasks"] if t["id"] in task["depends_on"]):
                raise ValueError("Conclua as tarefas de dependência primeiro.")
            task.update(state="running", owner=owner, claim_token=uuid4().hex)
            self.event(s, f"{task_id}: execução iniciada por {owner}")
            predecessors = [t for t in s["tasks"] if t["id"] in task["depends_on"]]
            return {"task": task.copy(), "brand": s["brand"], "briefing": s["briefing"],
                    "plan_version": s["plan"]["version"],
                    "handoff": [{"task_id": t["id"], "result": t["result"]} for t in predecessors]}
        return self.mutate(action)

    def complete(self, task_id, claim_token, content):
        if not content.strip() or len(content) > 100000:
            raise ValueError("Entregue conteúdo não vazio com até 100 mil caracteres.")
        def action(s):
            task = next((t for t in s["tasks"] if t["id"] == task_id), None)
            if not task or task["claim_token"] != claim_token:
                raise ValueError("Reserva inválida para esta tarefa e cliente.")
            if task["state"] == "completed":
                if task["result"]["content"] != content:
                    raise ValueError("Tarefa concluída com outra entrega. Solicite revisão pela interface.")
                return {"task_id": task_id, "state": "completed", "replayed": True}
            if task["state"] != "running":
                raise ValueError("Reserve a tarefa antes de entregar.")
            task["result"] = {"content": content, "brand_version": s["brand"]["version"],
                              "briefing_version": s["briefing"]["version"], "plan_version": s["plan"]["version"]}
            task["state"] = "completed"
            final = not any(task_id in t["depends_on"] for t in s["tasks"])
            if final:
                item = next(i for i in s["plan"]["items"] if i["id"] == task["item_id"])
                old = next((d for d in s["deliverables"] if d["id"] == task["item_id"]), None)
                version = old["version"] + 1 if old else 1
                if old:
                    s.setdefault("delivery_history", []).append(old.copy())
                    s["deliverables"].remove(old)
                s["deliverables"].append({"id": task["item_id"], "version": version, "kind": task["kind"],
                    "title": item["title"], "publish_at": item["publish_at"], "content": content,
                    "state": "pending_approval", "simulation": True, "feedback": None})
            self.event(s, f"{task_id}: entrega simulada registrada")
            return {"task_id": task_id, "state": "completed", "delivery_ready": final}
        return self.mutate(action)

    def review(self, item_id, version, decision, feedback=""):
        if decision not in ("approved", "changes_requested"):
            raise ValueError("Decisão inválida.")
        if decision == "changes_requested" and not feedback.strip():
            raise ValueError("Descreva o ajuste solicitado.")
        def action(s):
            delivery = next((d for d in s["deliverables"] if d["id"] == item_id), None)
            if not delivery or delivery["version"] != version:
                raise ValueError("Entrega ausente ou versão desatualizada.")
            if delivery["state"] != "pending_approval":
                if delivery["state"] == decision and decision == "approved":
                    return {"state": decision, "publication": "disabled"}
                raise ValueError("Aguarde uma nova versão para registrar outra decisão.")
            delivery.update(state=decision, feedback=feedback)
            if decision == "changes_requested":
                task_id = f"{item_id}:revision-{version + 1}"
                if not any(t["id"] == task_id for t in s["tasks"]):
                    s["tasks"].append({"id": task_id, "item_id": item_id, "kind": delivery["kind"],
                        "stage": "revision", "skill": "editorial.revision", "depends_on": [],
                        "state": "pending", "owner": None, "claim_token": None, "result": None,
                        "feedback": feedback, "previous_content": delivery["content"]})
            self.event(s, f"{item_id} v{version}: {decision} pela interface local")
            return {"state": decision, "publication": "disabled"}
        return self.mutate(action)
