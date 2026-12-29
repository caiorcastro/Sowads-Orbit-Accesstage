# Sowads Orbit — Accesstage · CLAUDE.md
# Leia este arquivo INTEIRO antes de qualquer ação no projeto.

## O que é este projeto

Motor de conteúdo SEO/AIO da Sowads configurado para o cliente **Accesstage**.
Gera artigos HTML para WordPress, copies sociais por rede e events CSV para o backend Sowads.
Cliente: Accesstage — produto principal: **Plataforma Veragi** (fintech B2B).

## Estrutura de pastas

```
engine/          ← pipeline principal
  content_engine.py   motor: prompt → OpenRouter → QA → CSV
  publisher.py        publica no WP via XML-RPC
  social_agent.py     copies por rede + events CSV
  media_indexer.py    indexa biblioteca WP, match temático Jaccard
  qa_validator.py     score 0-100 + self-healing
  topic_creator.py    brainstorm de temas

tools/           ← utilitários
  monitor.py          monitor em tempo real
  optimizer.py        otimização AIO em lote
  bing_indexnow.py    push IndexNow para Bing
  check_models.py     lista modelos disponíveis
  preview_generator.py  gera HTML mock do blog p/ aprovação do cliente
  merge_retry.py      mescla CSV de retry no batch principal

config/          ← regras técnicas de SEO/AIO/estrutura HTML (sem marca, sem cliente)
  schema_orbit_ai_v1.json   SEO técnico puro — Sowads/produtos removidos

client/          ← documentos do cliente (versionados, exceto credentials)
  briefing_cliente.md  briefing original enviado pela Accesstage
  guia_agente.md       tom, keywords obrigatórias, blacklist, argumentos por módulo
  dossie_produtos.md   referência técnica completa de todos os módulos Veragi
  diretrizes.md        guia operacional: compliance, SEO, checklist
  credentials.env      NUNCA commitado: WP + redes sociais

briefings/       ← pesquisas de mercado por vertical (injetadas no prompt)
output/          ← tudo que sai (gitignored)
  articles/      CSVs de artigos gerados + CSVs de retry
  social/        TXTs de copies por rede
  events/        CSVs de eventos para backend Sowads
  reports/       relatórios + media_index.json
  preview/       HTML mock do blog para aprovação (index.html + artigos)
```

## Provedor de IA — REGRA FIXA

**Sempre OpenRouter. Nunca outra API sem aprovação explícita.**

```
Endpoint       : https://openrouter.ai/api/v1/chat/completions
Chave          : OPENROUTER_API_KEY no .env

Modelo de PRODUÇÃO (Accesstage): anthropic/claude-opus-4.7  (~70s/artigo, $5/$25 por M tokens, 100/100 QA)
Fallback                       : anthropic/claude-sonnet-4.6
Rápido/rascunho/volume         : google/gemini-2.5-flash    (~15s/artigo, $0.30/$2.50)
```

**Benchmark de modelo jul/2026 (opus 4.7 × 4.8 × 5, mesmos temas, juiz cego gemini-2.5-pro):**
opus-4.7 **venceu qualidade editorial E potencial de indexação (SEO)** nos dois temas. opus-4.8 é mais rápido/enxuto/barato, mas foi rateado abaixo (9 vs 7). opus-5 escreve ~33% mais (prolixo) → mais caro por artigo, mais lento, e **pior SEO** (enchimento dilui information gain/time-to-answer). Todos custam **$5/$25** no OpenRouter. **Decisão: manter opus-4.7 em produção.**

### Comparativo de modelos testados (benchmark Sowads Orbit × Accesstage, abr/2026)

| Modelo | Vel. média | Input/M | Output/M | Notas |
|---|---|---|---|---|
| `google/gemini-2.5-flash` | ~15s | $0.30 | $2.50 | Padrão — rápido, score 100 |
| `google/gemini-2.5-flash-lite` | ~8s | $0.10 | $0.40 | Volume alto, muito barato |
| `anthropic/claude-opus-4.7` | ~70s | $5.00 | $25.00 | **Produção Accesstage.** Venceu 4.8 e 5 em qualidade+SEO (jul/26), 100/100 QA |
| `anthropic/claude-opus-4.8` | ~61s | $5.00 | $25.00 | Mais rápido/enxuto, mas rateado abaixo do 4.7 no teste (9 vs 7) |
| `anthropic/claude-opus-5` | ~88s | $5.00 | $25.00 | Prolixo (+33% saída) → mais caro/art, mais lento, pior indexação |
| `deepseek/deepseek-v4-pro` | ~170s | $0.44 | $0.87 | Qualidade alta, lento, risco de hang |
| `deepseek/deepseek-chat-v3-0324` | ~40s | $0.20 | $0.77 | Custo-benefício DeepSeek |

