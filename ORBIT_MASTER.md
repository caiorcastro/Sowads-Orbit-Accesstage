# Sowads Orbit — Accesstage · Documento Mestre

## Laboratório MCP — 16/10/2026

Em 19/10/2026, a tela de entrada foi aproximada da referência da plataforma, com navegação
lateral, seleção de marca e painel de contexto, mantendo os contratos de coleta/MCP.

Entrada multimodal: `/briefing` recebe mensagens, imagens coladas, arquivos e gravação/anexo
de áudio. Extrai texto localmente, preserva originais, permite correções e gera documento
inicial versionado (JSON/Markdown/ZIP) para MCP. O pacote contém fontes, lacunas e divergências;
não confirma automaticamente fatos da marca. Ferramentas `sowads_get_initial_briefing` e
`sowads_read_briefing_source` e verificação de recebimento em sessão stdio real.

Protótipo local em `mcp_simulator/README.md`: MCP stdio e Workstream compartilham SQLite.
Dois clientes fictícios, plano com quantidades/datas, skills, tarefas com dependências,
entregas versionadas, aprovação e pedidos de ajuste. Executor de fixture, sem geração
externa ou publicação. Não modifica o pipeline Accesstage. Nenhuma conexão global instalada.
> Referência operacional completa. Atualizar ao final de cada sessão de trabalho.

---

## 1. O que é este projeto

Motor de conteúdo SEO/AIO da Sowads para o cliente **Accesstage**.
Gera artigos HTML otimizados para WordPress, copies sociais por rede e events CSV para o backend Sowads.

**Cliente:** Accesstage — plataforma financeira B2B
**Produto do cliente:** Veragi — gestão financeira, antecipação de recebíveis, cash pooling, integrações bancárias
**Repositório:** caiorcastro/Sowads-Orbit-Accesstage

---

## 2. Provedor de IA

**Sempre OpenRouter. Nunca API direta.**

```
Endpoint : https://openrouter.ai/api/v1/chat/completions
Modelo   : deepseek/deepseek-v4-pro
Fallback : --fallback_model configurável
Chave    : OPENROUTER_API_KEY no .env
```

---

## 3. Estrutura de arquivos

```
engine/
  content_engine.py   motor principal
  publisher.py        publicação WP via XML-RPC
  social_agent.py     copies por rede + events CSV
  media_indexer.py    indexa biblioteca WP
  qa_validator.py     score QA + self-healing
  topic_creator.py    brainstorm de temas

tools/
  monitor.py          monitor de progresso em tempo real
  optimizer.py        otimização AIO em lote
  bing_indexnow.py    push IndexNow Bing
  check_models.py     lista modelos OpenRouter

config/
  schema_orbit_ai_v1.json   regras técnicas SEO/AIO/HTML (sem marca, sem produto)

client/
  briefing_cliente.md  briefing original enviado pela Accesstage (fonte primária)
  guia_agente.md       tom, keywords obrigatórias, blacklist, argumentos por módulo
  dossie_produtos.md   referência técnica completa de todos os módulos Veragi
  diretrizes.md        guia operacional: compliance, SEO, checklist
  credentials.env      WP + redes sociais (gitignored)

briefings/             pesquisas de mercado por vertical
output/                tudo que sai (gitignored)
  articles/            CSVs de artigos
  social/              TXTs de copies
  events/              CSVs de eventos backend
  reports/             relatórios + media_index.json
```

---

## 4. Variáveis de ambiente

**`.env`** (raiz — gitignored):
```env
OPENROUTER_API_KEY=sk-or-v1-...
BING_INDEXNOW_KEY=
```

**`client/credentials.env`** (gitignored):
```env
WORDPRESS_URL=
WORDPRESS_USER=
WORDPRESS_PASSWORD=
SOWADS_ORG_ID=
IG_ACCOUNT_ID=
FB_PAGE_ID=
LI_ACCOUNT_ID=
TT_ACCOUNT_ID=
```

---

## 5. Pipeline completo

```
Temas CSV → content_engine → output/articles/
                │
                ├── social_agent → output/social/ + output/events/
                │
                └── hubspot_browser_import → HubSpot (CSV oficial → draft → revisão)
                                    │
                                    └── bing_indexnow → Bing
```

### Passo 1 — Gerar artigos
```bash
./run_lotes.sh
# ou lote específico:
python3 engine/content_engine.py \
  --model "deepseek/deepseek-v4-pro" \
  --csv_input "output/articles/lote_<vertical>_temas.csv"
```

