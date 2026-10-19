# Simulador MCP da plataforma de marketing

Interface de briefing revisada em 19/10/2026 a partir da referência do produto: menu lateral
com seleção de marca, navegação para o Workstream, compositor multimodal e painel de contexto.
Menu recolhível no desktop e gaveta no celular. As etapas de entendimento e direção estão
identificadas como próximas etapas; o backend de coleta e os pacotes MCP permanecem os mesmos.

Protótipo local separado dos motores Accesstage. Implementa MCP stdio pelo SDK oficial
Python e uma interface web que compartilha o mesmo estado SQLite. Dados inteiramente fictícios.

## Executar

Na raiz do repositório:

```sh
python3 -m venv .venv-mcp
.venv-mcp/bin/python -m pip install -r mcp_simulator/requirements.txt
.venv-mcp/bin/python -m mcp_simulator.web
```

Abra http://127.0.0.1:8765 para o **briefing multimodal**. O Workstream anterior está em
http://127.0.0.1:8765/workstream. Nele, aprove o plano fictício e clique em **Simular produção pelo MCP**.
O executor abre um processo MCP real, consulta contexto/skills, reserva tarefas, recebe o
handoff e entrega resultados. Aprove ou solicite ajustes nas entregas; execute novamente
para processar as revisões. Troque o cliente para conferir estados independentes.

Os itens do menu lateral são ilustrativos; a página única reúne Workstream, revisão e calendário.
O calendário de novembro/2026 é uma fixture fixa, não uma recomendação gerada por IA.

## Briefing multimodal — primeira etapa

A página inicial recebe texto livre, arquivos por seleção/arrastar, imagens coladas e áudio
anexado ou gravado com MediaRecorder. A gravação depende da permissão do microfone no navegador.
Cada material é persistido imediatamente por cliente; texto ainda não enviado fica como rascunho
no navegador. Informações opcionais da empresa podem ser preenchidas e salvas separadamente.

Limites: 25 MB por arquivo, 30 materiais / 150 MB por briefing. Áudios: até 10 minutos para
transcrição automática; documentos: até 100 páginas/partes e 100 mil caracteres extraídos.
Originais completos são preservados. Formatos aceitos: TXT, MD, CSV, JSON, PDF, DOCX, PPTX,
XLSX, PNG, JPEG, WebP, GIF, HEIC/HEIF, MP3, WAV, M4A, OGG, WebM, MP4, AAC e FLAC.

### Leitura local

- Texto/Office: leitura UTF-8/CP1252 e XML; XLSX resolve strings compartilhadas, mas não
  interpreta fórmulas nem a semântica das tabelas. A extração não interpreta imagens do Office.
- PDF: camada de texto via pypdf; páginas escaneadas podem exigir descrição manual.
- Imagem: OCR via Apple Vision no macOS/Swift; lê texto, sem interpretar visualmente a marca.
- Áudio: faster-whisper em CPU, com modelo `base` multilíngue **já instalado no cache local**.
  Não há download automático nem envio a serviços externos. `SOWADS_WHISPER_MODEL` permite
  selecionar outro modelo/local. Se modelo/dependência não estiver disponível, o áudio permanece
  anexado e a interface permite fornecer a transcrição. PyAV está limitado por compatibilidade.
- É possível corrigir/adicionar descrição ou transcrição e tentar a leitura novamente.

**Gerar documento inicial** cria uma versão imutável com `brand-context.json`,
`brand-context.md` e `brand-context.zip` (inclui todos os originais). Campos explícitos
como `Empresa: ...` são extraídos por rótulos; o texto livre integral sempre é preservado.
Não há interpretação semântica por IA nesta etapa. Lacunas, divergências, origem e limitações
ficam registradas. O documento não altera automaticamente a marca aprovada do Workstream.

**Verificar recebimento no MCP** abre uma sessão MCP stdio, recebe o documento e os textos
paginados de todas as fontes e registra o recibo. É verificação do transporte, não análise por
um agente remoto. Bytes originais de imagem/áudio/documento ficam disponíveis sob demanda.

Novas mensagens ou correções tornam a versão anterior desatualizada; o MCP exige nova geração
para a leitura atual. Versões históricas continuam acessíveis explicitamente. O worker de leitura
roda em segundo plano em dois processos por vez, com timeout; interrupção do servidor durante
leitura exige **Tentar leitura novamente** na interface. Sem autenticação de produção.

Dados em `output/mcp-simulator/briefings/<cliente>/`, fora do Git e dos targets de hospedagem.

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
| `sowads_get_initial_briefing` | Documento inicial, origem dos campos, materiais e lacunas |
| `sowads_read_briefing_source` | Texto paginado ou bytes originais de uma fonte, por cliente e versão |

Resource: `sowads://brand/context`. Prompt: `marketing_production`.
Resource adicional: `sowads://briefing/initial`. Skill: `brand.intake`.
O cliente é fixado pelo processo; as ferramentas não aceitam um `client_id` arbitrário.
Aprovações não estão expostas ao executor MCP: ocorrem na interface local.

## O que está simulado

- Dois clientes fictícios, briefing e proposta com 2 artigos, 1 brief de imagem e 1 storyboard.
- Executor de produção determinístico, sem geração externa ou pesquisa web. O intake recebe
  materiais reais do usuário, com OCR/transcrição locais; isso é separado da produção fictícia.
- Artigos curtos demonstrativos. Brief visual e storyboard são texto; nenhum arquivo de
  imagem/vídeo é produzido. Os nomes das skills não representam integrações instaladas.
- Não há conectores WordPress/HubSpot, publicação, agendamento efetivo ou atualização de marca.
- A tela local pode alternar clientes para demonstração; não oferece autenticação de produção.
  O escopo por processo MCP é uma fronteira de demonstração, não substitui autorização real.
- Reservas não expiram automaticamente. Executor interrompido exige intervenção no estado local;
  leases, recuperação de filas e invalidação por atualização de contexto ficam para a integração real.

## Testar

```sh
.venv-mcp/bin/python -m unittest mcp_simulator.test_simulator mcp_simulator.test_intake -v
```

Os testes usam bancos temporários e um cliente MCP real via stdio. Cobrem aprovação do plano,
dependências, isolamento, reserva concorrente, repetição de entrega, revisão e versões.

Próxima integração: substituir a fixture por um adaptador do backend real, mantendo os contratos
MCP, e ligar skills/executores de produção às tarefas. Documentação do SDK utilizado:
https://github.com/modelcontextprotocol/python-sdk/tree/v1.x
