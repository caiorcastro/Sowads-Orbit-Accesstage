# Simulador MCP da plataforma de marketing

Protótipo local separado dos motores Accesstage. Implementa MCP stdio pelo SDK oficial
Python e uma interface web que compartilha o mesmo estado SQLite. Dados inteiramente fictícios.

## Executar

Na raiz do repositório:

```sh
python3 -m venv .venv-mcp
.venv-mcp/bin/python -m pip install -r mcp_simulator/requirements.txt
.venv-mcp/bin/python -m mcp_simulator.web
```

Abra http://127.0.0.1:8765. Aprove o plano fictício e clique em **Simular produção pelo MCP**.
O executor abre um processo MCP real, consulta contexto/skills, reserva tarefas, recebe o
handoff e entrega resultados. Aprove ou solicite ajustes nas entregas; execute novamente
para processar as revisões. Troque o cliente para conferir estados independentes.

Os itens do menu lateral são ilustrativos; a página única reúne Workstream, revisão e calendário.
O calendário de novembro/2026 é uma fixture fixa, não uma recomendação gerada por IA.

## Conectar um host MCP

Exemplo de configuração; substitua `/CAMINHO/DO/PROJETO` pelo caminho absoluto deste checkout:

```json
{
  "mcpServers": {
    "sowads-simulator": {
      "command": "/CAMINHO/DO/PROJETO/.venv-mcp/bin/python",
      "args": ["-m", "mcp_simulator.server"],
      "env": {
        "PYTHONPATH": "/CAMINHO/DO/PROJETO",
        "SOWADS_SIM_CLIENT": "demo-sowads",
        "SOWADS_SIM_DB": "/CAMINHO/DO/PROJETO/output/mcp-simulator/state.sqlite3"
      }
    }
  }
}
```

Nenhuma configuração global do host é alterada automaticamente. O servidor não fica
disponível como ferramenta desta conversa até ser registrado pelo host.

### Ferramentas

| Ferramenta | Uso |
|---|---|
| `sowads_get_brand_context` | Marca, briefing e limites |
| `sowads_get_production_order` | Quantidades, datas e dependências |
| `sowads_get_skill` | Instruções da skill e versão |
| `sowads_claim_task` | Reserva exclusiva e handoff do antecessor |
| `sowads_submit_task` | Entrega idempotente e criação de versão para revisão |
| `sowads_get_workstream` | Tarefas, entregas, calendário e eventos |

Resource: `sowads://brand/context`. Prompt: `marketing_production`.
O cliente é fixado pelo processo; as ferramentas não aceitam um `client_id` arbitrário.
Aprovações não estão expostas ao executor MCP: ocorrem na interface local.

## O que está simulado

- Dois clientes fictícios, briefing e proposta com 2 artigos, 1 brief de imagem e 1 storyboard.
- Executor determinístico, sem chamadas de IA, geração externa ou pesquisa web.
- Artigos curtos demonstrativos. Brief visual e storyboard são texto; nenhum arquivo de
  imagem/vídeo é produzido. Os nomes das skills não representam integrações instaladas.
- Não há conectores WordPress/HubSpot, publicação, agendamento efetivo ou atualização de marca.
- A tela local pode alternar clientes para demonstração; não oferece autenticação de produção.
  O escopo por processo MCP é uma fronteira de demonstração, não substitui autorização real.
- Reservas não expiram automaticamente. Executor interrompido exige intervenção no estado local;
  leases, recuperação de filas e invalidação por atualização de contexto ficam para a integração real.

## Testar

```sh
.venv-mcp/bin/python -m unittest mcp_simulator.test_simulator -v
```

Os testes usam bancos temporários e um cliente MCP real via stdio. Cobrem aprovação do plano,
dependências, isolamento, reserva concorrente, repetição de entrega, revisão e versões.

Próxima integração: substituir a fixture por um adaptador do backend real, mantendo os contratos
MCP, e ligar skills/executores de produção às tarefas. Documentação do SDK utilizado:
https://github.com/modelcontextprotocol/python-sdk/tree/v1.x