**Aviso de timeout:** DeepSeek usa streaming chunked — o `timeout=90` do requests não funciona.
O engine usa wall-clock thread de 240s como hard limit. Não reduzir esse valor.

### Benchmark completo — 25 modelos auditados
Relatório de auditoria semântica gerado em `tools/auditor.py` (avaliador: `google/gemini-2.5-pro`).
Relatório publicado (noindex): https://caiorcastro.github.io/orbit-audit-accesstage-abr26/
10 artigos de prova reais com opus 4.7 — todos 100/100 QA: `output/articles/lote_veragi_claude-opus-4-7_batch1_artigos_1_a_10.csv`
Preview dos artigos (noindex): https://sowads-orbit.web.app

## Sistema de Contexto do Cliente

A cada geração, o motor injeta dois blocos vindos de `client/`:

**`load_client_compliance()`** — lê `client/guia_agente.md` inteiro.
Injeta no prompt: tom de voz, banco de keywords obrigatórias, blacklist completa, argumentos de venda por módulo.

**`load_product_context(topic)`** — lê `client/dossie_produtos.md` e extrai a seção mais relevante ao tema:

| Marcador  | Keywords detectadas                                              |
|-----------|------------------------------------------------------------------|
| `### 1.1` | contas a pagar, pagamento, comprovante, autorização              |
| `### 1.2` | tesouraria, extrato, saldo, multibanco, tarifas, tesoureiro      |
| `### 1.3` | crédito, antecipação, recebíveis, risco sacado, capital de giro  |
| `### 1.4` | analytics, dados preditivos, relatório, dashboard, planejamento  |
| `## 2.`   | edi, api, open finance, van bancária, cnab, integração bancária  |
| `## 3.`   | cash pooling                                                     |

Se nenhuma keyword bater, injeta os primeiros 2000 chars do dossiê.
Para adicionar novo produto: atualizar `dossie_produtos.md` + acrescentar entry em `MODULE_KEYWORDS`.

---

## Pipeline — passo a passo

```bash
# 1. GERAR artigos + copies sociais + events CSV (tudo de uma vez)
./run_lotes.sh
# run_lotes.sh já chama social_agent --from_csv automaticamente ao final

# 2. GERAR copies/events manualmente (caso queira rodar separado)
python3 engine/social_agent.py --from_csv output/articles/<batch>.csv
# Obs: --from_csv não precisa de wp_post_id — usa DRAFT-N como placeholder

# 3. VALIDAR 1 artigo antes de publicar
python3 engine/publisher.py --test_one
# Verificar no WP: imagem destacada, conteúdo, categoria, sem código no final

# 4. PUBLICAR lote (só após validar --test_one)
python3 engine/publisher.py --all

# 5. INDEXAR no Bing (opcional)
python3 tools/bing_indexnow.py

# Monitorar progresso em tempo real
python3 tools/monitor.py

# Preview HTML para aprovação do cliente
python3 tools/preview_generator.py
# Sobe para Firebase: firebase deploy --only hosting --project sowads-orbit
```

## Firebase — Preview para clientes/parceiros

Dois sites no projeto `sowads-orbit` (caiorcastro@gmail.com):

| Target  | Site ID      | URL                          | Pasta                       |
|---------|--------------|------------------------------|-----------------------------|
| `orbit` | sowads-orbit | https://sowads-orbit.web.app | output/preview/             |
| `hub`   | sowads       | https://sowads.web.app       | output/sowads-hosting/      |

```
# Redeploy hub (sowads.web.app — central de clientes):
firebase deploy --only hosting:hub --project sowads-orbit

# Redeploy orbit (sowads-orbit.web.app — preview isolado):
firebase deploy --only hosting:orbit --project sowads-orbit

# Redeploy ambos:
firebase deploy --only hosting --project sowads-orbit
```

Estrutura de sowads.web.app:
- `/`            → landing page com cards de clientes (output/sowads-hosting/index.html)
- `/accesstage/` → preview Accesstage com imagens geradas (output/sowads-hosting/accesstage/)

