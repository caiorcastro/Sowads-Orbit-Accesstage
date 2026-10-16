"""Verify real local MCP receipt of a generated briefing, without generating content."""
import asyncio
import json
import os
import sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def receive():
    params = StdioServerParameters(command=sys.executable, args=["-m", "mcp_simulator.server"],
                                   cwd=str(Path(__file__).resolve().parents[1]), env=dict(os.environ))
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool("sowads_get_initial_briefing", {})
            if result.isError:
                raise ValueError("Gere o documento atualizado antes de verificar o recebimento.")
            doc = result.structuredContent or json.loads(result.content[0].text)
            result = await session.call_tool("sowads_get_skill", {"skill_id": "brand.intake"})
            if result.isError:
                raise ValueError("Skill de briefing indisponível.")
            characters = 0
            for source in doc["sources"]:
                offset = 0
                while True:
                    result = await session.call_tool("sowads_read_briefing_source", {"source_id": source["id"], "version": doc["version"], "offset": offset})
                    if result.isError:
                        raise ValueError("Não foi possível receber uma das fontes do briefing.")
                    chunk = result.structuredContent or json.loads(result.content[0].text)
                    characters += len(chunk["text"])
                    if chunk["next_offset"] is None:
                        break
                    offset = chunk["next_offset"]
    return {"transport": "MCP stdio", "client_id": doc["client_id"], "version": doc["version"],
            "source_revision": doc["source_revision"], "sources_received": len(doc["sources"]),
            "text_characters_received": characters,
            "receipt_type": "local_transport_verification", "semantic_analysis": "not_run",
            "note": "Documento e textos recebidos no MCP local; originais disponíveis sob demanda. Interpretação por agente ainda não executada."}


if __name__ == "__main__":
    print(json.dumps(asyncio.run(receive()), ensure_ascii=False))