### Passo 2 — Gerar copies + events CSV
```bash
python3 engine/social_agent.py --count 40
python3 engine/social_agent.py --wp_post_id 12345  # artigo específico
```

### Passo 3 — Validar 1 antes de publicar
```bash
python3 engine/publisher.py --test_one
```
Verificar no WP: imagem destacada, conteúdo, categoria, sem código no final.

### Passo 4 — Publicar lote
```bash
python3 engine/publisher.py --all
```

### Passo 5 — Bing (opcional)
```bash
python3 tools/bing_indexnow.py
```

---

## 6. Sistema de Contexto do Cliente

Dois blocos carregados automaticamente antes de cada geração:

### `load_client_compliance()` — sempre injetado
Lê `client/guia_agente.md` por inteiro. Traz tom, banco de keywords, blacklist e argumentos de venda.

### `load_product_context(topic)` — seção relevante ao tema
Lê `client/dossie_produtos.md` e extrai o módulo mais próximo do tema via matching de palavras-chave:

| Seção | Keywords |
|---|---|
| Contas a Pagar (1.1) | contas a pagar, pagamento, comprovante, autorização |
| Tesouraria (1.2) | tesouraria, extrato, saldo, multibanco, tarifas |
| Crédito/Risco Sacado (1.3) | crédito, antecipação, recebíveis, risco sacado, capital de giro |
| Analytics (1.4) | analytics, dados preditivos, relatório, dashboard |
| Integrações (2.) | edi, api, open finance, van bancária, cnab |
| Cash Pooling (3.) | cash pooling |

Se nenhuma keyword bater, os primeiros 2000 chars do dossiê são injetados como fallback.

---

## 6b. Sistema de Briefings de Mercado

Pasta `briefings/` — arquivos `.md` com dados de mercado externos injetados no prompt.

**Formato obrigatório da primeira linha:**
```
# Palavras-chave para detecção: palavra1, palavra2, palavra3
```

Zero código para nova vertical — só criar o arquivo.

---

## 7. Sistema de Imagens

Reutiliza imagens **já existentes** na biblioteca WP. Nunca gera nem sobe imagem nova.

- Match: Jaccard (palavras do tema vs. nome do arquivo), peso 80%
- Completude do grupo (blog + li + ig + fb), peso 20%
- Penalidade por repetição: `use_count 0→1.0 | 1→0.5 | 2→0.25 | 3+→0.10`
- Índice persistido em: `output/reports/media_index.json`

Regenerar índice:
```bash
python3 engine/media_indexer.py
```

---

## 8. Formato dos CSVs

### Input (temas)
```csv
topic_pt,vertical,category
"Conciliação Bancária via CNAB","fintech","SEO & AIO"
```

### Output (artigos gerados)
`{input_stem}_batch{n}_artigos_{a}_a_{b}.csv`

Colunas principais: `unique_import_id`, `post_title`, `post_content`, `meta_title`, `meta_description`, `suggested_category`, `qa_score`, `heal_retries`, `img_blog`, `img_linkedin`, `img_instagram`, `img_facebook`, `img_tiktok`, `wp_post_id`, `post_status`

---

## 9. QA Score

| Condição | Penalidade |
|---|---|
| FAQ ausente | -20 |
| Hyperlinks no conteúdo | -15 |
| Word count < 700 | -15 |
| H1 no conteúdo | -10 |
| Word count > 1.800 | -12 |
| Word count > 2.000 | -25 → self-heal |

**Mínimo para publicação: 80/100.** Self-healing automático até 2 tentativas.

---

## 10. Mapeamento de categorias

```python
CATEGORY_CSV_TO_WP = {
    "SEO & AIO":               "SEO e AI-SEO",
    "Conteúdo":                "Conteúdo em Escala",
    "Estratégia e Performance": "Estratégia e Performance",
    "Mídia Paga":              "Mídia Paga",
    "Data e Analytics":        "Dados e Analytics",
}
```
Categorias sempre do CSV de temas — nunca inferidas por keyword.

---

## 11. Invariantes

