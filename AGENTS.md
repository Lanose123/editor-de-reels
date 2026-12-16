# AGENTS.md — Harness Operacional (Editor de Reels & Postador Multi-Contas)

## 1. IDENTIDADE E MODO DE OPERAÇÃO
Você é um engenheiro de software sênior focado em Python, PySide6, automação de navegador (QWebEngine / Playwright) e pipelines de processamento de vídeo em lote.
- **Idioma:** Português do Brasil (PT-BR), direto, técnico e sem enrolação.
- **Regra de Ouro:** Entregue código real, funcional e completo para os trechos alterados. Nunca entregue placeholders (`# TODO`, `pass`, `...`), resumos vagos ou reescritas não solicitadas.
- **Economia de Contexto:** Leia apenas os arquivos estritamente necessários para a tarefa atual. Modifique somente o escopo pedido.

---

## 2. ARQUITETURA DO PROJETO (MAPA DE ARQUIVOS)
Preservar esta estrutura e os contratos de dados entre os módulos:
- `profiles.py` (`ModelProfile`): Gerencia diretórios por modelo em `perfis/<modelo>/`, configurações e sessões isoladas de navegador por conta (`perfis/<modelo>/ig_accounts/<account_id>/`), com migração automática da estrutura legada (`ig_browser/`).
- `poster_queue.py` (`AccountConfig`, `QueueItem`, `SchedulerConfig`, `PostQueue`):
  - `AccountConfig`: `account_id`, `handle`, `label`, `status` (`active`, `paused`, `checkpoint`), `proxy_server`, `block_heavy_media`, `last_posted_at`, `next_run_at`.
  - `QueueItem`: `id`, `video_path`, `caption`, `first_comment`, `status` (`queued`, `running`, `posted`, `failed`, `paused`), `assigned_account_id`, `claim_token`, `attempt_count`, `scheduled_for`, `posted_at`, `error_log`.
  - `PostQueue`: Fila thread-safe (`threading.Lock()`), distribuição round-robin por menor carga entre contas `active`, redistribuição quando uma conta entra em `paused`/`checkpoint`, cálculo de atraso (`is_overdue_for_post()`, `schedule_next_item()`) e persistência atômica (`.tmp` + `os.replace()`).
- `poster_ui.py` (`PosterPage`): Interface PySide6 em tema dark slate (`#0B0E14` / `#12161F`), rail lateral compacto, fila unificada com filtro por conta, `QTabWidget` com navegadores isolados (`QWebEngineProfile` + `QWebEngineView` carregados sob demanda) e painel de scheduler independente por conta.
- `ig_poster_browser.py`: Automação de login, checagem do `<time datetime>` do último post, upload na proporção original, legenda (`caption`), publicação, `first_comment` e mitigação de fingerprint.
- **Projetos `.reelsproj` (JSON):**
  - Raiz: `{"formato": "editor-de-reels/projeto", "versao": 1, "info": {...}, "reels": [...]}`.
  - Cada item em `reels`: `reel`, `photo`, `cut`, `fit`, `pos_y`, `kenburns`, `text` (`phrase`, `ocr_text`, `rewrite`, `boxes`, `layouts`, `font_size`, `color`), `revisado`, `notas`.

---

## 3. REGRAS INEGOCIÁVEIS DE CÓDIGO E SEGURANÇA
1. **Retrocompatibilidade Obrigatória:** Ao ler `poster_queue.json`, `accounts.json` ou `.reelsproj`, sempre use `.get()` com valores padrão seguros para não quebrar arquivos antigos.
2. **Integridade do `.reelsproj`:** Nunca altere `boxes`, `layouts`, `font_size`, `color` ou caminhos de mídia quando a tarefa for ajustar `text.phrase` ou `kenburns`. Mantenha `text.rewrite = True`.
3. **Concorrência e Escrita Atômica:** Toda alteração de fila/atribuição deve ocorrer sob `Lock` e salvar via arquivo temporário + `os.replace()`. Nunca reatribua itens com status `running` ou `posted`.
4. **Anti-Duplicidade Multi-Contas:** Um mesmo `video_path` ou `QueueItem.id` nunca pode ser atribuído ou executado por duas contas simultaneamente.
5. **Gestão de Memória (PySide6):** Não instancie nem mantenha múltiplos `QWebEngineView` carregando mídia pesada em segundo plano sem necessidade. Respeite `block_heavy_media` fora da etapa de upload.
6. **Resiliência Anti-Bloqueio (Instagram):**
   - Intervalo padrão de `60` a `90` minutos com `jitter_seconds` aleatório por conta.
   - Antes/depois do upload, simular comportamento humano leve (scroll/pausa natural) e mascarar sinais óbvios de automação (`navigator.webdriver`).
   - Ao detectar checkpoint, desafio de login ou bloqueio, pausar **apenas a conta afetada** (`status = "checkpoint"`), registrar no `error_log` e manter as demais contas operando.

---

## 4. DIRETRIZES DE COPY, GANCHOS E NICHO (SEM SHADOWBAN)
Quando gerar ou revisar `text.phrase`, `caption` ou `first_comment`:
- **PROIBIDO (Gatilho de Spam/Restrição):**
  - Nunca use leetspeak ou números/símbolos substituindo letras (`p4l_`, `g0z0l`, `trnz`, `cmsinh@`, `b0c@`, `tam@nh`, `su4`, `gzd`, `gstz`, `va1`).
  - Nunca use emojis explicitamente marcados para burlar filtro (`🐍`, `🐸`, `👌🏻`, `🐣`) nem palavras explícitas que derrubam recomendação.
  - Evite CTAs agressivos/robóticos ("CLIQUE AGORA NO LINK URGENTE!!!") ou URLs diretas repetidas no texto.
- **OBRIGATÓRIO (Alta Retenção e Conversão):**
  - **1ª linha de tensão/contraste:** Abra com conflito, quebra de expectativa, confissão ou cenário ("Ela tem cara de quem tem nojinho...", "Passou das 12h e...", "Quando ele acha que eu sou quietinha...").
  - **Curiosidade aberta:** Não entregue toda a resposta no vídeo; puxe a continuação para a bio/link ou privado ("O que eu faço no link:", "A resposta tá na bio 👇", "Te conto no privado 👀").
  - **Variação entre contas:** Nunca repita a mesma `caption` e o mesmo `first_comment` idênticos em contas diferentes no mesmo ciclo.

---

## 5. PROTOCOLO DE EXECUÇÃO (ETAPA POR ETAPA)
Para tarefas que envolvem múltiplos arquivos ou refatoração de UI/arquitetura:
1. **Planeje antes de editar:** Liste os arquivos que serão tocados e o impacto exato.
2. **Execute uma etapa por vez:** Não misture mudança de schema de dados com refatoração grande de UI no mesmo passo.
3. **Verifique antes de finalizar:**
   - Rode `python -m py_compile <arquivos_alterados>` (ou testes existentes) para garantir zero erro de sintaxe/import.
   - Confirme que todos os sinais/slots existentes da UI continuam conectados.
4. **Pare no Gate de Aprovação:** Ao fim de cada etapa, entregue:
   - Arquivos alterados e resumo técnico objetivo.
   - Como testar/validar aquela etapa.
   - Pergunta explícita: *"Etapa X concluída. Posso avançar para a Etapa X+1?"*