Para adicionar novo cliente: gerar preview em `output/sowads-hosting/<cliente>/`, adicionar card no index.html e redeploy.

**Deploy na prática (04/08/2026):** use sempre `python3 tools/safe_deploy.py <accesstage|hub>`. Se a
conta ativa do gcloud não for a do projeto, passe `--account caiorcastro@gmail.com` (o script também
procura sozinho uma conta válida). Os dois targets vão para **sites diferentes**: `accesstage` →
site `sowads-orbit`, `hub` → site `sowads`. Ver `docs/DEPLOY_SAFETY.md`.

**Regra:** Nunca subir dados de custo/token/velocidade nos previews — são para controle interno.

## Mapeamento de categorias CSV → WordPress

```python
CATEGORY_CSV_TO_WP = {
    "SEO & AIO":               "SEO e AI-SEO",
    "Conteúdo":                "Conteúdo em Escala",
    "Estratégia e Performance": "Estratégia e Performance",
    "Mídia Paga":              "Mídia Paga",
    "Data e Analytics":        "Dados e Analytics",
}
```
A categoria vem sempre do CSV de temas. Nunca inferir por keyword.

## QA Scoring

| Condição | Penalidade |
|---|---|
| FAQ ausente | -20 |
| Hyperlinks no conteúdo | -15 |
| Word count < 700 | -15 |
| H1 no conteúdo | -10 |
| Word count > 1.800 | -12 |
| Word count > 2.000 | -25 → self-heal |

Score mínimo para publicação: **80/100**.

## Invariantes — nunca quebrar

1. **OpenRouter sempre** — nunca API direta
2. **Zero hyperlinks, `<img>`, `<figure>` ou JSON-LD** no conteúdo
3. **Sem H1 no conteúdo** — WordPress usa o título do post como H1
4. **FAQ HTML puro** com `<section class="faq-section">` — sem `<script>`
5. **Sem asteriscos `**texto**`** — removidos via código em `parse_response()`
6. **Categorias do CSV de temas** — nunca inferir
7. **Imagens da biblioteca WP** — nunca gerar ou subir nova
8. **Publicação manual** — `--test_one` → revisar → `--all`
9. **CSVs nomeados com stem do input + model slug** — nunca sobrescrever entre lotes
10. **Sem referências numéricas obrigatórias** — compliance Accesstage
11. **Reports de produção são internos** — nunca expor custo/token/velocidade em previews ou URLs do cliente
12. **Deploy Firebase: sowads-orbit é HUB MULTI-CLIENTE** — `firebase deploy` substitui o site INTEIRO e pode apagar outros clientes (accesstage, omt, precolandia, simuladinheiro — incl. subpastas aninhadas como `precolandia/blog_lote2/`). NUNCA rodar `firebase deploy` direto (o hook `PreToolUse` bloqueia). Deploy só via `python3 tools/safe_deploy.py <target>`, que confere paridade com o site live antes de subir. Detalhes e rollback: [docs/DEPLOY_SAFETY.md](docs/DEPLOY_SAFETY.md).

## Estado atual do engine (2026-04-27) — não regredir

### content_engine.py
- `call_openrouter()` retorna **3-tupla**: `(text, model, {"tok_in", "tok_out", "elapsed_api"})`
- `MODEL_PRICING` dict + `calc_cost(model, tok_in, tok_out)` → custo em USD
- CSV de artigos inclui colunas: `tok_in`, `tok_out`, `elapsed_s`, `cost_usd`
- Nome do CSV: `{input_stem}_{model_slug}_batch{n}_artigos_{a}_a_{b}.csv`
- `generate_report()`: seção de custo/velocidade, labels sem falso erro (H1 ✅ correto, JSON-LD ✅ correto)
- Colunas `_*` (underscore) não são salvas no CSV de output WP (são internas)

### image_generator.py
- `--from_csv <path>` gera 1 PNG por artigo via OpenRouter (`google/gemini-2.5-flash-image`)
- Salva em `output/images/<slug>.png` + `output/images/manifest.csv`
- Prompts automáticos por tema (TOPIC_VISUALS dict) + estilo visual brand Accesstage
- `--skip_existing` (padrão True) — não regenera imagens já existentes
- Custo: ~$0.003 para 10 imagens (~7s/imagem)