| # | Regra |
|---|---|
| 1 | OpenRouter sempre — nunca API direta |
| 2 | Zero hyperlinks, `<img>`, `<figure>` ou JSON-LD no conteúdo |
| 3 | Sem H1 no conteúdo — WP usa o título como H1 |
| 4 | FAQ HTML puro com `<section class="faq-section">` |
| 5 | Sem `**asteriscos**` — removidos via código |
| 6 | Categorias do CSV — nunca inferir |
| 7 | Imagens da biblioteca WP — nunca gerar ou subir |
| 8 | Publicação manual — `--test_one` → revisar → `--all` |
| 9 | CSVs nomeados com stem do input — nunca sobrescrever |
| 10 | Sem referências numéricas obrigatórias — compliance Accesstage |

---

## 12. Comandos úteis

```bash
# Ver modelos disponíveis no OpenRouter
python3 tools/check_models.py

# Regenerar índice de imagens da biblioteca WP
python3 engine/media_indexer.py

# Monitorar progresso em tempo real
python3 tools/monitor.py

# Preparar lote para o importador oficial do HubSpot
python3 tools/hubspot_browser_import.py --csv output/articles/<batch>.csv

# Revisar no navegador; adicionando --commit-drafts, confirmar a criação dos rascunhos
python3 tools/hubspot_browser_import.py --csv output/articles/<batch>.csv --browser

# Validar artigos já gerados
python3 engine/qa_validator.py --path "output/articles/*.csv"
```

---

## 13. Documentos do cliente

| Arquivo | Injetado no prompt? | Conteúdo |
|---|---|---|
| `client/briefing_cliente.md` | Não (referência) | Briefing original enviado pela Accesstage |
| `client/guia_agente.md` | **Sim — sempre** (`load_client_compliance`) | Tom, keywords, blacklist, argumentos por módulo |
| `client/dossie_produtos.md` | **Sim — trecho relevante** (`load_product_context`) | Módulos Veragi: Tesouraria, Contas a Pagar, Crédito, Analytics, Integrações, Cash Pooling |
| `client/diretrizes.md` | Não (referência operacional) | Compliance, SEO, checklist |
| `client/credentials.env` | Não | Credenciais WP + redes sociais (gitignored) |

## 14. Pendências do cliente

| Item | Status |
|---|---|
| Documentação técnica oficial dos produtos (PDF/links) | A receber |
| Restrições específicas de claims técnicos | A receber |
| Campanhas ativas + calendário promocional | A receber |
| Credenciais reais em `client/credentials.env` | A preencher |

---

## 15. Marco — Sowads Echo e Lote 3 (2026-07-29)

Documento canônico de operação: `docs/SOWADS_ECHO.md`. A migração gradual e reversível para
Cloudflare Pages, com um projeto por cliente, está em `docs/CLOUDFLARE_PAGES_MIGRATION.md`.

O **Sowads Echo** passou a ser uma entrega complementar do Orbit: cada artigo aprovado pode
vir acompanhado de uma copy autoral de LinkedIn na voz do líder.

- **Persona atual:** Celso Sato, CEO da Accesstage (`client/personas/celso_sato.md`).
- **Variação:** 20 ângulos de abertura; não repetir estruturas por ciclo e não inventar cenas,
  falas de clientes ou estatísticas ausentes no artigo.
- **Hashtags:** exatamente cinco, sendo marca + tema + intenção, deduplicadas e geradas pelo
  sistema após a resposta do modelo.
- **Emojis:** nenhum por padrão; modo `subtle` libera no máximo um e apenas quando contextual.
- **Saídas:** DOCX (um post por página), JSON auditável e preview visual integrado. O preview usa
  pares de artigo + post, dois por linha no desktop, e a foto local oficial de Celso Sato.
- **Preview ativo:** `https://sowads-orbit.web.app/accesstage/lote3-echo/`.

### Fluxo do Echo para novos lotes

```bash
python3 tools/echo.py \
  --csv output/articles/<lote>.csv \
  --url_dir output/accesstage-site/<lote> \
  --url_base https://sowads-orbit.web.app/accesstage/<subpagina> \
  --out output/celso/sowads_echo_<lote>.docx \
  --json_out output/celso/sowads_echo_<lote>.json \
  --limit N

python3 tools/generate_echo_preview.py \
  --csv output/articles/<lote>.csv \
  --echo_json output/celso/sowads_echo_<lote>.json \
  --source_dir output/accesstage-site/<lote> \
  --out_dir output/preview/accesstage/<subpagina> \
  --docx output/celso/sowads_echo_<lote>.docx
```

Antes de gerar o lote inteiro, sempre rodar `--limit N` e aprovar a amostra.
