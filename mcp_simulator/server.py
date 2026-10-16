"""Run with python -m mcp_simulator.server (stdio MCP, client scope from env)."""
from mcp.server.fastmcp import FastMCP
from mcp_simulator.store import Store
from mcp_simulator.skills import SKILLS

mcp = FastMCP("sowads_simulator_mcp")


@mcp.tool(annotations={"readOnlyHint": True, "openWorldHint": False})
def sowads_get_skill(skill_id: str) -> dict:
    """Read the instructions for the skill specified by a task before executing it."""
    if skill_id not in SKILLS:
        raise ValueError("Skill desconhecida. Use o identificador informado na tarefa.")
    return {"id": skill_id, "version": 1, "instructions": SKILLS[skill_id], "simulation": True}


@mcp.tool(annotations={"readOnlyHint": True, "openWorldHint": False})
def sowads_get_brand_context() -> dict:
    """Read fictional approved brand context and briefing for this connection's client."""
    s = Store().snapshot()
    return {k: s[k] for k in ("simulation", "client_id", "brand", "briefing", "limits")}


@mcp.tool(annotations={"readOnlyHint": True, "openWorldHint": False})
def sowads_get_production_order() -> dict:
    """Read the scoped plan: quantities, proposed dates, approval state and task dependencies."""
    s = Store().snapshot()
    return {"simulation": True, "client_id": s["client_id"], "plan": s["plan"], "tasks": s["tasks"]}


@mcp.tool(annotations={"readOnlyHint": True, "openWorldHint": False})
def sowads_get_workstream() -> dict:
    """Read deliveries, tasks, history and simulated calendar. No actual publication occurs."""
    return Store().snapshot()


@mcp.tool(annotations={"destructiveHint": False, "openWorldHint": False})
def sowads_claim_task(task_id: str, executor: str) -> dict:
    """Claim a pending task after plan approval; returns a claim token and predecessor handoff.

    Keep the token for submission. Complete dependencies first. Approvals are web-only.
    """
    return Store().claim(task_id, executor)


@mcp.tool(annotations={"destructiveHint": False, "idempotentHint": True, "openWorldHint": False})
def sowads_submit_task(task_id: str, claim_token: str, content: str) -> dict:
    """Submit a textual simulation result using the owning claim token.

    Final stages create versioned deliveries awaiting human review. Media results are
    briefs/storyboards, never claims that image/video files have been generated.
    Retrying the same submission is safe; changed content requires a revision task.
    """
    return Store().complete(task_id, claim_token, content)


@mcp.resource("sowads://brand/context")
def brand_resource() -> str:
    """Fictional brand context, scoped to this MCP connection."""
    import json
    return json.dumps(sowads_get_brand_context(), ensure_ascii=False)


@mcp.prompt()
def marketing_production() -> str:
    """Suggested execution instructions for an external marketing orchestrator."""
    return ("Leia sowads_get_brand_context e sowads_get_production_order. "
            "Se o plano não estiver aprovado, aguarde decisão na web. "
            "Reserve tarefas com sowads_claim_task, consulte o handoff e aplique a skill indicada. "
            "Devolva resultados com sowads_submit_task. Não aprove em nome do usuário. "
            "Tudo é fictício: não publique nem declare geração de mídia real.")


if __name__ == "__main__":
    mcp.run(transport="stdio")