### preview_generator.py
- `--output_dir <path>` define pasta de saída (padrão: output/preview/)
- Detecta automaticamente imagens em `output/images/<slug>.png` e as copia para `<output_dir>/images/`
- Usa imagem local se existir, senão usa img_blog do CSV, senão FALLBACK_IMG

### social_agent.py
- `--from_csv <path>` gera copies + events sem precisar de wp_post_id
- Usa `DRAFT-N` como placeholder de ID e slug para URL
- `run_lotes.sh` chama automaticamente ao final: `python3 engine/social_agent.py --from_csv "$LATEST_CSV"`

### tools/echo.py — Sowads Echo (feature de plataforma)

Especificação e checklist completos: `docs/SOWADS_ECHO.md`. Plano de separação da hospedagem por
cliente: `docs/CLOUDFLARE_PAGES_MIGRATION.md`.

- Transforma artigo do blog em **post autoral de LinkedIn na voz de um líder** (emulação de persona). Não é resumo — é o líder reagindo ao tema.
- Persona atual: **Celso Sato (CEO Accesstage)**. Fonte de comportamento: `client/personas/celso_sato.md`.
- **20 ângulos de abertura rotacionados**; cenas, clientes, números e estatísticas só podem ser usados se estiverem no artigo-fonte.
- **Sem travessão, sem ponto e vírgula e sem cacoetes de IA** (`clean_text`). Emoji é zero por padrão; `--emoji_mode subtle` permite no máximo um, contextual.
- Saída: **DOCX com 1 post por página + JSON de auditoria**. O código remove hashtags livres do modelo e aplica exatamente cinco hashtags deduplicadas, ligadas ao tema e à marca.
- `tools/generate_echo_preview.py` cria a subpágina de aprovação como pares artigo + post de
  LinkedIn (dois pares por linha no desktop), com cópia de texto, download do DOCX e foto local
  de Celso Sato em `client/personas/celso_sato.jpg`.
- **Fluxo obrigatório: aprovar o SAMPLE com o cliente antes de gerar o lote inteiro.** Nunca gerar tudo sem OK.
- Geradores de tema irmãos: `tools/gen_temas_aprovacao.py` (xlsx de aprovação por lote, deduplicado) e `tools/gen_temas_mes.py`.

### Marco atual — Lote 3 + Sowads Echo (2026-07-29, entrega fechada em 2026-08-04)

- 12 artigos Lote 3 (QA 100) geraram 12 posts do Celso e pacote de aprovação.
- Preview publicado em `https://sowads-orbit.web.app/accesstage/lote3-echo/`.
- Entregáveis locais (gitignored): `output/celso/sowads_echo_lote3.docx`, JSON e ZIP completo.

**Entrega ao cliente (04/08/2026).** O cliente reclamou que não achava o Echo nem o ZIP. Causa: o
ZIP nunca esteve hospedado (só existia local) e o hub `sowads.web.app` não linkava o Lote 3 — o
preview do Echo só existia em `sowads-orbit.web.app`, e quem entrava pelo hub via apenas o batch 4.
Corrigido:

- `output/preview/accesstage/lote3-echo/Accesstage_Veragi_Lote3.zip` (14 MB) — pacote de entrega
  com `artigos/` (12 HTMLs + index + images + imagens-coringa), `sowads-echo/` (DOCX + JSON) e
  `LEIA-ME.txt` com o passo a passo de publicação. **É este o ZIP a mandar para o cliente.**
- A página do preview ganhou dois botões no topo: baixar o ZIP completo e baixar só o DOCX.
- O hub ganhou um card "Lote 3 + Sowads Echo" apontando para o preview (URL absoluta, sem duplicar
  os arquivos no site do hub).

Link único para mandar ao cliente: `https://sowads-orbit.web.app/accesstage/lote3-echo/`
(ZIP direto: `.../Accesstage_Veragi_Lote3.zip`).

**Regra de entrega:** todo lote novo precisa do ZIP hospedado junto do preview e de um card no hub.
Preview sem ZIP baixável já gerou reclamação de cliente uma vez.

### Subir artigos como RASCUNHO no blog (HubSpot)

O blog da Accesstage é **HubSpot** (portal 457604), não WordPress — `engine/publisher.py` (XML-RPC)
não serve aqui. O caminho operacional sem escopo API `content` é
**`tools/hubspot_browser_import.py`**, que usa o importador CSV oficial do HubSpot em um perfil
Chrome persistente e importa somente como draft: o cliente revisa e aprova dentro do HubSpot.

