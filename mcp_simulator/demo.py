"""Deterministic fixture worker that actually communicates over MCP stdio."""
import asyncio
import json
import os
import sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def sample(task, brand, handoff):
    title = {"blog-01": "Como organizar o planejamento de conteúdo", "blog-02": "Como transformar um objetivo em pauta"}.get(task["item_id"], task["item_id"])
    heading = f"SIMULAÇÃO · {brand['name']} · {task['skill']}"
    if task["stage"] == "revision":
        return f"{heading}\n\nVersão revisada demonstrativa.\nAjuste recebido: {task['feedback']}\n\n{task['previous_content']}"
    if task["kind"] == "blog":
        if task["stage"] == "research":
            return f"{heading}\n\nPauta: {title}. Público: pequenas empresas. Fontes: briefing fictício v1. Nenhuma pesquisa externa realizada."
        if task["stage"] == "write":
            return (f"{heading}\n\n{title}\n\nUm planejamento começa com um objetivo claro. "
                    "Defina a pergunta que o conteúdo deve responder e quem precisa dessa resposta.\n\n"
                    "Organize os temas, reserve tempo para revisão e escolha datas compatíveis com a produção. "
                    "Ao final do ciclo, confronte o resultado com o objetivo inicial.\n\n"
                    "Texto curto de demonstração; não representa um artigo editorial final.")
        return f"{heading}\n\n{handoff[0]['result']['content']}\n\nRevisão simulada: estrutura conferida; validação factual externa e produção editorial completa pendentes."
    if task["kind"] == "image":
        return f"{heading}\n\nBRIEF VISUAL — nenhuma imagem gerada.\nFormato: 1080 × 1350. Conceito: planejamento em etapas. Paleta: amarelo e grafite. Evitar texto embutido e marcas de terceiros."
    return f"{heading}\n\nSTORYBOARD — nenhum vídeo gerado.\n0–5s: objetivo da campanha.\n5–20s: três etapas de planejamento.\n20–30s: convite para conhecer a proposta.\nFormato: vertical, legendas e trilha a definir."


async def run_demo():
    params = StdioServerParameters(command=sys.executable, args=["-m", "mcp_simulator.server"],
                                   cwd=str(Path(__file__).resolve().parents[1]), env=dict(os.environ))
    calls = []
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            async def call(name, args=None):
                result = await session.call_tool(name, args or {})
                if result.isError:
                    raise RuntimeError(result.content[0].text)
                calls.append(name)
                if result.structuredContent is not None:
                    return result.structuredContent
                return json.loads(result.content[0].text)
            context = await call("sowads_get_brand_context")
            order = await call("sowads_get_production_order")
            if order["plan"]["state"] != "approved":
                raise ValueError("Aprove a proposta na interface antes de simular a produção.")
            for task in order["tasks"]:
                if task["state"] != "pending":
                    continue
                claim = await call("sowads_claim_task", {"task_id": task["id"], "executor": "executor-demo"})
                await call("sowads_get_skill", {"skill_id": task["skill"]})
                content = sample(claim["task"], context["brand"], claim["handoff"])
                await call("sowads_submit_task", {"task_id": task["id"], "claim_token": claim["task"]["claim_token"], "content": content})
            snapshot = await call("sowads_get_workstream")
    return {"simulation": True, "transport": "MCP stdio", "calls": len(calls),
            "deliverables": len(snapshot["deliverables"]), "client_id": snapshot["client_id"]}


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run_demo()), ensure_ascii=False))