```bash
python3 tools/hubspot_browser_import.py --csv output/articles/<batch>.csv
python3 tools/hubspot_browser_import.py --csv output/articles/<batch>.csv --browser
python3 tools/hubspot_browser_import.py --csv output/articles/<batch>.csv --browser --commit-drafts
```

Proteções obrigatórias do fluxo:
- o preflight consulta cada URL pública e bloqueia HTTP 200;
- QA abaixo de 80, status diferente de draft, conteúdo com erro e duplicatas internas são bloqueados;
- o importador nunca marca sobrescrita de conteúdo existente;
- `--commit-drafts` ainda exige digitar `IMPORTAR DRAFTS` no terminal;
- após a importação, cada título é buscado no gerenciador e precisa aparecer como Draft/Rascunho;
- o perfil `.hubspot-browser-profile/` é gitignored e nunca deve ser versionado;
- autor padrão atual: `Nyara Arcieri`; tags padrão: `Soluções Financeiras,Blog`.

O fluxo completo foi validado ao vivo em 21/08/2026 com dois artigos prefixados `[TESTE]`:
2/2 drafts criados pelo CSV, corpo e estrutura idênticos à origem, imagem/autor/tags/metadados
confirmados na prévia e ambos excluídos depois da auditoria. A automação replica as telas reais
`Carregar → Mapa → Importar` e mapeia automaticamente as nove colunas do CSV.

O lote 3 (12 artigos) foi reconciliado em 21/08/2026: 12/12 URLs retornaram HTTP 200 e foram
bloqueadas pelo novo preflight. Não reimportar esse lote.

`tools/hubspot_publisher.py` (API) permanece como alternativa futura somente se houver token com
escopo `content`; a Personal Access Key existente do usuário `orbit-ai` não possui esse escopo e
não deve ser desativada sem avaliar dependências.

O importador CSV aceita a URL da imagem destacada. O script preenche `Featured image` com
`img_blog`; a revisão do resultado deve confirmar imagem, alt text e disponibilidade da URL.
- Todo novo preview deve ter URL de subpasta própria, nunca substituir preview anterior.
- A composição visual do preview é uma grade de pares: resumo com imagem do artigo à esquerda e
  post em estilo LinkedIn à direita; há dois pares por linha em desktop e uma coluna no mobile.

## Relatório mensal de publicação (base para cruzar com Google Search Console)

Processo recorrente (parte do report mensal): medir **o que subiu do que a gente gerou** e cruzar com o desempenho no GSC.

```bash
python3 tools/report_publicacao.py                       # baixa sitemap, reconcilia, gera report
python3 tools/report_publicacao.py --gsc export_gsc.csv  # já preenche clicks/impressões por URL
```

O que o `report_publicacao.py` faz:
- Baixa o **sitemap** do blog (com `<lastmod>`) e compara com o snapshot anterior → **URLs novas desde o último report**.
- **Reconcilia** o que NÓS geramos (lotes 1-4 + Lote 2, por `topic_pt`/`post_title`) × o que está publicado, por **match de nome (Jaccard, limiar 0.42)** — os slugs do blog são reescritos, então não dá match exato.
- Gera **`output/reports/publicados_report.xlsx`/.csv** (NOSSOS publicados: URL real + data + título + lote + confiança + colunas Clicks/Impressões/CTR/Posição). A **coluna URL é a chave** pra join com o export do GSC (Performance → Pages). Passe `--gsc <csv>` pra já preencher as métricas.
- Atualiza o **snapshot de dedup** (`urls_publicadas_accesstage.*`).

Ressalvas: match por nome pode ter falso positivo/negativo (confiança <0.5 vai marcada com ⚠ em vermelho — revisar). Lote 2 ainda não está no blog (fica no site isolado `sowads-accesstage.web.app`), então matches de Lote 2 no blog são suspeitos.

## Regras de comportamento

- **Ler CLAUDE.md inteiro antes de qualquer ação** — nunca assumir estado de memória
- Ler arquivos reais antes de agir — nunca inventar estado
- `git status` antes de qualquer edição de pipeline
- Nunca sobrescrever CSVs sem confirmar
- Fixes em posts publicados: XML-RPC `wp.editPost` com regex — nunca regenerar
- Ao final de sessão com mudanças: atualizar CLAUDE.md + commit + push
- Atualizar também README.md, ORBIT_MASTER.md e `docs/DEPLOY_SAFETY.md` quando houver novo marco de produto, preview ou proteção operacional.

## Pendências do cliente

### Laboratório MCP — 16/10/2026

Interface revista em 19/10/2026: `briefing.html` usa `briefing.css`, com menu lateral,
seleção de marca, navegação funcional para Workstream/seções e menu móvel. A coleta multimodal
continua em `briefing.js`. Não há nova geração semântica ou publicação. QA desktop/mobile,
envio de texto, geração/revisão do pacote e 12 testes de regressão verificados.

Primeira etapa implementada: `/briefing` (também `/`) recebe texto, anexos, imagens coladas
e áudio gravado/anexado. Extração local (pypdf, Office XML, Apple Vision OCR e faster-whisper
com modelo em cache). Correção manual e retry disponíveis. `intake.py` gera versões imutáveis
JSON/Markdown/ZIP com os originais e indicação de lacunas/fontes. Leitura MCP por
`sowads_get_initial_briefing` / `sowads_read_briefing_source`; recibo local não significa análise
semântica por agente. Dados em `output/mcp-simulator/briefings/`, gitignored. O Workstream
anterior passou para `/workstream`; nenhuma publicação foi habilitada.

`mcp_simulator/` contém um protótipo independente com servidor MCP stdio, estado SQLite e
interface local em `http://127.0.0.1:8765`. Executar conforme `mcp_simulator/README.md`.
Cliente fixado por processo MCP; contexto e tarefas separados. Aprovação ocorre na interface.
Produção determinística fictícia: artigos demonstrativos, brief de imagem e storyboard textual.
Sem IA externa, arquivos de mídia gerados, CMS, publicação ou agendamento efetivo.
Estado local em `output/mcp-simulator/` (gitignored). Nenhuma configuração MCP global foi alterada.
Testes: `python -m unittest mcp_simulator.test_simulator -v`; incluem cliente MCP real.

- Documentação técnica oficial dos produtos (PDF/links) — a receber
- Restrições específicas de claims técnicos — a receber
- Campanhas ativas + calendário promocional — a receber
- Credenciais reais em `client/credentials.env` — a preencher

## Pessoas e objetos em cena

Em cenas de uso, dê a cada pessoa um alvo visível. Varie entre escutar o interlocutor com as mãos em pausa, conferir o resultado e acompanhar um gesto preciso. Oriente papéis e telas para quem os usa. Confira pegada, escala e contato. Evite olhar para a câmera ou para o vazio. Em uma reunião financeira, o analista pode escutar o colega ou acompanhar o gráfico na parede. Tela visível pelo ombro fica de frente para o usuário. Em vista frontal do usuário, mostre a traseira do aparelho.

Na revisão, confira o corte pequeno e compare as capas vizinhas. Se a pose de cabeça baixa e mãos em foco se repetir, mude o instante ou o ângulo quando a tarefa permitir. Preserve a concentração em gestos de precisão. Evite olhar para a lente ou para o vazio, dedos apontando sem motivo e objetos invertidos, flutuando ou sem apoio.

## Revisão das novas capas

Depois da geração, encaminhe ao agente local `revisor_visual` o artigo, a referência da marca, o arquivo final, as capas vizinhas e os recortes de celular e desktop. Confira separadamente fidelidade aos exemplos, funcionamento físico, naturalidade, coerência visual e acabamento de quem executou a tarefa. Cada critério vale até 2 pontos. Registre evidências por imagem e versão. Uma contradição material ou soma abaixo de 9,0 exige nova geração e nova inspeção. O agente não concede aprovação do cliente.

Confira a orientação do relatório pelo lado do analista. Não invente valores financeiros. Preserve os dados protegidos fora do quadro.

### Conferência anatômica obrigatória

Em toda geração ou edição com pessoas, solicite ao agente local `revisor_visual` uma inspeção ampliada antes da nota. Registre por pessoa o rosto, olhos, nariz, boca, cabelo, tronco, braços, mãos, pernas e pés, inclusive em personagens secundários. Verifique reflexos, oclusões, bordas e autoria de cada membro. Em silhuetas respeite o estilo. Uma dúvida impede a aprovação. Repita a inspeção após qualquer alteração. Para avaliar o registro, use `python3 .codex/revisao_anatomica.py parecer.json` na raiz do projeto. A validação do registro não examina a imagem.
