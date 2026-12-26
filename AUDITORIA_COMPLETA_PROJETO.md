# Auditoria Técnica Completa — Editor de Reels, Automação Flow, Anti-Cópia & Postador Multi-Contas

> **Documento gerado diretamente a partir do código-fonte real do repositório (`main` @ `d0b1b5d`)**  
> **Objetivo:** Servir como dossiê técnico integral para planejamento arquitetural, correção de falhas, refatoração e evolução do produto com apoio de IA de texto.

---

## Índice Geral

1. [Parte 1 — Sumário Executivo, Stack, Métricas e Contratos de Dados](#parte-1--sumário-executivo-stack-métricas-e-contratos-de-dados)
2. [Parte 2 — Inventário Completo das Ferramentas (8 Abas + Anti-Cópia + CLI + Extensão)](#parte-2--inventário-completo-das-ferramentas-8-abas--anti-cópia--cli--extensão)
3. [Parte 3 — Catálogo de Falhas, Bugs Reais, Contradições e Débitos Técnicos (P0–P3)](#parte-3--catálogo-de-falhas-bugs-reais-contradições-e-débitos-técnicos-p0p3)
4. [Parte 4 — Crítica Arquitetural, Concorrência, FFmpeg/Linux e Segurança Anti-Bloqueio](#parte-4--crítica-arquitetural-concorrência-ffmpeglinux-e-segurança-anti-bloqueio)
5. [Parte 5 — Radiografia Técnica Linha-a-Linha (AST, Assinaturas, Complexidade e Exceções de Todos os 37 Arquivos Python)](#parte-5--radiografia-técnica-linha-a-linha)
6. [Parte 6 — Roadmap Priorizado (Épicos E1–E8) e Prompts Prontos para Planejamento](#parte-6--roadmap-priorizado-épicos-e1e8-e-prompts-prontos-para-planejamento)

---

## Parte 1 — Sumário Executivo, Stack, Métricas e Contratos de Dados

### 1.1. Visão de Produto e Propósito
O **Editor de Reels** evoluiu de um utilitário desktop focado em trocar a foto inicial de Reels existentes (`app.py` + `core.py`) para uma **suíte completa de produção, manipulação anti-detecção e distribuição automatizada de criativos verticais (9:16)** voltada para operação de múltiplas modelos no nicho hot (Instagram Reels, TikTok, Kwai e funil para checkout/privado).

Hoje o sistema agrega **cinco grandes domínios** dentro de uma única aplicação `PySide6`:
1. **Produção / Edição de Criativos:**
   - **Trocar Foto** (`app.py`, `core.py`, `ocr.py`, `emojis.py`): substitui a introdução de vídeos prontos por uma foto nova (desde `0,01 s` = 1 frame de capa até o vídeo todo), preservando frase original via OCR ou recorte de pixels.
   - **Criar em Lote** (`batch_ui.py`, `batch_create.py`, `photo_editor.py`): combina fotos + áudios + legendas em escala, com canvas 9:16 interativo, múltiplos blocos de texto, ajustes HSL/rotação/escala e geração de copy via Gemini.
   - **Separador de Cena** (`scene_splitter_ui.py`, `video_tools.py`): detecta automaticamente o ponto de corte de vídeos de 2 tempos e exporta 2ª cena (e opcionalmente 1ª cena) em lote.
   - **Trocar Vídeo** (`swap_video_ui.py`, `video_tools.py`): substitui a 1ª ou 2ª cena de um Reel de referência por um vídeo da modelo, mantendo áudio e aplicando legenda.
2. **Geração de Mídia com Identidade Fixa (Google Flow):**
   - **Automação Flow** (`flow_ui.py`, `flow_browser.py`, `flow_queue.py`): automatiza o Google Flow (`https://flow.google.com/`) via Playwright com perfil persistente (`perfis/<modelo>/flow_browser/`), travando identidade (`Folha` + `3x4` opcional) + lote de referências, aplicando padrão fixo (`Imagem | 9:16 | Nano Banana 3 | 1k | Baixo | x4`), fallback para `Nano Banana 2.1`, cooldown anti-atividade incomum e download 2K individual.
3. **Proteção Anti-Cópia (Uniquify):**
   - **Anti-Cópia** (`anti_copy.py`, `anti_copy_ui.py`): botão sincronizado em todas as 4 ferramentas de exportação de vídeo que aplica HSL aleatório, espelhamento base + janelas aleatórias de retorno ao original, micro-cortes em silêncios (`silencedetect`), marca leve translúcida e limpeza completa de metadados.
4. **Inteligência Artificial & Copywriting por Modelo:**
   - **Perfil da Modelo** (`profile_dialog.py`, `profiles.py`) + **Config AI** (`ai_config_ui.py`, `gemini_helper.py`, `ig_skills.py`): cada modelo possui pasta isolada em `perfis/<slug>/` com fotos, áudios, `Folha`, `3x4`, configurações marcáveis e diretrizes livres para o Gemini, além de avaliação de `Hook Score` e `Risk Score`.
5. **Distribuição / Publicação Automatizada:**
   - **Postador em Massa** (`poster_ui.py`, `poster_queue.py`, `ig_poster_browser.py`): fila persistente em JSON com `caption` e `first_comment`, scheduler espaçado (padrão 60–90 min com jitter), checagem do último post, navegador embutido `QtWebEngine` ou Playwright persistente e suporte parcial no backend para multi-contas.

### 1.2. Stack Tecnológica Real
- **Linguagem:** Python 3.12+ (usuário roda em Fedora com Python 3.15 + `PySide6 6.12.1`).
- **Interface Gráfica:** `PySide6` (`QtWidgets`, `QtCore`, `QtGui`, `QtMultimedia` / `QMediaPlayer`, e `QtWebEngineWidgets` opcional via `PySide6-Addons`).
- **Processamento de Imagem e Vídeo:** `OpenCV` (`opencv-python`), `Pillow`, `NumPy`, `FFmpeg` / `FFprobe` (subprocesso), `ExifTool` (limpeza de tags, opcional).
- **OCR:** `Windows.Media.Ocr` via `winrt-*` (Windows) e fallback `tesseract` CLI (Linux/macOS).
- **Automação Web:** `Playwright` (`playwright>=1.48.0`, preferindo `channel="chrome"` no Google Flow para evitar HTTP 403) + `QWebEngineView` no Postador.
- **IA Generativa:** API REST do Google Gemini via `urllib.request` em `gemini_helper.py` (modelos `gemini-3.8-flash`, `gemini-3.6-flash`, `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, etc., com fallback em 429/503).
- **Extensão Auxiliar:** Chrome Extension Manifest V3 (`extension/`) para download de Reels/vídeos.
- **Empacotamento:** `PyInstaller` + `Inno Setup` (`build/`).

### 1.3. Métricas Gerais do Repositório (Estado Atual)
- **Código Python total:** ~19.555 linhas somando módulos principais, testes e docs (`27` módulos Python na raiz + `10` arquivos de teste em `tests/`).
- **Módulos maiores (concentração de complexidade):**
  1. `app.py` — `2.664` linhas (janela principal + aba Trocar Foto inteira).
  2. `core.py` — `2.235` linhas (motor de vídeo, detecção de corte, OCR/recorte, composição de texto/emoji, FFmpeg/encoders).
  3. `flow_browser.py` — `1.818` linhas (driver Playwright para Google Flow, upload, popover, download 2K, detecção de blockers).
  4. `poster_ui.py` — `1.525` linhas (UI do postador + método monolítico `_post_via_qtwebengine` de `558` linhas).
  5. `batch_ui.py` — `1.320` linhas (UI da aba Criar em Lote + canvas interativo `DragPreviewLabel`).
  6. `flow_ui.py` — `985` linhas (UI da aba Automação Flow).
- **Peso em disco:**
  - `.git/`: **106 MB** (inchado por mídias/binários históricos rastreados).
  - `reels-a-serem-usados/`: **47 MB** (103 `.mp4` no repositório).
  - `reels-a-serem-usados.rar`: **46 MB** (arquivo compactado redundante versionado no Git).
  - `perfis/`: **6,6 MB** (perfis de teste/uso local).
  - `edicoes/`: **672 KB** (`projeto.reelsproj`, `projeto_lote_15.reelsproj`, etc.).

### 1.4. Arquitetura e Fluxo de Dados (Mermaid)
```mermaid
flowchart TD
    UI["Main (app.py) - QStackedWidget (8 Abas)"]
    UI --> T1["1. Trocar Foto (app.py -> core.py, ocr.py, emojis.py)"]
    UI --> T2["2. Criar em Lote (batch_ui.py -> batch_create.py, photo_editor.py, gemini_helper.py, ig_skills.py)"]
    UI --> T3["3. Perfil da Modelo (profile_dialog.py -> profiles.py)"]
    UI --> T4["4. Config AI (ai_config_ui.py -> profiles.py, gemini_helper.py)"]
    UI --> T5["5. Postador em Massa (poster_ui.py -> poster_queue.py, ig_poster_browser.py)"]
    UI --> T6["6. Trocar Video (swap_video_ui.py -> video_tools.py)"]
    UI --> T7["7. Separador de Cena (scene_splitter_ui.py -> video_tools.py)"]
    UI --> T8["8. Automacao Flow (flow_ui.py -> flow_browser.py, flow_queue.py)"]

    AC["Anti-Copia (anti_copy_ui.py -> anti_copy.py)"]
    T1 --> AC
    T2 --> AC
    T6 --> AC
    T7 --> AC

    AC --> FFMPEG["FFmpeg + ExifTool + Header MP4 Cleaner"]
    T1 --> FFMPEG
    T2 --> FFMPEG
    T6 --> FFMPEG
    T7 --> FFMPEG

    T8 --> PW_FLOW["Playwright Persistent Chrome (flow.google.com)"]
    T5 --> PW_IG["QtWebEngine / Playwright (instagram.com)"]
```

### 1.5. Contratos de Dados JSON (Persistência Local)
1. **Projeto `.reelsproj` (`projeto.py`):**
   - Raiz: `{"formato": "editor-de-reels/projeto", "versao": 1, "info": {...}, "reels": [...]}`.
   - `info`: contém `output`, `pairing`, `clean`, `watermark`, e `batch` (estado serializado da aba Criar em Lote: `items`, `photos`, `audios`, `captions`, `export_opts`).
   - Cada item em `reels`: `reel`, `photo`, `cut`, `fit`, `pos_y`, `kenburns`, `text` (`mode`, `phrase`, `ocr_text`, `rewrite`, `boxes`, `layouts`, `font_size`, `font_scale`, `color`, `key_color`, `tolerance`, `outline`, `boxed`, `style`, `pos_y`), `revisado`, `notas`, `manual_photo`.
2. **Perfil da Modelo (`perfis/<slug>/perfil.json` via `profiles.py`):**
   - Campos: `id`, `name`, `niche_style`, `notes`, `photos`, `audios`, `ai_config` (`AIConfig`), `default_text_style`, `sheet_photo`, `portrait_3x4`, `identity_prompt`.
3. **Fila do Postador (`poster_queue.json` e `accounts.json` via `poster_queue.py`):**
   - `AccountConfig`: `account_id`, `handle`, `label`, `status` (`active|paused|checkpoint`), `proxy_server`, `block_heavy_media`, `last_posted_at`, `next_run_at`.
   - `QueueItem`: `id`, `video_path`, `caption`, `first_comment`, `status`, `assigned_account_id`, `claim_token`, `attempt_count`, `scheduled_for`, `posted_at`, `error_log`.
   - `SchedulerConfig`: `min_interval_minutes`, `max_interval_minutes`, `jitter_seconds`, `max_retries`, `pause_on_challenge`, `auto_check_last_post`, `block_heavy_media`, `proxy_server`.
4. **Fila do Google Flow (`perfis/<modelo>/flow_queue.json` e `flow_falhas.json` via `flow_queue.py`):**
   - `FlowConfig`: `default_prompt`, `mode`, `aspect_ratio`, `model_name`, `fallback_model_name`, `resolution`, `thinking_level`, `batch_count`, `include_3x4`, `prefer_2k_download`, `policy_max_retries`, `unusual_activity_wait_seconds`, `delay_min_seconds`, `delay_max_seconds`, `max_retries`, `pause_on_auth_or_credits`, `auto_attach_to_profile`, `output_dir`, `flow_url`.
   - `FlowJobItem`: `id`, `ref_image`, `prompt`, `mode`, `aspect_ratio`, `status`, `output_paths`, `attempt_count`, `claim_token`, `created_at`, `finished_at`, `error_log`.
   - `flow_falhas.json`: `{"versao": 1, "modelo": "...", "falhas": [{"timestamp", "modelo", "status", "ref_image", "ref_name", "attempts", "reason", "prompt"}]}`.
5. **Configuração Anti-Cópia (`anti_copy_config.json` via `anti_copy_ui.py`):**
   - `enabled`, `hsl_shift`, `mirror_base`, `random_unmirror_flips`, `micro_cuts_silences`, `light_overlay`, `overlay_text`, `overlay_opacity`, `clean_metadata`.

---

## Parte 2 — Inventário Completo das Ferramentas (8 Abas + Anti-Cópia + CLI + Extensão)

### 2.1. Aba 1 — 🖼 Trocar Foto (`app.py` + `core.py` + `ocr.py` + `emojis.py`)
- **Função:** Substitui os primeiros segundos (ou apenas `0,01 s` = 1 frame de capa do Instagram) de vídeos Reels existentes por uma foto nova da modelo, preservando a frase original do vídeo.
- **Recursos implementados:**
  - Carregamento de pasta/arquivos de Reels e fotos com pareamento (`Em ordem`, `Aleatório`, `Todas combinações`).
  - Detecção automática do corte da introdução (`core.detect_cut`) e marcação manual (`cut_spin` de `0,01 s` a `600,00 s`).
  - Botão **`Aplicar duração a todos`** (`Main.apply_cut_all`), que replica o corte atual (inclusive `0,01 s` para capa) para todos os vídeos da lista.
  - 3 modos de texto: `copy` (recorta pixels da frase original com conta-gotas `key_color` e tolerância + reescrita opcional de frase mantendo estilo/emojis via `emojis.py`), `write` (texto digitado) e `none`.
  - Efeito Ken Burns (`kenburns`), `fit` (`cover`/`contain`), `pos_y`, marca d'água global e revisão rápida (`Ctrl+Enter`, notas, filtro `todos`/`pendentes`/`revisados`).
  - Integração com `🛡 Anti-Cópia` na barra inferior e fallback automático HW→SW (`h264_qsv` → `libx264`/`libopenh264`/`mpeg4`) com CFR pós-concat.
- **Limitações / Pontos a melhorar:**
  - `app.py` concentra 2.664 linhas misturando `Main` (roteador de abas, menu, persistência `.reelsproj`) com toda a UI e lógica da aba Trocar Foto.
  - `_load_project_thumb` / prévia ainda não tem player contínuo de vídeo (`QMediaPlayer`), apenas slider por frame via `core.read_frame`.
  - Na tela principal, cada alteração em `Exportar` trava a UI apenas no `export_btn`, mas vários estados internos (`self.items`) são mutados sem lock explícito entre threads de thumbnail e UI.

### 2.2. Aba 2 — 🎬 Criar em Lote (`batch_ui.py` + `batch_create.py` + `photo_editor.py`)
- **Função:** Gera Reels novos do zero combinando imagens da modelo, áudios e legendas/ganchos, com editor visual `9:16` item a item.
- **Recursos implementados:**
  - Painel esquerdo em abas: `Imagens` (grade de miniaturas), `Áudios` (importação + auto-carregamento de `reels-a-serem-usados/` + prévia com `QMediaPlayer`), `Legendas` (importação/exportação `.txt`/`.csv`/`.json`/`.reelsproj` + geração em massa via Gemini) e `Fila de Lote`.
  - Modos de pareamento: `Em ordem`, `Aleatório`, `Todas combinações`, `🧠 Combinar` (via Gemini).
  - Canvas central `DragPreviewLabel` com seleção por clique (texto ou imagem), arraste com coalescência de 16 ms, alças de redimensionamento, `Centralizar`, `+ Texto`, e badges `Hook Score` e `Risk Score` ao vivo.
  - Inspetor direito em 3 abas: `Texto` (bloco selecionado, escala `50%–200%`, paleta de cores, seletor de emojis, reescrita com Gemini), `Foto HSL` (escala, rotação, matiz, saturação, luminosidade, contraste) e `Exportar` (duração igual ao áudio ou fixa, Ken Burns, limpar metadados, aplicar ajustes a todos, `🛡 Anti-Cópia` e `⬆ Exportar Lote`).
- **Limitações / Pontos a melhorar:**
  - `STATUS_PROJETO.md` lista gaps ainda não resolvidos: falta seletor de fonte/alinhamento/caixa de fundo/espessura de contorno por bloco; falta botão **Cancelar** durante `_export_all`; falta remover item individual da fila/listas e editar legenda inline; `photo_editor.py` já tem `flip_h`, `flip_v`, `brightness`, `offset_x`, `offset_y` mas a UI não expõe esses controles.
  - `ig_skills.score_risk` ainda sugere `'🔗 l1nk na b1o'` (leetspeak proibido pelo `AGENTS.md`).

### 2.3. Aba 3 — 👤 Perfil da Modelo (`profile_dialog.py` + `profiles.py`)
- **Função:** Gerencia perfis isolados em `perfis/<slug>/` (`fotos/`, `audios/`, `identidade/`, `ig_accounts/`, `flow_browser/`, `perfil.json`).
- **Recursos implementados:**
  - Criação/seleção/exclusão de perfis, anexo de fotos/áudios, slots dedicados de identidade fixa (`Folha` / Character Sheet e `Foto 3x4`) com cópia automática para `identidade/`.
- **Limitações / Pontos a melhorar:**
  - `profiles.ModelProfile` já possui o campo `identity_prompt` no backend, **mas `profile_dialog.py` ainda não possui o campo na UI** para a usuária digitar/editar a âncora física da modelo (cabelo, olhos, pele, tatuagens).
  - Não há troca rápida de perfil na barra lateral sem abrir a aba Perfil.

### 2.4. Aba 4 — ⚙ Config AI (`ai_config_ui.py` + `gemini_helper.py`)
- **Função:** Configura `GEMINI_API_KEY` (em `config.json` / env), escolha de modelo Flash (`3.8`, `3.6`, `3.5 Lite`, `3.1 Lite`), opções marcáveis por modelo (arquétipos, tons, estilos de CTA, tamanho da legenda) e campos livres (`persona_notes`, `target_audience`, `must_include`, `avoid_words`, `extra_instructions`).
- **Recursos implementados:**
  - `gemini_helper.py` injeta *few-shot* extraído de `edicoes/projeto.reelsproj`, respeita diretrizes anti-shadowban, aplica retry/fallback em 429/503 e força `🔗` quando instruído.
- **Limitações / Pontos a melhorar:**
  - Falta feedback visual claro quando a chave API ainda não foi salva antes de testar.
  - O plano `implementation_plan_ai_training.md` (banco de treinamento `reference_bank.py` + extrator de 1º frame via Gemini Vision para Linux + geração estruturada em 2 blocos) ainda não foi implementado.

### 2.5. Aba 5 — 📤 Postador em Massa (`poster_ui.py` + `poster_queue.py` + `ig_poster_browser.py`)
- **Função:** Fila persistente e scheduler espaçado (60–90 min + jitter aleatório) para publicação de Reels no Instagram com `caption` e `first_comment`.
- **Recursos implementados:**
  - `poster_queue.py` (527L) possui fila thread-safe com `RLock`, escrita atômica, importação de `.reelsproj`, redistribuição e modelo multi-conta (`AccountConfig`, `claim_next_for_account`, `is_overdue_for_post`).
  - `poster_ui.py` possui editor de fila, importação em lote, `apply_comment_to_all`, integração com Gemini para gerar legendas/comentários, verificação de último post (`<time datetime>`), navegador embutido `QtWebEngine` e fallback/driver `PlaywrightInstagramDriver` em `ig_poster_browser.py`.
- **Limitações / Críticas:**
  - **Desalinhamento UI vs Backend:** `poster_queue.py` foi preparado para multi-contas, mas `poster_ui.py` ainda instancia apenas 1 navegador (`_web_view` / `_driver`) e opera em modo single-account.
  - **Método gigante:** `PosterPage._post_via_qtwebengine` tem **558 linhas** repletas de scripts JS inline encadeados com `QTimer.singleShot`.
  - **Vazamento de QtWebEngine:** nos logs do usuário aparece `Release of profile requested but WebEnginePage still not deleted. Expect troubles !` porque `closeEvent` não destrói explicitamente a `QWebEnginePage` antes do `QWebEngineProfile`.
  - Seletores do Instagram web mudam com frequência; falta suíte de diagnóstico DOM equivalente à do Flow (`🔎 DOM`).

### 2.6. Aba 6 — 🎞 Trocar Vídeo (`swap_video_ui.py` + `video_tools.py`)
- **Função:** Substitui a 1ª cena (antes do corte) ou a 2ª cena (após o corte) de Reels de referência por vídeos da modelo em lote.
- **Recursos implementados:**
  - Detecção automática ou ajuste manual do ponto de corte (`cut`), escolha de parte (`first`/`second`), `fit` (`cover`/`contain`), duração (`match_ref`/`model_full`), áudio da referência ou da modelo, legenda opcional sobreposta, botão `🛡 Anti-Cópia` e fallback HW→SW.
- **Limitações / Pontos a melhorar:**
  - Prévia visual mostra frames estáticos do corte/resultado, não há player de vídeo embutido para conferir a transição em tempo real.
  - A legenda opcional em `render_swap_video` usa apenas configuração padrão de `TextSettings` (sem editor rico de posição/cor/escala na UI).

### 2.7. Aba 7 — ✂ Separador de Cena (`scene_splitter_ui.py` + `video_tools.py`)
- **Função:** Separa vídeos de 2 tempos exportando a 2ª cena (e opcionalmente a 1ª cena) em lote, preservando áudio opcional e limpando metadados.
- **Recursos implementados:**
  - Detecção automática de corte, prévia de frame no ponto do corte, slider de ajuste fino, exportação em lote com `Worker`, `🛡 Anti-Cópia` e fallback HW→SW.
- **Limitações / Pontos a melhorar:**
  - Sem detecção em lote assíncrona prévia com barra de progresso dedicada (se o usuário adicionar 50 vídeos, a detecção inicial só ocorre ou no clique ou na exportação).

### 2.8. Aba 8 — ⚡ Automação Flow (`flow_ui.py` + `flow_browser.py` + `flow_queue.py`)
- **Função:** Automatiza geração de imagens em massa no Google Flow (`https://flow.google.com/`) com identidade fixa da modelo (`Folha` + `3x4` opcional) + pasta de referências de pose/cenário.
- **Recursos implementados (Backend completo + UI base):**
  - Padrão fixo permanente (`Imagem | 9:16 | Nano Banana 3 | 1k | Baixo | x4`) aplicado no popover do Flow (`_ensure_flow_settings`).
  - Upload conjunto no 1º item (`Folha + 3x4 + Ref 1`) mantendo `Folha + 3x4` fixadas no composer e trocando só a referência nos itens seguintes (`_pinned_identity`).
  - Entrada via `"Crie com o Google Flow"`, mouse suave humano (`_smooth_move` / `_smooth_click`), Slate.js `keyboard.insert_text`, clique real em `arrow_forward`, download 2K individual (`_try_download_2k_individual`) com fallback via `fetch()`.
  - Detecção separada de `captcha` (para imediatamente), `auth` (login manual), `unusual_activity` (recarrega + cooldown 5 min), `model_limit` (fallback automático para `Nano Banana 2.1`), `credits` e `policy` (até 5 tentativas ajustando 1 detalhe mínimo de vestimenta por vez + registro em `flow_falhas.json` + gravação em `prompts_kit.txt`).
- **Limitações / Pendência explícita (Etapa 2):**
  - `flow_ui.py` ainda não passa `identity_anchor`, `model_label`, `failures_json_path` para `flow_browser.generate_with_retries`.
  - `flow_ui.py` ainda não expõe checkboxes para `include_3x4` e `prefer_2k_download`, nem botão para abrir `prompts_kit.txt` / visualizar `flow_falhas.json`.
  - `flow_ui.py._validate_ready()` ainda aceita `(sheet_photo or portrait_3x4)`, enquanto o backend (`collect_ingredients(..., require_sheet=True)`) exige `sheet_photo` obrigatoriamente!

### 2.9. Ferramenta Transversal — 🛡 Anti-Cópia (`anti_copy.py` + `anti_copy_ui.py`)
- **Função:** Uniquifica vídeos exportados em qualquer uma das 4 ferramentas de vídeo (ou em lote avulso via diálogo `⚙`).
- **Recursos implementados:**
  - HSL aleatório (`hue`, `saturation`, `brightness`, `contrast`), `hflip` base + janelas aleatórias de retorno ao original (`_apply_flip_windows`), micro-cortes em silêncios detectados via `silencedetect` (com fallback seguro se não houver silêncio), marca leve PNG RGBA (`build_overlay_png`), limpeza total de metadados + fallback HW→SW.
- **Limitações / Pontos a melhorar:**
  - Roda como **2º passe** após a renderização principal (re-encoda o vídeo 1 vez extra), aumentando o tempo total de exportação em lote.
  - No `batch_ui.py`, `_export_all` chama `anti_copy.apply_anti_copy` sem `cancel_cb` conectado (pois `batch_ui` ainda não tem botão Cancelar).

### 2.10. Ferramentas Auxiliares (CLI, Extensão Chrome, Build, Testes)
- **`processar.py`:** CLI standalone para processamento em lote sem abrir GUI.
- **`extension/`:** Extensão Chrome MV3 para baixar vídeos/Reels do Instagram.
- **`build/`:** Scripts PyInstaller + Inno Setup (Windows `.exe`).
- **`tests/`:** 10 arquivos de testes (`test_anti_copy.py`, `test_video_and_flow.py`, `test_poster.py`, `test_emoji_rewrite.py`, `test_projeto.py`, `test_v2.py`, `test_cut_detection.py`, `test_text_detection.py`, `test_emojis.py`, `test_ocr.py`). Na VM remota sem `PySide6`/`cv2`/`numpy`, apenas os testes desacoplados rodam diretamente sem stubs.

---

## Parte 3 — Catálogo de Falhas, Bugs Reais, Contradições e Débitos Técnicos (P0–P3)

### 3.1. Severidade P0 — Críticos (Quebram Fluxo, Violam Regras ou Causam Vazamentos)

1. **[P0-01] Contradição direta entre `ig_skills.py` e `AGENTS.md` (Regra de Copy / Leetspeak):**
   - **Onde:** `ig_skills.py:110` (`score_risk`).
   - **O que acontece:** O texto de sugestão de `score_risk` retorna: `"'link na bio' explícito reduz alcance — prefira '🔗 l1nk na b1o' ou deixe só na legenda."`.
   - **Por que é crítico:** O `AGENTS.md` (Seção 4) proíbe explicitamente leetspeak e números substituindo letras por ser gatilho de spam/restrição no Instagram. Além disso, `batch_ui.py` exibe esse conselho diretamente no tooltip do usuário.

2. **[P0-02] Vazamento de ciclo de vida `QtWebEngine` ao fechar o app:**
   - **Onde:** `poster_ui.py` (`_web_view`, `_web_profile`) e `app.py` (`closeEvent`).
   - **Evidência real nos logs do usuário:** `Release of profile requested but WebEnginePage still not deleted. Expect troubles !`.
   - **Causa:** O `QWebEngineProfile` é liberado antes que a `QWebEnginePage` associada ao `QWebEngineView` seja explicitamente deletada (`view.setPage(None)` / `page.deleteLater()`). Pode corromper cookies/cache da sessão do Instagram no encerramento.

3. **[P0-03] Gap entre Backend (Etapa 1) e UI (Etapa 2) no Google Flow (`flow_ui.py` / `profile_dialog.py`):**
   - **Onde:** `flow_ui.py:799` e `_dispatch_next`, `profile_dialog.py`.
   - **Problemas concretos:**
     - `flow_ui.py._validate_ready()` aceita `sheet_photo or portrait_3x4`, mas `flow_browser.collect_ingredients(..., require_sheet=True)` exige `sheet_photo` obrigatoriamente — se o usuário tiver só `3x4`, passa na UI e falha dentro do worker.
     - `flow_ui.py` não passa `identity_anchor=self.profile.identity_prompt`, `model_label=self.profile.name` nem `failures_json_path=self.profile.get_flow_failures_path()` ao chamar `flow_browser.generate_with_retries`.
     - `profile_dialog.py` não tem campo visual para editar `identity_prompt` e `flow_ui.py` não tem checkboxes para `include_3x4` e `prefer_2k_download`.

4. **[P0-04] Desalinhamento Multi-Contas no Postador (`poster_queue.py` vs `poster_ui.py`):**
   - **Onde:** `poster_queue.py` vs `poster_ui.py`.
   - **O que acontece:** `poster_queue.py` já implementa `AccountConfig`, `claim_next_for_account`, distribuição round-robin e migração, mas `poster_ui.py` só instancia um único navegador (`_web_view` / `_driver`) e não possui `QTabWidget` por conta nem painel por conta. Parte do contrato descrito no `AGENTS.md` (Seção 2) está implementada só no backend.

5. **[P0-05] Método monolítico `_post_via_qtwebengine` de 558 linhas em `poster_ui.py`:**
   - **Onde:** `poster_ui.py` (`_post_via_qtwebengine:558L`).
   - **Risco:** Fluxo assíncrono complexo baseado em `QTimer.singleShot` e strings JS gigantes acoplado diretamente à UI. Qualquer mudança de DOM do Instagram exige editar um único bloco de 558 linhas difícil de testar e depurar.

6. **[P0-06] Inchaço crítico do repositório Git (106 MB em `.git`):**
   - **Onde:** `reels-a-serem-usados.rar` (46 MB), `reels-a-serem-usados/` (47 MB, 103 MP4s), `correcoes-editor-de-reels.patch`, `__pycache__/*.pyc` no histórico.
   - **Impacto:** Clones e `git pull` lentos, risco de conflitos e poluição do histórico.

---

### 3.2. Severidade P1 — Altos (Bugs Funcionais, Silenciamento de Erros, Gargalos de Manutenção)

7. **[P1-01] Excesso de `except Exception` silenciosos mascarando falhas reais (163 handlers no projeto):**
   - `flow_browser.py`: **44** `except Exception`, sendo **30 silenciosos** (`pass`/`continue`).
   - `poster_ui.py`: **15** `except Exception` (2 silenciosos).
   - `core.py`: **13** `except Exception` (7 silenciosos).
   - `ig_poster_browser.py`: **11** `except Exception` (6 silenciosos).
   - `app.py`: **11** `except Exception` (2 silenciosos).
   - **Impacto:** Erros de Playwright, permissões de arquivo, falhas de parse JSON ou timeouts passam despercebidos sem aparecer nos logs do usuário.

8. **[P1-02] Construtores gigantes acoplando layout + regras de negócio:**
   - `Main.__init__` (`app.py`): **513 linhas**.
   - `BatchCreatePage.__init__` (`batch_ui.py`): **406 linhas**.
   - `FlowAutomationPage.__init__` (`flow_ui.py`): **327 linhas**.
   - `PosterPage.__init__` (`poster_ui.py`): **257 linhas**.
   - `SwapVideoPage.__init__` (`swap_video_ui.py`): **252 linhas**.
   - `SceneSplitterPage.__init__` (`scene_splitter_ui.py`): **194 linhas**.

9. **[P1-03] Bug de cache e assinatura inconsistente em `emojis.py`:**
   - **Onde:** `emojis.py` (`_features()` e `_BANK`).
   - **Problema:** `_features()` tem assinatura/retorno divergente e `_BANK` é cache global único que não invalida quando a fonte passada muda.

10. **[P1-04] Falta de botão Cancelar na exportação do Criar em Lote (`batch_ui.py`):**
    - **Onde:** `batch_ui.py:_export_all`.
    - **Problema:** `batch_create.render_batch_item` e `anti_copy.apply_anti_copy` já aceitam `cancel_cb`, mas `batch_ui.py` não expõe botão Cancelar durante a exportação em lote (e o usuário precisa fechar o app ou esperar o lote inteiro terminar).

11. **[P1-05] Recursos prontos no backend sem exposição na UI (`batch_ui.py` / `photo_editor.py`):**
    - `photo_editor.PhotoAdjustments` possui `flip_h`, `flip_v`, `brightness`, `offset_x`, `offset_y`, mas `batch_ui.py` só expõe escala, rotação, H, S, L e contraste.
    - `batch_ui.py` não possui seletor de família de fonte, alinhamento, caixa de fundo ou sombra por `TextBlock`, nem exclusão/reordenação individual de itens na `Fila de Lote` ou edição rápida inline em `Legendas`.

12. **[P1-06] Re-encodamento duplo quando `🛡 Anti-Cópia` está ativado:**
    - **Onde:** `app.py:export_all`, `batch_ui.py:_export_all`, `video_tools.py`.
    - **Problema:** O vídeo é renderizado/codificado uma vez pelo pipeline da ferramenta e depois lido e re-codificado uma segunda vez por `anti_copy.apply_anti_copy`. Aumenta tempo de CPU e pode causar leve perda de qualidade (generation loss).

---

### 3.3. Severidade P2/P3 — Médios e Baixos (Dívida Técnica, UX e Cobertura de Testes)

13. **[P2-01] Duplicação de código utilitário entre páginas UI:**
    - Helpers de badge (`_set_badge`), log com timestamp (`_log`), `_run_async` + `_active_workers` e criação de cards estão replicados em `poster_ui.py`, `flow_ui.py`, `scene_splitter_ui.py` e `swap_video_ui.py` em vez de centralizados em `ui_common.py`.
14. **[P2-02] Cobertura de testes automatizados dependente de ambiente desktop:**
    - Os testes em `tests/test_video_and_flow.py` precisam instalar stub de `core` porque `core.py` importa `cv2`, `numpy` e `PIL` no nível de módulo. Não há testes automatizados de UI (`pytest-qt`) nem testes de fumaça reais com `ffmpeg` quando ausente na VM.
15. **[P2-03] Ausência de `reference_bank.py` (Plano de Treinamento IA) e extração de 1º frame via Gemini Vision:**
    - Conforme `STATUS_PROJETO.md`, ainda falta estruturar `assets/frases_referencia.json` por categoria e o extrator via Gemini Vision no Linux.
16. **[P2-04] Falta de biblioteca padrão `assets/audios/` e aviso explícito de `GEMINI_API_KEY` ausente:**
    - Na aba `Config AI`, testar ou gerar sem salvar a chave antes gera erro genérico de API em vez de validação prévia amigável.
17. **[P2-05] `start.bat` e `correcoes-editor-de-reels.patch` legados na raiz:**
    - Arquivos soltos na raiz que podem confundir quem clona o projeto no Linux/Fedora.

---

## Parte 4 — Crítica Arquitetural, Concorrência, FFmpeg/Linux e Segurança Anti-Bloqueio

### 4.1. Crítica Arquitetural (Monolitos de UI e Acoplamento)
O projeto cresceu muito rápido por iteração contínua em produção. Isso trouxe **grande velocidade de entrega de valor**, mas gerou três problemas estruturais claros:
1. **UI fazendo papel de Orquestrador de Domínio:**
   - `app.py` (`Main`), `batch_ui.py`, `poster_ui.py` e `flow_ui.py` misturam criação de widgets Qt, estilização QSS inline, controle de estado, threading (`Worker`), chamadas de persistência e regras de negócio.
   - **Consequência:** Refatorar a UI ou testar regras de negócio sem abrir janela Qt exige mocks pesados.
2. **Duas interfaces paralelas de edição (`app.py` vs `batch_ui.py`):**
   - `Trocar Foto` (`app.py`) usa `core.Job`, `core.TextSettings`, `core.render` e `projeto.py` (`reels`).
   - `Criar em Lote` (`batch_ui.py`) usa `batch_create.BatchItem`, `TextBlock`, `photo_editor.PhotoAdjustments` e salva em `info["batch"]` dentro do `.reelsproj`.
   - Embora compatíveis no arquivo `.reelsproj`, há pouca reutilização do motor de renderização de texto/emoji entre ambos.
3. **Dois motores de navegador no mesmo projeto (`QtWebEngine` + `Playwright`):**
   - O Postador (`poster_ui.py` + `ig_poster_browser.py`) tenta manter compatibilidade com `QtWebEngine` embutido (558 linhas de JS injetado) e `Playwright`.
   - O Google Flow (`flow_browser.py`) usa exclusivamente `Playwright` com `channel="chrome"` em thread dedicada (decisão acertada, pois evitou erro 403 do Chromium embutido e problemas de WebGPU/Permissions-Policy do QtWebEngine).

### 4.2. Concorrência, Threading e Ciclo de Vida
- **Ponto forte:** `poster_queue.py` e `flow_queue.py` usam `threading.RLock()`, `claim_token` para evitar dupla execução, reset de `running -> queued` no `load()`, e escrita atômica (`.tmp` + `os.replace()`).
- **Ponto forte:** `PlaywrightFlowDriver` e `PlaywrightInstagramDriver` isolam o Playwright Sync API em uma thread dedicada com `queue.Queue()`, respeitando afinidade de greenlet.
- **Risco real:** `ui_common.Worker` usa `QThreadPool.globalInstance()`. Se várias abas dispararem tarefas pesadas simultaneamente (ex.: exportação de vídeo + geração Gemini + thumbnails), a pool global pode saturar. Além disso, cada página mantém manualmente `self._active_workers` para evitar GC prematuro — padrão frágil se esquecido em algum novo worker.
- **Risco real:** `poster_ui.py` e `app.py` precisam de shutdown coordenado garantido no `closeEvent` (encerrar `QTimer`, sinalizar `cancel`, fechar drivers Playwright e deletar `QWebEnginePage` antes de `QWebEngineProfile`).

### 4.3. Pipeline de Vídeo, FFmpeg e Portabilidade Linux/Fedora
- **Contexto real do ambiente do usuário:** Fedora Linux com `ffmpeg-free` (sem `libx264` nativo em algumas instalações) e placa Intel com `h264_qsv` / VA-API (`iHD_drv_video.so`).
- **Lição crítica já resolvida no código (`d0b1b5d`):**
  - Encoders de hardware como `h264_qsv` rejeitam streams pós-`concat` com timestamps/FPS irregulares (`[h264_qsv] Current frame rate is unsupported`), especialmente quando um dos trechos tem `0,01 s` (1 frame de capa).
  - A solução adotada (`core.sanitize_fps`, `fps=<CFR>` pós-`concat`, `-r <CFR>` e fallback automático `is_hw_encoder()` → `sw_encode_args()`) precisa ser mantida como **invariante obrigatório** em qualquer nova ferramenta de vídeo.
- **Oportunidade de otimização:**
  - Quando `🛡 Anti-Cópia` está ativo, fazer o vídeo passar por 2 encodes (render + anti_copy) dobra o tempo. Em uma refatoração futura (Épico E4), os filtros do `anti_copy` (`hue`, `eq`, `hflip`, `overlay`) podem ser injetados como estágio final do `filter_complex` da renderização principal quando possível, deixando o 2º passe apenas para vídeos já prontos ou quando houver micro-cortes em silêncio.

### 4.4. Segurança Operacional, Anti-Shadowban e Anti-Bloqueio
- **Instagram Reels:**
  - `AGENTS.md` proíbe leetspeak e emojis de spam; `ig_skills.py:110` precisa ser alinhado imediatamente.
  - O Postador precisa respeitar estritamente `60–90` minutos com jitter, pausa isolada por conta em checkpoint, e verificação de `<time datetime>` antes de iniciar fila.
- **Google Flow:**
  - A política implementada na Etapa 1 (`flow_browser.py` + `flow_queue.py`) já reflete o SOP real validado em 21/12/2026: movimento suave de mouse, login/CAPTCHA 100% manual sem bypass, pausa de 5 min em atividade incomum, fallback `Nano Banana 3` → `Nano Banana 2.1`, ajustes incrementais de vestimenta (até 5x) e log em `flow_falhas.json`.
  - Falta apenas concluir a Etapa 2 na UI (`flow_ui.py` + `profile_dialog.py`) para que a operadora tenha controle total na interface sem precisar editar JSON manualmente.

---

## Parte 5 — Radiografia Técnica Linha-a-Linha

> Inventário estático completo (via AST) de todos os **37 arquivos Python** do repositório (`27` módulos principais + `10` arquivos de teste), com assinaturas exatas, intervalos de linha, complexidade ciclomática (`CC`), mutações de estado, desvios condicionais, acoplamentos internos/externos, sinais Qt, I/O, concorrência e blocos `try/except`.

### 5.1. `ai_config_ui.py` (179 linhas | 7,384 bytes)

- **Propósito do módulo:** Aba ⚙ Config AI: configuração de IA por modelo (opções marcáveis + textos livres + Gemini API Key).
- **Importa módulos internos (3):** `gemini_helper`, `profiles`, `ui_common`
- **Importa externos/stdlib (3):** `PySide6.QtCore (Signal)`, `PySide6.QtWidgets (QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton)`, `__future__ (annotations)`
- **Importado por (1):** `app.py`
- **Resumo de estrutura:** 1 classe(s), 0 função(ões) de topo, 1 bloco(s) `except` (1 genéricos, 0 silenciosos).

#### Mapa de Tratamento de Exceções (`try/except`)
- `L160–L161`: `Exception` *(genérico)* — contexto: `QMessageBox.information(self, "Gemini OK", f"Conexão funcionando! Resposta: {res}")`

#### Classe `AIConfigPage(QWidget)` (`L25–L179`, 155 linhas, 5 métodos)
- **Descrição:** Painel de configuração da IA adaptado para cada perfil de modelo.

##### `AIConfigPage.__init__` (`L30–L128`, 99 linhas, CC=5) — **Alertas:** METODO_LONGO(99L)
- **Assinatura:** `def __init__(self, parent: QWidget | None = None) -> None`
- **Mutações de estado (`self.*`):** `self.api_key_edit` (L46), `self.model_combo` (L59), `self.lbl_model` (L73), `self.persona_edit` (L96), `self.audience_edit` (L99), `self.must_edit` (L101), `self.avoid_edit` (L103), `self.extra_edit` (L105)
- **Chamadas principais:** `super().__init__`, `QVBoxLayout`, `outer.setContentsMargins`, `QScrollArea`, `scroll.setWidgetResizable`, `QWidget`, `lay.setSpacing`, `ui_common.card`, `QHBoxLayout`, `QLineEdit`, `self.api_key_edit.setEchoMode`, `self.api_key_edit.setPlaceholderText`, `self.api_key_edit.setText`, `QPushButton`, `btn_test.clicked.connect`, `btn_save_key.clicked.connect`, `api_row.addWidget`, `ac.addLayout`, `QComboBox`, `gemini_helper.get_model`, `self.model_combo.findData`, `self.model_combo.currentIndexChanged.connect`
- **Desvios condicionais:** `L64: if idx_m >= 0`
- **Sinais Qt conectados:** `btn_test.clicked.connect(self._test_api)` (L51), `btn_save_key.clicked.connect(self._save_key)` (L53), `self.model_combo.currentIndexChanged.connect(lambda: gemini_helper.set_model(self.model_combo.curren)` (L66), `btn_save.clicked.connect(self._save_profile_ai)` (L123)

##### `AIConfigPage.set_profile` (`L130–L150`, 21 linhas, CC=4)
- **Assinatura:** `def set_profile(self, prof: profiles.ModelProfile | None) -> None`
- **Mutações de estado (`self.*`):** `self.profile` (L131)
- **Chamadas principais:** `self.lbl_model.setText`, `mapping.items`, `self.persona_edit.setPlainText`, `self.audience_edit.setText`, `self.must_edit.setText`, `self.avoid_edit.setText`, `self.extra_edit.setPlainText`, `self._checks[key].items`, `cb.setChecked`

##### `AIConfigPage._save_key` (`L152–L154`, 3 linhas, CC=1)
- **Assinatura:** `def _save_key(self) -> None`
- **Chamadas principais:** `gemini_helper.set_api_key`, `QMessageBox.information`, `self.api_key_edit.text`

##### `AIConfigPage._test_api` (`L156–L161`, 6 linhas, CC=2)
- **Assinatura:** `def _test_api(self) -> None`
- **Chamadas principais:** `gemini_helper.test_connection`, `QMessageBox.information`, `self.api_key_edit.text().strip`, `QMessageBox.warning`, `str`, `self.api_key_edit.text`
- **Blocos try/except neste escopo:** L160 (`Exception`)

##### `AIConfigPage._save_profile_ai` (`L163–L179`, 17 linhas, CC=10)
- **Assinatura:** `def _save_profile_ai(self) -> None`
- **Chamadas principais:** `self.persona_edit.toPlainText().strip`, `self.audience_edit.text().strip`, `self.must_edit.text().strip`, `self.avoid_edit.text().strip`, `self.extra_edit.toPlainText().strip`, `profiles.save_profile`, `self.config_saved.emit`, `QMessageBox.information`, `QMessageBox.warning`, `self._checks['archetypes'].items`, `cb.isChecked`, `self._checks['tones'].items`, `self._checks['cta_styles'].items`, `self._checks['caption_lengths'].items`, `self.persona_edit.toPlainText`, `self.audience_edit.text`, `self.must_edit.text`, `self.avoid_edit.text`, `self.extra_edit.toPlainText`
- **Desvios condicionais:** `L164: if not self.profile`

### 5.2. `anti_copy.py` (653 linhas | 24,941 bytes)

- **Propósito do módulo:** Motor Anti-Cópia (Uniquify) reutilizável para todas as ferramentas do Editor de Reels. Aplica em um único passe FFmpeg + limpeza de metadados: 1. Variação sutil aleatória de HSL (matiz, saturação, luminosidade e contraste) 2. Espelhamento horizontal base (`hflip`) 3. Micro-cortes em silêncios aleatórios detectados via 
- **Importa módulos internos (0):** Nenhum
- **Importa externos/stdlib (12):** `__future__ (annotations)`, `dataclasses (dataclass, field)`, `os`, `pathlib (Path)`, `random`, `re`, `shutil`, `struct`, `subprocess`, `tempfile`, `typing (Callable)`, `zlib`
- **Importado por (5):** `anti_copy_ui.py`, `app.py`, `batch_ui.py`, `tests/test_anti_copy.py`, `video_tools.py`
- **Constantes de módulo:** `NO_WINDOW` (L25), `_SILENCE_START_RE` (L26), `_SILENCE_END_RE` (L27)
- **Resumo de estrutura:** 3 classe(s), 10 função(ões) de topo, 6 bloco(s) `except` (4 genéricos, 3 silenciosos).
- **Diagnóstico do arquivo:** 3 `except` silencioso(s) (L398, L630, L651): adicionar logging estruturado ou tratamento específico.

#### Mapa de Tratamento de Exceções (`try/except`)
- `L61–L62`: `Exception` *(genérico)* — contexto: `op = float(d.get("overlay_opacity", 0.11))`
- `L148–L149`: `Exception` *(genérico)* — contexto: `return parse_silencedetect_output(res.stderr or "", duration=duration)`
- `L398–L399`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `break`
- `L418–L436`: `Exception` *(genérico)* — contexto: `return dst`
- `L630–L631`: `subprocess.TimeoutExpired` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `proc.wait(timeout=0.2)`
- `L651–L652`: `OSError` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `tmp_out.unlink()`

#### Classe `AntiCopyConfig` (`L31–L73`, 43 linhas, 2 métodos)

##### `AntiCopyConfig.to_dict` (`L43–L54`, 12 linhas, CC=2)
- **Assinatura:** `def to_dict(self) -> dict`
- **Chamadas principais:** `bool`, `str`, `float`

##### `AntiCopyConfig.from_dict` (`L57–L73`, 17 linhas, CC=4)
- **Assinatura:** `def from_dict(cls, data: dict | None) -> 'AntiCopyConfig'`
- **Chamadas principais:** `cls`, `float`, `d.get`, `bool`, `str`, `max`, `min`
- **Blocos try/except neste escopo:** L61 (`Exception`)

#### Classe `AntiCopySegment` (`L77–L80`, 4 linhas, 0 métodos)

#### Classe `AntiCopyPlan` (`L84–L95`, 12 linhas, 0 métodos)

#### Funções de Topo do Módulo

##### `parse_silencedetect_output` (`L98–L116`, 19 linhas, CC=10)
- **Assinatura:** `def parse_silencedetect_output(stderr_text: str, duration: float | None = None) -> list[tuple[float, float]]`
- **Docstring:** Extrai intervalos `(inicio, fim)` de silêncio da saída do filtro FFmpeg `silencedetect`.
- **Chamadas principais:** `(stderr_text or '').splitlines`, `_SILENCE_START_RE.search`, `_SILENCE_END_RE.search`, `intervals.append`, `float`, `ms.group`, `me.group`, `max`
- **Desvios condicionais:** `L114: if cur_start is not None and duration and (duration > cur_`, `L104: if ms`, `L108: if me`, `L111: if end_t > start_t + 0.02`

##### `detect_silences` (`L119–L149`, 31 linhas, CC=3)
- **Assinatura:** `def detect_silences(video_path: str | Path, *, duration: float | None = None, ffmpeg_bin: str = 'ffmpeg', noise_db: float = -32.0, min_duration: float = 0.16) -> list[tuple[float, float]]`
- **Docstring:** Executa `ffmpeg silencedetect` rápido para localizar pausas/silêncios no áudio.
- **Chamadas principais:** `str`, `subprocess.run`, `parse_silencedetect_output`
- **Operações de I/O / Subprocesso:** `subprocess.run` (L138)
- **Blocos try/except neste escopo:** L148 (`Exception`)

##### `_choose_signed` (`L152–L154`, 3 linhas, CC=2)
- **Assinatura:** `def _choose_signed(rng: random.Random, lo: float, hi: float) -> float`
- **Chamadas principais:** `rng.uniform`, `rng.random`

##### `_subtract_cuts` (`L157–L181`, 25 linhas, CC=11)
- **Assinatura:** `def _subtract_cuts(duration: float, cuts: list[tuple[float, float]]) -> list[tuple[float, float]]`
- **Docstring:** Retorna os intervalos mantidos após remover `cuts` de `[0, duration]`.
- **Chamadas principais:** `sorted`, `max`, `kept.append`, `merged.append`, `min`
- **Desvios condicionais:** `L177: if duration - cursor >= 0.05`, `L179: if not kept and duration > 0.05`, `L166: if merged and s <= merged[-1][1] + 0.02`, `L174: if cs - cursor >= 0.05`

##### `_apply_flip_windows` (`L184–L211`, 28 linhas, CC=15) — **Alertas:** ALTA_COMPLEXIDADE(CC=15)
- **Assinatura:** `def _apply_flip_windows(kept: list[tuple[float, float]], base_flipped: bool, windows: list[tuple[float, float]]) -> list[AntiCopySegment]`
- **Docstring:** Subdivide `kept` nas fronteiras de `windows`, invertendo `flipped` dentro de cada janela.
- **Chamadas principais:** `sorted`, `zip`, `segs.append`, `set`, `any`, `AntiCopySegment`, `pts.append`, `round`, `abs`
- **Desvios condicionais:** `L209: if not segs and kept`, `L194: if s < ws < e`, `L196: if s < we < e`, `L200: if b - a < 0.04`, `L205: if segs and segs[-1].flipped == flipped and (abs(segs[-1].`

##### `build_anti_copy_plan` (`L214–L317`, 104 linhas, CC=25) — **Alertas:** METODO_LONGO(104L), ALTA_COMPLEXIDADE(CC=25)
- **Assinatura:** `def build_anti_copy_plan(duration: float, *, has_audio: bool = True, silences: list[tuple[float, float]] | None = None, cfg: AntiCopyConfig | None = None, rng: random.Random | None = None) -> AntiCopyPlan`
- **Docstring:** Planeja todas as variações Anti-Cópia para um vídeo específico.
- **Chamadas principais:** `max`, `list`, `_subtract_cuts`, `_apply_flip_windows`, `AntiCopyPlan`, `AntiCopyConfig`, `float`, `round`, `min`, `range`, `random.Random`, `_choose_signed`, `r.shuffle`, `sorted`, `bool`, `len`, `r.randint`, `cuts_removed.append`, `r.uniform`, `flip_windows.append`
- **Desvios condicionais:** `L228: if c.hsl_shift`, `L239: if c.micro_cuts_silences and dur >= 2.2`, `L284: if c.random_unmirror_flips and dur >= 2.0`, `L251: if usable_silences`, `L294: if zone_span < 0.45`, `L300: if we - ws >= 0.3`, `L257: if cut_len < 0.07`, `L272: if total_cut + cut_len > max_total_cut`, `L276: if ce - cs >= 0.06`

##### `_write_pure_png_rgba` (`L320–L336`, 17 linhas, CC=2)
- **Assinatura:** `def _write_pure_png_rgba(path: Path, width: int, height: int, rgba_rows: list[bytes]) -> None`
- **Docstring:** Escreve um PNG RGBA válido em Python puro (fallback quando Pillow não está disponível).
- **Chamadas principais:** `b''.join`, `struct.pack`, `path.with_suffix`, `tmp.write_bytes`, `os.replace`, `_chunk`, `zlib.crc32`, `zlib.compress`, `len`
- **Operações de I/O / Subprocesso:** `os.replace` (L336)

##### `build_overlay_png` (`L339–L436`, 98 linhas, CC=15) — **Alertas:** METODO_LONGO(98L), ALTA_COMPLEXIDADE(CC=15), EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def build_overlay_png(out_path: str | Path, width: int, height: int, *, text: str = '', opacity: float = 0.11, seed: int | None = None) -> Path`
- **Docstring:** Gera PNG RGBA translúcido com marca leve + micro-textura para sobreposição Anti-Cópia.
- **Chamadas principais:** `Path`, `dst.parent.mkdir`, `max`, `int`, `min`, `random.Random`, `Image.new`, `ImageDraw.Draw`, `draw.line`, `range`, `(text or '').strip`, `dst.with_suffix`, `img.save`, `os.replace`, `float`, `round`, `r.randint`, `draw.ellipse`, `draw.textbbox`, `r.choice`, `draw.text`, `str`
- **Desvios condicionais:** `L385: if label`, `L400: if font is None`, `L394: if Path(cand).exists()`
- **Operações de I/O / Subprocesso:** `dst.parent.mkdir` (L350), `os.replace` (L416)
- **Blocos try/except neste escopo:** L398 (`Exception` [SILENCIOSO]), L418 (`Exception`)

##### `build_anti_copy_ffmpeg_cmd` (`L439–L534`, 96 linhas, CC=22) — **Alertas:** METODO_LONGO(96L), ALTA_COMPLEXIDADE(CC=22)
- **Assinatura:** `def build_anti_copy_ffmpeg_cmd(in_path: str | Path, out_path: str | Path, plan: AntiCopyPlan, *, width: int, height: int, fps: float = 30.0, overlay_png: str | Path | None = None, cfg: AntiCopyConfig | None = None, ffmpeg_bin: str = 'ffmpeg', encode_args: list[str] | None = None) -> list[str]`
- **Docstring:** Monta comando FFmpeg completo de 1 passe para aplicar o `AntiCopyPlan`.
- **Chamadas principais:** `max`, `enumerate`, `round`, `cmd.append`, `AntiCopyConfig`, `float`, `str`, `fc_parts.append`, `concat_inputs.append`, `len`, `list`, `';'.join`, `AntiCopySegment`, `v_chain.append`, `min`, `abs`, `bool`, `','.join`, `int`, `''.join`
- **Desvios condicionais:** `L458: if overlay_png is not None`, `L480: if len(segs) == 1`, `L493: if c.hsl_shift and (abs(plan.hue_deg) > 0.01 or abs(plan.s`, `L507: if overlay_png is not None`, `L524: if a_out is not None`, `L527: if c.clean_metadata`, `L470: if seg.flipped`, `L474: if plan.has_audio`, `L484: if plan.has_audio`, `L528: if '-map_metadata' not in cmd`

##### `apply_anti_copy` (`L537–L653`, 117 linhas, CC=33) — **Alertas:** METODO_LONGO(117L), ALTA_COMPLEXIDADE(CC=33), EXCEPT_SILENCIOSO(2)
- **Assinatura:** `def apply_anti_copy(in_path: str | Path, out_path: str | Path | None = None, *, cfg: AntiCopyConfig | None = None, progress_cb: Callable[[str], None] | None = None, cancel_cb: Callable[[], bool] | None = None) -> tuple[Path, AntiCopyPlan]`
- **Docstring:** Aplica o pipeline Anti-Cópia completo em `in_path`, salvando atomicamente em `out_path` (ou in-place).
- **Chamadas principais:** `Path`, `dst.parent.mkdir`, `core.probe`, `core.encode_args`, `build_anti_copy_plan`, `AntiCopyConfig`, `src.exists`, `FileNotFoundError`, `hasattr`, `core.sanitize_fps`, `max`, `cancel_cb`, `core.Cancelled`, `detect_silences`, `tempfile.mkdtemp`, `_run_enc`, `os.replace`, `tmp_out.exists`, `shutil.rmtree`, `bool`, `min`, `progress_cb`
- **Desvios condicionais:** `L550: if not src.exists()`, `L561: if cancel_cb and cancel_cb()`, `L565: if c.micro_cuts_silences and info.has_audio and (info.dura`, `L577: if cancel_cb and cancel_cb()`, `L566: if progress_cb`, `L584: if c.light_overlay`, `L594: if progress_cb`, `L635: if (rc != 0 or not tmp_out.exists()) and hasattr(core, 'is`, `L639: if rc != 0 or not tmp_out.exists()`, `L642: if c.clean_metadata`
- **Operações de I/O / Subprocesso:** `dst.parent.mkdir` (L554), `os.replace` (L645), `shutil.rmtree` (L653), `subprocess.Popen` (L614), `tmp_out.unlink` (L650)
- **Blocos try/except neste escopo:** L630 (`subprocess.TimeoutExpired` [SILENCIOSO]), L651 (`OSError` [SILENCIOSO])

### 5.3. `anti_copy_ui.py` (379 linhas | 13,810 bytes)

- **Propósito do módulo:** Componente PySide6 reutilizável para o botão 🛡 Anti-Cópia em todas as ferramentas. Mantém configuração compartilhada e sincronizada entre: - Trocar Foto (`app.py`) - Criar em Lote (`batch_ui.py`) - Separador de Cena (`scene_splitter_ui.py`) - Trocar Vídeo (`swap_video_ui.py`) Também oferece execução avulsa em lote sobr
- **Importa módulos internos (2):** `anti_copy`, `ui_common`
- **Importa externos/stdlib (6):** `PySide6.QtCore (QObject, Qt, QThreadPool, Signal)`, `PySide6.QtWidgets (QCheckBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QProgressBar)`, `__future__ (annotations)`, `json`, `os`, `pathlib (Path)`
- **Importado por (4):** `app.py`, `batch_ui.py`, `scene_splitter_ui.py`, `swap_video_ui.py`
- **Constantes de módulo:** `RAIZ` (L36), `CONFIG_FILE` (L37)
- **Resumo de estrutura:** 3 classe(s), 1 função(ões) de topo, 3 bloco(s) `except` (2 genéricos, 2 silenciosos).
- **Diagnóstico do arquivo:** 2 `except` silencioso(s) (L54, L66): adicionar logging estruturado ou tratamento específico.

#### Mapa de Tratamento de Exceções (`try/except`)
- `L54–L55`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return anti_copy.AntiCopyConfig.from_dict(data)`
- `L66–L67`: `OSError` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `os.replace(tmp, CONFIG_FILE)`
- `L276–L277`: `Exception` *(genérico)* — contexto: `ok += 1`

#### Classe `_AntiCopyStore(QObject)` (`L40–L80`, 41 linhas, 6 métodos)

##### `_AntiCopyStore.__init__` (`L43–L45`, 3 linhas, CC=1)
- **Assinatura:** `def __init__(self) -> None`
- **Mutações de estado (`self.*`):** `self._cfg` (L45)
- **Chamadas principais:** `super().__init__`, `self._load`, `super`

##### `_AntiCopyStore._load` (`L47–L56`, 10 linhas, CC=4) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _load(self) -> anti_copy.AntiCopyConfig`
- **Chamadas principais:** `anti_copy.AntiCopyConfig`, `CONFIG_FILE.exists`, `json.loads`, `isinstance`, `CONFIG_FILE.read_text`, `anti_copy.AntiCopyConfig.from_dict`
- **Operações de I/O / Subprocesso:** `CONFIG_FILE.read_text` (L51)
- **Blocos try/except neste escopo:** L54 (`Exception` [SILENCIOSO])

##### `_AntiCopyStore._save` (`L58–L67`, 10 linhas, CC=2) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _save(self) -> None`
- **Chamadas principais:** `CONFIG_FILE.with_suffix`, `tmp.write_text`, `os.replace`, `json.dumps`, `self._cfg.to_dict`
- **Operações de I/O / Subprocesso:** `tmp.write_text` (L61), `os.replace` (L65)
- **Blocos try/except neste escopo:** L66 (`OSError` [SILENCIOSO])

##### `_AntiCopyStore.get` (`L69–L70`, 2 linhas, CC=1)
- **Assinatura:** `def get(self) -> anti_copy.AntiCopyConfig`
- **Chamadas principais:** `anti_copy.AntiCopyConfig.from_dict`, `self._cfg.to_dict`

##### `_AntiCopyStore.update` (`L72–L75`, 4 linhas, CC=1)
- **Assinatura:** `def update(self, cfg: anti_copy.AntiCopyConfig) -> None`
- **Mutações de estado (`self.*`):** `self._cfg` (L73)
- **Chamadas principais:** `anti_copy.AntiCopyConfig.from_dict`, `self._save`, `self.changed.emit`, `cfg.to_dict`

##### `_AntiCopyStore.set_enabled` (`L77–L80`, 4 linhas, CC=1)
- **Assinatura:** `def set_enabled(self, enabled: bool) -> None`
- **Chamadas principais:** `bool`, `self._save`, `self.changed.emit`

#### Classe `AntiCopyDialog(QDialog)` (`L93–L309`, 217 linhas, 7 métodos)
- **Descrição:** Diálogo de configuração detalhada do Anti-Cópia + execução avulsa em vídeos prontos.

##### `AntiCopyDialog.__init__` (`L96–L109`, 14 linhas, CC=1)
- **Assinatura:** `def __init__(self, parent: QWidget | None = None) -> None`
- **Mutações de estado (`self.*`):** `self.pool` (L105), `self._cancelled` (L107)
- **Chamadas principais:** `super().__init__`, `self.setWindowTitle`, `self.setMinimumWidth`, `self.setStyleSheet`, `QThreadPool.globalInstance`, `self._build_ui`, `self._load_from_store`, `super`
- **Concorrência / Timers:** `QThreadPool.globalInstance` (L105)

##### `AntiCopyDialog._build_ui` (`L111–L194`, 84 linhas, CC=2) — **Alertas:** METODO_LONGO(84L)
- **Assinatura:** `def _build_ui(self) -> None`
- **Mutações de estado (`self.*`):** `self.cb_enabled` (L121), `self.cb_hsl` (L125), `self.cb_mirror` (L126), `self.cb_flips` (L127), `self.cb_cuts` (L128), `self.cb_overlay` (L129), `self.cb_meta` (L130), `self.overlay_edit` (L144), `self.op_slider` (L151), `self.op_lbl` (L154), `self.btn_run_now` (L167), `self.btn_cancel_now` (L169), `self.prog` (L176), `self.status_lbl` (L180)
- **Chamadas principais:** `QVBoxLayout`, `lay.setContentsMargins`, `lay.setSpacing`, `QLabel`, `hdr.setStyleSheet`, `hdr.setWordWrap`, `lay.addWidget`, `QCheckBox`, `self.cb_enabled.setStyleSheet`, `QHBoxLayout`, `ov_row.addWidget`, `QLineEdit`, `self.overlay_edit.setPlaceholderText`, `lay.addLayout`, `op_row.addWidget`, `QSlider`, `self.op_slider.setRange`, `self.op_slider.setValue`, `self.op_lbl.setFixedWidth`, `self.op_slider.valueChanged.connect`, `sep.setStyleSheet`, `QPushButton`
- **Sinais Qt conectados:** `self.op_slider.valueChanged.connect(lambda v: self.op_lbl.setText(f'{v}%'))` (L156), `self.btn_run_now.clicked.connect(self._run_standalone_batch)` (L168), `self.btn_cancel_now.clicked.connect(self._cancel_standalone)` (L171), `b_close.clicked.connect(self.reject)` (L188), `b_save.clicked.connect(self._save_and_close)` (L191)

##### `AntiCopyDialog._load_from_store` (`L196–L208`, 13 linhas, CC=1)
- **Assinatura:** `def _load_from_store(self) -> None`
- **Chamadas principais:** `get_store().get`, `self.cb_enabled.setChecked`, `self.cb_hsl.setChecked`, `self.cb_mirror.setChecked`, `self.cb_flips.setChecked`, `self.cb_cuts.setChecked`, `self.cb_overlay.setChecked`, `self.cb_meta.setChecked`, `self.overlay_edit.setText`, `max`, `self.op_slider.setValue`, `self.op_lbl.setText`, `min`, `get_store`, `int`, `round`

##### `AntiCopyDialog._collect_cfg` (`L210–L221`, 12 linhas, CC=2)
- **Assinatura:** `def _collect_cfg(self, force_enabled: bool | None = None) -> anti_copy.AntiCopyConfig`
- **Chamadas principais:** `anti_copy.AntiCopyConfig`, `self.cb_hsl.isChecked`, `self.cb_mirror.isChecked`, `self.cb_flips.isChecked`, `self.cb_cuts.isChecked`, `self.cb_overlay.isChecked`, `self.overlay_edit.text().strip`, `round`, `self.cb_meta.isChecked`, `self.cb_enabled.isChecked`, `self.overlay_edit.text`, `self.op_slider.value`

##### `AntiCopyDialog._save_and_close` (`L223–L225`, 3 linhas, CC=1)
- **Assinatura:** `def _save_and_close(self) -> None`
- **Chamadas principais:** `get_store().update`, `self.accept`, `self._collect_cfg`, `get_store`

##### `AntiCopyDialog._cancel_standalone` (`L227–L229`, 3 linhas, CC=1)
- **Assinatura:** `def _cancel_standalone(self) -> None`
- **Mutações de estado (`self.*`):** `self._cancelled` (L228)
- **Chamadas principais:** `self.status_lbl.setText`

##### `AntiCopyDialog._run_standalone_batch` (`L231–L309`, 79 linhas, CC=8)
- **Assinatura:** `def _run_standalone_batch(self) -> None`
- **Mutações de estado (`self.*`):** `self._cancelled` (L250)
- **Chamadas principais:** `QFileDialog.getOpenFileNames`, `QFileDialog.getExistingDirectory`, `self._collect_cfg`, `get_store().update`, `self.btn_run_now.setEnabled`, `self.btn_cancel_now.setEnabled`, `self.prog.setVisible`, `self.prog.setRange`, `self.prog.setValue`, `self.status_lbl.setText`, `ui_common.Worker`, `self._active_workers.append`, `w.signals.progress.connect`, `w.signals.done.connect`, `w.signals.failed.connect`, `self.pool.start`, `str`, `len`, `enumerate`, `int`, `_cleanup`, `QMessageBox.warning`
- **Desvios condicionais:** `L238: if not files`, `L245: if not out_dir`, `L286: if w in self._active_workers`, `L264: if self._cancelled`, `L278: if w is not None`
- **Sinais Qt conectados:** `w.signals.progress.connect(_prog)` (L306), `w.signals.done.connect(_done)` (L307), `w.signals.failed.connect(_fail)` (L308)
- **Concorrência / Timers:** `ui_common.Worker` (L282), `self.pool.start` (L309)
- **Blocos try/except neste escopo:** L276 (`Exception`)

#### Classe `AntiCopyControl(QWidget)` (`L312–L379`, 68 linhas, 5 métodos)
- **Descrição:** Botão compacto `🛡 Anti-Cópia` + `⚙` pronto para encaixar em qualquer ferramenta.

##### `AntiCopyControl.__init__` (`L315–L345`, 31 linhas, CC=3)
- **Assinatura:** `def __init__(self, parent: QWidget | None = None, *, compact: bool = False) -> None`
- **Mutações de estado (`self.*`):** `self._syncing` (L317), `self.btn_toggle` (L322), `self.btn_cfg` (L335)
- **Chamadas principais:** `super().__init__`, `QHBoxLayout`, `lay.setContentsMargins`, `lay.setSpacing`, `QPushButton`, `self.btn_toggle.setCheckable`, `self.btn_toggle.setMinimumHeight`, `self.btn_toggle.setToolTip`, `self.btn_toggle.toggled.connect`, `self.btn_cfg.setFixedWidth`, `self.btn_cfg.setMinimumHeight`, `self.btn_cfg.setToolTip`, `self.btn_cfg.clicked.connect`, `lay.addWidget`, `get_store().changed.connect`, `self._sync_from_store`, `super`, `get_store`
- **Sinais Qt conectados:** `self.btn_toggle.toggled.connect(self._on_toggled)` (L333), `self.btn_cfg.clicked.connect(self._open_dialog)` (L339), `get_store().changed.connect(self._sync_from_store)` (L344)

##### `AntiCopyControl._sync_from_store` (`L347–L367`, 21 linhas, CC=2)
- **Assinatura:** `def _sync_from_store(self) -> None`
- **Mutações de estado (`self.*`):** `self._syncing` (L348)
- **Chamadas principais:** `get_store().get`, `self.btn_toggle.setChecked`, `self.btn_toggle.setText`, `self.btn_toggle.setStyleSheet`, `get_store`

##### `AntiCopyControl._on_toggled` (`L369–L372`, 4 linhas, CC=2)
- **Assinatura:** `def _on_toggled(self, checked: bool) -> None`
- **Chamadas principais:** `get_store().set_enabled`, `get_store`

##### `AntiCopyControl._open_dialog` (`L374–L376`, 3 linhas, CC=1)
- **Assinatura:** `def _open_dialog(self) -> None`
- **Chamadas principais:** `AntiCopyDialog`, `dlg.exec`

##### `AntiCopyControl.get_config` (`L378–L379`, 2 linhas, CC=1)
- **Assinatura:** `def get_config(self) -> anti_copy.AntiCopyConfig`
- **Chamadas principais:** `get_store().get`, `get_store`

#### Funções de Topo do Módulo

##### `get_store` (`L86–L90`, 5 linhas, CC=2)
- **Assinatura:** `def get_store() -> _AntiCopyStore`
- **Chamadas principais:** `_AntiCopyStore`

### 5.4. `app.py` (2664 linhas | 106,133 bytes)

- **Propósito do módulo:** Editor de Reels em massa — interface gráfica (PySide6).
- **Importa módulos internos (13):** `ai_config_ui`, `anti_copy`, `anti_copy_ui`, `batch_ui`, `core`, `emojis`, `flow_ui`, `poster_ui`, `profile_dialog`, `projeto`, `scene_splitter_ui`, `swap_video_ui`, `ui_common (ACCENT, APP_NAME, BORDER, DEFAULTS, FAINT, LIME, MUTED, PINK)`
- **Importa externos/stdlib (10):** `PySide6.QtCore (QEvent, QFileSystemWatcher, QPoint, QPointF, QRect, QRectF, QSize, Qt)`, `PySide6.QtGui (QAction, QColor, QFont, QIcon, QImage, QKeySequence, QPainter, QPen)`, `PySide6.QtWidgets (QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox, QFileDialog)`, `__future__ (annotations)`, `copy`, `numpy`, `os`, `pathlib (Path)`, `sys`, `time`
- **Importado por (0):** Nenhum (ponto de entrada / folha)
- **Constantes de módulo:** `PAIRING` (L84), `_PROJECT_CORE_KEYS` (L542)
- **Resumo de estrutura:** 4 classe(s), 4 função(ões) de topo, 12 bloco(s) `except` (11 genéricos, 2 silenciosos).
- **Diagnóstico do arquivo:** Arquivo monolítico (2664 linhas): recomenda-se fatiar em submódulos por responsabilidade. | 2 `except` silencioso(s) (L1396, L1996): adicionar logging estruturado ou tratamento específico.

#### Mapa de Tratamento de Exceções (`try/except`)
- `L128–L129`: `Exception` *(genérico)* — contexto: `text, layouts = core.read_phrase(frame, ts)`
- `L1237–L1238`: `OSError` — contexto: `return (st.st_mtime_ns, st.st_size)`
- `L1304–L1306`: `Exception` *(genérico)* — contexto: `jobs, raw, info = projeto.carregar(proj_path)`
- `L1343–L1344`: `Exception` *(genérico)* — contexto: `li.setIcon(thumb_icon(bgr))`
- `L1396–L1397`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `self.set_active_profile(_profiles.load_profile(pid))`
- `L1419–L1420`: `Exception` *(genérico)* — contexto: `info = core.probe(item.job.reel)`
- `L1426–L1427`: `Exception` *(genérico)* — contexto: `icon = thumb_icon(frame)`
- `L1462–L1464`: `Exception` *(genérico)* — contexto: `projeto.salvar(path, jobs, extras=extras, info=save_info)`
- `L1565–L1567`: `Exception` *(genérico)* — contexto: `return Main._analyze(item), True`
- `L1601–L1602`: `Exception` *(genérico)* — contexto: `li.setIcon(thumb_icon(bgr))`
- `L1996–L1997`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `self.refresh_reel_row(item)`
- `L2014–L2015`: `Exception` *(genérico)* — contexto: `self.photo_thumb.setPixmap(QPixmap.fromImage(to_qimage(thumb)))`

#### Classe `FrameView(QFrame)` (`L137–L363`, 227 linhas, 11 métodos)
- **Descrição:** Mostra um quadro do vídeo. No original permite marcar áreas da frase e usar conta-gotas.

##### `FrameView.__init__` (`L144–L160`, 17 linhas, CC=1)
- **Assinatura:** `def __init__(self, title: str, editable: bool = False, parent: QWidget | None = None) -> None`
- **Mutações de estado (`self.*`):** `self.title` (L147), `self.editable` (L148), `self.whole_mode` (L153), `self.fix_mode` (L154), `self.picking` (L155)
- **Chamadas principais:** `super().__init__`, `self.setObjectName`, `self.setMinimumSize`, `self.setSizePolicy`, `self.setMouseTracking`, `super`

##### `FrameView.set_frame` (`L162–L165`, 4 linhas, CC=2)
- **Assinatura:** `def set_frame(self, frame: np.ndarray | None) -> None`
- **Mutações de estado (`self.*`):** `self.frame` (L163), `self.img` (L164)
- **Chamadas principais:** `self.update`, `to_qimage`

##### `FrameView._rect` (`L167–L177`, 11 linhas, CC=3)
- **Assinatura:** `def _rect(self) -> QRectF`
- **Chamadas principais:** `max`, `min`, `QRectF`, `self.img.isNull`, `self.img.width`, `self.img.height`, `self.width`, `self.height`

##### `FrameView._to_video` (`L179–L185`, 7 linhas, CC=3)
- **Assinatura:** `def _to_video(self, pt: QPoint) -> tuple[int, int]`
- **Chamadas principais:** `self._rect`, `min`, `r.isEmpty`, `max`, `int`, `round`, `r.width`, `r.height`, `pt.x`, `r.x`, `pt.y`, `r.y`, `self.img.width`, `self.img.height`

##### `FrameView.paintEvent` (`L187–L256`, 70 linhas, CC=19) — **Alertas:** ALTA_COMPLEXIDADE(CC=19), SEM_DOCSTRING
- **Assinatura:** `def paintEvent(self, event) -> None`
- **Chamadas principais:** `super().paintEvent`, `QPainter`, `p.setRenderHint`, `p.font`, `f.setBold`, `p.setFont`, `p.setPen`, `p.drawText`, `self._rect`, `p.drawImage`, `small.setPointSizeF`, `QColor`, `QRect`, `self.img.isNull`, `r.width`, `max`, `r.height`, `QRectF(self.drag_start, self.drag_now).normalized().intersected`, `p.setBrush`, `p.drawRect`, `super`, `self.rect`
- **Desvios condicionais:** `L200: if self.img is None or self.img.isNull()`, `L214: if self.editable and self.boxes`, `L229: if self.editable and self.hints`, `L247: if self.editable and self.fix_mode`, `L252: if self.drag_start is not None and self.drag_now is not No`, `L225: if fix`

##### `FrameView._hit` (`L258–L264`, 7 linhas, CC=4)
- **Assinatura:** `def _hit(self, pt: QPoint) -> int`
- **Chamadas principais:** `self._to_video`, `range`, `len`

##### `FrameView._hit_hint` (`L266–L277`, 12 linhas, CC=6)
- **Assinatura:** `def _hit_hint(self, pt: QPoint) -> int`
- **Chamadas principais:** `self._rect`, `self._to_video`, `int`, `range`, `r.isEmpty`, `max`, `len`, `self.img.height`, `r.height`
- **Desvios condicionais:** `L268: if r.isEmpty() or self.img is None`, `L275: if x0 <= vx <= x1 and y0 - lab_h <= vy <= y1`

##### `FrameView.accept_hint` (`L279–L284`, 6 linhas, CC=1)
- **Assinatura:** `def accept_hint(self, idx: int) -> None`
- **Chamadas principais:** `self.hints.pop`, `self.boxes.append`, `self.hintsChanged.emit`, `self.boxesChanged.emit`, `self.update`

##### `FrameView.mousePressEvent` (`L286–L324`, 39 linhas, CC=15) — **Alertas:** ALTA_COMPLEXIDADE(CC=15), SEM_DOCSTRING
- **Assinatura:** `def mousePressEvent(self, event) -> None`
- **Mutações de estado (`self.*`):** `self.drag_start` (L323), `self.drag_now` (L324), `self.picking` (L296)
- **Chamadas principais:** `event.position().toPoint`, `event.button`, `self._hit_hint`, `self._hit`, `self._rect().contains`, `event.position`, `self._to_video`, `min`, `self.setCursor`, `self.colorPicked.emit`, `self.update`, `self.hints.pop`, `self.hintsChanged.emit`, `self.boxes.pop`, `self.boxesChanged.emit`, `self.accept_hint`, `max`, `int`, `self._rect`
- **Desvios condicionais:** `L287: if not self.editable or self.img is None`, `L290: if self.picking and event.button() == Qt.MouseButton.LeftB`, `L302: if event.button() == Qt.MouseButton.RightButton`, `L316: if event.button() == Qt.MouseButton.LeftButton`, `L322: if event.button() == Qt.MouseButton.LeftButton and self._r`, `L291: if self._rect().contains(pt) and self.frame is not None`, `L304: if h != -1`, `L310: if idx != -1`, `L318: if h != -1`

##### `FrameView.mouseMoveEvent` (`L326–L339`, 14 linhas, CC=7)
- **Assinatura:** `def mouseMoveEvent(self, event) -> None`
- **Mutações de estado (`self.*`):** `self.drag_now` (L329)
- **Chamadas principais:** `event.position().toPoint`, `self.update`, `self.setCursor`, `event.position`, `self._hit_hint`, `self._hit`, `self._rect().contains`, `self._rect`
- **Desvios condicionais:** `L328: if self.drag_start is not None`, `L332: if not self.editable`, `L334: if self.picking`, `L336: if self._hit_hint(pt) != -1 or self._hit(pt) != -1`

##### `FrameView.mouseReleaseEvent` (`L341–L363`, 23 linhas, CC=15) — **Alertas:** ALTA_COMPLEXIDADE(CC=15)
- **Assinatura:** `def mouseReleaseEvent(self, event) -> None`
- **Mutações de estado (`self.*`):** `self.drag_start` (L346), `self.drag_now` (L347), `self.hints` (L358), `self.boxes` (L354)
- **Chamadas principais:** `self._to_video`, `self.update`, `event.position().toPoint`, `min`, `max`, `self.boxesChanged.emit`, `event.button`, `abs`, `self.boxes.append`, `event.position`, `core.is_fix_box`, `core.inside_image`
- **Desvios condicionais:** `L342: if self.drag_start is None or event.button() != Qt.MouseBu`, `L350: if abs(x1 - x0) >= 10 and abs(y1 - y0) >= 10`, `L351: if self.fix_mode`

#### Classe `ResultView(FrameView)` (`L366–L539`, 174 linhas, 10 métodos)
- **Descrição:** Prévia do resultado com arrastar para mover e redimensionar textos e imagens.

##### `ResultView.__init__` (`L375–L384`, 10 linhas, CC=1)
- **Assinatura:** `def __init__(self, title: str, parent: QWidget | None = None) -> None`
- **Chamadas principais:** `super().__init__`, `super`

##### `ResultView.set_overlays` (`L386–L390`, 5 linhas, CC=2)
- **Assinatura:** `def set_overlays(self, overlays: list[dict]) -> None`
- **Mutações de estado (`self.*`):** `self.overlays` (L387), `self._hover_idx` (L389)
- **Chamadas principais:** `self.update`, `len`

##### `ResultView._to_widget_rect` (`L392–L399`, 8 linhas, CC=3)
- **Assinatura:** `def _to_widget_rect(self, vrect: tuple[int, int, int, int]) -> QRectF`
- **Chamadas principais:** `self._rect`, `QRectF`, `r.isEmpty`, `r.width`, `max`, `r.height`, `self.img.width`, `self.img.height`, `r.x`, `r.y`

##### `ResultView._handle_rect` (`L401–L403`, 3 linhas, CC=1)
- **Assinatura:** `def _handle_rect(self, wrect: QRectF) -> QRectF`
- **Chamadas principais:** `QRectF`, `wrect.right`, `wrect.bottom`

##### `ResultView._hit_overlay` (`L405–L414`, 10 linhas, CC=4)
- **Assinatura:** `def _hit_overlay(self, pt: QPoint) -> tuple[int, str]`
- **Chamadas principais:** `QPointF`, `range`, `self._to_widget_rect`, `self._handle_rect(wr).adjusted`, `hr.contains`, `wr.contains`, `len`, `self._handle_rect`

##### `ResultView.paintEvent` (`L416–L437`, 22 linhas, CC=9)
- **Assinatura:** `def paintEvent(self, event) -> None`
- **Chamadas principais:** `super().paintEvent`, `QPainter`, `p.setRenderHint`, `self.img.isNull`, `len`, `self._to_widget_rect`, `QColor`, `fill.setAlpha`, `p.setPen`, `p.setBrush`, `p.drawRoundedRect`, `self._handle_rect`, `super`, `QPen`
- **Desvios condicionais:** `L418: if self.img is None or self.img.isNull()`, `L423: if 0 <= active < len(self.overlays)`

##### `ResultView.mousePressEvent` (`L439–L468`, 30 linhas, CC=10) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def mousePressEvent(self, event) -> None`
- **Mutações de estado (`self.*`):** `self._drag_idx` (L460), `self._drag_mode` (L461), `self._drag_start_v` (L462), `self._drag_orig_rect` (L463), `self._drag_cur_rect` (L464), `self._last_live_emit` (L465)
- **Chamadas principais:** `event.position().toPoint`, `self.img.isNull`, `self._rect().contains`, `self._hit_overlay`, `self._to_video`, `QMenu`, `menu.addAction`, `menu.exec`, `event.button`, `event.position`, `self.mapToGlobal`, `tuple`, `self.dragStarted.emit`, `self.update`, `self._rect`, `self.addTextRequested.emit`, `self.removeTextRequested.emit`, `self.resetImageRequested.emit`
- **Desvios condicionais:** `L440: if self.img is None or self.img.isNull()`, `L443: if event.button() == Qt.MouseButton.RightButton and self._`, `L457: if event.button() == Qt.MouseButton.LeftButton`, `L448: if idx >= 0`, `L459: if idx >= 0`, `L450: if ov['kind'] == 'text'`, `L452: if ov['kind'] == 'image'`

##### `ResultView._compute_drag_rect` (`L470–L499`, 30 linhas, CC=3)
- **Assinatura:** `def _compute_drag_rect(self, pt: QPoint) -> tuple[int, int, int, int]`
- **Chamadas principais:** `self._to_video`, `max`, `self.img.width`, `self.img.height`, `float`, `min`, `int`, `round`

##### `ResultView.mouseMoveEvent` (`L501–L525`, 25 linhas, CC=8) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def mouseMoveEvent(self, event) -> None`
- **Mutações de estado (`self.*`):** `self._drag_cur_rect` (L506), `self._hover_idx` (L518), `self._last_live_emit` (L509)
- **Chamadas principais:** `event.position().toPoint`, `self._hit_overlay`, `self.img.isNull`, `self._compute_drag_rect`, `time.monotonic`, `self.update`, `self.setCursor`, `event.position`, `self.itemTransformed.emit`
- **Desvios condicionais:** `L502: if self.img is None or self.img.isNull()`, `L505: if self._drag_idx >= 0`, `L517: if idx != self._hover_idx`, `L520: if mode == 'resize'`, `L508: if now - self._last_live_emit >= 0.08`, `L522: if mode == 'move'`

##### `ResultView.mouseReleaseEvent` (`L527–L539`, 13 linhas, CC=4)
- **Assinatura:** `def mouseReleaseEvent(self, event) -> None`
- **Mutações de estado (`self.*`):** `self._drag_idx` (L535), `self._drag_mode` (L536)
- **Chamadas principais:** `event.position().toPoint`, `self._compute_drag_rect`, `self.update`, `self.itemTransformed.emit`, `event.button`, `event.position`

#### Classe `ReelItem` (`L545–L555`, 11 linhas, 1 métodos)

##### `ReelItem.__init__` (`L546–L555`, 10 linhas, CC=1)
- **Assinatura:** `def __init__(self, path: str) -> None`
- **Mutações de estado (`self.*`):** `self.job` (L547), `self.manual_photo` (L548), `self.status` (L549), `self.ready` (L550), `self.revisado` (L551), `self.notas` (L552)
- **Chamadas principais:** `core.Job`, `QIcon`

#### Classe `Main(QMainWindow)` (`L565–L2644`, 2080 linhas, 101 métodos)

##### `Main.__init__` (`L566–L1078`, 513 linhas, CC=6) — **Alertas:** METODO_LONGO(513L)
- **Assinatura:** `def __init__(self) -> None`
- **Mutações de estado (`self.*`):** `self.cfg` (L568), `self.pool` (L569), `self.preview_id` (L574), `self.preview_busy` (L575), `self.preview_again` (L576), `self.exporting` (L577), `self.cancel_flag` (L578), `self.loading_ui` (L579), `self.project_dirty` (L583), `self._project_load_id` (L584), `self._ignore_watch_until` (L586), `self._watcher` (L587), `self._reload_timer` (L590), `self.stack` (L615), `self.pairing` (L639), `self.reel_filter` (L682), `self.reel_list` (L690), `self.photo_list` (L718), `self.view_orig` (L745), `self.view_res` (L748)
- **Chamadas principais:** `super().__init__`, `load_config`, `QThreadPool.globalInstance`, `set`, `QFileSystemWatcher`, `self._watcher.fileChanged.connect`, `self._watcher.directoryChanged.connect`, `QTimer`, `self._reload_timer.setSingleShot`, `self._reload_timer.setInterval`, `self._reload_timer.timeout.connect`, `self.setWindowTitle`, `self.setAcceptDrops`, `self._build_menubar`, `self.setMinimumSize`, `QApplication.primaryScreen`, `QWidget`, `central.setObjectName`, `self.setCentralWidget`, `QHBoxLayout`, `root.setContentsMargins`, `root.setSpacing`
- **Desvios condicionais:** `L600: if screen is not None`
- **Sinais Qt conectados:** `self._watcher.fileChanged.connect(self._on_watched_change)` (L588), `self._watcher.directoryChanged.connect(self._on_watched_change)` (L589), `self._reload_timer.timeout.connect(self._reload_watched_project)` (L593), `self.pairing.currentIndexChanged.connect(self.on_pairing)` (L644), `btn_add_r.clicked.connect(self.add_reels_dialog)` (L671), `btn_clr_r.clicked.connect(self.clear_reels)` (L673), `btn_del_r.clicked.connect(self.remove_current_reel)` (L676), `self.reel_filter.currentIndexChanged.connect(self.apply_reel_filter)` (L687), `self.reel_list.currentRowChanged.connect(self.on_select_reel)` (L694), `self.reel_list.customContextMenuRequested.connect(self._reel_menu)` (L696), `btn_add_p.clicked.connect(self.add_photos_dialog)` (L707), `btn_clr_p.clicked.connect(self.clear_photos)` (L709), `btn_del_p.clicked.connect(self.remove_current_photo)` (L712), `self.photo_list.itemDoubleClicked.connect(self.use_photo_on_current)` (L723), `self.photo_list.customContextMenuRequested.connect(self._photo_menu)` (L725)
- **Concorrência / Timers:** `QThreadPool.globalInstance` (L569), `QTimer` (L590)

##### `Main.set_active_profile` (`L1080–L1093`, 14 linhas, CC=4)
- **Assinatura:** `def set_active_profile(self, prof) -> None`
- **Chamadas principais:** `self.batch_page.set_profile`, `self.profile_page.set_profile`, `self.ai_config_page.set_profile`, `self.poster_page.set_profile`, `self.swap_video_page.set_profile`, `self.scene_splitter_page.set_profile`, `self.flow_page.set_profile`, `hasattr`, `self.sb_profile_lbl.setText`

##### `Main._build_sidebar` (`L1095–L1189`, 95 linhas, CC=2) — **Alertas:** METODO_LONGO(95L)
- **Assinatura:** `def _build_sidebar(self) -> QFrame`
- **Mutações de estado (`self.*`):** `self.sb_profile_lbl` (L1121), `self._nav_group` (L1130), `self.out_btn` (L1155), `self.clean_cb` (L1167), `self.clean_hint` (L1171)
- **Chamadas principais:** `QFrame`, `sb.setObjectName`, `sb.setFixedWidth`, `QVBoxLayout`, `lay.setContentsMargins`, `lay.setSpacing`, `QHBoxLayout`, `QLabel`, `logo.setFixedSize`, `logo.setAlignment`, `logo.setStyleSheet`, `brand_txt.setSpacing`, `b1.setObjectName`, `b2.setObjectName`, `brand_txt.addWidget`, `brand_row.addWidget`, `brand_row.addLayout`, `brand_row.addStretch`, `lay.addLayout`, `self.sb_profile_lbl.setStyleSheet`, `self.sb_profile_lbl.setWordWrap`, `lay.addWidget`
- **Sinais Qt conectados:** `self.out_btn.clicked.connect(self.choose_output)` (L1156), `btn_open_out.clicked.connect(self.open_output)` (L1159), `self.clean_cb.toggled.connect(self._on_clean_toggled)` (L1170), `b.clicked.connect(lambda _=False, i=idx: self.stack.setCurrentIndex(i))` (L1147)

##### `Main._build_menubar` (`L1191–L1216`, 26 linhas, CC=1)
- **Assinatura:** `def _build_menubar(self) -> None`
- **Chamadas principais:** `self.menuBar`, `mb.setStyleSheet`, `mb.addMenu`, `QAction`, `act_open.setShortcut`, `act_open.triggered.connect`, `m_arq.addAction`, `act_save.setShortcut`, `act_save.triggered.connect`, `act_save_as.setShortcut`, `act_save_as.triggered.connect`, `QKeySequence`
- **Sinais Qt conectados:** `act_open.triggered.connect(self.import_project_dialog)` (L1205), `act_save.triggered.connect(self.export_project)` (L1210), `act_save_as.triggered.connect(self.export_project_as)` (L1215)

##### `Main._update_window_title` (`L1218–L1223`, 6 linhas, CC=3)
- **Assinatura:** `def _update_window_title(self) -> None`
- **Chamadas principais:** `self.setWindowTitle`

##### `Main._mark_dirty` (`L1225–L1230`, 6 linhas, CC=3)
- **Assinatura:** `def _mark_dirty(self) -> None`
- **Mutações de estado (`self.*`):** `self.project_dirty` (L1229)
- **Chamadas principais:** `self._update_window_title`

##### `Main._file_sig` (`L1233–L1238`, 6 linhas, CC=2)
- **Assinatura:** `def _file_sig(path: Path) -> tuple[int, int] | None`
- **Chamadas principais:** `path.stat`
- **Blocos try/except neste escopo:** L1237 (`OSError`)

##### `Main._watch_project` (`L1240–L1254`, 15 linhas, CC=6)
- **Assinatura:** `def _watch_project(self, path: Path | None) -> None`
- **Mutações de estado (`self.*`):** `self._project_sig` (L1252)
- **Chamadas principais:** `self._watcher.files`, `self._watcher.directories`, `self._watcher.removePaths`, `path.parent.exists`, `path.exists`, `self._file_sig`, `self._watcher.addPath`, `str`
- **Desvios condicionais:** `L1242: if files`, `L1245: if dirs`, `L1247: if path is not None`, `L1248: if path.parent.exists()`, `L1250: if path.exists()`

##### `Main._on_watched_change` (`L1256–L1259`, 4 linhas, CC=3)
- **Assinatura:** `def _on_watched_change(self, _changed_path: str) -> None`
- **Chamadas principais:** `self._reload_timer.start`, `time.monotonic`

##### `Main._reload_watched_project` (`L1261–L1285`, 25 linhas, CC=8)
- **Assinatura:** `def _reload_watched_project(self) -> None`
- **Mutações de estado (`self.*`):** `self._project_sig` (L1273)
- **Chamadas principais:** `self._file_sig`, `self.import_project`, `path.exists`, `str`, `self._watcher.files`, `self._watcher.addPath`, `QMessageBox.question`, `time.monotonic`
- **Desvios condicionais:** `L1262: if self.project_path is None or time.monotonic() < self._i`, `L1265: if not path.exists()`, `L1268: if str(path) not in self._watcher.files()`, `L1271: if new_sig == self._project_sig`, `L1274: if self.project_dirty`, `L1283: if ans != QMessageBox.StandardButton.Yes`

##### `Main.import_project_dialog` (`L1287–L1296`, 10 linhas, CC=3)
- **Assinatura:** `def import_project_dialog(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileName`, `str`, `self.import_project`, `Path.cwd`

##### `Main.import_project` (`L1298–L1411`, 114 linhas, CC=32) — **Alertas:** METODO_LONGO(114L), ALTA_COMPLEXIDADE(CC=32), EXCEPT_SILENCIOSO(1), SEM_DOCSTRING
- **Assinatura:** `def import_project(self, path: str | Path, from_reload: bool = False) -> bool`
- **Mutações de estado (`self.*`):** `self.photo_cache` (L1319), `self.loading_ui` (L1321), `self.project_path` (L1370), `self.project_info` (L1371), `self.project_dirty` (L1372), `self.cur` (L1327)
- **Chamadas principais:** `Path(path).resolve`, `set`, `self._update_window_title`, `self._watch_project`, `self.apply_reel_filter`, `isinstance`, `self.update_summary`, `len`, `projeto.carregar`, `self.items.clear`, `self.reel_list.clear`, `self.photos.clear`, `self.photo_list.clear`, `self.view_orig.set_frame`, `self.view_res.set_frame`, `zip`, `dict`, `enumerate`, `self.reel_list.setCurrentRow`, `self.on_select_reel`, `self.settings_box.setEnabled`, `info.get`
- **Desvios condicionais:** `L1299: if self.exporting`, `L1378: if prev_name is not None`, `L1383: if self.items`, `L1389: if isinstance(info.get('batch'), dict)`, `L1407: if from_reload`, `L1316: if j.photo and j.photo not in seen_photos`, `L1392: if pid`, `L1399: if not self.items and self.batch_page.items or info.get('a`, `L1358: if it.notas`, `L1380: if Path(it.job.reel).name == prev_name`
- **Blocos try/except neste escopo:** L1304 (`Exception`), L1343 (`Exception`), L1396 (`Exception` [SILENCIOSO])

##### `Main._load_project_thumb` (`L1414–L1428`, 15 linhas, CC=5)
- **Assinatura:** `def _load_project_thumb(item: ReelItem) -> tuple[core.VideoInfo | None, QIcon | None]`
- **Chamadas principais:** `core.read_frame`, `core.probe`, `max`, `thumb_icon`
- **Blocos try/except neste escopo:** L1419 (`Exception`), L1426 (`Exception`)

##### `Main._on_project_thumb` (`L1430–L1438`, 9 linhas, CC=6)
- **Assinatura:** `def _on_project_thumb(self, item: ReelItem, result, load_id: int) -> None`
- **Chamadas principais:** `self.refresh_reel_row`
- **Desvios condicionais:** `L1431: if load_id != self._project_load_id or item not in self.it`, `L1434: if info is not None and item.job.info is None`, `L1436: if icon is not None`

##### `Main._save_project_to` (`L1440–L1473`, 34 linhas, CC=8)
- **Assinatura:** `def _save_project_to(self, path: Path) -> bool`
- **Mutações de estado (`self.*`):** `self.project_info` (L1465), `self.project_path` (L1466), `self.project_dirty` (L1467), `self._ignore_watch_until` (L1460)
- **Chamadas principais:** `dict`, `self.stack.currentIndex`, `self.batch_page.export_state`, `path.resolve`, `self._update_window_title`, `self._watch_project`, `len`, `self.status.setText`, `self.batch_page.fold_lbl.setText`, `path.with_suffix`, `it.notas.strip`, `extras.append`, `projeto.salvar`, `ex.pop`, `time.monotonic`, `QMessageBox.warning`
- **Desvios condicionais:** `L1441: if not path.suffix`, `L1447: if it.revisado`, `L1451: if it.notas.strip()`
- **Blocos try/except neste escopo:** L1462 (`Exception`)

##### `Main.export_project` (`L1475–L1479`, 5 linhas, CC=2)
- **Assinatura:** `def export_project(self) -> None`
- **Chamadas principais:** `self._save_project_to`, `self.export_project_as`

##### `Main.export_project_as` (`L1481–L1490`, 10 linhas, CC=3)
- **Assinatura:** `def export_project_as(self) -> None`
- **Chamadas principais:** `QFileDialog.getSaveFileName`, `str`, `self._save_project_to`, `Path`, `Path.cwd`

##### `Main.dragEnterEvent` (`L1492–L1494`, 3 linhas, CC=2)
- **Assinatura:** `def dragEnterEvent(self, event) -> None`
- **Chamadas principais:** `event.mimeData().hasUrls`, `event.acceptProposedAction`, `event.mimeData`

##### `Main.dropEvent` (`L1496–L1506`, 11 linhas, CC=6)
- **Assinatura:** `def dropEvent(self, event) -> None`
- **Chamadas principais:** `event.mimeData().urls`, `self.add_paths`, `Path`, `p.is_dir`, `event.mimeData`, `url.toLocalFile`, `sorted`, `p.is_file`, `p.iterdir`, `child.is_file`, `paths.append`, `str`
- **Desvios condicionais:** `L1500: if p.is_dir()`, `L1504: if p.is_file()`, `L1502: if child.is_file()`

##### `Main.add_paths` (`L1508–L1518`, 11 linhas, CC=10)
- **Assinatura:** `def add_paths(self, paths: list[str]) -> None`
- **Chamadas principais:** `self.import_project`, `self.add_reels`, `self.add_photos`, `Path(p).suffix.lower`, `Path`
- **Desvios condicionais:** `L1510: if projs`, `L1515: if videos`, `L1517: if images`

##### `Main.add_reels_dialog` (`L1520–L1526`, 7 linhas, CC=2)
- **Assinatura:** `def add_reels_dialog(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileNames`, `str`, `self.add_reels`, `Path.home`

##### `Main.add_photos_dialog` (`L1528–L1534`, 7 linhas, CC=2)
- **Assinatura:** `def add_photos_dialog(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileNames`, `str`, `self.add_photos`, `Path.home`

##### `Main.add_reels` (`L1536–L1546`, 11 linhas, CC=4)
- **Assinatura:** `def add_reels(self, paths: list[str]) -> None`
- **Chamadas principais:** `len`, `self.assign_photos`, `ReelItem`, `self.items.append`, `QListWidgetItem`, `self.reel_list.addItem`, `self.start`, `self.reel_list.setCurrentRow`, `self._reel_text`, `self.reel_list.currentRow`, `self.on_analyzed`

##### `Main.start` (`L1548–L1556`, 9 linhas, CC=4)
- **Assinatura:** `def start(self, fn, *args, on_done = None, on_failed = None, on_progress = None) -> Worker`
- **Chamadas principais:** `Worker`, `self._workers.add`, `w.signals.done.connect`, `w.signals.failed.connect`, `self.pool.start`, `w.signals.progress.connect`, `self._workers.discard`, `on_failed or self.on_worker_failed`, `on_done`
- **Sinais Qt conectados:** `w.signals.done.connect(lambda res: (self._workers.discard(w), on_done and on_d)` (L1551), `w.signals.failed.connect(lambda err: (self._workers.discard(w), (on_failed or se)` (L1552), `w.signals.progress.connect(on_progress)` (L1554)
- **Concorrência / Timers:** `Worker` (L1549), `self.pool.start` (L1555)

##### `Main.on_worker_failed` (`L1558–L1559`, 2 linhas, CC=1)
- **Assinatura:** `def on_worker_failed(self, err: str) -> None`
- **Chamadas principais:** `self.status.setText`

##### `Main.analyze` (`L1562–L1567`, 6 linhas, CC=2)
- **Assinatura:** `def analyze(item: ReelItem) -> tuple[ReelItem, bool]`
- **Chamadas principais:** `Main._analyze`
- **Blocos try/except neste escopo:** L1565 (`Exception`)

##### `Main._analyze` (`L1570–L1580`, 11 linhas, CC=2)
- **Assinatura:** `def _analyze(item: ReelItem) -> ReelItem`
- **Chamadas principais:** `core.probe`, `core.detect_cut`, `core.read_frame`, `max`, `core.auto_text_boxes`, `_read_phrase_into`, `core.drop_wordless_boxes`, `thumb_icon`

##### `Main.on_analyzed` (`L1582–L1590`, 9 linhas, CC=3)
- **Assinatura:** `def on_analyzed(self, item: ReelItem, result) -> None`
- **Chamadas principais:** `self.refresh_reel_row`, `self.update_summary`, `self._box_status`, `self.load_current`

##### `Main.add_photos` (`L1592–L1606`, 15 linhas, CC=4)
- **Assinatura:** `def add_photos(self, paths: list[str]) -> None`
- **Chamadas principais:** `self.assign_photos`, `self.photos.append`, `QListWidgetItem`, `li.setToolTip`, `self.photo_list.addItem`, `self.load_current`, `core.load_photo`, `li.setIcon`, `Path`, `thumb_icon`, `li.setText`
- **Blocos try/except neste escopo:** L1601 (`Exception`)

##### `Main.clear_reels` (`L1608–L1618`, 11 linhas, CC=2)
- **Assinatura:** `def clear_reels(self) -> None`
- **Mutações de estado (`self.*`):** `self.cur` (L1613)
- **Chamadas principais:** `self.items.clear`, `self.reel_list.clear`, `self.view_orig.set_frame`, `self.view_res.set_frame`, `self.settings_box.setEnabled`, `self.update_summary`

##### `Main._reel_menu` (`L1620–L1629`, 10 linhas, CC=4)
- **Assinatura:** `def _reel_menu(self, pos) -> None`
- **Chamadas principais:** `self.reel_list.itemAt`, `QMenu`, `len`, `menu.addAction`, `menu.exec`, `li.isSelected`, `self.reel_list.setCurrentItem`, `self.reel_list.selectedItems`, `self.reel_list.viewport().mapToGlobal`, `self.reel_list.viewport`

##### `Main._photo_menu` (`L1631–L1641`, 11 linhas, CC=4)
- **Assinatura:** `def _photo_menu(self, pos) -> None`
- **Chamadas principais:** `self.photo_list.itemAt`, `QMenu`, `menu.addAction`, `len`, `menu.exec`, `li.isSelected`, `self.photo_list.setCurrentItem`, `self.photo_list.selectedItems`, `self.photo_list.viewport().mapToGlobal`, `self.use_photo_on_current`, `self.photo_list.viewport`

##### `Main._picked_rows` (`L1644–L1648`, 5 linhas, CC=4)
- **Assinatura:** `def _picked_rows(lw: QListWidget) -> list[int]`
- **Chamadas principais:** `sorted`, `lw.row`, `lw.currentRow`, `lw.selectedItems`

##### `Main.eventFilter` (`L1650–L1658`, 9 linhas, CC=5)
- **Assinatura:** `def eventFilter(self, obj, ev) -> bool`
- **Chamadas principais:** `super().eventFilter`, `ev.type`, `ev.key`, `self.remove_current_reel`, `self.remove_current_photo`, `super`

##### `Main.remove_current_reel` (`L1660–L1681`, 22 linhas, CC=7)
- **Assinatura:** `def remove_current_reel(self) -> None`
- **Docstring:** Remove os Reels selecionados da lista (os arquivos não são apagados).
- **Chamadas principais:** `self.reel_list.blockSignals`, `reversed`, `min`, `self.reel_list.clearSelection`, `self.reel_list.setCurrentRow`, `self.on_select_reel`, `self.assign_photos`, `self.update_summary`, `self.status.setText`, `self.items.pop`, `self.reel_list.takeItem`, `self.clear_reels`, `self._picked_rows`, `len`
- **Desvios condicionais:** `L1662: if self.exporting`, `L1665: if not rows`, `L1673: if not self.items`

##### `Main.remove_current_photo` (`L1683–L1708`, 26 linhas, CC=12) — **Alertas:** ALTA_COMPLEXIDADE(CC=12)
- **Assinatura:** `def remove_current_photo(self) -> None`
- **Docstring:** Remove as fotos selecionadas da lista (os arquivos não são apagados).
- **Chamadas principais:** `set`, `reversed`, `self.photo_list.clearSelection`, `self.assign_photos`, `self.update_summary`, `self.status.setText`, `gone.add`, `self.photo_list.takeItem`, `self.photo_list.setCurrentRow`, `self.load_current`, `self._picked_rows`, `self.photos.pop`, `self.photo_cache.pop`, `min`, `len`
- **Desvios condicionais:** `L1685: if self.exporting`, `L1688: if not rows`, `L1703: if self.photos`, `L1706: if self.cur is not None`, `L1696: if p not in self.photos`, `L1699: if it.job.photo in gone`

##### `Main.clear_photos` (`L1710–L1720`, 11 linhas, CC=4)
- **Assinatura:** `def clear_photos(self) -> None`
- **Chamadas principais:** `self.photos.clear`, `self.photo_list.clear`, `self.assign_photos`, `self.load_current`

##### `Main.assign_photos` (`L1722–L1737`, 16 linhas, CC=10)
- **Assinatura:** `def assign_photos(self) -> None`
- **Chamadas principais:** `self.update_summary`, `self.pairing.currentData`, `self.refresh_reel_row`, `core.pair_photos`
- **Desvios condicionais:** `L1725: if not self.photos`, `L1728: if mode == 'todas'`

##### `Main._setup_shortcuts` (`L1739–L1749`, 11 linhas, CC=2)
- **Assinatura:** `def _setup_shortcuts(self) -> None`
- **Chamadas principais:** `QShortcut`, `sc.setContext`, `sc.activated.connect`, `QKeySequence`, `self.step_reel`
- **Sinais Qt conectados:** `sc.activated.connect(fn)` (L1749)

##### `Main._matches_filter` (`L1751–L1766`, 16 linhas, CC=9)
- **Assinatura:** `def _matches_filter(self, item: ReelItem) -> bool`
- **Chamadas principais:** `self.reel_filter.currentData`, `t.text.strip`, `t.phrase.strip`
- **Desvios condicionais:** `L1753: if flt == 'todos'`, `L1755: if flt == 'nao_revisados'`, `L1757: if flt == 'revisados'`, `L1759: if flt == 'sem_frase'`, `L1761: if t.mode == 'none'`, `L1763: if t.mode == 'write'`

##### `Main.apply_reel_filter` (`L1768–L1782`, 15 linhas, CC=9)
- **Assinatura:** `def apply_reel_filter(self) -> None`
- **Chamadas principais:** `self.reel_list.currentRow`, `enumerate`, `self.reel_list.item`, `li.setHidden`, `len`, `self._matches_filter`, `cur_li.isHidden`, `self.reel_list.setCurrentRow`
- **Desvios condicionais:** `L1779: if 0 <= cur_row < len(self.items)`, `L1773: if li is None`, `L1777: if not hide and first_visible < 0`, `L1781: if cur_li is not None and cur_li.isHidden() and (first_vis`

##### `Main._visible_rows` (`L1784–L1788`, 5 linhas, CC=4)
- **Assinatura:** `def _visible_rows(self) -> list[int]`
- **Chamadas principais:** `range`, `len`, `self.reel_list.item`, `self.reel_list.item(i).isHidden`

##### `Main.step_reel` (`L1790–L1804`, 15 linhas, CC=9)
- **Assinatura:** `def step_reel(self, delta: int) -> None`
- **Chamadas principais:** `self._visible_rows`, `self.reel_list.currentRow`, `self.reel_list.setCurrentRow`, `visible.index`, `len`, `next`, `reversed`
- **Desvios condicionais:** `L1792: if not visible`, `L1795: if cur_row in visible`, `L1797: if 0 <= pos < len(visible)`, `L1800: if delta > 0`

##### `Main.mark_reviewed_and_next` (`L1806–L1823`, 18 linhas, CC=6)
- **Assinatura:** `def mark_reviewed_and_next(self) -> None`
- **Chamadas principais:** `self.reel_list.currentRow`, `self._visible_rows`, `next`, `self.revisado_cb.blockSignals`, `self.revisado_cb.setChecked`, `self._mark_dirty`, `self.refresh_reel_row`, `self.update_review_counter`, `self.reel_list.item`, `cur_li.setHidden`, `self.reel_list.setCurrentRow`, `self._matches_filter`
- **Desvios condicionais:** `L1807: if self.cur is None`, `L1820: if cur_li is not None`, `L1822: if next_row is not None`

##### `Main.on_revisado_toggled` (`L1825–L1835`, 11 linhas, CC=4)
- **Assinatura:** `def on_revisado_toggled(self, checked: bool) -> None`
- **Chamadas principais:** `bool`, `self._mark_dirty`, `self.refresh_reel_row`, `self.update_review_counter`, `self.reel_list.currentRow`, `self.reel_list.item`, `cur_li.setHidden`, `self._matches_filter`

##### `Main.on_notes_changed` (`L1837–L1842`, 6 linhas, CC=3)
- **Assinatura:** `def on_notes_changed(self, text: str) -> None`
- **Chamadas principais:** `self._mark_dirty`, `self.refresh_reel_row`

##### `Main.update_review_counter` (`L1844–L1850`, 7 linhas, CC=4)
- **Assinatura:** `def update_review_counter(self) -> None`
- **Chamadas principais:** `len`, `sum`, `self.review_lbl.setText`

##### `Main.update_summary` (`L1852–L1877`, 26 linhas, CC=10) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def update_summary(self) -> None`
- **Chamadas principais:** `self.update_review_counter`, `self.build_tasks`, `len`, `self.status.setText`, `self.export_btn.setText`, `self.pairing.currentData`
- **Desvios condicionais:** `L1854: if self.exporting`, `L1858: if n > 0`, `L1866: if r_count == 0 or p_count == 0`, `L1869: if p_count == 1`, `L1871: if mode == 'todas'`, `L1873: if mode == 'ordem'`

##### `Main.on_pairing` (`L1879–L1884`, 6 linhas, CC=3)
- **Assinatura:** `def on_pairing(self) -> None`
- **Chamadas principais:** `save_config`, `self.assign_photos`, `self.pairing.currentData`, `self.load_current`

##### `Main._reel_text` (`L1886–L1904`, 19 linhas, CC=11)
- **Assinatura:** `def _reel_text(self, item: ReelItem) -> str`
- **Chamadas principais:** `'\n'.join`, `Path`, `parts.append`, `self.pairing.currentData`, `len`
- **Desvios condicionais:** `L1890: if item.ready and item.job.info`, `L1897: if mode == 'todas' and (not item.manual_photo) and self.ph`, `L1892: if item.ready`, `L1899: if item.job.photo`

##### `Main.refresh_reel_row` (`L1906–L1922`, 17 linhas, CC=9)
- **Assinatura:** `def refresh_reel_row(self, item: ReelItem) -> None`
- **Chamadas principais:** `self.items.index`, `self.reel_list.item`, `li.setText`, `li.setToolTip`, `item.status.startswith`, `self._reel_text`, `item.thumb.isNull`, `li.setIcon`, `li.setForeground`, `QColor`
- **Desvios condicionais:** `L1907: if item not in self.items`, `L1911: if li is None`, `L1915: if not item.thumb.isNull()`, `L1917: if item.status.startswith('erro')`, `L1919: if item.ready and (item.job.text.boxes or item.job.text.mo`

##### `Main.choose_output` (`L1924–L1929`, 6 linhas, CC=2)
- **Assinatura:** `def choose_output(self) -> None`
- **Chamadas principais:** `QFileDialog.getExistingDirectory`, `save_config`, `self._update_out_btn`

##### `Main._update_out_btn` (`L1931–L1934`, 4 linhas, CC=2)
- **Assinatura:** `def _update_out_btn(self) -> None`
- **Chamadas principais:** `Path`, `self.out_btn.setText`, `self.out_btn.setToolTip`, `str`

##### `Main.open_output` (`L1936–L1940`, 5 linhas, CC=2)
- **Assinatura:** `def open_output(self) -> None`
- **Chamadas principais:** `Path`, `p.mkdir`, `os.startfile`, `str`
- **Operações de I/O / Subprocesso:** `p.mkdir` (L1938)

##### `Main.on_select_reel` (`L1942–L1944`, 3 linhas, CC=2)
- **Assinatura:** `def on_select_reel(self, row: int) -> None`
- **Mutações de estado (`self.*`):** `self.cur` (L1943)
- **Chamadas principais:** `self.load_current`, `len`

##### `Main.load_current` (`L1946–L2000`, 55 linhas, CC=9) — **Alertas:** EXCEPT_SILENCIOSO(1), SEM_DOCSTRING
- **Assinatura:** `def load_current(self) -> None`
- **Mutações de estado (`self.*`):** `self.loading_ui` (L1955)
- **Chamadas principais:** `self.settings_box.setEnabled`, `self.view_orig.set_frame`, `self.view_res.set_frame`, `self.cut_spin.setValue`, `self.fit_combo.setCurrentIndex`, `self.posy.setValue`, `self.kenburns.setChecked`, `self.rb_copy.setChecked`, `self.rb_write.setChecked`, `self.rb_none.setChecked`, `list`, `self._show_phrase`, `self.rewrite_cb.setChecked`, `self.phrase_scale.setValue`, `self.key_btn.setStyleSheet`, `self.tol.setValue`, `self.outline.setChecked`, `self.boxed.setChecked`, `self.font_size.setValue`, `self.text_y.setValue`, `self.style_combo.setCurrentIndex`, `self.text_color_btn.setStyleSheet`
- **Desvios condicionais:** `L1948: if item is None`, `L1992: if item.ready and item.job.info is None`, `L1998: if item.ready`, `L1978: if self.text_edit.toPlainText() != t.text`, `L1985: if self.notes_edit.text() != item.notas`
- **Blocos try/except neste escopo:** L1996 (`Exception` [SILENCIOSO])

##### `Main._update_photo_panel` (`L2002–L2019`, 18 linhas, CC=10)
- **Assinatura:** `def _update_photo_panel(self) -> None`
- **Chamadas principais:** `self.photo_name.setText`, `self.photo_thumb.clear`, `self.photo_thumb.setText`, `core.fit_photo`, `self.photo_thumb.setPixmap`, `self.pairing.currentData`, `self.photo_cache.get`, `core.load_photo`, `QPixmap.fromImage`, `to_qimage`, `len`, `Path`
- **Desvios condicionais:** `L2004: if item is None or not item.job.photo`
- **Blocos try/except neste escopo:** L2014 (`Exception`)

##### `Main._sync_mode_boxes` (`L2021–L2026`, 6 linhas, CC=1)
- **Assinatura:** `def _sync_mode_boxes(self) -> None`
- **Chamadas principais:** `self.copy_box.setVisible`, `self.write_box.setVisible`, `self.rewrite_cb.isChecked`, `self.phrase_scale.setEnabled`, `self.btn_scale_reset.setEnabled`, `self.rb_copy.isChecked`, `self.rb_write.isChecked`

##### `Main.seek` (`L2028–L2035`, 8 linhas, CC=3)
- **Assinatura:** `def seek(self, t: float) -> None`
- **Chamadas principais:** `max`, `self.slider.blockSignals`, `self.slider.setValue`, `self.on_time`, `int`, `round`, `min`

##### `Main._current_time` (`L2037–L2040`, 4 linhas, CC=3)
- **Assinatura:** `def _current_time(self) -> float`
- **Chamadas principais:** `self.slider.value`

##### `Main.on_time` (`L2042–L2045`, 4 linhas, CC=1)
- **Assinatura:** `def on_time(self) -> None`
- **Chamadas principais:** `self._current_time`, `self.time_lbl.setText`, `self.schedule_preview`, `f'{t:.2f} s'.replace`

##### `Main.on_cut_changed` (`L2047–L2053`, 7 linhas, CC=3)
- **Assinatura:** `def on_cut_changed(self, val: float) -> None`
- **Chamadas principais:** `max`, `self._mark_dirty`, `self.refresh_reel_row`, `self.schedule_preview`, `round`

##### `Main.cut_here` (`L2055–L2058`, 4 linhas, CC=2)
- **Assinatura:** `def cut_here(self) -> None`
- **Chamadas principais:** `self.cut_spin.setValue`, `max`, `round`, `self._current_time`

##### `Main.redetect_cut` (`L2060–L2065`, 6 linhas, CC=2)
- **Assinatura:** `def redetect_cut(self) -> None`
- **Chamadas principais:** `core.detect_cut`, `self.cut_spin.setValue`, `self.seek`, `max`

##### `Main.apply_cut_all` (`L2067–L2082`, 16 linhas, CC=7)
- **Assinatura:** `def apply_cut_all(self) -> None`
- **Chamadas principais:** `max`, `self._mark_dirty`, `self.schedule_preview`, `self.status.setText`, `round`, `self.refresh_reel_row`, `self.cut_spin.value`, `min`
- **Desvios condicionais:** `L2068: if not self.items`

##### `Main.on_setting` (`L2084–L2108`, 25 linhas, CC=8) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def on_setting(self) -> None`
- **Chamadas principais:** `self._sync_mode_boxes`, `self.posy.value`, `self.kenburns.isChecked`, `int`, `self.boxed.isChecked`, `self.rewrite_cb.isChecked`, `round`, `self.phrase_edit.toPlainText`, `self.text_edit.toPlainText`, `self.text_y.value`, `list`, `self._mark_dirty`, `self.view_orig.update`, `self.schedule_preview`, `self.fit_combo.currentData`, `self.rb_copy.isChecked`, `self.tol.value`, `self.outline.isChecked`, `self.phrase_scale.value`, `self.font_size.value`, `self.style_combo.currentData`, `self.rb_write.isChecked`
- **Desvios condicionais:** `L2086: if self.cur is None or self.loading_ui`

##### `Main.on_boxes_changed` (`L2110–L2122`, 13 linhas, CC=8)
- **Assinatura:** `def on_boxes_changed(self) -> None`
- **Chamadas principais:** `list`, `self._box_status`, `self._mark_dirty`, `self.refresh_reel_row`, `self.schedule_preview`, `self._reread_quiet`, `core.is_fix_box`
- **Desvios condicionais:** `L2111: if self.cur is None`, `L2118: if before_imgs != after_imgs and self.cur.job.text.mode ==`

##### `Main.auto_boxes` (`L2124–L2142`, 19 linhas, CC=8)
- **Assinatura:** `def auto_boxes(self) -> None`
- **Chamadas principais:** `min`, `core.read_frame`, `core.auto_text_boxes`, `_read_phrase_into`, `core.drop_wordless_boxes`, `self._show_phrase`, `list`, `self.view_orig.update`, `self.on_boxes_changed`, `self._current_time`, `self.status.setText`, `core.is_fix_box`, `core.inside_image`
- **Desvios condicionais:** `L2125: if self.cur is None`, `L2129: if frame is None`, `L2132: if not boxes`

##### `Main._box_status` (`L2145–L2148`, 4 linhas, CC=2)
- **Assinatura:** `def _box_status(item: ReelItem) -> str`

##### `Main._toggle_fix_mode` (`L2150–L2152`, 3 linhas, CC=1)
- **Assinatura:** `def _toggle_fix_mode(self, on: bool) -> None`
- **Chamadas principais:** `self.view_orig.update`

##### `Main._show_phrase` (`L2154–L2158`, 5 linhas, CC=2)
- **Assinatura:** `def _show_phrase(self, t: core.TextSettings) -> None`
- **Chamadas principais:** `self.phrase_edit.toPlainText`, `self.phrase_edit.blockSignals`, `self.phrase_edit.setPlainText`

##### `Main._reread_quiet` (`L2160–L2167`, 8 linhas, CC=4)
- **Assinatura:** `def _reread_quiet(self) -> None`
- **Docstring:** Relê a frase sem apagar o que o usuário já editou (ex.: depois de marcar uma imagem).
- **Chamadas principais:** `core.read_frame`, `_read_phrase_into`, `self._show_phrase`

##### `Main.reread_phrase` (`L2169–L2181`, 13 linhas, CC=5)
- **Assinatura:** `def reread_phrase(self) -> None`
- **Chamadas principais:** `core.read_frame`, `_read_phrase_into`, `self._show_phrase`, `self._mark_dirty`, `self.schedule_preview`, `min`, `self._current_time`, `self.cur.job.text.phrase.strip`, `self.status.setText`

##### `Main.clear_boxes` (`L2183–L2191`, 9 linhas, CC=2)
- **Assinatura:** `def clear_boxes(self) -> None`
- **Chamadas principais:** `self.cur.job.text.boxes.clear`, `self.cur.hints.clear`, `self.view_orig.boxes.clear`, `self.view_orig.hints.clear`, `self.view_orig.update`, `self.on_boxes_changed`

##### `Main.start_dropper` (`L2193–L2200`, 8 linhas, CC=3)
- **Assinatura:** `def start_dropper(self) -> None`
- **Chamadas principais:** `self.view_orig.setCursor`, `self.view_orig.update`, `self._current_time`, `self.seek`, `max`

##### `Main.on_color_picked` (`L2202–L2208`, 7 linhas, CC=2)
- **Assinatura:** `def on_color_picked(self, rgb: tuple[int, int, int]) -> None`
- **Chamadas principais:** `self.key_btn.setStyleSheet`, `self._mark_dirty`, `self.schedule_preview`, `color_button_style`

##### `Main.pick_key_color` (`L2210–L2215`, 6 linhas, CC=3)
- **Assinatura:** `def pick_key_color(self) -> None`
- **Chamadas principais:** `QColorDialog.getColor`, `c.isValid`, `QColor`, `self.on_color_picked`, `c.red`, `c.green`, `c.blue`

##### `Main.pick_text_color` (`L2217–L2226`, 10 linhas, CC=3)
- **Assinatura:** `def pick_text_color(self) -> None`
- **Chamadas principais:** `QColorDialog.getColor`, `c.isValid`, `QColor`, `self.text_color_btn.setStyleSheet`, `self._mark_dirty`, `self.schedule_preview`, `c.red`, `c.green`, `c.blue`, `color_button_style`

##### `Main.use_photo_on_current` (`L2228–L2238`, 11 linhas, CC=4)
- **Assinatura:** `def use_photo_on_current(self, _item = None) -> None`
- **Chamadas principais:** `self.photo_list.currentRow`, `len`, `self._mark_dirty`, `self.refresh_reel_row`, `self._update_photo_panel`, `self.schedule_preview`

##### `Main.pick_photo_file` (`L2240–L2255`, 16 linhas, CC=4)
- **Assinatura:** `def pick_photo_file(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileName`, `str`, `self._mark_dirty`, `self.refresh_reel_row`, `self._update_photo_panel`, `self.schedule_preview`, `self.add_photos`, `Path.home`

##### `Main.reset_photo` (`L2257–L2264`, 8 linhas, CC=2)
- **Assinatura:** `def reset_photo(self) -> None`
- **Chamadas principais:** `self._mark_dirty`, `self.assign_photos`, `self._update_photo_panel`, `self.schedule_preview`

##### `Main.apply_all` (`L2266–L2282`, 17 linhas, CC=5)
- **Assinatura:** `def apply_all(self) -> None`
- **Chamadas principais:** `self.status.setText`, `copy.deepcopy`

##### `Main._build_watermark_panel` (`L2284–L2315`, 32 linhas, CC=1)
- **Assinatura:** `def _build_watermark_panel(self) -> QFrame`
- **Mutações de estado (`self.*`):** `self.wm_on` (L2288), `self.wm_fields` (L2292), `self.wm_text` (L2297), `self.wm_opacity` (L2301), `self.wm_size` (L2302), `self.wm_y` (L2303)
- **Chamadas principais:** `card`, `self.cfg.get`, `QCheckBox`, `self.wm_on.setChecked`, `w_lay.addWidget`, `QWidget`, `QVBoxLayout`, `f_lay.setContentsMargins`, `f_lay.setSpacing`, `QLineEdit`, `self.wm_text.setPlaceholderText`, `f_lay.addWidget`, `SliderRow`, `self.wm_fields.setVisible`, `self.wm_on.toggled.connect`, `self.wm_text.textChanged.connect`, `self.wm_opacity.s.valueChanged.connect`, `self.wm_size.s.valueChanged.connect`, `self.wm_y.s.valueChanged.connect`, `bool`, `str`, `float`
- **Sinais Qt conectados:** `self.wm_on.toggled.connect(self.on_watermark)` (L2310), `self.wm_text.textChanged.connect(self.on_watermark)` (L2311), `self.wm_opacity.s.valueChanged.connect(self.on_watermark)` (L2312), `self.wm_size.s.valueChanged.connect(self.on_watermark)` (L2313), `self.wm_y.s.valueChanged.connect(self.on_watermark)` (L2314)

##### `Main.watermark` (`L2317–L2324`, 8 linhas, CC=1)
- **Assinatura:** `def watermark(self) -> core.Watermark`
- **Chamadas principais:** `core.Watermark`, `self.wm_on.isChecked`, `self.wm_text.text`, `int`, `self.wm_y.value`, `self.wm_opacity.value`, `self.wm_size.value`

##### `Main.on_watermark` (`L2326–L2337`, 12 linhas, CC=1)
- **Assinatura:** `def on_watermark(self) -> None`
- **Chamadas principais:** `self.wm_fields.setVisible`, `self.watermark`, `save_config`, `self.schedule_preview`, `self.wm_on.isChecked`

##### `Main.refresh_result_overlays` (`L2339–L2365`, 27 linhas, CC=14) — **Alertas:** ALTA_COMPLEXIDADE(CC=14), SEM_DOCSTRING
- **Assinatura:** `def refresh_result_overlays(self) -> None`
- **Chamadas principais:** `self.view_res.img.width`, `self.view_res.img.height`, `self.view_res.set_overlays`, `self.view_res.img.isNull`, `enumerate`, `core.uses_rewrite`, `core.is_fix_box`, `ts.text.strip`, `max`, `int`, `min`, `overlays.append`, `core.rewrite_block_rects`, `len`, `round`, `ts.text.strip().splitlines`, `ln.strip`, `core.fix_box_dst`
- **Desvios condicionais:** `L2341: if item is None or not item.ready or self.view_res.img is `, `L2348: if ts.mode == 'copy'`, `L2352: if core.uses_rewrite(ts)`, `L2355: if ts.mode == 'write' and ts.text.strip()`, `L2350: if core.is_fix_box(box)`

##### `Main.add_new_text_block` (`L2367–L2422`, 56 linhas, CC=20) — **Alertas:** ALTA_COMPLEXIDADE(CC=20), SEM_DOCSTRING
- **Assinatura:** `def add_new_text_block(self, vx: int | None = None, vy: int | None = None) -> None`
- **Mutações de estado (`self.*`):** `self.loading_ui` (L2376)
- **Chamadas principais:** `max`, `ts.layouts.append`, `blocks.append`, `'\n\n'.join`, `self._show_phrase`, `self._mark_dirty`, `self.status.setText`, `self.refresh_result_overlays`, `self.schedule_preview`, `self.phrase_edit.setFocus`, `self.rb_copy.setChecked`, `self._sync_mode_boxes`, `self.rewrite_cb.setChecked`, `len`, `float`, `min`, `int`, `self.view_res.img.width`, `self.view_res.img.height`, `ts.phrase.strip('\n').split`, `b.strip`, `ref_lay.get`
- **Desvios condicionais:** `L2368: if self.cur is None or not self.cur.ready`, `L2374: if ts.mode != 'copy'`, `L2380: if not ts.rewrite`

##### `Main.remove_text_block` (`L2424–L2437`, 14 linhas, CC=6)
- **Assinatura:** `def remove_text_block(self, idx: int) -> None`
- **Chamadas principais:** `len`, `blocks.pop`, `'\n\n'.join`, `self._show_phrase`, `self._mark_dirty`, `self.refresh_result_overlays`, `self.schedule_preview`, `ts.phrase.strip('\n').split`, `b.strip`, `ts.layouts.pop`, `ts.phrase.strip`
- **Desvios condicionais:** `L2425: if self.cur is None`, `L2429: if 0 <= idx < len(blocks)`, `L2431: if idx < len(ts.layouts)`

##### `Main.reset_fix_image` (`L2439–L2448`, 10 linhas, CC=4)
- **Assinatura:** `def reset_fix_image(self, box_idx: int) -> None`
- **Chamadas principais:** `core.is_fix_box`, `self._mark_dirty`, `self.refresh_result_overlays`, `self.schedule_preview`, `len`, `int`

##### `Main._on_res_drag_start` (`L2450–L2462`, 13 linhas, CC=7)
- **Assinatura:** `def _on_res_drag_start(self, kind: str, idx: int) -> None`
- **Mutações de estado (`self.*`):** `self._drag_snapshot` (L2452)
- **Chamadas principais:** `copy.deepcopy`, `len`, `tuple`
- **Desvios condicionais:** `L2451: if self.cur is None`, `L2455: if kind == 'text' and 0 <= idx < len(ts.layouts)`, `L2457: if kind == 'image' and 0 <= idx < len(ts.boxes)`, `L2459: if kind == 'write'`

##### `Main._on_res_transform` (`L2464–L2515`, 52 linhas, CC=14) — **Alertas:** ALTA_COMPLEXIDADE(CC=14)
- **Assinatura:** `def _on_res_transform(self, kind: str, idx: int, mode: str, orig_rect: tuple, new_rect: tuple, final: bool) -> None`
- **Mutações de estado (`self.*`):** `self._drag_snapshot` (L2512), `self.loading_ui` (L2497)
- **Chamadas principais:** `self.refresh_result_overlays`, `self.schedule_preview`, `self.view_res.img.height`, `copy.deepcopy`, `self._mark_dirty`, `getattr`, `len`, `lay.pop`, `max`, `float`, `min`, `int`, `snap.get`, `core._fit_font_size`, `round`, `self.text_y.setValue`, `self.font_size.setValue`
- **Desvios condicionais:** `L2465: if self.cur is None or getattr(self, '_drag_snapshot', Non`, `L2469: if kind == 'text' and 0 <= idx < len(ts.layouts)`, `L2511: if final`, `L2472: if mode == 'move'`, `L2490: if kind == 'image' and 0 <= idx < len(ts.boxes)`, `L2495: if kind == 'write'`, `L2499: if mode == 'move'`

##### `Main.schedule_preview` (`L2517–L2535`, 19 linhas, CC=4)
- **Assinatura:** `def schedule_preview(self) -> None`
- **Mutações de estado (`self.*`):** `self.preview_busy` (L2523), `self.preview_again` (L2524)
- **Chamadas principais:** `copy.deepcopy`, `self._current_time`, `self.watermark`, `self.start`, `core.preview`, `self._end_preview`

##### `Main._end_preview` (`L2537–L2540`, 4 linhas, CC=2)
- **Assinatura:** `def _end_preview(self) -> None`
- **Mutações de estado (`self.*`):** `self.preview_busy` (L2538)
- **Chamadas principais:** `self.schedule_preview`

##### `Main.on_preview` (`L2542–L2548`, 7 linhas, CC=2)
- **Assinatura:** `def on_preview(self, payload) -> None`
- **Chamadas principais:** `self._end_preview`, `self.view_orig.set_frame`, `self.view_res.set_frame`, `self.refresh_result_overlays`

##### `Main.build_tasks` (`L2550–L2561`, 12 linhas, CC=8)
- **Assinatura:** `def build_tasks(self) -> list[tuple[core.Job, str]]`
- **Chamadas principais:** `self.pairing.currentData`, `tasks.append`
- **Desvios condicionais:** `L2554: if not it.ready`, `L2556: if mode == 'todas' and (not it.manual_photo)`, `L2559: if it.job.photo`

##### `Main._on_clean_toggled` (`L2563–L2565`, 3 linhas, CC=1)
- **Assinatura:** `def _on_clean_toggled(self, checked: bool) -> None`
- **Chamadas principais:** `bool`, `save_config`

##### `Main.export_all` (`L2567–L2615`, 49 linhas, CC=8) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def export_all(self) -> None`
- **Mutações de estado (`self.*`):** `self.exporting` (L2577), `self.cancel_flag` (L2578), `self._export_worker` (L2610)
- **Chamadas principais:** `self.build_tasks`, `Path`, `out_dir.mkdir`, `self.export_btn.setEnabled`, `self.cancel_btn.setVisible`, `self.pbar.setVisible`, `self.pbar.setValue`, `self.watermark`, `self.clean_cb.isChecked`, `self.anti_copy_ctrl.get_config`, `len`, `self.start`, `QMessageBox.information`, `enumerate`, `copy.deepcopy`, `core.output_name`, `core.render`, `done_files.append`, `self._export_worker.signals.progress.emit`, `anti_copy.apply_anti_copy`, `str`
- **Desvios condicionais:** `L2568: if self.exporting`, `L2571: if not tasks`, `L2592: if self.cancel_flag`, `L2604: if ac_cfg.enabled and (not self.cancel_flag)`
- **Operações de I/O / Subprocesso:** `out_dir.mkdir` (L2576)

##### `Main.on_export_failed` (`L2617–L2622`, 6 linhas, CC=1)
- **Assinatura:** `def on_export_failed(self, err: str) -> None`
- **Mutações de estado (`self.*`):** `self.exporting` (L2618)
- **Chamadas principais:** `self.export_btn.setEnabled`, `self.cancel_btn.setVisible`, `self.pbar.setVisible`, `self.status.setText`

##### `Main.on_export_progress` (`L2624–L2626`, 3 linhas, CC=1)
- **Assinatura:** `def on_export_progress(self, val: float) -> None`
- **Chamadas principais:** `self.pbar.setValue`, `self.status.setText`, `int`, `round`

##### `Main.on_export_done` (`L2628–L2637`, 10 linhas, CC=2)
- **Assinatura:** `def on_export_done(self, files: list[str]) -> None`
- **Mutações de estado (`self.*`):** `self.exporting` (L2629)
- **Chamadas principais:** `self.export_btn.setEnabled`, `self.cancel_btn.setVisible`, `self.pbar.setVisible`, `self.update_summary`, `self.status.setText`, `len`

##### `Main.closeEvent` (`L2639–L2644`, 6 linhas, CC=2)
- **Assinatura:** `def closeEvent(self, event) -> None`
- **Mutações de estado (`self.*`):** `self.cancel_flag` (L2640)
- **Chamadas principais:** `hasattr`, `save_config`, `super().closeEvent`, `self.flow_page.shutdown`, `super`

#### Funções de Topo do Módulo

##### `emoji_button` (`L91–L121`, 31 linhas, CC=3)
- **Assinatura:** `def emoji_button(editor: QTextEdit, parent: QWidget) -> QPushButton`
- **Docstring:** Botão "😀 Emojis": abre um painel com emojis por categoria; clique insere no texto.
- **Chamadas principais:** `QPushButton`, `btn.setToolTip`, `QMenu`, `QTabWidget`, `QFont`, `emoji_font.setPointSize`, `QWidgetAction`, `act.setDefaultWidget`, `menu.addAction`, `btn.setMenu`, `QWidget`, `QGridLayout`, `grid.setSpacing`, `grid.setContentsMargins`, `enumerate`, `QScrollArea`, `scroll.setWidgetResizable`, `scroll.setWidget`, `scroll.setMinimumSize`, `tabs.addTab`, `txt.split`, `QToolButton`
- **Sinais Qt conectados:** `b.clicked.connect(lambda _=False, e=e: (editor.insertPlainText(e), editor)` (L110)

##### `_read_phrase_into` (`L124–L134`, 11 linhas, CC=5)
- **Assinatura:** `def _read_phrase_into(ts: core.TextSettings, frame: np.ndarray, force: bool = False) -> None`
- **Docstring:** Lê a frase (OCR) das caixas e guarda layout; não apaga o que o usuário já editou.
- **Chamadas principais:** `core.read_phrase`, `ts.phrase.strip`
- **Blocos try/except neste escopo:** L128 (`Exception`)

##### `color_button_style` (`L558–L562`, 5 linhas, CC=2)
- **Assinatura:** `def color_button_style(rgb: tuple[int, int, int]) -> str`

##### `main` (`L2647–L2660`, 14 linhas, CC=6)
- **Assinatura:** `def main() -> int`
- **Chamadas principais:** `QApplication`, `app.setStyleSheet`, `Main`, `profile_dialog.ProfileDialog`, `win.show`, `app.exec`, `win.set_active_profile`, `Path`, `dlg.exec`, `p.is_file`, `QTimer.singleShot`, `p.suffix.lower`, `win.import_project`
- **Desvios condicionais:** `L2652: if dlg.exec() == profile_dialog.QDialog.DialogCode.Accepte`, `L2657: if p.suffix.lower() == projeto.EXTENSAO and p.is_file()`
- **Concorrência / Timers:** `QTimer.singleShot` (L2658)

### 5.5. `batch_create.py` (561 linhas | 20,444 bytes)

- **Propósito do módulo:** Motor de criação de Reels em lote a partir de áudios, imagens e legendas.
- **Importa módulos internos (3):** `core`, `photo_editor`, `projeto`
- **Importa externos/stdlib (17):** `__future__ (annotations)`, `collections (OrderedDict)`, `csv`, `cv2`, `dataclasses (astuple)`, `dataclasses (dataclass, field)`, `io`, `itertools`, `json`, `numpy`, `os`, `pathlib (Path)`, `random`, `shutil`, `subprocess`, `tempfile`, `typing (Callable)`
- **Importado por (3):** `batch_ui.py`, `swap_video_ui.py`, `tests/test_v2.py`
- **Constantes de módulo:** `RAIZ` (L24), `BUILTIN_AUDIOS_DIR` (L25), `REELS_SOURCE_DIRS` (L26), `AUDIO_EXTS` (L27), `VIDEO_EXTS` (L28), `MEDIA_AUDIO_EXTS` (L29), `IMAGE_EXTS` (L30), `NO_WINDOW` (L31)
- **Resumo de estrutura:** 2 classe(s), 16 função(ões) de topo, 2 bloco(s) `except` (1 genéricos, 0 silenciosos).

#### Mapa de Tratamento de Exceções (`try/except`)
- `L149–L150`: `Exception` *(genérico)* — contexto: `return max(0.5, val)`
- `L378–L379`: `OSError` — contexto: `mtime = p.stat().st_mtime`

#### Classe `TextBlock` (`L35–L41`, 7 linhas, 0 métodos)

#### Classe `BatchItem` (`L45–L63`, 19 linhas, 1 métodos)

##### `BatchItem.ensure_blocks` (`L60–L63`, 4 linhas, CC=3)
- **Assinatura:** `def ensure_blocks(self) -> list[TextBlock]`
- **Mutações de estado (`self.*`):** `self.text_blocks` (L62)
- **Chamadas principais:** `self.caption.strip`, `TextBlock`

#### Funções de Topo do Módulo

##### `list_builtin_audios` (`L66–L69`, 4 linhas, CC=4)
- **Assinatura:** `def list_builtin_audios() -> list[str]`
- **Chamadas principais:** `sorted`, `BUILTIN_AUDIOS_DIR.exists`, `str`, `BUILTIN_AUDIOS_DIR.iterdir`, `p.suffix.lower`

##### `list_reels_audio_sources` (`L72–L86`, 15 linhas, CC=9)
- **Assinatura:** `def list_reels_audio_sources(base_dir: str | Path | None = None) -> list[str]`
- **Docstring:** Lista áudios e vídeos com faixa de áudio em `reels-a-serem-utilizados` / `reels-a-serem-usados`.
- **Chamadas principais:** `set`, `sorted`, `Path`, `d.rglob`, `d.exists`, `d.is_dir`, `p.is_file`, `str`, `p.suffix.lower`, `seen.add`, `found.append`
- **Desvios condicionais:** `L78: if not d.exists() or not d.is_dir()`, `L81: if p.is_file() and p.suffix.lower() in MEDIA_AUDIO_EXTS`, `L83: if rp not in seen`

##### `resolve_audio_source` (`L89–L109`, 21 linhas, CC=10)
- **Assinatura:** `def resolve_audio_source(path_str: str, base_dir: str | Path | None = None) -> str`
- **Docstring:** Resolve caminho de áudio de forma retrocompatível entre pastas legadas e `reels-a-serem-utilizados`.
- **Chamadas principais:** `Path`, `p.exists`, `str`, `list`, `direct.is_file`, `d.rglob`, `d.exists`, `cand.is_file`
- **Desvios condicionais:** `L91: if not path_str`, `L94: if p.exists()`, `L97: if not name`, `L101: if not d.exists()`, `L104: if direct.is_file()`, `L107: if cand.is_file()`

##### `link_reels_audios` (`L112–L130`, 19 linhas, CC=8)
- **Assinatura:** `def link_reels_audios(items: list[BatchItem], audios: list[str] | None = None, only_missing: bool = True) -> int`
- **Docstring:** Vincula áudios de `reels-a-serem-utilizados` / `reels-a-serem-usados` aos itens do lote.
- **Chamadas principais:** `enumerate`, `list`, `list_reels_audio_sources`, `resolve_audio_source`, `Path(cur).exists`, `len`, `Path`
- **Desvios condicionais:** `L119: if not pool`, `L124: if cur and Path(cur).exists()`, `L126: if only_missing`

##### `probe_audio_duration` (`L133–L150`, 18 linhas, CC=7)
- **Assinatura:** `def probe_audio_duration(path: str | Path) -> float`
- **Chamadas principais:** `resolve_audio_source`, `subprocess.run`, `float`, `max`, `str`, `Path(resolved).exists`, `(res.stdout or '').strip`, `Path`
- **Desvios condicionais:** `L135: if not resolved or not Path(resolved).exists()`
- **Operações de I/O / Subprocesso:** `subprocess.run` (L138)
- **Blocos try/except neste escopo:** L149 (`Exception`)

##### `_clean_caption` (`L153–L159`, 7 linhas, CC=5)
- **Assinatura:** `def _clean_caption(text: str, sanitize: bool = True) -> str`
- **Chamadas principais:** `str(text or '').strip`, `txt.strip`, `projeto.has_leetspeak_or_spam`, `projeto.sanitize_hook_phrase`, `str`

##### `load_captions_file` (`L162–L242`, 81 linhas, CC=51) — **Alertas:** METODO_LONGO(81L), ALTA_COMPLEXIDADE(CC=51)
- **Assinatura:** `def load_captions_file(path: str | Path, sanitize: bool = True) -> list[str]`
- **Docstring:** Importa legendas de TXT, CSV, JSON ou .reelsproj com sanitização anti-leetspeak.
- **Chamadas principais:** `Path`, `p.read_text`, `p.suffix.lower`, `p.exists`, `json.loads`, `isinstance`, `list`, `_clean_caption`, `csv.reader`, `h.strip().lower`, `blk.strip`, `ln.strip`, `out.append`, `raw.splitlines`, `hdr.index`, `len`, `row[col_idx].strip`, `raw.split`, `str`, `data.get`, `h.strip`, `entry.get`
- **Desvios condicionais:** `L165: if not p.exists()`, `L171: if suf in ('.json', '.reelsproj')`, `L211: if suf == '.csv'`, `L234: if '\n---\n' in raw`, `L173: if isinstance(data, list)`, `L213: if not rows`, `L223: if start == 0 and hdr and (hdr[0] in ('index', 'idx', 'id'`, `L240: if c`, `L182: if isinstance(data, dict)`, `L219: if key in hdr`
- **Operações de I/O / Subprocesso:** `p.read_text` (L167)

##### `export_captions_file` (`L245–L270`, 26 linhas, CC=11)
- **Assinatura:** `def export_captions_file(path: str | Path, captions: list[str], sanitize: bool = True) -> Path`
- **Docstring:** Exporta legendas para TXT, CSV ou JSON usando escrita atômica (.tmp + os.replace()).
- **Chamadas principais:** `Path`, `p.parent.mkdir`, `p.suffix.lower`, `p.with_suffix`, `tmp.write_text`, `os.replace`, `json.dumps`, `io.StringIO`, `csv.writer`, `w.writerow`, `enumerate`, `buf.getvalue`, `any`, `_clean_caption`, `'\n---\n'.join`, `'\n'.join`, `len`
- **Desvios condicionais:** `L252: if suf == '.json'`, `L254: if suf == '.csv'`, `L262: if any(('\n' in c for c in cleaned))`
- **Operações de I/O / Subprocesso:** `p.parent.mkdir` (L248), `tmp.write_text` (L268), `os.replace` (L269)

##### `import_captions_into_reelsproj` (`L273–L291`, 19 linhas, CC=4)
- **Assinatura:** `def import_captions_into_reelsproj(captions_path: str | Path, reelsproj_path: str | Path, dst_path: str | Path | None = None, sanitize: bool = True, min_cut_kenburns: float = 3.5) -> dict`
- **Docstring:** Importa legendas (TXT/CSV/JSON/.reelsproj) para dentro de um `.reelsproj` preservando layout/mídia.
- **Chamadas principais:** `load_captions_file`, `projeto.processar_ganchos_reelsproj`, `ValueError`, `enumerate`

##### `export_captions_from_reelsproj` (`L294–L311`, 18 linhas, CC=6)
- **Assinatura:** `def export_captions_from_reelsproj(reelsproj_path: str | Path, out_path: str | Path, sanitize: bool = True) -> dict`
- **Docstring:** Extrai todas as legendas de um `.reelsproj` e exporta para TXT/CSV/JSON de forma atômica.
- **Chamadas principais:** `Path`, `json.loads`, `export_captions_file`, `src.read_text`, `data.get`, `ValueError`, `caps.append`, `len`, `str`, `isinstance`, `item.get`, `t.get`
- **Desvios condicionais:** `L302: if data.get('formato') != projeto.FORMATO`, `L306: if not isinstance(item, dict)`
- **Operações de I/O / Subprocesso:** `src.read_text` (L301)

##### `pair_batch_items` (`L314–L349`, 36 linhas, CC=8) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def pair_batch_items(audios: list[str], images: list[str], captions: list[str], mode: str = 'ordem') -> list[BatchItem]`
- **Chamadas principais:** `list`, `max`, `range`, `itertools.product`, `len`, `imgs.copy`, `auds.copy`, `caps.copy`, `random.shuffle`, `core.TextSettings`, `items.append`, `BatchItem`
- **Desvios condicionais:** `L320: if not images`, `L326: if mode == 'combinacoes'`, `L334: if mode == 'aleatorio'`

##### `_wrap_responsive` (`L352–L360`, 9 linhas, CC=4)
- **Assinatura:** `def _wrap_responsive(text: str, max_chars: int = 26) -> str`
- **Chamadas principais:** `text.splitlines`, `'\n'.join`, `para.strip`, `lines.append`, `lines.extend`, `textwrap.wrap`

##### `_load_photo_cached` (`L370–L389`, 20 linhas, CC=6)
- **Assinatura:** `def _load_photo_cached(path: str) -> np.ndarray | None`
- **Chamadas principais:** `Path`, `_PHOTO_CACHE.get`, `core.load_photo`, `p.exists`, `str`, `_PHOTO_CACHE.move_to_end`, `len`, `_PHOTO_CACHE.popitem`, `p.stat`
- **Desvios condicionais:** `L371: if not path`, `L374: if not p.exists()`, `L382: if hit is not None`, `L387: if len(_PHOTO_CACHE) > 24`
- **Blocos try/except neste escopo:** L378 (`OSError`)

##### `_get_adjusted_bg` (`L392–L408`, 17 linhas, CC=7)
- **Assinatura:** `def _get_adjusted_bg(item: BatchItem, width: int, height: int) -> np.ndarray`
- **Chamadas principais:** `_BG_CACHE.get`, `_load_photo_cached`, `bg.copy`, `Path`, `_astuple`, `_BG_CACHE.move_to_end`, `hit.copy`, `np.zeros`, `photo_editor.apply_photo_adjustments`, `len`, `_BG_CACHE.popitem`, `p.exists`, `p.stat`
- **Desvios condicionais:** `L397: if hit is not None`, `L401: if bgr is None`, `L406: if len(_BG_CACHE) > 16`

##### `preview_batch_item` (`L411–L484`, 74 linhas, CC=14) — **Alertas:** ALTA_COMPLEXIDADE(CC=14), SEM_DOCSTRING
- **Assinatura:** `def preview_batch_item(item: BatchItem, wm: core.Watermark | None = None, width: int = 1080, height: int = 1920) -> np.ndarray`
- **Chamadas principais:** `_get_adjusted_bg`, `item.ensure_blocks`, `Image.new`, `ImageDraw.Draw`, `np.asarray`, `cv2.cvtColor`, `core.apply_layer`, `core.render_watermark`, `_wrap_responsive`, `max`, `core._font`, `core._emoji_font`, `int`, `enumerate`, `any`, `len`, `core._segments`, `min`, `wrapped.splitlines`, `ln.strip`, `draw.textlength`, `core._draw_emoji`
- **Desvios condicionais:** `L421: if blocks`, `L480: if wm and wm.enabled`, `L482: if wm_layer is not None`, `L427: if not any((ln.strip() for ln in lines))`, `L446: if is_e`, `L455: if is_e`

##### `render_batch_item` (`L487–L561`, 75 linhas, CC=23) — **Alertas:** ALTA_COMPLEXIDADE(CC=23), SEM_DOCSTRING
- **Assinatura:** `def render_batch_item(item: BatchItem, out_path: str | Path, wm: core.Watermark | None = None, clean: bool = True, width: int = 1080, height: int = 1920, fps: int = 30, progress_cb: Callable[[float], None] | None = None, cancel_cb: Callable[[], bool] | None = None) -> Path`
- **Chamadas principais:** `bool`, `max`, `Path`, `out_p.parent.mkdir`, `RuntimeError`, `resolve_audio_source`, `probe_audio_duration`, `float`, `tempfile.mkdtemp`, `preview_batch_item`, `core.encode_args`, `_build_cmd`, `subprocess.run`, `shutil.rmtree`, `shutil.which`, `Path(core.FFMPEG).is_file`, `Path(resolved_audio).exists`, `cv2.imwrite`, `c_list.append`, `cancel_cb`, `core.Cancelled`, `hasattr`
- **Desvios condicionais:** `L498: if not (shutil.which(core.FFMPEG) or Path(core.FFMPEG).is_`, `L512: if not cv2.imwrite(str(still_png), frame)`, `L542: if cancel_cb and cancel_cb()`, `L545: if res.returncode != 0 and hasattr(core, 'is_hw_encoder') `, `L548: if res.returncode != 0`, `L551: if progress_cb`, `L553: if clean`, `L557: if progress_cb`, `L517: if item.kenburns`, `L521: if has_audio`
- **Operações de I/O / Subprocesso:** `out_p.parent.mkdir` (L507), `subprocess.run` (L544), `shutil.rmtree` (L561), `shutil.which` (L498), `subprocess.run` (L547), `shutil.copy2` (L556)

### 5.6. `batch_ui.py` (1320 linhas | 54,555 bytes)

- **Propósito do módulo:** Aba 🎬 Criar em lote: layout fiel ao mockup aprovado (Mídia em Abas | Palco 9:16 | Inspetor em Abas).
- **Importa módulos internos (9):** `anti_copy`, `anti_copy_ui`, `batch_create`, `core`, `gemini_helper`, `ig_skills`, `photo_editor`, `profiles`, `ui_common`
- **Importa externos/stdlib (6):** `PySide6.QtCore (QRectF, QSize, Qt, QThreadPool, QTimer)`, `PySide6.QtGui (QColor, QIcon, QPainter, QPen, QPixmap)`, `PySide6.QtWidgets (QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox, QFileDialog, QFrame, QHBoxLayout, QLabel)`, `__future__ (annotations)`, `dataclasses (asdict, replace)`, `pathlib (Path)`
- **Importado por (1):** `app.py`
- **Resumo de estrutura:** 2 classe(s), 0 função(ões) de topo, 7 bloco(s) `except` (6 genéricos, 2 silenciosos).
- **Diagnóstico do arquivo:** Arquivo monolítico (1320 linhas): recomenda-se fatiar em submódulos por responsabilidade. | 2 `except` silencioso(s) (L1059, L1094): adicionar logging estruturado ou tratamento específico.

#### Mapa de Tratamento de Exceções (`try/except`)
- `L205–L207`: `Exception` *(genérico)* — contexto: `self._media_player.setAudioOutput(self._audio_output)`
- `L610–L611`: `Exception` *(genérico)* — contexto: `return icon`
- `L753–L754`: `Exception` *(genérico)* — contexto: `)`
- `L794–L795`: `(TypeError, ValueError)` — contexto: `return int(val) % size`
- `L1059–L1060`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `self._media_player.stop()`
- `L1081–L1082`: `Exception` *(genérico)* — contexto: `self.fold_lbl.setText(f"🔊 Tocando: {Path(resolved).name}")`
- `L1094–L1095`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `self._media_player.play()`

#### Classe `DragPreviewLabel(QLabel)` (`L43–L169`, 127 linhas, 9 métodos)
- **Descrição:** Canvas 9:16 interativo: mapeia coordenadas exatamente no pixmap exibido e abraça cada bloco de texto.

##### `DragPreviewLabel.__init__` (`L46–L59`, 14 linhas, CC=1)
- **Assinatura:** `def __init__(self, on_transform, on_select, parent: QWidget | None = None) -> None`
- **Mutações de estado (`self.*`):** `self._on_transform` (L48), `self._on_select` (L49), `self.blocks_provider` (L52), `self._last_pos` (L54)
- **Chamadas principais:** `super().__init__`, `self.setMouseTracking`, `self.setAlignment`, `self.setSizePolicy`, `self.setMinimumSize`, `super`

##### `DragPreviewLabel.set_frame_pixmap` (`L61–L63`, 3 linhas, CC=1)
- **Assinatura:** `def set_frame_pixmap(self, pix: QPixmap) -> None`
- **Mutações de estado (`self.*`):** `self._raw_pix` (L62)
- **Chamadas principais:** `self.update`

##### `DragPreviewLabel._pixmap_rect` (`L65–L72`, 8 linhas, CC=3)
- **Assinatura:** `def _pixmap_rect(self) -> QRectF`
- **Chamadas principais:** `min`, `QRectF`, `self._raw_pix.isNull`, `float`, `self.width`, `self.height`, `self._raw_pix.width`, `self._raw_pix.height`, `max`

##### `DragPreviewLabel._block_rect_px` (`L74–L82`, 9 linhas, CC=1)
- **Assinatura:** `def _block_rect_px(self, blk: batch_create.TextBlock) -> QRectF`
- **Chamadas principais:** `self._pixmap_rect`, `QRectF`, `max`, `pr.x`, `pr.y`, `pr.width`, `pr.height`

##### `DragPreviewLabel._near_corner` (`L84–L88`, 5 linhas, CC=3)
- **Assinatura:** `def _near_corner(self, pos, rect: QRectF) -> bool`
- **Chamadas principais:** `rect.topLeft`, `rect.topRight`, `rect.bottomLeft`, `rect.bottomRight`, `(pos - pt).manhattanLength`

##### `DragPreviewLabel.mousePressEvent` (`L90–L119`, 30 linhas, CC=9) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def mousePressEvent(self, ev) -> None`
- **Mutações de estado (`self.*`):** `self._last_pos` (L94), `self._mode` (L114), `self.selected_kind` (L116), `self.selected_block` (L106)
- **Chamadas principais:** `ev.position`, `self.blocks_provider`, `range`, `self._pixmap_rect`, `self.update`, `ev.button`, `self._block_rect_px`, `self._near_corner`, `self._block_rect_px(blocks[idx]).contains`, `self._on_select`, `len`
- **Desvios condicionais:** `L91: if ev.button() != Qt.MouseButton.LeftButton`, `L97: if self.selected_kind == 'text' and 0 <= self.selected_blo`, `L113: if self.selected_kind == 'photo' and self._near_corner(pos`, `L99: if self._near_corner(pos, r)`, `L104: if self._block_rect_px(blocks[idx]).contains(pos)`

##### `DragPreviewLabel.mouseMoveEvent` (`L121–L128`, 8 linhas, CC=4)
- **Assinatura:** `def mouseMoveEvent(self, ev) -> None`
- **Mutações de estado (`self.*`):** `self._last_pos` (L127)
- **Chamadas principais:** `ev.position`, `self._pixmap_rect`, `self._on_transform`, `ev.buttons`, `max`, `cur.x`, `self._last_pos.x`, `pr.width`, `cur.y`, `self._last_pos.y`, `pr.height`

##### `DragPreviewLabel.mouseReleaseEvent` (`L130–L132`, 3 linhas, CC=1)
- **Assinatura:** `def mouseReleaseEvent(self, ev) -> None`
- **Mutações de estado (`self.*`):** `self._last_pos` (L131), `self._mode` (L132)

##### `DragPreviewLabel.paintEvent` (`L134–L169`, 36 linhas, CC=6) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def paintEvent(self, ev) -> None`
- **Chamadas principais:** `QPainter`, `p.setRenderHint`, `self._pixmap_rect`, `QPainterPath`, `path.addRoundedRect`, `p.save`, `p.setClipPath`, `p.drawPixmap`, `p.restore`, `p.setPen`, `p.drawRoundedRect`, `self.blocks_provider`, `p.setBrush`, `self._raw_pix.isNull`, `p.drawText`, `pr.toRect`, `QPen`, `self._block_rect_px`, `pr.adjusted`, `QColor`, `rect.topLeft`, `rect.topRight`
- **Desvios condicionais:** `L139: if self._raw_pix is None or self._raw_pix.isNull()`, `L157: if self.selected_kind == 'text'`, `L158: if not 0 <= self.selected_block < len(blocks)`

#### Classe `BatchCreatePage(QWidget)` (`L172–L1320`, 1149 linhas, 45 métodos)

##### `BatchCreatePage.__init__` (`L173–L578`, 406 linhas, CC=5) — **Alertas:** METODO_LONGO(406L)
- **Assinatura:** `def __init__(self, parent: QWidget | None = None) -> None`
- **Mutações de estado (`self.*`):** `self.pool` (L181), `self._preview_timer` (L184), `self._play_timer` (L192), `self._media_player` (L196), `self._audio_output` (L197), `self.top_title_lbl` (L220), `self.top_pct_lbl` (L222), `self.img_list` (L260), `self.aud_list` (L286), `self.cap_list` (L310), `self.pair_mode` (L337), `self.queue_list` (L354), `self.btn_sel_img` (L384), `self.hook_lbl` (L398), `self.risk_lbl` (L407), `self.preview_lbl` (L417), `self.btn_play` (L428), `self.player_time_lbl` (L433), `self.fold_lbl` (L436), `self.insp_tabs` (L463)
- **Chamadas principais:** `super().__init__`, `QThreadPool.globalInstance`, `QTimer`, `self._preview_timer.setSingleShot`, `self._preview_timer.setInterval`, `self._preview_timer.timeout.connect`, `self._play_timer.setInterval`, `self._play_timer.timeout.connect`, `QVBoxLayout`, `outer.setContentsMargins`, `outer.setSpacing`, `QFrame`, `hdr_bar.setFixedHeight`, `hdr_bar.setStyleSheet`, `QHBoxLayout`, `hb.setContentsMargins`, `hb.setSpacing`, `QLabel`, `self.top_title_lbl.setStyleSheet`, `self.top_pct_lbl.setStyleSheet`, `hb.addWidget`, `hb.addStretch`
- **Sinais Qt conectados:** `self._preview_timer.timeout.connect(self._render_preview_now)` (L187), `self._play_timer.timeout.connect(self._on_player_tick)` (L194), `b_gem_top.clicked.connect(self._generate_captions_gemini)` (L257), `self.img_list.itemDoubleClicked.connect(self._assign_image_from_grid)` (L268), `b_add_i.clicked.connect(self._add_images)` (L272), `b_clr_i.clicked.connect(self._clear_images)` (L274), `b_add_a.clicked.connect(self._add_audios)` (L289), `b_reels_a.clicked.connect(self._load_audios_from_reels_dir)` (L292), `b_clr_a.clicked.connect(self._clear_audios)` (L294), `b_gem_c.clicked.connect(self._generate_captions_gemini)` (L309), `b_imp_c.clicked.connect(self._import_captions)` (L314), `b_exp_c.clicked.connect(self._export_captions)` (L317), `b_clr_c.clicked.connect(self._clear_captions)` (L319), `b_proj_c.clicked.connect(self._apply_captions_to_reelsproj)` (L325), `b_build.clicked.connect(self._rebuild_queue)` (L342)
- **Concorrência / Timers:** `QThreadPool.globalInstance` (L181), `QTimer` (L184), `QTimer` (L192)
- **Blocos try/except neste escopo:** L205 (`Exception`)

##### `BatchCreatePage._current_blocks` (`L580–L583`, 4 linhas, CC=2)
- **Assinatura:** `def _current_blocks(self) -> list[batch_create.TextBlock]`
- **Chamadas principais:** `len`, `self.items[self.current_idx].ensure_blocks`

##### `BatchCreatePage.set_profile` (`L585–L594`, 10 linhas, CC=6)
- **Assinatura:** `def set_profile(self, prof: profiles.ModelProfile | None) -> None`
- **Mutações de estado (`self.*`):** `self.profile` (L586)
- **Chamadas principais:** `self._refresh_lists`, `self.images.append`, `self.audios.append`
- **Desvios condicionais:** `L587: if prof`, `L589: if p not in self.images`, `L592: if a not in self.audios`

##### `BatchCreatePage._thumb_icon_cached` (`L596–L611`, 16 linhas, CC=5)
- **Assinatura:** `def _thumb_icon_cached(self, path: str, w: int, h: int) -> QIcon | None`
- **Chamadas principais:** `self._thumb_cache.get`, `batch_create._load_photo_cached`, `ui_common.thumb_icon`
- **Blocos try/except neste escopo:** L610 (`Exception`)

##### `BatchCreatePage._run_async` (`L613–L634`, 22 linhas, CC=3)
- **Assinatura:** `def _run_async(self, fn, on_done, on_error = None) -> None`
- **Chamadas principais:** `ui_common.Worker`, `self._active_workers.append`, `w.signals.done.connect`, `w.signals.failed.connect`, `self.pool.start`, `_cleanup`, `on_done`, `self._active_workers.remove`, `on_error`, `QMessageBox.warning`
- **Sinais Qt conectados:** `w.signals.done.connect(_ok)` (L632), `w.signals.failed.connect(_fail)` (L633)
- **Concorrência / Timers:** `ui_common.Worker` (L614), `self.pool.start` (L634)

##### `BatchCreatePage._refresh_lists` (`L636–L649`, 14 linhas, CC=5)
- **Assinatura:** `def _refresh_lists(self) -> None`
- **Chamadas principais:** `self.aud_list.clear`, `self.img_list.clear`, `self.cap_list.clear`, `self.aud_list.addItem`, `QListWidgetItem`, `self._thumb_icon_cached`, `self.img_list.addItem`, `self.cap_list.addItem`, `it.setIcon`, `Path`

##### `BatchCreatePage._add_audios` (`L651–L660`, 10 linhas, CC=4)
- **Assinatura:** `def _add_audios(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileNames`, `self.audios.extend`, `self._refresh_lists`

##### `BatchCreatePage._load_audios_from_reels_dir` (`L662–L680`, 19 linhas, CC=6)
- **Assinatura:** `def _load_audios_from_reels_dir(self) -> None`
- **Chamadas principais:** `batch_create.list_reels_audio_sources`, `self._refresh_lists`, `self.fold_lbl.setText`, `QMessageBox.information`, `batch_create.link_reels_audios`, `self._refresh_queue`, `self.audios.append`
- **Desvios condicionais:** `L664: if not found`, `L678: if linked`, `L673: if f not in self.audios`

##### `BatchCreatePage._clear_audios` (`L682–L684`, 3 linhas, CC=1)
- **Assinatura:** `def _clear_audios(self) -> None`
- **Chamadas principais:** `self.audios.clear`, `self._refresh_lists`

##### `BatchCreatePage._add_images` (`L686–L690`, 5 linhas, CC=4)
- **Assinatura:** `def _add_images(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileNames`, `self.images.extend`, `self._refresh_lists`

##### `BatchCreatePage._clear_images` (`L692–L694`, 3 linhas, CC=1)
- **Assinatura:** `def _clear_images(self) -> None`
- **Chamadas principais:** `self.images.clear`, `self._refresh_lists`

##### `BatchCreatePage._import_captions` (`L696–L707`, 12 linhas, CC=2)
- **Assinatura:** `def _import_captions(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileName`, `batch_create.load_captions_file`, `self.captions.extend`, `self._refresh_lists`, `self.fold_lbl.setText`, `len`, `Path`

##### `BatchCreatePage._export_captions` (`L709–L728`, 20 linhas, CC=12) — **Alertas:** ALTA_COMPLEXIDADE(CC=12)
- **Assinatura:** `def _export_captions(self) -> None`
- **Chamadas principais:** `list`, `QFileDialog.getSaveFileName`, `QMessageBox.information`, `str`, `batch_create.export_captions_file`, `self.fold_lbl.setText`, `'\n'.join`, `c.strip`, `len`, `it.ensure_blocks`, `b.text.strip`
- **Desvios condicionais:** `L711: if not caps and self.items`, `L717: if not caps`, `L726: if f`

##### `BatchCreatePage._apply_captions_to_reelsproj` (`L730–L754`, 25 linhas, CC=4)
- **Assinatura:** `def _apply_captions_to_reelsproj(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileName`, `str`, `batch_create.import_captions_into_reelsproj`, `self.fold_lbl.setText`, `QMessageBox.warning`
- **Blocos try/except neste escopo:** L753 (`Exception`)

##### `BatchCreatePage._clear_captions` (`L756–L758`, 3 linhas, CC=1)
- **Assinatura:** `def _clear_captions(self) -> None`
- **Chamadas principais:** `self.captions.clear`, `self._refresh_lists`

##### `BatchCreatePage._generate_captions_gemini` (`L760–L776`, 17 linhas, CC=2)
- **Assinatura:** `def _generate_captions_gemini(self) -> None`
- **Chamadas principais:** `self.fold_lbl.setText`, `self._run_async`, `QMessageBox.warning`, `self.captions.extend`, `self._refresh_lists`, `gemini_helper.generate_captions`, `len`

##### `BatchCreatePage._ai_match_batch` (`L778–L816`, 39 linhas, CC=14) — **Alertas:** ALTA_COMPLEXIDADE(CC=14)
- **Assinatura:** `def _ai_match_batch(self) -> None`
- **Mutações de estado (`self.*`):** `self.items` (L797)
- **Chamadas principais:** `self.fold_lbl.setText`, `self._run_async`, `QMessageBox.warning`, `list`, `'\n• '.join`, `res.get`, `self._refresh_queue`, `QMessageBox.information`, `gemini_helper.recommend_batch_matches`, `_safe_idx`, `self.items.append`, `isinstance`, `c.get`, `len`, `batch_create.BatchItem`, `int`
- **Desvios condicionais:** `L779: if not self.profile or not self.images`, `L788: if combos`, `L809: if dicas`, `L790: if val is None or size <= 0`, `L799: if not isinstance(c, dict)`
- **Blocos try/except neste escopo:** L794 (`(TypeError, ValueError)`)

##### `BatchCreatePage._rebuild_queue` (`L818–L822`, 5 linhas, CC=1)
- **Assinatura:** `def _rebuild_queue(self) -> None`
- **Mutações de estado (`self.*`):** `self.items` (L819)
- **Chamadas principais:** `batch_create.pair_batch_items`, `self._refresh_queue`, `self.pair_mode.currentData`

##### `BatchCreatePage._assign_image_from_grid` (`L824–L830`, 7 linhas, CC=3)
- **Assinatura:** `def _assign_image_from_grid(self, item: QListWidgetItem) -> None`
- **Chamadas principais:** `self.img_list.row`, `self._refresh_queue`, `self.queue_list.setCurrentRow`, `self._update_preview`, `len`

##### `BatchCreatePage._refresh_queue` (`L832–L846`, 15 linhas, CC=8)
- **Assinatura:** `def _refresh_queue(self) -> None`
- **Chamadas principais:** `self.queue_list.currentRow`, `self.queue_list.clear`, `enumerate`, `QListWidgetItem`, `self._thumb_icon_cached`, `self.queue_list.addItem`, `len`, `self.queue_list.setCurrentRow`, `getattr`, `li.setIcon`, `Path`
- **Desvios condicionais:** `L843: if 0 <= cur < len(self.items)`, `L840: if ic is not None`, `L845: if self.items`

##### `BatchCreatePage._select_item` (`L848–L859`, 12 linhas, CC=4)
- **Assinatura:** `def _select_item(self, row: int) -> None`
- **Mutações de estado (`self.*`):** `self.current_idx` (L851)
- **Chamadas principais:** `it.ensure_blocks`, `self._sync_inspector`, `self._update_preview`, `self._stop_audio_preview`, `len`

##### `BatchCreatePage._sync_inspector` (`L861–L890`, 30 linhas, CC=8)
- **Assinatura:** `def _sync_inspector(self) -> None`
- **Chamadas principais:** `it.ensure_blocks`, `self.txt_edit.setPlainText`, `self.sl_font.setValue`, `self.dur_mode.setCurrentIndex`, `self.dur_spin.setValue`, `self.kenburns_cb.setChecked`, `self.sl_scale.setValue`, `self.sl_rot.setValue`, `self.sl_hue.setValue`, `self.sl_sat.setValue`, `self.sl_lig.setValue`, `self.sl_bri.setValue`, `self.sl_con.setValue`, `self.cb_flip_h.setChecked`, `self.cb_flip_v.setChecked`, `w.blockSignals`, `int`, `len`, `round`
- **Desvios condicionais:** `L862: if not 0 <= self.current_idx < len(self.items)`

##### `BatchCreatePage._on_text_edited` (`L892–L899`, 8 linhas, CC=2)
- **Assinatura:** `def _on_text_edited(self) -> None`
- **Chamadas principais:** `self._current_blocks`, `self.txt_edit.toPlainText`, `self._update_preview`, `self.sl_font.s.value`, `len`

##### `BatchCreatePage._on_photo_edited` (`L901–L914`, 14 linhas, CC=2)
- **Assinatura:** `def _on_photo_edited(self) -> None`
- **Chamadas principais:** `float`, `self.cb_flip_h.isChecked`, `self.cb_flip_v.isChecked`, `self._update_preview`, `self.sl_scale.s.value`, `self.sl_rot.s.value`, `self.sl_hue.s.value`, `self.sl_sat.s.value`, `self.sl_lig.s.value`, `self.sl_bri.s.value`, `self.sl_con.s.value`, `len`

##### `BatchCreatePage._on_export_opts_edited` (`L916–L923`, 8 linhas, CC=2)
- **Assinatura:** `def _on_export_opts_edited(self) -> None`
- **Chamadas principais:** `self.dur_mode.currentData`, `self.dur_spin.value`, `self.kenburns_cb.isChecked`, `self._update_preview`, `len`

##### `BatchCreatePage._select_photo_field` (`L925–L934`, 10 linhas, CC=2)
- **Assinatura:** `def _select_photo_field(self) -> None`
- **Chamadas principais:** `self.btn_sel_img.setChecked`, `self.insp_tabs.setCurrentIndex`, `self.preview_lbl.update`, `self._sync_inspector`, `self.fold_lbl.setText`, `len`

##### `BatchCreatePage._add_text_block` (`L936–L947`, 12 linhas, CC=2)
- **Assinatura:** `def _add_text_block(self) -> None`
- **Chamadas principais:** `it.ensure_blocks`, `blocks.append`, `self.btn_sel_img.setChecked`, `self.insp_tabs.setCurrentIndex`, `self._sync_inspector`, `self._update_preview`, `batch_create.TextBlock`, `len`

##### `BatchCreatePage._remove_text_block` (`L949–L955`, 7 linhas, CC=2)
- **Assinatura:** `def _remove_text_block(self) -> None`
- **Chamadas principais:** `self._current_blocks`, `len`, `blocks.pop`, `max`, `self._sync_inspector`, `self._update_preview`

##### `BatchCreatePage._pick_text_color` (`L957–L965`, 9 linhas, CC=3)
- **Assinatura:** `def _pick_text_color(self) -> None`
- **Chamadas principais:** `self._current_blocks`, `QColorDialog.getColor`, `col.isValid`, `QColor`, `self._update_preview`, `len`, `col.red`, `col.green`, `col.blue`

##### `BatchCreatePage._on_preview_select` (`L967–L973`, 7 linhas, CC=2)
- **Assinatura:** `def _on_preview_select(self, kind: str, idx: int) -> None`
- **Chamadas principais:** `self.btn_sel_img.setChecked`, `self._sync_inspector`, `self.insp_tabs.setCurrentIndex`

##### `BatchCreatePage._on_preview_transform` (`L975–L995`, 21 linhas, CC=6)
- **Assinatura:** `def _on_preview_transform(self, kind: str, blk_idx: int, mode: str, dx: float, dy: float) -> None`
- **Chamadas principais:** `self._sync_inspector`, `self._update_preview`, `it.ensure_blocks`, `len`, `max`, `min`
- **Desvios condicionais:** `L976: if not 0 <= self.current_idx < len(self.items)`, `L979: if kind == 'photo'`, `L980: if mode == 'resize'`, `L987: if 0 <= blk_idx < len(blocks)`, `L989: if mode == 'resize'`

##### `BatchCreatePage._center_selected` (`L997–L1008`, 12 linhas, CC=4)
- **Assinatura:** `def _center_selected(self) -> None`
- **Chamadas principais:** `self._update_preview`, `it.ensure_blocks`, `len`

##### `BatchCreatePage._apply_to_all` (`L1010–L1028`, 19 linhas, CC=7)
- **Assinatura:** `def _apply_to_all(self) -> None`
- **Chamadas principais:** `QMessageBox.information`, `replace`, `len`, `enumerate`, `it.ensure_blocks`
- **Desvios condicionais:** `L1011: if not 0 <= self.current_idx < len(self.items)`, `L1015: if it is src`, `L1021: if src.text_blocks`, `L1023: if idx < len(src.text_blocks)`

##### `BatchCreatePage._reset_photo_adj` (`L1030–L1034`, 5 linhas, CC=2)
- **Assinatura:** `def _reset_photo_adj(self) -> None`
- **Chamadas principais:** `len`, `photo_editor.PhotoAdjustments`, `self._sync_inspector`, `self._update_preview`

##### `BatchCreatePage._rewrite_current_caption` (`L1036–L1046`, 11 linhas, CC=3)
- **Assinatura:** `def _rewrite_current_caption(self) -> None`
- **Chamadas principais:** `self.txt_edit.toPlainText`, `self.fold_lbl.setText`, `self._run_async`, `gemini_helper.rewrite_caption`, `self.txt_edit.setPlainText`, `len`, `QMessageBox.warning`

##### `BatchCreatePage._update_preview` (`L1048–L1050`, 3 linhas, CC=2)
- **Assinatura:** `def _update_preview(self) -> None`
- **Chamadas principais:** `self._preview_timer.isActive`, `self._preview_timer.start`

##### `BatchCreatePage._stop_audio_preview` (`L1052–L1060`, 9 linhas, CC=3) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _stop_audio_preview(self) -> None`
- **Mutações de estado (`self.*`):** `self._playing` (L1053)
- **Chamadas principais:** `self.btn_play.setText`, `self._play_timer.stop`, `self._media_player.stop`
- **Blocos try/except neste escopo:** L1059 (`Exception` [SILENCIOSO])

##### `BatchCreatePage._toggle_play` (`L1062–L1084`, 23 linhas, CC=10)
- **Assinatura:** `def _toggle_play(self) -> None`
- **Mutações de estado (`self.*`):** `self._playing` (L1066), `self._play_elapsed` (L1068)
- **Chamadas principais:** `self.btn_play.setText`, `self._play_timer.start`, `self._stop_audio_preview`, `len`, `batch_create.resolve_audio_source`, `Path(resolved).exists`, `self._media_player.setSource`, `self._media_player.play`, `self.fold_lbl.setText`, `Path`, `QUrl.fromLocalFile`
- **Desvios condicionais:** `L1063: if self._playing`, `L1071: if 0 <= self.current_idx < len(self.items)`, `L1074: if resolved and Path(resolved).exists() and (self._media_p`, `L1083: if not resolved or not Path(resolved).exists()`
- **Blocos try/except neste escopo:** L1081 (`Exception`)

##### `BatchCreatePage._on_player_tick` (`L1086–L1096`, 11 linhas, CC=4) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _on_player_tick(self) -> None`
- **Mutações de estado (`self.*`):** `self._play_elapsed` (L1089)
- **Chamadas principais:** `self._update_player_time_label`, `self._media_player.setPosition`, `self._media_player.play`
- **Blocos try/except neste escopo:** L1094 (`Exception` [SILENCIOSO])

##### `BatchCreatePage._update_player_time_label` (`L1098–L1101`, 4 linhas, CC=1)
- **Assinatura:** `def _update_player_time_label(self) -> None`
- **Chamadas principais:** `divmod`, `self.player_time_lbl.setText`, `int`

##### `BatchCreatePage._render_preview_now` (`L1103–L1142`, 40 linhas, CC=13) — **Alertas:** ALTA_COMPLEXIDADE(CC=13)
- **Assinatura:** `def _render_preview_now(self) -> None`
- **Mutações de estado (`self.*`):** `self._play_total` (L1117)
- **Chamadas principais:** `batch_create.preview_batch_item`, `ui_common.to_qimage`, `self.preview_lbl.set_frame_pixmap`, `' '.join`, `ig_skills.score_hook`, `self.hook_lbl.setText`, `self.hook_lbl.setToolTip`, `bool`, `max`, `self._update_player_time_label`, `ig_skills.score_risk`, `self.risk_lbl.setText`, `self.risk_lbl.setToolTip`, `self.risk_lbl.setStyleSheet`, `ig_skills.feed_fold_preview`, `self.fold_lbl.setText`, `QPixmap.fromImage`, `float`, `self.top_title_lbl.setText`, `int`, `self.top_pct_lbl.setText`, `len`
- **Desvios condicionais:** `L1104: if not 0 <= self.current_idx < len(self.items)`, `L1128: if r_score >= 60`, `L1138: if self.profile`, `L1140: if self.items`, `L1130: if r_score >= 30`

##### `BatchCreatePage._open_emoji_picker` (`L1144–L1165`, 22 linhas, CC=4)
- **Assinatura:** `def _open_emoji_picker(self) -> None`
- **Chamadas principais:** `QMenu`, `QWidget`, `QGridLayout`, `grid.setSpacing`, `grid.setContentsMargins`, `enumerate`, `QWidgetAction`, `act.setDefaultWidget`, `menu.addAction`, `menu.exec`, `QPushButton`, `b.setFixedSize`, `b.setStyleSheet`, `b.clicked.connect`, `grid.addWidget`, `QCursor.pos`, `_emojis.all_emojis`, `self.txt_edit.insertPlainText`, `menu.close`
- **Sinais Qt conectados:** `b.clicked.connect(lambda _=False, ch=em: (self.txt_edit.insertPlainText(c)` (L1160)

##### `BatchCreatePage._export_all` (`L1167–L1235`, 69 linhas, CC=10)
- **Assinatura:** `def _export_all(self) -> None`
- **Chamadas principais:** `QFileDialog.getExistingDirectory`, `list`, `' '.join`, `core.prewarm_emojis`, `len`, `self.clean_cb.isChecked`, `self.anti_copy_ctrl.get_config`, `self.btn_export.setEnabled`, `self.prog.setMaximum`, `self.prog.setValue`, `self.fold_lbl.setText`, `self._refresh_queue`, `ui_common.Worker`, `self._active_workers.append`, `w.signals.progress.connect`, `w.signals.done.connect`, `w.signals.failed.connect`, `self.pool.start`, `QMessageBox.warning`, `enumerate`, `int`, `self.top_pct_lbl.setText`
- **Desvios condicionais:** `L1168: if not self.items`, `L1172: if not out_dir`, `L1207: if w in self._active_workers`, `L1196: if ac_cfg.enabled`, `L1199: if w is not None`
- **Sinais Qt conectados:** `w.signals.progress.connect(_prog)` (L1232), `w.signals.done.connect(_done)` (L1233), `w.signals.failed.connect(_fail)` (L1234)
- **Concorrência / Timers:** `ui_common.Worker` (L1203), `self.pool.start` (L1235)

##### `BatchCreatePage.export_state` (`L1237–L1271`, 35 linhas, CC=6)
- **Assinatura:** `def export_state(self, base: Path) -> dict`
- **Docstring:** Serializa áudios, imagens, legendas e fila completa do Criar em Lote com caminhos relativos.
- **Chamadas principais:** `serialized_items.append`, `list`, `self.pair_mode.currentData`, `_proj._rel`, `float`, `it.ensure_blocks`, `bool`, `asdict`

##### `BatchCreatePage.import_state` (`L1273–L1320`, 48 linhas, CC=17) — **Alertas:** ALTA_COMPLEXIDADE(CC=17)
- **Assinatura:** `def import_state(self, state: dict, base: Path) -> None`
- **Docstring:** Restaura áudios, imagens, legendas e fila completa do Criar em Lote.
- **Mutações de estado (`self.*`):** `self.audios` (L1279), `self.images` (L1280), `self.captions` (L1281), `self.items` (L1318)
- **Chamadas principais:** `state.get`, `set`, `self._refresh_lists`, `self._refresh_queue`, `isinstance`, `_proj._abs`, `str`, `self.pair_mode.findData`, `photo_editor.PhotoAdjustments.__dataclass_fields__.keys`, `photo_editor.PhotoAdjustments`, `raw.get`, `loaded_items.append`, `self.pair_mode.setCurrentIndex`, `b.get`, `blocks.append`, `batch_create.BatchItem`, `(raw.get('photo_adj') or {}).items`, `batch_create.TextBlock`, `float`, `bool`, `len`, `int`
- **Desvios condicionais:** `L1277: if not isinstance(state, dict)`, `L1283: if pm`, `L1285: if idx >= 0`, `L1291: if not isinstance(raw, dict)`, `L1297: if not isinstance(b, dict)`

### 5.7. `core.py` (2235 linhas | 94,786 bytes)

- **Propósito do módulo:** Editor de Reels em massa — lógica de processamento (vídeo, imagem e metadados).
- **Importa módulos internos (0):** Nenhum
- **Importa externos/stdlib (17):** `PIL (Image, ImageDraw, ImageFont, ImageOps)`, `__future__ (annotations)`, `base64`, `cv2`, `dataclasses (asdict, dataclass, field)`, `functools (lru_cache)`, `json`, `numpy`, `os`, `pathlib (Path)`, `random`, `re`, `shutil`, `subprocess`, `sys`, `tempfile`, `typing (Callable)`
- **Importado por (16):** `anti_copy.py`, `app.py`, `batch_create.py`, `batch_ui.py`, `photo_editor.py`, `processar.py`, `projeto.py`, `scene_splitter_ui.py`, `swap_video_ui.py`, `tests/test_cut_detection.py`, `tests/test_emojis.py`, `tests/test_projeto.py`, `tests/test_text_detection.py`, `tests/test_video_and_flow.py`, `ui_common.py`, `video_tools.py`
- **Constantes de módulo:** `RES_DIR` (L21), `NO_WINDOW` (L22), `VIDEO_EXT` (L24), `IMAGE_EXT` (L25), `_HW_ENCODERS` (L28), `FFMPEG` (L40), `FFPROBE` (L41), `EXIFTOOL` (L54), `_FONT_DIRS` (L980), `_EMOJI_FALLBACK` (L1433), `_STD_FPS_VALUES` (L1912)
- **Resumo de estrutura:** 6 classe(s), 72 função(ões) de topo, 16 bloco(s) `except` (13 genéricos, 9 silenciosos).
- **Diagnóstico do arquivo:** Arquivo monolítico (2235 linhas): recomenda-se fatiar em submódulos por responsabilidade. | 9 `except` silencioso(s) (L677, L1005, L1039, L1063, L1083, L1507, L1891, L1943, L1984): adicionar logging estruturado ou tratamento específico.

#### Mapa de Tratamento de Exceções (`try/except`)
- `L95–L96`: `Exception` *(genérico)* — contexto: `return float(num) / float(den) if float(den) else 0.0`
- `L677–L678`: `cv2.error` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `cv2.grabCut(crop, gm, (1, 1, crop.shape[1] - 2, crop.shape[0] - 2), bgd, fgd, 3, cv2.GC_IN`
- `L1005–L1006`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return out`
- `L1039–L1040`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return str(p)`
- `L1063–L1064`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return ImageFont.truetype(p, size)`
- `L1067–L1068`: `TypeError` — contexto: `return ImageFont.load_default(size=size)`
- `L1083–L1084`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return ImageFont.truetype(p, sz)`
- `L1310–L1311`: `Exception` *(genérico)* — contexto: `cap100 = max(1, b[3] - b[1])`
- `L1428–L1429`: `Exception` *(genérico)* — contexto: `return im.crop(bb) if bb else None`
- `L1465–L1466`: `Exception` *(genérico)* — contexto: `return im.crop(bb)`
- `L1507–L1508`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return crop`
- `L1891–L1892`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return list(opts)`
- `L1919–L1920`: `Exception` *(genérico)* — contexto: `val = float(fps or default)`
- `L1943–L1944`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return list(opts)`
- `L1984–L1985`: `OSError` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `idx = end`
- `L2014–L2015`: `Exception` *(genérico)* — contexto: `return {k: str(v) for k, v in arr[0].items() if not k.startswith("SourceFile")}`

#### Classe `Cancelled(Exception)` (`L57–L58`, 2 linhas, 0 métodos)
- **Descrição:** Sinaliza cancelamento solicitado pelo usuário.

#### Classe `VideoInfo` (`L62–L67`, 6 linhas, 0 métodos)

#### Classe `TextSettings` (`L230–L248`, 19 linhas, 0 métodos)

#### Classe `ComposeCache` (`L1728–L1780`, 53 linhas, 3 métodos)
- **Descrição:** Reaproveita a máscara da frase enquanto a área da frase não muda.

##### `ComposeCache.__init__` (`L1731–L1733`, 3 linhas, CC=1)
- **Assinatura:** `def __init__(self) -> None`

##### `ComposeCache._same` (`L1736–L1742`, 7 linhas, CC=2)
- **Assinatura:** `def _same(a: np.ndarray, b: np.ndarray) -> bool`
- **Chamadas principais:** `cv2.absdiff(a, b).max`, `int`, `max`, `cv2.absdiff`, `(diff > 28).sum`

##### `ComposeCache.compose` (`L1744–L1780`, 37 linhas, CC=12) — **Alertas:** ALTA_COMPLEXIDADE(CC=12), SEM_DOCSTRING
- **Assinatura:** `def compose(self, new_bg_bgr: np.ndarray, orig_frame_bgr: np.ndarray, settings: TextSettings, text_layer: np.ndarray | None = None, with_outline: bool = True) -> np.ndarray`
- **Mutações de estado (`self.*`):** `self.last_out` (L1779)
- **Chamadas principais:** `new_bg_bgr.copy`, `enumerate`, `apply_layer`, `_clip_box`, `self.boxes.get`, `_paste_box`, `uses_rewrite`, `self._same`, `is_fix_box`, `_fix_alpha`, `_box_alpha`, `roi.copy`
- **Desvios condicionais:** `L1754: if settings.mode == 'copy'`, `L1777: if text_layer is not None and (settings.mode == 'write' or`, `L1756: if uses_rewrite(settings) and (not is_fix_box(box))`, `L1759: if clipped is None`, `L1765: if cached is not None and self._same(cached[0], roi)`, `L1768: if is_fix_box(box)`

#### Classe `Job` (`L1784–L1797`, 14 linhas, 1 métodos)

##### `Job.to_dict` (`L1794–L1797`, 4 linhas, CC=1)
- **Assinatura:** `def to_dict(self) -> dict`
- **Chamadas principais:** `asdict`, `d.pop`

#### Classe `Watermark` (`L1801–L1806`, 6 linhas, 0 métodos)

#### Funções de Topo do Módulo

##### `_find_tool` (`L31–L37`, 7 linhas, CC=6)
- **Assinatura:** `def _find_tool(name: str) -> str`
- **Chamadas principais:** `cand.exists`, `shutil.which`, `str`, `name.endswith`
- **Desvios condicionais:** `L35: if cand.exists()`
- **Operações de I/O / Subprocesso:** `shutil.which` (L37)

##### `_find_exiftool` (`L44–L51`, 8 linhas, CC=6)
- **Assinatura:** `def _find_exiftool() -> str | None`
- **Chamadas principais:** `shutil.which`, `cand.exists`, `str`
- **Desvios condicionais:** `L49: if cand.exists()`
- **Operações de I/O / Subprocesso:** `shutil.which` (L51), `shutil.which` (L51)

##### `probe` (`L70–L103`, 34 linhas, CC=13) — **Alertas:** ALTA_COMPLEXIDADE(CC=13)
- **Assinatura:** `def probe(path: str | Path) -> VideoInfo`
- **Docstring:** Lê dimensões, FPS, duração e presença de áudio via ffprobe.
- **Chamadas principais:** `subprocess.run`, `json.loads`, `data.get`, `next`, `int`, `float`, `any`, `VideoInfo`, `str`, `ValueError`, `rate`, `vstream.get`, `val.split`, `data.get('format', {}).get`, `round`, `s.get`
- **Desvios condicionais:** `L86: if vstream is None`, `L90: if not val or val == '0/0'`
- **Operações de I/O / Subprocesso:** `subprocess.run` (L79)
- **Blocos try/except neste escopo:** L95 (`Exception`)

##### `read_frame` (`L106–L116`, 11 linhas, CC=3)
- **Assinatura:** `def read_frame(path: str | Path, t: float) -> np.ndarray | None`
- **Docstring:** Lê um quadro (BGR) no tempo t (segundos) para pré-visualização.
- **Chamadas principais:** `cv2.VideoCapture`, `str`, `cap.isOpened`, `cap.set`, `cap.read`, `cap.release`, `max`

##### `_ffmpeg_frames` (`L119–L145`, 27 linhas, CC=8)
- **Assinatura:** `def _ffmpeg_frames(path: str | Path, w: int, h: int, vf: str, extra_args: list[str] | None = None, pix_fmt: str = 'bgr24')`
- **Docstring:** Gera quadros crus (numpy) decodificados pelo ffmpeg.
- **Chamadas principais:** `subprocess.Popen`, `str`, `proc.wait`, `proc.stdout.read`, `np.frombuffer`, `proc.stdout.close`, `proc.poll`, `proc.kill`, `len`, `arr.reshape`
- **Desvios condicionais:** `L141: if proc.stdout`, `L143: if proc.poll() is None`, `L136: if len(raw) < frame_bytes`
- **Operações de I/O / Subprocesso:** `subprocess.Popen` (L131)

##### `detect_cut` (`L148–L177`, 30 linhas, CC=13) — **Alertas:** ALTA_COMPLEXIDADE(CC=13)
- **Assinatura:** `def detect_cut(path: str | Path, info: VideoInfo | None = None, search: float = 20.0) -> float`
- **Docstring:** Momento (s) em que a foto do começo acaba e entra o vídeo. Igual ao original: a foto é parada, então compara cada quadro com um quadro de referência da própria foto (o 4º quadro, já depois de qualquer fade-in do texto) e conta a FRAÇÃO de pixels que mudaram de
- **Chamadas principais:** `min`, `list`, `frames[min(3, len(frames) - 1)].astype`, `next`, `round`, `probe`, `_ffmpeg_frames`, `len`, `float`, `np.mean`, `np.median`, `enumerate`, `str`, `np.abs`, `max`, `f.astype`
- **Desvios condicionais:** `L163: if len(frames) < 4`, `L169: if hit is None`

##### `load_photo` (`L180–L184`, 5 linhas, CC=2)
- **Assinatura:** `def load_photo(path: str | Path) -> np.ndarray`
- **Docstring:** Carrega foto corrigindo orientação EXIF e converte para BGR.
- **Chamadas principais:** `Image.open`, `ImageOps.exif_transpose(im).convert`, `cv2.cvtColor`, `np.asarray`, `ImageOps.exif_transpose`

##### `fit_photo` (`L187–L226`, 40 linhas, CC=8)
- **Assinatura:** `def fit_photo(photo_bgr: np.ndarray, w: int, h: int, mode: str = 'cover', pos_y: float = 0.5, zoom: float = 1.0) -> np.ndarray`
- **Docstring:** Encaixa a foto no tamanho (w, h). cover = preenche cortando; blur = inteira com fundo desfocado.
- **Chamadas principais:** `max`, `cv2.resize`, `resized[y0:y0 + h, x0:x0 + w].copy`, `np.zeros`, `fit_photo`, `cv2.GaussianBlur`, `bg.copy`, `int`, `min`, `round`
- **Desvios condicionais:** `L197: if pw == 0 or ph == 0`, `L200: if mode == 'blur'`, `L215: if cw > 0 and ch > 0`

##### `auto_text_boxes` (`L251–L415`, 165 linhas, CC=73) — **Alertas:** METODO_LONGO(165L), ALTA_COMPLEXIDADE(CC=73)
- **Assinatura:** `def auto_text_boxes(frame_bgr: np.ndarray) -> list[tuple[int, int, int, int]]`
- **Docstring:** Acha TODAS as frases: letras claras com borda escura (contorno/sombra), alinhadas em linhas. Mesma lógica do programa original: 1) candidatos: manchas claras e pouco coloridas do tamanho de letra (tamanho relativo à altura do vídeo, sem limites fixos em pixels
- **Chamadas principais:** `cv2.cvtColor`, `frame_bgr.min(axis=2).astype`, `frame_bgr.max(axis=2).astype`, `((mn > 195) & (mx - mn < 60)).astype`, `np.ones`, `candidates`, `letters.sort`, `float`, `good.sort`, `out.extend`, `max`, `cv2.connectedComponentsWithStats`, `range`, `_stroke_half`, `_strip_wide`, `len`, `min`, `good.append`, `np.median`, `any`, `out.append`, `frame_bgr.min`
- **Desvios condicionais:** `L299: if half <= 0`, `L309: if len(letters) < 2`, `L347: if not good`, `L303: if not any((L[0] < t[0] + t[2] and t[0] < L[0] + L[2] and `, `L327: if best is None`, `L337: if len(ln['l']) < 2`, `L342: if len(ln['l']) >= 3 and ln['x1'] - ln['x0'] < (y1 - y0) *`, `L344: if len(ln['l']) == 2 and any((t[2] > t[3] * 1.3 for t in l`, `L354: if len(ln['l']) != 1`, `L357: if not (0.65 * ref_h <= h <= 1.35 * ref_h and 0.25 * h <= `

##### `_strip_wide` (`L418–L433`, 16 linhas, CC=4)
- **Assinatura:** `def _strip_wide(mask: np.ndarray, half: float) -> np.ndarray`
- **Docstring:** Tira da máscara as áreas claras bem mais largas que o traço de uma letra. Roupa branca, parede ou céu encostados nas letras viravam uma mancha só com elas (e a letra inteira era descartada). Tudo que fica a mais de ~1,5 traço da borda é "fundo"; esse fundo é r
- **Chamadas principais:** `cv2.distanceTransform`, `(dt > half).astype`, `cv2.dilate`, `seeds.any`, `int`, `cv2.getStructuringElement`, `mask.any`, `np.ceil`

##### `_open2` (`L436–L440`, 5 linhas, CC=1)
- **Assinatura:** `def _open2(mask: np.ndarray) -> np.ndarray`
- **Docstring:** Abertura 2x2 sem deslocar a máscara (o morphologyEx do OpenCV com kernel par empurra tudo 1 px e acabava pegando o contorno de um dos lados das letras).
- **Chamadas principais:** `np.ones`, `cv2.dilate`, `cv2.erode`

##### `_otsu` (`L443–L454`, 12 linhas, CC=3)
- **Assinatura:** `def _otsu(vals: np.ndarray) -> float`
- **Chamadas principais:** `np.bincount(vals.astype(np.int64).ravel(), minlength=256).astype`, `hist.sum`, `np.cumsum`, `float`, `np.errstate`, `np.argmax`, `np.bincount`, `np.arange`, `np.isfinite`, `vals.astype(np.int64).ravel`, `vals.astype`

##### `_stroke_half` (`L457–L464`, 8 linhas, CC=4)
- **Assinatura:** `def _stroke_half(mask: np.ndarray, labels: np.ndarray, ids) -> float`
- **Docstring:** Meia-largura típica do traço das letras (máximo da distância à borda, mediana).
- **Chamadas principais:** `list`, `cv2.distanceTransform`, `float`, `dt[labels == i].max`, `np.median`

##### `_color_core` (`L467–L470`, 4 linhas, CC=1)
- **Assinatura:** `def _color_core(roi_bgr: np.ndarray, key_rgb: tuple[int, int, int], tolerance: int) -> np.ndarray`
- **Chamadas principais:** `np.array`, `np.abs(roi_bgr.astype(np.int16) - key).max`, `(d <= tolerance).astype`, `np.abs`, `roi_bgr.astype`

##### `outline_is_dark` (`L473–L496`, 24 linhas, CC=6)
- **Assinatura:** `def outline_is_dark(frame_bgr: np.ndarray, boxes: list[tuple[int, int, int, int]], key_rgb: tuple[int, int, int], tolerance: int) -> bool`
- **Docstring:** Decide sozinho se as letras têm contorno/sombra escura em volta (somando todas as caixas). Mede só em volta das letras de verdade (máscara da frase). Antes media em volta de tudo que era claro na caixa (roupa, parede), e frases com contorno ou sombra eram tida
- **Chamadas principais:** `_clip_box`, `_box_alpha`, `((alpha > 0.97) & (_color_core(roi, key_rgb, tolerance) > 0)).ast`, `cv2.cvtColor`, `int`, `is_fix_box`, `core.any`, `cv2.dilate`, `((lum < 95) & (ring > 0)).sum`, `ring.sum`, `np.ones`, `_color_core`
- **Desvios condicionais:** `L484: if clipped is None or is_fix_box(box)`, `L490: if not core.any()`

##### `_clip_box` (`L499–L505`, 7 linhas, CC=3)
- **Assinatura:** `def _clip_box(box: tuple[int, int, int, int], w: int, h: int) -> tuple[int, int, int, int] | None`
- **Chamadas principais:** `int`, `max`, `min`

##### `is_fix_box` (`L508–L515`, 8 linhas, CC=2)
- **Assinatura:** `def is_fix_box(box) -> bool`
- **Docstring:** Caixa de correção manual ([corrigir]): copia a área inteira do quadro original. Caixas normais são (x0, y0, x1, y1); a de correção tem um 5º valor verdadeiro, igual à caixa "inteira" do programa original. Pode ter 9 elementos (sx0, sy0, sx1, sy1, 1, dx0, dy0, 
- **Chamadas principais:** `bool`, `len`

##### `fix_box_dst` (`L518–L522`, 5 linhas, CC=3)
- **Assinatura:** `def fix_box_dst(box) -> tuple[int, int, int, int]`
- **Docstring:** Retângulo de destino (dx0, dy0, dx1, dy1) onde uma caixa de imagem é colada no resultado.
- **Chamadas principais:** `is_fix_box`, `int`, `len`

##### `inside_image` (`L525–L535`, 11 linhas, CC=5)
- **Assinatura:** `def inside_image(box, images: list) -> bool`
- **Docstring:** A caixa de frase está (pelo menos metade) dentro de alguma área de imagem marcada?
- **Chamadas principais:** `max`, `int`, `min`

##### `_fix_alpha` (`L538–L549`, 12 linhas, CC=2)
- **Assinatura:** `def _fix_alpha(shape: tuple[int, int]) -> np.ndarray`
- **Docstring:** Alpha da caixa de correção: área inteira, com borda suavizada de poucos pixels.
- **Chamadas principais:** `np.ones`, `max`, `enumerate`, `min`, `np.linspace`

##### `missing_hints` (`L552–L634`, 83 linhas, CC=30) — **Alertas:** METODO_LONGO(83L), ALTA_COMPLEXIDADE(CC=30)
- **Assinatura:** `def missing_hints(frame_bgr: np.ndarray, boxes: list, key_rgb: tuple[int, int, int] = (255, 255, 255), tolerance: int = 60, with_outline: bool = True) -> list[tuple[int, int, int, int]]`
- **Docstring:** Trechos que provavelmente faltaram na frase (ex.: emoji em cima de estampa). Procura, na faixa das linhas de texto de cada caixa, manchas coloridas ou claras do tamanho de uma letra/emoji, ao lado das letras, que ficaram de fora da máscara. Cada trecho volta c
- **Chamadas principais:** `is_fix_box`, `_clip_box`, `_box_alpha`, `(alpha > 0.5).astype`, `cv2.connectedComponentsWithStats`, `float`, `np.zeros`, `cv2.cvtColor`, `((hsv[:, :, 1] >= 90) & (hsv[:, :, 2] >= 70)).astype`, `cv2.morphologyEx`, `range`, `len`, `hints.append`, `np.percentile`, `min`, `np.ones`, `band[:, None].astype`, `np.unique`, `any`, `band[st[j, 1]:st[j, 1] + st[j, 3]].any`, `int`, `near.any`
- **Desvios condicionais:** `L569: if is_fix_box(box)`, `L572: if clipped is None`, `L581: if len(big) < 1`, `L589: if not real`, `L606: if a < 0.2 * lh * lh or h < 0.5 * lh or w < 0.4 * lh or (w`, `L609: if float(alpha[y:y + h, x:x + w][comp].mean()) > 0.3`, `L617: if not near.any()`, `L628: if total <= 0 or inside / total < 0.35`, `L632: if not covered`

##### `_gap_emojis` (`L637–L706`, 70 linhas, CC=40) — **Alertas:** ALTA_COMPLEXIDADE(CC=40), EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _gap_emojis(roi_bgr: np.ndarray, lst: np.ndarray, lh: float, out: np.ndarray, rects: list | None) -> None`
- **Docstring:** Emoji num buraco da linha (entre palavras, no começo ou no fim) sobre fundo colorido, onde a cor sozinha não separa o emoji da foto: recorta com GrabCut.
- **Chamadas principais:** `big.sort`, `len`, `sorted`, `int`, `zip`, `gaps.append`, `lines[-1].append`, `lines.append`, `min`, `max`, `((gm == cv2.GC_FGD) | (gm == cv2.GC_PR_FGD)).astype`, `cv2.connectedComponentsWithStats`, `np.isin`, `cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)[:, :, 1].astype`, `float`, `abs`, `out[y0:y1, x0:x1].any`, `np.zeros`, `cv2.grabCut`, `sum`, `sat[comp].mean`, `(~comp).any`
- **Desvios condicionais:** `L642: if len(big) < 2`, `L648: if lines and abs(cy - lines[-1][-1][0]) < lh * 0.6`, `L653: if len(ln) < 2`, `L661: if g1 - g0 >= 1.1 * lh`, `L668: if x1 - x0 < 0.8 * lh or y1 - y0 < 0.8 * lh or out[y0:y1, `, `L671: if float(cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)[:, :, 1].me`, `L681: if n < 2`, `L693: if x <= 0 or y <= 0 or x + w >= cw or (y + h >= ch)`, `L695: if not (0.85 * lh <= max(w, h) <= 2.2 * lh and 0.6 <= w / `, `L701: if s_in < 100 or s_in < s_out + 25`
- **Blocos try/except neste escopo:** L677 (`cv2.error` [SILENCIOSO])

##### `_emoji_mask` (`L709–L774`, 66 linhas, CC=22) — **Alertas:** ALTA_COMPLEXIDADE(CC=22)
- **Assinatura:** `def _emoji_mask(roi_bgr: np.ndarray, letters: np.ndarray, rects: list | None = None) -> np.ndarray`
- **Docstring:** Emojis coloridos na mesma linha das letras (o original simplesmente os perdia). Só aceita manchas coloridas compactas, do tamanho das letras vizinhas, que não encostam na borda da caixa e ficam na faixa vertical de uma linha de texto — assim estampa de roupa, 
- **Chamadas principais:** `np.zeros`, `cv2.connectedComponentsWithStats`, `letters.any`, `cv2.cvtColor`, `((hsv[:, :, 1] >= 90) & (hsv[:, :, 2] >= 70)).astype`, `cv2.morphologyEx`, `hsv[:, :, 0].astype`, `range`, `_gap_emojis`, `out.any`, `len`, `float`, `np.ones`, `(colorful & ((hue - h0) % 180 < 22)).astype`, `out[y:y + h, x:x + w].any`, `out.copy`, `cv2.findContours`, `cv2.drawContours`, `cv2.dilate`, `np.percentile`, `hm.sum`, `layers.append`
- **Desvios condicionais:** `L719: if n < 3`, `L724: if lh < 6`, `L769: if out.any()`, `L739: if hm.sum() > 30`, `L749: if out[y:y + h, x:x + w].any()`, `L751: if x <= 1 or y <= 1 or x + w >= rw - 1 or (y + h >= rh - 1`, `L754: if not (0.95 * lh <= max(w, h) <= 2.0 * lh and 0.7 <= w / `, `L756: if a < 0.45 * w * h`, `L759: if not rows[min(rh - 1, int(cy))]`, `L764: if not np.any(same & near)`

##### `_box_alpha` (`L777–L977`, 201 linhas, CC=94) — **Alertas:** METODO_LONGO(201L), ALTA_COMPLEXIDADE(CC=94)
- **Assinatura:** `def _box_alpha(roi_bgr: np.ndarray, key_rgb: tuple[int, int, int], tolerance: int, with_outline: bool, boxed: bool, frame_size: tuple[int, int] | None = None) -> tuple[np.ndarray, np.ndarray]`
- **Docstring:** Máscara 0..1 das letras dentro de uma área do quadro original (lógica do original). - letras = pixels da cor das letras (sem filtro top-hat e sem limites fixos em pixels, que quebravam letras grossas como "j", "h", "d"); - descarta manchas que encostam na bord
- **Chamadas principais:** `_color_core`, `_open2`, `cv2.connectedComponentsWithStats`, `set`, `max`, `cv2.cvtColor`, `np.ones`, `range`, `core.copy`, `len`, `cv2.dilate(m, np.ones((3, 3), np.uint8)).astype`, `float`, `roi_bgr.min`, `(lab[y0:y1, x0:x1] == i).astype`, `feats.items`, `np.zeros`, `band.copy`, `bad.extend`, `_emoji_mask`, `np.where`, `cv2.GaussianBlur`, `int`
- **Desvios condicionais:** `L795: if boxed`, `L807: if n > 2`, `L884: if bright_t is not None`, `L916: if len(feats) >= 4`, `L927: if len(real) >= 3`, `L958: if bad`, `L962: if with_outline`, `L974: if len(small)`, `L812: if lh0 >= 6`, `L897: if i in bad_set`

##### `_fc_match` (`L992–L1007`, 16 linhas, CC=6) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _fc_match(pattern: str) -> str | None`
- **Chamadas principais:** `shutil.which`, `subprocess.check_output([fc, '-f', '%{file}\n', pattern], stderr=`, `Path(out).is_file`, `subprocess.check_output`, `Path`
- **Desvios condicionais:** `L993: if os.name == 'nt'`, `L996: if not fc`, `L1003: if out and Path(out).is_file()`
- **Operações de I/O / Subprocesso:** `shutil.which` (L995), `subprocess.check_output([fc, '-f', '%{file}\n', pattern], stderr=` (L999), `subprocess.check_output` (L999)
- **Blocos try/except neste escopo:** L1005 (`Exception` [SILENCIOSO])

##### `_font_path` (`L1010–L1042`, 33 linhas, CC=15) — **Alertas:** ALTA_COMPLEXIDADE(CC=15), EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _font_path(candidates: tuple[str, ...], fc_patterns: tuple[str, ...] = ()) -> str | None`
- **Chamadas principais:** `_fc_match`, `c.lower`, `d.exists`, `p.is_file`, `d.rglob`, `str`, `p.name.lower`
- **Desvios condicionais:** `L1012: if key in _FONT_CACHE`, `L1016: if not d.exists()`, `L1026: if found`, `L1032: if not d.exists()`, `L1020: if p.is_file()`, `L1036: if p.is_file() and p.name.lower() in cand_low`
- **Blocos try/except neste escopo:** L1039 (`Exception` [SILENCIOSO])

##### `_font` (`L1049–L1068`, 20 linhas, CC=4) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont`
- **Chamadas principais:** `_lru_cache`, `_font_path`, `ImageFont.load_default`, `ImageFont.truetype`
- **Blocos try/except neste escopo:** L1063 (`Exception` [SILENCIOSO]), L1067 (`TypeError`)

##### `_emoji_font` (`L1072–L1085`, 14 linhas, CC=5) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _emoji_font(size: int) -> ImageFont.FreeTypeFont | None`
- **Chamadas principais:** `_lru_cache`, `_font_path`, `p.lower`, `ImageFont.truetype`
- **Blocos try/except neste escopo:** L1083 (`Exception` [SILENCIOSO])

##### `_is_emoji` (`L1088–L1091`, 4 linhas, CC=1)
- **Assinatura:** `def _is_emoji(ch: str) -> bool`
- **Chamadas principais:** `emojis.is_emoji_codepoint`

##### `_segments` (`L1094–L1097`, 4 linhas, CC=1)
- **Assinatura:** `def _segments(line: str) -> list[tuple[str, bool]]`
- **Chamadas principais:** `emojis.split_text_and_emojis`

##### `phrase_layout` (`L1102–L1170`, 69 linhas, CC=40) — **Alertas:** ALTA_COMPLEXIDADE(CC=40)
- **Assinatura:** `def phrase_layout(frame_bgr: np.ndarray, box, key_rgb = (255, 255, 255), tolerance: int = 60) -> dict | None`
- **Docstring:** Mede, dentro de uma caixa, onde estão as linhas da frase e o estilo das letras.
- **Chamadas principais:** `_clip_box`, `_box_alpha`, `cv2.connectedComponentsWithStats`, `float`, `np.zeros`, `np.array`, `min`, `max`, `np.nonzero`, `(alpha > 0.5).astype`, `_color_core`, `len`, `np.percentile`, `np.median`, `tops.append`, `tuple`, `bool`, `range`, `lines.append`, `int`, `line_x.append`, `outline_is_dark`
- **Desvios condicionais:** `L1106: if clipped is None`, `L1114: if len(big) == 0`, `L1118: if not real`, `L1127: if band[y]`, `L1144: if not ts`, `L1152: if ids`

##### `drop_wordless_boxes` (`L1173–L1181`, 9 linhas, CC=7)
- **Assinatura:** `def drop_wordless_boxes(boxes: list, layouts: list[dict]) -> list`
- **Docstring:** Tira as caixas achadas sozinhas em que o OCR não leu nenhuma palavra (lixo do cenário). Sem OCR instalado não mexe em nada. Imagens marcadas sempre ficam.
- **Chamadas principais:** `ocr.available`, `tuple`, `l.get`, `is_fix_box`, `int`
- **Desvios condicionais:** `L1178: if not ocr.available()`

##### `read_phrase` (`L1184–L1227`, 44 linhas, CC=17) — **Alertas:** ALTA_COMPLEXIDADE(CC=17)
- **Assinatura:** `def read_phrase(frame_bgr: np.ndarray, settings: TextSettings) -> tuple[str, list[dict]]`
- **Docstring:** Lê a frase de cada caixa (OCR) e mede o layout. Blocos separados por linha vazia.
- **Chamadas principais:** `phrase_layout`, `_clip_box`, `_box_alpha`, `cv2.dilate`, `ocr.read_lines`, `_fit_font_size`, `_insert_emojis`, `texts.append`, `layouts.append`, `'\n\n'.join`, `is_fix_box`, `inside_image`, `(alpha > 0.5).astype`, `_color_core`, `_emoji_mask`, `np.ones`, `ocr.clean_text_image`, `_font`, `max`, `bool`, `int`, `'\n'.join`
- **Desvios condicionais:** `L1193: if is_fix_box(box) or inside_image(box, images)`, `L1196: if lay is None`, `L1209: if lines`, `L1222: if not lines or sum(wordy) * 2 < len(wordy)`, `L1212: if widest > 0`

##### `_insert_emojis` (`L1230–L1300`, 71 linhas, CC=23) — **Alertas:** ALTA_COMPLEXIDADE(CC=23)
- **Assinatura:** `def _insert_emojis(roi: np.ndarray, alpha: np.ndarray, origin: tuple[int, int], lay: dict, lines: list[str], settings: TextSettings) -> list[str]`
- **Docstring:** Reconhece os emojis da frase original e coloca o mais parecido no lugar certo do texto.
- **Chamadas principais:** `_emoji_font`, `_emoji_mask`, `list`, `_font`, `ImageDraw.Draw`, `sorted`, `(alpha > 0.5).astype`, `_color_core`, `lay.get`, `max`, `cv2.cvtColor`, `(emask[cy0:cy1, cx0:cx1] * 255).astype`, `np.zeros`, `emojis.match`, `int`, `min`, `found.append`, `cv2.GaussianBlur`, `np.dstack([crop, soft]).astype`, `cv2.imencode`, `Image.new`, `np.argmin`
- **Desvios condicionais:** `L1235: if not lines`, `L1238: if efont is None`, `L1243: if not rects`, `L1262: if m is None or m[1] > emojis.MATCH_MAX`, `L1275: if ok`, `L1285: if cx >= x1l - cap * 0.2 or not line`, `L1287: if cx <= x0l + cap * 0.2`, `L1294: if spaces`

##### `_fit_font_size` (`L1303–L1312`, 10 linhas, CC=2)
- **Assinatura:** `def _fit_font_size(cap_px: float) -> int`
- **Docstring:** Tamanho de fonte cuja altura de maiúscula ("H") é cap_px.
- **Chamadas principais:** `_font`, `max`, `f.getbbox`, `int`, `round`
- **Blocos try/except neste escopo:** L1310 (`Exception`)

##### `_emoji_clusters` (`L1315–L1319`, 5 linhas, CC=1)
- **Assinatura:** `def _emoji_clusters(seg: str) -> list[str]`
- **Docstring:** Agrupa sequências de emoji (modificador de tom de pele, VS16, ZWJ, keycap, bandeira) em clusters.
- **Chamadas principais:** `emojis.extract_emoji_clusters`

##### `render_rewrite_layer` (`L1322–L1398`, 77 linhas, CC=29) — **Alertas:** ALTA_COMPLEXIDADE(CC=29)
- **Assinatura:** `def render_rewrite_layer(w: int, h: int, settings: TextSettings) -> np.ndarray | None`
- **Docstring:** Camada BGRA com a frase editada, no lugar, tamanho e estilo da frase original.
- **Chamadas principais:** `settings.phrase.strip`, `Image.new`, `ImageDraw.Draw`, `max`, `enumerate`, `np.asarray(img).copy`, `np.asarray`, `sh[:, :, 3].any`, `cv2.cvtColor`, `txt.strip`, `min`, `float`, `_font`, `_emoji_font`, `block.split`, `lay.get`, `cv2.GaussianBlur`, `np.dstack([rgb, out_a * 255.0]).astype`, `txt.split`, `b.strip`, `len`, `int`
- **Desvios condicionais:** `L1325: if not txt.strip()`, `L1329: if len(layouts) < len(blocks) and layouts`, `L1391: if sh[:, :, 3].any()`, `L1357: if box and len(box) >= 4`, `L1361: if top + total_h > h - 12`, `L1359: if top + total_h > by1 + cap * 0.5`, `L1368: if is_e and (efont is not None or pool)`, `L1374: if is_e and (efont is not None or pool)`, `L1377: if stroke`

##### `_emoji_key` (`L1401–L1402`, 2 linhas, CC=3)
- **Assinatura:** `def _emoji_key(e: str) -> str`
- **Chamadas principais:** `''.join`, `ord`

##### `_emoji_base_key` (`L1405–L1406`, 2 linhas, CC=4)
- **Assinatura:** `def _emoji_base_key(e: str) -> str`
- **Chamadas principais:** `''.join`, `ord`

##### `_original_emoji` (`L1409–L1430`, 22 linhas, CC=12) — **Alertas:** ALTA_COMPLEXIDADE(CC=12)
- **Assinatura:** `def _original_emoji(pool: list | None, ch: str) -> Image.Image | None`
- **Docstring:** Tira da lista o recorte do emoji original (do vídeo) igual a este, se houver.
- **Chamadas principais:** `_emoji_key`, `_emoji_base_key`, `item.get`, `np.frombuffer`, `cv2.imdecode`, `Image.fromarray`, `im.getbbox`, `base64.b64decode`, `cv2.cvtColor`, `im.crop`
- **Desvios condicionais:** `L1411: if not pool`, `L1418: if not item.get('_used') and (item_e == target or _emoji_b`, `L1423: if bgra is None or bgra.ndim != 3 or bgra.shape[2] != 4`
- **Blocos try/except neste escopo:** L1428 (`Exception`)

##### `_qt_render_emoji` (`L1437–L1466`, 30 linhas, CC=5)
- **Assinatura:** `def _qt_render_emoji(cluster: str, size: int = 128) -> Image.Image | None`
- **Docstring:** Renderiza emoji colorido via Qt6 (suporta COLRv1 no Fedora, CBDT no Ubuntu, Segoe UI Emoji e Apple Color Emoji).
- **Chamadas principais:** `QCoreApplication.instance`, `max`, `QImage`, `qimg.fill`, `QPainter`, `p.setRenderHint`, `QFont`, `font.setFamilies`, `font.setPixelSize`, `p.setFont`, `p.drawText`, `p.end`, `np.frombuffer(qimg.constBits(), dtype=np.uint8).reshape((dim, dim`, `Image.fromarray`, `im.getbbox`, `im.crop`, `int`, `qimg.rect`, `QThread.currentThread`, `app.thread`, `np.frombuffer(qimg.constBits(), dtype=np.uint8).reshape`, `np.frombuffer`
- **Concorrência / Timers:** `QThread.currentThread` (L1444)
- **Blocos try/except neste escopo:** L1465 (`Exception`)

##### `_render_sys_emoji` (`L1469–L1514`, 46 linhas, CC=16) — **Alertas:** ALTA_COMPLEXIDADE(CC=16), EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _render_sys_emoji(cluster: str, efont) -> Image.Image | None`
- **Chamadas principais:** `_qt_render_emoji`, `np.asarray`, `_emoji_base_key`, `_EMOJI_FALLBACK.get`, `candidates.append`, `int`, `features.check`, `Image.new`, `ImageDraw.Draw(tmp).text`, `tmp.getbbox`, `tmp.crop`, `np.ptp(arr[:, :, :3], axis=2).max`, `ImageDraw.Draw`, `np.ptp`
- **Desvios condicionais:** `L1470: if cluster in _EMOJI_IMG_CACHE`, `L1475: if qt_crop is not None`, `L1482: if efont is not None`, `L1511: if qt_crop is not None`, `L1477: if arr.size > 0 and int(np.ptp(arr[:, :, :3], axis=2).max(`, `L1487: if not features.check('raqm') and base != cluster`, `L1492: if fb`, `L1489: if base != cluster`, `L1499: if not bb`, `L1503: if cand != candidates[-1] and int(np.ptp(arr[:, :, :3], ax`
- **Blocos try/except neste escopo:** L1507 (`Exception` [SILENCIOSO])

##### `prewarm_emojis` (`L1517–L1526`, 10 linhas, CC=6)
- **Assinatura:** `def prewarm_emojis(text: str) -> None`
- **Docstring:** Pré-renderiza e guarda em cache (na thread principal) todos os emojis do texto antes de exportar em Worker.
- **Chamadas principais:** `_emoji_font`, `_segments`, `_emoji_clusters`, `_render_sys_emoji`
- **Desvios condicionais:** `L1519: if not text`, `L1523: if is_e`, `L1525: if cluster not in _EMOJI_IMG_CACHE`

##### `_draw_emoji` (`L1529–L1546`, 18 linhas, CC=4)
- **Assinatura:** `def _draw_emoji(img: Image.Image, seg: str, efont, x: float, base_y: float, size: int, pool: list | None = None) -> None`
- **Docstring:** Desenha emojis do tamanho da letra. Se o mesmo emoji estava no Reels original, cola o recorte dele (desenho do iPhone); senão usa o renderizador colorido (Qt6/sistema).
- **Chamadas principais:** `_emoji_clusters`, `_original_emoji`, `_render_sys_emoji`, `int`, `min`, `max`, `crop.resize`, `img.alpha_composite`, `round`

##### `uses_rewrite` (`L1549–L1550`, 2 linhas, CC=3)
- **Assinatura:** `def uses_rewrite(settings: TextSettings) -> bool`
- **Chamadas principais:** `bool`, `settings.phrase.strip`

##### `render_text_layer` (`L1553–L1588`, 36 linhas, CC=7)
- **Assinatura:** `def render_text_layer(w: int, h: int, settings: TextSettings) -> np.ndarray | None`
- **Docstring:** Renderiza camada BGRA com o texto novo (modo 'write').
- **Chamadas principais:** `settings.text.strip`, `_font`, `Image.new`, `ImageDraw.Draw`, `txt.split`, `int`, `enumerate`, `cv2.cvtColor`, `max`, `len`, `round`, `draw.rounded_rectangle`, `draw.textlength`, `draw.text`, `np.asarray`, `min`
- **Desvios condicionais:** `L1556: if not txt`, `L1567: if settings.style == 'box'`, `L1580: if settings.style == 'shadow'`, `L1582: if settings.style == 'outline'`

##### `_job_layer` (`L1591–L1596`, 6 linhas, CC=3)
- **Assinatura:** `def _job_layer(info: 'VideoInfo', ts: TextSettings) -> np.ndarray | None`
- **Chamadas principais:** `uses_rewrite`, `render_text_layer`, `render_rewrite_layer`

##### `resolve_outline` (`L1599–L1604`, 6 linhas, CC=3)
- **Assinatura:** `def resolve_outline(frame_bgr: np.ndarray, settings: TextSettings) -> bool`
- **Chamadas principais:** `outline_is_dark`

##### `rewrite_block_rects` (`L1607–L1659`, 53 linhas, CC=20) — **Alertas:** ALTA_COMPLEXIDADE(CC=20)
- **Assinatura:** `def rewrite_block_rects(w: int, h: int, settings: TextSettings) -> list[tuple[int, int, int, int]]`
- **Docstring:** Retângulos (x0, y0, x1, y1) em coordenadas do vídeo de cada bloco de texto reescrito.
- **Chamadas principais:** `settings.phrase.strip`, `max`, `ImageDraw.Draw`, `enumerate`, `txt.strip`, `min`, `Image.new`, `float`, `_font`, `_emoji_font`, `block.split`, `lay.get`, `rects.append`, `txt.split`, `b.strip`, `len`, `int`, `_segments`, `'\n'.join`, `getattr`, `round`, `dummy_draw.textlength`
- **Desvios condicionais:** `L1610: if not txt.strip()`, `L1614: if len(layouts) < len(blocks) and layouts`, `L1637: if box and len(box) >= 4`, `L1641: if top + total_h > h - 12`, `L1639: if top + total_h > by1 + cap * 0.5`, `L1647: if is_e and (efont is not None or pool)`

##### `_paste_box` (`L1662–L1694`, 33 linhas, CC=6)
- **Assinatura:** `def _paste_box(out: np.ndarray, fg: np.ndarray, alpha: np.ndarray, box, x0: int, y0: int, x1: int, y1: int, w: int, h: int) -> None`
- **Docstring:** Cola o recorte `fg` com máscara `alpha` no destino (suporta caixa de imagem movida/redimensionada).
- **Chamadas principais:** `is_fix_box`, `cv2.resize`, `(fg_c.astype(np.float32) * a_c + out[cy0:cy1, cx0:cx1].astype(np.`, `(fg.astype(np.float32) * alpha + out[y0:y1, x0:x1].astype(np.floa`, `len`, `int`, `max`, `min`, `fg_c.astype`, `out[cy0:cy1, cx0:cx1].astype`, `fg.astype`, `out[y0:y1, x0:x1].astype`
- **Desvios condicionais:** `L1675: if is_fix_box(box) and len(box) >= 9`, `L1682: if cx1 <= cx0 or cy1 <= cy0`

##### `compose` (`L1697–L1725`, 29 linhas, CC=10)
- **Assinatura:** `def compose(new_bg_bgr: np.ndarray, orig_frame_bgr: np.ndarray, settings: TextSettings, text_layer: np.ndarray | None = None, with_outline: bool = True) -> np.ndarray`
- **Docstring:** Compõe a nova foto de fundo com a frase preservada ('copy') ou escrita ('write').
- **Chamadas principais:** `new_bg_bgr.copy`, `apply_layer`, `_clip_box`, `is_fix_box`, `_paste_box`, `uses_rewrite`, `_box_alpha`, `_fix_alpha`
- **Desvios condicionais:** `L1708: if settings.mode == 'copy'`, `L1723: if text_layer is not None and (settings.mode == 'write' or`, `L1710: if uses_rewrite(settings) and (not is_fix_box(box))`, `L1713: if clipped is None`, `L1717: if is_fix_box(box)`

##### `render_watermark` (`L1809–L1825`, 17 linhas, CC=4)
- **Assinatura:** `def render_watermark(w: int, h: int, wm: Watermark) -> np.ndarray | None`
- **Docstring:** Renderiza camada BGRA com marca d'água semitransparente.
- **Chamadas principais:** `wm.text.strip`, `_font`, `Image.new`, `ImageDraw.Draw`, `draw.textlength`, `max`, `min`, `draw.text`, `cv2.cvtColor`, `hasattr`, `font.getmetrics`, `np.asarray`, `int`, `round`

##### `apply_layer` (`L1828–L1837`, 10 linhas, CC=3)
- **Assinatura:** `def apply_layer(bgr: np.ndarray, layer_bgra: np.ndarray | None) -> np.ndarray`
- **Chamadas principais:** `layer_bgra[:, :, :3].astype`, `bgr.astype`, `(fg * alpha + bg * (1.0 - alpha)).astype`, `cv2.resize`, `layer_bgra[:, :, 3:4].astype`

##### `_cached_photo` (`L1843–L1848`, 6 linhas, CC=3)
- **Assinatura:** `def _cached_photo(path: str) -> np.ndarray`
- **Chamadas principais:** `load_photo`, `len`, `_PHOTO_CACHE.clear`

##### `preview` (`L1851–L1871`, 21 linhas, CC=11)
- **Assinatura:** `def preview(job: Job, t: float, wm: Watermark | None = None, photo_cache: dict[str, np.ndarray] | None = None) -> tuple[np.ndarray | None, np.ndarray | None]`
- **Docstring:** Retorna (quadro original, quadro resultado) no instante t.
- **Chamadas principais:** `read_frame`, `probe`, `orig.copy`, `fit_photo`, `_job_layer`, `compose`, `apply_layer`, `load_photo`, `resolve_outline`, `render_watermark`, `max`
- **Desvios condicionais:** `L1855: if orig is None`, `L1857: if t > job.cut or not job.photo`, `L1869: if wm and wm.enabled`, `L1861: if job.photo not in cache`

##### `video_encoder` (`L1874–L1894`, 21 linhas, CC=6) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def video_encoder() -> list[str]`
- **Docstring:** Escolhe o codificador de vídeo mais rápido disponível nesta máquina (incluindo fallback p/ Fedora ffmpeg-free).
- **Chamadas principais:** `_encoder_opts`, `list`, `os.environ.get`, `subprocess.run`
- **Desvios condicionais:** `L1877: if _ENCODER_CACHE is not None`, `L1888: if r.returncode == 0`
- **Operações de I/O / Subprocesso:** `subprocess.run` (L1887)
- **Blocos try/except neste escopo:** L1891 (`Exception` [SILENCIOSO])

##### `_encoder_opts` (`L1897–L1908`, 12 linhas, CC=6)
- **Assinatura:** `def _encoder_opts(enc: str, crf: int = 19) -> list[str]`
- **Chamadas principais:** `str`
- **Desvios condicionais:** `L1898: if enc == 'h264_nvenc'`, `L1900: if enc == 'h264_qsv'`, `L1902: if enc == 'h264_amf'`, `L1904: if enc == 'libopenh264'`, `L1906: if enc == 'mpeg4'`

##### `sanitize_fps` (`L1915–L1927`, 13 linhas, CC=6)
- **Assinatura:** `def sanitize_fps(fps: float | None, default: float = 30.0) -> float`
- **Docstring:** Normaliza FPS para um valor CFR limpo e suportado por encoders HW (ex.: h264_qsv).
- **Chamadas principais:** `max`, `min`, `round`, `float`, `abs`
- **Desvios condicionais:** `L1921: if not val > 0.0 or val != val`, `L1925: if abs(val - nearest) <= 0.15`
- **Blocos try/except neste escopo:** L1919 (`Exception`)

##### `sw_video_encoder` (`L1930–L1946`, 17 linhas, CC=5) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def sw_video_encoder() -> list[str]`
- **Docstring:** Escolhe o melhor codificador por software (CPU) disponível para fallback seguro.
- **Chamadas principais:** `_encoder_opts`, `list`, `subprocess.run`
- **Operações de I/O / Subprocesso:** `subprocess.run` (L1939)
- **Blocos try/except neste escopo:** L1943 (`Exception` [SILENCIOSO])

##### `is_hw_encoder` (`L1949–L1950`, 2 linhas, CC=2)
- **Assinatura:** `def is_hw_encoder(args: list[str]) -> bool`
- **Chamadas principais:** `any`

##### `encode_args` (`L1953–L1957`, 5 linhas, CC=2)
- **Assinatura:** `def encode_args(clean: bool = True) -> list[str]`
- **Chamadas principais:** `video_encoder`

##### `sw_encode_args` (`L1960–L1964`, 5 linhas, CC=2)
- **Assinatura:** `def sw_encode_args(clean: bool = True) -> list[str]`
- **Chamadas principais:** `sw_video_encoder`

##### `_blank_compressor_name` (`L1967–L1985`, 19 linhas, CC=9) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _blank_compressor_name(path: str | Path) -> None`
- **Docstring:** Zera o nome do codificador (ex.: 'Lavc libx264') no cabeçalho MP4/MOV.
- **Chamadas principais:** `open`, `f.read`, `data.find`, `f.seek`, `f.write`, `len`
- **Desvios condicionais:** `L1976: if pos == -1`
- **Blocos try/except neste escopo:** L1984 (`OSError` [SILENCIOSO])

##### `exiftool_clean` (`L1988–L1997`, 10 linhas, CC=2)
- **Assinatura:** `def exiftool_clean(path: str | Path) -> None`
- **Docstring:** Segunda passada de limpeza com ExifTool para remover tags remanescentes.
- **Chamadas principais:** `_blank_compressor_name`, `subprocess.run`, `str`
- **Operações de I/O / Subprocesso:** `subprocess.run` (L1993)

##### `read_metadata` (`L2000–L2015`, 16 linhas, CC=7)
- **Assinatura:** `def read_metadata(path: str | Path) -> dict[str, str]`
- **Docstring:** Lê tags visíveis pelo ExifTool (útil para inspeção antes/depois).
- **Chamadas principais:** `subprocess.run`, `json.loads`, `str`, `arr[0].items`, `k.startswith`
- **Desvios condicionais:** `L2002: if not EXIFTOOL`, `L2011: if not arr`
- **Operações de I/O / Subprocesso:** `subprocess.run` (L2004)
- **Blocos try/except neste escopo:** L2014 (`Exception`)

##### `probe_codec` (`L2018–L2024`, 7 linhas, CC=2)
- **Assinatura:** `def probe_codec(path: str | Path) -> str`
- **Chamadas principais:** `subprocess.run`, `(res.stdout or '').strip().lower`, `str`, `(res.stdout or '').strip`
- **Operações de I/O / Subprocesso:** `subprocess.run` (L2019)

##### `clean_video` (`L2027–L2048`, 22 linhas, CC=6)
- **Assinatura:** `def clean_video(src: str | Path, dst: str | Path) -> None`
- **Docstring:** Limpeza completa de vídeo sem recodificar (cópia de fluxos + remoção de metadados).
- **Chamadas principais:** `Path`, `dst_p.parent.mkdir`, `probe_codec`, `subprocess.run`, `exiftool_clean`, `str`, `RuntimeError`
- **Desvios condicionais:** `L2044: if res.returncode != 0 and codec == 'h264'`, `L2046: if res.returncode != 0`
- **Operações de I/O / Subprocesso:** `dst_p.parent.mkdir` (L2030), `subprocess.run` (L2043), `subprocess.run` (L2045)

##### `clean_image` (`L2051–L2062`, 12 linhas, CC=5)
- **Assinatura:** `def clean_image(src: str | Path, dst: str | Path) -> None`
- **Docstring:** Regrava pixels da imagem sem EXIF/GPS/software e limpa via ExifTool.
- **Chamadas principais:** `Path`, `dst_p.parent.mkdir`, `exiftool_clean`, `Image.open`, `ImageOps.exif_transpose`, `Image.frombytes`, `clean_im.save`, `im.convert`, `im.tobytes`, `dst_p.suffix.lower`, `im.getbands`
- **Operações de I/O / Subprocesso:** `dst_p.parent.mkdir` (L2054)

##### `clean_name` (`L2065–L2073`, 9 linhas, CC=4)
- **Assinatura:** `def clean_name(out_dir: str | Path, src: str | Path) -> Path`
- **Chamadas principais:** `Path`, `cand.exists`, `src_p.suffix.lower`

##### `pair_photos` (`L2076–L2092`, 17 linhas, CC=10)
- **Assinatura:** `def pair_photos(reels: list, photos: list[str], mode: str = 'ordem') -> list[tuple[object, str]]`
- **Docstring:** Distribui fotos entre os Reels: 'ordem', 'aleatoria' ou 'todas'.
- **Chamadas principais:** `list`, `random.choice`, `pool.remove`, `out.append`, `enumerate`, `len`
- **Desvios condicionais:** `L2078: if not reels or not photos`, `L2080: if mode == 'todas'`, `L2082: if mode == 'aleatoria'`, `L2086: if not pool`

##### `output_name` (`L2095–L2103`, 9 linhas, CC=2)
- **Assinatura:** `def output_name(out_dir: str | Path, reel_path: str | Path, photo_path: str | Path) -> Path`
- **Chamadas principais:** `cand.exists`, `Path`

##### `render` (`L2106–L2235`, 130 linhas, CC=39) — **Alertas:** METODO_LONGO(130L), ALTA_COMPLEXIDADE(CC=39)
- **Assinatura:** `def render(job: Job, out_path: str | Path, wm: Watermark | None = None, clean: bool = True, progress_cb: Callable[[float], None] | None = None, cancel_cb: Callable[[], bool] | None = None) -> Path`
- **Docstring:** Gera o Reels final: intro com foto nova + restante do vídeo original + áudio original.
- **Chamadas principais:** `sanitize_fps`, `load_photo`, `_job_layer`, `Path`, `out_p.parent.mkdir`, `probe`, `bool`, `max`, `tempfile.mkdtemp`, `subprocess.Popen`, `ComposeCache`, `_ffmpeg_frames`, `enumerate`, `enc_proc.stdin.close`, `encode_args`, `subprocess.run`, `shutil.rmtree`, `min`, `int`, `str`, `fit_photo`, `cache.compose`
- **Desvios condicionais:** `L2167: if written == 0`, `L2185: if enc_proc.wait() != 0`, `L2188: if cancel_cb and cancel_cb()`, `L2194: if full or (bool(info.duration) and trim_start >= info.dur`, `L2201: if wm_layer is not None`, `L2221: if res.returncode != 0 and is_hw_encoder(enc_opts)`, `L2227: if res.returncode != 0`, `L2229: if clean`, `L2231: if progress_cb`, `L2151: if written >= total_intro`
- **Operações de I/O / Subprocesso:** `out_p.parent.mkdir` (L2126), `subprocess.Popen` (L2140), `subprocess.run` (L2217), `shutil.rmtree` (L2235), `subprocess.run` (L2223)

### 5.8. `emojis.py` (310 linhas | 12,112 bytes)

- **Propósito do módulo:** Emojis do menu e reconhecimento automático dos emojis da frase original. O reconhecimento desenha cada emoji da lista com a fonte de emoji do sistema (Segoe UI Emoji no Windows) e compara forma + cores com o emoji recortado do Reels. Os desenhos do Instagram/iPhone são diferentes dos do Windows, então a comparação é po
- **Importa módulos internos (0):** Nenhum
- **Importa externos/stdlib (4):** `__future__ (annotations)`, `re`, `typing (TYPE_CHECKING)`, `unicodedata`
- **Importado por (6):** `app.py`, `batch_ui.py`, `core.py`, `gemini_helper.py`, `tests/test_emoji_rewrite.py`, `tests/test_emojis.py`
- **Constantes de módulo:** `_SKIN_TONE_RANGE` (L26), `_REGIONAL_RANGE` (L27), `_ZWJ` (L28), `_VS15` (L29), `_VS16` (L30), `_KEYCAP` (L31), `_BANK_FONT_KEY` (L194), `_SIZE` (L195), `MATCH_MAX` (L310)
- **Resumo de estrutura:** 0 classe(s), 14 função(ões) de topo, 1 bloco(s) `except` (1 genéricos, 0 silenciosos).

#### Mapa de Tratamento de Exceções (`try/except`)
- `L260–L261`: `Exception` *(genérico)* — contexto: `ImageDraw.Draw(canvas).text((4, 4), e, font=font, embedded_color=True)`

#### Funções de Topo do Módulo

##### `is_emoji_codepoint` (`L58–L70`, 13 linhas, CC=8)
- **Assinatura:** `def is_emoji_codepoint(ch: str) -> bool`
- **Chamadas principais:** `ord`
- **Desvios condicionais:** `L59: if not ch`

##### `_is_modifier` (`L73–L74`, 2 linhas, CC=2)
- **Assinatura:** `def _is_modifier(o: int) -> bool`

##### `_consume_cluster` (`L77–L113`, 37 linhas, CC=17) — **Alertas:** ALTA_COMPLEXIDADE(CC=17)
- **Assinatura:** `def _consume_cluster(text: str, start: int) -> tuple[str, int, bool]`
- **Docstring:** Consome um cluster a partir de `start`. Retorna (token, next_idx, is_emoji).
- **Chamadas principais:** `len`, `ord`, `_is_modifier`, `is_emoji_codepoint`
- **Desvios condicionais:** `L84: if ch in '0123456789#*'`, `L92: if _REGIONAL_RANGE[0] <= o <= _REGIONAL_RANGE[1]`, `L97: if not is_emoji_codepoint(ch) or o in (_ZWJ, _VS15, _VS16,`, `L86: if j < n and ord(text[j]) in (_VS15, _VS16)`, `L88: if j < n and ord(text[j]) == _KEYCAP`, `L93: if start + 1 < n and _REGIONAL_RANGE[0] <= ord(text[start `, `L103: if _is_modifier(no)`, `L106: if no == _ZWJ and i + 1 < n`

##### `split_text_and_emojis` (`L116–L130`, 15 linhas, CC=5)
- **Assinatura:** `def split_text_and_emojis(text: str) -> list[tuple[str, bool]]`
- **Docstring:** Separa texto comum de sequências de emojis (incluindo compostos, tons de pele, ZWJ, keycaps e bandeiras).
- **Chamadas principais:** `len`, `_consume_cluster`, `segs.append`

##### `extract_emoji_clusters` (`L133–L145`, 13 linhas, CC=4)
- **Assinatura:** `def extract_emoji_clusters(text: str) -> list[str]`
- **Docstring:** Extrai cada cluster de emoji completo (ZWJ, tom de pele, VS16, keycap, bandeira) na ordem em que aparece.
- **Chamadas principais:** `len`, `_consume_cluster`, `clusters.append`

##### `strip_emoji_modifiers` (`L148–L153`, 6 linhas, CC=4)
- **Assinatura:** `def strip_emoji_modifiers(cluster: str) -> str`
- **Docstring:** Remove seletores de variação e modificadores de tom de pele para comparação de emoji base.
- **Chamadas principais:** `''.join`, `ord`

##### `describe_emojis_for_ai` (`L156–L179`, 24 linhas, CC=10)
- **Assinatura:** `def describe_emojis_for_ai(text: str) -> list[dict]`
- **Docstring:** Descreve os emojis encontrados no texto para orientar reescrita limpa pela IA.
- **Chamadas principais:** `set`, `extract_emoji_clusters`, `seen.add`, `strip_emoji_modifiers`, `out.append`, `RESTRICTED_EMOJI_MEANINGS.get`, `COMMON_EMOJI_MEANINGS.get`, `' / '.join`, `unicodedata.name(ch, '').lower`, `unicodedata.name`, `ord`
- **Desvios condicionais:** `L161: if cl in seen`

##### `all_emojis` (`L182–L188`, 7 linhas, CC=4)
- **Assinatura:** `def all_emojis() -> list[str]`
- **Chamadas principais:** `txt.split`, `seen.append`

##### `_grad_hist` (`L198–L215`, 18 linhas, CC=3)
- **Assinatura:** `def _grad_hist(g: np.ndarray, cells: int = 4, bins: int = 8) -> np.ndarray`
- **Docstring:** Histograma de direções das bordas por região (forma de olhos, boca, contorno).
- **Chamadas principais:** `cv2.Sobel`, `np.hypot`, `range`, `np.concatenate`, `(np.arctan2(gy, gx) % np.pi / np.pi * bins).astype`, `mag[i * n:(i + 1) * n, j * n:(j + 1) * n].ravel`, `ang[i * n:(i + 1) * n, j * n:(j + 1) * n].ravel`, `out.append`, `np.linalg.norm`, `np.bincount`, `np.arctan2`

##### `_features` (`L218–L228`, 11 linhas, CC=1)
- **Assinatura:** `def _features(rgba: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]`
- **Docstring:** Imagem RGBA quadrada -> (forma: bordas por região, cores 8x8).
- **Chamadas principais:** `cv2.resize(rgba, (_SIZE, _SIZE), interpolation=cv2.INTER_AREA).as`, `np.clip(img[:, :, :3] * a + 128.0 * (1 - a), 0, 255).astype`, `cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype`, `cv2.resize(rgb.astype(np.float32), (8, 8), interpolation=cv2.INTE`, `_grad_hist`, `_hue_hist`, `cv2.resize`, `np.clip`, `cv2.cvtColor`, `rgb.astype`

##### `_hue_hist` (`L231–L249`, 19 linhas, CC=2)
- **Assinatura:** `def _hue_hist(rgb: np.ndarray, alpha: np.ndarray) -> np.ndarray`
- **Docstring:** Quanto de cada cor o emoji tem, sem importar onde (o desenho do iPhone e o do Windows mudam, mas a cobra continua verde e o rosto continua amarelo).
- **Chamadas principais:** `cv2.cvtColor`, `hsv[:, :, 0][m].astype`, `np.bincount(h[colored] * 12 // 180, minlength=12).astype`, `float`, `np.concatenate([hist, [dark, light]]).astype`, `m.any`, `np.zeros`, `hsv[:, :, 1][m].astype`, `hsv[:, :, 2][m].astype`, `(~colored & (val <= 0.35)).sum`, `(~colored & (val > 0.35)).sum`, `np.bincount`, `np.concatenate`, `out.sum`

##### `_render` (`L252–L272`, 21 linhas, CC=5)
- **Assinatura:** `def _render(e: str, font) -> np.ndarray | None`
- **Chamadas principais:** `getattr`, `Image.new`, `canvas.getbbox`, `canvas.crop`, `max`, `sq.paste`, `np.asarray`, `ImageDraw.Draw(canvas).text`, `int`, `arr[:, :, :3].max`, `arr[:, :, 3].max`, `ImageDraw.Draw`
- **Blocos try/except neste escopo:** L260 (`Exception`)

##### `_bank` (`L275–L286`, 12 linhas, CC=5)
- **Assinatura:** `def _bank(emoji_font) -> dict`
- **Chamadas principais:** `getattr`, `all_emojis`, `_render`, `_features`

##### `match` (`L289–L306`, 18 linhas, CC=7)
- **Assinatura:** `def match(crop_rgba: np.ndarray, emoji_font) -> tuple[str, float] | None`
- **Docstring:** Emoji da lista mais parecido com o recorte (RGBA). Devolve (emoji, distância).
- **Chamadas principais:** `_bank`, `_features`, `bank.items`, `float`, `np.abs(hues - hu2).sum`, `np.mean`, `np.abs`
- **Desvios condicionais:** `L291: if emoji_font is None or crop_rgba.size == 0`, `L294: if not bank`, `L304: if d < best_d`

### 5.9. `flow_browser.py` (1818 linhas | 73,150 bytes)

- **Propósito do módulo:** Automação de navegador persistente para geração em massa no Google Flow. Suporta fluxo com ingredientes de identidade fixa da modelo (`Folha` + `Foto 3x4`) combinados com múltiplas imagens de referência, mantendo sessão persistente do Google em `perfis/<modelo>/flow_browser/`. Inclui: - Thread dedicada para Playwright 
- **Importa módulos internos (1):** `flow_queue`
- **Importa externos/stdlib (10):** `__future__ (annotations)`, `base64`, `datetime (datetime)`, `os`, `pathlib (Path)`, `queue`, `random`, `threading`, `time`, `typing (Callable, Protocol)`
- **Importado por (2):** `flow_ui.py`, `tests/test_video_and_flow.py`
- **Constantes de módulo:** `FLOW_URL` (L28), `_AUTH_URL_PARTS` (L30), `_AUTH_TEXT_PARTS` (L36), `_CAPTCHA_TEXT_PARTS` (L42), `_UNUSUAL_ACTIVITY_PARTS` (L53), `_MODEL_LIMIT_PARTS` (L62), `_CREDITS_TEXT_PARTS` (L71), `_POLICY_TEXT_PARTS` (L80)
- **Resumo de estrutura:** 6 classe(s), 6 função(ões) de topo, 48 bloco(s) `except` (44 genéricos, 30 silenciosos).
- **Diagnóstico do arquivo:** Arquivo monolítico (1818 linhas): recomenda-se fatiar em submódulos por responsabilidade. | 30 `except` silencioso(s) (L343, L376, L410, L508, L541, L546, L604, L643, L745, L778): adicionar logging estruturado ou tratamento específico.

#### Mapa de Tratamento de Exceções (`try/except`)
- `L223–L224`: `Exception` *(genérico)* — contexto: `return True`
- `L231–L232`: `Exception` *(genérico)* — contexto: `return True`
- `L343–L344`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `)`
- `L347–L349`: `FlowBlockerDetected` — contexto: ``
- `L351–L358`: `FlowModelLimitReached` — contexto: ``
- `L360–L384`: `FlowUnusualActivity` — contexto: ``
- `L376–L377`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `reload_fn()`
- `L386–L412`: `FlowGenerationRefused` — contexto: ``
- `L410–L411`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `)`
- `L414–L425`: `Exception` *(genérico)* — contexto: ``
- `L470–L471`: `BaseException` *(genérico)* — contexto: `box["res"] = fn()`
- `L508–L509`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return`
- `L529–L530`: `Exception` *(genérico)* — contexto: `self._ctx = self._pw.chromium.launch_persistent_context(channel="chrome", **base_kwargs)`
- `L541–L542`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `self._ctx.close()`
- `L546–L547`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `self._pw.stop()`
- `L604–L605`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return True`
- `L643–L644`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `body = self._page.inner_text("body")[:2500]`
- `L745–L746`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `body = self._page.inner_text("body")[:3000]`
- `L778–L779`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return loc`
- `L800–L801`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `all_srcs.add(s)`
- `L837–L838`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `total += int(cnt or 0)`
- `L868–L869`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return True`
- `L879–L880`: `Exception` *(genérico)* — contexto: `n = locs.count()`
- `L915–L916`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `)`
- `L973–L974`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `break`
- `L979–L980`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `is_multi = bool(chosen.get_attribute("multiple") is not None)`
- `L990–L991`: `Exception` *(genérico)* — contexto: `uploaded_count = len(to_upload)`
- `L1003–L1004`: `Exception` *(genérico)* — contexto: `uploaded_count += 1`
- `L1054–L1075`: `Exception` *(genérico)* — contexto: `ok_one = True`
- `L1081–L1082`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `break`
- `L1127–L1128`: `Exception` *(genérico)* — contexto: `cnt = locs.count()`
- `L1142–L1143`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return box`
- `L1183–L1184`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `out.append((frame, src))`
- `L1251–L1284`: `Exception` *(genérico)* — contexto: `dl = direct_dl.value`
- `L1277–L1278`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `break`
- `L1282–L1283`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `p.keyboard.press("Escape")`
- `L1293–L1294`: `Exception` *(genérico)* — contexto: `return str(dst)`
- `L1358–L1359`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `saved.append(str(dst))`
- `L1386–L1387`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return saved`
- `L1420–L1421`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return True`
- `L1445–L1446`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return loc`
- `L1458–L1459`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return True`
- `L1630–L1631`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `p.wait_for_timeout(350)`
- `L1658–L1659`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `p.bring_to_front()`
- `L1690–L1691`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `break`
- `L1738–L1742`: `Exception` *(genérico)* — contexto: `typed_val = (prompt_box.inner_text() or "").strip()`
- `L1741–L1742`: `Exception` *(genérico)* — contexto: `typed_val = (prompt_box.input_value() or "").strip()`
- `L1747–L1748`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `p.wait_for_timeout(400)`

#### Classe `FlowBlockerDetected(RuntimeError)` (`L93–L94`, 2 linhas, 0 métodos)
- **Descrição:** Levantada quando falta login Google, CAPTCHA/verificação humana ou créditos acabaram.

#### Classe `FlowUnusualActivity(RuntimeError)` (`L97–L98`, 2 linhas, 0 métodos)
- **Descrição:** Levantada quando o Flow reporta atividade incomum (exige reload ou pausa de 5 min sem rajada).

#### Classe `FlowModelLimitReached(RuntimeError)` (`L101–L102`, 2 linhas, 0 métodos)
- **Descrição:** Levantada quando o modelo principal atinge limite (permite fallback para Nano Banana 2.1).

#### Classe `FlowGenerationRefused(RuntimeError)` (`L105–L106`, 2 linhas, 0 métodos)
- **Descrição:** Levantada quando o Flow recusa o item atual por filtro/política.

#### Classe `FlowDriver(Protocol)` (`L109–L126`, 18 linhas, 1 métodos)

##### `FlowDriver.generate_item` (`L110–L126`, 17 linhas, CC=1)
- **Assinatura:** `def generate_item(self, ingredients: list[str], prompt: str, out_dir: str | Path, *, mode: str = 'image', aspect_ratio: str = '9:16', model_name: str = 'Nano Banana 3', resolution: str = '1k', thinking_level: str = 'Baixo', batch_count: int = 4, prefer_2k_download: bool = True, identity_count: int = 0, status_cb: Callable[[str], None] | None = None, cancel_cb: Callable[[], bool] | None = None) -> list[str]`

#### Classe `PlaywrightFlowDriver` (`L431–L1818`, 1388 linhas, 32 métodos)
- **Descrição:** Driver persistente do Google Flow usando Playwright Chromium em thread dedicada.

##### `PlaywrightFlowDriver.__init__` (`L434–L455`, 22 linhas, CC=2)
- **Assinatura:** `def __init__(self, session_dir: str | Path, *, flow_url: str = FLOW_URL, headless: bool = False, timeout_seconds: int = 180) -> None`
- **Mutações de estado (`self.*`):** `self.session_dir` (L442), `self.flow_url` (L444), `self.headless` (L445), `self.timeout_seconds` (L446), `self._pw` (L447), `self._ctx` (L448), `self._page` (L449)
- **Chamadas principais:** `Path`, `self.session_dir.mkdir`, `(flow_url or FLOW_URL).strip`, `max`, `queue.Queue`, `int`
- **Operações de I/O / Subprocesso:** `self.session_dir.mkdir` (L443)
- **Concorrência / Timers:** `queue.Queue` (L454)

##### `PlaywrightFlowDriver._ensure_thread` (`L457–L476`, 20 linhas, CC=6)
- **Assinatura:** `def _ensure_thread(self) -> None`
- **Mutações de estado (`self.*`):** `self._thread` (L475)
- **Chamadas principais:** `threading.Thread`, `self._thread.start`, `self._thread.is_alive`, `self._cmd_q.get`, `self._close_impl`, `fn`, `done_ev.set`
- **Desvios condicionais:** `L458: if self._thread is not None and self._thread.is_alive()`, `L464: if item is None`
- **Concorrência / Timers:** `threading.Thread` (L475)
- **Blocos try/except neste escopo:** L470 (`BaseException`)

##### `PlaywrightFlowDriver._call` (`L478–L486`, 9 linhas, CC=2)
- **Assinatura:** `def _call(self, fn)`
- **Chamadas principais:** `self._ensure_thread`, `threading.Event`, `self._cmd_q.put`, `ev.wait`, `box.get`

##### `PlaywrightFlowDriver._pick_flow_page` (`L488–L500`, 13 linhas, CC=9)
- **Assinatura:** `def _pick_flow_page(self) -> None`
- **Mutações de estado (`self.*`):** `self._page` (L500)
- **Chamadas principais:** `reversed`, `self._ctx.new_page`, `(pg.url or '').lower`, `pg.is_closed`
- **Desvios condicionais:** `L489: if self._ctx is None`, `L492: if not pages`, `L497: if 'flow' in u or 'labs.google' in u`

##### `PlaywrightFlowDriver._ensure_open_impl` (`L502–L535`, 34 linhas, CC=6) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _ensure_open_impl(self) -> None`
- **Mutações de estado (`self.*`):** `self._pw` (L514), `self._ctx` (L528)
- **Chamadas principais:** `sync_playwright().start`, `self._ctx.add_init_script`, `self._pick_flow_page`, `self._close_impl`, `str`, `self._pw.chromium.launch_persistent_context`, `sync_playwright`, `self._page.is_closed`
- **Desvios condicionais:** `L503: if self._ctx is not None`, `L506: if self._page is not None and (not self._page.is_closed())`
- **Blocos try/except neste escopo:** L508 (`Exception` [SILENCIOSO]), L529 (`Exception`)

##### `PlaywrightFlowDriver._close_impl` (`L537–L554`, 18 linhas, CC=5) — **Alertas:** EXCEPT_SILENCIOSO(2)
- **Assinatura:** `def _close_impl(self) -> None`
- **Mutações de estado (`self.*`):** `self._page` (L548), `self._ctx` (L549), `self._pw` (L550), `self._pinned_identity` (L551), `self._pinned_url` (L552), `self._settings_sig` (L553), `self._settings_url` (L554)
- **Chamadas principais:** `self._ctx.close`, `self._pw.stop`
- **Blocos try/except neste escopo:** L541 (`Exception` [SILENCIOSO]), L546 (`Exception` [SILENCIOSO])

##### `PlaywrightFlowDriver.close` (`L556–L560`, 5 linhas, CC=3)
- **Assinatura:** `def close(self) -> None`
- **Mutações de estado (`self.*`):** `self._thread` (L560)
- **Chamadas principais:** `self._thread.is_alive`, `self._cmd_q.put`, `self._thread.join`

##### `PlaywrightFlowDriver._smooth_move` (`L562–L569`, 8 linhas, CC=1)
- **Assinatura:** `def _smooth_move(self, x: float, y: float) -> None`
- **Docstring:** Move o cursor suavemente em múltiplos passos com pausa natural (anti-block).
- **Chamadas principais:** `p.mouse.move`, `p.wait_for_timeout`, `float`, `random.uniform`, `random.randint`

##### `PlaywrightFlowDriver._smooth_click` (`L571–L579`, 9 linhas, CC=1)
- **Assinatura:** `def _smooth_click(self, x: float, y: float) -> None`
- **Docstring:** Move o mouse suavemente até `(x, y)` e realiza clique humano cadenciado.
- **Chamadas principais:** `self._smooth_move`, `p.mouse.down`, `p.wait_for_timeout`, `p.mouse.up`, `random.randint`

##### `PlaywrightFlowDriver._enter_flow_from_landing` (`L581–L606`, 26 linhas, CC=6) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _enter_flow_from_landing(self) -> bool`
- **Docstring:** Se cair na landing pública do flow.google.com, clica em 'Crie com o Google Flow'.
- **Chamadas principais:** `p.locator`, `loc.is_visible`, `loc.bounding_box`, `p.wait_for_timeout`, `loc.count`, `self._smooth_click`, `loc.click`
- **Desvios condicionais:** `L596: if loc.count() > 0 and loc.is_visible()`, `L598: if box`
- **Blocos try/except neste escopo:** L604 (`Exception` [SILENCIOSO])

##### `PlaywrightFlowDriver.open_flow` (`L608–L616`, 9 linhas, CC=1)
- **Assinatura:** `def open_flow(self) -> None`
- **Chamadas principais:** `self._call`, `self._ensure_open_impl`, `self._page.goto`, `self._page.wait_for_timeout`, `self._enter_flow_from_landing`

##### `PlaywrightFlowDriver.reload_page` (`L618–L630`, 13 linhas, CC=1)
- **Assinatura:** `def reload_page(self) -> None`
- **Docstring:** Recarrega a página atual do Flow limpando cache de anexos/configurações.
- **Mutações de estado (`self.*`):** `self._pinned_identity` (L623), `self._pinned_url` (L624), `self._settings_sig` (L625), `self._settings_url` (L626)
- **Chamadas principais:** `self._call`, `self._ensure_open_impl`, `self._page.reload`, `self._page.wait_for_timeout`

##### `PlaywrightFlowDriver.check_session` (`L632–L659`, 28 linhas, CC=15) — **Alertas:** ALTA_COMPLEXIDADE(CC=15), EXCEPT_SILENCIOSO(1), SEM_DOCSTRING
- **Assinatura:** `def check_session(self) -> tuple[bool, str]`
- **Chamadas principais:** `self._call`, `self._ensure_open_impl`, `detect_flow_blocker`, `self._page.goto`, `self._page.wait_for_timeout`, `self._enter_flow_from_landing`, `self._page.inner_text`, `(self._page.url or '').lower`, `self._find_prompt_box`
- **Desvios condicionais:** `L636: if not self._page.url or self._page.url == 'about:blank'`, `L646: if kind in ('auth', 'captcha')`, `L648: if kind == 'credits'`, `L650: if kind == 'unusual_activity'`, `L652: if 'flow' in (self._page.url or '').lower() or 'labs.googl`, `L654: if has_box`
- **Blocos try/except neste escopo:** L643 (`Exception` [SILENCIOSO])

##### `PlaywrightFlowDriver.inspect_dom` (`L661–L703`, 43 linhas, CC=2)
- **Assinatura:** `def inspect_dom(self) -> str`
- **Docstring:** Retorna um diagnóstico compacto dos elementos visíveis do Google Flow para depuração.
- **Chamadas principais:** `self._call`, `self._ensure_open_impl`, `p.evaluate`, `info.get`, `'\n'.join`, `lines.append`, `len`

##### `PlaywrightFlowDriver.generate_item` (`L705–L738`, 34 linhas, CC=1) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def generate_item(self, ingredients: list[str], prompt: str, out_dir: str | Path, *, mode: str = 'image', aspect_ratio: str = '9:16', model_name: str = 'Nano Banana 3', resolution: str = '1k', thinking_level: str = 'Baixo', batch_count: int = 4, prefer_2k_download: bool = True, identity_count: int = 0, status_cb: Callable[[str], None] | None = None, cancel_cb: Callable[[], bool] | None = None) -> list[str]`
- **Chamadas principais:** `self._call`, `self._generate_item_impl`

##### `PlaywrightFlowDriver._check_blockers_on_page` (`L740–L755`, 16 linhas, CC=10) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _check_blockers_on_page(self) -> None`
- **Chamadas principais:** `detect_flow_blocker`, `FlowBlockerDetected`, `FlowUnusualActivity`, `FlowModelLimitReached`, `FlowGenerationRefused`, `self._page.inner_text`
- **Desvios condicionais:** `L748: if kind in ('auth', 'captcha', 'credits')`, `L750: if kind == 'unusual_activity'`, `L752: if kind == 'model_limit'`, `L754: if kind == 'policy'`
- **Blocos try/except neste escopo:** L745 (`Exception` [SILENCIOSO])

##### `PlaywrightFlowDriver._find_prompt_box` (`L757–L780`, 24 linhas, CC=6) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _find_prompt_box(self)`
- **Chamadas principais:** `frame.locator`, `loc.is_visible`, `loc.count`
- **Desvios condicionais:** `L776: if loc.count() > 0 and loc.is_visible()`
- **Blocos try/except neste escopo:** L778 (`Exception` [SILENCIOSO])

##### `PlaywrightFlowDriver._snapshot_media_srcs` (`L782–L802`, 21 linhas, CC=5) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _snapshot_media_srcs(self) -> set[str]`
- **Docstring:** Coleta todas as URLs de <img> e <video> no documento principal e iframes.
- **Chamadas principais:** `set`, `frame.evaluate`, `all_srcs.add`
- **Blocos try/except neste escopo:** L800 (`Exception` [SILENCIOSO])

##### `PlaywrightFlowDriver._count_attached_chips` (`L804–L839`, 36 linhas, CC=4) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _count_attached_chips(self) -> int`
- **Chamadas principais:** `frame.evaluate`, `int`
- **Blocos try/except neste escopo:** L837 (`Exception` [SILENCIOSO])

##### `PlaywrightFlowDriver._confirm_crop_modal_if_open` (`L841–L870`, 30 linhas, CC=9) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _confirm_crop_modal_if_open(self) -> bool`
- **Docstring:** Clica em 'Crop and Save' / 'Cortar e salvar' / 'Save' caso o Flow abra modal de recorte.
- **Chamadas principais:** `range`, `p.wait_for_timeout`, `frame.locator`, `btn.is_visible`, `btn.is_enabled`, `btn.bounding_box`, `btn.count`, `self._smooth_click`, `btn.click`
- **Desvios condicionais:** `L860: if btn.count() > 0 and btn.is_visible() and btn.is_enabled`, `L862: if box`
- **Blocos try/except neste escopo:** L868 (`Exception` [SILENCIOSO])

##### `PlaywrightFlowDriver._find_all_file_inputs` (`L872–L883`, 12 linhas, CC=4)
- **Assinatura:** `def _find_all_file_inputs(self)`
- **Chamadas principais:** `frame.locator`, `range`, `locs.count`, `found.append`, `locs.nth`
- **Blocos try/except neste escopo:** L879 (`Exception`)

##### `PlaywrightFlowDriver._remove_composer_chips` (`L885–L917`, 33 linhas, CC=3) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _remove_composer_chips(self, keep_first: int = 0) -> int`
- **Docstring:** Remove chips/anexos do composer mantendo os `keep_first` primeiros (Folha + 3x4 fixos).
- **Chamadas principais:** `int`, `self._page.evaluate`
- **Blocos try/except neste escopo:** L915 (`Exception` [SILENCIOSO])

##### `PlaywrightFlowDriver._upload_ingredients` (`L919–L1098`, 180 linhas, CC=54) — **Alertas:** METODO_LONGO(180L), ALTA_COMPLEXIDADE(CC=54), EXCEPT_SILENCIOSO(3)
- **Assinatura:** `def _upload_ingredients(self, ingredients: list[str], *, identity_count: int = 0, status_cb: Callable[[str], None] | None = None) -> None`
- **Mutações de estado (`self.*`):** `self._pinned_identity` (L1089), `self._pinned_url` (L1090)
- **Chamadas principais:** `self._count_attached_chips`, `bool`, `self._snapshot_media_srcs`, `self._find_all_file_inputs`, `tuple`, `self._remove_composer_chips`, `p.wait_for_timeout`, `list`, `len`, `enumerate`, `RuntimeError`, `status_cb`, `(loc.get_attribute('accept') or '').lower`, `chosen.set_input_files`, `range`, `chosen.get_attribute`, `self._confirm_crop_modal_if_open`, `random.randint`, `frame.locator`, `btn.bounding_box`, `Path`, `loc.get_attribute`
- **Desvios condicionais:** `L938: if reuse_pinned`, `L955: if not to_upload`, `L965: if file_inputs`, `L1007: if uploaded_count < len(to_upload)`, `L1088: if uploaded_count == 0 or (after_chips <= before_chips and`, `L1096: if fixed_id`, `L943: if status_cb and to_upload`, `L952: if status_cb`, `L982: if is_multi and len(to_upload) > 1`, `L993: if uploaded_count == 0`
- **Blocos try/except neste escopo:** L973 (`Exception` [SILENCIOSO]), L979 (`Exception` [SILENCIOSO]), L990 (`Exception`), L1003 (`Exception`), L1054 (`Exception`), L1081 (`Exception` [SILENCIOSO])

##### `PlaywrightFlowDriver._find_create_button_box` (`L1100–L1144`, 45 linhas, CC=13) — **Alertas:** ALTA_COMPLEXIDADE(CC=13), EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _find_create_button_box(self) -> dict | None`
- **Docstring:** Localiza o botão real de Criar/Gerar (`arrow_forward` / ícone de envio) e devolve sua bounding box.
- **Chamadas principais:** `frame.locator`, `range`, `locs.count`, `locs.nth`, `(btn.get_attribute('aria-disabled') or '').lower`, `btn.bounding_box`, `btn.is_visible`, `btn.is_enabled`, `btn.get_attribute`
- **Desvios condicionais:** `L1132: if not btn.is_visible()`, `L1134: if not btn.is_enabled()`, `L1137: if aria_dis == 'true'`, `L1140: if box and box['width'] > 10 and (box['height'] > 10)`
- **Blocos try/except neste escopo:** L1127 (`Exception`), L1142 (`Exception` [SILENCIOSO])

##### `PlaywrightFlowDriver._collect_candidate_outputs` (`L1146–L1185`, 40 linhas, CC=6) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _collect_candidate_outputs(self, mode: str) -> list[tuple[object, str]]`
- **Docstring:** Escaneia documento principal + iframes atrás de mídias geradas pelo Google Flow.
- **Chamadas principais:** `set`, `frame.evaluate`, `seen.add`, `out.append`
- **Desvios condicionais:** `L1180: if src not in seen`
- **Blocos try/except neste escopo:** L1183 (`Exception` [SILENCIOSO])

##### `PlaywrightFlowDriver._try_download_2k_individual` (`L1187–L1294`, 108 linhas, CC=18) — **Alertas:** METODO_LONGO(108L), ALTA_COMPLEXIDADE(CC=18), EXCEPT_SILENCIOSO(2)
- **Assinatura:** `def _try_download_2k_individual(self, frame, src: str, out_dir: Path, ref_stem: str, ts: str, idx: int, *, status_cb: Callable[[str], None] | None = None) -> str | None`
- **Docstring:** Tenta baixar a imagem individual em 2K via hover -> botão Download -> opção 2K no Flow.
- **Chamadas principais:** `frame.evaluate`, `self._smooth_move`, `p.wait_for_timeout`, `dst.with_suffix`, `dl.save_as`, `os.replace`, `str`, `random.randint`, `p.expect_download`, `self._smooth_click`, `Path`, `frame.locator`, `p.keyboard.press`, `loc.is_visible`, `loc.is_enabled`, `loc.bounding_box`, `loc.count`, `status_cb`, `loc.click`
- **Desvios condicionais:** `L1217: if not rect`, `L1243: if not dl_btn_xy`, `L1279: if dl is None`, `L1266: if loc.count() > 0 and loc.is_visible() and loc.is_enabled`, `L1267: if status_cb`, `L1271: if box2k`
- **Operações de I/O / Subprocesso:** `os.replace` (L1290)
- **Blocos try/except neste escopo:** L1251 (`Exception`), L1277 (`Exception` [SILENCIOSO]), L1282 (`Exception` [SILENCIOSO]), L1293 (`Exception`)

##### `PlaywrightFlowDriver._download_generated_media` (`L1296–L1389`, 94 linhas, CC=25) — **Alertas:** METODO_LONGO(94L), ALTA_COMPLEXIDADE(CC=25), EXCEPT_SILENCIOSO(2)
- **Assinatura:** `def _download_generated_media(self, new_items: list[tuple[object, str]], out_dir: Path, ref_stem: str, mode: str, max_files: int = 4, prefer_2k: bool = True, status_cb: Callable[[str], None] | None = None) -> list[str]`
- **Chamadas principais:** `out_dir.mkdir`, `datetime.now().strftime`, `max`, `enumerate`, `int`, `datetime.now`, `self._try_download_2k_individual`, `frame.evaluate`, `str`, `str((b64_data or {}).get('mime', '')).lower`, `base64.b64decode`, `dst.with_suffix`, `tmp.write_bytes`, `os.replace`, `saved.append`, `(b64_data or {}).get`, `len`, `frame.locator`, `data_url.split`, `btn.is_visible`, `dl.save_as`, `btn.count`
- **Desvios condicionais:** `L1361: if saved`, `L1315: if prefer_2k and mode == 'image'`, `L1319: if path_2k`, `L1340: if ',' not in data_url`, `L1343: if len(raw_bytes) < 4096`, `L1345: if 'mp4' in mime or 'video' in mime`, `L1347: if 'jpeg' in mime or 'jpg' in mime`, `L1375: if btn.count() > 0 and btn.is_visible()`, `L1349: if 'webp' in mime`
- **Operações de I/O / Subprocesso:** `out_dir.mkdir` (L1308), `os.replace` (L1356), `os.replace` (L1383)
- **Blocos try/except neste escopo:** L1358 (`Exception` [SILENCIOSO]), L1386 (`Exception` [SILENCIOSO])

##### `PlaywrightFlowDriver._click_first_visible` (`L1391–L1422`, 32 linhas, CC=11) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _click_first_visible(self, selectors: tuple[str, ...], *, root: object | None = None, prefer_last: bool = False) -> bool`
- **Chamadas principais:** `list`, `scope.locator`, `base_loc.count`, `range`, `base_loc.nth`, `loc.bounding_box`, `p.wait_for_timeout`, `self._smooth_click`, `loc.click`, `loc.is_visible`, `loc.is_enabled`
- **Desvios condicionais:** `L1406: if cnt <= 0`, `L1411: if not (loc.is_visible() and loc.is_enabled())`, `L1414: if box`
- **Blocos try/except neste escopo:** L1420 (`Exception` [SILENCIOSO])

##### `PlaywrightFlowDriver._find_settings_popover` (`L1424–L1447`, 24 linhas, CC=6) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _find_settings_popover(self) -> object | None`
- **Docstring:** Localiza o container do popover de configurações aberto (Radix/MUI/dialog).
- **Chamadas principais:** `frame.locator`, `loc.is_visible`, `loc.count`
- **Desvios condicionais:** `L1443: if loc.count() > 0 and loc.is_visible()`
- **Blocos try/except neste escopo:** L1445 (`Exception` [SILENCIOSO])

##### `PlaywrightFlowDriver._popover_has_visible` (`L1449–L1460`, 12 linhas, CC=7) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _popover_has_visible(self, root: object | None, selectors: tuple[str, ...]) -> bool`
- **Chamadas principais:** `list`, `scope.locator`, `loc.is_visible`, `loc.count`
- **Desvios condicionais:** `L1456: if loc.count() > 0 and loc.is_visible()`
- **Blocos try/except neste escopo:** L1458 (`Exception` [SILENCIOSO])

##### `PlaywrightFlowDriver._ensure_flow_settings` (`L1462–L1634`, 173 linhas, CC=19) — **Alertas:** METODO_LONGO(173L), ALTA_COMPLEXIDADE(CC=19), EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _ensure_flow_settings(self, *, mode: str = 'image', aspect_ratio: str = '9:16', model_name: str = 'Nano Banana 3', resolution: str = '1k', thinking_level: str = 'Baixo', batch_count: int = 4, status_cb: Callable[[str], None] | None = None) -> None`
- **Docstring:** Abre o popover de configurações do Google Flow e aplica sempre o padrão configurado. Padrão: Imagem | 9:16 | Nano Banana 3 | 1k | Nível de raciocínio: Baixo | x4.
- **Mutações de estado (`self.*`):** `self._settings_sig` (L1633), `self._settings_url` (L1634)
- **Chamadas principais:** `self._find_settings_popover`, `think_map.get`, `self._click_first_visible`, `int`, `status_cb`, `p.wait_for_timeout`, `tuple`, `p.keyboard.press`, `self._popover_has_visible`, `max`, `min`, `mode.upper`, `resolution.upper`
- **Desvios condicionais:** `L1480: if self._settings_sig == sig and self._settings_url == (p.`, `L1483: if status_cb`, `L1491: if popover is None`, `L1514: if mode == 'image'`, `L1538: if aspect_ratio and (not self._popover_has_visible(popover`, `L1564: if model_name and (not self._popover_has_visible(popover, `, `L1588: if resolution`, `L1505: if not popover_open`, `L1552: if ar_open`, `L1576: if mod_open`
- **Blocos try/except neste escopo:** L1630 (`Exception` [SILENCIOSO])

##### `PlaywrightFlowDriver._generate_item_impl` (`L1636–L1818`, 183 linhas, CC=46) — **Alertas:** METODO_LONGO(183L), ALTA_COMPLEXIDADE(CC=46), EXCEPT_SILENCIOSO(3)
- **Assinatura:** `def _generate_item_impl(self, ingredients: list[str], prompt: str, out_dir: str | Path, *, mode: str = 'image', aspect_ratio: str = '9:16', model_name: str = 'Nano Banana 3', resolution: str = '1k', thinking_level: str = 'Baixo', batch_count: int = 4, prefer_2k_download: bool = True, identity_count: int = 0, status_cb: Callable[[str], None] | None = None, cancel_cb: Callable[[], bool] | None = None) -> list[str]`
- **Chamadas principais:** `self._ensure_open_impl`, `self._check_blockers_on_page`, `self._enter_flow_from_landing`, `self._find_prompt_box`, `self._ensure_flow_settings`, `self._upload_ingredients`, `prompt_box.bounding_box`, `p.wait_for_timeout`, `p.keyboard.press`, `' '.join`, `p.keyboard.insert_text`, `self._snapshot_media_srcs`, `self._find_create_button_box`, `self._smooth_click`, `self._download_generated_media`, `p.bring_to_front`, `status_cb`, `p.goto`, `cancel_cb`, `RuntimeError`, `prompt_box.click`, `(prompt_box.inner_text() or '').strip`
- **Desvios condicionais:** `L1661: if status_cb`, `L1663: if not p.url or ('flow' not in p.url.lower() and 'labs.goo`, `L1673: if prompt_box is None`, `L1713: if cancel_cb and cancel_cb()`, `L1717: if status_cb`, `L1720: if prompt_box is None`, `L1723: if box_rect`, `L1743: if len(typed_val) < min(10, len(clean_prompt))`, `L1755: if btn_box is None`, `L1760: if status_cb`
- **Blocos try/except neste escopo:** L1658 (`Exception` [SILENCIOSO]), L1690 (`Exception` [SILENCIOSO]), L1738 (`Exception`), L1741 (`Exception`), L1747 (`Exception` [SILENCIOSO])

#### Funções de Topo do Módulo

##### `detect_flow_blocker` (`L129–L175`, 47 linhas, CC=17) — **Alertas:** ALTA_COMPLEXIDADE(CC=17)
- **Assinatura:** `def detect_flow_blocker(url: str, body_text: str = '') -> tuple[str | None, str]`
- **Docstring:** Analisa URL e texto da página do Google Flow. Retorna `(mensagem, tipo)` onde `tipo` é: `"captcha"`, `"auth"`, `"unusual_activity"`, `"model_limit"`, `"credits"`, `"policy"` ou `""`.
- **Chamadas principais:** `(url or '').lower`, `(body_text or '').lower`
- **Desvios condicionais:** `L140: if phrase in low`, `L149: if part in u`, `L152: if phrase in low`, `L157: if phrase in low`, `L162: if phrase in low`, `L167: if phrase in low`, `L172: if phrase in low`

##### `collect_ingredients` (`L178–L216`, 39 linhas, CC=15) — **Alertas:** ALTA_COMPLEXIDADE(CC=15)
- **Assinatura:** `def collect_ingredients(sheet_photo: str, portrait_3x4: str, ref_image: str, *, include_3x4: bool = True, require_sheet: bool = True) -> list[str]`
- **Docstring:** Monta e valida a lista ordenada de ingredientes `[Folha, (3x4 opcional), Referência]`. Regra operacional: folha da modelo é obrigatória (`require_sheet=True`); sem folha anexada não gera.
- **Chamadas principais:** `bool`, `Path`, `FileNotFoundError`, `out.append`, `ValueError`, `str`, `ref_p.is_file`, `sheet_p.is_file`, `p34.is_file`
- **Desvios condicionais:** `L191: if not ref_p or not ref_p.is_file()`, `L197: if has_sheet and sheet_p is not None`, `L204: if include_3x4 and portrait_3x4`, `L209: if not out`, `L214: if str(ref_p) not in out`, `L199: if require_sheet`, `L206: if p34.is_file() and str(p34) not in out`

##### `has_qt_webengine` (`L219–L224`, 6 linhas, CC=2)
- **Assinatura:** `def has_qt_webengine() -> bool`
- **Blocos try/except neste escopo:** L223 (`Exception`)

##### `has_playwright` (`L227–L232`, 6 linhas, CC=2)
- **Assinatura:** `def has_playwright() -> bool`
- **Blocos try/except neste escopo:** L231 (`Exception`)

##### `_sleep_cancelable` (`L235–L251`, 17 linhas, CC=8)
- **Assinatura:** `def _sleep_cancelable(seconds: int, *, cancel_cb: Callable[[], bool] | None = None, status_cb: Callable[[str], None] | None = None, label: str = 'Aguardando') -> None`
- **Chamadas principais:** `max`, `int`, `min`, `time.sleep`, `cancel_cb`, `RuntimeError`, `divmod`, `status_cb`
- **Desvios condicionais:** `L244: if cancel_cb and cancel_cb()`, `L246: if status_cb and (rem == seconds or rem % 15 == 0 or rem <`

##### `generate_with_retries` (`L254–L428`, 175 linhas, CC=35) — **Alertas:** METODO_LONGO(175L), ALTA_COMPLEXIDADE(CC=35), EXCEPT_SILENCIOSO(3)
- **Assinatura:** `def generate_with_retries(driver: FlowDriver, item: flow_queue.FlowJobItem, config: flow_queue.FlowConfig, *, sheet_photo: str, portrait_3x4: str, out_dir: str | Path, identity_anchor: str = '', model_label: str = '', failures_json_path: str | Path | None = None, write_prompt_kit: bool = True, log_cb: Callable[[str], None] | None = None, status_cb: Callable[[str], None] | None = None, cancel_cb: Callable[[], bool] | None = None) -> list[str]`
- **Docstring:** Executa geração no Google Flow seguindo o procedimento operacional validado: - Exige Folha da modelo anexada (+ 3x4 opcional conforme `config.include_3x4`). - Injeta âncora de identidade no prompt. - Se bater limite no modelo principal (ex.: Nano Banana 3), fa
- **Chamadas principais:** `collect_ingredients`, `max`, `flow_queue.build_identity_prompt`, `(config.model_name or 'Nano Banana 3').strip`, `(config.fallback_model_name or 'Nano Banana 2.1').strip`, `int`, `bool`, `len`, `cancel_cb`, `RuntimeError`, `driver.generate_item`, `log_cb`, `FlowBlockerDetected`, `getattr`, `callable`, `_sleep_cancelable`, `FlowGenerationRefused`, `flow_queue.append_prompt_kit`, `flow_queue.apply_policy_tweak`, `min`, `fallback_model.lower`, `active_model.lower`
- **Desvios condicionais:** `L306: if cancel_cb and cancel_cb()`, `L310: if log_cb`, `L331: if not outputs`, `L333: if write_prompt_kit`, `L352: if not fallback_used and fallback_model and (fallback_mode`, `L362: if unusual_recoveries > 1`, `L367: if log_cb`, `L373: if callable(reload_fn)`, `L388: if policy_attempts < policy_max`, `L399: if failures_json_path is not None`
- **Blocos try/except neste escopo:** L343 (`Exception` [SILENCIOSO]), L347 (`FlowBlockerDetected`), L351 (`FlowModelLimitReached`), L360 (`FlowUnusualActivity`), L376 (`Exception` [SILENCIOSO]), L386 (`FlowGenerationRefused`), L410 (`Exception` [SILENCIOSO]), L414 (`Exception`)

### 5.10. `flow_queue.py` (410 linhas | 15,531 bytes)

- **Propósito do módulo:** Fila thread-safe e persistência atômica para automação em lote no Google Flow. Cada item combina a identidade fixa da modelo (imagem folha / character sheet + foto 3x4) com uma imagem de referência (pose/roupa/cenário) para geração em massa no Google Flow.
- **Importa módulos internos (0):** Nenhum
- **Importa externos/stdlib (9):** `__future__ (annotations)`, `dataclasses (asdict, dataclass, field)`, `datetime (datetime)`, `json`, `os`, `pathlib (Path)`, `random`, `threading`, `uuid`
- **Importado por (3):** `flow_browser.py`, `flow_ui.py`, `tests/test_video_and_flow.py`
- **Constantes de módulo:** `VALID_FLOW_STATUSES` (L17), `VALID_FLOW_MODES` (L18), `VALID_ASPECT_RATIOS` (L19), `DEFAULT_FLOW_PROMPT` (L21), `VALID_FLOW_MODELS` (L83), `VALID_FLOW_RESOLUTIONS` (L84), `VALID_THINKING_LEVELS` (L85), `VALID_BATCH_COUNTS` (L86), `_FAILURES_LOCK` (L338)
- **Resumo de estrutura:** 3 classe(s), 4 função(ões) de topo, 4 bloco(s) `except` (4 genéricos, 0 silenciosos).

#### Mapa de Tratamento de Exceções (`try/except`)
- `L305–L306`: `Exception` *(genérico)* — contexto: `bc = int(cfg.batch_count)`
- `L312–L313`: `Exception` *(genérico)* — contexto: `cfg.policy_max_retries = max(1, min(10, int(cfg.policy_max_retries)))`
- `L316–L317`: `Exception` *(genérico)* — contexto: `cfg.unusual_activity_wait_seconds = max(30, min(1800, int(cfg.unusual_activity_wait_second`
- `L363–L364`: `Exception` *(genérico)* — contexto: `existing = loaded["falhas"]`

#### Classe `FlowJobItem` (`L68–L80`, 13 linhas, 0 métodos)

#### Classe `FlowConfig` (`L90–L109`, 20 linhas, 0 métodos)

#### Classe `FlowQueue` (`L112–L335`, 224 linhas, 14 métodos)
- **Descrição:** Fila persistente e thread-safe de gerações no Google Flow.

##### `FlowQueue.__init__` (`L115–L122`, 8 linhas, CC=3)
- **Assinatura:** `def __init__(self, items: list[FlowJobItem] | None = None, config: FlowConfig | None = None) -> None`
- **Mutações de estado (`self.*`):** `self._lock` (L120)
- **Chamadas principais:** `threading.RLock`, `list`, `FlowConfig`
- **Concorrência / Timers:** `threading.RLock` (L120)

##### `FlowQueue.add_references` (`L124–L159`, 36 linhas, CC=13) — **Alertas:** ALTA_COMPLEXIDADE(CC=13), SEM_DOCSTRING
- **Assinatura:** `def add_references(self, paths: list[str | Path], *, prompt: str = '', mode: str = '', aspect_ratio: str = '', dedupe: bool = True) -> list[FlowJobItem]`
- **Chamadas principais:** `(prompt or self.config.default_prompt or DEFAULT_FLOW_PROMPT).str`, `str`, `FlowJobItem`, `self.items.append`, `added.append`, `existing_pending.add`, `Path`
- **Desvios condicionais:** `L145: if not raw_p`, `L148: if dedupe and s in existing_pending`

##### `FlowQueue.remove` (`L161–L166`, 6 linhas, CC=4)
- **Assinatura:** `def remove(self, idx: int) -> bool`
- **Chamadas principais:** `self.items.pop`, `len`

##### `FlowQueue.move_up` (`L168–L173`, 6 linhas, CC=3)
- **Assinatura:** `def move_up(self, idx: int) -> int`
- **Chamadas principais:** `len`

##### `FlowQueue.move_down` (`L175–L180`, 6 linhas, CC=3)
- **Assinatura:** `def move_down(self, idx: int) -> int`
- **Chamadas principais:** `len`

##### `FlowQueue.apply_prompt_to_all` (`L182–L191`, 10 linhas, CC=6)
- **Assinatura:** `def apply_prompt_to_all(self, prompt: str, only_pending: bool = True) -> int`
- **Chamadas principais:** `(prompt or '').strip`
- **Desvios condicionais:** `L187: if only_pending and it.status not in ('queued', 'paused')`

##### `FlowQueue.reset_failed` (`L193–L202`, 10 linhas, CC=4)
- **Assinatura:** `def reset_failed(self) -> int`

##### `FlowQueue.next_pending` (`L204–L209`, 6 linhas, CC=4)
- **Assinatura:** `def next_pending(self) -> FlowJobItem | None`

##### `FlowQueue.claim_next` (`L211–L221`, 11 linhas, CC=4)
- **Assinatura:** `def claim_next(self) -> FlowJobItem | None`
- **Docstring:** Reserva atomicamente o próximo item pendente para geração.
- **Chamadas principais:** `uuid.uuid4`

##### `FlowQueue.release_claim` (`L223–L252`, 30 linhas, CC=14) — **Alertas:** ALTA_COMPLEXIDADE(CC=14), SEM_DOCSTRING
- **Assinatura:** `def release_claim(self, item_id: str, claim_token: str, new_status: str, *, output_paths: list[str] | None = None, error_log: str = '') -> bool`
- **Chamadas principais:** `datetime.now().isoformat`, `it.output_paths.append`, `datetime.now`, `str`
- **Desvios condicionais:** `L232: if new_status not in VALID_FLOW_STATUSES`, `L236: if it.id != item_id`, `L238: if it.claim_token and claim_token and (it.claim_token != c`, `L242: if output_paths`, `L246: if error_log`, `L248: if new_status == 'done'`, `L244: if p and p not in it.output_paths`

##### `FlowQueue.compute_delay_seconds` (`L254–L258`, 5 linhas, CC=2)
- **Assinatura:** `def compute_delay_seconds(self, rng: random.Random | None = None) -> int`
- **Chamadas principais:** `max`, `r.randint`, `int`

##### `FlowQueue.stats` (`L260–L266`, 7 linhas, CC=4)
- **Assinatura:** `def stats(self) -> dict[str, int]`
- **Chamadas principais:** `len`

##### `FlowQueue.save` (`L268–L279`, 12 linhas, CC=3)
- **Assinatura:** `def save(self, path: str | Path) -> None`
- **Chamadas principais:** `Path`, `p.parent.mkdir`, `p.with_suffix`, `tmp.write_text`, `os.replace`, `asdict`, `json.dumps`
- **Operações de I/O / Subprocesso:** `p.parent.mkdir` (L271), `tmp.write_text` (L278), `os.replace` (L279)

##### `FlowQueue.load` (`L282–L335`, 54 linhas, CC=27) — **Alertas:** ALTA_COMPLEXIDADE(CC=27), SEM_DOCSTRING
- **Assinatura:** `def load(cls, path: str | Path) -> 'FlowQueue'`
- **Chamadas principais:** `Path`, `json.loads`, `set`, `FlowConfig`, `bool`, `data.get`, `cls`, `p.exists`, `p.read_text`, `FlowConfig.__dataclass_fields__.keys`, `str(cfg.model_name or '').strip`, `str(cfg.fallback_model_name or '').strip`, `int`, `max`, `str(cfg.flow_url or '').strip`, `FlowJobItem.__dataclass_fields__.keys`, `clean.get`, `items.append`, `cfg_raw.items`, `min`, `isinstance`, `FlowJobItem`
- **Desvios condicionais:** `L284: if not p.exists()`, `L291: if cfg.mode not in VALID_FLOW_MODES`, `L293: if cfg.aspect_ratio not in VALID_ASPECT_RATIOS`, `L295: if not str(cfg.model_name or '').strip()`, `L297: if not str(cfg.fallback_model_name or '').strip()`, `L299: if cfg.resolution not in VALID_FLOW_RESOLUTIONS`, `L301: if cfg.thinking_level not in VALID_THINKING_LEVELS`, `L318: if not str(cfg.flow_url or '').strip()`, `L324: if not isinstance(raw, dict)`, `L328: if st == 'running'`
- **Operações de I/O / Subprocesso:** `p.read_text` (L286)
- **Blocos try/except neste escopo:** L305 (`Exception`), L312 (`Exception`), L316 (`Exception`)

#### Funções de Topo do Módulo

##### `build_identity_prompt` (`L39–L52`, 14 linhas, CC=6)
- **Assinatura:** `def build_identity_prompt(base_prompt: str, identity_anchor: str = '') -> str`
- **Docstring:** Injeta a âncora física da modelo no prompt sem duplicar se já estiver presente.
- **Chamadas principais:** `(base_prompt or DEFAULT_FLOW_PROMPT).strip`, `' '.join((identity_anchor or '').split()).strip().rstrip`, `prompt.lower().find`, `anchor.lower`, `prompt.lower`, `' '.join((identity_anchor or '').split()).strip`, `len`, `' '.join`, `(identity_anchor or '').split`
- **Desvios condicionais:** `L43: if not anchor`, `L45: if anchor.lower() in prompt.lower()`, `L49: if idx >= 0`

##### `apply_policy_tweak` (`L55–L64`, 10 linhas, CC=4)
- **Assinatura:** `def apply_policy_tweak(base_prompt: str, attempt_index: int) -> str`
- **Docstring:** Aplica ajuste mínimo de vestimenta nas tentativas 2..5 após recusa por política.
- **Chamadas principais:** `(base_prompt or DEFAULT_FLOW_PROMPT).strip`, `min`, `tweak.lower`, `prompt.lower`, `len`

##### `record_flow_failure` (`L341–L381`, 41 linhas, CC=8)
- **Assinatura:** `def record_flow_failure(path: str | Path, *, model_id: str, ref_image: str, prompt: str, reason: str, attempts: int = 1, status: str = 'FALHADO NO FLOW') -> Path`
- **Docstring:** Registra item bloqueado/falhado no Flow em JSON atômico da modelo (`.tmp` + `os.replace`).
- **Chamadas principais:** `Path`, `p.parent.mkdir`, `p.exists`, `existing.append`, `p.with_suffix`, `tmp.write_text`, `os.replace`, `json.dumps`, `json.loads`, `isinstance`, `datetime.now().isoformat`, `str`, `int`, `p.read_text`, `datetime.now`, `loaded.get`
- **Desvios condicionais:** `L356: if p.exists()`, `L359: if isinstance(loaded, list)`, `L361: if isinstance(loaded, dict) and isinstance(loaded.get('fal`
- **Operações de I/O / Subprocesso:** `p.parent.mkdir` (L354), `tmp.write_text` (L379), `os.replace` (L380), `p.read_text` (L358)
- **Blocos try/except neste escopo:** L363 (`Exception`)

##### `append_prompt_kit` (`L384–L410`, 27 linhas, CC=6)
- **Assinatura:** `def append_prompt_kit(out_dir: str | Path, *, model_name: str, ref_image: str, prompt: str, output_paths: list[str], flow_model: str = 'Nano Banana 3') -> Path`
- **Docstring:** Mantém `prompts_kit.txt` na pasta do kit com os prompts e arquivos gerados (escrita atômica).
- **Chamadas principais:** `Path`, `d.mkdir`, `datetime.now().strftime`, `'\n'.join`, `kit_file.with_suffix`, `tmp.write_text`, `os.replace`, `kit_file.exists`, `kit_file.read_text`, `datetime.now`, `len`, `prompt.strip`
- **Operações de I/O / Subprocesso:** `d.mkdir` (L395), `tmp.write_text` (L408), `os.replace` (L409), `kit_file.read_text` (L398)

### 5.11. `flow_ui.py` (985 linhas | 40,138 bytes)

- **Propósito do módulo:** Aba ⚡ Automação Flow: geração em massa no Google Flow usando Folha + Foto 3x4 + Referências.
- **Importa módulos internos (5):** `flow_browser`, `flow_queue`, `gemini_helper`, `profiles`, `ui_common`
- **Importa externos/stdlib (6):** `PySide6.QtCore (QSize, Qt, QThreadPool, QTimer, Signal)`, `PySide6.QtGui (QIcon, QPixmap)`, `PySide6.QtWidgets (QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget)`, `__future__ (annotations)`, `datetime (datetime)`, `pathlib (Path)`
- **Importado por (1):** `app.py`
- **Constantes de módulo:** `RAIZ` (L36), `IMAGE_EXTS` (L37)
- **Resumo de estrutura:** 1 classe(s), 0 função(ões) de topo, 6 bloco(s) `except` (4 genéricos, 2 silenciosos).
- **Diagnóstico do arquivo:** 2 `except` silencioso(s) (L447, L486): adicionar logging estruturado ou tratamento específico.

#### Mapa de Tratamento de Exceções (`try/except`)
- `L447–L448`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `self._driver.close()`
- `L473–L475`: `Exception` *(genérico)* — contexto: `self.queue = flow_queue.FlowQueue.load(self.queue_file)`
- `L486–L487`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `self.queue.save(self.queue_file)`
- `L923–L924`: `flow_browser.FlowBlockerDetected` — contexto: `return ("ok", outs, "")`
- `L925–L926`: `flow_browser.FlowGenerationRefused` — contexto: `return ("blocker", [], str(exc))`
- `L927–L928`: `Exception` *(genérico)* — contexto: `return ("refused", [], str(exc))`

#### Classe `FlowAutomationPage(QWidget)` (`L40–L985`, 946 linhas, 42 métodos)
- **Descrição:** Automação em lote no Google Flow (Folha + 3x4 da modelo + lote de referências).

##### `FlowAutomationPage.__init__` (`L46–L372`, 327 linhas, CC=6) — **Alertas:** METODO_LONGO(327L)
- **Assinatura:** `def __init__(self, parent: QWidget | None = None) -> None`
- **Mutações de estado (`self.*`):** `self.queue` (L50), `self.pool` (L52), `self._tick_timer` (L65), `self.session_badge` (L82), `self.worker_badge` (L83), `self.stats_lbl` (L84), `self.sheet_status` (L119), `self.p34_status` (L128), `self.ref_list` (L155), `self.pv_sheet` (L186), `self.pv_3x4` (L187), `self.pv_ref` (L188), `self.pv_out` (L189), `self.prompt_edit` (L216), `self.countdown_lbl` (L222), `self.mode_combo` (L253), `self.ar_combo` (L261), `self.model_combo` (L276), `self.res_combo` (L287), `self.think_combo` (L293)
- **Chamadas principais:** `super().__init__`, `self._log_signal.connect`, `flow_queue.FlowQueue`, `QThreadPool.globalInstance`, `QTimer`, `self._tick_timer.setInterval`, `self._tick_timer.timeout.connect`, `QVBoxLayout`, `outer.setContentsMargins`, `outer.setSpacing`, `QFrame`, `hdr.setFixedHeight`, `hdr.setStyleSheet`, `QHBoxLayout`, `hl.setContentsMargins`, `hl.setSpacing`, `QLabel`, `t_lbl.setStyleSheet`, `ui_common.badge`, `self.stats_lbl.setStyleSheet`, `hl.addWidget`, `hl.addStretch`
- **Sinais Qt conectados:** `self._log_signal.connect(self._log)` (L48), `self._tick_timer.timeout.connect(self._on_tick)` (L67), `b_sheet.clicked.connect(self._pick_sheet_photo)` (L122), `b_3x4.clicked.connect(self._pick_3x4_photo)` (L131), `b_add_refs.clicked.connect(self._add_references)` (L144), `b_add_dir.clicked.connect(self._add_references_folder)` (L146), `b_retry_fail.clicked.connect(self._reset_failed)` (L149), `self.ref_list.currentRowChanged.connect(self._select_item)` (L157), `b_up.clicked.connect(self._move_up)` (L162), `b_dn.clicked.connect(self._move_down)` (L164), `b_rem.clicked.connect(self._remove_item)` (L166), `b_apply_p.clicked.connect(self._apply_prompt_all)` (L207), `b_gem_p.clicked.connect(self._optimize_prompt_gemini)` (L210), `self.prompt_edit.textChanged.connect(self._on_prompt_edited)` (L219), `b_open.clicked.connect(self._open_flow_browser)` (L241)
- **Concorrência / Timers:** `flow_queue.FlowQueue` (L50), `QThreadPool.globalInstance` (L52), `QTimer` (L65)

##### `FlowAutomationPage._make_slot_box` (`L375–L390`, 16 linhas, CC=1)
- **Assinatura:** `def _make_slot_box(title: str) -> tuple[QFrame, QLabel]`
- **Chamadas principais:** `QFrame`, `box.setStyleSheet`, `QVBoxLayout`, `bl.setContentsMargins`, `bl.setSpacing`, `QLabel`, `hdr.setAlignment`, `hdr.setStyleSheet`, `img.setAlignment`, `img.setMinimumSize`, `img.setStyleSheet`, `bl.addWidget`

##### `FlowAutomationPage._set_badge` (`L392–L396`, 5 linhas, CC=1)
- **Assinatura:** `def _set_badge(self, lbl: QLabel, text: str, kind: str) -> None`
- **Chamadas principais:** `lbl.setText`, `lbl.setObjectName`, `lbl.style().unpolish`, `lbl.style().polish`, `lbl.style`

##### `FlowAutomationPage._log` (`L398–L400`, 3 linhas, CC=1)
- **Assinatura:** `def _log(self, msg: str) -> None`
- **Chamadas principais:** `datetime.now().strftime`, `self.log_view.appendPlainText`, `datetime.now`

##### `FlowAutomationPage._run_async` (`L402–L423`, 22 linhas, CC=3)
- **Assinatura:** `def _run_async(self, fn, on_done, on_error = None) -> None`
- **Chamadas principais:** `ui_common.Worker`, `self._active_workers.append`, `w.signals.done.connect`, `w.signals.failed.connect`, `self.pool.start`, `_cleanup`, `on_done`, `self._active_workers.remove`, `on_error`, `self._log`
- **Sinais Qt conectados:** `w.signals.done.connect(_ok)` (L421), `w.signals.failed.connect(_fail)` (L422)
- **Concorrência / Timers:** `ui_common.Worker` (L403), `self.pool.start` (L423)

##### `FlowAutomationPage._session_dir` (`L427–L430`, 4 linhas, CC=2)
- **Assinatura:** `def _session_dir(self) -> Path`
- **Chamadas principais:** `self.profile.get_flow_session_dir`

##### `FlowAutomationPage._get_driver` (`L432–L439`, 8 linhas, CC=2)
- **Assinatura:** `def _get_driver(self) -> flow_browser.PlaywrightFlowDriver`
- **Mutações de estado (`self.*`):** `self._driver` (L434)
- **Chamadas principais:** `flow_browser.PlaywrightFlowDriver`, `self._session_dir`

##### `FlowAutomationPage.shutdown` (`L441–L449`, 9 linhas, CC=3) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def shutdown(self) -> None`
- **Mutações de estado (`self.*`):** `self._cancelled` (L442), `self._driver` (L449)
- **Chamadas principais:** `self._tick_timer.stop`, `self._driver.close`
- **Blocos try/except neste escopo:** L447 (`Exception` [SILENCIOSO])

##### `FlowAutomationPage.set_profile` (`L451–L481`, 31 linhas, CC=9) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def set_profile(self, prof: profiles.ModelProfile | None) -> None`
- **Mutações de estado (`self.*`):** `self.profile` (L454), `self._driver` (L462), `self.queue_file` (L464), `self.queue` (L477)
- **Chamadas principais:** `self.queue_file.exists`, `self._sync_config_ui`, `self._refresh_identity_preview`, `self._refresh_queue_list`, `self._driver.close`, `self.out_dir_edit.setText`, `flow_queue.FlowQueue`, `str`, `flow_queue.FlowQueue.load`, `self._log`
- **Desvios condicionais:** `L456: if prev_id is not None and prev_id == new_id`, `L460: if self._driver is not None`, `L463: if prof is not None`, `L470: if self.queue_file.exists()`
- **Concorrência / Timers:** `flow_queue.FlowQueue` (L477), `flow_queue.FlowQueue.load` (L472), `flow_queue.FlowQueue` (L475)
- **Blocos try/except neste escopo:** L473 (`Exception`)

##### `FlowAutomationPage._autosave` (`L483–L487`, 5 linhas, CC=2) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _autosave(self) -> None`
- **Chamadas principais:** `self.queue.save`
- **Blocos try/except neste escopo:** L486 (`Exception` [SILENCIOSO])

##### `FlowAutomationPage._set_slot_pixmap` (`L489–L506`, 18 linhas, CC=4)
- **Assinatura:** `def _set_slot_pixmap(self, lbl: QLabel, path: str, fallback: str) -> None`
- **Chamadas principais:** `QPixmap`, `pix.isNull`, `lbl.setPixmap`, `lbl.setText`, `pix.scaled`, `Path(path).is_file`, `max`, `Path`, `lbl.width`, `lbl.height`

##### `FlowAutomationPage._refresh_identity_preview` (`L508–L514`, 7 linhas, CC=5)
- **Assinatura:** `def _refresh_identity_preview(self) -> None`
- **Chamadas principais:** `self.sheet_status.setText`, `self.p34_status.setText`, `self._set_slot_pixmap`, `Path`

##### `FlowAutomationPage._pick_sheet_photo` (`L516–L527`, 12 linhas, CC=3)
- **Assinatura:** `def _pick_sheet_photo(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileName`, `QMessageBox.warning`, `profiles.set_identity_photo`, `self._refresh_identity_preview`, `self.profile_updated.emit`, `self._log`, `Path`

##### `FlowAutomationPage._pick_3x4_photo` (`L529–L540`, 12 linhas, CC=3)
- **Assinatura:** `def _pick_3x4_photo(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileName`, `QMessageBox.warning`, `profiles.set_identity_photo`, `self._refresh_identity_preview`, `self.profile_updated.emit`, `self._log`, `Path`

##### `FlowAutomationPage._thumb_icon` (`L544–L553`, 10 linhas, CC=3)
- **Assinatura:** `def _thumb_icon(self, path: str) -> QIcon | None`
- **Chamadas principais:** `QPixmap`, `pix.isNull`, `QIcon`, `pix.scaled`

##### `FlowAutomationPage._add_references` (`L555–L563`, 9 linhas, CC=2)
- **Assinatura:** `def _add_references(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileNames`, `self.queue.add_references`, `self._refresh_queue_list`, `self._autosave`, `self._log`, `self.prompt_edit.toPlainText`, `len`

##### `FlowAutomationPage._add_references_folder` (`L565–L573`, 9 linhas, CC=5)
- **Assinatura:** `def _add_references_folder(self) -> None`
- **Chamadas principais:** `QFileDialog.getExistingDirectory`, `sorted`, `self.queue.add_references`, `self._refresh_queue_list`, `self._autosave`, `self._log`, `str`, `self.prompt_edit.toPlainText`, `Path(d).rglob`, `len`, `p.is_file`, `Path`, `p.suffix.lower`

##### `FlowAutomationPage._reset_failed` (`L575–L579`, 5 linhas, CC=1)
- **Assinatura:** `def _reset_failed(self) -> None`
- **Chamadas principais:** `self.queue.reset_failed`, `self._refresh_queue_list`, `self._autosave`, `self._log`

##### `FlowAutomationPage._move_up` (`L581–L587`, 7 linhas, CC=2)
- **Assinatura:** `def _move_up(self) -> None`
- **Chamadas principais:** `self.ref_list.currentRow`, `self.queue.move_up`, `self._refresh_queue_list`, `self.ref_list.setCurrentRow`, `self._autosave`

##### `FlowAutomationPage._move_down` (`L589–L595`, 7 linhas, CC=2)
- **Assinatura:** `def _move_down(self) -> None`
- **Chamadas principais:** `self.ref_list.currentRow`, `self.queue.move_down`, `self._refresh_queue_list`, `self.ref_list.setCurrentRow`, `self._autosave`, `len`

##### `FlowAutomationPage._remove_item` (`L597–L601`, 5 linhas, CC=2)
- **Assinatura:** `def _remove_item(self) -> None`
- **Chamadas principais:** `self.ref_list.currentRow`, `self.queue.remove`, `self._refresh_queue_list`, `self._autosave`

##### `FlowAutomationPage._refresh_queue_list` (`L603–L631`, 29 linhas, CC=6)
- **Assinatura:** `def _refresh_queue_list(self) -> None`
- **Mutações de estado (`self.*`):** `self._current_idx` (L629)
- **Chamadas principais:** `self.ref_list.currentRow`, `self.ref_list.blockSignals`, `self.ref_list.clear`, `enumerate`, `self.queue.stats`, `self.stats_lbl.setText`, `icons.get`, `QListWidgetItem`, `self._thumb_icon`, `self.ref_list.addItem`, `self.progress.setValue`, `len`, `self.ref_list.setCurrentRow`, `li.setIcon`, `int`, `self._set_slot_pixmap`, `Path`
- **Desvios condicionais:** `L619: if st['total'] > 0`, `L624: if 0 <= cur < len(self.queue.items)`, `L612: if ic is not None`, `L626: if self.queue.items`

##### `FlowAutomationPage._select_item` (`L633–L645`, 13 linhas, CC=3)
- **Assinatura:** `def _select_item(self, row: int) -> None`
- **Mutações de estado (`self.*`):** `self._current_idx` (L634), `self._syncing_ui` (L638)
- **Chamadas principais:** `self._set_slot_pixmap`, `self.prompt_edit.setPlainText`, `len`

##### `FlowAutomationPage._on_prompt_edited` (`L647–L654`, 8 linhas, CC=3)
- **Assinatura:** `def _on_prompt_edited(self) -> None`
- **Chamadas principais:** `self.prompt_edit.toPlainText`, `self._autosave`, `len`

##### `FlowAutomationPage._apply_prompt_all` (`L656–L659`, 4 linhas, CC=1)
- **Assinatura:** `def _apply_prompt_all(self) -> None`
- **Chamadas principais:** `self.queue.apply_prompt_to_all`, `self._autosave`, `self._log`, `self.prompt_edit.toPlainText`

##### `FlowAutomationPage._optimize_prompt_gemini` (`L661–L682`, 22 linhas, CC=5)
- **Assinatura:** `def _optimize_prompt_gemini(self) -> None`
- **Chamadas principais:** `self._log`, `self._run_async`, `QMessageBox.warning`, `self.prompt_edit.toPlainText().strip`, `gemini_helper._call_gemini`, `new_p.strip`, `self.prompt_edit.setPlainText`, `self.prompt_edit.toPlainText`

##### `FlowAutomationPage._sync_config_ui` (`L686–L709`, 24 linhas, CC=5)
- **Assinatura:** `def _sync_config_ui(self) -> None`
- **Mutações de estado (`self.*`):** `self._syncing_ui` (L687)
- **Chamadas principais:** `self.mode_combo.setCurrentIndex`, `self.ar_combo.setCurrentIndex`, `(cfg.model_name or 'Nano Banana 3').strip`, `self.model_combo.findText`, `self.res_combo.setCurrentIndex`, `self.think_combo.setCurrentIndex`, `self.count_combo.setCurrentIndex`, `self.min_delay_spin.setValue`, `self.max_delay_spin.setValue`, `self.cb_auto_attach.setChecked`, `max`, `self.model_combo.setCurrentIndex`, `self.model_combo.setCurrentText`, `bool`, `self.out_dir_edit.setText`, `self.prompt_edit.setPlainText`, `self.mode_combo.findData`, `self.ar_combo.findData`, `self.res_combo.findData`, `self.think_combo.findData`, `self.count_combo.findData`, `int`

##### `FlowAutomationPage._on_config_edited` (`L711–L725`, 15 linhas, CC=9)
- **Assinatura:** `def _on_config_edited(self) -> None`
- **Chamadas principais:** `int`, `max`, `self.cb_auto_attach.isChecked`, `self.out_dir_edit.text().strip`, `self._autosave`, `self.mode_combo.currentData`, `self.ar_combo.currentData`, `(self.model_combo.currentText() or 'Nano Banana 3').strip`, `self.res_combo.currentData`, `self.think_combo.currentData`, `self.min_delay_spin.value`, `self.count_combo.currentData`, `self.max_delay_spin.value`, `self.out_dir_edit.text`, `self.model_combo.currentText`
- **Desvios condicionais:** `L712: if self._syncing_ui`

##### `FlowAutomationPage._reset_default_flow_settings` (`L727–L737`, 11 linhas, CC=1)
- **Assinatura:** `def _reset_default_flow_settings(self) -> None`
- **Chamadas principais:** `self._sync_config_ui`, `self._autosave`, `self._log`

##### `FlowAutomationPage._pick_output_dir` (`L739–L743`, 5 linhas, CC=2)
- **Assinatura:** `def _pick_output_dir(self) -> None`
- **Chamadas principais:** `QFileDialog.getExistingDirectory`, `self.out_dir_edit.text`, `self.out_dir_edit.setText`, `self._on_config_edited`

##### `FlowAutomationPage._open_flow_browser` (`L747–L761`, 15 linhas, CC=2)
- **Assinatura:** `def _open_flow_browser(self) -> None`
- **Chamadas principais:** `self._log`, `self._run_async`, `flow_browser.has_playwright`, `QMessageBox.information`, `self._get_driver().open_flow`, `QMessageBox.warning`, `self._session_dir`, `self._get_driver`

##### `FlowAutomationPage._check_flow_session` (`L763–L777`, 15 linhas, CC=4)
- **Assinatura:** `def _check_flow_session(self) -> None`
- **Chamadas principais:** `self._run_async`, `flow_browser.has_playwright`, `self._set_badge`, `self._get_driver().check_session`, `self._log`, `self._get_driver`

##### `FlowAutomationPage._inspect_flow_dom` (`L779–L788`, 10 linhas, CC=2)
- **Assinatura:** `def _inspect_flow_dom(self) -> None`
- **Chamadas principais:** `self._log`, `self._run_async`, `flow_browser.has_playwright`, `self._get_driver().inspect_dom`, `self._get_driver`

##### `FlowAutomationPage._validate_ready` (`L792–L809`, 18 linhas, CC=6)
- **Assinatura:** `def _validate_ready(self) -> bool`
- **Chamadas principais:** `flow_browser.has_playwright`, `QMessageBox.warning`, `self.queue.next_pending`, `QMessageBox.information`
- **Desvios condicionais:** `L793: if not flow_browser.has_playwright()`, `L796: if self.profile is None`, `L799: if not (self.profile.sheet_photo or self.profile.portrait_`, `L806: if self.queue.next_pending() is None`

##### `FlowAutomationPage._start_queue` (`L811–L822`, 12 linhas, CC=2)
- **Assinatura:** `def _start_queue(self) -> None`
- **Mutações de estado (`self.*`):** `self._running_queue` (L814), `self._paused` (L815), `self._cancelled` (L816)
- **Chamadas principais:** `self.btn_start.setEnabled`, `self.btn_test1.setEnabled`, `self.btn_pause.setEnabled`, `self.btn_pause.setText`, `self.btn_cancel.setEnabled`, `self._dispatch_next`, `self._validate_ready`

##### `FlowAutomationPage._run_single_now` (`L824–L833`, 10 linhas, CC=2)
- **Assinatura:** `def _run_single_now(self) -> None`
- **Mutações de estado (`self.*`):** `self._running_queue` (L827), `self._paused` (L828), `self._cancelled` (L829)
- **Chamadas principais:** `self.btn_start.setEnabled`, `self.btn_test1.setEnabled`, `self.btn_cancel.setEnabled`, `self._dispatch_next`, `self._validate_ready`

##### `FlowAutomationPage._toggle_pause` (`L835–L844`, 10 linhas, CC=2)
- **Assinatura:** `def _toggle_pause(self) -> None`
- **Mutações de estado (`self.*`):** `self._paused` (L836)
- **Chamadas principais:** `self._set_badge`, `self.btn_pause.setText`, `self._log`

##### `FlowAutomationPage._cancel_queue` (`L846–L851`, 6 linhas, CC=1)
- **Assinatura:** `def _cancel_queue(self) -> None`
- **Mutações de estado (`self.*`):** `self._cancelled` (L847), `self._running_queue` (L848)
- **Chamadas principais:** `self._tick_timer.stop`, `self._finish_ui`, `self._log`

##### `FlowAutomationPage._finish_ui` (`L853–L862`, 10 linhas, CC=2)
- **Assinatura:** `def _finish_ui(self, state: str = 'Idle') -> None`
- **Mutações de estado (`self.*`):** `self._running_queue` (L854), `self._generating_now` (L855)
- **Chamadas principais:** `self._tick_timer.stop`, `self.btn_start.setEnabled`, `self.btn_test1.setEnabled`, `self.btn_pause.setEnabled`, `self.btn_cancel.setEnabled`, `self.countdown_lbl.setText`, `self._set_badge`

##### `FlowAutomationPage._schedule_next_or_finish` (`L864–L877`, 14 linhas, CC=5)
- **Assinatura:** `def _schedule_next_or_finish(self) -> None`
- **Mutações de estado (`self.*`):** `self._countdown_sec` (L873)
- **Chamadas principais:** `self.queue.compute_delay_seconds`, `self._set_badge`, `self._log`, `self._finish_ui`, `self.queue.next_pending`, `self._tick_timer.isActive`, `self._tick_timer.start`

##### `FlowAutomationPage._on_tick` (`L879–L887`, 9 linhas, CC=5)
- **Assinatura:** `def _on_tick(self) -> None`
- **Chamadas principais:** `self._tick_timer.stop`, `self._dispatch_next`, `self.countdown_lbl.setText`

##### `FlowAutomationPage._dispatch_next` (`L889–L985`, 97 linhas, CC=21) — **Alertas:** METODO_LONGO(97L), ALTA_COMPLEXIDADE(CC=21)
- **Assinatura:** `def _dispatch_next(self, schedule_after: bool) -> None`
- **Mutações de estado (`self.*`):** `self._generating_now` (L898), `self._paused` (L959)
- **Chamadas principais:** `self.queue.claim_next`, `self._set_badge`, `self._refresh_queue_list`, `self._autosave`, `self._run_async`, `self._finish_ui`, `self.out_dir_edit.text().strip`, `str`, `self.queue.release_claim`, `self._log`, `flow_browser.generate_with_retries`, `self._schedule_next_or_finish`, `self.out_dir_edit.text`, `self._get_driver`, `self.cb_auto_attach.isChecked`, `len`, `self._select_item`, `self.btn_pause.setText`, `QMessageBox.warning`, `profiles.attach_files`, `self.profile_updated.emit`, `', '.join`
- **Desvios condicionais:** `L890: if self._cancelled`, `L894: if nxt is None`, `L934: if kind == 'ok'`, `L952: if kind == 'blocker'`, `L972: if schedule_after and (not self._cancelled)`, `L937: if self.cb_auto_attach.isChecked() and self.profile is not`, `L944: if 0 <= self._current_idx < len(self.queue.items)`, `L946: if schedule_after`, `L958: if cfg.pause_on_auth_or_credits`, `L939: if img_outs`
- **Blocos try/except neste escopo:** L923 (`flow_browser.FlowBlockerDetected`), L925 (`flow_browser.FlowGenerationRefused`), L927 (`Exception`)

### 5.12. `gemini_helper.py` (440 linhas | 18,086 bytes)

- **Propósito do módulo:** Integração com a API do Gemini para geração de legendas, reescrita e combinação em massa.
- **Importa módulos internos (4):** `emojis`, `ig_skills`, `profiles`, `ui_common`
- **Importa externos/stdlib (7):** `__future__ (annotations)`, `json`, `os`, `pathlib (Path)`, `re`, `urllib.error`, `urllib.request`
- **Importado por (5):** `ai_config_ui.py`, `batch_ui.py`, `flow_ui.py`, `poster_ui.py`, `tests/test_emoji_rewrite.py`
- **Constantes de módulo:** `AVAILABLE_MODELS` (L16), `GEMINI_MODEL` (L22), `_LEET_CLEAN_MAP` (L160)
- **Resumo de estrutura:** 0 classe(s), 17 função(ões) de topo, 6 bloco(s) `except` (4 genéricos, 3 silenciosos).
- **Diagnóstico do arquivo:** 3 `except` silencioso(s) (L145, L255, L380): adicionar logging estruturado ou tratamento específico.

#### Mapa de Tratamento de Exceções (`try/except`)
- `L79–L87`: `urllib.error.HTTPError` — contexto: `return "".join(p.get("text", "") for p in parts).strip()`
- `L88–L93`: `urllib.error.URLError` — contexto: `raise last_err from e`
- `L145–L146`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `out.append(p)`
- `L255–L256`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return [_enforce_user_emoji_rules(str(x), profile) for x in items if str(x).strip()]`
- `L380–L381`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return json.loads(m)`
- `L438–L439`: `Exception` *(genérico)* — contexto: `return {"items": out_items, "dicas": [ig_skills.humanize_text(str(d)) for d in (parsed.get`

#### Funções de Topo do Módulo

##### `get_model` (`L25–L27`, 3 linhas, CC=2)
- **Assinatura:** `def get_model() -> str`
- **Chamadas principais:** `ui_common.load_config`, `(cfg.get('gemini_model') or GEMINI_MODEL).strip`, `cfg.get`

##### `set_model` (`L30–L33`, 4 linhas, CC=1)
- **Assinatura:** `def set_model(model_id: str) -> None`
- **Chamadas principais:** `ui_common.load_config`, `model_id.strip`, `ui_common.save_config`

##### `get_api_key` (`L36–L38`, 3 linhas, CC=3)
- **Assinatura:** `def get_api_key() -> str`
- **Chamadas principais:** `ui_common.load_config`, `(cfg.get('gemini_api_key') or os.environ.get('GEMINI_API_KEY') or`, `cfg.get`, `os.environ.get`

##### `set_api_key` (`L41–L44`, 4 linhas, CC=1)
- **Assinatura:** `def set_api_key(key: str) -> None`
- **Chamadas principais:** `ui_common.load_config`, `key.strip`, `ui_common.save_config`

##### `_call_gemini` (`L47–L97`, 51 linhas, CC=19) — **Alertas:** ALTA_COMPLEXIDADE(CC=19)
- **Assinatura:** `def _call_gemini(prompt: str, api_key: str | None = None) -> str`
- **Chamadas principais:** `(api_key or get_api_key()).strip`, `get_model`, `json.dumps({'contents': [{'parts': [{'text': prompt}]}], 'generat`, `enumerate`, `RuntimeError`, `range`, `json.dumps`, `urllib.request.Request`, `get_api_key`, `''.join((p.get('text', '') for p in parts)).strip`, `urllib.request.urlopen`, `json.loads`, `data.get`, `(cands[0].get('content') or {}).get`, `e.read().decode`, `resp.read().decode`, `''.join`, `time.sleep`, `e.read`, `resp.read`, `cands[0].get`, `p.get`
- **Desvios condicionais:** `L51: if not key`, `L95: if last_err is not None`, `L75: if not cands`, `L82: if e.code in (429, 500, 502, 503, 504)`, `L90: if attempt == 0`, `L83: if attempt == 0`
- **Blocos try/except neste escopo:** L79 (`urllib.error.HTTPError`), L88 (`urllib.error.URLError`)

##### `_profile_context` (`L100–L124`, 25 linhas, CC=11)
- **Assinatura:** `def _profile_context(profile: profiles.ModelProfile) -> str`
- **Chamadas principais:** `'\n'.join`, `lines.append`, `', '.join`
- **Desvios condicionais:** `L106: if ai.archetypes`, `L108: if ai.tones`, `L110: if ai.cta_styles`, `L112: if ai.caption_lengths`, `L114: if ai.persona_notes`, `L116: if ai.target_audience`, `L118: if ai.must_include`, `L120: if ai.avoid_words`, `L122: if ai.extra_instructions`

##### `_load_reference_phrases` (`L130–L148`, 19 linhas, CC=9) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _load_reference_phrases() -> list[str]`
- **Chamadas principais:** `proj.exists`, `json.loads`, `set`, `data.get`, `Path(__file__).resolve`, `proj.read_text`, `((r.get('text') or {}).get('phrase') or '').strip`, `seen.add`, `out.append`, `Path`, `(r.get('text') or {}).get`, `r.get`
- **Desvios condicionais:** `L132: if _REF_PHRASES_CACHE is not None`, `L136: if proj.exists()`, `L142: if p and p not in seen`
- **Operações de I/O / Subprocesso:** `proj.read_text` (L138)
- **Blocos try/except neste escopo:** L145 (`Exception` [SILENCIOSO])

##### `_sample_reference_phrases` (`L151–L157`, 7 linhas, CC=3)
- **Assinatura:** `def _sample_reference_phrases(k: int = 16) -> str`
- **Chamadas principais:** `_load_reference_phrases`, `random.sample`, `'\n'.join`, `min`, `len`, `p.replace`, `chr`

##### `_sanitize_clean_hook` (`L180–L194`, 15 linhas, CC=9)
- **Assinatura:** `def _sanitize_clean_hook(text: str) -> str`
- **Docstring:** Remove leetspeak e emojis restritos preservando emojis compostos válidos e quebras de linha.
- **Chamadas principais:** `_LEET_CLEAN_MAP.items`, `'\n'.join((ln for ln in lines if ln)).strip`, `out.replace`, `emojis.extract_emoji_clusters`, `re.sub`, `re.sub('[ \\t]{2,}', ' ', ln).strip`, `re.escape`, `out.splitlines`, `'\n'.join`, `emojis.strip_emoji_modifiers`
- **Desvios condicionais:** `L182: if not text`, `L189: if emojis.strip_emoji_modifiers(cl) == bad_em`

##### `_enforce_user_emoji_rules` (`L197–L210`, 14 linhas, CC=8)
- **Assinatura:** `def _enforce_user_emoji_rules(text: str, profile: profiles.ModelProfile) -> str`
- **Docstring:** Garante copy limpa (sem leetspeak/emojis restritos) e respeita emoji de link (🔗) quando pedido.
- **Chamadas principais:** `ig_skills.humanize_text`, `_sanitize_clean_hook`, `f'{ai.must_include} {ai.extra_instructions}'.lower`, `re.search`, `m.start`
- **Desvios condicionais:** `L200: if not s`, `L206: if wants_link_emoji and '🔗' not in s`, `L208: if m`

##### `_mandatory_rules_block` (`L213–L228`, 16 linhas, CC=4)
- **Assinatura:** `def _mandatory_rules_block(profile: profiles.ModelProfile) -> str`
- **Chamadas principais:** `'\n'.join`, `rules.append`

##### `test_connection` (`L231–L232`, 2 linhas, CC=1)
- **Assinatura:** `def test_connection(api_key: str) -> str`
- **Chamadas principais:** `_call_gemini`

##### `generate_captions` (`L235–L257`, 23 linhas, CC=12) — **Alertas:** ALTA_COMPLEXIDADE(CC=12), EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def generate_captions(profile: profiles.ModelProfile, count: int = 10, topic: str = '') -> list[str]`
- **Chamadas principais:** `'\n'.join`, `_sample_reference_phrases`, `_call_gemini`, `_profile_context`, `_mandatory_rules_block`, `json.loads`, `_enforce_user_emoji_rules`, `raw.find`, `ln.lstrip`, `raw.splitlines`, `ln.strip`, `raw.rfind`, `str`, `str(x).strip`
- **Desvios condicionais:** `L251: if m`
- **Blocos try/except neste escopo:** L255 (`Exception` [SILENCIOSO])

##### `rewrite_caption` (`L260–L286`, 27 linhas, CC=6) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def rewrite_caption(caption: str, profile: profiles.ModelProfile, instruction: str = '') -> str`
- **Chamadas principais:** `_sample_reference_phrases`, `emojis.describe_emojis_for_ai`, `_enforce_user_emoji_rules`, `'\n'.join`, `_call_gemini`, `_profile_context`, `_mandatory_rules_block`
- **Desvios condicionais:** `L264: if emoji_info`

##### `rewrite_reelsproj_hooks` (`L289–L350`, 62 linhas, CC=18) — **Alertas:** ALTA_COMPLEXIDADE(CC=18)
- **Assinatura:** `def rewrite_reelsproj_hooks(src_path: str | Path, dst_path: str | Path | None = None, profile: profiles.ModelProfile | None = None, only_indices: set[int] | None = None, use_ai: bool = True, instruction: str = '', min_cut_kenburns: float = 3.5) -> dict`
- **Docstring:** Reescreve ganchos (`text.phrase`) de um `.reelsproj` operando EXCLUSIVAMENTE sobre o texto fornecido. Nunca lê nem analisa mídia de fundo (`reel`/`photo`), preserva `boxes`, `layouts`, `font_size` e `color`, mantém `text.rewrite = True`, ativa `kenburns = True
- **Chamadas principais:** `Path`, `json.loads`, `bool`, `enumerate`, `dst.parent.mkdir`, `dst.with_suffix`, `tmp.write_text`, `os.replace`, `src.read_text`, `data.get`, `ValueError`, `profiles.ModelProfile`, `float`, `dict`, `str(text_cfg.get('phrase', '')).strip`, `json.dumps`, `len`, `str`, `get_api_key`, `isinstance`, `item.get`, `rewrite_caption`
- **Desvios condicionais:** `L306: if data.get('formato') != 'editor-de-reels/projeto'`, `L316: if not isinstance(item, dict)`, `L319: if cut_val >= min_cut_kenburns and (not bool(item.get('ken`, `L323: if only_indices is not None and idx not in only_indices`, `L328: if raw_phrase`, `L329: if can_ai`, `L333: if new_phrase and new_phrase != raw_phrase`
- **Operações de I/O / Subprocesso:** `dst.parent.mkdir` (L340), `tmp.write_text` (L342), `os.replace` (L343), `src.read_text` (L305)

##### `recommend_batch_matches` (`L353–L382`, 30 linhas, CC=7) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def recommend_batch_matches(profile: profiles.ModelProfile, images: list[str], audios: list[str], captions: list[str]) -> dict`
- **Docstring:** Indica combinações ideais de foto + áudio + legenda e dicas de performance.
- **Chamadas principais:** `_call_gemini`, `Path`, `_profile_context`, `len`, `json.loads`, `ig_skills.humanize_text`, `raw.find`, `raw.rfind`
- **Desvios condicionais:** `L377: if m`
- **Blocos try/except neste escopo:** L380 (`Exception` [SILENCIOSO])

##### `optimize_poster_queue` (`L385–L439`, 55 linhas, CC=15) — **Alertas:** ALTA_COMPLEXIDADE(CC=15)
- **Assinatura:** `def optimize_poster_queue(profile: profiles.ModelProfile | None, items: list[dict]) -> dict`
- **Docstring:** Otimiza legendas e 1º comentário dos itens da fila do Postador com foco em alcance, conversão e baixo risco.
- **Chamadas principais:** `_sample_reference_phrases`, `_call_gemini`, `_profile_context`, `_mandatory_rules_block`, `json.loads`, `it.get`, `enumerate`, `json.dumps`, `parsed.get`, `str`, `out_items.append`, `Path`, `raw.find`, `ig_skills.humanize_text`, `isinstance`, `entry.get`, `_enforce_user_emoji_rules`, `raw.rfind`
- **Desvios condicionais:** `L420: if not m`, `L426: if not isinstance(entry, dict)`, `L430: if profile is not None`
- **Blocos try/except neste escopo:** L438 (`Exception`)

### 5.13. `ig_poster_browser.py` (435 linhas | 15,906 bytes)

- **Propósito do módulo:** Automação de navegador persistente para publicação de Instagram Reels. Suporta dois backends: 1) Navegador Embutido QtWebEngine (dentro da aba do app, se PySide6-Addons estiver instalado). 2) Playwright Chromium persistente (`user_data_dir` isolado por conta/perfil). Inclui: - Sessão persistente (cookies/localStorage s
- **Importa módulos internos (1):** `poster_queue`
- **Importa externos/stdlib (4):** `__future__ (annotations)`, `pathlib (Path)`, `time`, `typing (Callable, Protocol)`
- **Importado por (2):** `poster_ui.py`, `tests/test_poster.py`
- **Constantes de módulo:** `IG_URL` (L21), `_CHALLENGE_URL_PARTS` (L23), `_CHALLENGE_TEXT_PARTS` (L24)
- **Resumo de estrutura:** 3 classe(s), 4 função(ões) de topo, 12 bloco(s) `except` (11 genéricos, 6 silenciosos).
- **Diagnóstico do arquivo:** 6 `except` silencioso(s) (L199, L252, L314, L390, L418, L423): adicionar logging estruturado ou tratamento específico.

#### Mapa de Tratamento de Exceções (`try/except`)
- `L98–L99`: `ChallengeDetected` — contexto: `return`
- `L100–L109`: `Exception` *(genérico)* — contexto: `raise`
- `L118–L119`: `Exception` *(genérico)* — contexto: `return True`
- `L126–L127`: `Exception` *(genérico)* — contexto: `return True`
- `L174–L175`: `BaseException` *(genérico)* — contexto: `box["res"] = fn()`
- `L199–L200`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return`
- `L252–L253`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `txt = self._page.inner_text("body")[:2000]`
- `L314–L315`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `break`
- `L390–L391`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `body = p.inner_text("body").lower()`
- `L406–L410`: `Exception` *(genérico)* — contexto: `break`
- `L418–L419`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `self._ctx.close()`
- `L423–L424`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `self._pw.stop()`

#### Classe `ChallengeDetected(RuntimeError)` (`L39–L40`, 2 linhas, 0 métodos)
- **Descrição:** Levantado quando o Instagram exibe checkpoint, 2FA, login expirado ou bloqueio.

#### Classe `PostDriver(Protocol)` (`L43–L50`, 8 linhas, 1 métodos)

##### `PostDriver.upload_reel` (`L44–L50`, 7 linhas, CC=1)
- **Assinatura:** `def upload_reel(self, video_path: str, caption: str, first_comment: str = '', status_cb: Callable[[str], None] | None = None) -> None`

#### Classe `PlaywrightInstagramDriver` (`L130–L435`, 306 linhas, 12 métodos)
- **Descrição:** Driver persistente usando Playwright Chromium (`user_data_dir` isolado por sessão). Todas as chamadas ao Playwright rodam numa única thread dedicada para respeitar a afinidade de thread do greenlet mesmo quando acionado por Workers do Qt.

##### `PlaywrightInstagramDriver.__init__` (`L137–L157`, 21 linhas, CC=1)
- **Assinatura:** `def __init__(self, session_dir: str | Path, proxy_server: str = '', block_heavy_media: bool = True, headless: bool = False) -> None`
- **Mutações de estado (`self.*`):** `self.session_dir` (L147), `self.proxy_server` (L149), `self.block_heavy_media` (L150), `self.headless` (L151), `self._pw` (L152), `self._ctx` (L153), `self._page` (L154), `self._uploading` (L155)
- **Chamadas principais:** `Path`, `self.session_dir.mkdir`, `proxy_server.strip`, `queue.Queue`
- **Operações de I/O / Subprocesso:** `self.session_dir.mkdir` (L148)
- **Concorrência / Timers:** `queue.Queue` (L156)

##### `PlaywrightInstagramDriver._ensure_thread` (`L159–L180`, 22 linhas, CC=6)
- **Assinatura:** `def _ensure_thread(self) -> None`
- **Mutações de estado (`self.*`):** `self._thread` (L179)
- **Chamadas principais:** `threading.Thread`, `self._thread.start`, `self._thread.is_alive`, `self._cmd_q.get`, `self._close_impl`, `fn`, `done_ev.set`
- **Desvios condicionais:** `L162: if self._thread is not None and self._thread.is_alive()`, `L168: if item is None`
- **Concorrência / Timers:** `threading.Thread` (L179)
- **Blocos try/except neste escopo:** L174 (`BaseException`)

##### `PlaywrightInstagramDriver._call` (`L182–L192`, 11 linhas, CC=2)
- **Assinatura:** `def _call(self, fn)`
- **Chamadas principais:** `self._ensure_thread`, `threading.Event`, `self._cmd_q.put`, `ev.wait`, `box.get`

##### `PlaywrightInstagramDriver._ensure_open_impl` (`L194–L222`, 29 linhas, CC=9) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _ensure_open_impl(self) -> None`
- **Mutações de estado (`self.*`):** `self._pw` (L204), `self._ctx` (L213), `self._page` (L214)
- **Chamadas principais:** `sync_playwright().start`, `self._pw.chromium.launch_persistent_context`, `self._close_impl`, `str`, `self._ctx.new_page`, `self._page.route`, `sync_playwright`, `self._page.is_closed`, `route.abort`, `route.continue_`
- **Desvios condicionais:** `L195: if self._page is not None`, `L211: if self.proxy_server`, `L216: if self.block_heavy_media`, `L197: if not self._page.is_closed()`, `L218: if not self._uploading and route.request.resource_type in `
- **Blocos try/except neste escopo:** L199 (`Exception` [SILENCIOSO])

##### `PlaywrightInstagramDriver.ensure_open` (`L224–L225`, 2 linhas, CC=1)
- **Assinatura:** `def ensure_open(self) -> None`
- **Chamadas principais:** `self._call`

##### `PlaywrightInstagramDriver.open_login` (`L227–L232`, 6 linhas, CC=1)
- **Assinatura:** `def open_login(self) -> None`
- **Chamadas principais:** `self._call`, `self._ensure_open_impl`, `self._page.goto`

##### `PlaywrightInstagramDriver.check_session` (`L234–L245`, 12 linhas, CC=3)
- **Assinatura:** `def check_session(self) -> tuple[bool, str]`
- **Chamadas principais:** `self._call`, `self._ensure_open_impl`, `self._page.goto`, `self._page.wait_for_timeout`, `detect_challenge`, `self._page.locator('body').count`, `self._page.inner_text`, `self._page.locator`

##### `PlaywrightInstagramDriver._assert_safe` (`L247–L256`, 10 linhas, CC=3) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _assert_safe(self) -> None`
- **Chamadas principais:** `detect_challenge`, `ChallengeDetected`, `self._page.inner_text`
- **Blocos try/except neste escopo:** L252 (`Exception` [SILENCIOSO])

##### `PlaywrightInstagramDriver.upload_reel` (`L258–L265`, 8 linhas, CC=1)
- **Assinatura:** `def upload_reel(self, video_path: str, caption: str, first_comment: str = '', status_cb: Callable[[str], None] | None = None) -> None`
- **Chamadas principais:** `self._call`, `self._upload_reel_impl`

##### `PlaywrightInstagramDriver._upload_reel_impl` (`L267–L412`, 146 linhas, CC=39) — **Alertas:** METODO_LONGO(146L), ALTA_COMPLEXIDADE(CC=39), EXCEPT_SILENCIOSO(2)
- **Assinatura:** `def _upload_reel_impl(self, video_path: str, caption: str, first_comment: str = '', status_cb: Callable[[str], None] | None = None) -> None`
- **Mutações de estado (`self.*`):** `self._uploading` (L277)
- **Chamadas principais:** `self._ensure_open_impl`, `p.goto`, `p.wait_for_timeout`, `self._assert_safe`, `file_input.wait_for`, `file_input.set_input_files`, `range`, `caption.strip`, `first_comment.strip`, `status_cb`, `RuntimeError`, `p.locator`, `any`, `str(exc).lower`, `loc.count`, `loc.click`, `loc.is_visible`, `cloc.is_visible`, `cloc.click`, `p.inner_text('body').lower`, `self._close_impl`, `cloc.count`
- **Desvios condicionais:** `L279: if status_cb`, `L303: if not clicked`, `L355: if caption.strip()`, `L371: if status_cb`, `L380: if not shared`, `L396: if first_comment.strip()`, `L299: if loc.count() > 0`, `L310: if loc.count() > 0 and loc.is_visible()`, `L332: if cloc.count() > 0 and cloc.is_visible()`, `L351: if not advanced`
- **Blocos try/except neste escopo:** L314 (`Exception` [SILENCIOSO]), L390 (`Exception` [SILENCIOSO]), L406 (`Exception`)

##### `PlaywrightInstagramDriver._close_impl` (`L414–L427`, 14 linhas, CC=5) — **Alertas:** EXCEPT_SILENCIOSO(2)
- **Assinatura:** `def _close_impl(self) -> None`
- **Mutações de estado (`self.*`):** `self._ctx` (L425), `self._page` (L426), `self._pw` (L427)
- **Chamadas principais:** `self._ctx.close`, `self._pw.stop`
- **Blocos try/except neste escopo:** L418 (`Exception` [SILENCIOSO]), L423 (`Exception` [SILENCIOSO])

##### `PlaywrightInstagramDriver.close` (`L429–L435`, 7 linhas, CC=3)
- **Assinatura:** `def close(self) -> None`
- **Mutações de estado (`self.*`):** `self._thread` (L435)
- **Chamadas principais:** `self._thread.is_alive`, `self._cmd_q.put`, `self._thread.join`, `self._close_impl`

#### Funções de Topo do Módulo

##### `detect_challenge` (`L53–L65`, 13 linhas, CC=9)
- **Assinatura:** `def detect_challenge(url: str, body_text: str = '') -> str | None`
- **Docstring:** Retorna descrição do bloqueio/desafio caso detectado na URL ou texto da página.
- **Chamadas principais:** `(url or '').lower`, `(body_text or '').lower`
- **Desvios condicionais:** `L57: if part in u`, `L63: if phrase in low`, `L58: if 'login' in part or 'two_factor' in part`

##### `publish_with_retries` (`L68–L111`, 44 linhas, CC=11)
- **Assinatura:** `def publish_with_retries(driver: PostDriver, item: poster_queue.QueueItem, config: poster_queue.SchedulerConfig, log_cb: Callable[[str], None] | None = None, status_cb: Callable[[str], None] | None = None, cancel_cb: Callable[[], bool] | None = None) -> None`
- **Docstring:** Executa upload_reel com até `config.max_retries` tentativas e backoff. Propaga `ChallengeDetected` imediatamente sem retentar para pausar a fila com segurança.
- **Chamadas principais:** `Path`, `max`, `range`, `vpath.is_file`, `FileNotFoundError`, `int`, `cancel_cb`, `RuntimeError`, `driver.upload_reel`, `log_cb`, `str`, `min`, `time.sleep`
- **Desvios condicionais:** `L80: if not vpath.is_file()`, `L86: if cancel_cb and cancel_cb()`, `L89: if log_cb`, `L103: if log_cb`, `L105: if attempt < attempts`, `L107: if log_cb`
- **Blocos try/except neste escopo:** L98 (`ChallengeDetected`), L100 (`Exception`)

##### `has_qt_webengine` (`L114–L119`, 6 linhas, CC=2)
- **Assinatura:** `def has_qt_webengine() -> bool`
- **Blocos try/except neste escopo:** L118 (`Exception`)

##### `has_playwright` (`L122–L127`, 6 linhas, CC=2)
- **Assinatura:** `def has_playwright() -> bool`
- **Blocos try/except neste escopo:** L126 (`Exception`)

### 5.14. `ig_skills.py` (143 linhas | 5,357 bytes)

- **Propósito do módulo:** Ferramentas inspiradas no `instagram-agent-skill`: - Humanizer (remove caracteres invisíveis, travessões e clichês de IA) - Hook Score (pontuação de força do gancho nos primeiros 2s) - Prévia de legenda do feed (corte nos primeiros 125 caracteres antes do '... mais')
- **Importa módulos internos (0):** Nenhum
- **Importa externos/stdlib (2):** `__future__ (annotations)`, `re`
- **Importado por (3):** `batch_ui.py`, `gemini_helper.py`, `tests/test_v2.py`
- **Constantes de módulo:** `_INVISIBLE_RE` (L11), `_AI_SLOP` (L14), `HOOK_FORMULAS` (L20), `_HIGH_RISK_WORDS` (L78), `_EXPLICIT_CTA_RE` (L83)
- **Resumo de estrutura:** 0 classe(s), 4 função(ões) de topo, 0 bloco(s) `except` (0 genéricos, 0 silenciosos).

#### Funções de Topo do Módulo

##### `humanize_text` (`L30–L39`, 10 linhas, CC=2)
- **Assinatura:** `def humanize_text(text: str) -> str`
- **Docstring:** Remove caracteres invisíveis, travessões de IA e normaliza espaços.
- **Chamadas principais:** `_INVISIBLE_RE.sub`, `s.replace('—', ', ').replace`, `s.replace('“', '"').replace('”', '"').replace('‘', "'").replace`, `re.sub`, `s.strip`, `s.replace`, `s.replace('“', '"').replace('”', '"').replace`, `s.replace('“', '"').replace`

##### `score_hook` (`L42–L67`, 26 linhas, CC=10)
- **Assinatura:** `def score_hook(text: str) -> tuple[int, list[str]]`
- **Docstring:** Pontua um hook/legenda de 0 a 100 e devolve dicas rápidas.
- **Chamadas principais:** `humanize_text`, `s.split`, `any`, `re.search`, `s.lower`, `len`, `tips.append`, `max`, `min`
- **Desvios condicionais:** `L45: if not s`, `L50: if len(words) <= 12`, `L55: if any((ch in s for ch in ('?', '!', '👀', '🔥', '😈', '🖤')))`, `L57: if re.search('\\b(eu|você|tu|meu|minha|seu|sua)\\b', s, re`, `L62: if any((slop in low for slop in _AI_SLOP))`, `L65: if '—' in text`, `L52: if len(words) > 22`

##### `feed_fold_preview` (`L70–L75`, 6 linhas, CC=2)
- **Assinatura:** `def feed_fold_preview(caption: str, limit: int = 125) -> tuple[str, str]`
- **Docstring:** Separa o que aparece antes e depois do '... mais' no feed do Instagram.
- **Chamadas principais:** `humanize_text`, `len`, `s[limit:].lstrip`, `s[:limit].rstrip`

##### `score_risk` (`L86–L142`, 57 linhas, CC=20) — **Alertas:** ALTA_COMPLEXIDADE(CC=20)
- **Assinatura:** `def score_risk(text: str, *, has_audio: bool = True, duration: float = 5.0, clean_metadata: bool = True) -> tuple[int, str, list[str]]`
- **Docstring:** Calcula o Risk Score (0-100) de shadowban/alcance/qualidade do vídeo. Retorna (score, nivel ['Baixo'|'Médio'|'Alto'], motivos). Quanto MENOR o score, mais seguro e limpo para Instagram/TikTok/Kwai.
- **Chamadas principais:** `humanize_text`, `s.lower`, `_EXPLICIT_CTA_RE.search`, `s.split`, `max`, `min`, `reasons.append`, `len`, `re.search`, `c.isalpha`, `sum`, `', '.join`, `re.escape`, `c.isupper`
- **Desvios condicionais:** `L104: if flagged`, `L108: if _EXPLICIT_CTA_RE.search(low)`, `L113: if len(letters) >= 12 and sum((1 for c in letters if c.isu`, `L117: if '!!!' in s or '???' in s`, `L122: if len(words) > 28`, `L126: if not clean_metadata`, `L130: if duration < 2.0`, `L134: if not has_audio`, `L140: if not reasons`

### 5.15. `ocr.py` (251 linhas | 8,682 bytes)

- **Propósito do módulo:** Leitura da frase do Reels (OCR) para o usuário conferir e editar. Ordem de tentativa, tudo offline: 1) OCR nativo do Windows 10/11 (Windows.Media.Ocr) — pacotes `winrt-*` do requirements; usa o idioma português se estiver instalado no Windows, senão o idioma do usuário. 2) Tesseract, se estiver instalado (PATH ou C:\Pr
- **Importa módulos internos (0):** Nenhum
- **Importa externos/stdlib (9):** `__future__ (annotations)`, `cv2`, `numpy`, `os`, `pathlib (Path)`, `re`, `shutil`, `subprocess`, `tempfile`
- **Importado por (2):** `core.py`, `tests/test_ocr.py`
- **Constantes de módulo:** `NO_WINDOW` (L24), `_ACCENTS` (L166), `_ZIPF` (L206), `_SHORT_OK` (L222)
- **Resumo de estrutura:** 0 classe(s), 12 função(ões) de topo, 6 bloco(s) `except` (6 genéricos, 2 silenciosos).
- **Diagnóstico do arquivo:** 2 `except` silencioso(s) (L67, L126): adicionar logging estruturado ou tratamento específico.

#### Mapa de Tratamento de Exceções (`try/except`)
- `L53–L54`: `Exception` *(genérico)* — contexto: `from winrt.windows.storage.streams import DataWriter`
- `L67–L68`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `break`
- `L81–L82`: `Exception` *(genérico)* — contexto: `return asyncio.run(run())`
- `L114–L115`: `Exception` *(genérico)* — contexto: `return [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]`
- `L126–L127`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return "windows"`
- `L217–L218`: `Exception` *(genérico)* — contexto: `_ZIPF = lambda w: zipf_frequency(w, "pt")  # noqa: E731`

#### Funções de Topo do Módulo

##### `clean_text_image` (`L27–L38`, 12 linhas, CC=3)
- **Assinatura:** `def clean_text_image(roi_bgr: np.ndarray, alpha: np.ndarray, key_rgb: tuple[int, int, int], tolerance: int) -> np.ndarray`
- **Docstring:** Letras (cor das letras ∩ máscara) em preto sobre branco, ampliadas e com margem.
- **Chamadas principais:** `np.array`, `np.where(letters, 0, 255).astype`, `cv2.copyMakeBorder`, `cv2.resize`, `np.abs(roi_bgr.astype(np.int16) - key).max`, `np.where`, `np.abs`, `roi_bgr.astype`

##### `_windows_ocr` (`L43–L82`, 40 linhas, CC=10) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _windows_ocr(gray: np.ndarray) -> list[str] | None`
- **Chamadas principais:** `cv2.cvtColor`, `DataWriter`, `writer.write_bytes`, `SoftwareBitmap.create_copy_from_buffer`, `asyncio.run`, `OcrEngine.try_create_from_user_profile_languages`, `bytes`, `writer.detach_buffer`, `engine.recognize_async`, `run`, `Language`, `OcrEngine.is_language_supported`, `bgra.tobytes`, `OcrEngine.try_create_from_language`
- **Desvios condicionais:** `L44: if os.name != 'nt'`, `L69: if engine is None`, `L71: if engine is None`, `L64: if OcrEngine.is_language_supported(lang)`
- **Blocos try/except neste escopo:** L53 (`Exception`), L67 (`Exception` [SILENCIOSO]), L81 (`Exception`)

##### `_find_tesseract` (`L87–L96`, 10 linhas, CC=6)
- **Assinatura:** `def _find_tesseract() -> str | None`
- **Chamadas principais:** `shutil.which`, `os.environ.get`, `cand.exists`, `str`, `Path`
- **Desvios condicionais:** `L89: if exe`, `L91: if os.name == 'nt'`, `L94: if base and cand.exists()`
- **Operações de I/O / Subprocesso:** `shutil.which` (L88)

##### `_tesseract_ocr` (`L99–L117`, 19 linhas, CC=6)
- **Assinatura:** `def _tesseract_ocr(gray: np.ndarray) -> list[str] | None`
- **Chamadas principais:** `_find_tesseract`, `Path`, `tempfile.mkdtemp`, `cv2.imwrite`, `subprocess.run`, `shutil.rmtree`, `str`, `ln.strip`, `res.stdout.splitlines`
- **Desvios condicionais:** `L101: if not exe`
- **Operações de I/O / Subprocesso:** `subprocess.run` (L109), `shutil.rmtree` (L117), `subprocess.run` (L107)
- **Blocos try/except neste escopo:** L114 (`Exception`)

##### `available` (`L120–L128`, 9 linhas, CC=4) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def available() -> str`
- **Docstring:** Nome do OCR que será usado ('windows', 'tesseract' ou '').
- **Chamadas principais:** `_find_tesseract`
- **Blocos try/except neste escopo:** L126 (`Exception` [SILENCIOSO])

##### `_read_single_glyph` (`L131–L153`, 23 linhas, CC=9)
- **Assinatura:** `def _read_single_glyph(gray: np.ndarray) -> list[str]`
- **Docstring:** Windows OCR ignora um único caractere isolado (ex.: '0', '1', '2'). Repetindo o glifo 3 vezes lado a lado ele lê '000' -> '0'.
- **Chamadas principais:** `np.where`, `int`, `np.full`, `cv2.copyMakeBorder`, `len`, `np.hstack`, `fn`, `max`, `''.join`, `ys.max`, `ys.min`, `xs.max`, `xs.min`, `lines[0].split`, `tok[0].isalnum`
- **Desvios condicionais:** `L135: if len(ys) < 20`, `L139: if gh < 12 or gw > gh * 1.4`, `L149: if lines`, `L151: if len(tok) == 3 and tok[0] == tok[1] == tok[2] and tok[0]`

##### `read_lines` (`L156–L162`, 7 linhas, CC=5)
- **Assinatura:** `def read_lines(gray: np.ndarray) -> list[str]`
- **Docstring:** Lê as linhas de texto de uma imagem preto-sobre-branco.
- **Chamadas principais:** `_read_single_glyph`, `fn`, `_tidy`

##### `_fix_word` (`L174–L184`, 11 linhas, CC=5)
- **Assinatura:** `def _fix_word(m: re.Match) -> str`
- **Chamadas principais:** `m.group`, `w.lower`, `_ACCENTS.get`, `w[0].isupper`, `w.isupper`, `rep.upper`, `len`, `rep[0].upper`

##### `_tidy` (`L187–L194`, 8 linhas, CC=1)
- **Assinatura:** `def _tidy(s: str) -> str`
- **Chamadas principais:** `' '.join`, `s.replace("''", '"').replace`, `re.sub`, `s.split`, `s.replace`

##### `_lower_i` (`L197–L203`, 7 linhas, CC=4)
- **Assinatura:** `def _lower_i(m: re.Match) -> str`
- **Chamadas principais:** `m.group`, `_zipf`, `w.lower`, `z`

##### `_zipf` (`L209–L219`, 11 linhas, CC=3)
- **Assinatura:** `def _zipf()`
- **Docstring:** Frequência das palavras em português (pacote opcional wordfreq).
- **Chamadas principais:** `zipf_frequency`
- **Blocos try/except neste escopo:** L217 (`Exception`)

##### `_split_glued` (`L225–L251`, 27 linhas, CC=16) — **Alertas:** ALTA_COMPLEXIDADE(CC=16)
- **Assinatura:** `def _split_glued(m: re.Match) -> str`
- **Docstring:** Separa palavras que o OCR grudou ("seeucurtir" -> "se eu curtir").
- **Chamadas principais:** `m.group`, `_zipf`, `w.lower`, `len`, `range`, `' '.join`, `z`, `max`
- **Desvios condicionais:** `L229: if not z or z(w.lower()) > 0`, `L249: if best[n] is None or len(best[n][1]) > 4 or best[n][0] <=`, `L237: if best[j] is None`, `L241: if len(piece) == 1 and piece not in _SHORT_OK`, `L243: if f < (3.0 if len(piece) >= 3 else 4.5)`, `L247: if best[i] is None or cand[0] > best[i][0]`

### 5.16. `photo_editor.py` (80 linhas | 2,914 bytes)

- **Propósito do módulo:** Editor de foto: Transformação Livre (escala, rotação, posição, espelhar) + Coloração (HSL, brilho, contraste).
- **Importa módulos internos (1):** `core`
- **Importa externos/stdlib (4):** `__future__ (annotations)`, `cv2`, `dataclasses (dataclass)`, `numpy`
- **Importado por (3):** `batch_create.py`, `batch_ui.py`, `tests/test_v2.py`
- **Resumo de estrutura:** 1 classe(s), 1 função(ões) de topo, 0 bloco(s) `except` (0 genéricos, 0 silenciosos).

#### Classe `PhotoAdjustments` (`L13–L24`, 12 linhas, 0 métodos)

#### Funções de Topo do Módulo

##### `apply_photo_adjustments` (`L27–L80`, 54 linhas, CC=17) — **Alertas:** ALTA_COMPLEXIDADE(CC=17)
- **Assinatura:** `def apply_photo_adjustments(bgr: np.ndarray, adj: PhotoAdjustments, out_w: int = 1080, out_h: int = 1920, fit_mode: str = 'cover') -> np.ndarray`
- **Docstring:** Aplica enquadramento base + transformação livre + ajustes de cor HSL/brilho/contraste.
- **Chamadas principais:** `core.fit_photo`, `np.zeros`, `cv2.flip`, `cv2.getRotationMatrix2D`, `cv2.warpAffine`, `cv2.cvtColor(base, cv2.COLOR_BGR2HLS).astype`, `cv2.cvtColor`, `base.astype`, `np.clip(f, 0, 255).astype`, `abs`, `max`, `np.clip`, `hls.astype`
- **Desvios condicionais:** `L35: if bgr is None or bgr.size == 0`, `L40: if adj.flip_h`, `L42: if adj.flip_v`, `L46: if abs(adj.scale - 1.0) > 0.001 or abs(adj.rotation) > 0.0`, `L64: if abs(adj.hue) > 0.5 or abs(adj.saturation - 1.0) > 0.001`, `L75: if abs(adj.contrast - 1.0) > 0.001 or abs(adj.brightness) `, `L66: if abs(adj.hue) > 0.5`, `L68: if abs(adj.lightness) > 0.5`, `L70: if abs(adj.saturation - 1.0) > 0.001`

### 5.17. `poster_queue.py` (527 linhas | 21,182 bytes)

- **Propósito do módulo:** Fila de postagem em massa e motor de agendamento espaçado (Scheduler + Jitter).
- **Importa módulos internos (0):** Nenhum
- **Importa externos/stdlib (10):** `__future__ (annotations)`, `dataclasses (asdict, dataclass, field)`, `datetime (datetime, timedelta)`, `json`, `os`, `pathlib (Path)`, `random`, `re`, `threading`, `uuid`
- **Importado por (3):** `ig_poster_browser.py`, `poster_ui.py`, `tests/test_poster.py`
- **Constantes de módulo:** `VALID_STATUSES` (L14), `VALID_ACCOUNT_STATUSES` (L15)
- **Resumo de estrutura:** 4 classe(s), 1 função(ões) de topo, 5 bloco(s) `except` (0 genéricos, 5 silenciosos).
- **Diagnóstico do arquivo:** 5 `except` silencioso(s) (L379, L385, L392, L398, L404): adicionar logging estruturado ou tratamento específico.

#### Mapa de Tratamento de Exceções (`try/except`)
- `L379–L380`: `ValueError` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `candidates.append(datetime.fromisoformat(acc.last_posted_at))`
- `L385–L386`: `ValueError` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `candidates.append(datetime.fromisoformat(it.posted_at))`
- `L392–L393`: `ValueError` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `candidates.append(datetime.fromisoformat(self.last_posted_at))`
- `L398–L399`: `ValueError` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `candidates.append(datetime.fromisoformat(acc.last_posted_at))`
- `L404–L405`: `ValueError` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `candidates.append(datetime.fromisoformat(it.posted_at))`

#### Classe `AccountConfig` (`L24–L32`, 9 linhas, 0 métodos)

#### Classe `QueueItem` (`L36–L48`, 13 linhas, 0 métodos)

#### Classe `SchedulerConfig` (`L52–L60`, 9 linhas, 0 métodos)

#### Classe `PostQueue` (`L63–L527`, 465 linhas, 27 métodos)
- **Descrição:** Gerencia a lista de vídeos para postagem, contas, distribuição e persistência JSON atômica.

##### `PostQueue.__init__` (`L66–L77`, 12 linhas, CC=4)
- **Assinatura:** `def __init__(self, items: list[QueueItem] | None = None, config: SchedulerConfig | None = None, last_posted_at: str = '', accounts: list[AccountConfig] | None = None) -> None`
- **Mutações de estado (`self.*`):** `self._lock` (L73)
- **Chamadas principais:** `threading.RLock`, `list`, `SchedulerConfig`
- **Concorrência / Timers:** `threading.RLock` (L73)

##### `PostQueue.add_videos` (`L79–L88`, 10 linhas, CC=4)
- **Assinatura:** `def add_videos(self, paths: list[str], default_caption: str = '') -> list[QueueItem]`
- **Chamadas principais:** `QueueItem`, `self.items.append`, `added.append`, `str`
- **Concorrência / Timers:** `QueueItem` (L85)

##### `PostQueue.import_from_reelsproj` (`L90–L128`, 39 linhas, CC=19) — **Alertas:** ALTA_COMPLEXIDADE(CC=19)
- **Assinatura:** `def import_from_reelsproj(self, proj_path: str | Path, videos_dir: str | Path | None = None) -> list[QueueItem]`
- **Docstring:** Importa itens de um .reelsproj, associando vídeos renderizados quando encontrados.
- **Chamadas principais:** `Path`, `json.loads`, `enumerate`, `data.get`, `p.read_text`, `((data.get('info') or {}).get('batch') or {}).get`, `'\n'.join`, `str`, `str((raw.get('text') or {}).get('phrase', '')).strip`, `QueueItem`, `self.items.append`, `added.append`, `isinstance`, `raw.get`, `str(raw.get('caption', '')).strip`, `cand.exists`, `Path(reel_rel).is_absolute`, `(base / reel_rel).resolve`, `search_dir.exists`, `list`, `str(b.get('text', '')).strip`, `search_dir.glob`
- **Desvios condicionais:** `L101: if not isinstance(raw, dict)`, `L105: if not cap`, `L109: if vpath`, `L116: if not isinstance(raw, dict)`
- **Operações de I/O / Subprocesso:** `p.read_text` (L93)
- **Concorrência / Timers:** `QueueItem` (L124), `QueueItem` (L110)

##### `PostQueue.move_up` (`L130–L134`, 5 linhas, CC=2)
- **Assinatura:** `def move_up(self, idx: int) -> int`
- **Chamadas principais:** `len`

##### `PostQueue.move_down` (`L136–L140`, 5 linhas, CC=2)
- **Assinatura:** `def move_down(self, idx: int) -> int`
- **Chamadas principais:** `len`

##### `PostQueue.remove` (`L142–L144`, 3 linhas, CC=2)
- **Assinatura:** `def remove(self, idx: int) -> None`
- **Chamadas principais:** `len`, `self.items.pop`

##### `PostQueue.duplicate` (`L146–L157`, 12 linhas, CC=2)
- **Assinatura:** `def duplicate(self, idx: int) -> QueueItem | None`
- **Chamadas principais:** `QueueItem`, `self.items.insert`, `len`
- **Concorrência / Timers:** `QueueItem` (L150)

##### `PostQueue.next_pending` (`L159–L166`, 8 linhas, CC=7)
- **Assinatura:** `def next_pending(self, account_id: str = '') -> QueueItem | None`
- **Desvios condicionais:** `L162: if it.status in ('queued', 'paused')`, `L163: if account_id and it.assigned_account_id and (it.assigned_`

##### `PostQueue.active_accounts` (`L170–L172`, 3 linhas, CC=4)
- **Assinatura:** `def active_accounts(self) -> list[AccountConfig]`

##### `PostQueue.get_account` (`L174–L179`, 6 linhas, CC=4)
- **Assinatura:** `def get_account(self, account_id: str) -> AccountConfig | None`

##### `PostQueue.add_account` (`L181–L206`, 26 linhas, CC=8) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def add_account(self, handle: str, label: str = '', proxy_server: str = '', block_heavy_media: bool = True, account_id: str = '') -> AccountConfig`
- **Chamadas principais:** `_norm_account_id`, `AccountConfig`, `self.accounts.append`, `handle.strip`, `(label or handle or aid).strip`, `proxy_server.strip`, `bool`

##### `PostQueue.remove_account` (`L208–L219`, 12 linhas, CC=9)
- **Assinatura:** `def remove_account(self, account_id: str, redistribute: bool = True) -> bool`
- **Chamadas principais:** `next`, `self.accounts.pop`, `self.distribute_pending`, `enumerate`
- **Desvios condicionais:** `L211: if idx < 0`, `L217: if redistribute`, `L215: if it.assigned_account_id == account_id and it.status not `

##### `PostQueue.set_account_status` (`L221–L231`, 11 linhas, CC=6)
- **Assinatura:** `def set_account_status(self, account_id: str, status: str, redistribute: bool = True) -> bool`
- **Chamadas principais:** `self.get_account`, `self.redistribute_from_account`
- **Desvios condicionais:** `L222: if status not in VALID_ACCOUNT_STATUSES`, `L226: if acc is None`, `L229: if status in ('paused', 'checkpoint') and redistribute`

##### `PostQueue._is_video_busy_elsewhere` (`L233–L241`, 9 linhas, CC=6)
- **Assinatura:** `def _is_video_busy_elsewhere(self, video_path: str, exclude_item_id: str = '') -> bool`
- **Desvios condicionais:** `L234: if not video_path`, `L237: if it.id == exclude_item_id`, `L239: if it.video_path == video_path and it.status == 'running'`

##### `PostQueue.distribute_pending` (`L243–L289`, 47 linhas, CC=33) — **Alertas:** ALTA_COMPLEXIDADE(CC=33)
- **Assinatura:** `def distribute_pending(self, only_unassigned: bool = False) -> int`
- **Docstring:** Distribui itens pendentes (queued/paused) por menor carga entre contas active.
- **Chamadas principais:** `min`, `seen_videos_active.add`
- **Desvios condicionais:** `L247: if not actives`, `L258: if not only_unassigned`, `L253: if it.status in ('queued', 'paused', 'running') and it.ass`, `L274: if it.status not in ('queued', 'paused')`, `L276: if only_unassigned and it.assigned_account_id in active_id`, `L278: if not only_unassigned and it.video_path and (it.video_pat`, `L283: if it.assigned_account_id != target_id`, `L287: if it.video_path`, `L254: if not only_unassigned or it.status == 'running'`, `L262: if it.status == 'running' and it.assigned_account_id in ac`

##### `PostQueue.redistribute_from_account` (`L291–L297`, 7 linhas, CC=5)
- **Assinatura:** `def redistribute_from_account(self, account_id: str) -> int`
- **Docstring:** Libera itens queued/paused da conta afetada e redistribui entre contas active.
- **Chamadas principais:** `self.distribute_pending`

##### `PostQueue.claim_next_for_account` (`L299–L318`, 20 linhas, CC=9)
- **Assinatura:** `def claim_next_for_account(self, account_id: str) -> QueueItem | None`
- **Docstring:** Reserva atomicamente o próximo item da conta para execução sem duplicidade.
- **Chamadas principais:** `self.get_account`, `self._is_video_busy_elsewhere`, `max`, `uuid.uuid4`
- **Desvios condicionais:** `L303: if acc is not None and acc.status != 'active'`, `L306: if it.status not in ('queued', 'paused')`, `L308: if it.assigned_account_id and it.assigned_account_id != ac`, `L310: if self._is_video_busy_elsewhere(it.video_path, exclude_it`

##### `PostQueue.release_claim` (`L320–L348`, 29 linhas, CC=12) — **Alertas:** ALTA_COMPLEXIDADE(CC=12), SEM_DOCSTRING
- **Assinatura:** `def release_claim(self, item_id: str, claim_token: str, new_status: str, error_log: str = '', posted_at: str = '') -> bool`
- **Mutações de estado (`self.*`):** `self.last_posted_at` (L343)
- **Chamadas principais:** `self.get_account`, `datetime.now().isoformat`, `datetime.now`
- **Desvios condicionais:** `L328: if new_status not in VALID_STATUSES`, `L332: if it.id != item_id`, `L334: if it.claim_token and claim_token and (it.claim_token != c`, `L338: if error_log`, `L340: if new_status == 'posted'`, `L345: if acc is not None`

##### `PostQueue.compute_next_delay_seconds` (`L352–L359`, 8 linhas, CC=3)
- **Assinatura:** `def compute_next_delay_seconds(self, rng: random.Random | None = None) -> int`
- **Chamadas principais:** `max`, `r.randint`, `int`

##### `PostQueue.apply_comment_to_all` (`L361–L369`, 9 linhas, CC=5)
- **Assinatura:** `def apply_comment_to_all(self, comment: str, only_pending: bool = False) -> int`

##### `PostQueue.get_last_posted_at` (`L371–L406`, 36 linhas, CC=20) — **Alertas:** ALTA_COMPLEXIDADE(CC=20), EXCEPT_SILENCIOSO(5), SEM_DOCSTRING
- **Assinatura:** `def get_last_posted_at(self, account_id: str = '') -> datetime | None`
- **Chamadas principais:** `self.get_account`, `max`, `candidates.append`, `datetime.fromisoformat`
- **Desvios condicionais:** `L374: if account_id`, `L389: if self.last_posted_at`, `L376: if acc is not None and acc.last_posted_at`, `L395: if acc.last_posted_at`, `L401: if it.posted_at`, `L382: if it.assigned_account_id == account_id and it.posted_at`
- **Blocos try/except neste escopo:** L379 (`ValueError` [SILENCIOSO]), L385 (`ValueError` [SILENCIOSO]), L392 (`ValueError` [SILENCIOSO]), L398 (`ValueError` [SILENCIOSO]), L404 (`ValueError` [SILENCIOSO])

##### `PostQueue.is_overdue_for_post` (`L408–L416`, 9 linhas, CC=3)
- **Assinatura:** `def is_overdue_for_post(self, now: datetime | None = None, account_id: str = '') -> tuple[bool, int]`
- **Docstring:** Retorna (True, minutos_passados) se o tempo desde o último post for >= max_interval_minutes.
- **Chamadas principais:** `self.get_last_posted_at`, `(ref - last_dt).total_seconds`, `datetime.now`, `max`, `int`

##### `PostQueue.schedule_next_item` (`L418–L440`, 23 linhas, CC=7)
- **Assinatura:** `def schedule_next_item(self, now: datetime | None = None, rng: random.Random | None = None, account_id: str = '') -> tuple[QueueItem | None, int]`
- **Chamadas principais:** `self.next_pending`, `self.compute_next_delay_seconds`, `self.get_last_posted_at`, `(ref + timedelta(seconds=delay)).isoformat`, `datetime.now`, `max`, `self.get_account`, `(ref - last_dt).total_seconds`, `int`, `timedelta`
- **Desvios condicionais:** `L426: if nxt is None`, `L431: if last_dt is not None`, `L436: if account_id`, `L438: if acc is not None`

##### `PostQueue.save_accounts` (`L444–L454`, 11 linhas, CC=3)
- **Assinatura:** `def save_accounts(self, path: str | Path) -> None`
- **Chamadas principais:** `Path`, `p.parent.mkdir`, `p.with_suffix`, `tmp.write_text`, `os.replace`, `json.dumps`, `asdict`
- **Operações de I/O / Subprocesso:** `p.parent.mkdir` (L447), `tmp.write_text` (L453), `os.replace` (L454)

##### `PostQueue.load_accounts` (`L457–L471`, 15 linhas, CC=7)
- **Assinatura:** `def load_accounts(cls, path: str | Path) -> list[AccountConfig]`
- **Chamadas principais:** `Path`, `json.loads`, `set`, `data.get`, `p.exists`, `p.read_text`, `AccountConfig.__dataclass_fields__.keys`, `clean.get`, `out.append`, `isinstance`, `AccountConfig`, `raw.items`
- **Desvios condicionais:** `L459: if not p.exists()`, `L465: if not isinstance(raw, dict)`
- **Operações de I/O / Subprocesso:** `p.read_text` (L461)

##### `PostQueue.save` (`L473–L487`, 15 linhas, CC=5)
- **Assinatura:** `def save(self, path: str | Path) -> None`
- **Chamadas principais:** `Path`, `p.parent.mkdir`, `self.get_last_posted_at`, `p.with_suffix`, `tmp.write_text`, `os.replace`, `asdict`, `json.dumps`, `last_dt.isoformat`
- **Operações de I/O / Subprocesso:** `p.parent.mkdir` (L476), `tmp.write_text` (L486), `os.replace` (L487)

##### `PostQueue.load` (`L490–L527`, 38 linhas, CC=16) — **Alertas:** ALTA_COMPLEXIDADE(CC=16), SEM_DOCSTRING
- **Assinatura:** `def load(cls, path: str | Path) -> 'PostQueue'`
- **Chamadas principais:** `Path`, `json.loads`, `set`, `SchedulerConfig`, `data.get`, `cls`, `p.exists`, `p.read_text`, `SchedulerConfig.__dataclass_fields__.keys`, `AccountConfig.__dataclass_fields__.keys`, `clean_a.get`, `accounts.append`, `QueueItem.__dataclass_fields__.keys`, `raw.get`, `items.append`, `isinstance`, `AccountConfig`, `QueueItem`, `str`, `raw.items`, `cfg_raw.items`
- **Desvios condicionais:** `L492: if not p.exists()`, `L502: if not isinstance(raw, dict)`, `L512: if not isinstance(raw, dict)`, `L516: if st == 'running'`
- **Operações de I/O / Subprocesso:** `p.read_text` (L494)
- **Concorrência / Timers:** `QueueItem.__dataclass_fields__.keys` (L509), `QueueItem` (L521)

#### Funções de Topo do Módulo

##### `_norm_account_id` (`L18–L20`, 3 linhas, CC=3)
- **Assinatura:** `def _norm_account_id(raw: str) -> str`
- **Chamadas principais:** `re.sub('[^a-zA-Z0-9_-]+', '-', (raw or '').strip().lstrip('@').lo`, `re.sub`, `(raw or '').strip().lstrip('@').lower`, `uuid.uuid4`, `(raw or '').strip().lstrip`, `(raw or '').strip`

### 5.18. `poster_ui.py` (1525 linhas | 68,069 bytes)

- **Propósito do módulo:** Aba 📤 Postador em Massa: fila persistente, navegador embutido/persistente e scheduler com jitter.
- **Importa módulos internos (5):** `gemini_helper`, `ig_poster_browser`, `poster_queue`, `profiles`, `ui_common`
- **Importa externos/stdlib (5):** `PySide6.QtCore (Qt, QThreadPool, QTimer, QUrl)`, `PySide6.QtWidgets (QCheckBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem)`, `__future__ (annotations)`, `datetime (datetime)`, `pathlib (Path)`
- **Importado por (1):** `app.py`
- **Constantes de módulo:** `RAIZ` (L34), `DEFAULT_SESSIONS_DIR` (L35)
- **Resumo de estrutura:** 1 classe(s), 0 função(ões) de topo, 16 bloco(s) `except` (15 genéricos, 3 silenciosos).
- **Diagnóstico do arquivo:** Arquivo monolítico (1525 linhas): recomenda-se fatiar em submódulos por responsabilidade. | 3 `except` silencioso(s) (L520, L784, L1303): adicionar logging estruturado ou tratamento específico.

#### Mapa de Tratamento de Exceções (`try/except`)
- `L338–L339`: `Exception` *(genérico)* — contexto: `return`
- `L378–L379`: `Exception` *(genérico)* — contexto: `self._log(f"Navegador aberto com perfil persistente em {self._session_dir()}")`
- `L402–L403`: `Exception` *(genérico)* — contexto: `res = _json.loads(raw) if isinstance(raw, str) else (raw if isinstance(raw, dict) else {})`
- `L443–L445`: `Exception` *(genérico)* — contexto: `self._log(msg)`
- `L494–L495`: `Exception` *(genérico)* — contexto: `self._log(f"{len(added)} vídeos importados de {Path(path).name}.")`
- `L514–L515`: `Exception` *(genérico)* — contexto: `self._log(f"Fila carregada ({len(self.queue.items)} itens).")`
- `L520–L521`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `self.queue.save(self.queue_file)`
- `L732–L733`: `Exception` *(genérico)* — contexto: `)`
- `L784–L785`: `(TypeError, ValueError)` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `idx = int(entry.get("idx"))`
- `L1106–L1107`: `Exception` *(genérico)* — contexto: `res = _json.loads(raw) if isinstance(raw, str) else (raw if isinstance(raw, dict) else {})`
- `L1242–L1243`: `Exception` *(genérico)* — contexto: `info = _json.loads(raw) if isinstance(raw, str) else {}`
- `L1285–L1286`: `Exception` *(genérico)* — contexto: `res = _json.loads(res_raw) if isinstance(res_raw, str) else {}`
- `L1303–L1304`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `QApplication.postEvent(target, ev_r)`
- `L1336–L1337`: `Exception` *(genérico)* — contexto: `info = _json.loads(raw) if isinstance(raw, str) else {}`
- `L1465–L1466`: `Exception` *(genérico)* — contexto: `info = _json.loads(raw) if isinstance(raw, str) else {}`
- `L1480–L1481`: `Exception` *(genérico)* — contexto: `self._log("✓ Primeiro comentário enviado (Enter).")`

#### Classe `PosterPage(QWidget)` (`L38–L1525`, 1488 linhas, 37 métodos)
- **Descrição:** Aba Postador em Massa com navegador embutido/persistente e publicação espaçada.

##### `PosterPage.__init__` (`L41–L297`, 257 linhas, CC=3) — **Alertas:** METODO_LONGO(257L)
- **Assinatura:** `def __init__(self, parent: QWidget | None = None) -> None`
- **Mutações de estado (`self.*`):** `self.queue` (L44), `self.pool` (L46), `self._web_view` (L50), `self._web_profile` (L51), `self._tick_timer` (L60), `self.queue_list` (L95), `self.cap_edit` (L130), `self.comment_edit` (L136), `self.item_err_lbl` (L151), `self.session_lbl` (L169), `self.btn_open_ig` (L171), `self.btn_check_ig` (L174), `self.session_status_lbl` (L176), `self.log_view` (L183), `self.browser_box` (L189), `self.worker_badge` (L218), `self.countdown_lbl` (L219), `self.spin_min` (L226), `self.spin_max` (L230), `self.spin_jit` (L234)
- **Chamadas principais:** `super().__init__`, `poster_queue.PostQueue`, `QThreadPool.globalInstance`, `QTimer`, `self._tick_timer.setInterval`, `self._tick_timer.timeout.connect`, `QHBoxLayout`, `root.setContentsMargins`, `root.setSpacing`, `QSplitter`, `split.setHandleWidth`, `split.setChildrenCollapsible`, `QFrame`, `left.setMinimumWidth`, `left.setStyleSheet`, `QVBoxLayout`, `ll.setContentsMargins`, `ll.setSpacing`, `QLabel`, `lbl_q.setObjectName`, `ll.addWidget`, `QPushButton`
- **Desvios condicionais:** `L296: if self.queue_file.exists()`
- **Sinais Qt conectados:** `self._tick_timer.timeout.connect(self._on_tick)` (L62), `b_add_v.clicked.connect(self._add_videos)` (L88), `b_imp_p.clicked.connect(self._import_reelsproj)` (L90), `self.queue_list.currentRowChanged.connect(self._on_select_item)` (L98), `b_up.clicked.connect(self._move_up)` (L104), `b_dn.clicked.connect(self._move_down)` (L107), `b_dup.clicked.connect(self._duplicate_item)` (L109), `b_rem.clicked.connect(self._remove_item)` (L111), `b_save_q.clicked.connect(self._save_queue_dialog)` (L120), `b_load_q.clicked.connect(self._load_queue_dialog)` (L122), `self.cap_edit.textChanged.connect(self._on_item_text_edited)` (L132), `self.comment_edit.textChanged.connect(self._on_item_text_edited)` (L138), `b_com_all.clicked.connect(self._apply_comment_to_all)` (L141), `b_opt_gem.clicked.connect(self._optimize_with_gemini)` (L148), `self.btn_open_ig.clicked.connect(self._open_instagram)` (L173)
- **Concorrência / Timers:** `poster_queue.PostQueue` (L44), `QThreadPool.globalInstance` (L46), `QTimer` (L60)

##### `PosterPage._session_dir` (`L301–L304`, 4 linhas, CC=2)
- **Assinatura:** `def _session_dir(self) -> Path`

##### `PosterPage._init_browser_widget` (`L306–L349`, 44 linhas, CC=4)
- **Assinatura:** `def _init_browser_widget(self, layout: QVBoxLayout) -> None`
- **Mutações de estado (`self.*`):** `self._web_profile` (L324), `self._web_view` (L330), `self.next_file` (L320)
- **Chamadas principais:** `ig_poster_browser.has_qt_webengine`, `QLabel`, `info.setAlignment`, `info.setWordWrap`, `info.setStyleSheet`, `layout.addWidget`, `QWebEngineProfile`, `self._web_profile.setPersistentStoragePath`, `self._web_profile.setCachePath`, `self._web_profile.setPersistentCookiesPolicy`, `QWebEngineView`, `_PosterWebPage`, `self._web_view.setPage`, `self._web_view.loadFinished.connect`, `self._web_view.setUrl`, `self._log`, `str`, `QUrl`, `super().__init__`, `super().chooseFiles`, `self._session_dir`, `super`
- **Desvios condicionais:** `L307: if ig_poster_browser.has_qt_webengine()`, `L318: if self.next_file`
- **Sinais Qt conectados:** `self._web_view.loadFinished.connect(self._on_web_load_finished)` (L333)
- **Blocos try/except neste escopo:** L338 (`Exception`)

##### `PosterPage._get_driver` (`L351–L359`, 9 linhas, CC=2)
- **Assinatura:** `def _get_driver(self) -> ig_poster_browser.PlaywrightInstagramDriver`
- **Mutações de estado (`self.*`):** `self._driver` (L353)
- **Chamadas principais:** `ig_poster_browser.PlaywrightInstagramDriver`, `self._session_dir`

##### `PosterPage._open_instagram` (`L361–L379`, 19 linhas, CC=4)
- **Assinatura:** `def _open_instagram(self) -> None`
- **Chamadas principais:** `self._web_view.setUrl`, `self._web_view.setFocus`, `self._log`, `ig_poster_browser.has_playwright`, `QMessageBox.information`, `self._get_driver().open_login`, `QUrl`, `QMessageBox.warning`, `self._get_driver`, `str`, `self._session_dir`
- **Blocos try/except neste escopo:** L378 (`Exception`)

##### `PosterPage._check_session` (`L381–L445`, 65 linhas, CC=21) — **Alertas:** ALTA_COMPLEXIDADE(CC=21)
- **Assinatura:** `def _check_session(self) -> None`
- **Mutações de estado (`self.*`):** `self._auto_started` (L426)
- **Chamadas principais:** `self._web_view.page().runJavaScript`, `ig_poster_browser.has_playwright`, `self._set_session_badge`, `self._get_driver().check_session`, `self._log`, `str`, `ig_poster_browser.detect_challenge`, `res.get`, `self._web_view.page`, `self._get_driver`, `isinstance`, `_json.loads`, `self.btn_start.isEnabled`, `self._start_queue`, `self.queue.next_pending`
- **Desvios condicionais:** `L382: if self._web_view is not None`, `L436: if not ig_poster_browser.has_playwright()`, `L404: if not res or res.get('error')`, `L411: if res.get('hasLoginForm')`, `L414: if ch and (not res.get('hasNav'))`, `L417: if res.get('hasNav') or ('instagram.com' in url and '/acco`, `L420: if not self._auto_started and self.btn_start.isEnabled() a`
- **Blocos try/except neste escopo:** L402 (`Exception`), L443 (`Exception`)

##### `PosterPage._set_session_badge` (`L447–L451`, 5 linhas, CC=1)
- **Assinatura:** `def _set_session_badge(self, text: str, kind: str) -> None`
- **Chamadas principais:** `self.session_status_lbl.setText`, `self.session_status_lbl.setObjectName`, `self.session_status_lbl.style().unpolish`, `self.session_status_lbl.style().polish`, `self.session_status_lbl.style`

##### `PosterPage._on_web_load_finished` (`L455–L457`, 3 linhas, CC=3)
- **Assinatura:** `def _on_web_load_finished(self, ok: bool) -> None`
- **Chamadas principais:** `QTimer.singleShot`
- **Concorrência / Timers:** `QTimer.singleShot` (L457)

##### `PosterPage.set_profile` (`L459–L472`, 14 linhas, CC=4)
- **Assinatura:** `def set_profile(self, prof: profiles.ModelProfile | None) -> None`
- **Mutações de estado (`self.*`):** `self.profile` (L460), `self._auto_started` (L461), `self.queue_file` (L464), `self._driver` (L470)
- **Chamadas principais:** `self.queue_file.exists`, `self.session_lbl.setText`, `self._driver.close`, `self._load_queue_path`

##### `PosterPage._add_videos` (`L474–L481`, 8 linhas, CC=2)
- **Assinatura:** `def _add_videos(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileNames`, `self.queue.add_videos`, `self._refresh_queue_list`, `self._autosave`

##### `PosterPage._import_reelsproj` (`L483–L495`, 13 linhas, CC=3)
- **Assinatura:** `def _import_reelsproj(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileName`, `self.queue.import_from_reelsproj`, `self._refresh_queue_list`, `self._autosave`, `self._log`, `QMessageBox.warning`, `str`, `len`, `Path`
- **Blocos try/except neste escopo:** L494 (`Exception`)

##### `PosterPage._save_queue_dialog` (`L497–L501`, 5 linhas, CC=2)
- **Assinatura:** `def _save_queue_dialog(self) -> None`
- **Chamadas principais:** `QFileDialog.getSaveFileName`, `str`, `self.queue.save`, `self._log`

##### `PosterPage._load_queue_dialog` (`L503–L506`, 4 linhas, CC=2)
- **Assinatura:** `def _load_queue_dialog(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileName`, `str`, `self._load_queue_path`, `Path`

##### `PosterPage._load_queue_path` (`L508–L515`, 8 linhas, CC=2)
- **Assinatura:** `def _load_queue_path(self, path: Path) -> None`
- **Mutações de estado (`self.*`):** `self.queue` (L510)
- **Chamadas principais:** `poster_queue.PostQueue.load`, `self._sync_ui_from_config`, `self._refresh_queue_list`, `self._log`, `len`
- **Concorrência / Timers:** `poster_queue.PostQueue.load` (L510)
- **Blocos try/except neste escopo:** L514 (`Exception`)

##### `PosterPage._autosave` (`L517–L521`, 5 linhas, CC=2) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _autosave(self) -> None`
- **Chamadas principais:** `self.queue.save`
- **Blocos try/except neste escopo:** L520 (`Exception` [SILENCIOSO])

##### `PosterPage._refresh_queue_list` (`L523–L535`, 13 linhas, CC=7)
- **Assinatura:** `def _refresh_queue_list(self) -> None`
- **Chamadas principais:** `self.queue_list.currentRow`, `self.queue_list.clear`, `enumerate`, `icons.get`, `self.queue_list.addItem`, `len`, `self.queue_list.setCurrentRow`, `QListWidgetItem`, `Path`
- **Desvios condicionais:** `L532: if 0 <= cur < len(self.queue.items)`, `L534: if self.queue.items`

##### `PosterPage._on_select_item` (`L537–L551`, 15 linhas, CC=2)
- **Assinatura:** `def _on_select_item(self, row: int) -> None`
- **Mutações de estado (`self.*`):** `self._current_item_idx` (L538)
- **Chamadas principais:** `self.cap_edit.blockSignals`, `self.comment_edit.blockSignals`, `self.cap_edit.setPlainText`, `self.comment_edit.setText`, `self.item_err_lbl.setText`, `self.cap_edit.clear`, `self.comment_edit.clear`, `self.item_err_lbl.clear`, `len`

##### `PosterPage._on_item_text_edited` (`L553–L559`, 7 linhas, CC=2)
- **Assinatura:** `def _on_item_text_edited(self) -> None`
- **Chamadas principais:** `self.cap_edit.toPlainText`, `self.comment_edit.text`, `self._autosave`, `len`

##### `PosterPage._move_up` (`L561–L566`, 6 linhas, CC=1)
- **Assinatura:** `def _move_up(self) -> None`
- **Chamadas principais:** `self.queue_list.currentRow`, `self.queue.move_up`, `self._refresh_queue_list`, `self.queue_list.setCurrentRow`, `self._autosave`

##### `PosterPage._move_down` (`L568–L573`, 6 linhas, CC=1)
- **Assinatura:** `def _move_down(self) -> None`
- **Chamadas principais:** `self.queue_list.currentRow`, `self.queue.move_down`, `self._refresh_queue_list`, `self.queue_list.setCurrentRow`, `self._autosave`

##### `PosterPage._duplicate_item` (`L575–L580`, 6 linhas, CC=2)
- **Assinatura:** `def _duplicate_item(self) -> None`
- **Chamadas principais:** `self.queue_list.currentRow`, `self.queue.duplicate`, `self._refresh_queue_list`, `self.queue_list.setCurrentRow`, `self._autosave`

##### `PosterPage._remove_item` (`L582–L587`, 6 linhas, CC=2)
- **Assinatura:** `def _remove_item(self) -> None`
- **Chamadas principais:** `self.queue_list.currentRow`, `len`, `self.queue.remove`, `self._refresh_queue_list`, `self._autosave`

##### `PosterPage._sync_config_from_ui` (`L591–L600`, 10 linhas, CC=1)
- **Assinatura:** `def _sync_config_from_ui(self) -> None`
- **Chamadas principais:** `self.spin_min.value`, `max`, `self.spin_jit.value`, `self.spin_retries.value`, `self.cb_pause_chal.isChecked`, `self.cb_block_media.isChecked`, `self.proxy_edit.text().strip`, `self._autosave`, `self.spin_max.value`, `self.proxy_edit.text`

##### `PosterPage._sync_ui_from_config` (`L602–L616`, 15 linhas, CC=3)
- **Assinatura:** `def _sync_ui_from_config(self) -> None`
- **Chamadas principais:** `self.spin_min.setValue`, `self.spin_max.setValue`, `self.spin_jit.setValue`, `self.spin_retries.setValue`, `self.cb_pause_chal.setChecked`, `self.cb_block_media.setChecked`, `self.proxy_edit.setText`, `w.blockSignals`

##### `PosterPage._set_worker_state` (`L618–L623`, 6 linhas, CC=1)
- **Assinatura:** `def _set_worker_state(self, state: str, kind: str = 'neutral') -> None`
- **Mutações de estado (`self.*`):** `self._state` (L619)
- **Chamadas principais:** `self.worker_badge.setText`, `self.worker_badge.setObjectName`, `self.worker_badge.style().unpolish`, `self.worker_badge.style().polish`, `self.worker_badge.style`

##### `PosterPage._log` (`L625–L627`, 3 linhas, CC=1)
- **Assinatura:** `def _log(self, msg: str) -> None`
- **Chamadas principais:** `datetime.now().strftime`, `self.log_view.appendPlainText`, `datetime.now`

##### `PosterPage._start_queue` (`L629–L642`, 14 linhas, CC=3)
- **Assinatura:** `def _start_queue(self) -> None`
- **Mutações de estado (`self.*`):** `self._cancelled` (L633), `self._paused` (L634)
- **Chamadas principais:** `self.btn_start.setEnabled`, `self.btn_pause.setEnabled`, `self.btn_pause.setText`, `self.btn_cancel.setEnabled`, `self.queue.next_pending`, `QMessageBox.information`, `getattr`, `self._check_ig_last_post_then_schedule`, `self._schedule_or_finish`

##### `PosterPage._check_ig_last_post_then_schedule` (`L644–L746`, 103 linhas, CC=12) — **Alertas:** METODO_LONGO(103L), ALTA_COMPLEXIDADE(CC=12)
- **Assinatura:** `def _check_ig_last_post_then_schedule(self) -> None`
- **Chamadas principais:** `self._web_view.page`, `self._set_worker_state`, `self._log`, `page.runJavaScript`, `QTimer.singleShot`, `self._finish_queue`, `self._schedule_or_finish`, `isinstance`, `iso_str.strip`, `datetime.fromisoformat`, `dt_utc.astimezone().replace`, `self.queue.get_last_posted_at`, `max`, `iso_str.strip().replace`, `dt_local.isoformat`, `self._autosave`, `int`, `dt_utc.astimezone`, `(datetime.now() - dt_local).total_seconds`, `dt_local.strftime`, `datetime.now`
- **Desvios condicionais:** `L670: if self._cancelled`, `L673: if not ok`, `L679: if self._cancelled`, `L691: if self._cancelled`, `L694: if not found_post`, `L700: if self._cancelled`, `L720: if isinstance(iso_str, str) and iso_str.strip()`, `L725: if cur_local is None or dt_local > cur_local`
- **Concorrência / Timers:** `QTimer.singleShot` (L744), `QTimer.singleShot` (L740), `QTimer.singleShot` (L736)
- **Blocos try/except neste escopo:** L732 (`Exception`)

##### `PosterPage._apply_comment_to_all` (`L748–L755`, 8 linhas, CC=2)
- **Assinatura:** `def _apply_comment_to_all(self) -> None`
- **Chamadas principais:** `self.comment_edit.text`, `self.queue.apply_comment_to_all`, `self._refresh_queue_list`, `self._autosave`, `self._log`

##### `PosterPage._optimize_with_gemini` (`L757–L807`, 51 linhas, CC=12) — **Alertas:** ALTA_COMPLEXIDADE(CC=12), EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _optimize_with_gemini(self) -> None`
- **Chamadas principais:** `self._log`, `ui_common.Worker`, `self._active_workers.append`, `w.signals.done.connect`, `w.signals.failed.connect`, `self.pool.start`, `QMessageBox.information`, `gemini_helper.optimize_poster_queue`, `_cleanup`, `self._on_select_item`, `self._refresh_queue_list`, `self._autosave`, `'\n• '.join`, `QMessageBox.warning`, `self._active_workers.remove`, `res.get`, `int`, `len`, `entry.get`, `str`
- **Desvios condicionais:** `L758: if not self.queue.items`, `L775: if w in self._active_workers`, `L797: if dicas`, `L786: if 0 <= idx < len(self.queue.items)`, `L787: if entry.get('caption')`, `L789: if entry.get('first_comment')`
- **Sinais Qt conectados:** `w.signals.done.connect(_done)` (L805), `w.signals.failed.connect(_fail)` (L806)
- **Concorrência / Timers:** `ui_common.Worker` (L771), `self.pool.start` (L807)
- **Blocos try/except neste escopo:** L784 (`(TypeError, ValueError)` [SILENCIOSO])

##### `PosterPage._schedule_or_finish` (`L809–L836`, 28 linhas, CC=6)
- **Assinatura:** `def _schedule_or_finish(self) -> None`
- **Mutações de estado (`self.*`):** `self._countdown_sec` (L830)
- **Chamadas principais:** `self.queue.next_pending`, `self.queue.is_overdue_for_post`, `self.queue.schedule_next_item`, `self._set_worker_state`, `self._refresh_queue_list`, `self._autosave`, `self._log`, `self._finish_queue`, `self._post_next_now`, `self._tick_timer.isActive`, `self._tick_timer.start`, `Path`
- **Desvios condicionais:** `L810: if self._cancelled`, `L814: if nxt is None`, `L819: if overdue`, `L827: if nxt is None`, `L835: if not self._tick_timer.isActive()`

##### `PosterPage._on_tick` (`L838–L848`, 11 linhas, CC=5)
- **Assinatura:** `def _on_tick(self) -> None`
- **Chamadas principais:** `self._tick_timer.stop`, `self._post_next_now`, `divmod`, `self.countdown_lbl.setText`

##### `PosterPage._toggle_pause` (`L850–L859`, 10 linhas, CC=2)
- **Assinatura:** `def _toggle_pause(self) -> None`
- **Mutações de estado (`self.*`):** `self._paused` (L851)
- **Chamadas principais:** `self._set_worker_state`, `self.btn_pause.setText`, `self._log`

##### `PosterPage._cancel_queue` (`L861–L865`, 5 linhas, CC=1)
- **Assinatura:** `def _cancel_queue(self) -> None`
- **Mutações de estado (`self.*`):** `self._cancelled` (L862)
- **Chamadas principais:** `self._tick_timer.stop`, `self._finish_queue`, `self._log`

##### `PosterPage._finish_queue` (`L867–L874`, 8 linhas, CC=1)
- **Assinatura:** `def _finish_queue(self, state: str) -> None`
- **Mutações de estado (`self.*`):** `self._countdown_sec` (L869)
- **Chamadas principais:** `self._tick_timer.stop`, `self.countdown_lbl.setText`, `self._set_worker_state`, `self.btn_start.setEnabled`, `self.btn_pause.setEnabled`, `self.btn_cancel.setEnabled`

##### `PosterPage._post_next_now` (`L876–L966`, 91 linhas, CC=17) — **Alertas:** METODO_LONGO(91L), ALTA_COMPLEXIDADE(CC=17)
- **Assinatura:** `def _post_next_now(self, schedule_after: bool = False) -> None`
- **Mutações de estado (`self.*`):** `self._posting_now` (L892), `self._paused` (L948)
- **Chamadas principais:** `self.queue.next_pending`, `self._set_worker_state`, `self._refresh_queue_list`, `self._autosave`, `self._get_driver`, `ui_common.Worker`, `self._active_workers.append`, `w.signals.done.connect`, `w.signals.failed.connect`, `self.pool.start`, `QMessageBox.information`, `ig_poster_browser.has_playwright`, `QMessageBox.warning`, `self._post_via_qtwebengine`, `ig_poster_browser.publish_with_retries`, `datetime.now().isoformat`, `_cleanup`, `self._log`, `any`, `self._active_workers.remove`, `self._schedule_or_finish`, `self.btn_pause.setEnabled`
- **Desvios condicionais:** `L877: if self._posting_now`, `L880: if nxt is None`, `L883: if not ig_poster_browser.has_playwright()`, `L899: if self._web_view is not None`, `L921: if w in self._active_workers`, `L935: if schedule_after and (not self._cancelled) and (not self.`, `L945: if is_challenge and cfg.pause_on_challenge`, `L959: if schedule_after and (not cfg.pause_on_error) and (not se`
- **Sinais Qt conectados:** `w.signals.done.connect(_done)` (L964), `w.signals.failed.connect(_fail)` (L965)
- **Concorrência / Timers:** `ui_common.Worker` (L917), `self.pool.start` (L966)

##### `PosterPage._post_via_qtwebengine` (`L968–L1525`, 558 linhas, CC=65) — **Alertas:** METODO_LONGO(558L), ALTA_COMPLEXIDADE(CC=65), EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _post_via_qtwebengine(self, nxt: poster_queue.QueueItem, schedule_after: bool = False) -> None`
- **Mutações de estado (`self.*`):** `self._posting_now` (L974), `self._paused` (L1004)
- **Chamadas principais:** `self._web_view.page`, `Path`, `self._log`, `str`, `page.runJavaScript`, `vpath.is_file`, `self._set_worker_state`, `self._refresh_queue_list`, `self._autosave`, `datetime.now().isoformat`, `QPointF`, `_json.dumps`, `(nxt.caption or '').strip`, `_insert_text_with_fallback`, `(nxt.first_comment or '').strip`, `_try_submit_comment`, `QTimer.singleShot`, `self._schedule_or_finish`, `self.btn_pause.setEnabled`, `self.btn_pause.setText`, `QMessageBox.warning`, `self._web_view.focusProxy`
- **Desvios condicionais:** `L973: if not vpath.is_file()`, `L993: if schedule_after and (not self._cancelled) and (not self.`, `L1001: if is_chal and self.queue.config.pause_on_challenge`, `L1124: if self._cancelled`, `L1189: if self._cancelled`, `L1345: if not cap_text`, `L1373: if not cmt_text`, `L1493: if self._cancelled`, `L1520: if not ok`, `L1015: if schedule_after and (not self.queue.config.pause_on_erro`
- **Concorrência / Timers:** `QTimer.singleShot` (L1523), `QTimer.singleShot` (L1309), `QTimer.singleShot` (L1367), `QTimer.singleShot` (L1110), `QTimer.singleShot` (L1114), `QTimer.singleShot` (L1117), `QTimer.singleShot` (L1176), `QTimer.singleShot` (L1212), `QTimer.singleShot` (L1340), `QTimer.singleShot` (L1486), `QTimer.singleShot` (L1178), `QTimer.singleShot` (L1305)
- **Blocos try/except neste escopo:** L1106 (`Exception`), L1242 (`Exception`), L1285 (`Exception`), L1303 (`Exception` [SILENCIOSO]), L1336 (`Exception`), L1465 (`Exception`), L1480 (`Exception`)

### 5.19. `processar.py` (156 linhas | 6,221 bytes)

- **Propósito do módulo:** Processa uma pasta de Reels de uma vez e gera um projeto de edição (.reelsproj). Uso: python processar.py                       # pastas padrão do repositório python processar.py --reels PASTA --fotos PASTA --saida edicoes/projeto.reelsproj python processar.py --so-revisao          # só reaplica edicoes/revisao/*.json 
- **Importa módulos internos (2):** `core`, `projeto`
- **Importa externos/stdlib (8):** `__future__ (annotations)`, `argparse`, `concurrent.futures (ProcessPoolExecutor)`, `cv2`, `json`, `numpy`, `pathlib (Path)`, `sys`
- **Importado por (0):** Nenhum (ponto de entrada / folha)
- **Constantes de módulo:** `RAIZ` (L34), `VIDEOS` (L35), `FOTOS` (L36)
- **Resumo de estrutura:** 0 classe(s), 5 função(ões) de topo, 1 bloco(s) `except` (1 genéricos, 0 silenciosos).

#### Mapa de Tratamento de Exceções (`try/except`)
- `L56–L58`: `Exception` *(genérico)* — contexto: `ts.phrase, ts.layouts = core.read_phrase(frame, ts)`

#### Funções de Topo do Módulo

##### `nome` (`L39–L40`, 2 linhas, CC=1)
- **Assinatura:** `def nome(reel: str | Path) -> str`
- **Chamadas principais:** `Path`

##### `analisar` (`L43–L63`, 21 linhas, CC=4)
- **Assinatura:** `def analisar(reel: str) -> dict`
- **Docstring:** Análise de um Reels (roda em processo separado).
- **Chamadas principais:** `core.Job`, `core.probe`, `core.detect_cut`, `max`, `core.read_frame`, `core.auto_text_boxes`, `core.drop_wordless_boxes`, `core.read_phrase`, `print`, `nome`
- **Blocos try/except neste escopo:** L56 (`Exception`)

##### `aplicar_revisao` (`L66–L79`, 14 linhas, CC=10)
- **Assinatura:** `def aplicar_revisao(job: core.Job, rev: dict) -> None`
- **Chamadas principais:** `core.read_frame`, `tuple`, `max`, `core.read_phrase`, `setattr`, `int`
- **Desvios condicionais:** `L68: if 'boxes' in rev`, `L71: if frame is not None`, `L75: if k in rev`, `L78: if k in rev`

##### `gravar_previa` (`L82–L99`, 18 linhas, CC=6)
- **Assinatura:** `def gravar_previa(job: core.Job, destino: Path) -> None`
- **Chamadas principais:** `max`, `core.preview`, `orig.copy`, `cv2.resize`, `destino.parent.mkdir`, `cv2.imwrite`, `core.probe`, `cv2.rectangle`, `str`, `np.hstack`, `core.is_fix_box`, `int`
- **Desvios condicionais:** `L87: if orig is None`, `L93: if res is None`
- **Operações de I/O / Subprocesso:** `destino.parent.mkdir` (L98)

##### `main` (`L102–L152`, 51 linhas, CC=21) — **Alertas:** ALTA_COMPLEXIDADE(CC=21), SEM_DOCSTRING
- **Assinatura:** `def main() -> int`
- **Chamadas principais:** `argparse.ArgumentParser`, `ap.add_argument`, `ap.parse_args`, `Path`, `zip`, `projeto.salvar`, `print`, `saida.exists`, `projeto.carregar`, `sorted`, `f.exists`, `str`, `ProcessPoolExecutor`, `enumerate`, `json.loads`, `aplicar_revisao`, `rev.get`, `gravar_previa`, `ex.map`, `core.Job`, `jobs.append`, `extras.append`
- **Desvios condicionais:** `L117: if args.so_revisao and saida.exists()`, `L148: if not args.sem_previas`, `L123: if not reels`, `L139: if f.exists()`, `L143: if rev.get('notas')`, `L131: if fotos`
- **Operações de I/O / Subprocesso:** `f.read_text` (L140)

### 5.20. `profile_dialog.py` (313 linhas | 12,588 bytes)

- **Propósito do módulo:** Tela inicial de seleção/criação de perfil de modelo e aba Perfil da Modelo.
- **Importa módulos internos (2):** `profiles`, `ui_common`
- **Importa externos/stdlib (5):** `PySide6.QtCore (Qt, Signal)`, `PySide6.QtGui (QPixmap)`, `PySide6.QtWidgets (QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox)`, `__future__ (annotations)`, `pathlib (Path)`
- **Importado por (1):** `app.py`
- **Resumo de estrutura:** 2 classe(s), 0 função(ões) de topo, 0 bloco(s) `except` (0 genéricos, 0 silenciosos).

#### Classe `ProfileDialog(QDialog)` (`L27–L95`, 69 linhas, 4 métodos)
- **Descrição:** Diálogo inicial ao abrir o software: entrar em um perfil existente ou criar novo.

##### `ProfileDialog.__init__` (`L30–L70`, 41 linhas, CC=1)
- **Assinatura:** `def __init__(self, parent: QWidget | None = None) -> None`
- **Mutações de estado (`self.*`):** `self.list_w` (L43), `self.new_name` (L58), `self.new_style` (L60)
- **Chamadas principais:** `super().__init__`, `self.setWindowTitle`, `self.resize`, `QVBoxLayout`, `lay.setSpacing`, `QLabel`, `title.setStyleSheet`, `lay.addWidget`, `QListWidget`, `self.list_w.itemDoubleClicked.connect`, `QHBoxLayout`, `QPushButton`, `btn_enter.setObjectName`, `btn_enter.clicked.connect`, `btn_skip.clicked.connect`, `row_btns.addWidget`, `lay.addLayout`, `ui_common.card`, `QLineEdit`, `self.new_name.setPlaceholderText`, `self.new_style.setPlaceholderText`, `btn_create.setObjectName`
- **Sinais Qt conectados:** `self.list_w.itemDoubleClicked.connect(self._enter_selected)` (L44), `btn_enter.clicked.connect(self._enter_selected)` (L50), `btn_skip.clicked.connect(self.reject)` (L52), `btn_create.clicked.connect(self._create_and_enter)` (L64)

##### `ProfileDialog._reload` (`L72–L80`, 9 linhas, CC=4)
- **Assinatura:** `def _reload(self) -> None`
- **Chamadas principais:** `self.list_w.clear`, `profiles.list_profiles`, `QListWidgetItem`, `it.setData`, `self.list_w.addItem`, `self.list_w.count`, `self.list_w.setCurrentRow`

##### `ProfileDialog._enter_selected` (`L82–L87`, 6 linhas, CC=2)
- **Assinatura:** `def _enter_selected(self) -> None`
- **Mutações de estado (`self.*`):** `self.selected_profile` (L86)
- **Chamadas principais:** `self.list_w.currentItem`, `profiles.load_profile`, `self.accept`, `it.data`

##### `ProfileDialog._create_and_enter` (`L89–L95`, 7 linhas, CC=2)
- **Assinatura:** `def _create_and_enter(self) -> None`
- **Mutações de estado (`self.*`):** `self.selected_profile` (L94)
- **Chamadas principais:** `self.new_name.text().strip`, `profiles.create_profile`, `self.accept`, `QMessageBox.warning`, `self.new_style.text().strip`, `self.new_name.text`, `self.new_style.text`

#### Classe `ProfilePage(QWidget)` (`L98–L313`, 216 linhas, 11 métodos)
- **Descrição:** Aba 👤 Perfil da Modelo para gerenciar informações, fotos e áudios anexados.

##### `ProfilePage.__init__` (`L103–L202`, 100 linhas, CC=1) — **Alertas:** METODO_LONGO(100L)
- **Assinatura:** `def __init__(self, parent: QWidget | None = None) -> None`
- **Mutações de estado (`self.*`):** `self.lbl_title` (L112), `self.name_edit` (L121), `self.style_edit` (L123), `self.notes_edit` (L125), `self.lbl_sheet_thumb` (L144), `self.lbl_sheet_name` (L148), `self.lbl_3x4_thumb` (L157), `self.lbl_3x4_name` (L161), `self.photos_list` (L177), `self.audios_list` (L190)
- **Chamadas principais:** `super().__init__`, `QVBoxLayout`, `lay.setContentsMargins`, `lay.setSpacing`, `QHBoxLayout`, `QLabel`, `self.lbl_title.setStyleSheet`, `hdr.addWidget`, `QPushButton`, `btn_switch.clicked.connect`, `lay.addLayout`, `ui_common.card`, `QLineEdit`, `self.name_edit.setPlaceholderText`, `self.style_edit.setPlaceholderText`, `QTextEdit`, `self.notes_edit.setPlaceholderText`, `self.notes_edit.setMaximumHeight`, `btn_save.setObjectName`, `btn_save.clicked.connect`, `ic.addWidget`, `lay.addWidget`
- **Sinais Qt conectados:** `btn_switch.clicked.connect(self._switch_profile)` (L116), `btn_save.clicked.connect(self._save)` (L130), `btn_sheet.clicked.connect(self._pick_sheet_photo)` (L151), `btn_3x4.clicked.connect(self._pick_3x4_photo)` (L164), `btn_add_p.clicked.connect(self._add_photos)` (L180), `btn_del_p.clicked.connect(self._remove_photo)` (L182), `btn_add_a.clicked.connect(self._add_audios)` (L193), `btn_del_a.clicked.connect(self._remove_audio)` (L195)

##### `ProfilePage._set_thumb` (`L205–L212`, 8 linhas, CC=4)
- **Assinatura:** `def _set_thumb(lbl: QLabel, path: str, empty_txt: str) -> None`
- **Chamadas principais:** `lbl.setPixmap`, `lbl.setText`, `Path(path).is_file`, `QPixmap`, `pix.isNull`, `Path`, `pix.scaled`

##### `ProfilePage.set_profile` (`L214–L241`, 28 linhas, CC=6) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def set_profile(self, prof: profiles.ModelProfile | None) -> None`
- **Mutações de estado (`self.*`):** `self.profile` (L215)
- **Chamadas principais:** `self.lbl_title.setText`, `self.name_edit.setText`, `self.style_edit.setText`, `self.notes_edit.setPlainText`, `self._set_thumb`, `self.lbl_sheet_name.setText`, `self.lbl_3x4_name.setText`, `self.photos_list.clear`, `self.audios_list.clear`, `self.name_edit.clear`, `self.style_edit.clear`, `self.notes_edit.clear`, `self.photos_list.addItem`, `self.audios_list.addItem`, `Path`
- **Desvios condicionais:** `L216: if prof is None`

##### `ProfilePage._pick_sheet_photo` (`L243–L250`, 8 linhas, CC=3)
- **Assinatura:** `def _pick_sheet_photo(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileName`, `profiles.set_identity_photo`, `self.set_profile`, `self.profile_updated.emit`

##### `ProfilePage._pick_3x4_photo` (`L252–L259`, 8 linhas, CC=3)
- **Assinatura:** `def _pick_3x4_photo(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileName`, `profiles.set_identity_photo`, `self.set_profile`, `self.profile_updated.emit`

##### `ProfilePage._switch_profile` (`L261–L265`, 5 linhas, CC=3)
- **Assinatura:** `def _switch_profile(self) -> None`
- **Chamadas principais:** `ProfileDialog`, `self.set_profile`, `self.profile_updated.emit`, `dlg.exec`

##### `ProfilePage._save` (`L267–L275`, 9 linhas, CC=3)
- **Assinatura:** `def _save(self) -> None`
- **Chamadas principais:** `self.style_edit.text().strip`, `self.notes_edit.toPlainText().strip`, `profiles.save_profile`, `self.set_profile`, `self.profile_updated.emit`, `self.name_edit.text().strip`, `self.style_edit.text`, `self.notes_edit.toPlainText`, `self.name_edit.text`

##### `ProfilePage._add_photos` (`L277–L284`, 8 linhas, CC=3)
- **Assinatura:** `def _add_photos(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileNames`, `profiles.attach_files`, `self.set_profile`, `self.profile_updated.emit`

##### `ProfilePage._remove_photo` (`L286–L294`, 9 linhas, CC=3)
- **Assinatura:** `def _remove_photo(self) -> None`
- **Chamadas principais:** `self.photos_list.currentRow`, `len`, `self.profile.photos.pop`, `profiles.save_profile`, `self.set_profile`, `self.profile_updated.emit`

##### `ProfilePage._add_audios` (`L296–L303`, 8 linhas, CC=3)
- **Assinatura:** `def _add_audios(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileNames`, `profiles.attach_files`, `self.set_profile`, `self.profile_updated.emit`

##### `ProfilePage._remove_audio` (`L305–L313`, 9 linhas, CC=3)
- **Assinatura:** `def _remove_audio(self) -> None`
- **Chamadas principais:** `self.audios_list.currentRow`, `len`, `self.profile.audios.pop`, `profiles.save_profile`, `self.set_profile`, `self.profile_updated.emit`

### 5.21. `profiles.py` (227 linhas | 8,066 bytes)

- **Propósito do módulo:** Perfis de modelos e configuração de IA por modelo. Cada modelo tem sua pasta em `perfis/<slug>/` com `perfil.json`, fotos anexadas e áudios favoritos, além do `AIConfig` (opções marcáveis + textos livres + voice).
- **Importa módulos internos (0):** Nenhum
- **Importa externos/stdlib (6):** `__future__ (annotations)`, `dataclasses (asdict, dataclass, field)`, `json`, `pathlib (Path)`, `re`, `shutil`
- **Importado por (13):** `ai_config_ui.py`, `app.py`, `batch_ui.py`, `flow_ui.py`, `gemini_helper.py`, `poster_ui.py`, `profile_dialog.py`, `scene_splitter_ui.py`, `swap_video_ui.py`, `tests/test_emoji_rewrite.py`, `tests/test_poster.py`, `tests/test_v2.py`, `tests/test_video_and_flow.py`
- **Constantes de módulo:** `RAIZ` (L14), `PERFIS_DIR` (L15), `ARCHETYPE_OPTIONS` (L17), `TONE_OPTIONS` (L21), `CTA_OPTIONS` (L25), `LENGTH_OPTIONS` (L29)
- **Resumo de estrutura:** 2 classe(s), 11 função(ões) de topo, 1 bloco(s) `except` (1 genéricos, 1 silenciosos).

#### Mapa de Tratamento de Exceções (`try/except`)
- `L93–L94`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `out.append(load_profile(p.name, base_dir=base_dir))`

#### Classe `AIConfig` (`L40–L49`, 10 linhas, 0 métodos)

#### Classe `ModelProfile` (`L53–L81`, 29 linhas, 5 métodos)

##### `ModelProfile.folder` (`L67–L68`, 2 linhas, CC=1)
- **Assinatura:** `def folder(self) -> Path`

##### `ModelProfile.get_ig_accounts_dir` (`L70–L71`, 2 linhas, CC=1)
- **Assinatura:** `def get_ig_accounts_dir(self, base_dir: Path = PERFIS_DIR) -> Path`

##### `ModelProfile.get_account_session_dir` (`L73–L75`, 3 linhas, CC=2)
- **Assinatura:** `def get_account_session_dir(self, account_id: str, base_dir: Path = PERFIS_DIR) -> Path`
- **Chamadas principais:** `_slugify`, `self.get_ig_accounts_dir`

##### `ModelProfile.get_flow_session_dir` (`L77–L78`, 2 linhas, CC=1)
- **Assinatura:** `def get_flow_session_dir(self, base_dir: Path = PERFIS_DIR) -> Path`

##### `ModelProfile.get_flow_failures_path` (`L80–L81`, 2 linhas, CC=1)
- **Assinatura:** `def get_flow_failures_path(self, base_dir: Path = PERFIS_DIR) -> Path`

#### Funções de Topo do Módulo

##### `_slugify` (`L34–L36`, 3 linhas, CC=2)
- **Assinatura:** `def _slugify(name: str) -> str`
- **Chamadas principais:** `re.sub('[^a-zA-Z0-9_-]+', '-', name.strip().lower()).strip`, `re.sub`, `name.strip().lower`, `name.strip`

##### `list_profiles` (`L84–L95`, 12 linhas, CC=6) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def list_profiles(base_dir: Path = PERFIS_DIR) -> list[ModelProfile]`
- **Chamadas principais:** `sorted`, `base_dir.exists`, `base_dir.iterdir`, `p.is_dir`, `cfg.exists`, `out.append`, `load_profile`
- **Desvios condicionais:** `L85: if not base_dir.exists()`, `L90: if p.is_dir() and cfg.exists()`
- **Blocos try/except neste escopo:** L93 (`Exception` [SILENCIOSO])

##### `create_profile` (`L98–L110`, 13 linhas, CC=3)
- **Assinatura:** `def create_profile(name: str, niche_style: str = '', base_dir: Path = PERFIS_DIR) -> ModelProfile`
- **Chamadas principais:** `base_dir.mkdir`, `_slugify`, `(base_dir / cand).exists`, `ModelProfile`, `(base_dir / cand / 'fotos').mkdir`, `(base_dir / cand / 'audios').mkdir`, `save_profile`, `niche_style.strip`, `name.strip`
- **Operações de I/O / Subprocesso:** `base_dir.mkdir` (L99), `(base_dir / cand / 'fotos').mkdir` (L107), `(base_dir / cand / 'audios').mkdir` (L108)

##### `load_profile` (`L113–L130`, 18 linhas, CC=4)
- **Assinatura:** `def load_profile(profile_id: str, base_dir: Path = PERFIS_DIR) -> ModelProfile`
- **Chamadas principais:** `json.loads`, `AIConfig`, `ModelProfile`, `cfg.read_text`, `data.get`, `list`, `dict`, `str`, `ai_raw.items`
- **Operações de I/O / Subprocesso:** `cfg.read_text` (L115)

##### `save_profile` (`L133–L142`, 10 linhas, CC=1)
- **Assinatura:** `def save_profile(profile: ModelProfile, base_dir: Path = PERFIS_DIR) -> None`
- **Chamadas principais:** `folder.mkdir`, `asdict`, `target.with_suffix`, `tmp.write_text`, `os.replace`, `json.dumps`
- **Operações de I/O / Subprocesso:** `folder.mkdir` (L137), `tmp.write_text` (L141), `os.replace` (L142)

##### `set_identity_photo` (`L145–L169`, 25 linhas, CC=7)
- **Assinatura:** `def set_identity_photo(profile: ModelProfile, src_path: str | Path, kind: str, base_dir: Path = PERFIS_DIR) -> str`
- **Docstring:** Copia a imagem folha (`sheet`) ou 3x4 (`3x4`) para `identidade/` do perfil e salva.
- **Chamadas principais:** `Path`, `dest_dir.mkdir`, `str`, `save_profile`, `ValueError`, `src.exists`, `FileNotFoundError`, `dst.resolve`, `src.resolve`, `shutil.copy2`, `src.suffix.lower`
- **Desvios condicionais:** `L152: if kind not in ('sheet', '3x4')`, `L155: if not src.exists()`, `L161: if dst.resolve() != src.resolve()`, `L164: if kind == 'sheet'`
- **Operações de I/O / Subprocesso:** `dest_dir.mkdir` (L158), `shutil.copy2` (L162)

##### `delete_profile` (`L172–L175`, 4 linhas, CC=2)
- **Assinatura:** `def delete_profile(profile_id: str, base_dir: Path = PERFIS_DIR) -> None`
- **Chamadas principais:** `folder.exists`, `shutil.rmtree`
- **Operações de I/O / Subprocesso:** `shutil.rmtree` (L175)

##### `attach_files` (`L178–L197`, 20 linhas, CC=7)
- **Assinatura:** `def attach_files(profile: ModelProfile, paths: list[str], kind: str, base_dir: Path = PERFIS_DIR) -> list[str]`
- **Docstring:** Copia fotos ou áudios para a pasta do perfil e atualiza o perfil.json.
- **Chamadas principais:** `dest_dir.mkdir`, `save_profile`, `Path`, `str`, `src.exists`, `dst.resolve`, `src.resolve`, `shutil.copy2`, `target_list.append`, `added.append`
- **Desvios condicionais:** `L187: if not src.exists()`, `L190: if dst.resolve() != src.resolve()`, `L193: if dst_s not in target_list`
- **Operações de I/O / Subprocesso:** `dest_dir.mkdir` (L182), `shutil.copy2` (L191)

##### `accounts_file` (`L200–L201`, 2 linhas, CC=1)
- **Assinatura:** `def accounts_file(profile_id: str, base_dir: Path = PERFIS_DIR) -> Path`

##### `ig_account_session_dir` (`L204–L208`, 5 linhas, CC=2)
- **Assinatura:** `def ig_account_session_dir(profile_id: str, account_id: str, base_dir: Path = PERFIS_DIR) -> Path`
- **Chamadas principais:** `d.mkdir`, `_slugify`
- **Operações de I/O / Subprocesso:** `d.mkdir` (L207)

##### `migrate_legacy_ig_browser` (`L211–L227`, 17 linhas, CC=7)
- **Assinatura:** `def migrate_legacy_ig_browser(profile: ModelProfile, account_id: str = 'principal', base_dir: Path = PERFIS_DIR) -> Path`
- **Docstring:** Migra `perfis/<modelo>/ig_browser/` legado para `ig_accounts/<account_id>/` sem perder sessão.
- **Chamadas principais:** `target_dir.mkdir`, `legacy_dir.exists`, `any`, `_slugify`, `legacy_dir.iterdir`, `target_dir.parent.mkdir`, `target_dir.exists`, `shutil.move`, `shutil.rmtree`, `str`, `target_dir.iterdir`
- **Desvios condicionais:** `L220: if legacy_dir.exists() and any(legacy_dir.iterdir())`, `L221: if not target_dir.exists() or not any(target_dir.iterdir()`, `L223: if target_dir.exists()`
- **Operações de I/O / Subprocesso:** `target_dir.mkdir` (L226), `target_dir.parent.mkdir` (L222), `shutil.move` (L225), `shutil.rmtree` (L224)

### 5.22. `projeto.py` (223 linhas | 7,760 bytes)

- **Propósito do módulo:** Projeto de edição do Editor de Reels (.reelsproj). Um projeto guarda, para cada Reels, tudo o que foi decidido na edição: qual foto nova entra, até onde vai a foto (corte), as caixas da frase, a frase revisada, os emojis originais recortados (desenho do iPhone) e o estilo. Ao abrir o projeto no app, os vídeos e as foto
- **Importa módulos internos (1):** `core`
- **Importa externos/stdlib (7):** `__future__ (annotations)`, `dataclasses (asdict, fields)`, `json`, `os`, `pathlib (Path)`, `re`, `typing (Callable)`
- **Importado por (4):** `app.py`, `batch_create.py`, `batch_ui.py`, `processar.py`
- **Constantes de módulo:** `FORMATO` (L22), `VERSAO` (L23), `EXTENSAO` (L24), `_TEXT_FIELDS` (L26), `_BLOCKED_EMOJIS` (L28), `_LEET_WORD_MAP` (L29), `_LEET_INLINE_RE` (L46)
- **Resumo de estrutura:** 0 classe(s), 9 função(ões) de topo, 1 bloco(s) `except` (0 genéricos, 0 silenciosos).

#### Mapa de Tratamento de Exceções (`try/except`)
- `L78–L79`: `ValueError` — contexto: `return Path(os.path.relpath(Path(path).resolve(), base.resolve())).as_posix()`

#### Funções de Topo do Módulo

##### `has_leetspeak_or_spam` (`L49–L57`, 9 linhas, CC=6)
- **Assinatura:** `def has_leetspeak_or_spam(text: str) -> bool`
- **Chamadas principais:** `any`, `text.lower`, `bool`, `_LEET_INLINE_RE.search`
- **Desvios condicionais:** `L50: if not text`, `L52: if any((em in text for em in _BLOCKED_EMOJIS))`, `L55: if any((k in low for k in _LEET_WORD_MAP))`

##### `sanitize_hook_phrase` (`L60–L70`, 11 linhas, CC=7)
- **Assinatura:** `def sanitize_hook_phrase(text: str) -> str`
- **Docstring:** Remove leetspeak e emojis de gatilho preservando quebras de linha e pontuação.
- **Chamadas principais:** `_LEET_WORD_MAP.items`, `'\n'.join((ln for ln in lines if ln)).strip`, `out.replace`, `re.sub`, `re.sub('[ \\t]{2,}', ' ', ln).strip`, `re.escape`, `out.splitlines`, `'\n'.join`
- **Desvios condicionais:** `L62: if not text`

##### `_rel` (`L73–L79`, 7 linhas, CC=3)
- **Assinatura:** `def _rel(path: str, base: Path) -> str`
- **Chamadas principais:** `Path(os.path.relpath(Path(path).resolve(), base.resolve())).as_po`, `Path(path).as_posix`, `Path`, `os.path.relpath`, `Path(path).resolve`, `base.resolve`
- **Blocos try/except neste escopo:** L78 (`ValueError`)

##### `_abs` (`L82–L86`, 5 linhas, CC=3)
- **Assinatura:** `def _abs(path: str, base: Path) -> str`
- **Chamadas principais:** `Path`, `str`, `p.is_absolute`, `(base / p).resolve`

##### `job_to_dict` (`L89–L104`, 16 linhas, CC=6)
- **Assinatura:** `def job_to_dict(job: core.Job, base: Path, extra: dict | None = None) -> dict`
- **Chamadas principais:** `asdict`, `list`, `_rel`, `round`, `d.update`, `map`, `float`, `lay.items`, `k.startswith`
- **Desvios condicionais:** `L102: if extra`

##### `job_from_dict` (`L107–L121`, 15 linhas, CC=9)
- **Assinatura:** `def job_from_dict(d: dict, base: Path) -> core.Job`
- **Chamadas principais:** `core.Job`, `tuple`, `(d.get('text') or {}).items`, `t.get`, `_abs`, `float`, `d.get`, `bool`, `core.TextSettings`, `int`, `str`
- **Desvios condicionais:** `L110: if k in t and t[k] is not None`

##### `salvar` (`L124–L137`, 14 linhas, CC=5)
- **Assinatura:** `def salvar(path: str | Path, jobs: list[core.Job], extras: list[dict] | None = None, info: dict | None = None) -> None`
- **Docstring:** Grava o projeto. `extras[i]` vai junto do Reels i (ex.: notas da revisão).
- **Chamadas principais:** `Path`, `path.parent.mkdir`, `path.with_suffix`, `tmp.write_text`, `os.replace`, `json.dumps`, `job_to_dict`, `enumerate`, `len`
- **Operações de I/O / Subprocesso:** `path.parent.mkdir` (L127), `tmp.write_text` (L136), `os.replace` (L137)

##### `carregar` (`L140–L150`, 11 linhas, CC=4)
- **Assinatura:** `def carregar(path: str | Path) -> tuple[list[core.Job], list[dict], dict]`
- **Docstring:** Lê o projeto. Devolve (jobs, dados crus de cada Reels, info do projeto).
- **Chamadas principais:** `Path`, `json.loads`, `data.get`, `path.read_text`, `ValueError`, `int`, `job_from_dict`
- **Operações de I/O / Subprocesso:** `path.read_text` (L143)

##### `processar_ganchos_reelsproj` (`L153–L223`, 71 linhas, CC=20) — **Alertas:** ALTA_COMPLEXIDADE(CC=20)
- **Assinatura:** `def processar_ganchos_reelsproj(src_path: str | Path, dst_path: str | Path | None = None, phrases_by_index: dict[int, str] | None = None, phrase_updater: Callable[[int, dict], str | None] | None = None, min_cut_kenburns: float = 3.5, sanitize: bool = True) -> dict`
- **Docstring:** Atualiza ganchos (`text.phrase`) e `kenburns` em lote mantendo boxes, layouts, fontes, cores e mídias intactos. Garante `text.rewrite = True`, `kenburns = True` quando `cut >= min_cut_kenburns`, limpeza anti-leetspeak opcional e escrita atômica (`.tmp` + `os.r
- **Chamadas principais:** `Path`, `json.loads`, `enumerate`, `dst.parent.mkdir`, `dst.with_suffix`, `tmp.write_text`, `os.replace`, `src.read_text`, `data.get`, `ValueError`, `float`, `dict`, `str`, `json.dumps`, `len`, `isinstance`, `text_cfg.get`, `has_leetspeak_or_spam`, `sanitize_hook_phrase`, `item.get`, `bool`, `phrase_updater`
- **Desvios condicionais:** `L169: if data.get('formato') != FORMATO`, `L178: if not isinstance(item, dict)`, `L182: if cut_val >= min_cut_kenburns and (not bool(item.get('ken`, `L190: if phrases_by_index is not None and idx in phrases_by_inde`, `L198: if sanitize and has_leetspeak_or_spam(target_phrase)`, `L204: if target_phrase != old_phrase or new_phrase is not None`, `L192: if phrase_updater is not None`, `L200: if cleaned != target_phrase`, `L194: if cand is not None`
- **Operações de I/O / Subprocesso:** `dst.parent.mkdir` (L212), `tmp.write_text` (L214), `os.replace` (L215), `src.read_text` (L168)

### 5.23. `scene_splitter_ui.py` (535 linhas | 20,271 bytes)

- **Propósito do módulo:** Aba ✂ Separador de Cena: detecta o corte de vídeos de 2 tempos e exporta a 2ª cena em lote.
- **Importa módulos internos (5):** `anti_copy_ui`, `core`, `profiles`, `ui_common`, `video_tools`
- **Importa externos/stdlib (5):** `PySide6.QtCore (Qt, QThreadPool, QTimer)`, `PySide6.QtGui (QPixmap)`, `PySide6.QtWidgets (QCheckBox, QDoubleSpinBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget)`, `__future__ (annotations)`, `pathlib (Path)`
- **Importado por (1):** `app.py`
- **Constantes de módulo:** `RAIZ` (L34)
- **Resumo de estrutura:** 1 classe(s), 0 função(ões) de topo, 1 bloco(s) `except` (1 genéricos, 0 silenciosos).

#### Mapa de Tratamento de Exceções (`try/except`)
- `L404–L406`: `Exception` *(genérico)* — contexto: `ok += 1`

#### Classe `SceneSplitterPage(QWidget)` (`L37–L535`, 499 linhas, 21 métodos)
- **Descrição:** Interface dark slate para separar a 2ª cena de vídeos de 2 tempos em lote.

##### `SceneSplitterPage.__init__` (`L40–L233`, 194 linhas, CC=1) — **Alertas:** METODO_LONGO(194L)
- **Assinatura:** `def __init__(self, parent: QWidget | None = None) -> None`
- **Mutações de estado (`self.*`):** `self.pool` (L45), `self._preview_timer` (L50), `self.summary_lbl` (L68), `self.btn_detect_all` (L102), `self.video_list` (L106), `self.lbl_before` (L124), `self.lbl_after` (L125), `self.cut_spin` (L139), `self.dur_lbl` (L157), `self.cut_slider` (L162), `self.cb_export_first` (L184), `self.cb_keep_audio` (L188), `self.cb_clean_meta` (L192), `self.out_dir_edit` (L198), `self.anti_copy_ctrl` (L206), `self.progress` (L209), `self.btn_export` (L214), `self.btn_cancel` (L220), `self.log_view` (L226)
- **Chamadas principais:** `super().__init__`, `QThreadPool.globalInstance`, `QTimer`, `self._preview_timer.setSingleShot`, `self._preview_timer.setInterval`, `self._preview_timer.timeout.connect`, `QVBoxLayout`, `outer.setContentsMargins`, `outer.setSpacing`, `QFrame`, `hdr.setFixedHeight`, `hdr.setStyleSheet`, `QHBoxLayout`, `hl.setContentsMargins`, `hl.setSpacing`, `QLabel`, `t_lbl.setStyleSheet`, `self.summary_lbl.setStyleSheet`, `hl.addWidget`, `hl.addStretch`, `outer.addWidget`, `QSplitter`
- **Sinais Qt conectados:** `self._preview_timer.timeout.connect(self._render_frames_now)` (L53), `b_add.clicked.connect(self._add_videos)` (L92), `b_dir.clicked.connect(self._add_folder)` (L94), `b_clr.clicked.connect(self._clear_list)` (L96), `self.btn_detect_all.clicked.connect(self._detect_all_cuts)` (L103), `self.video_list.currentRowChanged.connect(self._select_item)` (L107), `self.cut_spin.valueChanged.connect(self._on_cut_spin_changed)` (L144), `b_minus.clicked.connect(lambda: self._nudge_cut(-0.1))` (L148), `b_plus.clicked.connect(lambda: self._nudge_cut(0.1))` (L150), `b_redet.clicked.connect(self._redetect_current)` (L152), `self.cut_slider.valueChanged.connect(self._on_cut_slider_changed)` (L164), `b_out.clicked.connect(self._pick_output_dir)` (L201), `self.btn_export.clicked.connect(self._export_batch)` (L217), `self.btn_cancel.clicked.connect(self._cancel_export)` (L222)
- **Concorrência / Timers:** `QThreadPool.globalInstance` (L45), `QTimer` (L50)

##### `SceneSplitterPage._make_preview_box` (`L236–L251`, 16 linhas, CC=1)
- **Assinatura:** `def _make_preview_box(title: str) -> tuple[QFrame, QLabel]`
- **Chamadas principais:** `QFrame`, `box.setStyleSheet`, `QVBoxLayout`, `bl.setContentsMargins`, `bl.setSpacing`, `QLabel`, `hdr.setAlignment`, `hdr.setStyleSheet`, `img.setAlignment`, `img.setMinimumSize`, `img.setStyleSheet`, `bl.addWidget`

##### `SceneSplitterPage.set_profile` (`L253–L258`, 6 linhas, CC=2)
- **Assinatura:** `def set_profile(self, prof: profiles.ModelProfile | None) -> None`
- **Mutações de estado (`self.*`):** `self.profile` (L254)
- **Chamadas principais:** `self.out_dir_edit.setText`, `str`

##### `SceneSplitterPage._log` (`L260–L261`, 2 linhas, CC=1)
- **Assinatura:** `def _log(self, msg: str) -> None`
- **Chamadas principais:** `self.log_view.appendPlainText`

##### `SceneSplitterPage._run_async` (`L263–L286`, 24 linhas, CC=4)
- **Assinatura:** `def _run_async(self, fn, on_done, on_error = None, on_progress = None) -> None`
- **Chamadas principais:** `ui_common.Worker`, `self._active_workers.append`, `w.signals.done.connect`, `w.signals.failed.connect`, `self.pool.start`, `_cleanup`, `on_done`, `w.signals.progress.connect`, `self._active_workers.remove`, `on_error`, `self._log`
- **Sinais Qt conectados:** `w.signals.done.connect(_ok)` (L282), `w.signals.failed.connect(_fail)` (L283), `w.signals.progress.connect(on_progress)` (L285)
- **Concorrência / Timers:** `ui_common.Worker` (L264), `self.pool.start` (L286)

##### `SceneSplitterPage._add_videos` (`L288–L301`, 14 linhas, CC=5)
- **Assinatura:** `def _add_videos(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileNames`, `self._refresh_list`, `self._log`, `self.items.append`, `existing.add`, `video_tools.SceneSplitItem`

##### `SceneSplitterPage._add_folder` (`L303–L316`, 14 linhas, CC=5)
- **Assinatura:** `def _add_folder(self) -> None`
- **Chamadas principais:** `QFileDialog.getExistingDirectory`, `video_tools.list_videos_in_dir`, `self._refresh_list`, `self._log`, `self.items.append`, `existing.add`, `video_tools.SceneSplitItem`, `Path`

##### `SceneSplitterPage._clear_list` (`L318–L325`, 8 linhas, CC=1)
- **Assinatura:** `def _clear_list(self) -> None`
- **Mutações de estado (`self.*`):** `self.current_idx` (L320)
- **Chamadas principais:** `self.items.clear`, `self._refresh_list`, `self.lbl_before[1].setText`, `self.lbl_before[1].setPixmap`, `self.lbl_after[1].setText`, `self.lbl_after[1].setPixmap`, `QPixmap`

##### `SceneSplitterPage._refresh_list` (`L327–L341`, 15 linhas, CC=6)
- **Assinatura:** `def _refresh_list(self) -> None`
- **Chamadas principais:** `self.video_list.currentRow`, `self.video_list.blockSignals`, `self.video_list.clear`, `enumerate`, `self.summary_lbl.setText`, `QListWidgetItem`, `self.video_list.addItem`, `len`, `self.video_list.setCurrentRow`, `Path`
- **Desvios condicionais:** `L338: if 0 <= cur < len(self.items)`, `L340: if self.items`

##### `SceneSplitterPage._select_item` (`L343–L352`, 10 linhas, CC=4)
- **Assinatura:** `def _select_item(self, row: int) -> None`
- **Mutações de estado (`self.*`):** `self.current_idx` (L344)
- **Chamadas principais:** `self._detect_single`, `self._sync_cut_controls`, `self._preview_timer.start`, `len`

##### `SceneSplitterPage._sync_cut_controls` (`L354–L364`, 11 linhas, CC=2)
- **Assinatura:** `def _sync_cut_controls(self, it: video_tools.SceneSplitItem) -> None`
- **Mutações de estado (`self.*`):** `self._syncing_cut` (L355)
- **Chamadas principais:** `max`, `self.cut_spin.setRange`, `self.cut_spin.setValue`, `self.cut_slider.setRange`, `self.cut_slider.setValue`, `self.dur_lbl.setText`, `float`, `int`, `min`, `round`

##### `SceneSplitterPage._detect_single` (`L366–L384`, 19 linhas, CC=4)
- **Assinatura:** `def _detect_single(self, row: int) -> None`
- **Chamadas principais:** `self._run_async`, `video_tools.detect_scene_cut`, `float`, `self._refresh_list`, `len`, `self._sync_cut_controls`, `self._preview_timer.start`, `self._log`, `getattr`, `Path`

##### `SceneSplitterPage._redetect_current` (`L386–L388`, 3 linhas, CC=2)
- **Assinatura:** `def _redetect_current(self) -> None`
- **Chamadas principais:** `len`, `self._detect_single`

##### `SceneSplitterPage._detect_all_cuts` (`L390–L421`, 32 linhas, CC=6)
- **Assinatura:** `def _detect_all_cuts(self) -> None`
- **Chamadas principais:** `self.btn_detect_all.setEnabled`, `list`, `self._run_async`, `self._refresh_list`, `self._log`, `len`, `self._sync_cut_controls`, `self._preview_timer.start`, `video_tools.detect_scene_cut`, `float`, `str`, `getattr`
- **Desvios condicionais:** `L391: if not self.items`, `L412: if 0 <= self.current_idx < len(self.items)`
- **Blocos try/except neste escopo:** L404 (`Exception`)

##### `SceneSplitterPage._on_cut_spin_changed` (`L423–L432`, 10 linhas, CC=3)
- **Assinatura:** `def _on_cut_spin_changed(self, val: float) -> None`
- **Mutações de estado (`self.*`):** `self._syncing_cut` (L428)
- **Chamadas principais:** `float`, `self.cut_slider.setValue`, `self.dur_lbl.setText`, `self._preview_timer.start`, `int`, `round`, `len`, `max`

##### `SceneSplitterPage._on_cut_slider_changed` (`L434–L444`, 11 linhas, CC=3)
- **Assinatura:** `def _on_cut_slider_changed(self, val: int) -> None`
- **Mutações de estado (`self.*`):** `self._syncing_cut` (L440)
- **Chamadas principais:** `self.cut_spin.setValue`, `self.dur_lbl.setText`, `self._preview_timer.start`, `len`, `max`

##### `SceneSplitterPage._nudge_cut` (`L446–L451`, 6 linhas, CC=3)
- **Assinatura:** `def _nudge_cut(self, delta: float) -> None`
- **Chamadas principais:** `max`, `self.cut_spin.setValue`, `min`, `len`

##### `SceneSplitterPage._render_frames_now` (`L453–L474`, 22 linhas, CC=4)
- **Assinatura:** `def _render_frames_now(self) -> None`
- **Chamadas principais:** `max`, `min`, `_set_frame`, `core.read_frame`, `QPixmap.fromImage(ui_common.to_qimage(bgr)).scaled`, `lbl.setPixmap`, `len`, `lbl.setText`, `lbl.size`, `QPixmap`, `QPixmap.fromImage`, `ui_common.to_qimage`

##### `SceneSplitterPage._pick_output_dir` (`L476–L479`, 4 linhas, CC=2)
- **Assinatura:** `def _pick_output_dir(self) -> None`
- **Chamadas principais:** `QFileDialog.getExistingDirectory`, `self.out_dir_edit.text`, `self.out_dir_edit.setText`

##### `SceneSplitterPage._cancel_export` (`L481–L483`, 3 linhas, CC=1)
- **Assinatura:** `def _cancel_export(self) -> None`
- **Mutações de estado (`self.*`):** `self._cancelled` (L482)
- **Chamadas principais:** `self._log`

##### `SceneSplitterPage._export_batch` (`L485–L535`, 51 linhas, CC=5)
- **Assinatura:** `def _export_batch(self) -> None`
- **Mutações de estado (`self.*`):** `self._cancelled` (L495)
- **Chamadas principais:** `self.cb_export_first.isChecked`, `self.cb_keep_audio.isChecked`, `self.cb_clean_meta.isChecked`, `self.anti_copy_ctrl.get_config`, `self.btn_export.setEnabled`, `self.btn_cancel.setEnabled`, `self.progress.setValue`, `self._log`, `ui_common.Worker`, `self._active_workers.append`, `w.signals.progress.connect`, `w.signals.done.connect`, `w.signals.failed.connect`, `self.pool.start`, `QMessageBox.information`, `self.out_dir_edit.text().strip`, `str`, `_cleanup`, `self._refresh_list`, `QMessageBox.warning`, `self._active_workers.remove`, `self.out_dir_edit.text`
- **Desvios condicionais:** `L486: if not self.items`, `L516: if w in self._active_workers`
- **Sinais Qt conectados:** `w.signals.progress.connect(lambda p: self.progress.setValue(int(p * 100)))` (L532), `w.signals.done.connect(_done)` (L533), `w.signals.failed.connect(_fail)` (L534)
- **Concorrência / Timers:** `ui_common.Worker` (L502), `self.pool.start` (L535)

### 5.24. `swap_video_ui.py` (639 linhas | 24,635 bytes)

- **Propósito do módulo:** Aba 🎞 Trocar Vídeo: substitui a 1ª ou 2ª cena de Reels de referência por vídeos da modelo em lote.
- **Importa módulos internos (6):** `anti_copy_ui`, `batch_create`, `core`, `profiles`, `ui_common`, `video_tools`
- **Importa externos/stdlib (7):** `PySide6.QtCore (Qt, QThreadPool, QTimer)`, `PySide6.QtGui (QPixmap)`, `PySide6.QtWidgets (QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit)`, `__future__ (annotations)`, `itertools`, `pathlib (Path)`, `random`
- **Importado por (1):** `app.py`
- **Constantes de módulo:** `RAIZ` (L39)
- **Resumo de estrutura:** 1 classe(s), 0 função(ões) de topo, 1 bloco(s) `except` (1 genéricos, 0 silenciosos).

#### Mapa de Tratamento de Exceções (`try/except`)
- `L608–L611`: `Exception` *(genérico)* — contexto: `ok += 1`

#### Classe `SwapVideoPage(QWidget)` (`L42–L639`, 598 linhas, 23 métodos)
- **Descrição:** Interface dark slate para substituir a 1ª ou 2ª cena de Reels por vídeos da modelo.

##### `SwapVideoPage.__init__` (`L45–L296`, 252 linhas, CC=1) — **Alertas:** METODO_LONGO(252L)
- **Assinatura:** `def __init__(self, parent: QWidget | None = None) -> None`
- **Mutações de estado (`self.*`):** `self.pool` (L52), `self._preview_timer` (L57), `self.summary_lbl` (L75), `self.ref_list` (L105), `self.mod_list` (L126), `self.pair_mode` (L145), `self.queue_list` (L159), `self.role_banner` (L174), `self.ref_box` (L184), `self.mod_box` (L185), `self.cut_spin` (L195), `self.part_combo` (L221), `self.fit_combo` (L228), `self.dur_combo` (L235), `self.cb_keep_ref_audio` (L241), `self.cb_clean_meta` (L246), `self.cap_edit` (L251), `self.out_dir_edit` (L263), `self.anti_copy_ctrl` (L271), `self.progress` (L274)
- **Chamadas principais:** `super().__init__`, `QThreadPool.globalInstance`, `QTimer`, `self._preview_timer.setSingleShot`, `self._preview_timer.setInterval`, `self._preview_timer.timeout.connect`, `QVBoxLayout`, `outer.setContentsMargins`, `outer.setSpacing`, `QFrame`, `hdr.setFixedHeight`, `hdr.setStyleSheet`, `QHBoxLayout`, `hl.setContentsMargins`, `hl.setSpacing`, `QLabel`, `t_lbl.setStyleSheet`, `self.summary_lbl.setStyleSheet`, `hl.addWidget`, `hl.addStretch`, `outer.addWidget`, `QSplitter`
- **Sinais Qt conectados:** `self._preview_timer.timeout.connect(self._render_preview_now)` (L60), `b_add_r.clicked.connect(self._add_ref_reels)` (L108), `b_auto_r.clicked.connect(self._load_default_reels)` (L111), `b_clr_r.clicked.connect(self._clear_refs)` (L113), `b_add_m.clicked.connect(self._add_model_videos)` (L129), `b_dir_m.clicked.connect(self._add_model_folder)` (L131), `b_clr_m.clicked.connect(self._clear_models)` (L133), `b_build.clicked.connect(self._build_queue)` (L150), `self.queue_list.currentRowChanged.connect(self._select_item)` (L160), `self.cut_spin.valueChanged.connect(self._on_item_edited)` (L200), `b_det.clicked.connect(self._detect_current_cut)` (L203), `self.part_combo.currentIndexChanged.connect(self._on_item_edited)` (L224), `self.fit_combo.currentIndexChanged.connect(self._on_item_edited)` (L231), `self.dur_combo.currentIndexChanged.connect(self._on_item_edited)` (L238), `self.cb_keep_ref_audio.toggled.connect(self._on_item_edited)` (L243)
- **Concorrência / Timers:** `QThreadPool.globalInstance` (L52), `QTimer` (L57)

##### `SwapVideoPage._make_preview_box` (`L299–L314`, 16 linhas, CC=1)
- **Assinatura:** `def _make_preview_box(title: str) -> tuple[QFrame, QLabel]`
- **Chamadas principais:** `QFrame`, `box.setStyleSheet`, `QVBoxLayout`, `bl.setContentsMargins`, `bl.setSpacing`, `QLabel`, `hdr.setAlignment`, `hdr.setStyleSheet`, `img.setAlignment`, `img.setMinimumSize`, `img.setStyleSheet`, `bl.addWidget`

##### `SwapVideoPage.set_profile` (`L316–L321`, 6 linhas, CC=2)
- **Assinatura:** `def set_profile(self, prof: profiles.ModelProfile | None) -> None`
- **Mutações de estado (`self.*`):** `self.profile` (L317)
- **Chamadas principais:** `self.out_dir_edit.setText`, `str`

##### `SwapVideoPage._log` (`L323–L324`, 2 linhas, CC=1)
- **Assinatura:** `def _log(self, msg: str) -> None`
- **Chamadas principais:** `self.log_view.appendPlainText`

##### `SwapVideoPage._run_async` (`L326–L347`, 22 linhas, CC=3)
- **Assinatura:** `def _run_async(self, fn, on_done, on_error = None) -> None`
- **Chamadas principais:** `ui_common.Worker`, `self._active_workers.append`, `w.signals.done.connect`, `w.signals.failed.connect`, `self.pool.start`, `_cleanup`, `on_done`, `self._active_workers.remove`, `on_error`, `self._log`
- **Sinais Qt conectados:** `w.signals.done.connect(_ok)` (L345), `w.signals.failed.connect(_fail)` (L346)
- **Concorrência / Timers:** `ui_common.Worker` (L327), `self.pool.start` (L347)

##### `SwapVideoPage._refresh_sources` (`L349–L355`, 7 linhas, CC=3)
- **Assinatura:** `def _refresh_sources(self) -> None`
- **Chamadas principais:** `self.ref_list.clear`, `self.mod_list.clear`, `self.ref_list.addItem`, `self.mod_list.addItem`, `Path`

##### `SwapVideoPage._add_ref_reels` (`L357–L363`, 7 linhas, CC=4)
- **Assinatura:** `def _add_ref_reels(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileNames`, `self.ref_reels.extend`, `self._refresh_sources`

##### `SwapVideoPage._load_default_reels` (`L365–L379`, 15 linhas, CC=6)
- **Assinatura:** `def _load_default_reels(self) -> None`
- **Chamadas principais:** `self._refresh_sources`, `self._log`, `QMessageBox.information`, `batch_create.list_reels_audio_sources`, `self.ref_reels.append`, `Path(p).suffix.lower`, `Path`
- **Desvios condicionais:** `L370: if not found`, `L375: if f not in self.ref_reels`

##### `SwapVideoPage._clear_refs` (`L381–L383`, 3 linhas, CC=1)
- **Assinatura:** `def _clear_refs(self) -> None`
- **Chamadas principais:** `self.ref_reels.clear`, `self._refresh_sources`

##### `SwapVideoPage._add_model_videos` (`L385–L391`, 7 linhas, CC=4)
- **Assinatura:** `def _add_model_videos(self) -> None`
- **Chamadas principais:** `QFileDialog.getOpenFileNames`, `self.model_videos.extend`, `self._refresh_sources`

##### `SwapVideoPage._add_model_folder` (`L393–L398`, 6 linhas, CC=4)
- **Assinatura:** `def _add_model_folder(self) -> None`
- **Chamadas principais:** `QFileDialog.getExistingDirectory`, `video_tools.list_videos_in_dir`, `self.model_videos.extend`, `self._refresh_sources`

##### `SwapVideoPage._clear_models` (`L400–L402`, 3 linhas, CC=1)
- **Assinatura:** `def _clear_models(self) -> None`
- **Chamadas principais:** `self.model_videos.clear`, `self._refresh_sources`

##### `SwapVideoPage._build_queue` (`L404–L445`, 42 linhas, CC=10)
- **Assinatura:** `def _build_queue(self) -> None`
- **Mutações de estado (`self.*`):** `self.items` (L443)
- **Chamadas principais:** `self.pair_mode.currentData`, `self.cb_keep_ref_audio.isChecked`, `list`, `self._refresh_queue`, `self._log`, `QMessageBox.information`, `self.part_combo.currentData`, `self.fit_combo.currentData`, `self.dur_combo.currentData`, `itertools.product`, `max`, `range`, `items.append`, `random.shuffle`, `len`, `video_tools.SwapVideoItem`
- **Desvios condicionais:** `L405: if not self.ref_reels or not self.model_videos`, `L422: if mode == 'combinacoes'`, `L429: if mode == 'aleatorio'`

##### `SwapVideoPage._refresh_queue` (`L447–L464`, 18 linhas, CC=6)
- **Assinatura:** `def _refresh_queue(self) -> None`
- **Chamadas principais:** `self.queue_list.currentRow`, `self.queue_list.blockSignals`, `self.queue_list.clear`, `enumerate`, `self.summary_lbl.setText`, `QListWidgetItem`, `self.queue_list.addItem`, `len`, `self.queue_list.setCurrentRow`, `Path`
- **Desvios condicionais:** `L461: if 0 <= cur < len(self.items)`, `L463: if self.items`

##### `SwapVideoPage._select_item` (`L466–L475`, 10 linhas, CC=3)
- **Assinatura:** `def _select_item(self, row: int) -> None`
- **Mutações de estado (`self.*`):** `self.current_idx` (L467)
- **Chamadas principais:** `self._sync_inspector`, `self._detect_current_cut`, `self._preview_timer.start`, `len`

##### `SwapVideoPage._sync_inspector` (`L477–L491`, 15 linhas, CC=2)
- **Assinatura:** `def _sync_inspector(self, it: video_tools.SwapVideoItem) -> None`
- **Mutações de estado (`self.*`):** `self._syncing` (L478)
- **Chamadas principais:** `self.cut_spin.setValue`, `self.part_combo.setCurrentIndex`, `self.fit_combo.setCurrentIndex`, `self.dur_combo.setCurrentIndex`, `self.cb_keep_ref_audio.setChecked`, `self.cap_edit.setPlainText`, `max`, `bool`, `self.role_banner.setText`, `float`, `self.part_combo.findData`, `self.fit_combo.findData`, `self.dur_combo.findData`

##### `SwapVideoPage._on_item_edited` (`L493–L507`, 15 linhas, CC=7)
- **Assinatura:** `def _on_item_edited(self) -> None`
- **Chamadas principais:** `float`, `self.cb_keep_ref_audio.isChecked`, `self.cap_edit.toPlainText`, `self._preview_timer.start`, `self.cut_spin.value`, `self.part_combo.currentData`, `self.fit_combo.currentData`, `self.dur_combo.currentData`, `self.role_banner.setText`, `len`
- **Desvios condicionais:** `L494: if self._syncing or not 0 <= self.current_idx < len(self.i`, `L503: if it.replace_part == 'first'`

##### `SwapVideoPage._detect_current_cut` (`L509–L526`, 18 linhas, CC=3)
- **Assinatura:** `def _detect_current_cut(self) -> None`
- **Chamadas principais:** `self._run_async`, `video_tools.detect_scene_cut`, `float`, `self._refresh_queue`, `len`, `self._sync_inspector`, `self._preview_timer.start`, `self._log`

##### `SwapVideoPage._apply_to_all` (`L528–L541`, 14 linhas, CC=6)
- **Assinatura:** `def _apply_to_all(self) -> None`
- **Chamadas principais:** `self.cb_keep_ref_audio.isChecked`, `self._refresh_queue`, `self._log`, `self.part_combo.currentData`, `self.fit_combo.currentData`, `self.dur_combo.currentData`, `len`
- **Desvios condicionais:** `L529: if not self.items`

##### `SwapVideoPage._render_preview_now` (`L543–L563`, 21 linhas, CC=4)
- **Assinatura:** `def _render_preview_now(self) -> None`
- **Chamadas principais:** `_draw`, `max`, `core.read_frame`, `QPixmap.fromImage(ui_common.to_qimage(bgr)).scaled`, `lbl.setPixmap`, `len`, `lbl.setText`, `lbl.size`, `QPixmap`, `QPixmap.fromImage`, `ui_common.to_qimage`

##### `SwapVideoPage._pick_output_dir` (`L565–L568`, 4 linhas, CC=2)
- **Assinatura:** `def _pick_output_dir(self) -> None`
- **Chamadas principais:** `QFileDialog.getExistingDirectory`, `self.out_dir_edit.text`, `self.out_dir_edit.setText`

##### `SwapVideoPage._cancel_export` (`L570–L572`, 3 linhas, CC=1)
- **Assinatura:** `def _cancel_export(self) -> None`
- **Mutações de estado (`self.*`):** `self._cancelled` (L571)
- **Chamadas principais:** `self._log`

##### `SwapVideoPage._export_batch` (`L574–L639`, 66 linhas, CC=8)
- **Assinatura:** `def _export_batch(self) -> None`
- **Mutações de estado (`self.*`):** `self._cancelled` (L582)
- **Chamadas principais:** `Path`, `self.cb_clean_meta.isChecked`, `self.anti_copy_ctrl.get_config`, `self.btn_export.setEnabled`, `self.btn_cancel.setEnabled`, `self.progress.setValue`, `self._log`, `list`, `ui_common.Worker`, `self._active_workers.append`, `w.signals.progress.connect`, `w.signals.done.connect`, `w.signals.failed.connect`, `self.pool.start`, `QMessageBox.information`, `len`, `enumerate`, `_cleanup`, `self._refresh_queue`, `QMessageBox.warning`, `self.out_dir_edit.text().strip`, `str`
- **Desvios condicionais:** `L575: if not self.items`, `L619: if w in self._active_workers`, `L596: if self._cancelled`
- **Sinais Qt conectados:** `w.signals.progress.connect(lambda p: self.progress.setValue(int(p * 100)))` (L636), `w.signals.done.connect(_done)` (L637), `w.signals.failed.connect(_fail)` (L638)
- **Concorrência / Timers:** `ui_common.Worker` (L615), `self.pool.start` (L639)
- **Blocos try/except neste escopo:** L608 (`Exception`)

### 5.25. `tests/conftest.py` (78 linhas | 2,539 bytes)

- **Propósito do módulo:** Helpers compartilhados para gerar imagens e vídeos sintéticos nos testes.
- **Importa módulos internos (0):** Nenhum
- **Importa externos/stdlib (5):** `PIL (Image, ImageDraw, ImageFont)`, `__future__ (annotations)`, `cv2`, `numpy`, `pathlib (Path)`
- **Importado por (0):** Nenhum (ponto de entrada / folha)
- **Resumo de estrutura:** 0 classe(s), 4 função(ões) de topo, 1 bloco(s) `except` (0 genéricos, 1 silenciosos).

#### Mapa de Tratamento de Exceções (`try/except`)
- `L22–L23`: `OSError` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return ImageFont.truetype(path, size)`

#### Funções de Topo do Módulo

##### `load_bold_font` (`L11–L24`, 14 linhas, CC=3) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def load_bold_font(size: int = 56) -> ImageFont.FreeTypeFont`
- **Chamadas principais:** `ImageFont.load_default`, `ImageFont.truetype`
- **Blocos try/except neste escopo:** L22 (`OSError` [SILENCIOSO])

##### `make_colorful_bg` (`L27–L34`, 8 linhas, CC=1)
- **Assinatura:** `def make_colorful_bg(width: int = 720, height: int = 1280) -> np.ndarray`
- **Docstring:** Cria um fundo colorido suave (BGR) que lembra uma foto sem texto.
- **Chamadas principais:** `np.clip(40 + 90 * y + 40 * x, 0, 255).astype`, `np.clip(60 + 80 * (1.0 - y) + 30 * x, 0, 255).astype`, `np.clip(90 + 70 * x + 20 * y, 0, 255).astype`, `np.dstack`, `np.linspace`, `np.clip`

##### `draw_stroked_text` (`L37–L61`, 25 linhas, CC=1)
- **Assinatura:** `def draw_stroked_text(frame_bgr: np.ndarray, text: str, xy: tuple[int, int], font_size: int = 52, stroke_width: int = 3, fill: tuple[int, int, int] = (255, 255, 255), stroke_fill: tuple[int, int, int] = (0, 0, 0)) -> tuple[np.ndarray, tuple[int, int, int, int]]`
- **Docstring:** Desenha texto com contorno sobre um quadro BGR e devolve (quadro_bgr, bbox).
- **Chamadas principais:** `cv2.cvtColor`, `Image.fromarray`, `ImageDraw.Draw`, `load_bold_font`, `draw.text`, `draw.textbbox`, `np.asarray`, `int`

##### `write_synthetic_video` (`L64–L78`, 15 linhas, CC=2)
- **Assinatura:** `def write_synthetic_video(path: Path, frames: list[np.ndarray], fps: float = 20.0) -> Path`
- **Chamadas principais:** `cv2.VideoWriter_fourcc`, `cv2.VideoWriter`, `writer.isOpened`, `str`, `writer.release`, `writer.write`

### 5.26. `tests/test_anti_copy.py` (181 linhas | 7,277 bytes)

- **Propósito do módulo:** Testes unitários do motor Anti-Cópia (anti_copy.py).
- **Importa módulos internos (1):** `anti_copy`
- **Importa externos/stdlib (9):** `__future__ (annotations)`, `dataclasses`, `pathlib (Path)`, `random`, `sys`, `tempfile`, `types`, `unittest`, `unittest (mock)`
- **Importado por (0):** Nenhum (ponto de entrada / folha)
- **Resumo de estrutura:** 1 classe(s), 1 função(ões) de topo, 0 bloco(s) `except` (0 genéricos, 0 silenciosos).

#### Classe `TestAntiCopyEngine(unittest.TestCase)` (`L39–L177`, 139 linhas, 6 métodos)

##### `TestAntiCopyEngine.test_parse_silencedetect_output` (`L40–L48`, 9 linhas, CC=1)
- **Assinatura:** `def test_parse_silencedetect_output(self) -> None`
- **Chamadas principais:** `anti_copy.parse_silencedetect_output`, `self.assertEqual`

##### `TestAntiCopyEngine.test_plan_hsl_mirror_flips_and_silence_micro_cuts` (`L50–L90`, 41 linhas, CC=9) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def test_plan_hsl_mirror_flips_and_silence_micro_cuts(self) -> None`
- **Chamadas principais:** `anti_copy.AntiCopyConfig`, `anti_copy.build_anti_copy_plan`, `self.assertGreaterEqual`, `self.assertIn`, `self.assertTrue`, `self.assertFalse`, `zip`, `abs`, `len`, `any`, `self.assertLess`, `self.assertLessEqual`, `random.Random`, `compressed.append`
- **Desvios condicionais:** `L80: if not compressed or compressed[-1] != st`

##### `TestAntiCopyEngine.test_plan_fallback_micro_cuts_without_silences` (`L92–L96`, 5 linhas, CC=1)
- **Assinatura:** `def test_plan_fallback_micro_cuts_without_silences(self) -> None`
- **Chamadas principais:** `anti_copy.AntiCopyConfig`, `anti_copy.build_anti_copy_plan`, `self.assertGreaterEqual`, `len`, `random.Random`

##### `TestAntiCopyEngine.test_overlay_png_and_ffmpeg_cmd_generation` (`L98–L136`, 39 linhas, CC=2) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def test_overlay_png_and_ffmpeg_cmd_generation(self) -> None`
- **Chamadas principais:** `anti_copy.AntiCopyConfig`, `anti_copy.build_anti_copy_plan`, `tempfile.TemporaryDirectory`, `anti_copy.build_overlay_png`, `ov.read_bytes`, `self.assertTrue`, `self.assertGreater`, `anti_copy.build_anti_copy_ffmpeg_cmd`, `self.assertIn`, `random.Random`, `raw.startswith`, `len`, `Path`, `cmd.index`

##### `TestAntiCopyEngine.test_apply_anti_copy_atomic_inplace_and_clean_metadata` (`L138–L165`, 28 linhas, CC=3) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def test_apply_anti_copy_atomic_inplace_and_clean_metadata(self) -> None`
- **Chamadas principais:** `_make_fake_core`, `tempfile.TemporaryDirectory`, `vid.write_bytes`, `self.assertEqual`, `Path`, `out_arg.write_bytes`, `mock.Mock`, `mock.patch.dict`, `mock.patch.object`, `mock.patch`, `anti_copy.apply_anti_copy`, `self.assertGreaterEqual`, `list`, `vid.read_bytes`, `len`, `Path(tmp).glob`, `anti_copy.AntiCopyConfig`

##### `TestAntiCopyEngine.test_config_roundtrip_backcompat` (`L167–L177`, 11 linhas, CC=1)
- **Assinatura:** `def test_config_roundtrip_backcompat(self) -> None`
- **Chamadas principais:** `anti_copy.AntiCopyConfig.from_dict`, `self.assertFalse`, `self.assertTrue`, `self.assertEqual`, `c.to_dict`, `c2.to_dict`

#### Funções de Topo do Módulo

##### `_make_fake_core` (`L16–L36`, 21 linhas, CC=1)
- **Assinatura:** `def _make_fake_core() -> types.ModuleType`
- **Chamadas principais:** `types.ModuleType`, `VideoInfo`

### 5.27. `tests/test_cut_detection.py` (46 linhas | 1,711 bytes)

- **Propósito do módulo:** Testes de detecção de corte entre a foto inicial e o vídeo (core.detect_cut).
- **Importa módulos internos (1):** `core`
- **Importa externos/stdlib (5):** `__future__ (annotations)`, `cv2`, `numpy`, `pathlib (Path)`, `tests.conftest (make_colorful_bg, write_synthetic_video)`
- **Importado por (0):** Nenhum (ponto de entrada / folha)
- **Resumo de estrutura:** 0 classe(s), 2 função(ões) de topo, 0 bloco(s) `except` (0 genéricos, 0 silenciosos).

#### Funções de Topo do Módulo

##### `test_detect_cut_finds_transition` (`L13–L33`, 21 linhas, CC=2)
- **Assinatura:** `def test_detect_cut_finds_transition(tmp_path: Path) -> None`
- **Chamadas principais:** `make_colorful_bg`, `cv2.circle`, `range`, `write_synthetic_video`, `core.VideoInfo`, `core.detect_cut`, `np.full`, `cv2.rectangle`, `frames.append`

##### `test_detect_cut_static_video_returns_full_duration` (`L36–L46`, 11 linhas, CC=1)
- **Assinatura:** `def test_detect_cut_static_video_returns_full_duration(tmp_path: Path) -> None`
- **Chamadas principais:** `make_colorful_bg`, `write_synthetic_video`, `core.VideoInfo`, `core.detect_cut`, `abs`

### 5.28. `tests/test_emoji_rewrite.py` (121 linhas | 5,414 bytes)

- **Propósito do módulo:** Testes unitários de detecção de emojis (simples/compostos/ZWJ/tons de pele) e reescrita exclusiva sobre texto.
- **Importa módulos internos (3):** `emojis`, `gemini_helper`, `profiles`
- **Importa externos/stdlib (8):** `__future__ (annotations)`, `json`, `pathlib (Path)`, `sys`, `tempfile`, `types`, `unittest`, `unittest (mock)`
- **Importado por (0):** Nenhum (ponto de entrada / folha)
- **Resumo de estrutura:** 1 classe(s), 0 função(ões) de topo, 1 bloco(s) `except` (0 genéricos, 0 silenciosos).

#### Mapa de Tratamento de Exceções (`try/except`)
- `L14–L18`: `ModuleNotFoundError` — contexto: `import ui_common  # noqa: F401`

#### Classe `TestEmojiAndTextOnlyRewrite(unittest.TestCase)` (`L25–L117`, 93 linhas, 4 métodos)

##### `TestEmojiAndTextOnlyRewrite.test_extract_simple_compound_zwj_keycap_and_flags` (`L26–L38`, 13 linhas, CC=1)
- **Assinatura:** `def test_extract_simple_compound_zwj_keycap_and_flags(self) -> None`
- **Chamadas principais:** `emojis.extract_emoji_clusters`, `self.assertEqual`, `emojis.split_text_and_emojis`

##### `TestEmojiAndTextOnlyRewrite.test_describe_emojis_for_ai_detects_restricted_and_compound` (`L40–L47`, 8 linhas, CC=2)
- **Assinatura:** `def test_describe_emojis_for_ai_detects_restricted_and_compound(self) -> None`
- **Chamadas principais:** `emojis.describe_emojis_for_ai`, `self.assertTrue`, `self.assertFalse`, `self.assertIn`

##### `TestEmojiAndTextOnlyRewrite.test_rewrite_caption_uses_only_provided_text_and_cleans_output` (`L49–L70`, 22 linhas, CC=2)
- **Assinatura:** `def test_rewrite_caption_uses_only_provided_text_and_cleans_output(self) -> None`
- **Chamadas principais:** `profiles.ModelProfile`, `self.assertEqual`, `self.assertIn`, `self.assertNotIn`, `captured_prompts.append`, `mock.patch.object`, `gemini_helper.rewrite_caption`, `len`

##### `TestEmojiAndTextOnlyRewrite.test_rewrite_reelsproj_hooks_ignores_missing_media_and_preserves_layout` (`L72–L117`, 46 linhas, CC=2) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def test_rewrite_reelsproj_hooks_ignores_missing_media_and_preserves_layout(self) -> None`
- **Chamadas principais:** `tempfile.TemporaryDirectory`, `Path`, `src.write_text`, `gemini_helper.rewrite_reelsproj_hooks`, `self.assertEqual`, `self.assertFalse`, `json.loads`, `self.assertTrue`, `self.assertNotIn`, `json.dumps`, `dst.with_suffix(dst.suffix + '.tmp').exists`, `dst.read_text`, `dst.with_suffix`
- **Operações de I/O / Subprocesso:** `src.write_text` (L97), `dst.read_text` (L105)

### 5.29. `tests/test_emojis.py` (24 linhas | 860 bytes)

- **Propósito do módulo:** Testes de reconhecimento de emojis (emojis.match).
- **Importa módulos internos (2):** `core`, `emojis`
- **Importa externos/stdlib (2):** `__future__ (annotations)`, `pytest`
- **Importado por (0):** Nenhum (ponto de entrada / folha)
- **Constantes de módulo:** `SAMPLE_EMOJIS` (L9)
- **Resumo de estrutura:** 0 classe(s), 1 função(ões) de topo, 0 bloco(s) `except` (0 genéricos, 0 silenciosos).

#### Funções de Topo do Módulo

##### `test_emoji_match_roundtrip` (`L13–L24`, 12 linhas, CC=3)
- **Assinatura:** `def test_emoji_match_roundtrip(target: str) -> None`
- **Chamadas principais:** `pytest.mark.parametrize`, `core._emoji_font`, `emojis._render`, `emojis.match`, `pytest.skip`

### 5.30. `tests/test_ocr.py` (16 linhas | 425 bytes)

- **Propósito do módulo:** Testes de limpeza de texto do OCR (ocr._tidy).
- **Importa módulos internos (1):** `ocr`
- **Importa externos/stdlib (2):** `__future__ (annotations)`, `pytest`
- **Importado por (0):** Nenhum (ponto de entrada / folha)
- **Resumo de estrutura:** 0 classe(s), 2 função(ões) de topo, 0 bloco(s) `except` (0 genéricos, 0 silenciosos).

#### Funções de Topo do Módulo

##### `test_ocr_tidy_splits_glued_words_with_wordfreq` (`L9–L11`, 3 linhas, CC=1)
- **Assinatura:** `def test_ocr_tidy_splits_glued_words_with_wordfreq() -> None`
- **Chamadas principais:** `pytest.importorskip`, `ocr._tidy`

##### `test_ocr_tidy_accents_and_capitalization` (`L14–L16`, 3 linhas, CC=1)
- **Assinatura:** `def test_ocr_tidy_accents_and_capitalization() -> None`
- **Chamadas principais:** `ocr._tidy`

### 5.31. `tests/test_poster.py` (176 linhas | 7,950 bytes)

- **Propósito do módulo:** Testes unitários do módulo Postador em Massa (poster_queue + ig_poster_browser).
- **Importa módulos internos (2):** `ig_poster_browser`, `poster_queue`
- **Importa externos/stdlib (6):** `__future__ (annotations)`, `json`, `pathlib (Path)`, `random`, `tempfile`, `unittest`
- **Importado por (0):** Nenhum (ponto de entrada / folha)
- **Resumo de estrutura:** 2 classe(s), 0 função(ões) de topo, 0 bloco(s) `except` (0 genéricos, 0 silenciosos).

#### Classe `_FakeDriver` (`L14–L26`, 13 linhas, 2 métodos)

##### `_FakeDriver.__init__` (`L15–L18`, 4 linhas, CC=1)
- **Assinatura:** `def __init__(self, fail_times: int = 0, challenge: bool = False) -> None`
- **Mutações de estado (`self.*`):** `self.fail_times` (L16), `self.challenge` (L17)

##### `_FakeDriver.upload_reel` (`L20–L26`, 7 linhas, CC=3)
- **Assinatura:** `def upload_reel(self, video_path: str, caption: str, first_comment: str = '', status_cb = None) -> None`
- **Chamadas principais:** `self.calls.append`, `ig_poster_browser.ChallengeDetected`, `RuntimeError`

#### Classe `TestPosterModule(unittest.TestCase)` (`L29–L172`, 144 linhas, 6 métodos)

##### `TestPosterModule.test_queue_crud_and_persistence` (`L30–L46`, 17 linhas, CC=2)
- **Assinatura:** `def test_queue_crud_and_persistence(self) -> None`
- **Chamadas principais:** `tempfile.TemporaryDirectory`, `poster_queue.PostQueue`, `q.add_videos`, `self.assertEqual`, `q.move_down`, `self.assertTrue`, `q.duplicate`, `q.save`, `poster_queue.PostQueue.load`, `Path`, `len`, `q.items[0].video_path.endswith`
- **Concorrência / Timers:** `poster_queue.PostQueue` (L33), `poster_queue.PostQueue.load` (L43)

##### `TestPosterModule.test_import_from_reelsproj` (`L48–L66`, 19 linhas, CC=2)
- **Assinatura:** `def test_import_from_reelsproj(self) -> None`
- **Chamadas principais:** `tempfile.TemporaryDirectory`, `Path`, `out_dir.mkdir`, `(out_dir / 'reel_lote_001.mp4').write_bytes`, `proj.write_text`, `poster_queue.PostQueue`, `q.import_from_reelsproj`, `self.assertEqual`, `self.assertTrue`, `json.dumps`, `len`, `added[0].video_path.endswith`
- **Operações de I/O / Subprocesso:** `out_dir.mkdir` (L52), `proj.write_text` (L55)
- **Concorrência / Timers:** `poster_queue.PostQueue` (L62)

##### `TestPosterModule.test_scheduler_interval_and_jitter` (`L68–L75`, 8 linhas, CC=1)
- **Assinatura:** `def test_scheduler_interval_and_jitter(self) -> None`
- **Chamadas principais:** `poster_queue.SchedulerConfig`, `poster_queue.PostQueue`, `random.Random`, `q.schedule_next_item`, `self.assertIsNotNone`, `self.assertTrue`, `bool`, `poster_queue.QueueItem`
- **Concorrência / Timers:** `poster_queue.PostQueue` (L70), `poster_queue.QueueItem` (L70)

##### `TestPosterModule.test_detect_challenge_and_retries` (`L77–L97`, 21 linhas, CC=3)
- **Assinatura:** `def test_detect_challenge_and_retries(self) -> None`
- **Chamadas principais:** `self.assertIsNotNone`, `self.assertIsNone`, `ig_poster_browser.detect_challenge`, `tempfile.TemporaryDirectory`, `vid.write_bytes`, `poster_queue.QueueItem`, `poster_queue.SchedulerConfig`, `_FakeDriver`, `ig_poster_browser.publish_with_retries`, `self.assertEqual`, `Path`, `len`, `self.assertRaises`, `str`
- **Concorrência / Timers:** `poster_queue.QueueItem` (L85)

##### `TestPosterModule.test_apply_comment_and_overdue` (`L99–L126`, 28 linhas, CC=1) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def test_apply_comment_and_overdue(self) -> None`
- **Chamadas principais:** `poster_queue.SchedulerConfig`, `poster_queue.PostQueue`, `q.apply_comment_to_all`, `self.assertEqual`, `q.is_overdue_for_post`, `self.assertTrue`, `self.assertGreaterEqual`, `q2.is_overdue_for_post`, `self.assertFalse`, `q2.schedule_next_item`, `self.assertLessEqual`, `(datetime.now() - timedelta(minutes=40)).isoformat`, `random.Random`, `poster_queue.QueueItem`, `(datetime.now() - timedelta(minutes=100)).isoformat`, `datetime.now`, `timedelta`
- **Concorrência / Timers:** `poster_queue.PostQueue` (L103), `poster_queue.PostQueue` (L117), `poster_queue.QueueItem` (L105), `poster_queue.QueueItem` (L106), `poster_queue.QueueItem` (L118)

##### `TestPosterModule.test_multi_account_distribution_and_migration` (`L128–L172`, 45 linhas, CC=9) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def test_multi_account_distribution_and_migration(self) -> None`
- **Chamadas principais:** `tempfile.TemporaryDirectory`, `Path`, `profiles.create_profile`, `legacy.mkdir`, `(legacy / 'cookies.txt').write_text`, `profiles.migrate_legacy_ig_browser`, `self.assertTrue`, `self.assertFalse`, `poster_queue.PostQueue`, `q.add_account`, `q.add_videos`, `q.distribute_pending`, `sum`, `self.assertEqual`, `q.claim_next_for_account`, `self.assertIsNotNone`, `q.set_account_status`, `q.release_claim`, `q.save`, `poster_queue.PostQueue.load`, `(migrated / 'cookies.txt').exists`, `legacy.exists`
- **Operações de I/O / Subprocesso:** `legacy.mkdir` (L135), `(legacy / 'cookies.txt').write_text` (L136)
- **Concorrência / Timers:** `poster_queue.PostQueue` (L142), `poster_queue.PostQueue.load` (L170)

### 5.32. `tests/test_projeto.py` (165 linhas | 6,085 bytes)

- **Propósito do módulo:** Testes de serialização de projetos (.reelsproj).
- **Importa módulos internos (1):** `core`
- **Importa externos/stdlib (3):** `__future__ (annotations)`, `pathlib (Path)`, `pytest`
- **Importado por (0):** Nenhum (ponto de entrada / folha)
- **Resumo de estrutura:** 0 classe(s), 4 função(ões) de topo, 0 bloco(s) `except` (0 genéricos, 0 silenciosos).

#### Funções de Topo do Módulo

##### `test_projeto_save_and_load_roundtrip` (`L13–L66`, 54 linhas, CC=1) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def test_projeto_save_and_load_roundtrip(tmp_path: Path) -> None`
- **Chamadas principais:** `(tmp_path / 'reels' / 'reel01.mp4').resolve`, `(tmp_path / 'fotos' / 'foto01.jpg').resolve`, `proj_path.parent.mkdir`, `core.TextSettings`, `core.Job`, `projeto.salvar`, `projeto.carregar`, `len`, `Path`, `pytest.approx`, `str`
- **Operações de I/O / Subprocesso:** `proj_path.parent.mkdir` (L17)

##### `test_projeto_invalid_format_raises` (`L69–L73`, 5 linhas, CC=2)
- **Assinatura:** `def test_projeto_invalid_format_raises(tmp_path: Path) -> None`
- **Chamadas principais:** `bad.write_text`, `pytest.raises`, `projeto.carregar`
- **Operações de I/O / Subprocesso:** `bad.write_text` (L71)

##### `test_font_scale_shrinks_rewrite_layer_and_persists` (`L76–L93`, 18 linhas, CC=2)
- **Assinatura:** `def test_font_scale_shrinks_rewrite_layer_and_persists(tmp_path: Path) -> None`
- **Chamadas principais:** `core.TextSettings`, `core.render_rewrite_layer`, `(layer_full[:, :, 3] > 20).nonzero`, `(layer_small[:, :, 3] > 20).nonzero`, `projeto.salvar`, `projeto.carregar`, `pytest.approx`, `xs_small.max`, `xs_small.min`, `ys_small.max`, `ys_small.min`, `core.Job`, `xs_full.max`, `xs_full.min`, `ys_full.max`, `ys_full.min`, `str`

##### `test_processar_ganchos_reelsproj_preserves_layout_and_sanitizes` (`L96–L165`, 70 linhas, CC=2) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def test_processar_ganchos_reelsproj_preserves_layout_and_sanitizes(tmp_path: Path) -> None`
- **Chamadas principais:** `src.write_text`, `projeto.processar_ganchos_reelsproj`, `json.loads`, `json.dumps`, `dst.with_suffix(dst.suffix + '.tmp').exists`, `dst.read_text`, `projeto.has_leetspeak_or_spam`, `dst.with_suffix`
- **Operações de I/O / Subprocesso:** `src.write_text` (L138), `dst.read_text` (L150)

### 5.33. `tests/test_text_detection.py` (74 linhas | 2,547 bytes)

- **Propósito do módulo:** Testes de detecção de caixas de frase e máscara de letras (core.py).
- **Importa módulos internos (1):** `core`
- **Importa externos/stdlib (5):** `PIL (Image, ImageDraw)`, `__future__ (annotations)`, `cv2`, `numpy`, `tests.conftest (draw_stroked_text, load_bold_font, make_colorful_bg)`
- **Importado por (0):** Nenhum (ponto de entrada / folha)
- **Resumo de estrutura:** 0 classe(s), 4 função(ões) de topo, 0 bloco(s) `except` (0 genéricos, 0 silenciosos).

#### Funções de Topo do Módulo

##### `test_auto_text_boxes_detects_stroked_phrase` (`L12–L27`, 16 linhas, CC=3)
- **Assinatura:** `def test_auto_text_boxes_detects_stroked_phrase() -> None`
- **Chamadas principais:** `make_colorful_bg`, `draw_stroked_text`, `core.auto_text_boxes`, `len`

##### `test_auto_text_boxes_empty_background` (`L30–L32`, 3 linhas, CC=1)
- **Assinatura:** `def test_auto_text_boxes_empty_background() -> None`
- **Chamadas principais:** `make_colorful_bg`, `core.auto_text_boxes`

##### `test_auto_text_boxes_ignores_white_shirt` (`L35–L39`, 5 linhas, CC=1)
- **Assinatura:** `def test_auto_text_boxes_ignores_white_shirt() -> None`
- **Chamadas principais:** `make_colorful_bg`, `cv2.rectangle`, `core.auto_text_boxes`

##### `test_box_alpha_covers_letters_without_leaking` (`L42–L74`, 33 linhas, CC=1) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def test_box_alpha_covers_letters_without_leaking() -> None`
- **Chamadas principais:** `make_colorful_bg`, `load_bold_font`, `Image.new`, `ImageDraw.Draw(mask_im).text`, `ImageDraw.Draw(stroke_im).text`, `draw_stroked_text`, `core._box_alpha`, `float`, `np.asarray`, `covered[letter_mask].mean`, `covered[outside_mask].mean`, `ImageDraw.Draw`

### 5.34. `tests/test_v2.py` (54 linhas | 2,102 bytes)

- **Propósito do módulo:** Testes dos novos módulos: profiles, photo_editor, ig_skills e batch_create.
- **Importa módulos internos (4):** `batch_create`, `ig_skills`, `photo_editor`, `profiles`
- **Importa externos/stdlib (5):** `__future__ (annotations)`, `numpy`, `pathlib (Path)`, `tempfile`, `unittest`
- **Importado por (0):** Nenhum (ponto de entrada / folha)
- **Resumo de estrutura:** 1 classe(s), 0 função(ões) de topo, 0 bloco(s) `except` (0 genéricos, 0 silenciosos).

#### Classe `TestV2Modules(unittest.TestCase)` (`L16–L50`, 35 linhas, 4 métodos)

##### `TestV2Modules.test_profiles_crud` (`L17–L25`, 9 linhas, CC=2)
- **Assinatura:** `def test_profiles_crud(self) -> None`
- **Chamadas principais:** `tempfile.TemporaryDirectory`, `Path`, `profiles.create_profile`, `self.assertEqual`, `profiles.load_profile`, `len`, `profiles.list_profiles`

##### `TestV2Modules.test_photo_adjustments_shape` (`L27–L33`, 7 linhas, CC=1)
- **Assinatura:** `def test_photo_adjustments_shape(self) -> None`
- **Chamadas principais:** `np.full`, `photo_editor.PhotoAdjustments`, `photo_editor.apply_photo_adjustments`, `self.assertEqual`

##### `TestV2Modules.test_ig_skills_humanize_and_score` (`L35–L41`, 7 linhas, CC=1)
- **Assinatura:** `def test_ig_skills_humanize_and_score(self) -> None`
- **Chamadas principais:** `ig_skills.humanize_text`, `self.assertNotIn`, `ig_skills.score_hook`, `self.assertGreaterEqual`

##### `TestV2Modules.test_batch_pair_and_captions` (`L43–L50`, 8 linhas, CC=2)
- **Assinatura:** `def test_batch_pair_and_captions(self) -> None`
- **Chamadas principais:** `tempfile.TemporaryDirectory`, `p.write_text`, `batch_create.load_captions_file`, `self.assertEqual`, `batch_create.pair_batch_items`, `Path`, `len`
- **Operações de I/O / Subprocesso:** `p.write_text` (L46)

### 5.35. `tests/test_video_and_flow.py` (461 linhas | 19,990 bytes)

- **Propósito do módulo:** Testes unitários da Etapa 1: ModelProfile (folha/3x4), flow_queue e video_tools.
- **Importa módulos internos (3):** `flow_queue`, `profiles`, `video_tools`
- **Importa externos/stdlib (10):** `__future__ (annotations)`, `dataclasses`, `json`, `pathlib (Path)`, `random`, `sys`, `tempfile`, `types`, `unittest`, `unittest (mock)`
- **Importado por (0):** Nenhum (ponto de entrada / folha)
- **Resumo de estrutura:** 1 classe(s), 1 função(ões) de topo, 1 bloco(s) `except` (0 genéricos, 1 silenciosos).

#### Mapa de Tratamento de Exceções (`try/except`)
- `L23–L24`: `ModuleNotFoundError` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `return`

#### Classe `TestEtapa1VideoAndFlow(unittest.TestCase)` (`L56–L457`, 402 linhas, 5 métodos)

##### `TestEtapa1VideoAndFlow.test_profile_identity_photos_and_backcompat` (`L57–L84`, 28 linhas, CC=2) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def test_profile_identity_photos_and_backcompat(self) -> None`
- **Chamadas principais:** `tempfile.TemporaryDirectory`, `Path`, `legacy_dir.mkdir`, `(legacy_dir / 'perfil.json').write_text`, `profiles.load_profile`, `self.assertEqual`, `sheet_src.write_bytes`, `p34_src.write_bytes`, `profiles.set_identity_photo`, `self.assertTrue`, `json.dumps`, `loaded.get_flow_session_dir`, `Path(saved_sheet).exists`, `Path(saved_3x4).exists`
- **Operações de I/O / Subprocesso:** `legacy_dir.mkdir` (L62), `(legacy_dir / 'perfil.json').write_text` (L63)

##### `TestEtapa1VideoAndFlow.test_flow_queue_crud_claims_and_atomic_persistence` (`L86–L121`, 36 linhas, CC=2) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def test_flow_queue_crud_claims_and_atomic_persistence(self) -> None`
- **Chamadas principais:** `tempfile.TemporaryDirectory`, `flow_queue.FlowQueue`, `q.add_references`, `self.assertEqual`, `q.apply_prompt_to_all`, `q.claim_next`, `self.assertIsNotNone`, `self.assertTrue`, `self.assertFalse`, `q.save`, `flow_queue.FlowQueue.load`, `loaded.claim_next`, `loaded.release_claim`, `loaded.compute_delay_seconds`, `Path`, `len`, `bool`, `q.remove`, `q_path.with_suffix('.json.tmp').exists`, `random.Random`, `q_path.with_suffix`
- **Concorrência / Timers:** `flow_queue.FlowQueue` (L89), `flow_queue.FlowQueue.load` (L107)

##### `TestEtapa1VideoAndFlow.test_video_tools_scene_split_and_swap_cmds` (`L123–L200`, 78 linhas, CC=3) — **Alertas:** SEM_DOCSTRING
- **Assinatura:** `def test_video_tools_scene_split_and_swap_cmds(self) -> None`
- **Chamadas principais:** `_install_fake_core_if_needed`, `video_tools.build_extract_scene_cmd`, `self.assertIn`, `video_tools.build_swap_video_cmd`, `self.assertNotIn`, `tempfile.TemporaryDirectory`, `Path`, `v1.write_bytes`, `v2.write_bytes`, `mock.Mock`, `cmd_swap_1.index`, `cmd_swap_2.index`, `mock.patch`, `video_tools.split_scenes_batch`, `self.assertEqual`, `self.assertTrue`, `video_tools.SwapVideoItem`, `video_tools.render_swap_video`, `video_tools.SceneSplitItem`, `items[0].out_second_path.endswith`, `items[0].out_first_path.endswith`, `str`

##### `TestEtapa1VideoAndFlow.test_flow_browser_blockers_ingredients_and_retries` (`L202–L304`, 103 linhas, CC=8) — **Alertas:** METODO_LONGO(103L), SEM_DOCSTRING
- **Assinatura:** `def test_flow_browser_blockers_ingredients_and_retries(self) -> None`
- **Mutações de estado (`self.*`):** `self.fail_times` (L245), `self.exc_cls` (L246), `self.calls` (L247), `self.last_kwargs` (L248)
- **Chamadas principais:** `flow_browser.detect_flow_blocker`, `self.assertEqual`, `self.assertTrue`, `self.assertIsNone`, `bool`, `tempfile.TemporaryDirectory`, `Path`, `flow_browser.collect_ingredients`, `flow_queue.FlowConfig`, `legacy_q.write_text`, `flow_queue.FlowQueue.load`, `flow_queue.FlowJobItem`, `f.write_bytes`, `str`, `self.assertRaises`, `json.dumps`, `mock.patch`, `_FakeFlowDriver`, `flow_browser.generate_with_retries`, `dict`, `len`, `self.exc_cls`
- **Desvios condicionais:** `L253: if self.exc_cls is not None`, `L255: if self.fail_times > 0`
- **Operações de I/O / Subprocesso:** `legacy_q.write_text` (L271)
- **Concorrência / Timers:** `flow_queue.FlowQueue.load` (L275)

##### `TestEtapa1VideoAndFlow.test_flow_sop_resilience_identity_policy_fallback_and_kit` (`L306–L457`, 152 linhas, CC=9) — **Alertas:** METODO_LONGO(152L), SEM_DOCSTRING
- **Assinatura:** `def test_flow_sop_resilience_identity_policy_fallback_and_kit(self) -> None`
- **Mutações de estado (`self.*`):** `self.models_seen` (L365), `self.prompts_seen` (L366), `self.prompts` (L401), `self.calls` (L432), `self.reloaded` (L433)
- **Chamadas principais:** `flow_browser.detect_flow_blocker`, `self.assertEqual`, `self.assertTrue`, `flow_queue.build_identity_prompt`, `self.assertIn`, `flow_queue.apply_policy_tweak`, `self.assertNotEqual`, `bool`, `tempfile.TemporaryDirectory`, `Path`, `flow_browser.collect_ingredients`, `profiles.create_profile`, `profiles.save_profile`, `profiles.load_profile`, `flow_queue.FlowConfig`, `flow_queue.FlowJobItem`, `_FallbackDriver`, `flow_browser.generate_with_retries`, `(base / 'kit' / 'prompts_kit.txt').read_text`, `_AlwaysRefusedDriver`, `prof.get_flow_failures_path`, `json.loads`
- **Desvios condicionais:** `L371: if kwargs.get('model_name') == 'Nano Banana 3'`, `L440: if self.calls == 1`
- **Operações de I/O / Subprocesso:** `(base / 'kit' / 'prompts_kit.txt').read_text` (L394), `fail_json.read_text` (L425), `out_f.parent.mkdir` (L374)

#### Funções de Topo do Módulo

##### `_install_fake_core_if_needed` (`L19–L53`, 35 linhas, CC=2) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def _install_fake_core_if_needed() -> None`
- **Chamadas principais:** `types.ModuleType`, `VideoInfo`
- **Blocos try/except neste escopo:** L23 (`ModuleNotFoundError` [SILENCIOSO])

### 5.36. `ui_common.py` (467 linhas | 11,360 bytes)

- **Propósito do módulo:** Componentes, tema e utilitários compartilhados pelas telas do Editor de Reels.
- **Importa módulos internos (1):** `core`
- **Importa externos/stdlib (11):** `PySide6.QtCore (QObject, QRunnable, Qt, Signal)`, `PySide6.QtGui (QIcon, QImage, QPixmap)`, `PySide6.QtWidgets (QFrame, QHBoxLayout, QLabel, QSlider, QVBoxLayout, QWidget)`, `__future__ (annotations)`, `cv2`, `json`, `numpy`, `os`, `pathlib (Path)`, `traceback`, `typing (Any, Callable)`
- **Importado por (11):** `ai_config_ui.py`, `anti_copy_ui.py`, `app.py`, `batch_ui.py`, `flow_ui.py`, `gemini_helper.py`, `poster_ui.py`, `profile_dialog.py`, `scene_splitter_ui.py`, `swap_video_ui.py`, `tests/test_emoji_rewrite.py`
- **Constantes de módulo:** `APP_NAME` (L18), `PROJECT_DIR` (L19), `CONFIG_PATH` (L20), `BG` (L35), `SURF` (L36), `SURF2` (L37), `BORDER` (L38), `VIEWER` (L39), `TEXT` (L40), `MUTED` (L41), `FAINT` (L42), `ACCENT` (L43), `ACCENT_HOVER` (L44), `ACCENT_PRESSED` (L45), `YELLOW` (L46), `LIME` (L47), `RED` (L48), `PINK` (L49), `STYLESHEET` (L51)
- **Resumo de estrutura:** 3 classe(s), 7 função(ões) de topo, 3 bloco(s) `except` (3 genéricos, 2 silenciosos).
- **Diagnóstico do arquivo:** 2 `except` silencioso(s) (L338, L347): adicionar logging estruturado ou tratamento específico.

#### Mapa de Tratamento de Exceções (`try/except`)
- `L338–L339`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `cfg["watermark"].update(wm)`
- `L347–L348`: `Exception` **[SILENCIOSO - RISCO DE MASCARAR BUG]** — contexto: `CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")`
- `L380–L382`: `Exception` *(genérico)* — contexto: `self.signals.done.emit(res)`

#### Classe `Signals(QObject)` (`L362–L365`, 4 linhas, 0 métodos)

#### Classe `Worker(QRunnable)` (`L368–L382`, 15 linhas, 2 métodos)

##### `Worker.__init__` (`L369–L374`, 6 linhas, CC=1)
- **Assinatura:** `def __init__(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> None`
- **Mutações de estado (`self.*`):** `self.fn` (L371), `self.args` (L372), `self.kwargs` (L373), `self.signals` (L374)
- **Chamadas principais:** `super().__init__`, `Signals`, `super`

##### `Worker.run` (`L376–L382`, 7 linhas, CC=2)
- **Assinatura:** `def run(self) -> None`
- **Chamadas principais:** `self.fn`, `self.signals.done.emit`, `traceback.print_exc`, `self.signals.failed.emit`, `str`
- **Blocos try/except neste escopo:** L380 (`Exception`)

#### Classe `SliderRow(QWidget)` (`L416–L467`, 52 linhas, 4 métodos)
- **Descrição:** Rótulo + valor ao vivo + slider com escala configurável.

##### `SliderRow.__init__` (`L419–L457`, 39 linhas, CC=2)
- **Assinatura:** `def __init__(self, label: str, minimum: float, maximum: float, value: float, step: float = 1.0, fmt: str = '{:.0f}', tooltip: str = '', parent: QWidget | None = None) -> None`
- **Mutações de estado (`self.*`):** `self.step` (L431), `self.fmt` (L432), `self.val` (L441), `self.s` (L450)
- **Chamadas principais:** `super().__init__`, `QVBoxLayout`, `lay.setContentsMargins`, `lay.setSpacing`, `QHBoxLayout`, `QLabel`, `lbl.setObjectName`, `self.val.setObjectName`, `self.val.setMinimumWidth`, `self.val.setAlignment`, `top.addWidget`, `top.addStretch`, `lay.addLayout`, `QSlider`, `self.s.setRange`, `self.s.setValue`, `self.s.valueChanged.connect`, `lay.addWidget`, `self._upd`, `int`, `self.setToolTip`, `super`
- **Desvios condicionais:** `L454: if tooltip`
- **Sinais Qt conectados:** `self.s.valueChanged.connect(self._upd)` (L453)

##### `SliderRow._upd` (`L459–L460`, 2 linhas, CC=1)
- **Assinatura:** `def _upd(self) -> None`
- **Chamadas principais:** `self.val.setText`, `self.fmt.format`, `self.value`

##### `SliderRow.value` (`L462–L463`, 2 linhas, CC=1)
- **Assinatura:** `def value(self) -> float`
- **Chamadas principais:** `round`, `self.s.value`

##### `SliderRow.setValue` (`L465–L467`, 3 linhas, CC=1)
- **Assinatura:** `def setValue(self, v: float) -> None`
- **Chamadas principais:** `self.s.setValue`, `self._upd`, `int`, `round`

#### Funções de Topo do Módulo

##### `load_config` (`L328–L340`, 13 linhas, CC=7) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def load_config() -> dict[str, Any]`
- **Chamadas principais:** `json.loads`, `json.dumps`, `CONFIG_PATH.exists`, `isinstance`, `CONFIG_PATH.read_text`, `loaded.get`, `cfg.update`, `cfg['watermark'].update`, `loaded.items`
- **Desvios condicionais:** `L331: if CONFIG_PATH.exists()`, `L333: if isinstance(loaded, dict)`, `L336: if isinstance(wm, dict)`
- **Operações de I/O / Subprocesso:** `CONFIG_PATH.read_text` (L332)
- **Blocos try/except neste escopo:** L338 (`Exception` [SILENCIOSO])

##### `save_config` (`L343–L348`, 6 linhas, CC=2) — **Alertas:** EXCEPT_SILENCIOSO(1)
- **Assinatura:** `def save_config(cfg: dict[str, Any]) -> None`
- **Chamadas principais:** `CONFIG_PATH.parent.mkdir`, `CONFIG_PATH.write_text`, `json.dumps`
- **Operações de I/O / Subprocesso:** `CONFIG_PATH.parent.mkdir` (L345), `CONFIG_PATH.write_text` (L346)
- **Blocos try/except neste escopo:** L347 (`Exception` [SILENCIOSO])

##### `to_qimage` (`L351–L354`, 4 linhas, CC=1)
- **Assinatura:** `def to_qimage(bgr: np.ndarray) -> QImage`
- **Chamadas principais:** `cv2.cvtColor`, `QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy`, `QImage`

##### `thumb_icon` (`L357–L359`, 3 linhas, CC=1)
- **Assinatura:** `def thumb_icon(bgr: np.ndarray, w: int = 44, h: int = 62) -> QIcon`
- **Chamadas principais:** `core.fit_photo`, `QIcon`, `QPixmap.fromImage`, `to_qimage`

##### `badge` (`L385–L392`, 8 linhas, CC=2)
- **Assinatura:** `def badge(text: str, kind: str = 'neutral') -> QLabel`
- **Docstring:** Selo arredondado colorido (ex.: 'Pronto', 'Processando...', '92/100'). kind: "ok" (verde), "warn" (amarelo), "bad" (vermelho) ou "neutral" (cinza).
- **Chamadas principais:** `QLabel`, `lbl.setObjectName`

##### `score_badge_kind` (`L395–L401`, 7 linhas, CC=3)
- **Assinatura:** `def score_badge_kind(score: int, good: int = 70, ok: int = 40) -> str`
- **Docstring:** Decide a cor do selo a partir de uma pontuação 0-100 (mais alto = melhor).

##### `card` (`L404–L413`, 10 linhas, CC=1)
- **Assinatura:** `def card(title: str) -> tuple[QFrame, QVBoxLayout]`
- **Chamadas principais:** `QFrame`, `frame.setObjectName`, `QVBoxLayout`, `lay.setContentsMargins`, `lay.setSpacing`, `QLabel`, `lbl.setObjectName`, `lay.addWidget`

### 5.37. `video_tools.py` (481 linhas | 17,230 bytes)

- **Propósito do módulo:** Motor de Separador de Cena (vídeos de 2 tempos) e Trocar Vídeo em lote. - Separador de Cena: detecta o corte automático via `core.detect_cut` e exporta a 2ª cena (e opcionalmente a 1ª cena) com precisão de frame e limpeza de metadados. - Trocar Vídeo: substitui a 1ª cena (antes do corte) ou a 2ª cena (depois do corte) 
- **Importa módulos internos (0):** Nenhum
- **Importa externos/stdlib (8):** `__future__ (annotations)`, `dataclasses (dataclass)`, `os`, `pathlib (Path)`, `shutil`, `subprocess`, `tempfile`, `typing (Callable)`
- **Importado por (3):** `scene_splitter_ui.py`, `swap_video_ui.py`, `tests/test_video_and_flow.py`
- **Constantes de módulo:** `NO_WINDOW` (L19), `VIDEO_EXTS` (L20)
- **Resumo de estrutura:** 2 classe(s), 9 função(ões) de topo, 1 bloco(s) `except` (1 genéricos, 0 silenciosos).

#### Mapa de Tratamento de Exceções (`try/except`)
- `L280–L283`: `Exception` *(genérico)* — contexto: `ok += 1`

#### Classe `SceneSplitItem` (`L24–L31`, 8 linhas, 0 métodos)

#### Classe `SwapVideoItem` (`L35–L46`, 12 linhas, 0 métodos)

#### Funções de Topo do Módulo

##### `list_videos_in_dir` (`L49–L56`, 8 linhas, CC=6)
- **Assinatura:** `def list_videos_in_dir(folder: str | Path) -> list[str]`
- **Chamadas principais:** `Path`, `sorted`, `p.exists`, `p.is_dir`, `str`, `p.rglob`, `f.is_file`, `f.suffix.lower`
- **Desvios condicionais:** `L51: if not p.exists() or not p.is_dir()`

##### `_ensure_ffmpeg` (`L59–L64`, 6 linhas, CC=3)
- **Assinatura:** `def _ensure_ffmpeg() -> tuple[str, list[str]]`
- **Chamadas principais:** `RuntimeError`, `core.encode_args`, `shutil.which`, `Path(core.FFMPEG).is_file`, `Path`
- **Operações de I/O / Subprocesso:** `shutil.which` (L62)

##### `detect_scene_cut` (`L67–L76`, 10 linhas, CC=2)
- **Assinatura:** `def detect_scene_cut(video_path: str | Path) -> tuple[float, object]`
- **Docstring:** Retorna (cut_seconds, VideoInfo) para um vídeo de 2 tempos.
- **Chamadas principais:** `Path`, `core.probe`, `core.detect_cut`, `p.exists`, `FileNotFoundError`, `float`

##### `build_fit_filter` (`L79–L94`, 16 linhas, CC=3)
- **Assinatura:** `def build_fit_filter(width: int, height: int, fps: float, fit: str = 'cover') -> str`
- **Docstring:** Filtro ffmpeg para ajustar qualquer vídeo de entrada ao quadro destino (ex.: 1080x1920).
- **Chamadas principais:** `max`, `float`, `int`

##### `build_extract_scene_cmd` (`L97–L125`, 29 linhas, CC=8)
- **Assinatura:** `def build_extract_scene_cmd(video_path: str | Path, start: float, end: float | None, out_path: str | Path, *, keep_audio: bool = True, clean: bool = True, ffmpeg_bin: str | None = None, encode_args: list[str] | None = None) -> list[str]`
- **Docstring:** Monta comando ffmpeg com corte preciso de frame (re-encode limpo).
- **Chamadas principais:** `max`, `float`, `str`, `core.encode_args`
- **Desvios condicionais:** `L109: if ffmpeg_bin is None or encode_args is None`, `L117: if end is not None and float(end) > st + 0.05`, `L120: if keep_audio`

##### `split_second_scene` (`L128–L237`, 110 linhas, CC=29) — **Alertas:** METODO_LONGO(110L), ALTA_COMPLEXIDADE(CC=29)
- **Assinatura:** `def split_second_scene(video_path: str | Path, out_dir: str | Path, *, cut: float | None = None, export_first: bool = False, keep_audio: bool = True, clean: bool = True, anti_copy_cfg = None, cancel_cb: Callable[[], bool] | None = None) -> tuple[Path, Path | None, float]`
- **Docstring:** Separa e exporta a 2ª cena (e opcionalmente a 1ª cena) de um vídeo de 2 tempos. Retorna `(caminho_cena2, caminho_cena1_ou_None, cut_usado)`.
- **Chamadas principais:** `Path`, `core.probe`, `float`, `max`, `out_root.mkdir`, `core.encode_args`, `build_extract_scene_cmd`, `subprocess.run`, `src.exists`, `FileNotFoundError`, `cancel_cb`, `core.Cancelled`, `RuntimeError`, `min`, `hasattr`, `core.is_hw_encoder`, `core.exiftool_clean`, `anti_copy.apply_anti_copy`, `core.detect_cut`, `core.sw_encode_args`, `res2.stderr.strip`, `res1.stderr.strip`
- **Desvios condicionais:** `L146: if not src.exists()`, `L149: if cancel_cb and cancel_cb()`, `L156: if dur <= 0.2`, `L158: if cut_val >= dur - 0.15`, `L181: if res2.returncode != 0 and hasattr(core, 'is_hw_encoder')`, `L193: if res2.returncode != 0`, `L195: if clean`, `L197: if anti_copy_cfg is not None and anti_copy_cfg.enabled`, `L202: if out_first is not None`, `L203: if cancel_cb and cancel_cb()`
- **Operações de I/O / Subprocesso:** `out_root.mkdir` (L165), `subprocess.run` (L180), `subprocess.run` (L192), `subprocess.run` (L215), `subprocess.run` (L227)

##### `split_scenes_batch` (`L240–L287`, 48 linhas, CC=10)
- **Assinatura:** `def split_scenes_batch(items: list[SceneSplitItem], out_dir: str | Path, *, export_first: bool = False, keep_audio: bool = True, clean: bool = True, anti_copy_cfg = None, progress_cb: Callable[[float], None] | None = None, cancel_cb: Callable[[], bool] | None = None) -> dict`
- **Docstring:** Processa uma lista de vídeos separando a 2ª cena de cada um em lote.
- **Chamadas principais:** `len`, `enumerate`, `cancel_cb`, `split_second_scene`, `str`, `outputs.append`, `progress_cb`
- **Desvios condicionais:** `L258: if cancel_cb and cancel_cb()`, `L284: if progress_cb and total > 0`, `L277: if p1`
- **Blocos try/except neste escopo:** L280 (`Exception`)

##### `build_swap_video_cmd` (`L290–L372`, 83 linhas, CC=19) — **Alertas:** METODO_LONGO(83L), ALTA_COMPLEXIDADE(CC=19)
- **Assinatura:** `def build_swap_video_cmd(ref_reel: str | Path, model_video: str | Path, out_path: str | Path, *, width: int, height: int, fps: float, ref_duration: float, model_duration: float, cut: float, replace_part: str = 'first', fit: str = 'cover', keep_ref_audio: bool = True, ref_has_audio: bool = True, duration_mode: str = 'match_ref', overlay_png: str | Path | None = None, clean: bool = True, ffmpeg_bin: str | None = None, encode_args: list[str] | None = None) -> list[str]`
- **Docstring:** Constrói o comando `ffmpeg` completo para o modo Trocar Vídeo (1ª ou 2ª cena).
- **Chamadas principais:** `max`, `build_fit_filter`, `bool`, `float`, `min`, `str`, `core.encode_args`
- **Desvios condicionais:** `L312: if ffmpeg_bin is None or encode_args is None`, `L327: if part == 'first'`, `L336: if needs_loop`, `L340: if part == 'first'`, `L358: if overlay_png is not None`, `L365: if keep_ref_audio and ref_has_audio`, `L341: if full_ref`, `L367: if not keep_ref_audio`

##### `render_swap_video` (`L375–L481`, 107 linhas, CC=23) — **Alertas:** METODO_LONGO(107L), ALTA_COMPLEXIDADE(CC=23)
- **Assinatura:** `def render_swap_video(item: SwapVideoItem, out_path: str | Path, *, clean: bool = True, anti_copy_cfg = None, progress_cb: Callable[[float], None] | None = None, cancel_cb: Callable[[], bool] | None = None) -> Path`
- **Docstring:** Renderiza um item do modo Trocar Vídeo (substituindo 1ª ou 2ª cena).
- **Chamadas principais:** `Path`, `core.probe`, `out_p.parent.mkdir`, `ref_p.exists`, `FileNotFoundError`, `mod_p.exists`, `cancel_cb`, `core.Cancelled`, `float`, `hasattr`, `core.sanitize_fps`, `tempfile.mkdtemp`, `(item.caption or '').strip`, `core.encode_args`, `build_swap_video_cmd`, `subprocess.run`, `str`, `shutil.rmtree`, `core.detect_cut`, `core.TextSettings`, `core.render_text_layer`, `progress_cb`
- **Desvios condicionais:** `L389: if not ref_p.exists()`, `L391: if not mod_p.exists()`, `L394: if cancel_cb and cancel_cb()`, `L407: if (item.caption or '').strip()`, `L416: if progress_cb`, `L440: if cancel_cb and cancel_cb()`, `L443: if res.returncode != 0 and hasattr(core, 'is_hw_encoder') `, `L465: if res.returncode != 0`, `L467: if clean`, `L469: if anti_copy_cfg is not None and anti_copy_cfg.enabled`
- **Operações de I/O / Subprocesso:** `out_p.parent.mkdir` (L403), `subprocess.run` (L442), `shutil.rmtree` (L481), `subprocess.run` (L464)

---

### 5.38. Inventário de Artefatos Não-Python (Extensão Chrome, Build, Docs, Mídias e Projetos)

#### Pasta `extension/` (8 arquivo(s))
- `extension/background.js` (6,445 bytes)
- `extension/content.js` (6,443 bytes)
- `extension/icons/icon128.png` (739 bytes)
- `extension/icons/icon16.png` (169 bytes)
- `extension/icons/icon48.png` (310 bytes)
- `extension/manifest.json` (992 bytes)
- `extension/popup.html` (5,183 bytes)
- `extension/popup.js` (7,390 bytes)

#### Pasta `build/` (3 arquivo(s))
- `build/EditorReels.spec` (1,436 bytes)
- `build/build.bat` (2,277 bytes)
- `build/instalador.iss` (1,736 bytes)

#### Pasta `docs/` (5 arquivo(s))
- `docs/MANUAL.md` (5,710 bytes)
- `docs/img/01-tela-principal.png` (380,724 bytes)
- `docs/img/02-listas-e-filtro.png` (34,558 bytes)
- `docs/img/03-painel-frase-e-revisao.png` (14,334 bytes)
- `docs/img/04-previa-e-linha-do-tempo.png` (368,409 bytes)

#### Pasta `edicoes/` (105 arquivo(s))
- `edicoes/projeto.reelsproj` (203,148 bytes)
- `edicoes/projeto_lote_15.reelsproj` (44,748 bytes)
- `edicoes/revisao/biancaolvr.of_DaA5Go9Nzg9.json` (136 bytes)
- `edicoes/revisao/biancaolvr.of_DaD25n2BSe1.json` (122 bytes)
- `edicoes/revisao/biancaolvr.of_DaF-gMxtiNf.json` (226 bytes)
- `edicoes/revisao/biancaolvr.of_DaGfn59Bw4m.json` (298 bytes)
- `edicoes/revisao/biancaolvr.of_DaIi5ejRo6J.json` (359 bytes)
- `edicoes/revisao/biancaolvr.of_DaJltasslcq.json` (168 bytes)
- `edicoes/revisao/biancaolvr.of_DaLL8xUxA8H.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_DaLngJfhEVq.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_DaMGXgeNcJa.json` (152 bytes)
- `edicoes/revisao/biancaolvr.of_DaNqAewR9t7.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_DaOLkUsPRVW.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_DaOtaDUtkET.json` (190 bytes)
- `edicoes/revisao/biancaolvr.of_DaQNp1ox5_m.json` (257 bytes)
- `edicoes/revisao/biancaolvr.of_DaQwsS8ub9q.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_DaRX-T1MtMu.json` (252 bytes)
- `edicoes/revisao/biancaolvr.of_DaS2QoItiKo.json` (127 bytes)
- `edicoes/revisao/biancaolvr.of_DaT8UWMMvMn.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_DaTV8X1AGDb.json` (181 bytes)
- `edicoes/revisao/biancaolvr.of_DaV5hRXgZhx.json` (155 bytes)
- `edicoes/revisao/biancaolvr.of_DaVY6_ZxuZ7.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_DaWgx4mMBN2.json` (100 bytes)
- `edicoes/revisao/biancaolvr.of_DaYHKOuROWB.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_DaYhyatOoPt.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_DaZNZFcMeIT.json` (151 bytes)
- `edicoes/revisao/biancaolvr.of_DaakAzcRApI.json` (271 bytes)
- `edicoes/revisao/biancaolvr.of_DabnNSLM99Z.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_DadTQBQxL2T.json` (133 bytes)
- `edicoes/revisao/biancaolvr.of_Dadngi4skhS.json` (345 bytes)
- `edicoes/revisao/biancaolvr.of_DaeUhjSMR7k.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_DafrRk2R1dX.json` (120 bytes)
- `edicoes/revisao/biancaolvr.of_DagX6Q3BOtZ.json` (137 bytes)
- `edicoes/revisao/biancaolvr.of_DagxdbGMOlp.json` (126 bytes)
- `edicoes/revisao/biancaolvr.of_DaiQ4ioNQzc.json` (146 bytes)
- `edicoes/revisao/biancaolvr.of_DaixkTGtL9d.json` (130 bytes)
- `edicoes/revisao/biancaolvr.of_DajUMPctj7t.json` (134 bytes)
- `edicoes/revisao/biancaolvr.of_Dak1fh4RhpP.json` (144 bytes)
- `edicoes/revisao/biancaolvr.of_DalVH6vhb8a.json` (220 bytes)
- `edicoes/revisao/biancaolvr.of_Dan6PFWv3qC.json` (214 bytes)
- `edicoes/revisao/biancaolvr.of_Danc5A9Rmv9.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_DaopICOs2l0.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_Daq16BFslMm.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_DaqGL5uxj3-.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_DaqeOwkBFug.json` (137 bytes)
- `edicoes/revisao/biancaolvr.of_Dasi-rIRfnp.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_DatQ723Q61v.json` (116 bytes)
- `edicoes/revisao/biancaolvr.of_DatqokWsv-z.json` (216 bytes)
- `edicoes/revisao/biancaolvr.of_DavKB1BxVUK.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_DavqRSLB7ua.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_DawSmbcMeES.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_Db0pDvwxqPW.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_Db1PQzOQ1lG.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_Db1zU6Osskv.json` (19 bytes)
- `edicoes/revisao/biancaolvr.of_Db30RhZOlRI.json` (105 bytes)
- `edicoes/revisao/biancaolvr.of_Db3UwoJxNZL.json` (16 bytes)
- `edicoes/revisao/biancaolvr.of_Db534_0tuzn.json` (16 bytes)
- `edicoes/revisao/biancaolvr.of_Db63NYKt-CC.json` (16 bytes)
- `edicoes/revisao/biancaolvr.of_Db6TJJQBCEs.json` (111 bytes)
- `edicoes/revisao/biancaolvr.of_Db8mcA_RFJb.json` (16 bytes)
- `edicoes/revisao/biancaolvr.of_Db9o9lWsc6l.json` (16 bytes)
- `edicoes/revisao/biancaolvr.of_Db_Hfqbx3Ck.json` (203 bytes)
- `edicoes/revisao/biancaolvr.of_Db_fB_7hmaC.json` (16 bytes)
- `edicoes/revisao/biancaolvr.of_DbgHfmYRqIJ.json` (16 bytes)
- `edicoes/revisao/biancaolvr.of_DbgmLkchFmB.json` (16 bytes)
- `edicoes/revisao/biancaolvr.of_DbhHzCjNxub.json` (16 bytes)
- `edicoes/revisao/biancaolvr.of_Dbir7xCRQI1.json` (133 bytes)
- `edicoes/revisao/biancaolvr.of_DbjrHewNg3u.json` (201 bytes)
- `edicoes/revisao/biancaolvr.of_DblQAnXxvla.json` (132 bytes)
- `edicoes/revisao/biancaolvr.of_DblvfZpsjrD.json` (16 bytes)
- `edicoes/revisao/biancaolvr.of_DbnwBPrRO2Y.json` (118 bytes)
- `edicoes/revisao/biancaolvr.of_DbozTlLNb8_.json` (124 bytes)
- `edicoes/revisao/biancaolvr.of_Dbq8qvos6sq.json` (122 bytes)
- `edicoes/revisao/biancaolvr.of_DbveC1RxxIV.json` (16 bytes)
- `edicoes/revisao/biancaolvr.of_DbwBZ90wmeC.json` (16 bytes)
- `edicoes/revisao/biancaolvr.of_DbyH8n7Rd81.json` (135 bytes)
- `edicoes/revisao/biancaolvr.of_Dc4nlCVtjWd.json` (134 bytes)
- `edicoes/revisao/biancaolvr.of_Dc68GJ4p8f7.json` (16 bytes)
- `edicoes/revisao/biancaolvr.of_Dc9TaqIzTsZ.json` (16 bytes)
- `edicoes/revisao/biancaolvr.of_DcCkU5Wxanr.json` (16 bytes)
- *... e mais 25 arquivo(s) em `edicoes/`*

#### Pasta `perfis/` (5 arquivo(s))
- `perfis/lauren/fotos/ComfyUI_temp_osiza_00001_iaelb_1797288900.jpg` (492,351 bytes)
- `perfis/lauren/fotos/ComfyUI_temp_xzhsd_00001_oqxfk_1797300564.jpg` (358,043 bytes)
- `perfis/lauren/fotos/FaceSwap_00001_seyua_1797290305.png` (2,820,586 bytes)
- `perfis/lauren/fotos/FaceSwap_00002_sppac_1797195325.png` (3,180,374 bytes)
- `perfis/lauren/perfil.json` (1,652 bytes)


---

## Parte 6 — Roadmap Priorizado (Épicos E1–E8) e Prompts Prontos para Planejamento

### 6.1. Matriz de Priorização (Impacto vs. Esforço)

| Prioridade | Épico | Escopo Resumido | Arquivos Principais | Impacto |
|---|---|---|---|---|
| **P0** | **E1 — Fechar Etapa 2 do Google Flow + Correções Críticas** | Conectar `identity_prompt` em `profile_dialog.py`, `include_3x4` / `prefer_2k_download` / `flow_falhas.json` / `prompts_kit.txt` em `flow_ui.py`, exigir `sheet_photo` na UI, corrigir `l1nk na b1o` em `ig_skills.py`, corrigir cleanup `QWebEnginePage` em `poster_ui.py`. | `flow_ui.py`, `profile_dialog.py`, `ig_skills.py`, `poster_ui.py` | Crítico (produção diária) |
| **P1** | **E2 — Higienização Git & Observabilidade** | Remover `.rar`, 103 `.mp4` e `__pycache__` do histórico/tracking (`.gitignore`), substituir `except Exception: pass` silenciosos por logging estruturado em arquivo rotativo (`logs/app.log`). | `.gitignore`, `flow_browser.py`, `core.py`, `ig_poster_browser.py`, `poster_ui.py` | Alto (estabilidade e diagnóstico) |
| **P1** | **E3 — Completar UX do Criar em Lote** | Botão **Cancelar** em `_export_all`, expor `flip_h`/`flip_v`/`brightness`/`offset_x/y` de `photo_editor.py`, seletor de fonte/alinhamento/caixa/sombra por bloco, remover/reordenar item individual da fila e editar legenda inline. | `batch_ui.py`, `batch_create.py`, `photo_editor.py` | Alto (velocidade de criação) |
| **P1** | **E4 — Multi-Contas Real no Postador** | Conectar `poster_ui.py` ao modelo multi-conta já pronto em `poster_queue.py` (`QTabWidget` com abas por conta, carregamento preguiçoso, scheduler independente, pausa isolada em checkpoint) e fatiar `_post_via_qtwebengine` (558L). | `poster_ui.py`, `poster_queue.py`, `ig_poster_browser.py` | Alto (escala de distribuição) |
| **P2** | **E5 — IA Treinada & Extração Linux (`reference_bank.py`)** | Banco `assets/frases_referencia.json`, extrator de 1º frame via Gemini Vision (sem depender de OCR Windows), geração estruturada em 2 blocos (`TextBlock` topo + base) e biblioteca `assets/audios/`. | `gemini_helper.py`, `ai_config_ui.py`, `batch_ui.py` | Médio-Alto (retenção e copy) |
| **P2** | **E6 — Otimização Anti-Cópia (Passe Único quando aplicável)** | Fundir HSL/espelho/overlay no pipeline principal quando não houver micro-corte, mantendo 2º passe apenas para micro-cortes em silêncio ou vídeos avulsos; conectar `cancel_cb` no `batch_ui.py`. | `anti_copy.py`, `core.py`, `batch_create.py`, `video_tools.py` | Médio (performance) |
| **P3** | **E7 — Desacoplamento Arquitetural** | Extrair helpers comuns para `ui_common.py`, fatiar `Main.__init__` (513L) e `BatchCreatePage.__init__` (406L) em subcomponentes, separar `core.py` de imports pesados no top-level para facilitar testes. | `app.py`, `ui_common.py`, `core.py`, `emojis.py` | Médio (manutenibilidade) |
| **P3** | **E8 — Suíte de Testes & CI** | Testes de regressão com mocks padronizados + teste real opcional com `ffmpeg` quando disponível no runner + GitHub Actions rodando `py_compile`, AST slot checks e `unittest`. | `tests/`, `.github/workflows/` | Médio (segurança de deploy) |

---

### 6.2. Prompts Prontos para Colar em Outra IA de Texto (Planejamento)

#### Prompt 1 — Planejamento Geral & Arquitetura (para colar junto com este `.md`)
```text
Você é um arquiteto de software sênior Python/PySide6/FFmpeg/Playwright.
Analise a auditoria completa do projeto Editor de Reels em anexo (AUDITORIA_COMPLETA_PROJETO.md).
Quero que você monte um plano de execução etapa por etapa (com gates de aprovação, arquivos exatos, riscos e critérios de teste) priorizando:
1) Correções P0 (sem quebrar retrocompatibilidade com .reelsproj, perfil.json e poster_queue.json).
2) Desacoplamento seguro dos arquivos gigantes (app.py, core.py, poster_ui.py, flow_browser.py).
3) Escala da operação (Criar em Lote + Automação Google Flow + Anti-Cópia + Postador Multi-Contas).
Responda em PT-BR técnico e direto, citando os nomes reais de classes, funções e linhas do documento.
```

#### Prompt 2 — Foco em Estabilidade FFmpeg, Anti-Cópia e Velocidade de Exportação
```text
Com base nas Partes 3, 4 e 5 do arquivo AUDITORIA_COMPLETA_PROJETO.md (especialmente core.py, anti_copy.py, batch_create.py e video_tools.py), proponha:
1) Como reduzir o re-encodamento duplo quando o modo Anti-Cópia está ativado.
2) Como garantir 100% de compatibilidade no Fedora Linux (ffmpeg-free + Intel h264_qsv + fallback software).
3) Como implementar cancelamento limpo em todas as exportações sem travar threads nem deixar arquivos .tmp.
```

#### Prompt 3 — Foco em Automação (Google Flow + Postador Multi-Contas Instagram)
```text
Com base nas Partes 2, 3 e 5 do arquivo AUDITORIA_COMPLETA_PROJETO.md (flow_browser.py, flow_ui.py, flow_queue.py, poster_ui.py, poster_queue.py, ig_poster_browser.py):
1) Liste o passo a passo exato para finalizar a Etapa 2 do Google Flow na UI.
2) Proponha a refatoração do método _post_via_qtwebengine (558 linhas) e a ativação segura do modo multi-contas na UI do Postador sem vazamento de memória do QWebEnginePage.
```

---

## Apêndice A — Código-Fonte Real dos Hotspots Críticos (P0 / P1) para Planejamento Cirúrgico

> Trechos literais numerados do código atual para que qualquer IA de planejamento possa propor diffs exatos sem precisar adivinhar implementação.

### Hotspot: Módulo completo `ig_skills.py` (contém contradição `l1nk na b1o` na L110)
#### `ig_skills.py` (`L1–L143`)
```python
   1: """Ferramentas inspiradas no `instagram-agent-skill`:
   2: - Humanizer (remove caracteres invisíveis, travessões e clichês de IA)
   3: - Hook Score (pontuação de força do gancho nos primeiros 2s)
   4: - Prévia de legenda do feed (corte nos primeiros 125 caracteres antes do '... mais')
   5: """
   6: from __future__ import annotations
   7: 
   8: import re
   9: 
  10: # Caracteres invisíveis / marcas d'água de texto geradas por LLMs (preserva \u200D ZWJ de emojis compostos)
  11: _INVISIBLE_RE = re.compile(r"[\u200B\u200C\u200E\u200F\u202A-\u202E\u2060-\u206F\uFEFF\u00AD]")
  12: 
  13: # Clichês comuns de IA em PT-BR e EN que derrubam retenção
  14: _AI_SLOP = (
  15:     "no mundo de hoje", "em um mundo onde", "mergulhe", "desbloqueie",
  16:     "eleve seu", "transforme sua", "não é apenas", "aqui está o segredo",
  17:     "descubra como", "clique no link da bio agora mesmo",
  18: )
  19: 
  20: HOOK_FORMULAS = [
  21:     "Contraste / Quebra de expectativa ('Todo mundo acha X, mas...')",
  22:     "Confissão direta / Vulnerabilidade ('Eu não deveria contar isso, mas...')",
  23:     "Curiosidade aberta ('O que acontece quando...')",
  24:     "Desafio / Provocação ('Duvido você não...')",
  25:     "Nicho específico ('Se você gosta de [estilo], para tudo...')",
  26:     "POV / Situação íntima ('POV: você chegou em casa e...')",
  27: ]
  28: 
  29: 
  30: def humanize_text(text: str) -> str:
  31:     """Remove caracteres invisíveis, travessões de IA e normaliza espaços."""
  32:     if not text:
  33:         return ""
  34:     s = _INVISIBLE_RE.sub("", text)
  35:     s = s.replace("—", ", ").replace("–", "-")
  36:     s = s.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
  37:     s = re.sub(r"[ \t]{2,}", " ", s)
  38:     s = re.sub(r"\s+,", ",", s)
  39:     return s.strip()
  40: 
  41: 
  42: def score_hook(text: str) -> tuple[int, list[str]]:
  43:     """Pontua um hook/legenda de 0 a 100 e devolve dicas rápidas."""
  44:     s = humanize_text(text)
  45:     if not s:
  46:         return 0, ["Escreva uma frase para avaliar."]
  47:     score = 60
  48:     tips: list[str] = []
  49:     words = s.split()
  50:     if len(words) <= 12:
  51:         score += 15
  52:     elif len(words) > 22:
  53:         score -= 15
  54:         tips.append("Encurte para caber em até 2 linhas na tela.")
  55:     if any(ch in s for ch in ("?", "!", "👀", "🔥", "😈", "🖤")):
  56:         score += 10
  57:     if re.search(r"\b(eu|você|tu|meu|minha|seu|sua)\b", s, re.I):
  58:         score += 10
  59:     else:
  60:         tips.append("Fale direto com 'você' ou em 1ª pessoa ('eu').")
  61:     low = s.lower()
  62:     if any(slop in low for slop in _AI_SLOP):
  63:         score -= 25
  64:         tips.append("Evite clichês de IA ('descubra como', 'transforme sua', etc.).")
  65:     if "—" in text:
  66:         tips.append("Travessão (—) removido pelo humanizador.")
  67:     return max(0, min(100, score)), tips
  68: 
  69: 
  70: def feed_fold_preview(caption: str, limit: int = 125) -> tuple[str, str]:
  71:     """Separa o que aparece antes e depois do '... mais' no feed do Instagram."""
  72:     s = humanize_text(caption)
  73:     if len(s) <= limit:
  74:         return s, ""
  75:     return s[:limit].rstrip() + "…", s[limit:].lstrip()
  76: 
  77: 
  78: _HIGH_RISK_WORDS = (
  79:     "onlyfans", "privacy", "xvideos", "porno", "pornô", "nudes", "pack",
  80:     "putaria", "sexo", "transar", "gozar", "buceta", "caralho", "boquete",
  81:     "whatsapp", "telegram", "pix", "compre agora", "https://", "http://", "www.",
  82: )
  83: _EXPLICIT_CTA_RE = re.compile(r"\blink\s+na\s+bio\b", re.I)
  84: 
  85: 
  86: def score_risk(
  87:     text: str,
  88:     *,
  89:     has_audio: bool = True,
  90:     duration: float = 5.0,
  91:     clean_metadata: bool = True,
  92: ) -> tuple[int, str, list[str]]:
  93:     """Calcula o Risk Score (0-100) de shadowban/alcance/qualidade do vídeo.
  94: 
  95:     Retorna (score, nivel ['Baixo'|'Médio'|'Alto'], motivos).
  96:     Quanto MENOR o score, mais seguro e limpo para Instagram/TikTok/Kwai.
  97:     """
  98:     s = humanize_text(text)
  99:     low = s.lower()
 100:     risk = 0
 101:     reasons: list[str] = []
 102: 
 103:     flagged = [w for w in _HIGH_RISK_WORDS if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", low)]
 104:     if flagged:
 105:         risk += min(70, 35 * len(flagged))
 106:         reasons.append(f"Termos de alto risco/shadowban: {', '.join(flagged[:4])} (disfarce ou substitua por emoji).")
 107: 
 108:     if _EXPLICIT_CTA_RE.search(low):
 109:         risk += 20
 110:         reasons.append("'link na bio' explícito reduz alcance — prefira '🔗 l1nk na b1o' ou deixe só na legenda.")
 111: 
 112:     letters = [c for c in s if c.isalpha()]
 113:     if len(letters) >= 12 and sum(1 for c in letters if c.isupper()) / len(letters) > 0.65:
 114:         risk += 10
 115:         reasons.append("Excesso de MAIÚSCULAS pode parecer spam.")
 116: 
 117:     if "!!!" in s or "???" in s:
 118:         risk += 8
 119:         reasons.append("Evite repetir pontuação (!!! / ???).")
 120: 
 121:     words = s.split()
 122:     if len(words) > 28:
 123:         risk += 12
 124:         reasons.append("Texto muito longo na tela (> 28 palavras) derruba retenção.")
 125: 
 126:     if not clean_metadata:
 127:         risk += 15
 128:         reasons.append("Metadados ativados: marque 'Limpar metadados' para evitar rastros de software.")
 129: 
 130:     if duration < 2.0:
 131:         risk += 10
 132:         reasons.append("Duração muito curta (< 2s) pode prejudicar a entrega.")
 133: 
 134:     if not has_audio:
 135:         risk += 5
 136:         reasons.append("Sem áudio: adicionar trilha costuma melhorar retenção e entrega.")
 137: 
 138:     risk = max(0, min(100, risk))
 139:     level = "Alto" if risk >= 60 else ("Médio" if risk >= 30 else "Baixo")
 140:     if not reasons:
 141:         reasons.append("Nenhum fator de risco detectado — pronto para postar.")
 142:     return risk, level, reasons
 143: 
```

### Hotspot: Inicialização e UI do Postador (`PosterPage`)
#### `poster_ui.py` (`L1–L180`)
```python
   1: """Aba 📤 Postador em Massa: fila persistente, navegador embutido/persistente e scheduler com jitter."""
   2: from __future__ import annotations
   3: 
   4: from datetime import datetime
   5: from pathlib import Path
   6: 
   7: from PySide6.QtCore import Qt, QThreadPool, QTimer, QUrl
   8: from PySide6.QtWidgets import (
   9:     QCheckBox,
  10:     QFileDialog,
  11:     QFrame,
  12:     QHBoxLayout,
  13:     QLabel,
  14:     QLineEdit,
  15:     QListWidget,
  16:     QListWidgetItem,
  17:     QMessageBox,
  18:     QPlainTextEdit,
  19:     QPushButton,
  20:     QScrollArea,
  21:     QSpinBox,
  22:     QSplitter,
  23:     QTextEdit,
  24:     QVBoxLayout,
  25:     QWidget,
  26: )
  27: 
  28: import gemini_helper
  29: import ig_poster_browser
  30: import poster_queue
  31: import profiles
  32: import ui_common
  33: 
  34: RAIZ = Path(__file__).resolve().parent
  35: DEFAULT_SESSIONS_DIR = RAIZ / "poster_sessions"
  36: 
  37: 
  38: class PosterPage(QWidget):
  39:     """Aba Postador em Massa com navegador embutido/persistente e publicação espaçada."""
  40: 
  41:     def __init__(self, parent: QWidget | None = None) -> None:
  42:         super().__init__(parent)
  43:         self.profile: profiles.ModelProfile | None = None
  44:         self.queue = poster_queue.PostQueue()
  45:         self.queue_file: Path = RAIZ / "edicoes" / "poster_queue.json"
  46:         self.pool = QThreadPool.globalInstance()
  47:         self._active_workers: list[ui_common.Worker] = []
  48: 
  49:         self._driver: ig_poster_browser.PlaywrightInstagramDriver | None = None
  50:         self._web_view = None
  51:         self._web_profile = None
  52:         self._state: str = "Idle"  # Idle | Aguardando janela | Fazendo upload | Publicando | Pausado | Erro
  53:         self._countdown_sec: int = 0
  54:         self._paused: bool = False
  55:         self._cancelled: bool = False
  56:         self._posting_now: bool = False
  57:         self._auto_started: bool = False
  58:         self._current_item_idx: int = -1
  59: 
  60:         self._tick_timer = QTimer(self)
  61:         self._tick_timer.setInterval(1000)
  62:         self._tick_timer.timeout.connect(self._on_tick)
  63: 
  64:         root = QHBoxLayout(self)
  65:         root.setContentsMargins(0, 0, 0, 0)
  66:         root.setSpacing(0)
  67: 
  68:         split = QSplitter(Qt.Orientation.Horizontal)
  69:         split.setHandleWidth(1)
  70:         split.setChildrenCollapsible(False)
  71: 
  72:         # ==========================================================
  73:         # COLUNA ESQUERDA: Fila e Anexação de Mídia
  74:         # ==========================================================
  75:         left = QFrame()
  76:         left.setMinimumWidth(250)
  77:         left.setStyleSheet("QFrame { background: #161922; border: none; }")
  78:         ll = QVBoxLayout(left)
  79:         ll.setContentsMargins(10, 10, 10, 10)
  80:         ll.setSpacing(8)
  81: 
  82:         lbl_q = QLabel("Fila de Postagem (Reels)")
  83:         lbl_q.setObjectName("section")
  84:         ll.addWidget(lbl_q)
  85: 
  86:         row_add = QHBoxLayout()
  87:         b_add_v = QPushButton("+ Vídeos (.mp4)")
  88:         b_add_v.clicked.connect(self._add_videos)
  89:         b_imp_p = QPushButton("Importar .reelsproj")
  90:         b_imp_p.clicked.connect(self._import_reelsproj)
  91:         row_add.addWidget(b_add_v)
  92:         row_add.addWidget(b_imp_p)
  93:         ll.addLayout(row_add)
  94: 
  95:         self.queue_list = QListWidget()
  96:         self.queue_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
  97:         self.queue_list.setWordWrap(True)
  98:         self.queue_list.currentRowChanged.connect(self._on_select_item)
  99:         ll.addWidget(self.queue_list, 2)
 100: 
 101:         row_ord = QHBoxLayout()
 102:         b_up = QPushButton("▲")
 103:         b_up.setToolTip("Subir")
 104:         b_up.clicked.connect(self._move_up)
 105:         b_dn = QPushButton("▼")
 106:         b_dn.setToolTip("Descer")
 107:         b_dn.clicked.connect(self._move_down)
 108:         b_dup = QPushButton("Duplicar")
 109:         b_dup.clicked.connect(self._duplicate_item)
 110:         b_rem = QPushButton("Remover")
 111:         b_rem.clicked.connect(self._remove_item)
 112:         row_ord.addWidget(b_up)
 113:         row_ord.addWidget(b_dn)
 114:         row_ord.addWidget(b_dup)
 115:         row_ord.addWidget(b_rem)
 116:         ll.addLayout(row_ord)
 117: 
 118:         row_io = QHBoxLayout()
 119:         b_save_q = QPushButton("Salvar Fila")
 120:         b_save_q.clicked.connect(self._save_queue_dialog)
 121:         b_load_q = QPushButton("Carregar Fila")
 122:         b_load_q.clicked.connect(self._load_queue_dialog)
 123:         row_io.addWidget(b_save_q)
 124:         row_io.addWidget(b_load_q)
 125:         ll.addLayout(row_io)
 126: 
 127:         # Edição rápida do item selecionado
 128:         c_ed, el_ed = ui_common.card("Edição rápida do item")
 129:         el_ed.addWidget(QLabel("Legenda do post"))
 130:         self.cap_edit = QTextEdit()
 131:         self.cap_edit.setMaximumHeight(68)
 132:         self.cap_edit.textChanged.connect(self._on_item_text_edited)
 133:         el_ed.addWidget(self.cap_edit)
 134:         el_ed.addWidget(QLabel("1º Comentário (opcional — CTA/ponte)"))
 135:         row_com = QHBoxLayout()
 136:         self.comment_edit = QLineEdit()
 137:         self.comment_edit.setPlaceholderText("Ex.: O link tá na bio 🔗")
 138:         self.comment_edit.textChanged.connect(self._on_item_text_edited)
 139:         b_com_all = QPushButton("Aplicar a todos")
 140:         b_com_all.setToolTip("Copia este 1º comentário para todos os vídeos da fila")
 141:         b_com_all.clicked.connect(self._apply_comment_to_all)
 142:         row_com.addWidget(self.comment_edit, 1)
 143:         row_com.addWidget(b_com_all)
 144:         el_ed.addLayout(row_com)
 145: 
 146:         b_opt_gem = QPushButton("✨  Otimizar fila com Gemini")
 147:         b_opt_gem.setObjectName("gemini")
 148:         b_opt_gem.clicked.connect(self._optimize_with_gemini)
 149:         el_ed.addWidget(b_opt_gem)
 150: 
 151:         self.item_err_lbl = QLabel("")
 152:         self.item_err_lbl.setStyleSheet("color: #F87171; font-size: 8.5pt;")
 153:         self.item_err_lbl.setWordWrap(True)
 154:         el_ed.addWidget(self.item_err_lbl)
 155:         ll.addWidget(c_ed)
 156: 
 157:         split.addWidget(left)
 158: 
 159:         # ==========================================================
 160:         # CENTRO: Navegador Embutido / Sessão Persistente + Logs
 161:         # ==========================================================
 162:         center = QFrame()
 163:         center.setStyleSheet("QFrame { background: #0B0D12; border: none; }")
 164:         cl = QVBoxLayout(center)
 165:         cl.setContentsMargins(12, 10, 12, 10)
 166:         cl.setSpacing(8)
 167: 
 168:         nav_bar = QHBoxLayout()
 169:         self.session_lbl = QLabel("Sessão: padrão")
 170:         self.session_lbl.setStyleSheet("color: #93C5FD; font-weight: 600;")
 171:         self.btn_open_ig = QPushButton("🌐 Abrir Instagram (Login)")
 172:         self.btn_open_ig.setObjectName("primary")
 173:         self.btn_open_ig.clicked.connect(self._open_instagram)
 174:         self.btn_check_ig = QPushButton("🔄 Verificar Sessão")
 175:         self.btn_check_ig.clicked.connect(self._check_session)
 176:         self.session_status_lbl = ui_common.badge("Aguardando", "neutral")
 177:         nav_bar.addWidget(self.session_lbl, 1)
 178:         nav_bar.addWidget(self.btn_open_ig)
 179:         nav_bar.addWidget(self.btn_check_ig)
 180:         nav_bar.addWidget(self.session_status_lbl)
```

### Hotspot: Fluxo `_post_via_qtwebengine` (558L) e ciclo de vida WebEngine
#### `poster_ui.py` (`L900–L1525`)
```python
 900:             self._post_via_qtwebengine(nxt, schedule_after=schedule_after)
 901:             return
 902: 
 903:         driver = self._get_driver()
 904:         cfg = self.queue.config
 905:         logs: list[str] = []
 906: 
 907:         def _work() -> str:
 908:             ig_poster_browser.publish_with_retries(
 909:                 driver,
 910:                 nxt,
 911:                 cfg,
 912:                 log_cb=logs.append,
 913:                 cancel_cb=lambda: self._cancelled,
 914:             )
 915:             return datetime.now().isoformat(timespec="seconds")
 916: 
 917:         w = ui_common.Worker(_work)
 918:         self._active_workers.append(w)
 919: 
 920:         def _cleanup() -> None:
 921:             if w in self._active_workers:
 922:                 self._active_workers.remove(w)
 923:             self._posting_now = False
 924: 
 925:         def _done(ts: str) -> None:
 926:             _cleanup()
 927:             for msg in logs:
 928:                 self._log(msg)
 929:             nxt.status = "posted"
 930:             nxt.posted_at = ts
 931:             self.queue.last_posted_at = ts
 932:             self._log(f"✓ Publicado: {Path(nxt.video_path).name}")
 933:             self._refresh_queue_list()
 934:             self._autosave()
 935:             if schedule_after and not self._cancelled and not self._paused:
 936:                 self._schedule_or_finish()
 937:             else:
 938:                 self._set_worker_state("Idle", "ok")
 939: 
 940:         def _fail(err: str) -> None:
 941:             _cleanup()
 942:             for msg in logs:
 943:                 self._log(msg)
 944:             is_challenge = any(k in err.lower() for k in ("checkpoint", "login", "2fa", "bloqueio", "desafio", "sessão"))
 945:             if is_challenge and cfg.pause_on_challenge:
 946:                 nxt.status = "paused"
 947:                 nxt.error_log = err
 948:                 self._paused = True
 949:                 self._set_worker_state("Pausado", "bad")
 950:                 self.btn_pause.setEnabled(True)
 951:                 self.btn_pause.setText("▶  Retomar")
 952:                 self._log(f"⚠ Pausado automaticamente: {err}")
 953:                 QMessageBox.warning(self, "Desafio / Login no Instagram", err)
 954:             else:
 955:                 nxt.status = "failed"
 956:                 nxt.error_log = err
 957:                 self._set_worker_state("Erro", "bad")
 958:                 self._log(f"✗ Falha em {Path(nxt.video_path).name}: {err}")
 959:                 if schedule_after and not cfg.pause_on_error and not self._cancelled:
 960:                     self._schedule_or_finish()
 961:             self._refresh_queue_list()
 962:             self._autosave()
 963: 
 964:         w.signals.done.connect(_done)
 965:         w.signals.failed.connect(_fail)
 966:         self.pool.start(w)
 967: 
 968:     def _post_via_qtwebengine(self, nxt: poster_queue.QueueItem, schedule_after: bool = False) -> None:
 969:         import json as _json
 970: 
 971:         page = self._web_view.page()
 972:         vpath = Path(nxt.video_path)
 973:         if not vpath.is_file():
 974:             self._posting_now = False
 975:             nxt.status = "failed"
 976:             nxt.error_log = f"Arquivo não encontrado: {nxt.video_path}"
 977:             self._set_worker_state("Erro", "bad")
 978:             self._refresh_queue_list()
 979:             self._autosave()
 980:             return
 981: 
 982:         self._log(f"Iniciando upload no navegador embutido: {vpath.name}")
 983:         page.next_file = str(vpath)
 984: 
 985:         def _finish_ok() -> None:
 986:             self._posting_now = False
 987:             nxt.status = "posted"
 988:             nxt.posted_at = datetime.now().isoformat(timespec="seconds")
 989:             self.queue.last_posted_at = nxt.posted_at
 990:             self._log(f"✓ Publicado: {vpath.name}")
 991:             self._refresh_queue_list()
 992:             self._autosave()
 993:             if schedule_after and not self._cancelled and not self._paused:
 994:                 self._schedule_or_finish()
 995:             else:
 996:                 self._set_worker_state("Idle", "ok")
 997: 
 998:         def _finish_err(err: str, is_chal: bool = False) -> None:
 999:             self._posting_now = False
1000:             page.next_file = None
1001:             if is_chal and self.queue.config.pause_on_challenge:
1002:                 nxt.status = "paused"
1003:                 nxt.error_log = err
1004:                 self._paused = True
1005:                 self._set_worker_state("Pausado", "bad")
1006:                 self.btn_pause.setEnabled(True)
1007:                 self.btn_pause.setText("▶  Retomar")
1008:                 self._log(f"⚠ Pausado automaticamente: {err}")
1009:                 QMessageBox.warning(self, "Desafio / Login no Instagram", err)
1010:             else:
1011:                 nxt.status = "failed"
1012:                 nxt.error_log = err
1013:                 self._set_worker_state("Erro", "bad")
1014:                 self._log(f"✗ Falha em {vpath.name}: {err}")
1015:                 if schedule_after and not self.queue.config.pause_on_error and not self._cancelled:
1016:                     self._schedule_or_finish()
1017:             self._refresh_queue_list()
1018:             self._autosave()
1019: 
1020:         # Passo 1: clicar em Criar / Nova publicação
1021:         js_create = """
1022:         (() => {
1023:             const sels = [
1024:                 'svg[aria-label="New post"]', 'svg[aria-label="Nova publicação"]',
1025:                 '[aria-label="New post"]', '[aria-label="Nova publicação"]'
1026:             ];
1027:             for (const s of sels) {
1028:                 const el = document.querySelector(s);
1029:                 if (el) { (el.closest('a,button,div[role="button"]') || el).click(); return true; }
1030:             }
1031:             for (const el of document.querySelectorAll('a,span,div[role="button"]')) {
1032:                 const t = (el.innerText || '').trim();
1033:                 if (t === 'Criar' || t === 'Create') { el.click(); return true; }
1034:             }
1035:             return false;
1036:         })()
1037:         """
1038: 
1039:         def _send_trusted_click(x: float, y: float) -> None:
1040:             from PySide6.QtCore import QEvent, QPointF
1041:             from PySide6.QtGui import QMouseEvent
1042:             from PySide6.QtWidgets import QApplication
1043: 
1044:             target = self._web_view.focusProxy() or self._web_view
1045:             pt = QPointF(x, y)
1046:             g_pt = QPointF(target.mapToGlobal(pt.toPoint()))
1047:             for ev_type, btn_state in (
1048:                 (QEvent.Type.MouseButtonPress, Qt.MouseButton.LeftButton),
1049:                 (QEvent.Type.MouseButtonRelease, Qt.MouseButton.NoButton),
1050:             ):
1051:                 ev = QMouseEvent(
1052:                     ev_type, pt, g_pt,
1053:                     Qt.MouseButton.LeftButton, btn_state, Qt.KeyboardModifier.NoModifier,
1054:                 )
1055:                 QApplication.sendEvent(target, ev)
1056: 
1057:         def _step_select_file(attempts: int = 0) -> None:
1058:             js_file = """
1059:             (() => {
1060:                 try {
1061:                     const dlg = document.querySelector('[role="dialog"]') || document;
1062:                     for (const el of dlg.querySelectorAll('button,div[role="button"]')) {
1063:                         const t = (el.innerText || '').trim().toLowerCase();
1064:                         if (
1065:                             t.includes('selecionar no computador') ||
1066:                             t.includes('selecionar do computador') ||
1067:                             t.includes('select from computer') ||
1068:                             t.includes('selecionar arquivo') ||
1069:                             t.includes('select file')
1070:                         ) {
1071:                             const r = el.getBoundingClientRect();
1072:                             if (r.width > 0 && r.height > 0) {
1073:                                 return JSON.stringify({ action: 'click_coords', x: r.left + r.width / 2, y: r.top + r.height / 2 });
1074:                             }
1075:                         }
1076:                     }
1077:                     for (const el of document.querySelectorAll('span,a,button,div[role="button"]')) {
1078:                         const t = (el.innerText || '').trim().toLowerCase();
1079:                         if (t === 'publicação' || t === 'post' || t === 'reel') {
1080:                             const r = el.getBoundingClientRect();
1081:                             if (r.width > 0 && r.height > 0) {
1082:                                 el.click();
1083:                                 return JSON.stringify({ action: 'submenu' });
1084:                             }
1085:                         }
1086:                     }
1087:                     const btns = Array.from(dlg.querySelectorAll('button')).filter(b => {
1088:                         const t = (b.innerText || '').trim().toLowerCase();
1089:                         const r = b.getBoundingClientRect();
1090:                         return r.width > 60 && r.height > 20 && t && !t.includes('fechar') && !t.includes('close');
1091:                     });
1092:                     if (btns.length > 0) {
1093:                         const r = btns[0].getBoundingClientRect();
1094:                         return JSON.stringify({ action: 'click_coords', x: r.left + r.width / 2, y: r.top + r.height / 2 });
1095:                     }
1096:                     return JSON.stringify({ action: 'not_found' });
1097:                 } catch (e) {
1098:                     return JSON.stringify({ action: 'error', err: String(e) });
1099:                 }
1100:             })()
1101:             """
1102: 
1103:             def _on_file_pos(raw) -> None:
1104:                 try:
1105:                     res = _json.loads(raw) if isinstance(raw, str) else (raw if isinstance(raw, dict) else {})
1106:                 except Exception:
1107:                     res = {}
1108:                 act = res.get("action")
1109:                 if act == "submenu" and attempts < 3:
1110:                     QTimer.singleShot(900, lambda: _step_select_file(attempts + 1))
1111:                     return
1112:                 if act == "click_coords":
1113:                     _send_trusted_click(float(res["x"]), float(res["y"]))
1114:                     QTimer.singleShot(3500, lambda: _step_set_original(0))
1115:                     return
1116:                 if attempts < 4:
1117:                     QTimer.singleShot(1000, lambda: _step_select_file(attempts + 1))
1118:                 else:
1119:                     _finish_err("Botão 'Selecionar no/do computador' não encontrado no modal.")
1120: 
1121:             page.runJavaScript(js_file, _on_file_pos)
1122: 
1123:         def _step_set_original(tries: int) -> None:
1124:             if self._cancelled:
1125:                 _finish_err("Cancelado pelo usuário.")
1126:                 return
1127:             js_crop = """
1128:             (() => {
1129:                 try {
1130:                     const dlg = document.querySelector('[role="dialog"]') || document;
1131:                     for (const b of dlg.querySelectorAll('button,div[role="button"]')) {
1132:                         const t = (b.innerText || '').trim();
1133:                         if (t === 'OK' || t === 'Ok') { b.click(); return 'ok_modal'; }
1134:                     }
1135:                     // Se o menu de proporção já estiver aberto, clica em "Original"
1136:                     for (const el of document.querySelectorAll('span,button,div[role="button"],div[role="menuitem"]')) {
1137:                         const t = (el.innerText || '').trim().toLowerCase();
1138:                         if (t === 'original') {
1139:                             const r = el.getBoundingClientRect();
1140:                             if (r.width > 0 && r.height > 0) {
1141:                                 el.click();
1142:                                 return 'picked_original';
1143:                             }
1144:                         }
1145:                     }
1146:                     // Caso contrário, abre o botão de corte/proporção ("Selecionar corte" / "Select crop")
1147:                     const cropSels = [
1148:                         'svg[aria-label="Selecionar corte"]',
1149:                         'svg[aria-label="Select crop"]',
1150:                         '[aria-label*="corte" i]',
1151:                         '[aria-label*="crop" i]',
1152:                         'svg[aria-label*="proporção" i]'
1153:                     ];
1154:                     for (const s of cropSels) {
1155:                         const el = dlg.querySelector(s);
1156:                         if (el) {
1157:                             (el.closest('button,div[role="button"]') || el).click();
1158:                             return 'opened_crop';
1159:                         }
1160:                     }
1161:                     // Verifica se já está na tela de corte ("Avançar" visível) aguardando carregar
1162:                     for (const b of dlg.querySelectorAll('button,div[role="button"]')) {
1163:                         const t = (b.innerText || '').trim();
1164:                         if (t === 'Avançar' || t === 'Next') return 'waiting_crop_btn';
1165:                     }
1166:                     return 'not_ready';
1167:                 } catch (e) {
1168:                     return 'error';
1169:                 }
1170:             })()
1171:             """
1172: 
1173:             def _after_crop(res) -> None:
1174:                 if res == "picked_original":
1175:                     self._log("Proporção 'Original' selecionada.")
1176:                     QTimer.singleShot(800, lambda: _step_next(0))
1177:                 elif res in ("ok_modal", "opened_crop") and tries < 6:
1178:                     QTimer.singleShot(900, lambda: _step_set_original(tries + 1))
1179:                 elif res == "waiting_crop_btn" and tries < 3:
1180:                     QTimer.singleShot(1000, lambda: _step_set_original(tries + 1))
1181:                 elif res == "not_ready" and tries < 6:
1182:                     QTimer.singleShot(1200, lambda: _step_set_original(tries + 1))
1183:                 else:
1184:                     _step_next(0)
1185: 
1186:             page.runJavaScript(js_crop, _after_crop)
1187: 
1188:         def _step_next(tries: int) -> None:
1189:             if self._cancelled:
1190:                 _finish_err("Cancelado pelo usuário.")
1191:                 return
1192:             js_next = """
1193:             (() => {
1194:                 for (const b of document.querySelectorAll('button,div[role="button"]')) {
1195:                     const t = (b.innerText || '').trim();
1196:                     if (t === 'OK' || t === 'Ok') { b.click(); return 'next'; }
1197:                 }
1198:                 for (const b of document.querySelectorAll('button,div[role="button"]')) {
1199:                     const t = (b.innerText || '').trim();
1200:                     if (t === 'Avançar' || t === 'Next') { b.click(); return 'next'; }
1201:                 }
1202:                 for (const b of document.querySelectorAll('button,div[role="button"]')) {
1203:                     const t = (b.innerText || '').trim();
1204:                     if (t === 'Compartilhar' || t === 'Share') { return 'ready_share'; }
1205:                 }
1206:                 return 'none';
1207:             })()
1208:             """
1209: 
1210:             def _after_next(res) -> None:
1211:                 if res == "next" and tries < 8:
1212:                     QTimer.singleShot(1800, lambda: _step_next(tries + 1))
1213:                 elif res == "ready_share":
1214:                     _step_caption_and_share()
1215:                 elif tries < 8:
1216:                     QTimer.singleShot(1500, lambda: _step_next(tries + 1))
1217:                 else:
1218:                     _finish_err("Não foi possível avançar para a tela de legenda/compartilhar.")
1219: 
1220:             page.runJavaScript(js_next, _after_next)
1221: 
1222:         def _insert_text_with_fallback(text: str, box_selector_js: str, on_done) -> None:
1223:             text_json = _json.dumps(text)
1224:             js_find_box = f"""
1225:             (() => {{
1226:                 {box_selector_js}
1227:                 if (!box) return JSON.stringify({{found: false}});
1228:                 box.scrollIntoView({{block: 'center'}});
1229:                 const r = box.getBoundingClientRect();
1230:                 return JSON.stringify({{
1231:                     found: true,
1232:                     x: r.left + r.width / 2,
1233:                     y: r.top + r.height / 2,
1234:                     tag: box.tagName
1235:                 }});
1236:             }})()
1237:             """
1238: 
1239:             def _after_find(raw) -> None:
1240:                 try:
1241:                     info = _json.loads(raw) if isinstance(raw, str) else {}
1242:                 except Exception:
1243:                     info = {}
1244:                 if not info.get("found"):
1245:                     on_done(False)
1246:                     return
1247: 
1248:                 _send_trusted_click(float(info["x"]), float(info["y"]))
1249: 
1250:                 def _do_insert() -> None:
1251:                     js_ins = f"""
1252:                     (() => {{
1253:                         {box_selector_js}
1254:                         if (!box) return JSON.stringify({{ok: false, val: ''}});
1255:                         const txt = {text_json};
1256:                         box.focus();
1257:                         if (box.tagName === 'TEXTAREA' || box.tagName === 'INPUT') {{
1258:                             const proto = box.tagName === 'TEXTAREA'
1259:                                 ? window.HTMLTextAreaElement.prototype
1260:                                 : window.HTMLInputElement.prototype;
1261:                             const setter = Object.getOwnPropertyDescriptor(proto, 'value')?.set;
1262:                             if (setter) setter.call(box, txt);
1263:                             else box.value = txt;
1264:                             box.dispatchEvent(new InputEvent('input', {{bubbles: true, data: txt, inputType: 'insertText'}}));
1265:                             box.dispatchEvent(new Event('change', {{bubbles: true}}));
1266:                             return JSON.stringify({{ok: (box.value || '').trim().length > 0, val: (box.value || '').trim()}});
1267:                         }}
1268:                         try {{
1269:                             const sel = window.getSelection();
1270:                             const range = document.createRange();
1271:                             range.selectNodeContents(box);
1272:                             sel.removeAllRanges();
1273:                             sel.addRange(range);
1274:                         }} catch (e) {{}}
1275:                         document.execCommand('insertText', false, txt);
1276:                         box.dispatchEvent(new InputEvent('input', {{bubbles: true, data: txt, inputType: 'insertText'}}));
1277:                         const cur = (box.innerText || box.textContent || '').trim();
1278:                         return JSON.stringify({{ok: cur.length > 0, val: cur}});
1279:                     }})()
1280:                     """
1281: 
1282:                     def _after_ins(res_raw) -> None:
1283:                         try:
1284:                             res = _json.loads(res_raw) if isinstance(res_raw, str) else {}
1285:                         except Exception:
1286:                             res = {}
1287:                         if res.get("ok"):
1288:                             on_done(True)
1289:                             return
1290:                         # Fallback: trusted Ctrl+V paste via clipboard + QKeyEvent
1291:                         try:
1292:                             from PySide6.QtWidgets import QApplication
1293:                             from PySide6.QtGui import QKeyEvent
1294:                             from PySide6.QtCore import Qt, QEvent
1295:                             cb = QApplication.clipboard()
1296:                             if cb is not None:
1297:                                 cb.setText(text)
1298:                             target = self._web_view.focusProxy() or self._web_view
1299:                             ev_p = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier, "v")
1300:                             ev_r = QKeyEvent(QEvent.Type.KeyRelease, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier, "v")
1301:                             QApplication.postEvent(target, ev_p)
1302:                             QApplication.postEvent(target, ev_r)
1303:                         except Exception:
1304:                             pass
1305:                         QTimer.singleShot(350, lambda: on_done(True))
1306: 
1307:                     page.runJavaScript(js_ins, _after_ins)
1308: 
1309:                 QTimer.singleShot(280, _do_insert)
1310: 
1311:             page.runJavaScript(js_find_box, _after_find)
1312: 
1313:         def _step_caption_and_share() -> None:
1314:             self._set_worker_state("Publicando", "warn")
1315: 
1316:             def _click_share() -> None:
1317:                 js_share = """
1318:                 (() => {
1319:                     for (const b of document.querySelectorAll('button,div[role="button"]')) {
1320:                         const t = (b.innerText || '').trim();
1321:                         if (t === 'Compartilhar' || t === 'Share') {
1322:                             const r = b.getBoundingClientRect();
1323:                             if (r.width > 0 && r.height > 0) {
1324:                                 b.click();
1325:                                 return JSON.stringify({ok: true, x: r.left + r.width / 2, y: r.top + r.height / 2});
1326:                             }
1327:                         }
1328:                     }
1329:                     return JSON.stringify({ok: false});
1330:                 })()
1331:                 """
1332: 
1333:                 def _after_share(raw) -> None:
1334:                     try:
1335:                         info = _json.loads(raw) if isinstance(raw, str) else {}
1336:                     except Exception:
1337:                         info = {}
1338:                     if info.get("ok") and info.get("x") is not None:
1339:                         _send_trusted_click(float(info["x"]), float(info["y"]))
1340:                     QTimer.singleShot(4000, lambda: _wait_done(0))
1341: 
1342:                 page.runJavaScript(js_share, _after_share)
1343: 
1344:             cap_text = (nxt.caption or "").strip()
1345:             if not cap_text:
1346:                 _click_share()
1347:                 return
1348: 
1349:             cap_sel = """
1350:                 const box = document.querySelector(
1351:                     'div[aria-label*="Escreva uma legenda" i], ' +
1352:                     'div[aria-label*="Write a caption" i], ' +
1353:                     'div[contenteditable="true"][aria-label*="legenda" i], ' +
1354:                     'div[contenteditable="true"][aria-label*="caption" i], ' +
1355:                     'textarea[aria-label*="legenda" i], ' +
1356:                     'textarea[aria-label*="caption" i], ' +
1357:                     'div[contenteditable="true"][role="textbox"], ' +
1358:                     'div[role="textbox"]'
1359:                 );
1360:             """
1361: 
1362:             def _after_cap(inserted: bool) -> None:
1363:                 if not inserted:
1364:                     self._log("Aviso: caixa de legenda não encontrada; tentando compartilhar mesmo assim.")
1365:                 else:
1366:                     self._log("Legenda preenchida no editor do Instagram.")
1367:                 QTimer.singleShot(700, _click_share)
1368: 
1369:             _insert_text_with_fallback(cap_text, cap_sel, _after_cap)
1370: 
1371:         def _step_post_first_comment() -> None:
1372:             cmt_text = (nxt.first_comment or "").strip()
1373:             if not cmt_text:
1374:                 _finish_ok()
1375:                 return
1376: 
1377:             self._log("Postando primeiro comentário no Reel publicado...")
1378:             cmt_sel = """
1379:                 const box = document.querySelector(
1380:                     'textarea[aria-label*="Adicione um comentário" i], ' +
1381:                     'textarea[aria-label*="Add a comment" i], ' +
1382:                     'textarea[placeholder*="comentário" i], ' +
1383:                     'textarea[placeholder*="comment" i], ' +
1384:                     'div[contenteditable="true"][aria-label*="comentário" i], ' +
1385:                     'div[contenteditable="true"][aria-label*="comment" i]'
1386:                 );
1387:             """
1388: 
1389:             def _try_submit_comment(attempt: int) -> None:
1390:                 if self._cancelled:
1391:                     _finish_ok()
1392:                     return
1393: 
1394:                 def _after_cmt_insert(inserted: bool) -> None:
1395:                     if not inserted:
1396:                         if attempt == 0:
1397:                             # Fecha modal "Reel compartilhado" e navega para o perfil -> último reel
1398:                             js_nav_profile = """
1399:                             (() => {
1400:                                 const closeBtn = document.querySelector(
1401:                                     'svg[aria-label="Fechar" i], svg[aria-label="Close" i], ' +
1402:                                     'button[aria-label="Fechar" i], button[aria-label="Close" i]'
1403:                                 );
1404:                                 if (closeBtn) {
1405:                                     const btn = closeBtn.closest('button,div[role="button"]') || closeBtn;
1406:                                     btn.click();
1407:                                 }
1408:                                 const prof = document.querySelector(
1409:                                     'a[role="link"] svg[aria-label="Perfil" i], ' +
1410:                                     'a[role="link"] svg[aria-label="Profile" i], ' +
1411:                                     'a[role="link"] img[alt*="Foto do perfil" i], ' +
1412:                                     'a[role="link"] img[alt*="profile picture" i]'
1413:                                 );
1414:                                 if (prof) {
1415:                                     const a = prof.closest('a');
1416:                                     if (a) { a.click(); return 'profile'; }
1417:                                 }
1418:                                 return 'closed';
1419:                             })()
1420:                             """
1421: 
1422:                             def _after_nav(_res) -> None:
1423:                                 def _open_latest_reel() -> None:
1424:                                     js_open_reel = """
1425:                                     (() => {
1426:                                         const post = document.querySelector('a[href*="/reel/"], a[href*="/p/"]');
1427:                                         if (post) { post.click(); return true; }
1428:                                         return false;
1429:                                     })()
1430:                                     """
1431:                                     page.runJavaScript(
1432:                                         js_open_reel,
1433:                                         lambda _ok: QTimer.singleShot(2500, lambda: _try_submit_comment(1)),
1434:                                     )
1435: 
1436:                                 QTimer.singleShot(2500, _open_latest_reel)
1437: 
1438:                             page.runJavaScript(js_nav_profile, _after_nav)
1439:                             return
1440: 
1441:                         self._log("Aviso: campo de comentário não encontrado após publicar o Reel.")
1442:                         _finish_ok()
1443:                         return
1444: 
1445:                     def _click_post_btn() -> None:
1446:                         js_pub = """
1447:                         (() => {
1448:                             for (const b of document.querySelectorAll('button,div[role="button"],input[type="submit"]')) {
1449:                                 const t = (b.innerText || b.value || '').trim().toLowerCase();
1450:                                 if (t === 'publicar' || t === 'post') {
1451:                                     const r = b.getBoundingClientRect();
1452:                                     if (r.width > 0 && r.height > 0) {
1453:                                         b.click();
1454:                                         return JSON.stringify({ok: true, x: r.left + r.width / 2, y: r.top + r.height / 2});
1455:                                     }
1456:                                 }
1457:                             }
1458:                             return JSON.stringify({ok: false});
1459:                         })()
1460:                         """
1461: 
1462:                         def _after_pub(raw) -> None:
1463:                             try:
1464:                                 info = _json.loads(raw) if isinstance(raw, str) else {}
1465:                             except Exception:
1466:                                 info = {}
1467:                             if info.get("ok") and info.get("x") is not None:
1468:                                 _send_trusted_click(float(info["x"]), float(info["y"]))
1469:                                 self._log("✓ Primeiro comentário enviado.")
1470:                             else:
1471:                                 # Fallback: pressiona Enter no campo de comentário
1472:                                 try:
1473:                                     from PySide6.QtWidgets import QApplication
1474:                                     from PySide6.QtGui import QKeyEvent
1475:                                     from PySide6.QtCore import Qt, QEvent
1476:                                     target = self._web_view.focusProxy() or self._web_view
1477:                                     QApplication.postEvent(target, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier))
1478:                                     QApplication.postEvent(target, QKeyEvent(QEvent.Type.KeyRelease, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier))
1479:                                     self._log("✓ Primeiro comentário enviado (Enter).")
1480:                                 except Exception:
1481:                                     self._log("Aviso: botão 'Publicar' comentário não encontrado.")
1482:                             QTimer.singleShot(2200, _finish_ok)
1483: 
1484:                         page.runJavaScript(js_pub, _after_pub)
1485: 
1486:                     QTimer.singleShot(600, _click_post_btn)
1487: 
1488:                 _insert_text_with_fallback(cmt_text, cmt_sel, _after_cmt_insert)
1489: 
1490:             _try_submit_comment(0)
1491: 
1492:         def _wait_done(polls: int) -> None:
1493:             if self._cancelled:
1494:                 _finish_err("Cancelado pelo usuário.")
1495:                 return
1496:             js_chk = """
1497:             (() => {
1498:                 const body = (document.body && document.body.innerText ? document.body.innerText : '').toLowerCase();
1499:                 if (body.includes('seu reel foi compartilhado') || body.includes('sua publicação foi compartilhada') ||
1500:                     body.includes('your reel has been shared') || body.includes('your post has been shared')) {
1501:                     return 'done';
1502:                 }
1503:                 return body.slice(0, 1500);
1504:             })()
1505:             """
1506: 
1507:             def _after_chk(res) -> None:
1508:                 if res == "done" or polls >= 20:
1509:                     _step_post_first_comment()
1510:                 else:
1511:                     ch = ig_poster_browser.detect_challenge(self._web_view.url().toString(), str(res or ""))
1512:                     if ch:
1513:                         _finish_err(ch, is_chal=True)
1514:                     else:
1515:                         QTimer.singleShot(2500, lambda: _wait_done(polls + 1))
1516: 
1517:             page.runJavaScript(js_chk, _after_chk)
1518: 
1519:         def _after_create(ok) -> None:
1520:             if not ok:
1521:                 _finish_err("Botão 'Criar / Nova publicação' não encontrado. Verifique se a sessão está logada.", is_chal=True)
1522:                 return
1523:             QTimer.singleShot(1400, _step_select_file)
1524: 
1525:         page.runJavaScript(js_create, _after_create)
```

### Hotspot: Contrato completo da fila multi-conta e scheduler (`poster_queue.py`)
#### `poster_queue.py` (`L1–L527`)
```python
   1: """Fila de postagem em massa e motor de agendamento espaçado (Scheduler + Jitter)."""
   2: from __future__ import annotations
   3: 
   4: import json
   5: import os
   6: import random
   7: import re
   8: import threading
   9: import uuid
  10: from dataclasses import asdict, dataclass, field
  11: from datetime import datetime, timedelta
  12: from pathlib import Path
  13: 
  14: VALID_STATUSES = ("queued", "running", "posted", "failed", "paused")
  15: VALID_ACCOUNT_STATUSES = ("active", "paused", "checkpoint")
  16: 
  17: 
  18: def _norm_account_id(raw: str) -> str:
  19:     s = re.sub(r"[^a-zA-Z0-9_-]+", "-", (raw or "").strip().lstrip("@").lower()).strip("-")
  20:     return s or uuid.uuid4().hex[:8]
  21: 
  22: 
  23: @dataclass
  24: class AccountConfig:
  25:     account_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
  26:     handle: str = ""
  27:     label: str = ""
  28:     status: str = "active"  # active | paused | checkpoint
  29:     proxy_server: str = ""
  30:     block_heavy_media: bool = True
  31:     last_posted_at: str = ""
  32:     next_run_at: str = ""
  33: 
  34: 
  35: @dataclass
  36: class QueueItem:
  37:     id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
  38:     video_path: str = ""
  39:     caption: str = ""
  40:     first_comment: str = ""
  41:     status: str = "queued"  # queued | running | posted | failed | paused
  42:     assigned_account_id: str = ""
  43:     claim_token: str = ""
  44:     attempt_count: int = 0
  45:     scheduled_for: str = ""
  46:     posted_at: str = ""
  47:     error_log: str = ""
  48:     retries: int = 0
  49: 
  50: 
  51: @dataclass
  52: class SchedulerConfig:
  53:     min_interval_minutes: int = 60
  54:     max_interval_minutes: int = 90
  55:     jitter_seconds: int = 120
  56:     max_retries: int = 2
  57:     pause_on_challenge: bool = True
  58:     pause_on_error: bool = False
  59:     proxy_server: str = ""
  60:     block_heavy_media: bool = True
  61: 
  62: 
  63: class PostQueue:
  64:     """Gerencia a lista de vídeos para postagem, contas, distribuição e persistência JSON atômica."""
  65: 
  66:     def __init__(
  67:         self,
  68:         items: list[QueueItem] | None = None,
  69:         config: SchedulerConfig | None = None,
  70:         last_posted_at: str = "",
  71:         accounts: list[AccountConfig] | None = None,
  72:     ) -> None:
  73:         self._lock = threading.RLock()
  74:         self.items: list[QueueItem] = list(items or [])
  75:         self.config: SchedulerConfig = config or SchedulerConfig()
  76:         self.last_posted_at: str = last_posted_at
  77:         self.accounts: list[AccountConfig] = list(accounts or [])
  78: 
  79:     def add_videos(self, paths: list[str], default_caption: str = "") -> list[QueueItem]:
  80:         added: list[QueueItem] = []
  81:         with self._lock:
  82:             for p in paths:
  83:                 if not p:
  84:                     continue
  85:                 item = QueueItem(video_path=str(p), caption=default_caption)
  86:                 self.items.append(item)
  87:                 added.append(item)
  88:         return added
  89: 
  90:     def import_from_reelsproj(self, proj_path: str | Path, videos_dir: str | Path | None = None) -> list[QueueItem]:
  91:         """Importa itens de um .reelsproj, associando vídeos renderizados quando encontrados."""
  92:         p = Path(proj_path)
  93:         data = json.loads(p.read_text(encoding="utf-8"))
  94:         base = p.parent
  95:         search_dir = Path(videos_dir) if videos_dir else (base / "Reels Editados")
  96:         added: list[QueueItem] = []
  97: 
  98:         # 1) Itens do fluxo 'Criar em lote'
  99:         batch_items = ((data.get("info") or {}).get("batch") or {}).get("items") or []
 100:         for idx, raw in enumerate(batch_items, 1):
 101:             if not isinstance(raw, dict):
 102:                 continue
 103:             blocks = raw.get("text_blocks") or []
 104:             cap = "\n".join(str(b.get("text", "")).strip() for b in blocks if str(b.get("text", "")).strip())
 105:             if not cap:
 106:                 cap = str(raw.get("caption", "")).strip()
 107:             cand = search_dir / f"reel_lote_{idx:03d}.mp4"
 108:             vpath = str(cand) if cand.exists() else ""
 109:             if vpath:
 110:                 item = QueueItem(video_path=vpath, caption=cap)
 111:                 self.items.append(item)
 112:                 added.append(item)
 113: 
 114:         # 2) Itens do fluxo 'Trocar foto' (reels)
 115:         for raw in data.get("reels", []):
 116:             if not isinstance(raw, dict):
 117:                 continue
 118:             reel_rel = str(raw.get("reel", ""))
 119:             cap = str((raw.get("text") or {}).get("phrase", "")).strip()
 120:             reel_p = Path(reel_rel) if Path(reel_rel).is_absolute() else (base / reel_rel).resolve()
 121:             # Tenta achar versão editada na pasta de saída; senão usa o caminho do reel
 122:             edited = list(search_dir.glob(f"{reel_p.stem}*.mp4")) if search_dir.exists() else []
 123:             vpath = str(edited[0]) if edited else str(reel_p)
 124:             item = QueueItem(video_path=vpath, caption=cap)
 125:             self.items.append(item)
 126:             added.append(item)
 127: 
 128:         return added
 129: 
 130:     def move_up(self, idx: int) -> int:
 131:         if 0 < idx < len(self.items):
 132:             self.items[idx - 1], self.items[idx] = self.items[idx], self.items[idx - 1]
 133:             return idx - 1
 134:         return idx
 135: 
 136:     def move_down(self, idx: int) -> int:
 137:         if 0 <= idx < len(self.items) - 1:
 138:             self.items[idx + 1], self.items[idx] = self.items[idx], self.items[idx + 1]
 139:             return idx + 1
 140:         return idx
 141: 
 142:     def remove(self, idx: int) -> None:
 143:         if 0 <= idx < len(self.items):
 144:             self.items.pop(idx)
 145: 
 146:     def duplicate(self, idx: int) -> QueueItem | None:
 147:         if not (0 <= idx < len(self.items)):
 148:             return None
 149:         src = self.items[idx]
 150:         dup = QueueItem(
 151:             video_path=src.video_path,
 152:             caption=src.caption,
 153:             first_comment=src.first_comment,
 154:             status="queued",
 155:         )
 156:         self.items.insert(idx + 1, dup)
 157:         return dup
 158: 
 159:     def next_pending(self, account_id: str = "") -> QueueItem | None:
 160:         with self._lock:
 161:             for it in self.items:
 162:                 if it.status in ("queued", "paused"):
 163:                     if account_id and it.assigned_account_id and it.assigned_account_id != account_id:
 164:                         continue
 165:                     return it
 166:             return None
 167: 
 168:     # ---------- Gestão Multi-Contas ----------
 169: 
 170:     def active_accounts(self) -> list[AccountConfig]:
 171:         with self._lock:
 172:             return [a for a in self.accounts if a.status == "active"]
 173: 
 174:     def get_account(self, account_id: str) -> AccountConfig | None:
 175:         with self._lock:
 176:             for a in self.accounts:
 177:                 if a.account_id == account_id:
 178:                     return a
 179:             return None
 180: 
 181:     def add_account(
 182:         self,
 183:         handle: str,
 184:         label: str = "",
 185:         proxy_server: str = "",
 186:         block_heavy_media: bool = True,
 187:         account_id: str = "",
 188:     ) -> AccountConfig:
 189:         with self._lock:
 190:             aid = _norm_account_id(account_id or handle or label)
 191:             existing = {a.account_id for a in self.accounts}
 192:             base = aid
 193:             i = 2
 194:             while aid in existing:
 195:                 aid = f"{base}-{i}"
 196:                 i += 1
 197:             acc = AccountConfig(
 198:                 account_id=aid,
 199:                 handle=handle.strip(),
 200:                 label=(label or handle or aid).strip(),
 201:                 status="active",
 202:                 proxy_server=proxy_server.strip(),
 203:                 block_heavy_media=bool(block_heavy_media),
 204:             )
 205:             self.accounts.append(acc)
 206:             return acc
 207: 
 208:     def remove_account(self, account_id: str, redistribute: bool = True) -> bool:
 209:         with self._lock:
 210:             idx = next((i for i, a in enumerate(self.accounts) if a.account_id == account_id), -1)
 211:             if idx < 0:
 212:                 return False
 213:             self.accounts.pop(idx)
 214:             for it in self.items:
 215:                 if it.assigned_account_id == account_id and it.status not in ("running", "posted"):
 216:                     it.assigned_account_id = ""
 217:             if redistribute:
 218:                 self.distribute_pending(only_unassigned=True)
 219:             return True
 220: 
 221:     def set_account_status(self, account_id: str, status: str, redistribute: bool = True) -> bool:
 222:         if status not in VALID_ACCOUNT_STATUSES:
 223:             return False
 224:         with self._lock:
 225:             acc = self.get_account(account_id)
 226:             if acc is None:
 227:                 return False
 228:             acc.status = status
 229:             if status in ("paused", "checkpoint") and redistribute:
 230:                 self.redistribute_from_account(account_id)
 231:             return True
 232: 
 233:     def _is_video_busy_elsewhere(self, video_path: str, exclude_item_id: str = "") -> bool:
 234:         if not video_path:
 235:             return False
 236:         for it in self.items:
 237:             if it.id == exclude_item_id:
 238:                 continue
 239:             if it.video_path == video_path and it.status == "running":
 240:                 return True
 241:         return False
 242: 
 243:     def distribute_pending(self, only_unassigned: bool = False) -> int:
 244:         """Distribui itens pendentes (queued/paused) por menor carga entre contas active."""
 245:         with self._lock:
 246:             actives = [a for a in self.accounts if a.status == "active"]
 247:             if not actives:
 248:                 return 0
 249:             active_ids = {a.account_id for a in actives}
 250:             loads: dict[str, int] = {a.account_id: 0 for a in actives}
 251: 
 252:             for it in self.items:
 253:                 if it.status in ("queued", "paused", "running") and it.assigned_account_id in active_ids:
 254:                     if not only_unassigned or it.status == "running":
 255:                         if only_unassigned:
 256:                             loads[it.assigned_account_id] += 1
 257: 
 258:             if not only_unassigned:
 259:                 # Mantém carga apenas dos itens já em running; redistribui os queued/paused por menor carga
 260:                 loads = {a.account_id: 0 for a in actives}
 261:                 for it in self.items:
 262:                     if it.status == "running" and it.assigned_account_id in active_ids:
 263:                         loads[it.assigned_account_id] += 1
 264: 
 265:             changed = 0
 266:             seen_videos_active: set[str] = {
 267:                 it.video_path
 268:                 for it in self.items
 269:                 if it.video_path and it.status in ("running", "queued", "paused") and it.assigned_account_id in active_ids
 270:                 and (only_unassigned or it.status == "running")
 271:             }
 272: 
 273:             for it in self.items:
 274:                 if it.status not in ("queued", "paused"):
 275:                     continue  # Nunca reatribui running ou posted
 276:                 if only_unassigned and it.assigned_account_id in active_ids:
 277:                     continue
 278:                 if not only_unassigned and it.video_path and it.video_path in seen_videos_active:
 279:                     # Evita duplicidade de vídeo em duas contas no mesmo ciclo
 280:                     it.assigned_account_id = ""
 281:                     continue
 282:                 target_id = min(loads, key=lambda aid: loads[aid])
 283:                 if it.assigned_account_id != target_id:
 284:                     changed += 1
 285:                 it.assigned_account_id = target_id
 286:                 loads[target_id] += 1
 287:                 if it.video_path:
 288:                     seen_videos_active.add(it.video_path)
 289:             return changed
 290: 
 291:     def redistribute_from_account(self, account_id: str) -> int:
 292:         """Libera itens queued/paused da conta afetada e redistribui entre contas active."""
 293:         with self._lock:
 294:             for it in self.items:
 295:                 if it.assigned_account_id == account_id and it.status in ("queued", "paused"):
 296:                     it.assigned_account_id = ""
 297:             return self.distribute_pending(only_unassigned=True)
 298: 
 299:     def claim_next_for_account(self, account_id: str) -> QueueItem | None:
 300:         """Reserva atomicamente o próximo item da conta para execução sem duplicidade."""
 301:         with self._lock:
 302:             acc = self.get_account(account_id)
 303:             if acc is not None and acc.status != "active":
 304:                 return None
 305:             for it in self.items:
 306:                 if it.status not in ("queued", "paused"):
 307:                     continue
 308:                 if it.assigned_account_id and it.assigned_account_id != account_id:
 309:                     continue
 310:                 if self._is_video_busy_elsewhere(it.video_path, exclude_item_id=it.id):
 311:                     continue
 312:                 it.assigned_account_id = account_id
 313:                 it.status = "running"
 314:                 it.claim_token = uuid.uuid4().hex[:12]
 315:                 it.attempt_count += 1
 316:                 it.retries = max(0, it.attempt_count - 1)
 317:                 return it
 318:             return None
 319: 
 320:     def release_claim(
 321:         self,
 322:         item_id: str,
 323:         claim_token: str,
 324:         new_status: str,
 325:         error_log: str = "",
 326:         posted_at: str = "",
 327:     ) -> bool:
 328:         if new_status not in VALID_STATUSES:
 329:             return False
 330:         with self._lock:
 331:             for it in self.items:
 332:                 if it.id != item_id:
 333:                     continue
 334:                 if it.claim_token and claim_token and it.claim_token != claim_token:
 335:                     return False
 336:                 it.status = new_status
 337:                 it.claim_token = ""
 338:                 if error_log:
 339:                     it.error_log = error_log
 340:                 if new_status == "posted":
 341:                     ts = posted_at or datetime.now().isoformat(timespec="seconds")
 342:                     it.posted_at = ts
 343:                     self.last_posted_at = ts
 344:                     acc = self.get_account(it.assigned_account_id)
 345:                     if acc is not None:
 346:                         acc.last_posted_at = ts
 347:                 return True
 348:             return False
 349: 
 350:     # ---------- Scheduler e Atraso ----------
 351: 
 352:     def compute_next_delay_seconds(self, rng: random.Random | None = None) -> int:
 353:         r = rng or random
 354:         lo = max(1, int(self.config.min_interval_minutes)) * 60
 355:         hi = max(lo, int(self.config.max_interval_minutes) * 60)
 356:         base = r.randint(lo, hi)
 357:         jit = max(0, int(self.config.jitter_seconds))
 358:         delta = r.randint(-jit, jit) if jit > 0 else 0
 359:         return max(10, base + delta)
 360: 
 361:     def apply_comment_to_all(self, comment: str, only_pending: bool = False) -> int:
 362:         with self._lock:
 363:             count = 0
 364:             for it in self.items:
 365:                 if only_pending and it.status not in ("queued", "paused"):
 366:                     continue
 367:                 it.first_comment = comment
 368:                 count += 1
 369:             return count
 370: 
 371:     def get_last_posted_at(self, account_id: str = "") -> datetime | None:
 372:         with self._lock:
 373:             candidates: list[datetime] = []
 374:             if account_id:
 375:                 acc = self.get_account(account_id)
 376:                 if acc is not None and acc.last_posted_at:
 377:                     try:
 378:                         candidates.append(datetime.fromisoformat(acc.last_posted_at))
 379:                     except ValueError:
 380:                         pass
 381:                 for it in self.items:
 382:                     if it.assigned_account_id == account_id and it.posted_at:
 383:                         try:
 384:                             candidates.append(datetime.fromisoformat(it.posted_at))
 385:                         except ValueError:
 386:                             pass
 387:                 return max(candidates) if candidates else None
 388: 
 389:             if self.last_posted_at:
 390:                 try:
 391:                     candidates.append(datetime.fromisoformat(self.last_posted_at))
 392:                 except ValueError:
 393:                     pass
 394:             for acc in self.accounts:
 395:                 if acc.last_posted_at:
 396:                     try:
 397:                         candidates.append(datetime.fromisoformat(acc.last_posted_at))
 398:                     except ValueError:
 399:                         pass
 400:             for it in self.items:
 401:                 if it.posted_at:
 402:                     try:
 403:                         candidates.append(datetime.fromisoformat(it.posted_at))
 404:                     except ValueError:
 405:                         pass
 406:             return max(candidates) if candidates else None
 407: 
 408:     def is_overdue_for_post(self, now: datetime | None = None, account_id: str = "") -> tuple[bool, int]:
 409:         """Retorna (True, minutos_passados) se o tempo desde o último post for >= max_interval_minutes."""
 410:         last_dt = self.get_last_posted_at(account_id=account_id)
 411:         if last_dt is None:
 412:             return False, 0
 413:         ref = now or datetime.now()
 414:         elapsed_sec = (ref - last_dt).total_seconds()
 415:         max_sec = max(1, int(self.config.max_interval_minutes)) * 60
 416:         return elapsed_sec >= max_sec, max(0, int(elapsed_sec // 60))
 417: 
 418:     def schedule_next_item(
 419:         self,
 420:         now: datetime | None = None,
 421:         rng: random.Random | None = None,
 422:         account_id: str = "",
 423:     ) -> tuple[QueueItem | None, int]:
 424:         with self._lock:
 425:             nxt = self.next_pending(account_id=account_id)
 426:             if nxt is None:
 427:                 return None, 0
 428:             delay = self.compute_next_delay_seconds(rng=rng)
 429:             ref = now or datetime.now()
 430:             last_dt = self.get_last_posted_at(account_id=account_id)
 431:             if last_dt is not None:
 432:                 elapsed = max(0.0, (ref - last_dt).total_seconds())
 433:                 delay = max(10, int(delay - elapsed))
 434:             sched_iso = (ref + timedelta(seconds=delay)).isoformat(timespec="seconds")
 435:             nxt.scheduled_for = sched_iso
 436:             if account_id:
 437:                 acc = self.get_account(account_id)
 438:                 if acc is not None:
 439:                     acc.next_run_at = sched_iso
 440:             return nxt, delay
 441: 
 442:     # ---------- Persistência Atômica ----------
 443: 
 444:     def save_accounts(self, path: str | Path) -> None:
 445:         with self._lock:
 446:             p = Path(path)
 447:             p.parent.mkdir(parents=True, exist_ok=True)
 448:             payload = {
 449:                 "versao": 1,
 450:                 "accounts": [asdict(a) for a in self.accounts],
 451:             }
 452:             tmp = p.with_suffix(p.suffix + ".tmp")
 453:             tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
 454:             os.replace(tmp, p)
 455: 
 456:     @classmethod
 457:     def load_accounts(cls, path: str | Path) -> list[AccountConfig]:
 458:         p = Path(path)
 459:         if not p.exists():
 460:             return []
 461:         data = json.loads(p.read_text(encoding="utf-8"))
 462:         acc_fields = set(AccountConfig.__dataclass_fields__.keys())
 463:         out: list[AccountConfig] = []
 464:         for raw in data.get("accounts", []):
 465:             if not isinstance(raw, dict):
 466:                 continue
 467:             clean = {k: v for k, v in raw.items() if k in acc_fields}
 468:             st = clean.get("status", "active")
 469:             clean["status"] = st if st in VALID_ACCOUNT_STATUSES else "active"
 470:             out.append(AccountConfig(**clean))
 471:         return out
 472: 
 473:     def save(self, path: str | Path) -> None:
 474:         with self._lock:
 475:             p = Path(path)
 476:             p.parent.mkdir(parents=True, exist_ok=True)
 477:             last_dt = self.get_last_posted_at()
 478:             payload = {
 479:                 "versao": 2,
 480:                 "last_posted_at": last_dt.isoformat(timespec="seconds") if last_dt else self.last_posted_at,
 481:                 "config": asdict(self.config),
 482:                 "accounts": [asdict(a) for a in self.accounts],
 483:                 "items": [asdict(it) for it in self.items],
 484:             }
 485:             tmp = p.with_suffix(p.suffix + ".tmp")
 486:             tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
 487:             os.replace(tmp, p)
 488: 
 489:     @classmethod
 490:     def load(cls, path: str | Path) -> "PostQueue":
 491:         p = Path(path)
 492:         if not p.exists():
 493:             return cls()
 494:         data = json.loads(p.read_text(encoding="utf-8"))
 495:         cfg_raw = data.get("config") or {}
 496:         cfg_fields = set(SchedulerConfig.__dataclass_fields__.keys())
 497:         cfg = SchedulerConfig(**{k: v for k, v in cfg_raw.items() if k in cfg_fields})
 498: 
 499:         acc_fields = set(AccountConfig.__dataclass_fields__.keys())
 500:         accounts: list[AccountConfig] = []
 501:         for raw in data.get("accounts", []):
 502:             if not isinstance(raw, dict):
 503:                 continue
 504:             clean_a = {k: v for k, v in raw.items() if k in acc_fields}
 505:             st_a = clean_a.get("status", "active")
 506:             clean_a["status"] = st_a if st_a in VALID_ACCOUNT_STATUSES else "active"
 507:             accounts.append(AccountConfig(**clean_a))
 508: 
 509:         item_fields = set(QueueItem.__dataclass_fields__.keys())
 510:         items: list[QueueItem] = []
 511:         for raw in data.get("items", []):
 512:             if not isinstance(raw, dict):
 513:                 continue
 514:             st = raw.get("status", "queued")
 515:             # Se fechou no meio de um envio, volta para queued para não travar
 516:             if st == "running":
 517:                 st = "queued"
 518:             clean = {k: v for k, v in raw.items() if k in item_fields}
 519:             clean["status"] = st if st in VALID_STATUSES else "queued"
 520:             clean["claim_token"] = ""
 521:             items.append(QueueItem(**clean))
 522:         return cls(
 523:             items=items,
 524:             config=cfg,
 525:             last_posted_at=str(data.get("last_posted_at", "")),
 526:             accounts=accounts,
 527:         )
```

### Hotspot: Driver Playwright e detecção de challenge (`ig_poster_browser.py`)
#### `ig_poster_browser.py` (`L1–L435`)
```python
   1: """Automação de navegador persistente para publicação de Instagram Reels.
   2: 
   3: Suporta dois backends:
   4: 1) Navegador Embutido QtWebEngine (dentro da aba do app, se PySide6-Addons estiver instalado).
   5: 2) Playwright Chromium persistente (`user_data_dir` isolado por conta/perfil).
   6: 
   7: Inclui:
   8: - Sessão persistente (cookies/localStorage salvos entre execuções)
   9: - Proxy opcional e bloqueio opcional de mídias pesadas fora do fluxo de upload
  10: - Detecção de desafio/checkpoint/bloqueio temporário (pausa automática da fila)
  11: - Retry automático com backoff em falhas transitórias de UI/timeout
  12: """
  13: from __future__ import annotations
  14: 
  15: import time
  16: from pathlib import Path
  17: from typing import Callable, Protocol
  18: 
  19: import poster_queue
  20: 
  21: IG_URL = "https://www.instagram.com/"
  22: 
  23: _CHALLENGE_URL_PARTS = ("/challenge/", "/accounts/suspended/", "/accounts/login", "/two_factor")
  24: _CHALLENGE_TEXT_PARTS = (
  25:     "suspicious login",
  26:     "confirm it's you",
  27:     "confirme que é você",
  28:     "atividade suspeita",
  29:     "try again later",
  30:     "tente novamente mais tarde",
  31:     "action blocked",
  32:     "ação bloqueada",
  33:     "we restrict certain activity",
  34:     "restringimos determinadas atividades",
  35:     "help us confirm",
  36: )
  37: 
  38: 
  39: class ChallengeDetected(RuntimeError):
  40:     """Levantado quando o Instagram exibe checkpoint, 2FA, login expirado ou bloqueio."""
  41: 
  42: 
  43: class PostDriver(Protocol):
  44:     def upload_reel(
  45:         self,
  46:         video_path: str,
  47:         caption: str,
  48:         first_comment: str = "",
  49:         status_cb: Callable[[str], None] | None = None,
  50:     ) -> None: ...
  51: 
  52: 
  53: def detect_challenge(url: str, body_text: str = "") -> str | None:
  54:     """Retorna descrição do bloqueio/desafio caso detectado na URL ou texto da página."""
  55:     u = (url or "").lower()
  56:     for part in _CHALLENGE_URL_PARTS:
  57:         if part in u:
  58:             if "login" in part or "two_factor" in part:
  59:                 return "Sessão expirada ou login/2FA pendente no Instagram."
  60:             return f"Checkpoint/bloqueio detectado na URL ({part})."
  61:     low = (body_text or "").lower()
  62:     for phrase in _CHALLENGE_TEXT_PARTS:
  63:         if phrase in low:
  64:             return f"Desafio ou bloqueio temporário detectado: '{phrase}'."
  65:     return None
  66: 
  67: 
  68: def publish_with_retries(
  69:     driver: PostDriver,
  70:     item: poster_queue.QueueItem,
  71:     config: poster_queue.SchedulerConfig,
  72:     log_cb: Callable[[str], None] | None = None,
  73:     status_cb: Callable[[str], None] | None = None,
  74:     cancel_cb: Callable[[], bool] | None = None,
  75: ) -> None:
  76:     """Executa upload_reel com até `config.max_retries` tentativas e backoff.
  77:     Propaga `ChallengeDetected` imediatamente sem retentar para pausar a fila com segurança.
  78:     """
  79:     vpath = Path(item.video_path)
  80:     if not vpath.is_file():
  81:         raise FileNotFoundError(f"Arquivo de vídeo não encontrado: {item.video_path}")
  82: 
  83:     attempts = max(1, int(config.max_retries) + 1)
  84:     last_exc: Exception | None = None
  85:     for attempt in range(1, attempts + 1):
  86:         if cancel_cb and cancel_cb():
  87:             raise RuntimeError("Operação cancelada pelo usuário.")
  88:         try:
  89:             if log_cb:
  90:                 log_cb(f"Tentativa {attempt}/{attempts} para {vpath.name}…")
  91:             driver.upload_reel(
  92:                 str(vpath),
  93:                 item.caption,
  94:                 item.first_comment,
  95:                 status_cb=status_cb,
  96:             )
  97:             return
  98:         except ChallengeDetected:
  99:             raise
 100:         except Exception as exc:
 101:             last_exc = exc
 102:             item.retries = attempt
 103:             if log_cb:
 104:                 log_cb(f"Falha na tentativa {attempt}/{attempts}: {exc}")
 105:             if attempt < attempts:
 106:                 wait_s = min(15, 3 * attempt)
 107:                 if log_cb:
 108:                     log_cb(f"Aguardando {wait_s}s antes de tentar novamente…")
 109:                 time.sleep(wait_s)
 110:     assert last_exc is not None
 111:     raise last_exc
 112: 
 113: 
 114: def has_qt_webengine() -> bool:
 115:     try:
 116:         from PySide6.QtWebEngineWidgets import QWebEngineView  # noqa: F401
 117:         return True
 118:     except Exception:
 119:         return False
 120: 
 121: 
 122: def has_playwright() -> bool:
 123:     try:
 124:         import playwright.sync_api  # noqa: F401
 125:         return True
 126:     except Exception:
 127:         return False
 128: 
 129: 
 130: class PlaywrightInstagramDriver:
 131:     """Driver persistente usando Playwright Chromium (`user_data_dir` isolado por sessão).
 132: 
 133:     Todas as chamadas ao Playwright rodam numa única thread dedicada para respeitar
 134:     a afinidade de thread do greenlet mesmo quando acionado por Workers do Qt.
 135:     """
 136: 
 137:     def __init__(
 138:         self,
 139:         session_dir: str | Path,
 140:         proxy_server: str = "",
 141:         block_heavy_media: bool = True,
 142:         headless: bool = False,
 143:     ) -> None:
 144:         import queue
 145:         import threading
 146: 
 147:         self.session_dir = Path(session_dir)
 148:         self.session_dir.mkdir(parents=True, exist_ok=True)
 149:         self.proxy_server = proxy_server.strip()
 150:         self.block_heavy_media = block_heavy_media
 151:         self.headless = headless
 152:         self._pw = None
 153:         self._ctx = None
 154:         self._page = None
 155:         self._uploading = False
 156:         self._cmd_q: queue.Queue = queue.Queue()
 157:         self._thread: threading.Thread | None = None
 158: 
 159:     def _ensure_thread(self) -> None:
 160:         import threading
 161: 
 162:         if self._thread is not None and self._thread.is_alive():
 163:             return
 164: 
 165:         def _loop() -> None:
 166:             while True:
 167:                 item = self._cmd_q.get()
 168:                 if item is None:
 169:                     self._close_impl()
 170:                     break
 171:                 fn, done_ev, box = item
 172:                 try:
 173:                     box["res"] = fn()
 174:                 except BaseException as exc:
 175:                     box["err"] = exc
 176:                 finally:
 177:                     done_ev.set()
 178: 
 179:         self._thread = threading.Thread(target=_loop, name="PlaywrightDriver", daemon=True)
 180:         self._thread.start()
 181: 
 182:     def _call(self, fn):
 183:         import threading
 184: 
 185:         self._ensure_thread()
 186:         ev = threading.Event()
 187:         box: dict = {}
 188:         self._cmd_q.put((fn, ev, box))
 189:         ev.wait()
 190:         if "err" in box:
 191:             raise box["err"]
 192:         return box.get("res")
 193: 
 194:     def _ensure_open_impl(self) -> None:
 195:         if self._page is not None:
 196:             try:
 197:                 if not self._page.is_closed():
 198:                     return
 199:             except Exception:
 200:                 pass
 201:             self._close_impl()
 202:         from playwright.sync_api import sync_playwright
 203: 
 204:         self._pw = sync_playwright().start()
 205:         kwargs: dict = {
 206:             "user_data_dir": str(self.session_dir),
 207:             "headless": self.headless,
 208:             "viewport": {"width": 1200, "height": 820},
 209:             "args": ["--disable-blink-features=AutomationControlled"],
 210:         }
 211:         if self.proxy_server:
 212:             kwargs["proxy"] = {"server": self.proxy_server}
 213:         self._ctx = self._pw.chromium.launch_persistent_context(**kwargs)
 214:         self._page = self._ctx.pages[0] if self._ctx.pages else self._ctx.new_page()
 215: 
 216:         if self.block_heavy_media:
 217:             def _route_handler(route) -> None:
 218:                 if not self._uploading and route.request.resource_type in ("media", "font"):
 219:                     route.abort()
 220:                 else:
 221:                     route.continue_()
 222:             self._page.route("**/*", _route_handler)
 223: 
 224:     def ensure_open(self) -> None:
 225:         self._call(self._ensure_open_impl)
 226: 
 227:     def open_login(self) -> None:
 228:         def _do() -> None:
 229:             self._ensure_open_impl()
 230:             assert self._page is not None
 231:             self._page.goto(IG_URL, wait_until="domcontentloaded", timeout=30000)
 232:         self._call(_do)
 233: 
 234:     def check_session(self) -> tuple[bool, str]:
 235:         def _do() -> tuple[bool, str]:
 236:             self._ensure_open_impl()
 237:             assert self._page is not None
 238:             self._page.goto(IG_URL, wait_until="domcontentloaded", timeout=30000)
 239:             self._page.wait_for_timeout(1800)
 240:             txt = self._page.inner_text("body") if self._page.locator("body").count() else ""
 241:             ch = detect_challenge(self._page.url, txt)
 242:             if ch:
 243:                 return False, ch
 244:             return True, "Sessão ativa no Instagram."
 245:         return self._call(_do)
 246: 
 247:     def _assert_safe(self) -> None:
 248:         assert self._page is not None
 249:         txt = ""
 250:         try:
 251:             txt = self._page.inner_text("body")[:2000]
 252:         except Exception:
 253:             pass
 254:         ch = detect_challenge(self._page.url, txt)
 255:         if ch:
 256:             raise ChallengeDetected(ch)
 257: 
 258:     def upload_reel(
 259:         self,
 260:         video_path: str,
 261:         caption: str,
 262:         first_comment: str = "",
 263:         status_cb: Callable[[str], None] | None = None,
 264:     ) -> None:
 265:         return self._call(lambda: self._upload_reel_impl(video_path, caption, first_comment, status_cb))
 266: 
 267:     def _upload_reel_impl(
 268:         self,
 269:         video_path: str,
 270:         caption: str,
 271:         first_comment: str = "",
 272:         status_cb: Callable[[str], None] | None = None,
 273:     ) -> None:
 274:         self._ensure_open_impl()
 275:         assert self._page is not None
 276:         p = self._page
 277:         self._uploading = True
 278:         try:
 279:             if status_cb:
 280:                 status_cb("Fazendo upload")
 281:             p.goto(IG_URL, wait_until="domcontentloaded", timeout=30000)
 282:             p.wait_for_timeout(2000)
 283:             self._assert_safe()
 284: 
 285:             # 1) Abrir modal de criação ("Criar" / "New post")
 286:             create_selectors = [
 287:                 'svg[aria-label="New post"]',
 288:                 'svg[aria-label="Nova publicação"]',
 289:                 '[aria-label="New post"]',
 290:                 '[aria-label="Nova publicação"]',
 291:                 'a:has-text("Criar")',
 292:                 'a:has-text("Create")',
 293:                 'span:has-text("Criar")',
 294:                 'span:has-text("Create")',
 295:             ]
 296:             clicked = False
 297:             for sel in create_selectors:
 298:                 loc = p.locator(sel).first
 299:                 if loc.count() > 0:
 300:                     loc.click(timeout=5000)
 301:                     clicked = True
 302:                     break
 303:             if not clicked:
 304:                 raise RuntimeError("Botão 'Criar / New post' não encontrado no Instagram.")
 305: 
 306:             p.wait_for_timeout(1200)
 307:             # Submenu opcional "Post" / "Publicação" / "Reel"
 308:             for sub in ('span:has-text("Publicação")', 'span:has-text("Post")', 'span:has-text("Reel")'):
 309:                 loc = p.locator(sub).first
 310:                 if loc.count() > 0 and loc.is_visible():
 311:                     try:
 312:                         loc.click(timeout=2000)
 313:                         break
 314:                     except Exception:
 315:                         pass
 316: 
 317:             # 2) Injetar vídeo no input[type="file"]
 318:             file_input = p.locator('input[type="file"]').first
 319:             file_input.wait_for(state="attached", timeout=10000)
 320:             file_input.set_input_files(video_path)
 321:             p.wait_for_timeout(3500)
 322:             self._assert_safe()
 323: 
 324:             # 2.5) Selecionar proporção "Original" no corte antes de avançar
 325:             for crop_sel in (
 326:                 'svg[aria-label="Selecionar corte"]',
 327:                 'svg[aria-label="Select crop"]',
 328:                 '[aria-label*="corte" i]',
 329:                 '[aria-label*="crop" i]',
 330:             ):
 331:                 cloc = p.locator(crop_sel).first
 332:                 if cloc.count() > 0 and cloc.is_visible():
 333:                     cloc.click(timeout=3000)
 334:                     p.wait_for_timeout(700)
 335:                     orig = p.locator('span:text-is("Original"), button:has-text("Original"), div[role="button"]:has-text("Original")').first
 336:                     if orig.count() > 0 and orig.is_visible():
 337:                         orig.click(timeout=3000)
 338:                         p.wait_for_timeout(600)
 339:                     break
 340: 
 341:             # 3) Avançar telas de corte / filtros ("Avançar" / "Next")
 342:             for _ in range(3):
 343:                 advanced = False
 344:                 for nxt in ('button:has-text("Avançar")', 'button:has-text("Next")', 'div[role="button"]:has-text("Avançar")', 'div[role="button"]:has-text("Next")'):
 345:                     loc = p.locator(nxt).first
 346:                     if loc.count() > 0 and loc.is_visible():
 347:                         loc.click(timeout=5000)
 348:                         p.wait_for_timeout(1800)
 349:                         advanced = True
 350:                         break
 351:                 if not advanced:
 352:                     break
 353: 
 354:             # 4) Preencher legenda
 355:             if caption.strip():
 356:                 cap_selectors = [
 357:                     'div[aria-label*="Escreva uma legenda"]',
 358:                     'div[aria-label*="Write a caption"]',
 359:                     'textarea[aria-label*="legenda"]',
 360:                     'textarea[aria-label*="caption"]',
 361:                     'div[role="textbox"]',
 362:                 ]
 363:                 for sel in cap_selectors:
 364:                     loc = p.locator(sel).first
 365:                     if loc.count() > 0 and loc.is_visible():
 366:                         loc.click(timeout=4000)
 367:                         p.keyboard.type(caption, delay=12)
 368:                         break
 369: 
 370:             # 5) Publicar ("Compartilhar" / "Share")
 371:             if status_cb:
 372:                 status_cb("Publicando")
 373:             shared = False
 374:             for sh in ('button:has-text("Compartilhar")', 'button:has-text("Share")', 'div[role="button"]:has-text("Compartilhar")', 'div[role="button"]:has-text("Share")'):
 375:                 loc = p.locator(sh).first
 376:                 if loc.count() > 0 and loc.is_visible():
 377:                     loc.click(timeout=6000)
 378:                     shared = True
 379:                     break
 380:             if not shared:
 381:                 raise RuntimeError("Botão 'Compartilhar / Share' não encontrado.")
 382: 
 383:             # Aguardar confirmação (até 90s para upload + processamento do vídeo)
 384:             for _ in range(45):
 385:                 p.wait_for_timeout(2000)
 386:                 self._assert_safe()
 387:                 body = ""
 388:                 try:
 389:                     body = p.inner_text("body").lower()
 390:                 except Exception:
 391:                     pass
 392:                 if any(ok in body for ok in ("seu reel foi compartilhado", "sua publicação foi compartilhada", "your reel has been shared", "your post has been shared")):
 393:                     break
 394: 
 395:             # 6) Comentário inicial opcional
 396:             if first_comment.strip():
 397:                 p.wait_for_timeout(2000)
 398:                 for csel in ('textarea[aria-label*="Adicione um comentário"]', 'textarea[aria-label*="Add a comment"]', 'textarea[placeholder*="comentário"]', 'textarea[placeholder*="comment"]'):
 399:                     loc = p.locator(csel).first
 400:                     if loc.count() > 0 and loc.is_visible():
 401:                         loc.click(timeout=4000)
 402:                         p.keyboard.type(first_comment, delay=12)
 403:                         p.keyboard.press("Enter")
 404:                         p.wait_for_timeout(1500)
 405:                         break
 406:         except Exception as exc:
 407:             msg = str(exc).lower()
 408:             if "closed" in msg or "target" in msg:
 409:                 self._close_impl()
 410:             raise
 411:         finally:
 412:             self._uploading = False
 413: 
 414:     def _close_impl(self) -> None:
 415:         try:
 416:             if self._ctx is not None:
 417:                 self._ctx.close()
 418:         except Exception:
 419:             pass
 420:         try:
 421:             if self._pw is not None:
 422:                 self._pw.stop()
 423:         except Exception:
 424:             pass
 425:         self._ctx = None
 426:         self._page = None
 427:         self._pw = None
 428: 
 429:     def close(self) -> None:
 430:         if self._thread is not None and self._thread.is_alive():
 431:             self._cmd_q.put(None)
 432:             self._thread.join(timeout=5)
 433:         else:
 434:             self._close_impl()
 435:         self._thread = None
```

### Hotspot: UI completa do Google Flow (`flow_ui.py`)
#### `flow_ui.py` (`L1–L420`)
```python
   1: """Aba ⚡ Automação Flow: geração em massa no Google Flow usando Folha + Foto 3x4 + Referências."""
   2: from __future__ import annotations
   3: 
   4: from datetime import datetime
   5: from pathlib import Path
   6: 
   7: from PySide6.QtCore import QSize, Qt, QThreadPool, QTimer, Signal
   8: from PySide6.QtGui import QIcon, QPixmap
   9: from PySide6.QtWidgets import (
  10:     QCheckBox,
  11:     QComboBox,
  12:     QFileDialog,
  13:     QFrame,
  14:     QHBoxLayout,
  15:     QLabel,
  16:     QLineEdit,
  17:     QListWidget,
  18:     QListWidgetItem,
  19:     QMessageBox,
  20:     QPlainTextEdit,
  21:     QProgressBar,
  22:     QPushButton,
  23:     QSpinBox,
  24:     QSplitter,
  25:     QTextEdit,
  26:     QVBoxLayout,
  27:     QWidget,
  28: )
  29: 
  30: import flow_browser
  31: import flow_queue
  32: import gemini_helper
  33: import profiles
  34: import ui_common
  35: 
  36: RAIZ = Path(__file__).resolve().parent
  37: IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
  38: 
  39: 
  40: class FlowAutomationPage(QWidget):
  41:     """Automação em lote no Google Flow (Folha + 3x4 da modelo + lote de referências)."""
  42: 
  43:     profile_updated = Signal(object)
  44:     _log_signal = Signal(str)
  45: 
  46:     def __init__(self, parent: QWidget | None = None) -> None:
  47:         super().__init__(parent)
  48:         self._log_signal.connect(self._log)
  49:         self.profile: profiles.ModelProfile | None = None
  50:         self.queue = flow_queue.FlowQueue()
  51:         self.queue_file: Path = RAIZ / "edicoes" / "flow_queue.json"
  52:         self.pool = QThreadPool.globalInstance()
  53:         self._active_workers: list[ui_common.Worker] = []
  54:         self._driver: flow_browser.PlaywrightFlowDriver | None = None
  55:         self._thumb_cache: dict[tuple[str, int, int], QIcon] = {}
  56: 
  57:         self._current_idx: int = -1
  58:         self._running_queue: bool = False
  59:         self._generating_now: bool = False
  60:         self._paused: bool = False
  61:         self._cancelled: bool = False
  62:         self._countdown_sec: int = 0
  63:         self._syncing_ui: bool = False
  64: 
  65:         self._tick_timer = QTimer(self)
  66:         self._tick_timer.setInterval(1000)
  67:         self._tick_timer.timeout.connect(self._on_tick)
  68: 
  69:         outer = QVBoxLayout(self)
  70:         outer.setContentsMargins(0, 0, 0, 0)
  71:         outer.setSpacing(0)
  72: 
  73:         # ---- Top header ----
  74:         hdr = QFrame()
  75:         hdr.setFixedHeight(44)
  76:         hdr.setStyleSheet("QFrame { background: #161922; border-bottom: 1px solid #2A2F3D; }")
  77:         hl = QHBoxLayout(hdr)
  78:         hl.setContentsMargins(14, 0, 14, 0)
  79:         hl.setSpacing(10)
  80:         t_lbl = QLabel("⚡  Automação Google Flow — Geração / Face Swap em Massa")
  81:         t_lbl.setStyleSheet("font-size: 10.5pt; font-weight: 700; color: #F1F5F9;")
  82:         self.session_badge = ui_common.badge("Sessão não verificada", "neutral")
  83:         self.worker_badge = ui_common.badge("Idle", "neutral")
  84:         self.stats_lbl = QLabel("0/0 concluídos")
  85:         self.stats_lbl.setStyleSheet("color: #93C5FD; font-weight: 600; font-size: 8.8pt;")
  86:         hl.addWidget(t_lbl)
  87:         hl.addStretch(1)
  88:         hl.addWidget(self.stats_lbl)
  89:         hl.addWidget(self.session_badge)
  90:         hl.addWidget(self.worker_badge)
  91:         outer.addWidget(hdr)
  92: 
  93:         split = QSplitter(Qt.Orientation.Horizontal)
  94:         split.setHandleWidth(1)
  95:         split.setChildrenCollapsible(False)
  96:         outer.addWidget(split, 1)
  97: 
  98:         # ==========================================================
  99:         # COLUNA ESQUERDA: Identidade Fixa + Fila de Referências
 100:         # ==========================================================
 101:         left = QFrame()
 102:         left.setMinimumWidth(270)
 103:         left.setStyleSheet("QFrame { background: #161922; border: none; }")
 104:         ll = QVBoxLayout(left)
 105:         ll.setContentsMargins(10, 10, 10, 10)
 106:         ll.setSpacing(8)
 107: 
 108:         # Card de Identidade Fixa da Modelo (Folha + 3x4)
 109:         id_box = QFrame()
 110:         id_box.setStyleSheet("QFrame { background: #0B0D12; border: 1px solid #2A2F3D; border-radius: 10px; }")
 111:         idl = QVBoxLayout(id_box)
 112:         idl.setContentsMargins(8, 8, 8, 8)
 113:         idl.setSpacing(6)
 114:         id_hdr = QLabel("Identidade da Modelo (Ingredientes Fixos)")
 115:         id_hdr.setStyleSheet("color: #E2E8F0; font-weight: 700; font-size: 8.8pt; border: none;")
 116:         idl.addWidget(id_hdr)
 117: 
 118:         row_sheet = QHBoxLayout()
 119:         self.sheet_status = QLabel("📄 Folha: não definida")
 120:         self.sheet_status.setStyleSheet("color: #94A3B8; font-size: 8.4pt; border: none;")
 121:         b_sheet = QPushButton("Escolher Folha")
 122:         b_sheet.clicked.connect(self._pick_sheet_photo)
 123:         row_sheet.addWidget(self.sheet_status, 1)
 124:         row_sheet.addWidget(b_sheet)
 125:         idl.addLayout(row_sheet)
 126: 
 127:         row_3x4 = QHBoxLayout()
 128:         self.p34_status = QLabel("🪪 Foto 3x4: não definida")
 129:         self.p34_status.setStyleSheet("color: #94A3B8; font-size: 8.4pt; border: none;")
 130:         b_3x4 = QPushButton("Escolher 3x4")
 131:         b_3x4.clicked.connect(self._pick_3x4_photo)
 132:         row_3x4.addWidget(self.p34_status, 1)
 133:         row_3x4.addWidget(b_3x4)
 134:         idl.addLayout(row_3x4)
 135:         ll.addWidget(id_box)
 136: 
 137:         # Referências em lote
 138:         ref_hdr = QLabel("Imagens de Referência (Lote)")
 139:         ref_hdr.setStyleSheet("color: #CBD5E1; font-weight: 600; font-size: 9pt;")
 140:         ll.addWidget(ref_hdr)
 141: 
 142:         row_add = QHBoxLayout()
 143:         b_add_refs = QPushButton("+ Referências")
 144:         b_add_refs.clicked.connect(self._add_references)
 145:         b_add_dir = QPushButton("📂 Pasta")
 146:         b_add_dir.clicked.connect(self._add_references_folder)
 147:         b_retry_fail = QPushButton("↻ Falhas")
 148:         b_retry_fail.setToolTip("Reenfileirar itens com falha")
 149:         b_retry_fail.clicked.connect(self._reset_failed)
 150:         row_add.addWidget(b_add_refs)
 151:         row_add.addWidget(b_add_dir)
 152:         row_add.addWidget(b_retry_fail)
 153:         ll.addLayout(row_add)
 154: 
 155:         self.ref_list = QListWidget()
 156:         self.ref_list.setIconSize(QSize(38, 50))
 157:         self.ref_list.currentRowChanged.connect(self._select_item)
 158:         ll.addWidget(self.ref_list, 1)
 159: 
 160:         row_ord = QHBoxLayout()
 161:         b_up = QPushButton("↑")
 162:         b_up.clicked.connect(self._move_up)
 163:         b_dn = QPushButton("↓")
 164:         b_dn.clicked.connect(self._move_down)
 165:         b_rem = QPushButton("Remover")
 166:         b_rem.clicked.connect(self._remove_item)
 167:         row_ord.addWidget(b_up)
 168:         row_ord.addWidget(b_dn)
 169:         row_ord.addWidget(b_rem, 1)
 170:         ll.addLayout(row_ord)
 171: 
 172:         split.addWidget(left)
 173: 
 174:         # ==========================================================
 175:         # CENTRO: Prévia dos Ingredientes + Resultado + Prompt
 176:         # ==========================================================
 177:         center = QFrame()
 178:         center.setStyleSheet("QFrame { background: #0B0D12; border: none; }")
 179:         cl = QVBoxLayout(center)
 180:         cl.setContentsMargins(14, 12, 14, 12)
 181:         cl.setSpacing(10)
 182: 
 183:         # Linha visual: Folha + 3x4 + Referência -> Resultado
 184:         cards_row = QHBoxLayout()
 185:         cards_row.setSpacing(8)
 186:         self.pv_sheet = self._make_slot_box("1. Folha (Sheet)")
 187:         self.pv_3x4 = self._make_slot_box("2. Foto 3x4")
 188:         self.pv_ref = self._make_slot_box("3. Referência Atual")
 189:         self.pv_out = self._make_slot_box("Resultado Gerado")
 190:         cards_row.addWidget(self.pv_sheet[0], 1)
 191:         cards_row.addWidget(self.pv_3x4[0], 1)
 192:         cards_row.addWidget(self.pv_ref[0], 1)
 193:         cards_row.addWidget(self.pv_out[0], 1)
 194:         cl.addLayout(cards_row, 2)
 195: 
 196:         # Prompt do item
 197:         p_card = QFrame()
 198:         p_card.setStyleSheet("QFrame { background: #161922; border: 1px solid #2A2F3D; border-radius: 10px; }")
 199:         pl = QVBoxLayout(p_card)
 200:         pl.setContentsMargins(10, 10, 10, 10)
 201:         pl.setSpacing(6)
 202: 
 203:         ph = QHBoxLayout()
 204:         ph_lbl = QLabel("Prompt de Geração (Item selecionado / Padrão)")
 205:         ph_lbl.setStyleSheet("color: #E2E8F0; font-weight: 600; border: none;")
 206:         b_apply_p = QPushButton("Aplicar a todos pendentes")
 207:         b_apply_p.clicked.connect(self._apply_prompt_all)
 208:         b_gem_p = QPushButton("✨ Otimizar prompt (Gemini)")
 209:         b_gem_p.setObjectName("gemini")
 210:         b_gem_p.clicked.connect(self._optimize_prompt_gemini)
 211:         ph.addWidget(ph_lbl, 1)
 212:         ph.addWidget(b_gem_p)
 213:         ph.addWidget(b_apply_p)
 214:         pl.addLayout(ph)
 215: 
 216:         self.prompt_edit = QTextEdit()
 217:         self.prompt_edit.setMaximumHeight(98)
 218:         self.prompt_edit.setPlainText(flow_queue.DEFAULT_FLOW_PROMPT)
 219:         self.prompt_edit.textChanged.connect(self._on_prompt_edited)
 220:         pl.addWidget(self.prompt_edit)
 221: 
 222:         self.countdown_lbl = QLabel("Próxima geração: —")
 223:         self.countdown_lbl.setStyleSheet("color: #93C5FD; font-family: monospace; font-size: 8.8pt; border: none;")
 224:         pl.addWidget(self.countdown_lbl)
 225:         cl.addWidget(p_card, 1)
 226: 
 227:         split.addWidget(center)
 228: 
 229:         # ==========================================================
 230:         # DIREITA: Sessão Google Flow, Configs, Controles e Log
 231:         # ==========================================================
 232:         right = QFrame()
 233:         right.setMinimumWidth(270)
 234:         right.setStyleSheet("QFrame { background: #161922; border: none; }")
 235:         rl = QVBoxLayout(right)
 236:         rl.setContentsMargins(12, 12, 12, 12)
 237:         rl.setSpacing(8)
 238: 
 239:         ses_row = QHBoxLayout()
 240:         b_open = QPushButton("🌐 Abrir Flow")
 241:         b_open.clicked.connect(self._open_flow_browser)
 242:         b_chk = QPushButton("✔ Sessão")
 243:         b_chk.clicked.connect(self._check_flow_session)
 244:         b_dom = QPushButton("🔎 DOM")
 245:         b_dom.setToolTip("Inspecionar botões e inputs da página atual do Google Flow no log")
 246:         b_dom.clicked.connect(self._inspect_flow_dom)
 247:         ses_row.addWidget(b_open)
 248:         ses_row.addWidget(b_chk)
 249:         ses_row.addWidget(b_dom)
 250:         rl.addLayout(ses_row)
 251: 
 252:         rl.addWidget(QLabel("Modo de geração:"))
 253:         self.mode_combo = QComboBox()
 254:         self.mode_combo.addItem("Imagem (Face Swap / Image-to-Image)", "image")
 255:         self.mode_combo.addItem("Vídeo (Ingredients to Video)", "video")
 256:         self.mode_combo.currentIndexChanged.connect(self._on_config_edited)
 257:         rl.addWidget(self.mode_combo)
 258: 
 259:         ar_row = QHBoxLayout()
 260:         ar_row.addWidget(QLabel("Proporção:"))
 261:         self.ar_combo = QComboBox()
 262:         for ar in flow_queue.VALID_ASPECT_RATIOS:
 263:             self.ar_combo.addItem(ar, ar)
 264:         self.ar_combo.currentIndexChanged.connect(self._on_config_edited)
 265:         ar_row.addWidget(self.ar_combo, 1)
 266:         b_def_cfg = QPushButton("↺ Padrão")
 267:         b_def_cfg.setToolTip(
 268:             "Restaurar padrão fixo do Google Flow: Imagem • 9:16 • Nano Banana 3 • 1k • Baixo • x4"
 269:         )
 270:         b_def_cfg.clicked.connect(self._reset_default_flow_settings)
 271:         ar_row.addWidget(b_def_cfg)
 272:         rl.addLayout(ar_row)
 273: 
 274:         mod_row = QHBoxLayout()
 275:         mod_row.addWidget(QLabel("Modelo:"))
 276:         self.model_combo = QComboBox()
 277:         self.model_combo.setEditable(True)
 278:         for m_name in flow_queue.VALID_FLOW_MODELS:
 279:             self.model_combo.addItem(m_name, m_name)
 280:         self.model_combo.setCurrentText("Nano Banana 3")
 281:         self.model_combo.currentTextChanged.connect(self._on_config_edited)
 282:         mod_row.addWidget(self.model_combo, 1)
 283:         rl.addLayout(mod_row)
 284: 
 285:         preset_row = QHBoxLayout()
 286:         preset_row.setSpacing(6)
 287:         self.res_combo = QComboBox()
 288:         self.res_combo.setToolTip("Resolução da geração no Google Flow")
 289:         for r_val in flow_queue.VALID_FLOW_RESOLUTIONS:
 290:             self.res_combo.addItem(r_val, r_val)
 291:         self.res_combo.currentIndexChanged.connect(self._on_config_edited)
 292: 
 293:         self.think_combo = QComboBox()
 294:         self.think_combo.setToolTip("Nível de raciocínio no Google Flow")
 295:         for t_val in flow_queue.VALID_THINKING_LEVELS:
 296:             self.think_combo.addItem(t_val, t_val)
 297:         self.think_combo.currentIndexChanged.connect(self._on_config_edited)
 298: 
 299:         self.count_combo = QComboBox()
 300:         self.count_combo.setToolTip("Quantidade de imagens por geração (x1 a x4)")
 301:         for cnt in reversed(flow_queue.VALID_BATCH_COUNTS):
 302:             self.count_combo.addItem(f"x{cnt}", cnt)
 303:         self.count_combo.currentIndexChanged.connect(self._on_config_edited)
 304: 
 305:         preset_row.addWidget(self.res_combo, 1)
 306:         preset_row.addWidget(self.think_combo, 2)
 307:         preset_row.addWidget(self.count_combo, 1)
 308:         rl.addLayout(preset_row)
 309: 
 310:         del_row = QHBoxLayout()
 311:         del_row.addWidget(QLabel("Intervalo (s):"))
 312:         self.min_delay_spin = QSpinBox()
 313:         self.min_delay_spin.setRange(3, 600)
 314:         self.min_delay_spin.setValue(15)
 315:         self.min_delay_spin.valueChanged.connect(self._on_config_edited)
 316:         self.max_delay_spin = QSpinBox()
 317:         self.max_delay_spin.setRange(5, 900)
 318:         self.max_delay_spin.setValue(35)
 319:         self.max_delay_spin.valueChanged.connect(self._on_config_edited)
 320:         del_row.addWidget(self.min_delay_spin)
 321:         del_row.addWidget(QLabel("a"))
 322:         del_row.addWidget(self.max_delay_spin)
 323:         rl.addLayout(del_row)
 324: 
 325:         self.cb_auto_attach = QCheckBox("Anexar gerados às fotos da modelo")
 326:         self.cb_auto_attach.setChecked(True)
 327:         self.cb_auto_attach.toggled.connect(self._on_config_edited)
 328:         rl.addWidget(self.cb_auto_attach)
 329: 
 330:         rl.addWidget(QLabel("Pasta de saída:"))
 331:         out_row = QHBoxLayout()
 332:         self.out_dir_edit = QLineEdit(str(RAIZ / "edicoes" / "flow_gerados"))
 333:         b_out = QPushButton("…")
 334:         b_out.setFixedWidth(34)
 335:         b_out.clicked.connect(self._pick_output_dir)
 336:         out_row.addWidget(self.out_dir_edit, 1)
 337:         out_row.addWidget(b_out)
 338:         rl.addLayout(out_row)
 339: 
 340:         self.progress = QProgressBar()
 341:         self.progress.setRange(0, 100)
 342:         rl.addWidget(self.progress)
 343: 
 344:         self.btn_start = QPushButton("▶  Iniciar Fila no Flow")
 345:         self.btn_start.setObjectName("primary")
 346:         self.btn_start.setMinimumHeight(36)
 347:         self.btn_start.clicked.connect(self._start_queue)
 348:         rl.addWidget(self.btn_start)
 349: 
 350:         ctrl_row = QHBoxLayout()
 351:         self.btn_test1 = QPushButton("⚡ Testar 1")
 352:         self.btn_test1.clicked.connect(self._run_single_now)
 353:         self.btn_pause = QPushButton("⏸ Pausar")
 354:         self.btn_pause.setEnabled(False)
 355:         self.btn_pause.clicked.connect(self._toggle_pause)
 356:         self.btn_cancel = QPushButton("■ Cancelar")
 357:         self.btn_cancel.setEnabled(False)
 358:         self.btn_cancel.clicked.connect(self._cancel_queue)
 359:         ctrl_row.addWidget(self.btn_test1)
 360:         ctrl_row.addWidget(self.btn_pause)
 361:         ctrl_row.addWidget(self.btn_cancel)
 362:         rl.addLayout(ctrl_row)
 363: 
 364:         rl.addWidget(QLabel("Log de automação:"))
 365:         self.log_view = QPlainTextEdit()
 366:         self.log_view.setReadOnly(True)
 367:         self.log_view.setMaximumBlockCount(250)
 368:         self.log_view.setStyleSheet("font-family: monospace; font-size: 8.2pt; background: #0B0D12;")
 369:         rl.addWidget(self.log_view, 1)
 370: 
 371:         split.addWidget(right)
 372:         split.setSizes([280, 520, 290])
 373: 
 374:     @staticmethod
 375:     def _make_slot_box(title: str) -> tuple[QFrame, QLabel]:
 376:         box = QFrame()
 377:         box.setStyleSheet("QFrame { background: #161922; border: 1px solid #2A2F3D; border-radius: 10px; }")
 378:         bl = QVBoxLayout(box)
 379:         bl.setContentsMargins(6, 6, 6, 6)
 380:         bl.setSpacing(4)
 381:         hdr = QLabel(title)
 382:         hdr.setAlignment(Qt.AlignmentFlag.AlignCenter)
 383:         hdr.setStyleSheet("color: #CBD5E1; font-weight: 600; font-size: 8.3pt; border: none;")
 384:         img = QLabel("—")
 385:         img.setAlignment(Qt.AlignmentFlag.AlignCenter)
 386:         img.setMinimumSize(100, 175)
 387:         img.setStyleSheet("color: #64748B; background: #0B0D12; border-radius: 8px; border: none;")
 388:         bl.addWidget(hdr)
 389:         bl.addWidget(img, 1)
 390:         return box, img
 391: 
 392:     def _set_badge(self, lbl: QLabel, text: str, kind: str) -> None:
 393:         lbl.setText(text)
 394:         lbl.setObjectName(f"badge_{kind}")
 395:         lbl.style().unpolish(lbl)
 396:         lbl.style().polish(lbl)
 397: 
 398:     def _log(self, msg: str) -> None:
 399:         ts = datetime.now().strftime("%H:%M:%S")
 400:         self.log_view.appendPlainText(f"[{ts}] {msg}")
 401: 
 402:     def _run_async(self, fn, on_done, on_error=None) -> None:
 403:         w = ui_common.Worker(fn)
 404:         self._active_workers.append(w)
 405: 
 406:         def _cleanup() -> None:
 407:             if w in self._active_workers:
 408:                 self._active_workers.remove(w)
 409: 
 410:         def _ok(res) -> None:
 411:             _cleanup()
 412:             on_done(res)
 413: 
 414:         def _fail(err: str) -> None:
 415:             _cleanup()
 416:             if on_error:
 417:                 on_error(err)
 418:             else:
 419:                 self._log(f"Erro: {err}")
 420: 
```

### Hotspot: Despacho de fila, `_validate_ready` e `_dispatch_next` (`flow_ui.py`)
#### `flow_ui.py` (`L780–L985`)
```python
 780:         if not flow_browser.has_playwright():
 781:             self._log("Playwright não instalado.")
 782:             return
 783:         self._log("🔎 Inspecionando DOM do Google Flow…")
 784:         self._run_async(
 785:             lambda: self._get_driver().inspect_dom(),
 786:             lambda dump: self._log(f"--- DIAGNÓSTICO DOM ---\n{dump}\n-----------------------"),
 787:             lambda err: self._log(f"Erro no diagnóstico DOM: {err}"),
 788:         )
 789: 
 790:     # ---------- Motor de Fila ----------
 791: 
 792:     def _validate_ready(self) -> bool:
 793:         if not flow_browser.has_playwright():
 794:             QMessageBox.warning(self, "Playwright", "Instale o Playwright para automatizar o Google Flow.")
 795:             return False
 796:         if self.profile is None:
 797:             QMessageBox.warning(self, "Perfil", "Selecione um perfil de modelo primeiro.")
 798:             return False
 799:         if not (self.profile.sheet_photo or self.profile.portrait_3x4):
 800:             QMessageBox.warning(
 801:                 self,
 802:                 "Identidade faltando",
 803:                 "Selecione pelo menos a imagem Folha ou a Foto 3x4 da modelo antes de iniciar.",
 804:             )
 805:             return False
 806:         if self.queue.next_pending() is None:
 807:             QMessageBox.information(self, "Fila vazia", "Não há referências pendentes na fila.")
 808:             return False
 809:         return True
 810: 
 811:     def _start_queue(self) -> None:
 812:         if not self._validate_ready():
 813:             return
 814:         self._running_queue = True
 815:         self._paused = False
 816:         self._cancelled = False
 817:         self.btn_start.setEnabled(False)
 818:         self.btn_test1.setEnabled(False)
 819:         self.btn_pause.setEnabled(True)
 820:         self.btn_pause.setText("⏸ Pausar")
 821:         self.btn_cancel.setEnabled(True)
 822:         self._dispatch_next(schedule_after=True)
 823: 
 824:     def _run_single_now(self) -> None:
 825:         if not self._validate_ready():
 826:             return
 827:         self._running_queue = False
 828:         self._paused = False
 829:         self._cancelled = False
 830:         self.btn_start.setEnabled(False)
 831:         self.btn_test1.setEnabled(False)
 832:         self.btn_cancel.setEnabled(True)
 833:         self._dispatch_next(schedule_after=False)
 834: 
 835:     def _toggle_pause(self) -> None:
 836:         self._paused = not self._paused
 837:         if self._paused:
 838:             self._set_badge(self.worker_badge, "Pausado", "warn")
 839:             self.btn_pause.setText("▶ Retomar")
 840:             self._log("Fila Flow pausada.")
 841:         else:
 842:             self._set_badge(self.worker_badge, "Aguardando", "warn")
 843:             self.btn_pause.setText("⏸ Pausar")
 844:             self._log("Fila Flow retomada.")
 845: 
 846:     def _cancel_queue(self) -> None:
 847:         self._cancelled = True
 848:         self._running_queue = False
 849:         self._tick_timer.stop()
 850:         self._finish_ui("Idle")
 851:         self._log("Fila Flow cancelada pelo usuário.")
 852: 
 853:     def _finish_ui(self, state: str = "Idle") -> None:
 854:         self._running_queue = False
 855:         self._generating_now = False
 856:         self._tick_timer.stop()
 857:         self.btn_start.setEnabled(True)
 858:         self.btn_test1.setEnabled(True)
 859:         self.btn_pause.setEnabled(False)
 860:         self.btn_cancel.setEnabled(False)
 861:         self.countdown_lbl.setText("Próxima geração: —")
 862:         self._set_badge(self.worker_badge, state, "ok" if state == "Idle" else "bad")
 863: 
 864:     def _schedule_next_or_finish(self) -> None:
 865:         if self._cancelled or not self._running_queue:
 866:             self._finish_ui("Idle")
 867:             return
 868:         if self.queue.next_pending() is None:
 869:             self._finish_ui("Idle")
 870:             self._log("✓ Todas as referências da fila foram processadas!")
 871:             return
 872:         delay = self.queue.compute_delay_seconds()
 873:         self._countdown_sec = delay
 874:         self._set_badge(self.worker_badge, "Aguardando", "warn")
 875:         self._log(f"Aguardando {delay}s antes da próxima geração…")
 876:         if not self._tick_timer.isActive():
 877:             self._tick_timer.start()
 878: 
 879:     def _on_tick(self) -> None:
 880:         if self._paused or self._generating_now or self._cancelled:
 881:             return
 882:         if self._countdown_sec > 0:
 883:             self._countdown_sec -= 1
 884:             self.countdown_lbl.setText(f"Próxima geração: {self._countdown_sec}s")
 885:             return
 886:         self._tick_timer.stop()
 887:         self._dispatch_next(schedule_after=True)
 888: 
 889:     def _dispatch_next(self, schedule_after: bool) -> None:
 890:         if self._cancelled:
 891:             self._finish_ui("Idle")
 892:             return
 893:         nxt = self.queue.claim_next()
 894:         if nxt is None:
 895:             self._finish_ui("Idle")
 896:             return
 897:         assert self.profile is not None
 898:         self._generating_now = True
 899:         self._set_badge(self.worker_badge, "Gerando…", "warn")
 900:         self._refresh_queue_list()
 901:         self._autosave()
 902: 
 903:         sheet = self.profile.sheet_photo
 904:         p34 = self.profile.portrait_3x4
 905:         out_dir = self.out_dir_edit.text().strip() or str(self.profile.folder / "flow_gerados")
 906:         cfg = self.queue.config
 907:         claim_tok = nxt.claim_token
 908: 
 909:         def _work() -> tuple[str, list[str], str]:
 910:             try:
 911:                 outs = flow_browser.generate_with_retries(
 912:                     self._get_driver(),
 913:                     nxt,
 914:                     cfg,
 915:                     sheet_photo=sheet,
 916:                     portrait_3x4=p34,
 917:                     out_dir=out_dir,
 918:                     log_cb=self._log_signal.emit,
 919:                     status_cb=self._log_signal.emit,
 920:                     cancel_cb=lambda: self._cancelled,
 921:                 )
 922:                 return ("ok", outs, "")
 923:             except flow_browser.FlowBlockerDetected as exc:
 924:                 return ("blocker", [], str(exc))
 925:             except flow_browser.FlowGenerationRefused as exc:
 926:                 return ("refused", [], str(exc))
 927:             except Exception as exc:
 928:                 return ("error", [], str(exc))
 929: 
 930:         def _done(res: tuple[str, list[str], str]) -> None:
 931:             kind, outs, err = res
 932:             self._generating_now = False
 933: 
 934:             if kind == "ok":
 935:                 self.queue.release_claim(nxt.id, claim_tok, "done", output_paths=outs)
 936:                 self._log(f"✓ Gerado para {Path(nxt.ref_image).name}: {', '.join(Path(x).name for x in outs)}")
 937:                 if self.cb_auto_attach.isChecked() and self.profile is not None:
 938:                     img_outs = [p for p in outs if Path(p).suffix.lower() in IMAGE_EXTS]
 939:                     if img_outs:
 940:                         profiles.attach_files(self.profile, img_outs, "photos")
 941:                         self.profile_updated.emit(self.profile)
 942:                 self._refresh_queue_list()
 943:                 self._autosave()
 944:                 if 0 <= self._current_idx < len(self.queue.items):
 945:                     self._select_item(self._current_idx)
 946:                 if schedule_after:
 947:                     self._schedule_next_or_finish()
 948:                 else:
 949:                     self._finish_ui("Idle")
 950:                 return
 951: 
 952:             if kind == "blocker":
 953:                 self.queue.release_claim(nxt.id, claim_tok, "paused", error_log=err)
 954:                 self._refresh_queue_list()
 955:                 self._autosave()
 956:                 self._set_badge(self.session_badge, "Bloqueio/Login", "bad")
 957:                 self._log(f"⚠ {err}")
 958:                 if cfg.pause_on_auth_or_credits:
 959:                     self._paused = True
 960:                     self._set_badge(self.worker_badge, "Pausado", "bad")
 961:                     self.btn_pause.setText("▶ Retomar")
 962:                     QMessageBox.warning(self, "Google Flow pausado", err)
 963:                     if not schedule_after:
 964:                         self._finish_ui("Pausado")
 965:                 return
 966: 
 967:             # refused ou error pontual: marca failed e segue para a próxima referência
 968:             self.queue.release_claim(nxt.id, claim_tok, "failed", error_log=err)
 969:             self._refresh_queue_list()
 970:             self._autosave()
 971:             self._log(f"✗ Falha em {Path(nxt.ref_image).name}: {err}")
 972:             if schedule_after and not self._cancelled:
 973:                 self._schedule_next_or_finish()
 974:             else:
 975:                 self._finish_ui("Erro")
 976: 
 977:         def _fail(err: str) -> None:
 978:             self._generating_now = False
 979:             self.queue.release_claim(nxt.id, claim_tok, "failed", error_log=err)
 980:             self._refresh_queue_list()
 981:             self._autosave()
 982:             self._finish_ui("Erro")
 983:             self._log(f"✗ Erro inesperado: {err}")
 984: 
 985:         self._run_async(_work, _done, _fail)
```

### Hotspot: Automação Google Flow completo (`flow_browser.py` — 44 excepts, 30 silenciosos)
#### `flow_browser.py` (`L1–L1818`)
```python
   1: """Automação de navegador persistente para geração em massa no Google Flow.
   2: 
   3: Suporta fluxo com ingredientes de identidade fixa da modelo (`Folha` + `Foto 3x4`)
   4: combinados com múltiplas imagens de referência, mantendo sessão persistente do Google
   5: em `perfis/<modelo>/flow_browser/`.
   6: 
   7: Inclui:
   8: - Thread dedicada para Playwright Sync API (respeitando afinidade de greenlet)
   9: - Mitigação básica de fingerprint (`navigator.webdriver = undefined`)
  10: - Detecção de login pendente, fim de créditos/limite diário e recusa por política
  11: - Download automático em resolução máxima com fallback via fetch autenticado + escrita atômica
  12: - Retry automático com backoff em falhas transitórias de UI/rede
  13: """
  14: from __future__ import annotations
  15: 
  16: import base64
  17: import os
  18: import queue
  19: import random
  20: import threading
  21: import time
  22: from datetime import datetime
  23: from pathlib import Path
  24: from typing import Callable, Protocol
  25: 
  26: import flow_queue
  27: 
  28: FLOW_URL = "https://flow.google.com/"
  29: 
  30: _AUTH_URL_PARTS = (
  31:     "accounts.google.com",
  32:     "/signin",
  33:     "/servicelogin",
  34:     "/v3/signin",
  35: )
  36: _AUTH_TEXT_PARTS = (
  37:     "escolha uma conta",
  38:     "choose an account",
  39:     "use outra conta",
  40:     "use another account",
  41: )
  42: _CAPTCHA_TEXT_PARTS = (
  43:     "verificação de humano",
  44:     "verifique se você é humano",
  45:     "verify you're human",
  46:     "verify that you are human",
  47:     "human verification",
  48:     "não sou um robô",
  49:     "i'm not a robot",
  50:     "recaptcha",
  51:     "captcha",
  52: )
  53: _UNUSUAL_ACTIVITY_PARTS = (
  54:     "atividade incomum",
  55:     "unusual activity",
  56:     "tráfego incomum",
  57:     "unusual traffic",
  58:     "muitas solicitações",
  59:     "too many requests",
  60:     "detectamos atividade",
  61: )
  62: _MODEL_LIMIT_PARTS = (
  63:     "daily limit reached",
  64:     "usage limit reached",
  65:     "limite diário atingido",
  66:     "limite de uso atingido",
  67:     "model limit",
  68:     "limite do modelo",
  69:     "rate limit",
  70: )
  71: _CREDITS_TEXT_PARTS = (
  72:     "out of credits",
  73:     "no ai credits",
  74:     "not enough credits",
  75:     "insufficient credits",
  76:     "créditos esgotados",
  77:     "sem créditos",
  78:     "upgrade to continue",
  79: )
  80: _POLICY_TEXT_PARTS = (
  81:     "violates our policies",
  82:     "policy violation",
  83:     "couldn't generate",
  84:     "unable to generate",
  85:     "blocked by safety",
  86:     "viola nossas políticas",
  87:     "violação de política",
  88:     "conteúdo bloqueado",
  89:     "não foi possível gerar",
  90: )
  91: 
  92: 
  93: class FlowBlockerDetected(RuntimeError):
  94:     """Levantada quando falta login Google, CAPTCHA/verificação humana ou créditos acabaram."""
  95: 
  96: 
  97: class FlowUnusualActivity(RuntimeError):
  98:     """Levantada quando o Flow reporta atividade incomum (exige reload ou pausa de 5 min sem rajada)."""
  99: 
 100: 
 101: class FlowModelLimitReached(RuntimeError):
 102:     """Levantada quando o modelo principal atinge limite (permite fallback para Nano Banana 2.1)."""
 103: 
 104: 
 105: class FlowGenerationRefused(RuntimeError):
 106:     """Levantada quando o Flow recusa o item atual por filtro/política."""
 107: 
 108: 
 109: class FlowDriver(Protocol):
 110:     def generate_item(
 111:         self,
 112:         ingredients: list[str],
 113:         prompt: str,
 114:         out_dir: str | Path,
 115:         *,
 116:         mode: str = "image",
 117:         aspect_ratio: str = "9:16",
 118:         model_name: str = "Nano Banana 3",
 119:         resolution: str = "1k",
 120:         thinking_level: str = "Baixo",
 121:         batch_count: int = 4,
 122:         prefer_2k_download: bool = True,
 123:         identity_count: int = 0,
 124:         status_cb: Callable[[str], None] | None = None,
 125:         cancel_cb: Callable[[], bool] | None = None,
 126:     ) -> list[str]: ...
 127: 
 128: 
 129: def detect_flow_blocker(url: str, body_text: str = "") -> tuple[str | None, str]:
 130:     """Analisa URL e texto da página do Google Flow.
 131: 
 132:     Retorna `(mensagem, tipo)` onde `tipo` é:
 133:     `"captcha"`, `"auth"`, `"unusual_activity"`, `"model_limit"`, `"credits"`, `"policy"` ou `""`.
 134:     """
 135:     u = (url or "").lower()
 136:     low = (body_text or "").lower()
 137: 
 138:     # 1) Verificação de humano / CAPTCHA: parar imediatamente e chamar o usuário
 139:     for phrase in _CAPTCHA_TEXT_PARTS:
 140:         if phrase in low:
 141:             return (
 142:                 f"Verificação de humano/CAPTCHA detectada ('{phrase}'). "
 143:                 "Fila pausada — conclua manualmente no navegador do Flow.",
 144:                 "captcha",
 145:             )
 146: 
 147:     # 2) Login Google / Seletor de contas: login sempre manual
 148:     for part in _AUTH_URL_PARTS:
 149:         if part in u:
 150:             return "Login na conta Google pendente ou sessão expirada no Google Flow.", "auth"
 151:     for phrase in _AUTH_TEXT_PARTS:
 152:         if phrase in low:
 153:             return "Seletor de contas Google detectado. Conclua o login manualmente no navegador do Flow.", "auth"
 154: 
 155:     # 3) Atividade incomum: não insistir em rajada (recarregar ou aguardar 5 min)
 156:     for phrase in _UNUSUAL_ACTIVITY_PARTS:
 157:         if phrase in low:
 158:             return f"Atividade incomum detectada no Google Flow ('{phrase}').", "unusual_activity"
 159: 
 160:     # 4) Limite do modelo (permite fallback automático para Nano Banana 2.1)
 161:     for phrase in _MODEL_LIMIT_PARTS:
 162:         if phrase in low:
 163:             return f"Limite de geração atingido no Google Flow ('{phrase}').", "model_limit"
 164: 
 165:     # 5) Créditos esgotados (NÃO dispara em 'A geração vai usar 0 créditos')
 166:     for phrase in _CREDITS_TEXT_PARTS:
 167:         if phrase in low:
 168:             return f"Créditos do Google Flow esgotados ('{phrase}'). Fila pausada.", "credits"
 169: 
 170:     # 6) Recusa por política de conteúdo (tenta até 5x ajustando 1 detalhe mínimo da vestimenta)
 171:     for phrase in _POLICY_TEXT_PARTS:
 172:         if phrase in low:
 173:             return f"Geração recusada pelo filtro do Google Flow ('{phrase}').", "policy"
 174: 
 175:     return None, ""
 176: 
 177: 
 178: def collect_ingredients(
 179:     sheet_photo: str,
 180:     portrait_3x4: str,
 181:     ref_image: str,
 182:     *,
 183:     include_3x4: bool = True,
 184:     require_sheet: bool = True,
 185: ) -> list[str]:
 186:     """Monta e valida a lista ordenada de ingredientes `[Folha, (3x4 opcional), Referência]`.
 187: 
 188:     Regra operacional: folha da modelo é obrigatória (`require_sheet=True`); sem folha anexada não gera.
 189:     """
 190:     ref_p = Path(ref_image) if ref_image else None
 191:     if not ref_p or not ref_p.is_file():
 192:         raise FileNotFoundError(f"Imagem de referência não encontrada: {ref_image}")
 193: 
 194:     out: list[str] = []
 195:     sheet_p = Path(sheet_photo) if sheet_photo else None
 196:     has_sheet = bool(sheet_p and sheet_p.is_file())
 197:     if has_sheet and sheet_p is not None:
 198:         out.append(str(sheet_p))
 199:     elif require_sheet:
 200:         raise ValueError(
 201:             "Sem imagem Folha da modelo configurada! Anexe a Folha no perfil antes de gerar."
 202:         )
 203: 
 204:     if include_3x4 and portrait_3x4:
 205:         p34 = Path(portrait_3x4)
 206:         if p34.is_file() and str(p34) not in out:
 207:             out.append(str(p34))
 208: 
 209:     if not out:
 210:         raise ValueError(
 211:             "Configure pelo menos a imagem Folha ou a Foto 3x4 da modelo antes de iniciar a fila."
 212:         )
 213: 
 214:     if str(ref_p) not in out:
 215:         out.append(str(ref_p))
 216:     return out
 217: 
 218: 
 219: def has_qt_webengine() -> bool:
 220:     try:
 221:         from PySide6.QtWebEngineWidgets import QWebEngineView  # noqa: F401
 222:         return True
 223:     except Exception:
 224:         return False
 225: 
 226: 
 227: def has_playwright() -> bool:
 228:     try:
 229:         import playwright.sync_api  # noqa: F401
 230:         return True
 231:     except Exception:
 232:         return False
 233: 
 234: 
 235: def _sleep_cancelable(
 236:     seconds: int,
 237:     *,
 238:     cancel_cb: Callable[[], bool] | None = None,
 239:     status_cb: Callable[[str], None] | None = None,
 240:     label: str = "Aguardando",
 241: ) -> None:
 242:     rem = max(0, int(seconds))
 243:     while rem > 0:
 244:         if cancel_cb and cancel_cb():
 245:             raise RuntimeError("Operação cancelada pelo usuário.")
 246:         if status_cb and (rem == seconds or rem % 15 == 0 or rem <= 5):
 247:             mm, ss = divmod(rem, 60)
 248:             status_cb(f"{label} ({mm:02d}:{ss:02d})…")
 249:         step = min(1, rem)
 250:         time.sleep(step)
 251:         rem -= step
 252: 
 253: 
 254: def generate_with_retries(
 255:     driver: FlowDriver,
 256:     item: flow_queue.FlowJobItem,
 257:     config: flow_queue.FlowConfig,
 258:     *,
 259:     sheet_photo: str,
 260:     portrait_3x4: str,
 261:     out_dir: str | Path,
 262:     identity_anchor: str = "",
 263:     model_label: str = "",
 264:     failures_json_path: str | Path | None = None,
 265:     write_prompt_kit: bool = True,
 266:     log_cb: Callable[[str], None] | None = None,
 267:     status_cb: Callable[[str], None] | None = None,
 268:     cancel_cb: Callable[[], bool] | None = None,
 269: ) -> list[str]:
 270:     """Executa geração no Google Flow seguindo o procedimento operacional validado:
 271: 
 272:     - Exige Folha da modelo anexada (+ 3x4 opcional conforme `config.include_3x4`).
 273:     - Injeta âncora de identidade no prompt.
 274:     - Se bater limite no modelo principal (ex.: Nano Banana 3), faz fallback automático para `Nano Banana 2.1`.
 275:     - Se der atividade incomum, recarrega/aguarda cooldown (padrão 5 min) sem insistir em rajada.
 276:     - Se o Flow recusar por política, tenta até 5x alterando 1 detalhe mínimo da vestimenta por vez;
 277:       se esgotar, grava `FALHADO NO FLOW` no JSON de falhas da modelo e propaga para seguir à próxima referência.
 278:     - Propaga `FlowBlockerDetected` (login/CAPTCHA/créditos) imediatamente sem retry.
 279:     """
 280:     ingredients = collect_ingredients(
 281:         sheet_photo,
 282:         portrait_3x4,
 283:         item.ref_image,
 284:         include_3x4=bool(config.include_3x4),
 285:         require_sheet=True,
 286:     )
 287:     identity_count = max(0, len(ingredients) - 1)
 288:     base_prompt = flow_queue.build_identity_prompt(
 289:         item.prompt or config.default_prompt,
 290:         identity_anchor=identity_anchor,
 291:     )
 292: 
 293:     transient_max = max(1, int(config.max_retries) + 1)
 294:     policy_max = max(1, int(config.policy_max_retries))
 295:     active_model = (config.model_name or "Nano Banana 3").strip()
 296:     fallback_model = (config.fallback_model_name or "Nano Banana 2.1").strip()
 297: 
 298:     transient_attempts = 0
 299:     policy_attempts = 0
 300:     unusual_recoveries = 0
 301:     fallback_used = False
 302:     current_prompt = base_prompt
 303:     last_exc: Exception | None = None
 304: 
 305:     while True:
 306:         if cancel_cb and cancel_cb():
 307:             raise RuntimeError("Operação cancelada pelo usuário.")
 308: 
 309:         try:
 310:             if log_cb:
 311:                 tag = f"política {policy_attempts + 1}/{policy_max}" if policy_attempts > 0 else f"tentativa {transient_attempts + 1}/{transient_max}"
 312:                 log_cb(
 313:                     f"[{active_model}] {tag} — {Path(item.ref_image).name} "
 314:                     f"({len(ingredients)} ingredientes)…"
 315:                 )
 316:             outputs = driver.generate_item(
 317:                 ingredients,
 318:                 current_prompt,
 319:                 out_dir,
 320:                 mode=item.mode or config.mode,
 321:                 aspect_ratio=item.aspect_ratio or config.aspect_ratio,
 322:                 model_name=active_model,
 323:                 resolution=config.resolution,
 324:                 thinking_level=config.thinking_level,
 325:                 batch_count=config.batch_count,
 326:                 prefer_2k_download=bool(config.prefer_2k_download),
 327:                 identity_count=identity_count,
 328:                 status_cb=status_cb,
 329:                 cancel_cb=cancel_cb,
 330:             )
 331:             if not outputs:
 332:                 raise RuntimeError("Nenhum arquivo gerado foi baixado do Google Flow.")
 333:             if write_prompt_kit:
 334:                 try:
 335:                     flow_queue.append_prompt_kit(
 336:                         out_dir,
 337:                         model_name=model_label,
 338:                         ref_image=item.ref_image,
 339:                         prompt=current_prompt,
 340:                         output_paths=outputs,
 341:                         flow_model=active_model,
 342:                     )
 343:                 except Exception:
 344:                     pass
 345:             return outputs
 346: 
 347:         except FlowBlockerDetected:
 348:             # Login Google / CAPTCHA / verificação de humano / créditos esgotados: parar imediatamente
 349:             raise
 350: 
 351:         except FlowModelLimitReached as exc:
 352:             if not fallback_used and fallback_model and fallback_model.lower() != active_model.lower():
 353:                 fallback_used = True
 354:                 if log_cb:
 355:                     log_cb(f"⚠ Limite em '{active_model}' ({exc}). Alternando automaticamente para '{fallback_model}'…")
 356:                 active_model = fallback_model
 357:                 continue
 358:             raise FlowBlockerDetected(f"Limite atingido no modelo '{active_model}': {exc}") from exc
 359: 
 360:         except FlowUnusualActivity as exc:
 361:             unusual_recoveries += 1
 362:             if unusual_recoveries > 1:
 363:                 raise FlowBlockerDetected(
 364:                     f"Atividade incomum persistente no Google Flow ({exc}). Fila pausada."
 365:                 ) from exc
 366:             wait_s = max(30, int(config.unusual_activity_wait_seconds))
 367:             if log_cb:
 368:                 log_cb(
 369:                     f"⚠ Atividade incomum detectada ({exc}). Recarregando e aguardando {wait_s}s "
 370:                     "(sem insistir em rajada)…"
 371:                 )
 372:             reload_fn = getattr(driver, "reload_page", None)
 373:             if callable(reload_fn):
 374:                 try:
 375:                     reload_fn()
 376:                 except Exception:
 377:                     pass
 378:             _sleep_cancelable(
 379:                 wait_s,
 380:                 cancel_cb=cancel_cb,
 381:                 status_cb=status_cb,
 382:                 label="Pausa anti-block (atividade incomum)",
 383:             )
 384:             continue
 385: 
 386:         except FlowGenerationRefused as exc:
 387:             policy_attempts += 1
 388:             if policy_attempts < policy_max:
 389:                 current_prompt = flow_queue.apply_policy_tweak(base_prompt, policy_attempts + 1)
 390:                 if log_cb:
 391:                     log_cb(
 392:                         f"⚠ Filtro de política ({policy_attempts}/{policy_max}) em {Path(item.ref_image).name}. "
 393:                         "Ajustando 1 detalhe mínimo da vestimenta no prompt…"
 394:                     )
 395:                 _sleep_cancelable(4, cancel_cb=cancel_cb)
 396:                 continue
 397: 
 398:             fail_msg = f"FALHADO NO FLOW ({policy_attempts}x política): {exc}"
 399:             if failures_json_path is not None:
 400:                 try:
 401:                     flow_queue.record_flow_failure(
 402:                         failures_json_path,
 403:                         model_id=model_label or "modelo",
 404:                         ref_image=item.ref_image,
 405:                         prompt=current_prompt,
 406:                         reason=str(exc),
 407:                         attempts=policy_attempts,
 408:                         status="FALHADO NO FLOW",
 409:                     )
 410:                 except Exception:
 411:                     pass
 412:             raise FlowGenerationRefused(fail_msg) from exc
 413: 
 414:         except Exception as exc:
 415:             last_exc = exc
 416:             transient_attempts += 1
 417:             if log_cb:
 418:                 log_cb(f"Falha na tentativa {transient_attempts}/{transient_max}: {exc}")
 419:             if transient_attempts < transient_max:
 420:                 wait_s = min(20, 4 * transient_attempts)
 421:                 if log_cb:
 422:                     log_cb(f"Aguardando {wait_s}s antes da próxima tentativa…")
 423:                 _sleep_cancelable(wait_s, cancel_cb=cancel_cb)
 424:                 continue
 425:             break
 426: 
 427:     assert last_exc is not None
 428:     raise last_exc
 429: 
 430: 
 431: class PlaywrightFlowDriver:
 432:     """Driver persistente do Google Flow usando Playwright Chromium em thread dedicada."""
 433: 
 434:     def __init__(
 435:         self,
 436:         session_dir: str | Path,
 437:         *,
 438:         flow_url: str = FLOW_URL,
 439:         headless: bool = False,
 440:         timeout_seconds: int = 180,
 441:     ) -> None:
 442:         self.session_dir = Path(session_dir)
 443:         self.session_dir.mkdir(parents=True, exist_ok=True)
 444:         self.flow_url = (flow_url or FLOW_URL).strip()
 445:         self.headless = headless
 446:         self.timeout_seconds = max(30, int(timeout_seconds))
 447:         self._pw = None
 448:         self._ctx = None
 449:         self._page = None
 450:         self._pinned_identity: tuple[str, ...] | None = None
 451:         self._pinned_url: str = ""
 452:         self._settings_sig: tuple | None = None
 453:         self._settings_url: str = ""
 454:         self._cmd_q: queue.Queue = queue.Queue()
 455:         self._thread: threading.Thread | None = None
 456: 
 457:     def _ensure_thread(self) -> None:
 458:         if self._thread is not None and self._thread.is_alive():
 459:             return
 460: 
 461:         def _loop() -> None:
 462:             while True:
 463:                 item = self._cmd_q.get()
 464:                 if item is None:
 465:                     self._close_impl()
 466:                     break
 467:                 fn, done_ev, box = item
 468:                 try:
 469:                     box["res"] = fn()
 470:                 except BaseException as exc:
 471:                     box["err"] = exc
 472:                 finally:
 473:                     done_ev.set()
 474: 
 475:         self._thread = threading.Thread(target=_loop, name="PlaywrightFlowDriver", daemon=True)
 476:         self._thread.start()
 477: 
 478:     def _call(self, fn):
 479:         self._ensure_thread()
 480:         ev = threading.Event()
 481:         box: dict = {}
 482:         self._cmd_q.put((fn, ev, box))
 483:         ev.wait()
 484:         if "err" in box:
 485:             raise box["err"]
 486:         return box.get("res")
 487: 
 488:     def _pick_flow_page(self) -> None:
 489:         if self._ctx is None:
 490:             return
 491:         pages = [pg for pg in self._ctx.pages if not pg.is_closed()]
 492:         if not pages:
 493:             self._page = self._ctx.new_page()
 494:             return
 495:         for pg in reversed(pages):
 496:             u = (pg.url or "").lower()
 497:             if "flow" in u or "labs.google" in u:
 498:                 self._page = pg
 499:                 return
 500:         self._page = pages[-1]
 501: 
 502:     def _ensure_open_impl(self) -> None:
 503:         if self._ctx is not None:
 504:             try:
 505:                 self._pick_flow_page()
 506:                 if self._page is not None and not self._page.is_closed():
 507:                     return
 508:             except Exception:
 509:                 pass
 510:             self._close_impl()
 511: 
 512:         from playwright.sync_api import sync_playwright
 513: 
 514:         self._pw = sync_playwright().start()
 515:         base_kwargs = {
 516:             "user_data_dir": str(self.session_dir),
 517:             "headless": self.headless,
 518:             "accept_downloads": True,
 519:             "viewport": {"width": 1280, "height": 860},
 520:             "args": [
 521:                 "--disable-blink-features=AutomationControlled",
 522:                 "--no-first-run",
 523:                 "--no-default-browser-check",
 524:             ],
 525:         }
 526:         # Prefere Google Chrome real (evita HTTP 403 no endpoint do Google Flow); fallback para Chromium do Playwright
 527:         try:
 528:             self._ctx = self._pw.chromium.launch_persistent_context(channel="chrome", **base_kwargs)
 529:         except Exception:
 530:             self._ctx = self._pw.chromium.launch_persistent_context(**base_kwargs)
 531: 
 532:         self._ctx.add_init_script(
 533:             "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
 534:         )
 535:         self._pick_flow_page()
 536: 
 537:     def _close_impl(self) -> None:
 538:         try:
 539:             if self._ctx is not None:
 540:                 self._ctx.close()
 541:         except Exception:
 542:             pass
 543:         try:
 544:             if self._pw is not None:
 545:                 self._pw.stop()
 546:         except Exception:
 547:             pass
 548:         self._page = None
 549:         self._ctx = None
 550:         self._pw = None
 551:         self._pinned_identity = None
 552:         self._pinned_url = ""
 553:         self._settings_sig = None
 554:         self._settings_url = ""
 555: 
 556:     def close(self) -> None:
 557:         if self._thread is not None and self._thread.is_alive():
 558:             self._cmd_q.put(None)
 559:             self._thread.join(timeout=5)
 560:         self._thread = None
 561: 
 562:     def _smooth_move(self, x: float, y: float) -> None:
 563:         """Move o cursor suavemente em múltiplos passos com pausa natural (anti-block)."""
 564:         assert self._page is not None
 565:         p = self._page
 566:         tx = float(x) + random.uniform(-1.5, 1.5)
 567:         ty = float(y) + random.uniform(-1.5, 1.5)
 568:         p.mouse.move(tx, ty, steps=random.randint(12, 22))
 569:         p.wait_for_timeout(random.randint(90, 180))
 570: 
 571:     def _smooth_click(self, x: float, y: float) -> None:
 572:         """Move o mouse suavemente até `(x, y)` e realiza clique humano cadenciado."""
 573:         assert self._page is not None
 574:         p = self._page
 575:         self._smooth_move(x, y)
 576:         p.mouse.down()
 577:         p.wait_for_timeout(random.randint(45, 110))
 578:         p.mouse.up()
 579:         p.wait_for_timeout(random.randint(140, 260))
 580: 
 581:     def _enter_flow_from_landing(self) -> bool:
 582:         """Se cair na landing pública do flow.google.com, clica em 'Crie com o Google Flow'."""
 583:         assert self._page is not None
 584:         p = self._page
 585:         landing_sels = (
 586:             'button:has-text("Crie com o Google Flow")',
 587:             'a:has-text("Crie com o Google Flow")',
 588:             'button:has-text("Create with Google Flow")',
 589:             'a:has-text("Create with Google Flow")',
 590:             'button:has-text("Criar com o Flow")',
 591:             'a:has-text("Create with Flow")',
 592:         )
 593:         for sel in landing_sels:
 594:             loc = p.locator(sel).first
 595:             try:
 596:                 if loc.count() > 0 and loc.is_visible():
 597:                     box = loc.bounding_box()
 598:                     if box:
 599:                         self._smooth_click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
 600:                     else:
 601:                         loc.click()
 602:                     p.wait_for_timeout(2500)
 603:                     return True
 604:             except Exception:
 605:                 continue
 606:         return False
 607: 
 608:     def open_flow(self) -> None:
 609:         def _go() -> None:
 610:             self._ensure_open_impl()
 611:             assert self._page is not None
 612:             self._page.goto(self.flow_url, wait_until="domcontentloaded", timeout=45000)
 613:             self._page.wait_for_timeout(1500)
 614:             self._enter_flow_from_landing()
 615: 
 616:         self._call(_go)
 617: 
 618:     def reload_page(self) -> None:
 619:         """Recarrega a página atual do Flow limpando cache de anexos/configurações."""
 620:         def _rel() -> None:
 621:             self._ensure_open_impl()
 622:             assert self._page is not None
 623:             self._pinned_identity = None
 624:             self._pinned_url = ""
 625:             self._settings_sig = None
 626:             self._settings_url = ""
 627:             self._page.reload(wait_until="domcontentloaded", timeout=45000)
 628:             self._page.wait_for_timeout(2000)
 629: 
 630:         self._call(_rel)
 631: 
 632:     def check_session(self) -> tuple[bool, str]:
 633:         def _chk() -> tuple[bool, str]:
 634:             self._ensure_open_impl()
 635:             assert self._page is not None
 636:             if not self._page.url or self._page.url == "about:blank":
 637:                 self._page.goto(self.flow_url, wait_until="domcontentloaded", timeout=45000)
 638:                 self._page.wait_for_timeout(1500)
 639:                 self._enter_flow_from_landing()
 640:             body = ""
 641:             try:
 642:                 body = self._page.inner_text("body")[:2500]
 643:             except Exception:
 644:                 pass
 645:             msg, kind = detect_flow_blocker(self._page.url, body)
 646:             if kind in ("auth", "captcha"):
 647:                 return False, msg or "Login/verificação manual pendente no Google Flow."
 648:             if kind == "credits":
 649:                 return False, msg or "Sem créditos no Google Flow."
 650:             if kind == "unusual_activity":
 651:                 return False, msg or "Atividade incomum no Google Flow — aguarde alguns minutos."
 652:             if "flow" in (self._page.url or "").lower() or "labs.google" in (self._page.url or "").lower():
 653:                 has_box = self._find_prompt_box() is not None
 654:                 if has_box:
 655:                     return True, "Sessão Google Flow ativa (editor pronto)."
 656:                 return True, "Sessão Google Flow ativa (abra ou crie um projeto na página)."
 657:             return False, "Abra o Google Flow e conclua o login."
 658: 
 659:         return self._call(_chk)
 660: 
 661:     def inspect_dom(self) -> str:
 662:         """Retorna um diagnóstico compacto dos elementos visíveis do Google Flow para depuração."""
 663:         def _diag() -> str:
 664:             self._ensure_open_impl()
 665:             assert self._page is not None
 666:             p = self._page
 667:             info = p.evaluate(
 668:                 """() => {
 669:                     const vis = (el) => {
 670:                         const r = el.getBoundingClientRect();
 671:                         return r.width > 0 && r.height > 0;
 672:                     };
 673:                     const files = Array.from(document.querySelectorAll('input[type="file"]')).map(el => ({
 674:                         id: el.id || '', accept: el.accept || '', multiple: !!el.multiple, visible: vis(el)
 675:                     }));
 676:                     const editors = Array.from(document.querySelectorAll('[contenteditable="true"], textarea')).filter(vis).map(el => ({
 677:                         tag: el.tagName, id: el.id || '', role: el.getAttribute('role') || '',
 678:                         slate: el.getAttribute('data-slate-editor') || '',
 679:                         placeholder: el.getAttribute('placeholder') || el.getAttribute('aria-label') || ''
 680:                     }));
 681:                     const btns = Array.from(document.querySelectorAll('button, [role="button"]')).filter(vis).slice(0, 35).map(el => {
 682:                         const r = el.getBoundingClientRect();
 683:                         return {
 684:                             txt: (el.innerText || '').trim().replace(/\\s+/g, ' ').slice(0, 40),
 685:                             aria: (el.getAttribute('aria-label') || '').slice(0, 40),
 686:                             disabled: !!el.disabled || el.getAttribute('aria-disabled') === 'true',
 687:                             xy: [Math.round(r.left + r.width / 2), Math.round(r.top + r.height / 2)]
 688:                         };
 689:                     });
 690:                     return { url: location.href, files, editors, btns };
 691:                 }"""
 692:             )
 693:             lines = [
 694:                 f"URL: {info.get('url', '')}",
 695:                 f"Frames: {len(p.frames)} | input[file]: {len(info.get('files', []))} -> {info.get('files', [])}",
 696:                 f"Editores: {info.get('editors', [])}",
 697:                 "Botões visíveis:",
 698:             ]
 699:             for b in info.get("btns", []):
 700:                 lines.append(f"  txt={b['txt']!r} aria={b['aria']!r} dis={b['disabled']} xy={b['xy']}")
 701:             return "\n".join(lines)
 702: 
 703:         return self._call(_diag)
 704: 
 705:     def generate_item(
 706:         self,
 707:         ingredients: list[str],
 708:         prompt: str,
 709:         out_dir: str | Path,
 710:         *,
 711:         mode: str = "image",
 712:         aspect_ratio: str = "9:16",
 713:         model_name: str = "Nano Banana 3",
 714:         resolution: str = "1k",
 715:         thinking_level: str = "Baixo",
 716:         batch_count: int = 4,
 717:         prefer_2k_download: bool = True,
 718:         identity_count: int = 0,
 719:         status_cb: Callable[[str], None] | None = None,
 720:         cancel_cb: Callable[[], bool] | None = None,
 721:     ) -> list[str]:
 722:         return self._call(
 723:             lambda: self._generate_item_impl(
 724:                 ingredients,
 725:                 prompt,
 726:                 out_dir,
 727:                 mode=mode,
 728:                 aspect_ratio=aspect_ratio,
 729:                 model_name=model_name,
 730:                 resolution=resolution,
 731:                 thinking_level=thinking_level,
 732:                 batch_count=batch_count,
 733:                 prefer_2k_download=prefer_2k_download,
 734:                 identity_count=identity_count,
 735:                 status_cb=status_cb,
 736:                 cancel_cb=cancel_cb,
 737:             )
 738:         )
 739: 
 740:     def _check_blockers_on_page(self) -> None:
 741:         assert self._page is not None
 742:         body = ""
 743:         try:
 744:             body = self._page.inner_text("body")[:3000]
 745:         except Exception:
 746:             pass
 747:         msg, kind = detect_flow_blocker(self._page.url, body)
 748:         if kind in ("auth", "captcha", "credits"):
 749:             raise FlowBlockerDetected(msg or "Bloqueio na conta do Google Flow.")
 750:         if kind == "unusual_activity":
 751:             raise FlowUnusualActivity(msg or "Atividade incomum no Google Flow.")
 752:         if kind == "model_limit":
 753:             raise FlowModelLimitReached(msg or "Limite do modelo atingido no Google Flow.")
 754:         if kind == "policy":
 755:             raise FlowGenerationRefused(msg or "Geração recusada pelo filtro do Google Flow.")
 756: 
 757:     def _find_prompt_box(self):
 758:         assert self._page is not None
 759:         selectors = [
 760:             '[data-slate-editor="true"]',
 761:             '#PINHOLE_TEXT_AREA_ELEMENT_ID',
 762:             'div[contenteditable="true"][role="textbox"]',
 763:             'div[contenteditable="true"]',
 764:             'textarea[placeholder*="prompt" i]',
 765:             'textarea[placeholder*="describe" i]',
 766:             'textarea[placeholder*="descreva" i]',
 767:             'textarea[placeholder*="create" i]',
 768:             'textarea[placeholder*="generate" i]',
 769:             'textarea[aria-label*="prompt" i]',
 770:             "textarea",
 771:         ]
 772:         for frame in self._page.frames:
 773:             for sel in selectors:
 774:                 loc = frame.locator(sel).first
 775:                 try:
 776:                     if loc.count() > 0 and loc.is_visible():
 777:                         return loc
 778:                 except Exception:
 779:                     continue
 780:         return None
 781: 
 782:     def _snapshot_media_srcs(self) -> set[str]:
 783:         """Coleta todas as URLs de <img> e <video> no documento principal e iframes."""
 784:         assert self._page is not None
 785:         all_srcs: set[str] = set()
 786:         for frame in self._page.frames:
 787:             try:
 788:                 srcs = frame.evaluate(
 789:                     """() => {
 790:                         const out = [];
 791:                         for (const el of document.querySelectorAll('img, video, video source')) {
 792:                             const s = el.currentSrc || el.src || '';
 793:                             if (s) out.push(s);
 794:                         }
 795:                         return out;
 796:                     }"""
 797:                 )
 798:                 for s in (srcs or []):
 799:                     all_srcs.add(s)
 800:             except Exception:
 801:                 continue
 802:         return all_srcs
 803: 
 804:     def _count_attached_chips(self) -> int:
 805:         assert self._page is not None
 806:         total = 0
 807:         for frame in self._page.frames:
 808:             try:
 809:                 cnt = frame.evaluate(
 810:                     """() => {
 811:                         let c = 0;
 812:                         const sels = [
 813:                             'button[aria-label*="Remove" i]',
 814:                             'button[aria-label*="Remover" i]',
 815:                             'button[aria-label*="Delete" i]',
 816:                             'button:has(i)',
 817:                         ];
 818:                         for (const b of document.querySelectorAll('button')) {
 819:                             const r = b.getBoundingClientRect();
 820:                             if (r.width <= 0 || r.height <= 0) continue;
 821:                             const txt = (b.innerText || '').trim().toLowerCase();
 822:                             const aria = (b.getAttribute('aria-label') || '').toLowerCase();
 823:                             if ((txt === 'close' || txt === 'cancel' || aria.includes('remove') || aria.includes('remover')) && r.width < 48) {
 824:                                 c++;
 825:                             }
 826:                         }
 827:                         for (const img of document.querySelectorAll('img')) {
 828:                             const r = img.getBoundingClientRect();
 829:                             if (r.width >= 24 && r.width <= 160 && r.height >= 24 && r.height <= 160 && r.top > window.innerHeight * 0.45) {
 830:                                 c++;
 831:                             }
 832:                         }
 833:                         return c;
 834:                     }"""
 835:                 )
 836:                 total += int(cnt or 0)
 837:             except Exception:
 838:                 continue
 839:         return total
 840: 
 841:     def _confirm_crop_modal_if_open(self) -> bool:
 842:         """Clica em 'Crop and Save' / 'Cortar e salvar' / 'Save' caso o Flow abra modal de recorte."""
 843:         assert self._page is not None
 844:         p = self._page
 845:         crop_sels = (
 846:             'button:has-text("Crop and Save")',
 847:             'button:has-text("Crop and save")',
 848:             'button:has-text("Cortar e salvar")',
 849:             'button:has-text("Save")',
 850:             'button:has-text("Salvar")',
 851:             'button:has-text("Confirm")',
 852:             'button:has-text("Confirmar")',
 853:         )
 854:         for _ in range(4):
 855:             p.wait_for_timeout(600)
 856:             for frame in p.frames:
 857:                 for sel in crop_sels:
 858:                     btn = frame.locator(sel).last
 859:                     try:
 860:                         if btn.count() > 0 and btn.is_visible() and btn.is_enabled():
 861:                             box = btn.bounding_box()
 862:                             if box:
 863:                                 self._smooth_click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
 864:                             else:
 865:                                 btn.click()
 866:                             p.wait_for_timeout(1200)
 867:                             return True
 868:                     except Exception:
 869:                         continue
 870:         return False
 871: 
 872:     def _find_all_file_inputs(self):
 873:         assert self._page is not None
 874:         found = []
 875:         for frame in self._page.frames:
 876:             locs = frame.locator('input[type="file"]')
 877:             try:
 878:                 n = locs.count()
 879:             except Exception:
 880:                 n = 0
 881:             for i in range(n):
 882:                 found.append((frame, locs.nth(i)))
 883:         return found
 884: 
 885:     def _remove_composer_chips(self, keep_first: int = 0) -> int:
 886:         """Remove chips/anexos do composer mantendo os `keep_first` primeiros (Folha + 3x4 fixos)."""
 887:         assert self._page is not None
 888:         removed = 0
 889:         try:
 890:             removed = int(
 891:                 self._page.evaluate(
 892:                     """(keepFirst) => {
 893:                         const btns = [];
 894:                         for (const b of document.querySelectorAll('button')) {
 895:                             const r = b.getBoundingClientRect();
 896:                             if (r.width <= 0 || r.height <= 0 || r.width >= 48 || r.top < window.innerHeight * 0.45) continue;
 897:                             const txt = (b.innerText || '').trim().toLowerCase();
 898:                             const aria = (b.getAttribute('aria-label') || '').toLowerCase();
 899:                             if (txt === 'close' || txt === 'cancel' || aria.includes('remove') || aria.includes('remover')) {
 900:                                 btns.push({ el: b, x: r.left });
 901:                             }
 902:                         }
 903:                         btns.sort((a, b) => a.x - b.x);
 904:                         let count = 0;
 905:                         for (let i = btns.length - 1; i >= keepFirst; i--) {
 906:                             btns[i].el.click();
 907:                             count++;
 908:                         }
 909:                         return count;
 910:                     }""",
 911:                     keep_first,
 912:                 )
 913:                 or 0
 914:             )
 915:         except Exception:
 916:             pass
 917:         return removed
 918: 
 919:     def _upload_ingredients(
 920:         self,
 921:         ingredients: list[str],
 922:         *,
 923:         identity_count: int = 0,
 924:         status_cb: Callable[[str], None] | None = None,
 925:     ) -> None:
 926:         assert self._page is not None
 927:         p = self._page
 928: 
 929:         fixed_id = tuple(ingredients[:identity_count]) if identity_count > 0 else ()
 930:         cur_chips = self._count_attached_chips()
 931:         reuse_pinned = bool(
 932:             fixed_id
 933:             and self._pinned_identity == fixed_id
 934:             and self._pinned_url == (p.url or "")
 935:             and cur_chips >= identity_count
 936:         )
 937: 
 938:         if reuse_pinned:
 939:             # Mantém Folha + 3x4 já subidas e remove apenas a referência anterior!
 940:             self._remove_composer_chips(keep_first=identity_count)
 941:             p.wait_for_timeout(500)
 942:             to_upload = list(ingredients[identity_count:])
 943:             if status_cb and to_upload:
 944:                 status_cb(
 945:                     f"Folha (+3x4) já fixadas no Flow — subindo apenas a referência {Path(to_upload[0]).name}…"
 946:                 )
 947:         else:
 948:             # 1º item do lote (ou mudou de modelo/projeto): sobe Folha (+3x4) + Referência 1 de uma vez!
 949:             self._remove_composer_chips(keep_first=0)
 950:             p.wait_for_timeout(500)
 951:             to_upload = list(ingredients)
 952:             if status_cb:
 953:                 status_cb(f"1º envio do lote: subindo Folha + referência de uma vez ({len(to_upload)} arquivos)…")
 954: 
 955:         if not to_upload:
 956:             return
 957: 
 958:         before_chips = self._count_attached_chips()
 959:         before_imgs = self._snapshot_media_srcs()
 960: 
 961:         # 1) Tenta input[type="file"] já montado no DOM (envia todos de uma vez se suportar multiple!)
 962:         file_inputs = self._find_all_file_inputs()
 963:         uploaded_count = 0
 964: 
 965:         if file_inputs:
 966:             chosen = file_inputs[0][1]
 967:             for _fr, loc in file_inputs:
 968:                 try:
 969:                     acc = (loc.get_attribute("accept") or "").lower()
 970:                     if "image" in acc or not acc:
 971:                         chosen = loc
 972:                         break
 973:                 except Exception:
 974:                     pass
 975: 
 976:             is_multi = False
 977:             try:
 978:                 is_multi = bool(chosen.get_attribute("multiple") is not None)
 979:             except Exception:
 980:                 pass
 981: 
 982:             if is_multi and len(to_upload) > 1:
 983:                 try:
 984:                     chosen.set_input_files(to_upload)
 985:                     p.wait_for_timeout(1600)
 986:                     for _ in range(len(to_upload)):
 987:                         if not self._confirm_crop_modal_if_open():
 988:                             break
 989:                     uploaded_count = len(to_upload)
 990:                 except Exception:
 991:                     uploaded_count = 0
 992: 
 993:             if uploaded_count == 0:
 994:                 for idx, ing in enumerate(to_upload, 1):
 995:                     if status_cb:
 996:                         status_cb(f"Anexando {idx}/{len(to_upload)}: {Path(ing).name}")
 997:                     try:
 998:                         chosen.set_input_files(ing)
 999:                         p.wait_for_timeout(1200)
1000:                         self._confirm_crop_modal_if_open()
1001:                         p.wait_for_timeout(random.randint(600, 1000))
1002:                         uploaded_count += 1
1003:                     except Exception:
1004:                         break
1005: 
1006:         # 2) Se não havia input[type="file"] (ou falhou), clica no botão '+' / 'add_2' / 'Upload'
1007:         if uploaded_count < len(to_upload):
1008:             add_selectors = (
1009:                 'button:has-text("add_2")',
1010:                 'button:has(i:text-is("add_2"))',
1011:                 'button:has(span:text-is("add_2"))',
1012:                 'button:has(i:text-is("add"))',
1013:                 'button:has(span:text-is("add"))',
1014:                 'button:has(i:text-is("add_photo_alternate"))',
1015:                 'button:has(i:text-is("upload"))',
1016:                 'button[aria-label*="Add" i]',
1017:                 'button[aria-label*="Upload" i]',
1018:                 'button[aria-label*="Adicionar" i]',
1019:                 'button[aria-label*="Fazer upload" i]',
1020:                 'button:has-text("Upload")',
1021:                 'button:has-text("Fazer upload")',
1022:                 'button:has-text("Add")',
1023:                 'button:has-text("Adicionar")',
1024:             )
1025:             remaining = to_upload[uploaded_count:]
1026:             for idx, ing in enumerate(remaining, uploaded_count + 1):
1027:                 if status_cb:
1028:                     status_cb(f"Anexando {idx}/{len(to_upload)}: {Path(ing).name}")
1029:                 ok_one = False
1030:                 for frame in p.frames:
1031:                     if ok_one:
1032:                         break
1033:                     for sel in add_selectors:
1034:                         btn = frame.locator(sel).last
1035:                         try:
1036:                             if btn.count() == 0 or not btn.is_visible():
1037:                                 continue
1038:                             box = btn.bounding_box()
1039:                             try:
1040:                                 with p.expect_file_chooser(timeout=3000) as fc_info:
1041:                                     if box:
1042:                                         self._smooth_click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
1043:                                     else:
1044:                                         btn.click()
1045:                                 fc = fc_info.value
1046:                                 if fc.is_multiple() and idx == 1 and len(to_upload) > 1:
1047:                                     fc.set_files(to_upload)
1048:                                     uploaded_count = len(to_upload)
1049:                                     ok_one = True
1050:                                 else:
1051:                                     fc.set_files(ing)
1052:                                     uploaded_count += 1
1053:                                     ok_one = True
1054:                             except Exception:
1055:                                 p.wait_for_timeout(500)
1056:                                 sub_fi = self._find_all_file_inputs()
1057:                                 if sub_fi:
1058:                                     sub_fi[-1][1].set_input_files(ing)
1059:                                     uploaded_count += 1
1060:                                     ok_one = True
1061:                                 else:
1062:                                     for up_sel in (
1063:                                         'button:has-text("Upload")',
1064:                                         'button:has-text("Fazer upload")',
1065:                                         '[role="menuitem"]:has-text("Upload")',
1066:                                         '[role="menuitem"]:has-text("Fazer upload")',
1067:                                     ):
1068:                                         up_btn = frame.locator(up_sel).first
1069:                                         if up_btn.count() > 0 and up_btn.is_visible():
1070:                                             with p.expect_file_chooser(timeout=4000) as fc2:
1071:                                                 up_btn.click()
1072:                                             fc2.value.set_files(ing)
1073:                                             uploaded_count += 1
1074:                                             ok_one = True
1075:                                             break
1076:                             if ok_one:
1077:                                 p.wait_for_timeout(1200)
1078:                                 self._confirm_crop_modal_if_open()
1079:                                 p.wait_for_timeout(random.randint(600, 1000))
1080:                                 break
1081:                         except Exception:
1082:                             continue
1083:                 if uploaded_count >= len(to_upload):
1084:                     break
1085: 
1086:         after_chips = self._count_attached_chips()
1087:         after_imgs = self._snapshot_media_srcs()
1088:         if uploaded_count == 0 or (after_chips <= before_chips and len(after_imgs) <= len(before_imgs)):
1089:             self._pinned_identity = None
1090:             self._pinned_url = ""
1091:             raise RuntimeError(
1092:                 "Upload das imagens não foi confirmado no Google Flow (nenhum anexo novo apareceu no composer). "
1093:                 "Abra um projeto no Flow e clique em '🔎 DOM' para verificar os botões."
1094:             )
1095: 
1096:         if fixed_id:
1097:             self._pinned_identity = fixed_id
1098:             self._pinned_url = p.url or ""
1099: 
1100:     def _find_create_button_box(self) -> dict | None:
1101:         """Localiza o botão real de Criar/Gerar (`arrow_forward` / ícone de envio) e devolve sua bounding box."""
1102:         assert self._page is not None
1103:         p = self._page
1104:         selectors = (
1105:             'button:has-text("arrow_forward")',
1106:             'button:has(i:text-is("arrow_forward"))',
1107:             'button:has(span:text-is("arrow_forward"))',
1108:             'button:has(i:text-is("east"))',
1109:             'button:has(i:text-is("send"))',
1110:             'button[aria-label*="Create" i]',
1111:             'button[aria-label*="Generate" i]',
1112:             'button[aria-label*="Gerar" i]',
1113:             'button[aria-label*="Criar" i]',
1114:             'button[aria-label*="Submit" i]',
1115:             'button[aria-label*="Enviar" i]',
1116:             'button:has-text("Generate")',
1117:             'button:has-text("Gerar")',
1118:             'button:has-text("Create")',
1119:             'button:has-text("Criar")',
1120:             'button[type="submit"]',
1121:         )
1122:         for frame in p.frames:
1123:             for sel in selectors:
1124:                 locs = frame.locator(sel)
1125:                 try:
1126:                     cnt = locs.count()
1127:                 except Exception:
1128:                     cnt = 0
1129:                 for i in range(cnt - 1, -1, -1):
1130:                     btn = locs.nth(i)
1131:                     try:
1132:                         if not btn.is_visible():
1133:                             continue
1134:                         if not btn.is_enabled():
1135:                             continue
1136:                         aria_dis = (btn.get_attribute("aria-disabled") or "").lower()
1137:                         if aria_dis == "true":
1138:                             continue
1139:                         box = btn.bounding_box()
1140:                         if box and box["width"] > 10 and box["height"] > 10:
1141:                             return box
1142:                     except Exception:
1143:                         continue
1144:         return None
1145: 
1146:     def _collect_candidate_outputs(self, mode: str) -> list[tuple[object, str]]:
1147:         """Escaneia documento principal + iframes atrás de mídias geradas pelo Google Flow."""
1148:         assert self._page is not None
1149:         out: list[tuple[object, str]] = []
1150:         seen: set[str] = set()
1151:         for frame in self._page.frames:
1152:             try:
1153:                 found = frame.evaluate(
1154:                     """(mode) => {
1155:                         const res = [];
1156:                         if (mode === 'video') {
1157:                             for (const v of document.querySelectorAll('video')) {
1158:                                 const s = v.currentSrc || v.src || (v.querySelector('source') ? v.querySelector('source').src : '');
1159:                                 if (s) res.push(s);
1160:                             }
1161:                             return res;
1162:                         }
1163:                         for (const img of document.querySelectorAll('img')) {
1164:                             const s = img.currentSrc || img.src || '';
1165:                             if (!s || !img.complete) continue;
1166:                             const r = img.getBoundingClientRect();
1167:                             // Ignora miniaturas pequenas da barra de anexos/composer
1168:                             if (r.width < 120 || r.height < 120) continue;
1169:                             if (img.naturalWidth < 380 || img.naturalHeight < 380) continue;
1170:                             const isFlowMedia = s.includes('getMediaUrlRedirect') || s.includes('storage.googleapis.com') || s.includes('googleusercontent.com') || s.startsWith('blob:');
1171:                             if (isFlowMedia) {
1172:                                 res.push(s);
1173:                             }
1174:                         }
1175:                         return res;
1176:                     }""",
1177:                     mode,
1178:                 )
1179:                 for src in (found or []):
1180:                     if src not in seen:
1181:                         seen.add(src)
1182:                         out.append((frame, src))
1183:             except Exception:
1184:                 continue
1185:         return out
1186: 
1187:     def _try_download_2k_individual(
1188:         self,
1189:         frame,
1190:         src: str,
1191:         out_dir: Path,
1192:         ref_stem: str,
1193:         ts: str,
1194:         idx: int,
1195:         *,
1196:         status_cb: Callable[[str], None] | None = None,
1197:     ) -> str | None:
1198:         """Tenta baixar a imagem individual em 2K via hover -> botão Download -> opção 2K no Flow."""
1199:         assert self._page is not None
1200:         p = self._page
1201:         try:
1202:             rect = frame.evaluate(
1203:                 """(targetSrc) => {
1204:                     for (const img of document.querySelectorAll('img')) {
1205:                         const s = img.currentSrc || img.src || '';
1206:                         if (s === targetSrc) {
1207:                             const r = img.getBoundingClientRect();
1208:                             if (r.width > 80 && r.height > 80) {
1209:                                 return { x: r.left, y: r.top, w: r.width, h: r.height };
1210:                             }
1211:                         }
1212:                     }
1213:                     return null;
1214:                 }""",
1215:                 src,
1216:             )
1217:             if not rect:
1218:                 return None
1219: 
1220:             # Hover suave sobre o card para revelar os botões de ação da imagem
1221:             self._smooth_move(rect["x"] + rect["w"] / 2, rect["y"] + rect["h"] / 2)
1222:             p.wait_for_timeout(450)
1223: 
1224:             # Procura botão Download / Baixar próximo à área do card
1225:             dl_btn_xy = frame.evaluate(
1226:                 """(box) => {
1227:                     const pad = 40;
1228:                     for (const b of document.querySelectorAll('button, [role="button"]')) {
1229:                         const r = b.getBoundingClientRect();
1230:                         if (r.width <= 0 || r.height <= 0) continue;
1231:                         if (r.right < box.x - pad || r.left > box.x + box.w + pad) continue;
1232:                         if (r.bottom < box.y - pad || r.top > box.y + box.h + pad) continue;
1233:                         const txt = (b.innerText || '').trim().toLowerCase();
1234:                         const aria = (b.getAttribute('aria-label') || '').toLowerCase();
1235:                         if (txt.includes('download') || txt.includes('baixar') || aria.includes('download') || aria.includes('baixar')) {
1236:                             return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
1237:                         }
1238:                     }
1239:                     return null;
1240:                 }""",
1241:                 rect,
1242:             )
1243:             if not dl_btn_xy:
1244:                 return None
1245: 
1246:             # Clica no botão de download: pode baixar direto OU abrir menu com opção 2K
1247:             try:
1248:                 with p.expect_download(timeout=4500) as direct_dl:
1249:                     self._smooth_click(dl_btn_xy["x"], dl_btn_xy["y"])
1250:                 dl = direct_dl.value
1251:             except Exception:
1252:                 # Menu aberto: seleciona explicitamente a opção 2K ("2K", "Aprimorar para 2K", "Upscale to 2K")
1253:                 p.wait_for_timeout(400)
1254:                 opt_2k_sels = (
1255:                     '[role="menuitem"]:has-text("2K")',
1256:                     '[role="menuitem"]:has-text("2k")',
1257:                     'button:has-text("2K")',
1258:                     'button:has-text("2k")',
1259:                     'li:has-text("2K")',
1260:                     '[role="option"]:has-text("2K")',
1261:                 )
1262:                 dl = None
1263:                 for sel in opt_2k_sels:
1264:                     loc = frame.locator(sel).last
1265:                     try:
1266:                         if loc.count() > 0 and loc.is_visible() and loc.is_enabled():
1267:                             if status_cb:
1268:                                 status_cb(f"Aprimorando imagem {idx} para 2K no Flow…")
1269:                             box2k = loc.bounding_box()
1270:                             with p.expect_download(timeout=45000) as dl_2k:
1271:                                 if box2k:
1272:                                     self._smooth_click(box2k["x"] + box2k["width"] / 2, box2k["y"] + box2k["height"] / 2)
1273:                                 else:
1274:                                     loc.click()
1275:                             dl = dl_2k.value
1276:                             break
1277:                     except Exception:
1278:                         continue
1279:                 if dl is None:
1280:                     try:
1281:                         p.keyboard.press("Escape")
1282:                     except Exception:
1283:                         pass
1284:                     return None
1285: 
1286:             ext = Path(dl.suggested_filename or "").suffix or ".png"
1287:             dst = out_dir / f"flow_{ref_stem}_{ts}_{idx}_2k{ext}"
1288:             tmp = dst.with_suffix(dst.suffix + ".tmp")
1289:             dl.save_as(str(tmp))
1290:             os.replace(tmp, dst)
1291:             p.wait_for_timeout(random.randint(450, 850))
1292:             return str(dst)
1293:         except Exception:
1294:             return None
1295: 
1296:     def _download_generated_media(
1297:         self,
1298:         new_items: list[tuple[object, str]],
1299:         out_dir: Path,
1300:         ref_stem: str,
1301:         mode: str,
1302:         max_files: int = 4,
1303:         prefer_2k: bool = True,
1304:         status_cb: Callable[[str], None] | None = None,
1305:     ) -> list[str]:
1306:         assert self._page is not None
1307:         p = self._page
1308:         out_dir.mkdir(parents=True, exist_ok=True)
1309:         ts = datetime.now().strftime("%Y%m%d_%H%M%S")
1310:         saved: list[str] = []
1311:         limit = max(1, int(max_files))
1312: 
1313:         for idx, (frame, src) in enumerate(new_items[:limit], 1):
1314:             # 1) Preferência SOP: download individual em 2K (com fallback automático para fetch)
1315:             if prefer_2k and mode == "image":
1316:                 path_2k = self._try_download_2k_individual(
1317:                     frame, src, out_dir, ref_stem, ts, idx, status_cb=status_cb
1318:                 )
1319:                 if path_2k:
1320:                     saved.append(path_2k)
1321:                     continue
1322: 
1323:             # 2) Fallback direto via fetch() no frame autenticado (preserva cookies/blob)
1324:             try:
1325:                 b64_data = frame.evaluate(
1326:                     """async (url) => {
1327:                         const r = await fetch(url, { credentials: 'include' });
1328:                         const blob = await r.blob();
1329:                         return await new Promise((resolve, reject) => {
1330:                             const fr = new FileReader();
1331:                             fr.onloadend = () => resolve({ dataUrl: fr.result, mime: blob.type || '' });
1332:                             fr.onerror = reject;
1333:                             fr.readAsDataURL(blob);
1334:                         });
1335:                     }""",
1336:                     src,
1337:                 )
1338:                 data_url = str((b64_data or {}).get("dataUrl", ""))
1339:                 mime = str((b64_data or {}).get("mime", "")).lower()
1340:                 if "," not in data_url:
1341:                     continue
1342:                 raw_bytes = base64.b64decode(data_url.split(",", 1)[1])
1343:                 if len(raw_bytes) < 4096:
1344:                     continue
1345:                 if "mp4" in mime or "video" in mime:
1346:                     ext = ".mp4"
1347:                 elif "jpeg" in mime or "jpg" in mime:
1348:                     ext = ".jpg"
1349:                 elif "webp" in mime:
1350:                     ext = ".webp"
1351:                 else:
1352:                     ext = ".png"
1353:                 dst = out_dir / f"flow_{ref_stem}_{ts}_{idx}{ext}"
1354:                 tmp = dst.with_suffix(dst.suffix + ".tmp")
1355:                 tmp.write_bytes(raw_bytes)
1356:                 os.replace(tmp, dst)
1357:                 saved.append(str(dst))
1358:             except Exception:
1359:                 continue
1360: 
1361:         if saved:
1362:             return saved
1363: 
1364:         # 3) Último fallback: botão nativo Download/Baixar do Flow
1365:         for frame in p.frames:
1366:             for sel in (
1367:                 'button[aria-label*="Download" i]',
1368:                 'button[aria-label*="Baixar" i]',
1369:                 'button:has(i:text-is("download"))',
1370:                 'button:has-text("Download")',
1371:                 'button:has-text("Baixar")',
1372:             ):
1373:                 btn = frame.locator(sel).last
1374:                 try:
1375:                     if btn.count() > 0 and btn.is_visible():
1376:                         with p.expect_download(timeout=15000) as dl_info:
1377:                             btn.click()
1378:                         dl = dl_info.value
1379:                         ext = Path(dl.suggested_filename or "").suffix or (".mp4" if mode == "video" else ".png")
1380:                         dst = out_dir / f"flow_{ref_stem}_{ts}{ext}"
1381:                         tmp = dst.with_suffix(dst.suffix + ".tmp")
1382:                         dl.save_as(str(tmp))
1383:                         os.replace(tmp, dst)
1384:                         saved.append(str(dst))
1385:                         return saved
1386:                 except Exception:
1387:                     continue
1388: 
1389:         return saved
1390: 
1391:     def _click_first_visible(
1392:         self,
1393:         selectors: tuple[str, ...],
1394:         *,
1395:         root: object | None = None,
1396:         prefer_last: bool = False,
1397:     ) -> bool:
1398:         assert self._page is not None
1399:         p = self._page
1400:         targets = [root] if root is not None else list(p.frames)
1401:         for scope in targets:
1402:             for sel in selectors:
1403:                 try:
1404:                     base_loc = scope.locator(sel)
1405:                     cnt = base_loc.count()
1406:                     if cnt <= 0:
1407:                         continue
1408:                     order = range(cnt - 1, -1, -1) if prefer_last else range(cnt)
1409:                     for idx in order:
1410:                         loc = base_loc.nth(idx)
1411:                         if not (loc.is_visible() and loc.is_enabled()):
1412:                             continue
1413:                         box = loc.bounding_box()
1414:                         if box:
1415:                             self._smooth_click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
1416:                         else:
1417:                             loc.click()
1418:                         p.wait_for_timeout(320)
1419:                         return True
1420:                 except Exception:
1421:                     continue
1422:         return False
1423: 
1424:     def _find_settings_popover(self) -> object | None:
1425:         """Localiza o container do popover de configurações aberto (Radix/MUI/dialog)."""
1426:         assert self._page is not None
1427:         popover_sels = (
1428:             '[data-radix-popper-content-wrapper]:has-text("Nível de raciocínio")',
1429:             '[data-radix-popper-content-wrapper]:has-text("Thinking")',
1430:             '[data-radix-popper-content-wrapper]:has-text("1k")',
1431:             '[data-radix-popper-content-wrapper]:has-text("x4")',
1432:             '[role="dialog"]:has-text("Nível de raciocínio")',
1433:             '[role="dialog"]:has-text("Thinking")',
1434:             '[role="dialog"]:has-text("1k")',
1435:             '[role="dialog"]:has-text("x4")',
1436:             '[role="menu"]:has-text("1k")',
1437:             '[role="menu"]:has-text("x4")',
1438:         )
1439:         for frame in self._page.frames:
1440:             for sel in popover_sels:
1441:                 try:
1442:                     loc = frame.locator(sel).last
1443:                     if loc.count() > 0 and loc.is_visible():
1444:                         return loc
1445:                 except Exception:
1446:                     continue
1447:         return None
1448: 
1449:     def _popover_has_visible(self, root: object | None, selectors: tuple[str, ...]) -> bool:
1450:         assert self._page is not None
1451:         targets = [root] if root is not None else list(self._page.frames)
1452:         for scope in targets:
1453:             for sel in selectors:
1454:                 try:
1455:                     loc = scope.locator(sel).last
1456:                     if loc.count() > 0 and loc.is_visible():
1457:                         return True
1458:                 except Exception:
1459:                     continue
1460:         return False
1461: 
1462:     def _ensure_flow_settings(
1463:         self,
1464:         *,
1465:         mode: str = "image",
1466:         aspect_ratio: str = "9:16",
1467:         model_name: str = "Nano Banana 3",
1468:         resolution: str = "1k",
1469:         thinking_level: str = "Baixo",
1470:         batch_count: int = 4,
1471:         status_cb: Callable[[str], None] | None = None,
1472:     ) -> None:
1473:         """Abre o popover de configurações do Google Flow e aplica sempre o padrão configurado.
1474: 
1475:         Padrão: Imagem | 9:16 | Nano Banana 3 | 1k | Nível de raciocínio: Baixo | x4.
1476:         """
1477:         assert self._page is not None
1478:         p = self._page
1479:         sig = (mode, aspect_ratio, model_name, resolution, thinking_level, int(batch_count))
1480:         if self._settings_sig == sig and self._settings_url == (p.url or ""):
1481:             return
1482: 
1483:         if status_cb:
1484:             status_cb(
1485:                 f"Aplicando padrão no Flow: {mode.upper()} • {aspect_ratio} • "
1486:                 f"{model_name} • {resolution} • {thinking_level} • x{batch_count}"
1487:             )
1488: 
1489:         # Se o popover já não estiver aberto, clica no botão trigger na barra do prompt
1490:         popover = self._find_settings_popover()
1491:         if popover is None:
1492:             popover_open = self._click_first_visible((
1493:                 'button:has-text("Nano Banana")',
1494:                 'button:has-text("Imagen")',
1495:                 'button:has-text("Veo")',
1496:                 'button:has-text("x4")',
1497:                 'button:has-text("x1")',
1498:                 'button:has-text("x2")',
1499:                 'button:has-text("x3")',
1500:                 'button:has(i:text-is("tune"))',
1501:                 'button:has(span:text-is("tune"))',
1502:                 'button[aria-label*="Settings" i]',
1503:                 'button[aria-label*="Configurações" i]',
1504:             ))
1505:             if not popover_open:
1506:                 return
1507:             p.wait_for_timeout(450)
1508:             popover = self._find_settings_popover()
1509: 
1510:         # Quando não encontramos wrapper explícito, prefer_last evita clicar no trigger da barra principal
1511:         use_last = popover is None
1512: 
1513:         # 1) Modo (Imagem / Vídeo)
1514:         if mode == "image":
1515:             self._click_first_visible(
1516:                 (
1517:                     'button:has-text("Imagem")',
1518:                     'button:has-text("Image")',
1519:                     '[role="tab"]:has-text("Imagem")',
1520:                     '[role="tab"]:has-text("Image")',
1521:                 ),
1522:                 root=popover,
1523:                 prefer_last=use_last,
1524:             )
1525:         else:
1526:             self._click_first_visible(
1527:                 (
1528:                     'button:has-text("Vídeo")',
1529:                     'button:has-text("Video")',
1530:                     '[role="tab"]:has-text("Vídeo")',
1531:                     '[role="tab"]:has-text("Video")',
1532:                 ),
1533:                 root=popover,
1534:                 prefer_last=use_last,
1535:             )
1536: 
1537:         # 2) Proporção (9:16, 3:4, 1:1, 16:9) — só abre o sub-menu se ainda não estiver na desejada
1538:         if aspect_ratio and not self._popover_has_visible(
1539:             popover, (f'button:has-text("{aspect_ratio}")',)
1540:         ):
1541:             ar_open = self._click_first_visible(
1542:                 (
1543:                     'button:has-text("16:9")',
1544:                     'button:has-text("9:16")',
1545:                     'button:has-text("4:3")',
1546:                     'button:has-text("3:4")',
1547:                     'button:has-text("1:1")',
1548:                 ),
1549:                 root=popover,
1550:                 prefer_last=True,
1551:             )
1552:             if ar_open:
1553:                 self._click_first_visible(
1554:                     (
1555:                         f'[role="option"]:has-text("{aspect_ratio}")',
1556:                         f'[role="menuitem"]:has-text("{aspect_ratio}")',
1557:                         f'li:has-text("{aspect_ratio}")',
1558:                         f'button:has-text("{aspect_ratio}")',
1559:                     ),
1560:                     prefer_last=True,
1561:                 )
1562: 
1563:         # 3) Modelo (Nano Banana 3) — só abre o sub-menu se o popover não mostrar o modelo desejado
1564:         if model_name and not self._popover_has_visible(
1565:             popover, (f'button:has-text("{model_name}")',)
1566:         ):
1567:             mod_open = self._click_first_visible(
1568:                 (
1569:                     'button:has-text("Nano Banana")',
1570:                     'button:has-text("Imagen")',
1571:                     'button:has-text("Veo")',
1572:                 ),
1573:                 root=popover,
1574:                 prefer_last=True,
1575:             )
1576:             if mod_open:
1577:                 self._click_first_visible(
1578:                     (
1579:                         f'[role="option"]:has-text("{model_name}")',
1580:                         f'[role="menuitem"]:has-text("{model_name}")',
1581:                         f'li:has-text("{model_name}")',
1582:                         f'button:has-text("{model_name}")',
1583:                     ),
1584:                     prefer_last=True,
1585:                 )
1586: 
1587:         # 4) Resolução (1k / 2k)
1588:         if resolution:
1589:             self._click_first_visible(
1590:                 (
1591:                     f'button:text-is("{resolution}")',
1592:                     f'button:text-is("{resolution.upper()}")',
1593:                     f'[role="radio"]:has-text("{resolution}")',
1594:                 ),
1595:                 root=popover,
1596:                 prefer_last=use_last,
1597:             )
1598: 
1599:         # 5) Nível de raciocínio (Baixo / Médio / Alto)
1600:         think_map = {
1601:             "Baixo": ("Baixo", "Low"),
1602:             "Médio": ("Médio", "Medium"),
1603:             "Alto": ("Alto", "High"),
1604:         }
1605:         think_labels = think_map.get(thinking_level, (thinking_level,))
1606:         self._click_first_visible(
1607:             tuple(
1608:                 sel for lbl in think_labels for sel in (f'button:text-is("{lbl}")', f'button:has-text("{lbl}")')
1609:             ),
1610:             root=popover,
1611:             prefer_last=use_last,
1612:         )
1613: 
1614:         # 6) Quantidade por geração (x4)
1615:         cnt_lbl = f"x{max(1, min(4, int(batch_count)))}"
1616:         self._click_first_visible(
1617:             (
1618:                 f'button:text-is("{cnt_lbl}")',
1619:                 f'[role="radio"]:text-is("{cnt_lbl}")',
1620:                 f'button:has-text("{cnt_lbl}")',
1621:             ),
1622:             root=popover,
1623:             prefer_last=use_last,
1624:         )
1625: 
1626:         # Fecha popover sem perder as seleções
1627:         try:
1628:             p.keyboard.press("Escape")
1629:             p.wait_for_timeout(350)
1630:         except Exception:
1631:             pass
1632: 
1633:         self._settings_sig = sig
1634:         self._settings_url = p.url or ""
1635: 
1636:     def _generate_item_impl(
1637:         self,
1638:         ingredients: list[str],
1639:         prompt: str,
1640:         out_dir: str | Path,
1641:         *,
1642:         mode: str = "image",
1643:         aspect_ratio: str = "9:16",
1644:         model_name: str = "Nano Banana 3",
1645:         resolution: str = "1k",
1646:         thinking_level: str = "Baixo",
1647:         batch_count: int = 4,
1648:         prefer_2k_download: bool = True,
1649:         identity_count: int = 0,
1650:         status_cb: Callable[[str], None] | None = None,
1651:         cancel_cb: Callable[[], bool] | None = None,
1652:     ) -> list[str]:
1653:         self._ensure_open_impl()
1654:         assert self._page is not None
1655:         p = self._page
1656:         try:
1657:             p.bring_to_front()
1658:         except Exception:
1659:             pass
1660: 
1661:         if status_cb:
1662:             status_cb("Verificando página do Google Flow…")
1663:         if not p.url or ("flow" not in p.url.lower() and "labs.google" not in p.url.lower()):
1664:             p.goto(self.flow_url, wait_until="domcontentloaded", timeout=45000)
1665:             p.wait_for_timeout(2000)
1666: 
1667:         self._check_blockers_on_page()
1668:         self._enter_flow_from_landing()
1669:         self._check_blockers_on_page()
1670: 
1671:         # Se estiver na home sem caixa de prompt, clica suavemente em Novo projeto / New project
1672:         prompt_box = self._find_prompt_box()
1673:         if prompt_box is None:
1674:             for sel in (
1675:                 'button:has-text("Novo projeto")',
1676:                 'button:has-text("New project")',
1677:                 'a:has-text("Novo projeto")',
1678:                 'a:has-text("New project")',
1679:             ):
1680:                 btn = p.locator(sel).first
1681:                 try:
1682:                     if btn.count() > 0 and btn.is_visible():
1683:                         b_rect = btn.bounding_box()
1684:                         if b_rect:
1685:                             self._smooth_click(b_rect["x"] + b_rect["width"] / 2, b_rect["y"] + b_rect["height"] / 2)
1686:                         else:
1687:                             btn.click()
1688:                         p.wait_for_timeout(2500)
1689:                         break
1690:                 except Exception:
1691:                     continue
1692:             prompt_box = self._find_prompt_box()
1693:             if prompt_box is None:
1694:                 self._check_blockers_on_page()
1695:                 raise RuntimeError(
1696:                     "Caixa de prompt do Google Flow não encontrada. Abra um projeto no navegador do Flow."
1697:                 )
1698: 
1699:         # 0) Garante a configuração padrão sempre: Imagem | 9:16 | Nano Banana 3 | 1k | Baixo | x4
1700:         self._ensure_flow_settings(
1701:             mode=mode,
1702:             aspect_ratio=aspect_ratio,
1703:             model_name=model_name,
1704:             resolution=resolution,
1705:             thinking_level=thinking_level,
1706:             batch_count=batch_count,
1707:             status_cb=status_cb,
1708:         )
1709: 
1710:         # 1) Sobe Folha (+3x4 opcional) + Ref 1 de uma vez no 1º item; nos seguintes reaproveita Folha e troca só a Ref
1711:         self._upload_ingredients(ingredients, identity_count=identity_count, status_cb=status_cb)
1712: 
1713:         if cancel_cb and cancel_cb():
1714:             raise RuntimeError("Operação cancelada pelo usuário.")
1715: 
1716:         # 2) Preenche prompt via Slate.js / Input.insertText (p.keyboard.insert_text) e valida leitura de volta
1717:         if status_cb:
1718:             status_cb("Preenchendo prompt no editor do Flow…")
1719:         prompt_box = self._find_prompt_box()
1720:         if prompt_box is None:
1721:             raise RuntimeError("Caixa de prompt desapareceu após anexar ingredientes.")
1722:         box_rect = prompt_box.bounding_box()
1723:         if box_rect:
1724:             self._smooth_click(box_rect["x"] + box_rect["width"] / 2, box_rect["y"] + box_rect["height"] / 2)
1725:         else:
1726:             prompt_box.click()
1727:         p.wait_for_timeout(300)
1728:         p.keyboard.press("Control+A")
1729:         p.wait_for_timeout(100)
1730:         p.keyboard.press("Backspace")
1731:         p.wait_for_timeout(150)
1732:         clean_prompt = " ".join(ln.strip() for ln in (prompt or "").splitlines() if ln.strip())
1733:         p.keyboard.insert_text(clean_prompt)
1734:         p.wait_for_timeout(600)
1735: 
1736:         try:
1737:             typed_val = (prompt_box.inner_text() or "").strip()
1738:         except Exception:
1739:             try:
1740:                 typed_val = (prompt_box.input_value() or "").strip()
1741:             except Exception:
1742:                 typed_val = ""
1743:         if len(typed_val) < min(10, len(clean_prompt)):
1744:             try:
1745:                 prompt_box.fill(clean_prompt)
1746:                 p.wait_for_timeout(400)
1747:             except Exception:
1748:                 pass
1749: 
1750:         # 3) Tira snapshot de TODAS as mídias existentes DEPOIS do upload (evita baixar miniatura do anexo!)
1751:         before_srcs = self._snapshot_media_srcs()
1752: 
1753:         # 4) Clica no botão real Criar/Gerar (`arrow_forward`) com movimento suave de mouse (anti-block)
1754:         btn_box = self._find_create_button_box()
1755:         if btn_box is None:
1756:             raise RuntimeError(
1757:                 "Botão de gerar ('arrow_forward' / Create) não encontrado ou desabilitado no Google Flow. "
1758:                 "Verifique se o prompt/modo estão ativos ou clique em '🔎 DOM'."
1759:             )
1760:         if status_cb:
1761:             status_cb(
1762:                 f"Disparando geração ({model_name} • x{batch_count}, clique suave em "
1763:                 f"x={int(btn_box['x'] + btn_box['width']/2)}, y={int(btn_box['y'] + btn_box['height']/2)})…"
1764:             )
1765:         self._smooth_click(btn_box["x"] + btn_box["width"] / 2, btn_box["y"] + btn_box["height"] / 2)
1766: 
1767:         # Espera inicial para o Flow iniciar o job antes do polling
1768:         p.wait_for_timeout(5000)
1769: 
1770:         # 5) Polling aguardando todas as mídias (ex.: x4) estabilizarem
1771:         expected = max(1, int(batch_count)) if mode == "image" else 1
1772:         deadline = time.time() + self.timeout_seconds
1773:         stable_candidate: list[tuple[object, str]] = []
1774:         prev_fresh_urls: list[str] = []
1775:         stable_polls = 0
1776: 
1777:         while time.time() < deadline:
1778:             if cancel_cb and cancel_cb():
1779:                 raise RuntimeError("Operação cancelada pelo usuário.")
1780:             self._check_blockers_on_page()
1781: 
1782:             cands = self._collect_candidate_outputs(mode)
1783:             fresh = [(fr, src) for fr, src in cands if src not in before_srcs]
1784:             fresh_urls = [src for _, src in fresh]
1785: 
1786:             if fresh_urls:
1787:                 if fresh_urls == prev_fresh_urls:
1788:                     stable_polls += 1
1789:                 else:
1790:                     prev_fresh_urls = fresh_urls
1791:                     stable_polls = 1
1792:                 # Se atingiu a quantidade esperada (x4) por 2 polls, ou se estabilizou por 4 polls (~12s)
1793:                 if (len(fresh_urls) >= expected and stable_polls >= 2) or stable_polls >= 4:
1794:                     stable_candidate = fresh
1795:                     break
1796:             p.wait_for_timeout(3000)
1797: 
1798:         if not stable_candidate:
1799:             raise RuntimeError(
1800:                 f"Tempo esgotado ({self.timeout_seconds}s) aguardando nova mídia do Google Flow."
1801:             )
1802: 
1803:         if status_cb:
1804:             dl_tag = "em 2K individual" if (prefer_2k_download and mode == "image") else ""
1805:             status_cb(f"Baixando {min(len(stable_candidate), expected)} resultado(s) {dl_tag}…")
1806:         ref_stem = Path(ingredients[-1]).stem
1807:         saved = self._download_generated_media(
1808:             stable_candidate,
1809:             Path(out_dir),
1810:             ref_stem,
1811:             mode,
1812:             max_files=expected,
1813:             prefer_2k=prefer_2k_download,
1814:             status_cb=status_cb,
1815:         )
1816:         if not saved:
1817:             raise RuntimeError("Geração concluída na tela, mas não foi possível baixar o arquivo.")
1818:         return saved
```

### Hotspot: Contrato completo `FlowConfig`, `FlowJobItem`, política 5x e logs (`flow_queue.py`)
#### `flow_queue.py` (`L1–L410`)
```python
   1: """Fila thread-safe e persistência atômica para automação em lote no Google Flow.
   2: 
   3: Cada item combina a identidade fixa da modelo (imagem folha / character sheet + foto 3x4)
   4: com uma imagem de referência (pose/roupa/cenário) para geração em massa no Google Flow.
   5: """
   6: from __future__ import annotations
   7: 
   8: import json
   9: import os
  10: import random
  11: import threading
  12: import uuid
  13: from dataclasses import asdict, dataclass, field
  14: from datetime import datetime
  15: from pathlib import Path
  16: 
  17: VALID_FLOW_STATUSES = ("queued", "running", "done", "failed", "paused")
  18: VALID_FLOW_MODES = ("image", "video")
  19: VALID_ASPECT_RATIOS = ("9:16", "3:4", "1:1", "16:9")
  20: 
  21: DEFAULT_FLOW_PROMPT = (
  22:     "Candid vertical 9:16 smartphone photo of the exact same woman from the attached reference sheet. "
  23:     "Recreate the exact framing, pose, outfit style, lighting, and background environment of the reference image. "
  24:     "Body kept exactly as in the reference, never slimmed down. "
  25:     "Raw smartphone photo quality, real skin texture with pores, no studio look, no plastic skin, "
  26:     "no beauty filter, no text, no watermark. Never change her face, hair color or body. "
  27:     "No extra people, no distorted hands."
  28: )
  29: 
  30: # Variações progressivas (1 detalhe mínimo da vestimenta por vez) em recusa de política no Flow
  31: POLICY_WARDROBE_TWEAKS: tuple[str, ...] = (
  32:     "Adjust only the neckline slightly higher for a casual everyday fit, keeping the exact same woman, pose, and scene.",
  33:     "Use a relaxed casual cotton top with slightly fuller coverage, keeping the exact same face, hair, body, and setting.",
  34:     "Add a light open casual cardigan or overshirt over the outfit, keeping the exact same woman, pose, and lighting.",
  35:     "Keep a natural everyday modest casual streetwear version of the outfit, raw smartphone photo, same woman and scene.",
  36: )
  37: 
  38: 
  39: def build_identity_prompt(base_prompt: str, identity_anchor: str = "") -> str:
  40:     """Injeta a âncora física da modelo no prompt sem duplicar se já estiver presente."""
  41:     prompt = (base_prompt or DEFAULT_FLOW_PROMPT).strip()
  42:     anchor = " ".join((identity_anchor or "").split()).strip().rstrip(".")
  43:     if not anchor:
  44:         return prompt
  45:     if anchor.lower() in prompt.lower():
  46:         return prompt
  47:     marker = "attached reference sheet."
  48:     idx = prompt.lower().find(marker)
  49:     if idx >= 0:
  50:         pos = idx + len(marker)
  51:         return f"{prompt[:pos]} {anchor}.{prompt[pos:]}"
  52:     return f"{anchor}. {prompt}"
  53: 
  54: 
  55: def apply_policy_tweak(base_prompt: str, attempt_index: int) -> str:
  56:     """Aplica ajuste mínimo de vestimenta nas tentativas 2..5 após recusa por política."""
  57:     prompt = (base_prompt or DEFAULT_FLOW_PROMPT).strip()
  58:     if attempt_index <= 1:
  59:         return prompt
  60:     tweak_idx = min(attempt_index - 2, len(POLICY_WARDROBE_TWEAKS) - 1)
  61:     tweak = POLICY_WARDROBE_TWEAKS[tweak_idx]
  62:     if tweak.lower() in prompt.lower():
  63:         return prompt
  64:     return f"{prompt} {tweak}"
  65: 
  66: 
  67: @dataclass
  68: class FlowJobItem:
  69:     id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
  70:     ref_image: str = ""
  71:     prompt: str = DEFAULT_FLOW_PROMPT
  72:     mode: str = "image"           # "image" | "video"
  73:     aspect_ratio: str = "9:16"    # "9:16" | "3:4" | "1:1" | "16:9"
  74:     status: str = "queued"        # queued | running | done | failed | paused
  75:     output_paths: list[str] = field(default_factory=list)
  76:     attempt_count: int = 0
  77:     claim_token: str = ""
  78:     created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
  79:     finished_at: str = ""
  80:     error_log: str = ""
  81: 
  82: 
  83: VALID_FLOW_MODELS = ("Nano Banana 3", "Nano Banana 2.1", "Nano Banana 2", "Imagen 4", "Veo 3.1")
  84: VALID_FLOW_RESOLUTIONS = ("1k", "2k")
  85: VALID_THINKING_LEVELS = ("Baixo", "Médio", "Alto")
  86: VALID_BATCH_COUNTS = (1, 2, 3, 4)
  87: 
  88: 
  89: @dataclass
  90: class FlowConfig:
  91:     default_prompt: str = DEFAULT_FLOW_PROMPT
  92:     mode: str = "image"
  93:     aspect_ratio: str = "9:16"
  94:     model_name: str = "Nano Banana 3"
  95:     fallback_model_name: str = "Nano Banana 2.1"
  96:     resolution: str = "1k"
  97:     thinking_level: str = "Baixo"
  98:     batch_count: int = 4
  99:     include_3x4: bool = True
 100:     prefer_2k_download: bool = True
 101:     policy_max_retries: int = 5
 102:     unusual_activity_wait_seconds: int = 300
 103:     delay_min_seconds: int = 15
 104:     delay_max_seconds: int = 35
 105:     max_retries: int = 2
 106:     pause_on_auth_or_credits: bool = True
 107:     auto_attach_to_profile: bool = True
 108:     output_dir: str = ""
 109:     flow_url: str = "https://flow.google.com/"
 110: 
 111: 
 112: class FlowQueue:
 113:     """Fila persistente e thread-safe de gerações no Google Flow."""
 114: 
 115:     def __init__(
 116:         self,
 117:         items: list[FlowJobItem] | None = None,
 118:         config: FlowConfig | None = None,
 119:     ) -> None:
 120:         self._lock = threading.RLock()
 121:         self.items: list[FlowJobItem] = list(items or [])
 122:         self.config: FlowConfig = config or FlowConfig()
 123: 
 124:     def add_references(
 125:         self,
 126:         paths: list[str | Path],
 127:         *,
 128:         prompt: str = "",
 129:         mode: str = "",
 130:         aspect_ratio: str = "",
 131:         dedupe: bool = True,
 132:     ) -> list[FlowJobItem]:
 133:         added: list[FlowJobItem] = []
 134:         p_txt = (prompt or self.config.default_prompt or DEFAULT_FLOW_PROMPT).strip()
 135:         m_val = mode if mode in VALID_FLOW_MODES else self.config.mode
 136:         ar_val = aspect_ratio if aspect_ratio in VALID_ASPECT_RATIOS else self.config.aspect_ratio
 137: 
 138:         with self._lock:
 139:             existing_pending = {
 140:                 str(Path(it.ref_image))
 141:                 for it in self.items
 142:                 if it.status in ("queued", "running", "paused") and it.ref_image
 143:             }
 144:             for raw_p in paths:
 145:                 if not raw_p:
 146:                     continue
 147:                 s = str(raw_p)
 148:                 if dedupe and s in existing_pending:
 149:                     continue
 150:                 item = FlowJobItem(
 151:                     ref_image=s,
 152:                     prompt=p_txt,
 153:                     mode=m_val,
 154:                     aspect_ratio=ar_val,
 155:                 )
 156:                 self.items.append(item)
 157:                 added.append(item)
 158:                 existing_pending.add(s)
 159:         return added
 160: 
 161:     def remove(self, idx: int) -> bool:
 162:         with self._lock:
 163:             if 0 <= idx < len(self.items) and self.items[idx].status != "running":
 164:                 self.items.pop(idx)
 165:                 return True
 166:             return False
 167: 
 168:     def move_up(self, idx: int) -> int:
 169:         with self._lock:
 170:             if 0 < idx < len(self.items):
 171:                 self.items[idx - 1], self.items[idx] = self.items[idx], self.items[idx - 1]
 172:                 return idx - 1
 173:             return idx
 174: 
 175:     def move_down(self, idx: int) -> int:
 176:         with self._lock:
 177:             if 0 <= idx < len(self.items) - 1:
 178:                 self.items[idx + 1], self.items[idx] = self.items[idx], self.items[idx + 1]
 179:                 return idx + 1
 180:             return idx
 181: 
 182:     def apply_prompt_to_all(self, prompt: str, only_pending: bool = True) -> int:
 183:         txt = (prompt or "").strip()
 184:         with self._lock:
 185:             count = 0
 186:             for it in self.items:
 187:                 if only_pending and it.status not in ("queued", "paused"):
 188:                     continue
 189:                 it.prompt = txt
 190:                 count += 1
 191:             return count
 192: 
 193:     def reset_failed(self) -> int:
 194:         with self._lock:
 195:             count = 0
 196:             for it in self.items:
 197:                 if it.status == "failed":
 198:                     it.status = "queued"
 199:                     it.error_log = ""
 200:                     it.claim_token = ""
 201:                     count += 1
 202:             return count
 203: 
 204:     def next_pending(self) -> FlowJobItem | None:
 205:         with self._lock:
 206:             for it in self.items:
 207:                 if it.status in ("queued", "paused"):
 208:                     return it
 209:             return None
 210: 
 211:     def claim_next(self) -> FlowJobItem | None:
 212:         """Reserva atomicamente o próximo item pendente para geração."""
 213:         with self._lock:
 214:             for it in self.items:
 215:                 if it.status not in ("queued", "paused"):
 216:                     continue
 217:                 it.status = "running"
 218:                 it.claim_token = uuid.uuid4().hex[:12]
 219:                 it.attempt_count += 1
 220:                 return it
 221:             return None
 222: 
 223:     def release_claim(
 224:         self,
 225:         item_id: str,
 226:         claim_token: str,
 227:         new_status: str,
 228:         *,
 229:         output_paths: list[str] | None = None,
 230:         error_log: str = "",
 231:     ) -> bool:
 232:         if new_status not in VALID_FLOW_STATUSES:
 233:             return False
 234:         with self._lock:
 235:             for it in self.items:
 236:                 if it.id != item_id:
 237:                     continue
 238:                 if it.claim_token and claim_token and it.claim_token != claim_token:
 239:                     return False
 240:                 it.status = new_status
 241:                 it.claim_token = ""
 242:                 if output_paths:
 243:                     for p in output_paths:
 244:                         if p and p not in it.output_paths:
 245:                             it.output_paths.append(str(p))
 246:                 if error_log:
 247:                     it.error_log = error_log
 248:                 if new_status == "done":
 249:                     it.finished_at = datetime.now().isoformat(timespec="seconds")
 250:                     it.error_log = ""
 251:                 return True
 252:             return False
 253: 
 254:     def compute_delay_seconds(self, rng: random.Random | None = None) -> int:
 255:         r = rng or random
 256:         lo = max(3, int(self.config.delay_min_seconds))
 257:         hi = max(lo, int(self.config.delay_max_seconds))
 258:         return r.randint(lo, hi)
 259: 
 260:     def stats(self) -> dict[str, int]:
 261:         with self._lock:
 262:             out = {"total": len(self.items), "queued": 0, "running": 0, "done": 0, "failed": 0, "paused": 0}
 263:             for it in self.items:
 264:                 if it.status in out:
 265:                     out[it.status] += 1
 266:             return out
 267: 
 268:     def save(self, path: str | Path) -> None:
 269:         with self._lock:
 270:             p = Path(path)
 271:             p.parent.mkdir(parents=True, exist_ok=True)
 272:             payload = {
 273:                 "versao": 1,
 274:                 "config": asdict(self.config),
 275:                 "items": [asdict(it) for it in self.items],
 276:             }
 277:             tmp = p.with_suffix(p.suffix + ".tmp")
 278:             tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
 279:             os.replace(tmp, p)
 280: 
 281:     @classmethod
 282:     def load(cls, path: str | Path) -> "FlowQueue":
 283:         p = Path(path)
 284:         if not p.exists():
 285:             return cls()
 286:         data = json.loads(p.read_text(encoding="utf-8"))
 287:         cfg_raw = data.get("config") or {}
 288:         cfg_fields = set(FlowConfig.__dataclass_fields__.keys())
 289:         clean_cfg = {k: v for k, v in cfg_raw.items() if k in cfg_fields and v is not None}
 290:         cfg = FlowConfig(**clean_cfg)
 291:         if cfg.mode not in VALID_FLOW_MODES:
 292:             cfg.mode = "image"
 293:         if cfg.aspect_ratio not in VALID_ASPECT_RATIOS:
 294:             cfg.aspect_ratio = "9:16"
 295:         if not str(cfg.model_name or "").strip():
 296:             cfg.model_name = "Nano Banana 3"
 297:         if not str(cfg.fallback_model_name or "").strip():
 298:             cfg.fallback_model_name = "Nano Banana 2.1"
 299:         if cfg.resolution not in VALID_FLOW_RESOLUTIONS:
 300:             cfg.resolution = "1k"
 301:         if cfg.thinking_level not in VALID_THINKING_LEVELS:
 302:             cfg.thinking_level = "Baixo"
 303:         try:
 304:             bc = int(cfg.batch_count)
 305:         except Exception:
 306:             bc = 4
 307:         cfg.batch_count = bc if bc in VALID_BATCH_COUNTS else 4
 308:         cfg.include_3x4 = bool(cfg.include_3x4)
 309:         cfg.prefer_2k_download = bool(cfg.prefer_2k_download)
 310:         try:
 311:             cfg.policy_max_retries = max(1, min(10, int(cfg.policy_max_retries)))
 312:         except Exception:
 313:             cfg.policy_max_retries = 5
 314:         try:
 315:             cfg.unusual_activity_wait_seconds = max(30, min(1800, int(cfg.unusual_activity_wait_seconds)))
 316:         except Exception:
 317:             cfg.unusual_activity_wait_seconds = 300
 318:         if not str(cfg.flow_url or "").strip():
 319:             cfg.flow_url = "https://flow.google.com/"
 320: 
 321:         item_fields = set(FlowJobItem.__dataclass_fields__.keys())
 322:         items: list[FlowJobItem] = []
 323:         for raw in data.get("items", []):
 324:             if not isinstance(raw, dict):
 325:                 continue
 326:             clean = {k: v for k, v in raw.items() if k in item_fields}
 327:             st = clean.get("status", "queued")
 328:             if st == "running":
 329:                 st = "queued"
 330:             clean["status"] = st if st in VALID_FLOW_STATUSES else "queued"
 331:             clean["claim_token"] = ""
 332:             if not isinstance(clean.get("output_paths"), list):
 333:                 clean["output_paths"] = []
 334:             items.append(FlowJobItem(**clean))
 335:         return cls(items=items, config=cfg)
 336: 
 337: 
 338: _FAILURES_LOCK = threading.RLock()
 339: 
 340: 
 341: def record_flow_failure(
 342:     path: str | Path,
 343:     *,
 344:     model_id: str,
 345:     ref_image: str,
 346:     prompt: str,
 347:     reason: str,
 348:     attempts: int = 1,
 349:     status: str = "FALHADO NO FLOW",
 350: ) -> Path:
 351:     """Registra item bloqueado/falhado no Flow em JSON atômico da modelo (`.tmp` + `os.replace`)."""
 352:     p = Path(path)
 353:     with _FAILURES_LOCK:
 354:         p.parent.mkdir(parents=True, exist_ok=True)
 355:         existing: list[dict] = []
 356:         if p.exists():
 357:             try:
 358:                 loaded = json.loads(p.read_text(encoding="utf-8"))
 359:                 if isinstance(loaded, list):
 360:                     existing = loaded
 361:                 elif isinstance(loaded, dict) and isinstance(loaded.get("falhas"), list):
 362:                     existing = loaded["falhas"]
 363:             except Exception:
 364:                 existing = []
 365:         existing.append(
 366:             {
 367:                 "timestamp": datetime.now().isoformat(timespec="seconds"),
 368:                 "modelo": model_id,
 369:                 "status": status,
 370:                 "ref_image": str(ref_image),
 371:                 "ref_name": Path(ref_image).name if ref_image else "",
 372:                 "attempts": int(attempts),
 373:                 "reason": str(reason),
 374:                 "prompt": str(prompt),
 375:             }
 376:         )
 377:         payload = {"versao": 1, "modelo": model_id, "falhas": existing}
 378:         tmp = p.with_suffix(p.suffix + ".tmp")
 379:         tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
 380:         os.replace(tmp, p)
 381:     return p
 382: 
 383: 
 384: def append_prompt_kit(
 385:     out_dir: str | Path,
 386:     *,
 387:     model_name: str,
 388:     ref_image: str,
 389:     prompt: str,
 390:     output_paths: list[str],
 391:     flow_model: str = "Nano Banana 3",
 392: ) -> Path:
 393:     """Mantém `prompts_kit.txt` na pasta do kit com os prompts e arquivos gerados (escrita atômica)."""
 394:     d = Path(out_dir)
 395:     d.mkdir(parents=True, exist_ok=True)
 396:     kit_file = d / "prompts_kit.txt"
 397:     with _FAILURES_LOCK:
 398:         prev = kit_file.read_text(encoding="utf-8") if kit_file.exists() else ""
 399:         ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
 400:         files_block = "\n".join(f"  - {Path(fp).name}" for fp in output_paths)
 401:         entry = (
 402:             f"=== [{ts}] Modelo: {model_name or 'N/A'} | Flow: {flow_model} ===\n"
 403:             f"Referência: {Path(ref_image).name if ref_image else 'N/A'}\n"
 404:             f"Arquivos ({len(output_paths)}):\n{files_block}\n"
 405:             f"Prompt:\n{prompt.strip()}\n\n"
 406:         )
 407:         tmp = kit_file.with_suffix(".txt.tmp")
 408:         tmp.write_text(prev + entry, encoding="utf-8")
 409:         os.replace(tmp, kit_file)
 410:     return kit_file
```

### Hotspot: Contrato completo de perfis de modelo (`profiles.py`)
#### `profiles.py` (`L1–L227`)
```python
   1: """Perfis de modelos e configuração de IA por modelo.
   2: 
   3: Cada modelo tem sua pasta em `perfis/<slug>/` com `perfil.json`, fotos anexadas
   4: e áudios favoritos, além do `AIConfig` (opções marcáveis + textos livres + voice).
   5: """
   6: from __future__ import annotations
   7: 
   8: import json
   9: import re
  10: import shutil
  11: from dataclasses import asdict, dataclass, field
  12: from pathlib import Path
  13: 
  14: RAIZ = Path(__file__).resolve().parent
  15: PERFIS_DIR = RAIZ / "perfis"
  16: 
  17: ARCHETYPE_OPTIONS = [
  18:     "Gótica", "Nerd / Gamer", "Fitness", "Patricinha", "Alternativa",
  19:     "Luxo / Sugar", "Caseira / Natural", "Cosplay", "E-girl", "Milf / Madura",
  20: ]
  21: TONE_OPTIONS = [
  22:     "Provocante", "Misterioso", "Fofo / Meigo", "Humor ácido",
  23:     "Direto / Confiante", "Storytelling", "Desabafo / Íntimo", "Curiosidade",
  24: ]
  25: CTA_OPTIONS = [
  26:     "Link na bio", "Comentar palavra-chave", "Chamar na DM",
  27:     "Salvar o vídeo", "Seguir para parte 2", "Sem CTA explícito",
  28: ]
  29: LENGTH_OPTIONS = [
  30:     "Curta (impacto 1 linha)", "Média (2-3 linhas)", "Pergunta aberta",
  31: ]
  32: 
  33: 
  34: def _slugify(name: str) -> str:
  35:     s = re.sub(r"[^a-zA-Z0-9_-]+", "-", name.strip().lower()).strip("-")
  36:     return s or "modelo"
  37: 
  38: 
  39: @dataclass
  40: class AIConfig:
  41:     archetypes: list[str] = field(default_factory=list)
  42:     tones: list[str] = field(default_factory=list)
  43:     cta_styles: list[str] = field(default_factory=list)
  44:     caption_lengths: list[str] = field(default_factory=lambda: ["Curta (impacto 1 linha)"])
  45:     persona_notes: str = ""
  46:     target_audience: str = ""
  47:     must_include: str = ""
  48:     avoid_words: str = ""
  49:     extra_instructions: str = ""
  50: 
  51: 
  52: @dataclass
  53: class ModelProfile:
  54:     id: str
  55:     name: str
  56:     niche_style: str = ""
  57:     notes: str = ""
  58:     photos: list[str] = field(default_factory=list)
  59:     audios: list[str] = field(default_factory=list)
  60:     ai_config: AIConfig = field(default_factory=AIConfig)
  61:     default_text_style: dict = field(default_factory=dict)
  62:     sheet_photo: str = ""
  63:     portrait_3x4: str = ""
  64:     identity_prompt: str = ""
  65: 
  66:     @property
  67:     def folder(self) -> Path:
  68:         return PERFIS_DIR / self.id
  69: 
  70:     def get_ig_accounts_dir(self, base_dir: Path = PERFIS_DIR) -> Path:
  71:         return base_dir / self.id / "ig_accounts"
  72: 
  73:     def get_account_session_dir(self, account_id: str, base_dir: Path = PERFIS_DIR) -> Path:
  74:         safe_id = _slugify(account_id) or "principal"
  75:         return self.get_ig_accounts_dir(base_dir=base_dir) / safe_id
  76: 
  77:     def get_flow_session_dir(self, base_dir: Path = PERFIS_DIR) -> Path:
  78:         return base_dir / self.id / "flow_browser"
  79: 
  80:     def get_flow_failures_path(self, base_dir: Path = PERFIS_DIR) -> Path:
  81:         return base_dir / self.id / "flow_falhas.json"
  82: 
  83: 
  84: def list_profiles(base_dir: Path = PERFIS_DIR) -> list[ModelProfile]:
  85:     if not base_dir.exists():
  86:         return []
  87:     out: list[ModelProfile] = []
  88:     for p in sorted(base_dir.iterdir()):
  89:         cfg = p / "perfil.json"
  90:         if p.is_dir() and cfg.exists():
  91:             try:
  92:                 out.append(load_profile(p.name, base_dir=base_dir))
  93:             except Exception:
  94:                 continue
  95:     return out
  96: 
  97: 
  98: def create_profile(name: str, niche_style: str = "", base_dir: Path = PERFIS_DIR) -> ModelProfile:
  99:     base_dir.mkdir(parents=True, exist_ok=True)
 100:     slug = _slugify(name)
 101:     cand = slug
 102:     i = 2
 103:     while (base_dir / cand).exists():
 104:         cand = f"{slug}-{i}"
 105:         i += 1
 106:     prof = ModelProfile(id=cand, name=name.strip() or cand, niche_style=niche_style.strip())
 107:     (base_dir / cand / "fotos").mkdir(parents=True, exist_ok=True)
 108:     (base_dir / cand / "audios").mkdir(parents=True, exist_ok=True)
 109:     save_profile(prof, base_dir=base_dir)
 110:     return prof
 111: 
 112: 
 113: def load_profile(profile_id: str, base_dir: Path = PERFIS_DIR) -> ModelProfile:
 114:     cfg = base_dir / profile_id / "perfil.json"
 115:     data = json.loads(cfg.read_text(encoding="utf-8"))
 116:     ai_raw = data.get("ai_config") or {}
 117:     ai = AIConfig(**{k: v for k, v in ai_raw.items() if k in AIConfig.__dataclass_fields__})
 118:     return ModelProfile(
 119:         id=data.get("id", profile_id),
 120:         name=data.get("name", profile_id),
 121:         niche_style=data.get("niche_style", ""),
 122:         notes=data.get("notes", ""),
 123:         photos=list(data.get("photos", [])),
 124:         audios=list(data.get("audios", [])),
 125:         ai_config=ai,
 126:         default_text_style=dict(data.get("default_text_style", {})),
 127:         sheet_photo=str(data.get("sheet_photo", "")),
 128:         portrait_3x4=str(data.get("portrait_3x4", "")),
 129:         identity_prompt=str(data.get("identity_prompt", "")),
 130:     )
 131: 
 132: 
 133: def save_profile(profile: ModelProfile, base_dir: Path = PERFIS_DIR) -> None:
 134:     import os
 135: 
 136:     folder = base_dir / profile.id
 137:     folder.mkdir(parents=True, exist_ok=True)
 138:     data = asdict(profile)
 139:     target = folder / "perfil.json"
 140:     tmp = target.with_suffix(".json.tmp")
 141:     tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
 142:     os.replace(tmp, target)
 143: 
 144: 
 145: def set_identity_photo(
 146:     profile: ModelProfile,
 147:     src_path: str | Path,
 148:     kind: str,
 149:     base_dir: Path = PERFIS_DIR,
 150: ) -> str:
 151:     """Copia a imagem folha (`sheet`) ou 3x4 (`3x4`) para `identidade/` do perfil e salva."""
 152:     if kind not in ("sheet", "3x4"):
 153:         raise ValueError(f"Tipo de foto de identidade inválido: {kind}")
 154:     src = Path(src_path)
 155:     if not src.exists():
 156:         raise FileNotFoundError(f"Arquivo não encontrado: {src}")
 157:     dest_dir = base_dir / profile.id / "identidade"
 158:     dest_dir.mkdir(parents=True, exist_ok=True)
 159:     prefix = "folha" if kind == "sheet" else "foto_3x4"
 160:     dst = dest_dir / f"{prefix}{src.suffix.lower() or '.png'}"
 161:     if dst.resolve() != src.resolve():
 162:         shutil.copy2(src, dst)
 163:     dst_s = str(dst)
 164:     if kind == "sheet":
 165:         profile.sheet_photo = dst_s
 166:     else:
 167:         profile.portrait_3x4 = dst_s
 168:     save_profile(profile, base_dir=base_dir)
 169:     return dst_s
 170: 
 171: 
 172: def delete_profile(profile_id: str, base_dir: Path = PERFIS_DIR) -> None:
 173:     folder = base_dir / profile_id
 174:     if folder.exists():
 175:         shutil.rmtree(folder)
 176: 
 177: 
 178: def attach_files(profile: ModelProfile, paths: list[str], kind: str, base_dir: Path = PERFIS_DIR) -> list[str]:
 179:     """Copia fotos ou áudios para a pasta do perfil e atualiza o perfil.json."""
 180:     sub = "fotos" if kind == "photos" else "audios"
 181:     dest_dir = base_dir / profile.id / sub
 182:     dest_dir.mkdir(parents=True, exist_ok=True)
 183:     target_list = profile.photos if kind == "photos" else profile.audios
 184:     added: list[str] = []
 185:     for src_str in paths:
 186:         src = Path(src_str)
 187:         if not src.exists():
 188:             continue
 189:         dst = dest_dir / src.name
 190:         if dst.resolve() != src.resolve():
 191:             shutil.copy2(src, dst)
 192:         dst_s = str(dst)
 193:         if dst_s not in target_list:
 194:             target_list.append(dst_s)
 195:             added.append(dst_s)
 196:     save_profile(profile, base_dir=base_dir)
 197:     return added
 198: 
 199: 
 200: def accounts_file(profile_id: str, base_dir: Path = PERFIS_DIR) -> Path:
 201:     return base_dir / profile_id / "accounts.json"
 202: 
 203: 
 204: def ig_account_session_dir(profile_id: str, account_id: str, base_dir: Path = PERFIS_DIR) -> Path:
 205:     safe_id = _slugify(account_id) or "principal"
 206:     d = base_dir / profile_id / "ig_accounts" / safe_id
 207:     d.mkdir(parents=True, exist_ok=True)
 208:     return d
 209: 
 210: 
 211: def migrate_legacy_ig_browser(
 212:     profile: ModelProfile,
 213:     account_id: str = "principal",
 214:     base_dir: Path = PERFIS_DIR,
 215: ) -> Path:
 216:     """Migra `perfis/<modelo>/ig_browser/` legado para `ig_accounts/<account_id>/` sem perder sessão."""
 217:     prof_dir = base_dir / profile.id
 218:     legacy_dir = prof_dir / "ig_browser"
 219:     target_dir = prof_dir / "ig_accounts" / (_slugify(account_id) or "principal")
 220:     if legacy_dir.exists() and any(legacy_dir.iterdir()):
 221:         if not target_dir.exists() or not any(target_dir.iterdir()):
 222:             target_dir.parent.mkdir(parents=True, exist_ok=True)
 223:             if target_dir.exists():
 224:                 shutil.rmtree(target_dir)
 225:             shutil.move(str(legacy_dir), str(target_dir))
 226:     target_dir.mkdir(parents=True, exist_ok=True)
 227:     return target_dir
```

### Hotspot: UI de Perfil da Modelo (falta campo `identity_prompt`)
#### `profile_dialog.py` (`L1–L313`)
```python
   1: """Tela inicial de seleção/criação de perfil de modelo e aba Perfil da Modelo."""
   2: from __future__ import annotations
   3: 
   4: from pathlib import Path
   5: 
   6: from PySide6.QtCore import Qt, Signal
   7: from PySide6.QtGui import QPixmap
   8: from PySide6.QtWidgets import (
   9:     QDialog,
  10:     QFileDialog,
  11:     QHBoxLayout,
  12:     QLabel,
  13:     QLineEdit,
  14:     QListWidget,
  15:     QListWidgetItem,
  16:     QMessageBox,
  17:     QPushButton,
  18:     QTextEdit,
  19:     QVBoxLayout,
  20:     QWidget,
  21: )
  22: 
  23: import profiles
  24: import ui_common
  25: 
  26: 
  27: class ProfileDialog(QDialog):
  28:     """Diálogo inicial ao abrir o software: entrar em um perfil existente ou criar novo."""
  29: 
  30:     def __init__(self, parent: QWidget | None = None) -> None:
  31:         super().__init__(parent)
  32:         self.setWindowTitle("Editor de Reels — Perfis de Modelos")
  33:         self.resize(520, 420)
  34:         self.selected_profile: profiles.ModelProfile | None = None
  35: 
  36:         lay = QVBoxLayout(self)
  37:         lay.setSpacing(10)
  38: 
  39:         title = QLabel("Escolha o perfil da modelo")
  40:         title.setStyleSheet("font-size: 16px; font-weight: 700;")
  41:         lay.addWidget(title)
  42: 
  43:         self.list_w = QListWidget()
  44:         self.list_w.itemDoubleClicked.connect(self._enter_selected)
  45:         lay.addWidget(self.list_w, 1)
  46: 
  47:         row_btns = QHBoxLayout()
  48:         btn_enter = QPushButton("Entrar no perfil")
  49:         btn_enter.setObjectName("primary")
  50:         btn_enter.clicked.connect(self._enter_selected)
  51:         btn_skip = QPushButton("Continuar sem perfil")
  52:         btn_skip.clicked.connect(self.reject)
  53:         row_btns.addWidget(btn_enter)
  54:         row_btns.addWidget(btn_skip)
  55:         lay.addLayout(row_btns)
  56: 
  57:         box, blay = ui_common.card("Criar novo perfil")
  58:         self.new_name = QLineEdit()
  59:         self.new_name.setPlaceholderText("Nome da modelo (ex.: Bianca)")
  60:         self.new_style = QLineEdit()
  61:         self.new_style.setPlaceholderText("Estilo / nicho (ex.: gótica, nerd, humor ácido)")
  62:         btn_create = QPushButton("+ Criar e entrar")
  63:         btn_create.setObjectName("primary")
  64:         btn_create.clicked.connect(self._create_and_enter)
  65:         blay.addWidget(self.new_name)
  66:         blay.addWidget(self.new_style)
  67:         blay.addWidget(btn_create)
  68:         lay.addWidget(box)
  69: 
  70:         self._reload()
  71: 
  72:     def _reload(self) -> None:
  73:         self.list_w.clear()
  74:         for prof in profiles.list_profiles():
  75:             label = f"{prof.name}  —  {prof.niche_style}" if prof.niche_style else prof.name
  76:             it = QListWidgetItem(label)
  77:             it.setData(Qt.ItemDataRole.UserRole, prof.id)
  78:             self.list_w.addItem(it)
  79:         if self.list_w.count() > 0:
  80:             self.list_w.setCurrentRow(0)
  81: 
  82:     def _enter_selected(self) -> None:
  83:         it = self.list_w.currentItem()
  84:         if not it:
  85:             return
  86:         self.selected_profile = profiles.load_profile(it.data(Qt.ItemDataRole.UserRole))
  87:         self.accept()
  88: 
  89:     def _create_and_enter(self) -> None:
  90:         name = self.new_name.text().strip()
  91:         if not name:
  92:             QMessageBox.warning(self, "Nome obrigatório", "Digite o nome da modelo.")
  93:             return
  94:         self.selected_profile = profiles.create_profile(name, self.new_style.text().strip())
  95:         self.accept()
  96: 
  97: 
  98: class ProfilePage(QWidget):
  99:     """Aba 👤 Perfil da Modelo para gerenciar informações, fotos e áudios anexados."""
 100: 
 101:     profile_updated = Signal(object)
 102: 
 103:     def __init__(self, parent: QWidget | None = None) -> None:
 104:         super().__init__(parent)
 105:         self.profile: profiles.ModelProfile | None = None
 106: 
 107:         lay = QVBoxLayout(self)
 108:         lay.setContentsMargins(14, 14, 14, 14)
 109:         lay.setSpacing(10)
 110: 
 111:         hdr = QHBoxLayout()
 112:         self.lbl_title = QLabel("Perfil da Modelo")
 113:         self.lbl_title.setStyleSheet("font-size: 16px; font-weight: 700;")
 114:         hdr.addWidget(self.lbl_title, 1)
 115:         btn_switch = QPushButton("Trocar / Criar perfil…")
 116:         btn_switch.clicked.connect(self._switch_profile)
 117:         hdr.addWidget(btn_switch)
 118:         lay.addLayout(hdr)
 119: 
 120:         info_card, ic = ui_common.card("Informações da Modelo")
 121:         self.name_edit = QLineEdit()
 122:         self.name_edit.setPlaceholderText("Nome da modelo")
 123:         self.style_edit = QLineEdit()
 124:         self.style_edit.setPlaceholderText("Estilo / nicho (ex.: gótica, nerd, fitness)")
 125:         self.notes_edit = QTextEdit()
 126:         self.notes_edit.setPlaceholderText("Observações gerais da modelo…")
 127:         self.notes_edit.setMaximumHeight(70)
 128:         btn_save = QPushButton("Salvar perfil")
 129:         btn_save.setObjectName("primary")
 130:         btn_save.clicked.connect(self._save)
 131:         ic.addWidget(QLabel("Nome"))
 132:         ic.addWidget(self.name_edit)
 133:         ic.addWidget(QLabel("Estilo / Nicho"))
 134:         ic.addWidget(self.style_edit)
 135:         ic.addWidget(QLabel("Notas"))
 136:         ic.addWidget(self.notes_edit)
 137:         ic.addWidget(btn_save)
 138:         lay.addWidget(info_card)
 139: 
 140:         id_card, idc = ui_common.card("Identidade da Modelo (Google Flow / Face Swap)")
 141:         id_row = QHBoxLayout()
 142: 
 143:         sheet_col = QVBoxLayout()
 144:         self.lbl_sheet_thumb = QLabel("Sem Folha")
 145:         self.lbl_sheet_thumb.setFixedSize(90, 110)
 146:         self.lbl_sheet_thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
 147:         self.lbl_sheet_thumb.setStyleSheet("background: #0B0D12; border: 1px solid #2A2F3D; border-radius: 6px; color: #64748B;")
 148:         self.lbl_sheet_name = QLabel("Folha (Character Sheet): —")
 149:         self.lbl_sheet_name.setStyleSheet("color: #94A3B8; font-size: 8.5pt;")
 150:         btn_sheet = QPushButton("📄 Escolher Folha…")
 151:         btn_sheet.clicked.connect(self._pick_sheet_photo)
 152:         sheet_col.addWidget(self.lbl_sheet_thumb, 0, Qt.AlignmentFlag.AlignHCenter)
 153:         sheet_col.addWidget(self.lbl_sheet_name)
 154:         sheet_col.addWidget(btn_sheet)
 155: 
 156:         p34_col = QVBoxLayout()
 157:         self.lbl_3x4_thumb = QLabel("Sem 3x4")
 158:         self.lbl_3x4_thumb.setFixedSize(90, 110)
 159:         self.lbl_3x4_thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
 160:         self.lbl_3x4_thumb.setStyleSheet("background: #0B0D12; border: 1px solid #2A2F3D; border-radius: 6px; color: #64748B;")
 161:         self.lbl_3x4_name = QLabel("Foto 3x4: —")
 162:         self.lbl_3x4_name.setStyleSheet("color: #94A3B8; font-size: 8.5pt;")
 163:         btn_3x4 = QPushButton("🪪 Escolher Foto 3x4…")
 164:         btn_3x4.clicked.connect(self._pick_3x4_photo)
 165:         p34_col.addWidget(self.lbl_3x4_thumb, 0, Qt.AlignmentFlag.AlignHCenter)
 166:         p34_col.addWidget(self.lbl_3x4_name)
 167:         p34_col.addWidget(btn_3x4)
 168: 
 169:         id_row.addLayout(sheet_col, 1)
 170:         id_row.addLayout(p34_col, 1)
 171:         idc.addLayout(id_row)
 172:         lay.addWidget(id_card)
 173: 
 174:         lists_row = QHBoxLayout()
 175: 
 176:         p_card, pc = ui_common.card("Fotos anexadas da modelo")
 177:         self.photos_list = QListWidget()
 178:         p_btns = QHBoxLayout()
 179:         btn_add_p = QPushButton("+ Anexar fotos")
 180:         btn_add_p.clicked.connect(self._add_photos)
 181:         btn_del_p = QPushButton("Remover")
 182:         btn_del_p.clicked.connect(self._remove_photo)
 183:         p_btns.addWidget(btn_add_p)
 184:         p_btns.addWidget(btn_del_p)
 185:         pc.addWidget(self.photos_list, 1)
 186:         pc.addLayout(p_btns)
 187:         lists_row.addWidget(p_card, 1)
 188: 
 189:         a_card, ac = ui_common.card("Áudios da modelo")
 190:         self.audios_list = QListWidget()
 191:         a_btns = QHBoxLayout()
 192:         btn_add_a = QPushButton("+ Anexar áudios")
 193:         btn_add_a.clicked.connect(self._add_audios)
 194:         btn_del_a = QPushButton("Remover")
 195:         btn_del_a.clicked.connect(self._remove_audio)
 196:         a_btns.addWidget(btn_add_a)
 197:         a_btns.addWidget(btn_del_a)
 198:         ac.addWidget(self.audios_list, 1)
 199:         ac.addLayout(a_btns)
 200:         lists_row.addWidget(a_card, 1)
 201: 
 202:         lay.addLayout(lists_row, 1)
 203: 
 204:     @staticmethod
 205:     def _set_thumb(lbl: QLabel, path: str, empty_txt: str) -> None:
 206:         if path and Path(path).is_file():
 207:             pix = QPixmap(path)
 208:             if not pix.isNull():
 209:                 lbl.setPixmap(pix.scaled(86, 106, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
 210:                 return
 211:         lbl.setPixmap(QPixmap())
 212:         lbl.setText(empty_txt)
 213: 
 214:     def set_profile(self, prof: profiles.ModelProfile | None) -> None:
 215:         self.profile = prof
 216:         if prof is None:
 217:             self.lbl_title.setText("Nenhum perfil selecionado")
 218:             self.name_edit.clear()
 219:             self.style_edit.clear()
 220:             self.notes_edit.clear()
 221:             self.photos_list.clear()
 222:             self.audios_list.clear()
 223:             self._set_thumb(self.lbl_sheet_thumb, "", "Sem Folha")
 224:             self._set_thumb(self.lbl_3x4_thumb, "", "Sem 3x4")
 225:             self.lbl_sheet_name.setText("Folha (Character Sheet): —")
 226:             self.lbl_3x4_name.setText("Foto 3x4: —")
 227:             return
 228:         self.lbl_title.setText(f"Perfil: {prof.name}")
 229:         self.name_edit.setText(prof.name)
 230:         self.style_edit.setText(prof.niche_style)
 231:         self.notes_edit.setPlainText(prof.notes)
 232:         self._set_thumb(self.lbl_sheet_thumb, prof.sheet_photo, "Sem Folha")
 233:         self._set_thumb(self.lbl_3x4_thumb, prof.portrait_3x4, "Sem 3x4")
 234:         self.lbl_sheet_name.setText(f"Folha: {Path(prof.sheet_photo).name}" if prof.sheet_photo else "Folha (Character Sheet): —")
 235:         self.lbl_3x4_name.setText(f"Foto 3x4: {Path(prof.portrait_3x4).name}" if prof.portrait_3x4 else "Foto 3x4: —")
 236:         self.photos_list.clear()
 237:         for p in prof.photos:
 238:             self.photos_list.addItem(Path(p).name)
 239:         self.audios_list.clear()
 240:         for a in prof.audios:
 241:             self.audios_list.addItem(Path(a).name)
 242: 
 243:     def _pick_sheet_photo(self) -> None:
 244:         if not self.profile:
 245:             return
 246:         f, _ = QFileDialog.getOpenFileName(self, "Selecionar Folha da Modelo", "", "Imagens (*.jpg *.jpeg *.png *.webp)")
 247:         if f:
 248:             profiles.set_identity_photo(self.profile, f, "sheet")
 249:             self.set_profile(self.profile)
 250:             self.profile_updated.emit(self.profile)
 251: 
 252:     def _pick_3x4_photo(self) -> None:
 253:         if not self.profile:
 254:             return
 255:         f, _ = QFileDialog.getOpenFileName(self, "Selecionar Foto 3x4 da Modelo", "", "Imagens (*.jpg *.jpeg *.png *.webp)")
 256:         if f:
 257:             profiles.set_identity_photo(self.profile, f, "3x4")
 258:             self.set_profile(self.profile)
 259:             self.profile_updated.emit(self.profile)
 260: 
 261:     def _switch_profile(self) -> None:
 262:         dlg = ProfileDialog(self)
 263:         if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_profile:
 264:             self.set_profile(dlg.selected_profile)
 265:             self.profile_updated.emit(dlg.selected_profile)
 266: 
 267:     def _save(self) -> None:
 268:         if not self.profile:
 269:             return
 270:         self.profile.name = self.name_edit.text().strip() or self.profile.name
 271:         self.profile.niche_style = self.style_edit.text().strip()
 272:         self.profile.notes = self.notes_edit.toPlainText().strip()
 273:         profiles.save_profile(self.profile)
 274:         self.set_profile(self.profile)
 275:         self.profile_updated.emit(self.profile)
 276: 
 277:     def _add_photos(self) -> None:
 278:         if not self.profile:
 279:             return
 280:         files, _ = QFileDialog.getOpenFileNames(self, "Anexar fotos", "", "Imagens (*.jpg *.jpeg *.png *.webp *.bmp)")
 281:         if files:
 282:             profiles.attach_files(self.profile, files, "photos")
 283:             self.set_profile(self.profile)
 284:             self.profile_updated.emit(self.profile)
 285: 
 286:     def _remove_photo(self) -> None:
 287:         if not self.profile:
 288:             return
 289:         row = self.photos_list.currentRow()
 290:         if 0 <= row < len(self.profile.photos):
 291:             self.profile.photos.pop(row)
 292:             profiles.save_profile(self.profile)
 293:             self.set_profile(self.profile)
 294:             self.profile_updated.emit(self.profile)
 295: 
 296:     def _add_audios(self) -> None:
 297:         if not self.profile:
 298:             return
 299:         files, _ = QFileDialog.getOpenFileNames(self, "Anexar áudios", "", "Áudios (*.mp3 *.wav *.m4a *.aac *.ogg *.flac)")
 300:         if files:
 301:             profiles.attach_files(self.profile, files, "audios")
 302:             self.set_profile(self.profile)
 303:             self.profile_updated.emit(self.profile)
 304: 
 305:     def _remove_audio(self) -> None:
 306:         if not self.profile:
 307:             return
 308:         row = self.audios_list.currentRow()
 309:         if 0 <= row < len(self.profile.audios):
 310:             self.profile.audios.pop(row)
 311:             profiles.save_profile(self.profile)
 312:             self.set_profile(self.profile)
 313:             self.profile_updated.emit(self.profile)
```

### Hotspot: Reconhecimento e renderização de emojis (`emojis.py`)
#### `emojis.py` (`L1–L310`)
```python
   1: """Emojis do menu e reconhecimento automático dos emojis da frase original.
   2: 
   3: O reconhecimento desenha cada emoji da lista com a fonte de emoji do sistema
   4: (Segoe UI Emoji no Windows) e compara forma + cores com o emoji recortado do Reels.
   5: Os desenhos do Instagram/iPhone são diferentes dos do Windows, então a comparação é
   6: por "parecido": cores e silhueta. Se nenhum for parecido o bastante, nada é inserido.
   7: """
   8: from __future__ import annotations
   9: 
  10: import re
  11: import unicodedata
  12: from typing import TYPE_CHECKING
  13: 
  14: if TYPE_CHECKING:
  15:     import numpy as np
  16: 
  17: CATEGORIES: list[tuple[str, str]] = [
  18:     ("Carinhas", "😀 😃 😄 😁 😆 😅 🤣 😂 🙂 🙃 😉 😊 😇 🥰 😍 🤩 😘 😗 😚 😙 😋 😛 😜 🤪 😝 🤑 🤗 🤭 🤫 🤔 🤐 🤨 😐 😑 😶 😏 😒 🙄 😬 😮‍💨 🤥 😌 😔 😪 🤤 😴 😷 🤒 🥵 🥶 🥴 😵 🤯 🤠 🥳 😎 🤓 🧐 😕 😟 🙁 😮 😯 😲 😳 🥺 🥹 😦 😧 😨 😰 😥 😢 😭 😱 😖 😣 😞 😓 😩 😫 🥱 😤 😡 😠 🤬 😈 👿 💀 ☠️ 💩 🤡 👻 👽 🙈 🙉 🙊"),
  19:     ("Corações", "❤️ 🧡 💛 💚 💙 💜 🖤 🤍 🤎 💔 ❤️‍🔥 💕 💞 💓 💗 💖 💘 💝 💟 ❣️ 💋 💌"),
  20:     ("Mãos", "👍 👎 👌 🤌 🤏 ✌️ 🤞 🤟 🤘 🤙 👈 👉 👆 👇 ☝️ ✋ 🤚 🖐️ 🖖 👋 👏 🙌 👐 🤲 🤝 🙏 ✍️ 💅 💪 🫶 🫦 👀 👅 👄"),
  21:     ("Pessoas", "👶 👧 🧒 👦 👩 🧑 👨 👱‍♀️ 👸 🤴 💃 🕺 🙋‍♀️ 🙅‍♀️ 🙆‍♀️ 🤷‍♀️ 🤦‍♀️ 💁‍♀️ 🙇‍♀️ 🧚‍♀️ 👯‍♀️ 💏 💑"),
  22:     ("Coisas", "🔥 ✨ 💫 ⭐ 🌟 ⚡ 💥 💯 💢 💦 💧 💨 🎉 🎊 🎁 🎈 🍑 🍆 🍒 🍓 🍌 🌶️ 🍷 🍾 🥂 🍺 🍫 🍭 🍬 🧁 🎂 💎 💍 👑 💄 👙 👠 👗 🩲 🩱 📸 📱 💻 🎥 🎬 🎧 🎤 💰 💸 💵 🔒 🔞 🚫 ⛔ ❌ ✅ ❗ ❓ ‼️ ⁉️ ⚠️ 🆘 🔴 🟢 🔵 ⬆️ ⬇️ ➡️ ⬅️ 👉🏻"),
  23:     ("Natureza", "🌹 🌷 🌸 🌺 🌻 🌼 💐 🍀 🌈 ☀️ 🌙 ⭐ ☁️ 🌊 🐍 🐱 🐶 🐰 🦋 🐝 🐒 🦄 🐷 🐻 🐼 🦊"),
  24: ]
  25: 
  26: _SKIN_TONE_RANGE = (0x1F3FB, 0x1F3FF)
  27: _REGIONAL_RANGE = (0x1F1E6, 0x1F1FF)
  28: _ZWJ = 0x200D
  29: _VS15 = 0xFE0E
  30: _VS16 = 0xFE0F
  31: _KEYCAP = 0x20E3
  32: 
  33: RESTRICTED_EMOJI_MEANINGS: dict[str, str] = {
  34:     "🐍": "cobra / duplo sentido sexual (emoji restrito: substituir por expressão limpa de tensão/curiosidade)",
  35:     "🐸": "sapo / duplo sentido anatômico (emoji restrito: substituir por texto sugestivo limpo sem emoji explícito)",
  36:     "👌": "gesto de mão / duplo sentido (emoji restrito: substituir por tensão/sugestão limpa)",
  37:     "🐣": "pintinho / duplo sentido anatômico (emoji restrito: substituir por curiosidade/provocação limpa)",
  38: }
  39: 
  40: COMMON_EMOJI_MEANINGS: dict[str, str] = {
  41:     "🔗": "link na bio",
  42:     "👀": "olhar curioso / segredo / espiar no privado",
  43:     "😈": "provocação / malícia",
  44:     "🤭": "risadinha / confissão tímida",
  45:     "🙈": "vergonha / segredo íntimo",
  46:     "🔥": "intensidade / clima quente",
  47:     "❤️‍🔥": "desejo / paixão intensa",
  48:     "😮‍💨": "suspiro / tensão",
  49:     "🗣️": "fala / comentário direto",
  50:     "👇": "apontando para link/bio",
  51:     "👄": "provocação / beijo",
  52:     "🥺": "carência / pedido manhoso",
  53:     "😭": "drama / exagero cômico",
  54:     "🤣": "riso / humor",
  55: }
  56: 
  57: 
  58: def is_emoji_codepoint(ch: str) -> bool:
  59:     if not ch:
  60:         return False
  61:     o = ord(ch[0])
  62:     return (
  63:         o >= 0x1F000
  64:         or 0x2600 <= o <= 0x27BF
  65:         or 0x2B00 <= o <= 0x2BFF
  66:         or 0x2300 <= o <= 0x23FF
  67:         or 0x2194 <= o <= 0x21AA
  68:         or 0x25AA <= o <= 0x25FE
  69:         or o in (0x200D, 0x203C, 0x2049, 0x20E3, 0x2122, 0x2139, 0x24C2, 0x2934, 0x2935, 0x3030, 0x303D, 0x3297, 0x3299, 0xFE0E, 0xFE0F)
  70:     )
  71: 
  72: 
  73: def _is_modifier(o: int) -> bool:
  74:     return o in (_VS15, _VS16, _KEYCAP) or (_SKIN_TONE_RANGE[0] <= o <= _SKIN_TONE_RANGE[1])
  75: 
  76: 
  77: def _consume_cluster(text: str, start: int) -> tuple[str, int, bool]:
  78:     """Consome um cluster a partir de `start`. Retorna (token, next_idx, is_emoji)."""
  79:     n = len(text)
  80:     ch = text[start]
  81:     o = ord(ch)
  82: 
  83:     # Sequência Keycap: [0-9#*] + optional VS16 + U+20E3
  84:     if ch in "0123456789#*":
  85:         j = start + 1
  86:         if j < n and ord(text[j]) in (_VS15, _VS16):
  87:             j += 1
  88:         if j < n and ord(text[j]) == _KEYCAP:
  89:             return text[start : j + 1], j + 1, True
  90: 
  91:     # Par de indicadores regionais (bandeiras, ex.: 🇧🇷)
  92:     if _REGIONAL_RANGE[0] <= o <= _REGIONAL_RANGE[1]:
  93:         if start + 1 < n and _REGIONAL_RANGE[0] <= ord(text[start + 1]) <= _REGIONAL_RANGE[1]:
  94:             return text[start : start + 2], start + 2, True
  95:         return ch, start + 1, True
  96: 
  97:     if not is_emoji_codepoint(ch) or o in (_ZWJ, _VS15, _VS16, _KEYCAP):
  98:         return ch, start + 1, False
  99: 
 100:     i = start + 1
 101:     while i < n:
 102:         no = ord(text[i])
 103:         if _is_modifier(no):
 104:             i += 1
 105:             continue
 106:         if no == _ZWJ and i + 1 < n:
 107:             i += 1  # consome ZWJ
 108:             i += 1  # consome próximo codepoint ligado ao ZWJ
 109:             while i < n and _is_modifier(ord(text[i])):
 110:                 i += 1
 111:             continue
 112:         break
 113:     return text[start:i], i, True
 114: 
 115: 
 116: def split_text_and_emojis(text: str) -> list[tuple[str, bool]]:
 117:     """Separa texto comum de sequências de emojis (incluindo compostos, tons de pele, ZWJ, keycaps e bandeiras)."""
 118:     if not text:
 119:         return []
 120:     segs: list[tuple[str, bool]] = []
 121:     i = 0
 122:     n = len(text)
 123:     while i < n:
 124:         tok, nxt, is_em = _consume_cluster(text, i)
 125:         if segs and segs[-1][1] == is_em:
 126:             segs[-1] = (segs[-1][0] + tok, is_em)
 127:         else:
 128:             segs.append((tok, is_em))
 129:         i = nxt
 130:     return segs
 131: 
 132: 
 133: def extract_emoji_clusters(text: str) -> list[str]:
 134:     """Extrai cada cluster de emoji completo (ZWJ, tom de pele, VS16, keycap, bandeira) na ordem em que aparece."""
 135:     if not text:
 136:         return []
 137:     clusters: list[str] = []
 138:     i = 0
 139:     n = len(text)
 140:     while i < n:
 141:         tok, nxt, is_em = _consume_cluster(text, i)
 142:         if is_em:
 143:             clusters.append(tok)
 144:         i = nxt
 145:     return clusters
 146: 
 147: 
 148: def strip_emoji_modifiers(cluster: str) -> str:
 149:     """Remove seletores de variação e modificadores de tom de pele para comparação de emoji base."""
 150:     return "".join(
 151:         ch for ch in cluster
 152:         if ord(ch) not in (_VS15, _VS16) and not (_SKIN_TONE_RANGE[0] <= ord(ch) <= _SKIN_TONE_RANGE[1])
 153:     )
 154: 
 155: 
 156: def describe_emojis_for_ai(text: str) -> list[dict]:
 157:     """Descreve os emojis encontrados no texto para orientar reescrita limpa pela IA."""
 158:     out: list[dict] = []
 159:     seen: set[str] = set()
 160:     for cl in extract_emoji_clusters(text):
 161:         if cl in seen:
 162:             continue
 163:         seen.add(cl)
 164:         base = strip_emoji_modifiers(cl)
 165:         restricted = cl in RESTRICTED_EMOJI_MEANINGS or base in RESTRICTED_EMOJI_MEANINGS
 166:         meaning = (
 167:             RESTRICTED_EMOJI_MEANINGS.get(cl)
 168:             or RESTRICTED_EMOJI_MEANINGS.get(base)
 169:             or COMMON_EMOJI_MEANINGS.get(cl)
 170:             or COMMON_EMOJI_MEANINGS.get(base)
 171:             or " / ".join(unicodedata.name(ch, "").lower() for ch in base if ord(ch) != _ZWJ)
 172:         )
 173:         out.append({
 174:             "emoji": cl,
 175:             "base": base,
 176:             "restricted": restricted,
 177:             "meaning": meaning,
 178:         })
 179:     return out
 180: 
 181: 
 182: def all_emojis() -> list[str]:
 183:     seen: list[str] = []
 184:     for _, txt in CATEGORIES:
 185:         for e in txt.split():
 186:             if e not in seen:
 187:                 seen.append(e)
 188:     return seen
 189: 
 190: 
 191: # ---------- reconhecimento ----------
 192: 
 193: _BANK: dict | None = None
 194: _BANK_FONT_KEY = None
 195: _SIZE = 32
 196: 
 197: 
 198: def _grad_hist(g: np.ndarray, cells: int = 4, bins: int = 8) -> np.ndarray:
 199:     """Histograma de direções das bordas por região (forma de olhos, boca, contorno)."""
 200:     import cv2
 201:     import numpy as np
 202: 
 203:     gx = cv2.Sobel(g, cv2.CV_32F, 1, 0)
 204:     gy = cv2.Sobel(g, cv2.CV_32F, 0, 1)
 205:     mag = np.hypot(gx, gy)
 206:     ang = ((np.arctan2(gy, gx) % np.pi) / np.pi * bins).astype(int) % bins
 207:     n = g.shape[0] // cells
 208:     out = []
 209:     for i in range(cells):
 210:         for j in range(cells):
 211:             m = mag[i * n : (i + 1) * n, j * n : (j + 1) * n].ravel()
 212:             a = ang[i * n : (i + 1) * n, j * n : (j + 1) * n].ravel()
 213:             out.append(np.bincount(a, weights=m, minlength=bins))
 214:     h = np.concatenate(out)
 215:     return h / (np.linalg.norm(h) + 1e-6)
 216: 
 217: 
 218: def _features(rgba: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
 219:     """Imagem RGBA quadrada -> (forma: bordas por região, cores 8x8)."""
 220:     import cv2
 221:     import numpy as np
 222: 
 223:     img = cv2.resize(rgba, (_SIZE, _SIZE), interpolation=cv2.INTER_AREA).astype(np.float32)
 224:     a = img[:, :, 3:4] / 255.0
 225:     rgb = np.clip(img[:, :, :3] * a + 128.0 * (1 - a), 0, 255).astype(np.uint8)
 226:     g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
 227:     colors = cv2.resize(rgb.astype(np.float32), (8, 8), interpolation=cv2.INTER_AREA).reshape(-1) / 255.0
 228:     return _grad_hist(g), colors, _hue_hist(rgb, a[:, :, 0])
 229: 
 230: 
 231: def _hue_hist(rgb: np.ndarray, alpha: np.ndarray) -> np.ndarray:
 232:     """Quanto de cada cor o emoji tem, sem importar onde (o desenho do iPhone e o do
 233:     Windows mudam, mas a cobra continua verde e o rosto continua amarelo)."""
 234:     import cv2
 235:     import numpy as np
 236: 
 237:     hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
 238:     m = alpha > 0.5
 239:     if not m.any():
 240:         return np.zeros(14, np.float32)
 241:     h = hsv[:, :, 0][m].astype(int)
 242:     sat = hsv[:, :, 1][m].astype(np.float32) / 255.0
 243:     val = hsv[:, :, 2][m].astype(np.float32) / 255.0
 244:     colored = (sat > 0.25) & (val > 0.2)
 245:     hist = np.bincount((h[colored] * 12) // 180, minlength=12).astype(np.float32)
 246:     dark = float(((~colored) & (val <= 0.35)).sum())
 247:     light = float(((~colored) & (val > 0.35)).sum())
 248:     out = np.concatenate([hist, [dark, light]]).astype(np.float32)
 249:     return out / (out.sum() + 1e-6)
 250: 
 251: 
 252: def _render(e: str, font) -> np.ndarray | None:
 253:     import numpy as np
 254:     from PIL import Image, ImageDraw
 255: 
 256:     size = getattr(font, "size", 64)
 257:     canvas = Image.new("RGBA", (int(size * 1.6), int(size * 1.6)), (0, 0, 0, 0))
 258:     try:
 259:         ImageDraw.Draw(canvas).text((4, 4), e, font=font, embedded_color=True)
 260:     except Exception:
 261:         return None
 262:     bb = canvas.getbbox()
 263:     if not bb:
 264:         return None
 265:     im = canvas.crop(bb)
 266:     side = max(im.width, im.height)
 267:     sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
 268:     sq.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
 269:     arr = np.asarray(sq)
 270:     if arr[:, :, :3].max() == 0 and arr[:, :, 3].max() > 0:
 271:         return None  # fonte sem cor (desenhou só contorno preto)
 272:     return arr
 273: 
 274: 
 275: def _bank(emoji_font) -> dict:
 276:     global _BANK, _BANK_FONT_KEY
 277:     key = (getattr(emoji_font, "path", None), getattr(emoji_font, "size", None))
 278:     if _BANK is None or _BANK_FONT_KEY != key:
 279:         bank = {}
 280:         for e in all_emojis():
 281:             arr = _render(e, emoji_font)
 282:             if arr is not None:
 283:                 bank[e] = _features(arr)
 284:         _BANK = bank
 285:         _BANK_FONT_KEY = key
 286:     return _BANK
 287: 
 288: 
 289: def match(crop_rgba: np.ndarray, emoji_font) -> tuple[str, float] | None:
 290:     """Emoji da lista mais parecido com o recorte (RGBA). Devolve (emoji, distância)."""
 291:     if emoji_font is None or crop_rgba.size == 0:
 292:         return None
 293:     bank = _bank(emoji_font)
 294:     if not bank:
 295:         return None
 296:     shape, colors, hues = _features(crop_rgba)
 297:     best, best_d = None, 1e9
 298:     for e, (sh2, c2, hu2) in bank.items():
 299:         d = (
 300:             (1.0 - float(shape @ sh2))
 301:             + 3.0 * float(np.mean(np.abs(colors - c2)))
 302:             + 0.6 * float(np.abs(hues - hu2).sum())
 303:         )
 304:         if d < best_d:
 305:             best, best_d = e, d
 306:     return (best, best_d) if best is not None else None
 307: 
 308: 
 309: # distância abaixo da qual o emoji é considerado "parecido o bastante" para inserir
 310: MATCH_MAX = 1.0
```

### Hotspot: Transformação livre e HSL (`photo_editor.py`)
#### `photo_editor.py` (`L1–L80`)
```python
   1: """Editor de foto: Transformação Livre (escala, rotação, posição, espelhar) + Coloração (HSL, brilho, contraste)."""
   2: from __future__ import annotations
   3: 
   4: from dataclasses import dataclass
   5: 
   6: import cv2
   7: import numpy as np
   8: 
   9: import core
  10: 
  11: 
  12: @dataclass
  13: class PhotoAdjustments:
  14:     scale: float = 1.0          # 0.2 a 3.0
  15:     rotation: float = 0.0       # -180.0 a 180.0 graus
  16:     offset_x: float = 0.0       # -1.0 a 1.0 (fração da largura)
  17:     offset_y: float = 0.0       # -1.0 a 1.0 (fração da altura)
  18:     flip_h: bool = False
  19:     flip_v: bool = False
  20:     hue: float = 0.0            # -180 a +180 graus
  21:     saturation: float = 1.0     # 0.0 a 2.0
  22:     lightness: float = 0.0      # -100 a +100
  23:     contrast: float = 1.0       # 0.5 a 2.0
  24:     brightness: float = 0.0     # -100 a +100
  25: 
  26: 
  27: def apply_photo_adjustments(
  28:     bgr: np.ndarray,
  29:     adj: PhotoAdjustments,
  30:     out_w: int = 1080,
  31:     out_h: int = 1920,
  32:     fit_mode: str = "cover",
  33: ) -> np.ndarray:
  34:     """Aplica enquadramento base + transformação livre + ajustes de cor HSL/brilho/contraste."""
  35:     if bgr is None or bgr.size == 0:
  36:         return np.zeros((out_h, out_w, 3), dtype=np.uint8)
  37: 
  38:     base = core.fit_photo(bgr, out_w, out_h, mode=fit_mode, pos_y=0.5, zoom=1.0)
  39: 
  40:     if adj.flip_h:
  41:         base = cv2.flip(base, 1)
  42:     if adj.flip_v:
  43:         base = cv2.flip(base, 0)
  44: 
  45:     # Transformação livre (escala, rotação e translação em torno do centro)
  46:     if (
  47:         abs(adj.scale - 1.0) > 1e-3
  48:         or abs(adj.rotation) > 1e-3
  49:         or abs(adj.offset_x) > 1e-3
  50:         or abs(adj.offset_y) > 1e-3
  51:     ):
  52:         cx, cy = out_w / 2.0, out_h / 2.0
  53:         m = cv2.getRotationMatrix2D((cx, cy), -adj.rotation, max(0.05, adj.scale))
  54:         m[0, 2] += adj.offset_x * out_w
  55:         m[1, 2] += adj.offset_y * out_h
  56:         base = cv2.warpAffine(
  57:             base, m, (out_w, out_h),
  58:             flags=cv2.INTER_LINEAR,
  59:             borderMode=cv2.BORDER_CONSTANT,
  60:             borderValue=(0, 0, 0),
  61:         )
  62: 
  63:     # Coloração HSL (BGR -> HLS no OpenCV: H in [0..179], L in [0..255], S in [0..255])
  64:     if abs(adj.hue) > 0.5 or abs(adj.saturation - 1.0) > 1e-3 or abs(adj.lightness) > 0.5:
  65:         hls = cv2.cvtColor(base, cv2.COLOR_BGR2HLS).astype(np.float32)
  66:         if abs(adj.hue) > 0.5:
  67:             hls[:, :, 0] = (hls[:, :, 0] + (adj.hue / 2.0)) % 180.0
  68:         if abs(adj.lightness) > 0.5:
  69:             hls[:, :, 1] = np.clip(hls[:, :, 1] + (adj.lightness * 2.55), 0, 255)
  70:         if abs(adj.saturation - 1.0) > 1e-3:
  71:             hls[:, :, 2] = np.clip(hls[:, :, 2] * adj.saturation, 0, 255)
  72:         base = cv2.cvtColor(hls.astype(np.uint8), cv2.COLOR_HLS2BGR)
  73: 
  74:     # Brilho e Contraste
  75:     if abs(adj.contrast - 1.0) > 1e-3 or abs(adj.brightness) > 0.5:
  76:         f = base.astype(np.float32)
  77:         f = (f - 127.5) * adj.contrast + 127.5 + (adj.brightness * 2.55)
  78:         base = np.clip(f, 0, 255).astype(np.uint8)
  79: 
  80:     return base
```

### Hotspot: Motor de criação em lote (`batch_create.py`)
#### `batch_create.py` (`L1–L561`)
```python
   1: """Motor de criação de Reels em lote a partir de áudios, imagens e legendas."""
   2: from __future__ import annotations
   3: 
   4: import csv
   5: import io
   6: import itertools
   7: import json
   8: import os
   9: import random
  10: import shutil
  11: import subprocess
  12: import tempfile
  13: from dataclasses import dataclass, field
  14: from pathlib import Path
  15: from typing import Callable
  16: 
  17: import cv2
  18: import numpy as np
  19: 
  20: import core
  21: import photo_editor
  22: import projeto
  23: 
  24: RAIZ = Path(__file__).resolve().parent
  25: BUILTIN_AUDIOS_DIR = RAIZ / "assets" / "audios"
  26: REELS_SOURCE_DIRS = (RAIZ / "reels-a-serem-utilizados", RAIZ / "reels-a-serem-usados")
  27: AUDIO_EXTS = (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac")
  28: VIDEO_EXTS = (".mp4", ".mov", ".m4v", ".webm", ".mkv")
  29: MEDIA_AUDIO_EXTS = AUDIO_EXTS + VIDEO_EXTS
  30: IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
  31: NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
  32: 
  33: 
  34: @dataclass
  35: class TextBlock:
  36:     text: str = ""
  37:     offset_x: float = 0.0
  38:     offset_y: float = -0.08
  39:     font_scale: float = 1.0
  40:     color: tuple[int, int, int] = (255, 255, 255)
  41:     rect: tuple[float, float, float, float] = (0.15, 0.35, 0.85, 0.49)
  42: 
  43: 
  44: @dataclass
  45: class BatchItem:
  46:     audio: str = ""
  47:     image: str = ""
  48:     caption: str = ""
  49:     duration_mode: str = "audio"  # "audio" | "fixed"
  50:     fixed_duration: float = 5.0
  51:     fit: str = "cover"
  52:     kenburns: bool = False
  53:     status: str = "Pronto"
  54:     text_offset_x: float = 0.0  # legado / compatibilidade
  55:     text_offset_y: float = 0.0
  56:     text_blocks: list[TextBlock] = field(default_factory=list)
  57:     photo_adj: photo_editor.PhotoAdjustments = field(default_factory=photo_editor.PhotoAdjustments)
  58:     text: core.TextSettings = field(default_factory=lambda: core.TextSettings(mode="write"))
  59: 
  60:     def ensure_blocks(self) -> list[TextBlock]:
  61:         if not self.text_blocks and self.caption.strip():
  62:             self.text_blocks = [TextBlock(text=self.caption, offset_x=self.text_offset_x, offset_y=-0.08 + self.text_offset_y, font_scale=self.text.font_scale)]
  63:         return self.text_blocks
  64: 
  65: 
  66: def list_builtin_audios() -> list[str]:
  67:     if not BUILTIN_AUDIOS_DIR.exists():
  68:         return []
  69:     return sorted(str(p) for p in BUILTIN_AUDIOS_DIR.iterdir() if p.suffix.lower() in AUDIO_EXTS)
  70: 
  71: 
  72: def list_reels_audio_sources(base_dir: str | Path | None = None) -> list[str]:
  73:     """Lista áudios e vídeos com faixa de áudio em `reels-a-serem-utilizados` / `reels-a-serem-usados`."""
  74:     dirs = (Path(base_dir),) if base_dir else REELS_SOURCE_DIRS
  75:     found: list[str] = []
  76:     seen: set[str] = set()
  77:     for d in dirs:
  78:         if not d.exists() or not d.is_dir():
  79:             continue
  80:         for p in sorted(d.rglob("*")):
  81:             if p.is_file() and p.suffix.lower() in MEDIA_AUDIO_EXTS:
  82:                 rp = str(p)
  83:                 if rp not in seen:
  84:                     seen.add(rp)
  85:                     found.append(rp)
  86:     return found
  87: 
  88: 
  89: def resolve_audio_source(path_str: str, base_dir: str | Path | None = None) -> str:
  90:     """Resolve caminho de áudio de forma retrocompatível entre pastas legadas e `reels-a-serem-utilizados`."""
  91:     if not path_str:
  92:         return ""
  93:     p = Path(path_str)
  94:     if p.exists():
  95:         return str(p)
  96:     name = p.name
  97:     if not name:
  98:         return path_str
  99:     search_dirs = list((Path(base_dir),) if base_dir else REELS_SOURCE_DIRS) + [BUILTIN_AUDIOS_DIR]
 100:     for d in search_dirs:
 101:         if not d.exists():
 102:             continue
 103:         direct = d / name
 104:         if direct.is_file():
 105:             return str(direct)
 106:         for cand in d.rglob(name):
 107:             if cand.is_file():
 108:                 return str(cand)
 109:     return path_str
 110: 
 111: 
 112: def link_reels_audios(
 113:     items: list[BatchItem],
 114:     audios: list[str] | None = None,
 115:     only_missing: bool = True,
 116: ) -> int:
 117:     """Vincula áudios de `reels-a-serem-utilizados` / `reels-a-serem-usados` aos itens do lote."""
 118:     pool = list(audios) if audios else list_reels_audio_sources()
 119:     if not pool:
 120:         return 0
 121:     linked = 0
 122:     for idx, it in enumerate(items):
 123:         cur = resolve_audio_source(it.audio) if it.audio else ""
 124:         if cur and Path(cur).exists():
 125:             it.audio = cur
 126:             if only_missing:
 127:                 continue
 128:         it.audio = pool[idx % len(pool)]
 129:         linked += 1
 130:     return linked
 131: 
 132: 
 133: def probe_audio_duration(path: str | Path) -> float:
 134:     resolved = resolve_audio_source(str(path)) if path else ""
 135:     if not resolved or not Path(resolved).exists():
 136:         return 5.0
 137:     try:
 138:         res = subprocess.run(
 139:             [
 140:                 core.FFPROBE, "-v", "error",
 141:                 "-show_entries", "format=duration",
 142:                 "-of", "default=noprint_wrappers=1:nokey=1",
 143:                 resolved,
 144:             ],
 145:             capture_output=True, text=True, creationflags=NO_WINDOW,
 146:         )
 147:         val = float((res.stdout or "").strip() or 5.0)
 148:         return max(0.5, val)
 149:     except Exception:
 150:         return 5.0
 151: 
 152: 
 153: def _clean_caption(text: str, sanitize: bool = True) -> str:
 154:     txt = str(text or "").strip()
 155:     if not txt:
 156:         return ""
 157:     if sanitize and projeto.has_leetspeak_or_spam(txt):
 158:         txt = projeto.sanitize_hook_phrase(txt)
 159:     return txt.strip()
 160: 
 161: 
 162: def load_captions_file(path: str | Path, sanitize: bool = True) -> list[str]:
 163:     """Importa legendas de TXT, CSV, JSON ou .reelsproj com sanitização anti-leetspeak."""
 164:     p = Path(path)
 165:     if not p.exists():
 166:         return []
 167:     raw = p.read_text(encoding="utf-8", errors="ignore")
 168:     suf = p.suffix.lower()
 169:     out: list[str] = []
 170: 
 171:     if suf in (".json", ".reelsproj"):
 172:         data = json.loads(raw)
 173:         if isinstance(data, list):
 174:             for entry in data:
 175:                 if isinstance(entry, dict):
 176:                     val = entry.get("phrase") or entry.get("caption") or entry.get("legenda") or ""
 177:                 else:
 178:                     val = str(entry)
 179:                 c = _clean_caption(val, sanitize=sanitize)
 180:                 if c:
 181:                     out.append(c)
 182:         elif isinstance(data, dict):
 183:             if "reels" in data and isinstance(data.get("reels"), list):
 184:                 for item in data.get("reels", []):
 185:                     if not isinstance(item, dict):
 186:                         continue
 187:                     t = item.get("text") or {}
 188:                     c = _clean_caption(str(t.get("phrase", "") or item.get("caption", "")), sanitize=sanitize)
 189:                     if c:
 190:                         out.append(c)
 191:             elif "captions" in data and isinstance(data.get("captions"), list):
 192:                 for entry in data.get("captions", []):
 193:                     val = entry.get("phrase", "") if isinstance(entry, dict) else str(entry)
 194:                     c = _clean_caption(val, sanitize=sanitize)
 195:                     if c:
 196:                         out.append(c)
 197:             else:
 198:                 batch_items = ((data.get("info") or {}).get("batch") or {}).get("items") or []
 199:                 for b_item in batch_items:
 200:                     if not isinstance(b_item, dict):
 201:                         continue
 202:                     blocks = b_item.get("text_blocks") or []
 203:                     txt = "\n".join(str(b.get("text", "")).strip() for b in blocks if str(b.get("text", "")).strip())
 204:                     if not txt:
 205:                         txt = str(b_item.get("caption", ""))
 206:                     c = _clean_caption(txt, sanitize=sanitize)
 207:                     if c:
 208:                         out.append(c)
 209:         return out
 210: 
 211:     if suf == ".csv":
 212:         rows = list(csv.reader(raw.splitlines()))
 213:         if not rows:
 214:             return []
 215:         col_idx = 0
 216:         start = 0
 217:         hdr = [h.strip().lower() for h in rows[0]]
 218:         for key in ("phrase", "caption", "legenda", "texto", "hook"):
 219:             if key in hdr:
 220:                 col_idx = hdr.index(key)
 221:                 start = 1
 222:                 break
 223:         if start == 0 and hdr and hdr[0] in ("index", "idx", "id", "#") and len(hdr) > 1:
 224:             col_idx = 1
 225:             start = 1
 226:         for row in rows[start:]:
 227:             if len(row) > col_idx and row[col_idx].strip():
 228:                 c = _clean_caption(row[col_idx], sanitize=sanitize)
 229:                 if c:
 230:                     out.append(c)
 231:         return out
 232: 
 233:     # TXT: suporta blocos separados por '---' ou linhas simples
 234:     if "\n---\n" in raw:
 235:         chunks = [blk.strip() for blk in raw.split("\n---\n")]
 236:     else:
 237:         chunks = [ln.strip() for ln in raw.splitlines()]
 238:     for ch in chunks:
 239:         c = _clean_caption(ch, sanitize=sanitize)
 240:         if c:
 241:             out.append(c)
 242:     return out
 243: 
 244: 
 245: def export_captions_file(path: str | Path, captions: list[str], sanitize: bool = True) -> Path:
 246:     """Exporta legendas para TXT, CSV ou JSON usando escrita atômica (.tmp + os.replace())."""
 247:     p = Path(path)
 248:     p.parent.mkdir(parents=True, exist_ok=True)
 249:     cleaned = [c for c in (_clean_caption(x, sanitize=sanitize) for x in captions) if c]
 250:     suf = p.suffix.lower()
 251: 
 252:     if suf == ".json":
 253:         content = json.dumps({"versao": 1, "captions": cleaned}, ensure_ascii=False, indent=2)
 254:     elif suf == ".csv":
 255:         buf = io.StringIO()
 256:         w = csv.writer(buf, lineterminator="\n")
 257:         w.writerow(["index", "phrase"])
 258:         for idx, cap in enumerate(cleaned):
 259:             w.writerow([idx, cap])
 260:         content = buf.getvalue()
 261:     else:
 262:         if any("\n" in c for c in cleaned):
 263:             content = "\n---\n".join(cleaned) + ("\n---\n" if len(cleaned) == 1 else "\n")
 264:         else:
 265:             content = "\n".join(cleaned) + ("\n" if cleaned else "")
 266: 
 267:     tmp = p.with_suffix(p.suffix + ".tmp")
 268:     tmp.write_text(content, encoding="utf-8")
 269:     os.replace(tmp, p)
 270:     return p
 271: 
 272: 
 273: def import_captions_into_reelsproj(
 274:     captions_path: str | Path,
 275:     reelsproj_path: str | Path,
 276:     dst_path: str | Path | None = None,
 277:     sanitize: bool = True,
 278:     min_cut_kenburns: float = 3.5,
 279: ) -> dict:
 280:     """Importa legendas (TXT/CSV/JSON/.reelsproj) para dentro de um `.reelsproj` preservando layout/mídia."""
 281:     caps = load_captions_file(captions_path, sanitize=sanitize)
 282:     if not caps:
 283:         raise ValueError("Nenhuma legenda válida encontrada no arquivo informado.")
 284:     phrases_map = {idx: cap for idx, cap in enumerate(caps)}
 285:     return projeto.processar_ganchos_reelsproj(
 286:         src_path=reelsproj_path,
 287:         dst_path=dst_path or reelsproj_path,
 288:         phrases_by_index=phrases_map,
 289:         min_cut_kenburns=min_cut_kenburns,
 290:         sanitize=sanitize,
 291:     )
 292: 
 293: 
 294: def export_captions_from_reelsproj(
 295:     reelsproj_path: str | Path,
 296:     out_path: str | Path,
 297:     sanitize: bool = True,
 298: ) -> dict:
 299:     """Extrai todas as legendas de um `.reelsproj` e exporta para TXT/CSV/JSON de forma atômica."""
 300:     src = Path(reelsproj_path)
 301:     data = json.loads(src.read_text(encoding="utf-8"))
 302:     if data.get("formato") != projeto.FORMATO:
 303:         raise ValueError("Este arquivo não é um projeto do Editor de Reels.")
 304:     caps: list[str] = []
 305:     for item in data.get("reels") or []:
 306:         if not isinstance(item, dict):
 307:             continue
 308:         t = item.get("text") or {}
 309:         caps.append(str(t.get("phrase", "")))
 310:     out = export_captions_file(out_path, caps, sanitize=sanitize)
 311:     return {"total": len(caps), "output_path": str(out)}
 312: 
 313: 
 314: def pair_batch_items(
 315:     audios: list[str],
 316:     images: list[str],
 317:     captions: list[str],
 318:     mode: str = "ordem",
 319: ) -> list[BatchItem]:
 320:     if not images:
 321:         return []
 322:     auds = list(audios) or [""]
 323:     caps = list(captions) or [""]
 324:     imgs = list(images)
 325: 
 326:     if mode == "combinacoes":
 327:         items = []
 328:         for img, aud, cap in itertools.product(imgs, auds, caps):
 329:             ts = core.TextSettings(mode="write", phrase=cap)
 330:             items.append(BatchItem(audio=aud, image=img, caption=cap, text=ts))
 331:         return items
 332: 
 333:     n = max(len(imgs), len(auds), len(caps))
 334:     if mode == "aleatorio":
 335:         imgs = imgs.copy()
 336:         auds = auds.copy()
 337:         caps = caps.copy()
 338:         random.shuffle(imgs)
 339:         random.shuffle(auds)
 340:         random.shuffle(caps)
 341: 
 342:     items = []
 343:     for i in range(n):
 344:         img = imgs[i % len(imgs)]
 345:         aud = auds[i % len(auds)]
 346:         cap = caps[i % len(caps)]
 347:         ts = core.TextSettings(mode="write", phrase=cap)
 348:         items.append(BatchItem(audio=aud, image=img, caption=cap, text=ts))
 349:     return items
 350: 
 351: 
 352: def _wrap_responsive(text: str, max_chars: int = 26) -> str:
 353:     import textwrap
 354:     lines = []
 355:     for para in text.splitlines():
 356:         if not para.strip():
 357:             lines.append("")
 358:         else:
 359:             lines.extend(textwrap.wrap(para, width=max_chars) or [para])
 360:     return "\n".join(lines)
 361: 
 362: 
 363: from collections import OrderedDict
 364: from dataclasses import astuple as _astuple
 365: 
 366: _PHOTO_CACHE: OrderedDict[tuple[str, float], np.ndarray] = OrderedDict()
 367: _BG_CACHE: OrderedDict[tuple, np.ndarray] = OrderedDict()
 368: 
 369: 
 370: def _load_photo_cached(path: str) -> np.ndarray | None:
 371:     if not path:
 372:         return None
 373:     p = Path(path)
 374:     if not p.exists():
 375:         return None
 376:     try:
 377:         mtime = p.stat().st_mtime
 378:     except OSError:
 379:         mtime = 0.0
 380:     key = (str(p), mtime)
 381:     hit = _PHOTO_CACHE.get(key)
 382:     if hit is not None:
 383:         _PHOTO_CACHE.move_to_end(key)
 384:         return hit
 385:     bgr = core.load_photo(p)
 386:     _PHOTO_CACHE[key] = bgr
 387:     if len(_PHOTO_CACHE) > 24:
 388:         _PHOTO_CACHE.popitem(last=False)
 389:     return bgr
 390: 
 391: 
 392: def _get_adjusted_bg(item: BatchItem, width: int, height: int) -> np.ndarray:
 393:     p = Path(item.image) if item.image else None
 394:     mtime = p.stat().st_mtime if (p and p.exists()) else 0.0
 395:     key = (item.image, mtime, width, height, item.fit, _astuple(item.photo_adj))
 396:     hit = _BG_CACHE.get(key)
 397:     if hit is not None:
 398:         _BG_CACHE.move_to_end(key)
 399:         return hit.copy()
 400:     bgr = _load_photo_cached(item.image)
 401:     if bgr is None:
 402:         bg = np.zeros((height, width, 3), dtype=np.uint8)
 403:     else:
 404:         bg = photo_editor.apply_photo_adjustments(bgr, item.photo_adj, width, height, fit_mode=item.fit)
 405:     _BG_CACHE[key] = bg
 406:     if len(_BG_CACHE) > 16:
 407:         _BG_CACHE.popitem(last=False)
 408:     return bg.copy()
 409: 
 410: 
 411: def preview_batch_item(
 412:     item: BatchItem,
 413:     wm: core.Watermark | None = None,
 414:     width: int = 1080,
 415:     height: int = 1920,
 416: ) -> np.ndarray:
 417:     from PIL import Image, ImageDraw
 418: 
 419:     frame = _get_adjusted_bg(item, width, height)
 420:     blocks = item.ensure_blocks()
 421:     if blocks:
 422:         layer_pil = Image.new("RGBA", (width, height), (0, 0, 0, 0))
 423:         draw = ImageDraw.Draw(layer_pil)
 424:         for blk in blocks:
 425:             wrapped = _wrap_responsive(blk.text, max_chars=24)
 426:             lines = [ln for ln in wrapped.splitlines()]
 427:             if not any(ln.strip() for ln in lines):
 428:                 continue
 429:             font_px = max(22, int(height * 0.044 * blk.font_scale))
 430:             font = core._font(font_px)
 431:             efont = core._emoji_font(font_px)
 432:             stroke = max(2, int(font_px * 0.09))
 433:             line_h = int(font_px * 1.28)
 434:             total_h = line_h * len(lines)
 435:             cx = width * (0.5 + blk.offset_x)
 436:             cy = height * (0.5 + blk.offset_y)
 437:             top_y = cy - total_h / 2.0
 438:             r, g, b = blk.color
 439: 
 440:             min_x, max_x = width, 0.0
 441:             min_y, max_y = top_y, top_y + total_h
 442:             for li, ln in enumerate(lines):
 443:                 segs = core._segments(ln)
 444:                 line_w = 0.0
 445:                 for seg, is_e in segs:
 446:                     if is_e:
 447:                         line_w += len(core._emoji_clusters(seg)) * font_px * 1.15
 448:                     else:
 449:                         line_w += draw.textlength(seg, font=font)
 450:                 cur_x = cx - line_w / 2.0
 451:                 min_x = min(min_x, cur_x)
 452:                 max_x = max(max_x, cur_x + line_w)
 453:                 base_y = top_y + li * line_h + font_px * 0.92
 454:                 for seg, is_e in segs:
 455:                     if is_e:
 456:                         core._draw_emoji(layer_pil, seg, efont, cur_x, base_y, font_px)
 457:                         cur_x += len(core._emoji_clusters(seg)) * font_px * 1.15
 458:                     else:
 459:                         draw.text(
 460:                             (cur_x, top_y + li * line_h),
 461:                             seg,
 462:                             font=font,
 463:                             fill=(r, g, b, 255),
 464:                             stroke_width=stroke,
 465:                             stroke_fill=(0, 0, 0, 255),
 466:                         )
 467:                         cur_x += draw.textlength(seg, font=font)
 468: 
 469:             pad_x = max(14.0, font_px * 0.35)
 470:             pad_y = max(10.0, font_px * 0.25)
 471:             blk.rect = (
 472:                 max(0.0, (min_x - pad_x) / width),
 473:                 max(0.0, (min_y - pad_y) / height),
 474:                 min(1.0, (max_x + pad_x) / width),
 475:                 min(1.0, (max_y + pad_y) / height),
 476:             )
 477:         rgba = np.asarray(layer_pil)
 478:         bgra = cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA)
 479:         frame = core.apply_layer(frame, bgra)
 480:     if wm and wm.enabled:
 481:         wm_layer = core.render_watermark(width, height, wm)
 482:         if wm_layer is not None:
 483:             frame = core.apply_layer(frame, wm_layer)
 484:     return frame
 485: 
 486: 
 487: def render_batch_item(
 488:     item: BatchItem,
 489:     out_path: str | Path,
 490:     wm: core.Watermark | None = None,
 491:     clean: bool = True,
 492:     width: int = 1080,
 493:     height: int = 1920,
 494:     fps: int = 30,
 495:     progress_cb: Callable[[float], None] | None = None,
 496:     cancel_cb: Callable[[], bool] | None = None,
 497: ) -> Path:
 498:     if not (shutil.which(core.FFMPEG) or Path(core.FFMPEG).is_file()):
 499:         raise RuntimeError("ffmpeg não encontrado no PATH. Instale o ffmpeg (ex.: sudo dnf install ffmpeg).")
 500: 
 501:     resolved_audio = resolve_audio_source(item.audio) if item.audio else ""
 502:     has_audio = bool(resolved_audio and Path(resolved_audio).exists())
 503:     dur = item.fixed_duration if (item.duration_mode == "fixed" or not has_audio) else probe_audio_duration(resolved_audio)
 504:     dur = max(0.5, float(dur))
 505: 
 506:     out_p = Path(out_path)
 507:     out_p.parent.mkdir(parents=True, exist_ok=True)
 508:     tmp_dir = Path(tempfile.mkdtemp(prefix="batch_reel_"))
 509:     try:
 510:         still_png = tmp_dir / "frame.png"
 511:         frame = preview_batch_item(item, wm=wm, width=width, height=height)
 512:         if not cv2.imwrite(str(still_png), frame):
 513:             raise RuntimeError("Falha ao gravar frame temporário para exportação.")
 514: 
 515:         raw_mp4 = tmp_dir / "raw.mp4"
 516:         def _build_cmd(enc_opts: list[str]) -> list[str]:
 517:             if item.kenburns:
 518:                 c_list = [core.FFMPEG, "-y", "-v", "error", "-i", str(still_png)]
 519:             else:
 520:                 c_list = [core.FFMPEG, "-y", "-v", "error", "-loop", "1", "-framerate", str(fps), "-i", str(still_png)]
 521:             if has_audio:
 522:                 c_list += ["-i", resolved_audio]
 523:             c_list += ["-map", "0:v:0"]
 524:             if has_audio:
 525:                 c_list += ["-map", "1:a:0?"]
 526:             if item.kenburns:
 527:                 total_f = max(1, int(round(dur * fps)))
 528:                 c_list += [
 529:                     "-vf",
 530:                     f"zoompan=z='min(zoom+0.0008,1.08)':d={total_f}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps}",
 531:                 ]
 532:             c_list += ["-r", str(fps), "-t", f"{dur:.3f}"]
 533:             c_list += enc_opts
 534:             if has_audio:
 535:                 c_list += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
 536:             c_list.append(str(raw_mp4))
 537:             return c_list
 538: 
 539:         enc_opts = core.encode_args(clean=clean)
 540:         cmd = _build_cmd(enc_opts)
 541: 
 542:         if cancel_cb and cancel_cb():
 543:             raise core.Cancelled()
 544:         res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
 545:         if res.returncode != 0 and hasattr(core, "is_hw_encoder") and core.is_hw_encoder(enc_opts):
 546:             cmd_sw = _build_cmd(core.sw_encode_args(clean=clean))
 547:             res = subprocess.run(cmd_sw, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
 548:         if res.returncode != 0:
 549:             raise RuntimeError(res.stderr.strip() or f"ffmpeg retornou código {res.returncode}.")
 550: 
 551:         if progress_cb:
 552:             progress_cb(0.85)
 553:         if clean:
 554:             core.clean_video(raw_mp4, out_p)
 555:         else:
 556:             shutil.copy2(raw_mp4, out_p)
 557:         if progress_cb:
 558:             progress_cb(1.0)
 559:         return out_p
 560:     finally:
 561:         shutil.rmtree(tmp_dir, ignore_errors=True)
```

### Hotspot: UI completa da aba Criar em Lote (`batch_ui.py` — controles HSL/fonte/cancelar pendentes)
#### `batch_ui.py` (`L1–L1320`)
```python
   1: """Aba 🎬 Criar em lote: layout fiel ao mockup aprovado (Mídia em Abas | Palco 9:16 | Inspetor em Abas)."""
   2: from __future__ import annotations
   3: 
   4: from dataclasses import asdict, replace
   5: from pathlib import Path
   6: 
   7: from PySide6.QtCore import QRectF, QSize, Qt, QThreadPool, QTimer
   8: from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
   9: from PySide6.QtWidgets import (
  10:     QCheckBox,
  11:     QColorDialog,
  12:     QComboBox,
  13:     QDoubleSpinBox,
  14:     QFileDialog,
  15:     QFrame,
  16:     QHBoxLayout,
  17:     QLabel,
  18:     QListView,
  19:     QListWidget,
  20:     QListWidgetItem,
  21:     QMessageBox,
  22:     QProgressBar,
  23:     QPushButton,
  24:     QSizePolicy,
  25:     QSplitter,
  26:     QTabWidget,
  27:     QTextEdit,
  28:     QVBoxLayout,
  29:     QWidget,
  30: )
  31: 
  32: import anti_copy
  33: import anti_copy_ui
  34: import batch_create
  35: import core
  36: import gemini_helper
  37: import ig_skills
  38: import photo_editor
  39: import profiles
  40: import ui_common
  41: 
  42: 
  43: class DragPreviewLabel(QLabel):
  44:     """Canvas 9:16 interativo: mapeia coordenadas exatamente no pixmap exibido e abraça cada bloco de texto."""
  45: 
  46:     def __init__(self, on_transform, on_select, parent: QWidget | None = None) -> None:
  47:         super().__init__(parent)
  48:         self._on_transform = on_transform
  49:         self._on_select = on_select
  50:         self.selected_kind: str = "text"   # "text" | "photo"
  51:         self.selected_block: int = 0
  52:         self.blocks_provider = lambda: []
  53:         self._mode: str | None = None
  54:         self._last_pos = None
  55:         self._raw_pix: QPixmap | None = None
  56:         self.setMouseTracking(True)
  57:         self.setAlignment(Qt.AlignmentFlag.AlignCenter)
  58:         self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
  59:         self.setMinimumSize(220, 390)
  60: 
  61:     def set_frame_pixmap(self, pix: QPixmap) -> None:
  62:         self._raw_pix = pix
  63:         self.update()
  64: 
  65:     def _pixmap_rect(self) -> QRectF:
  66:         if self._raw_pix is None or self._raw_pix.isNull():
  67:             return QRectF(0, 0, self.width(), self.height())
  68:         w, h = float(self.width()), float(self.height())
  69:         pw, ph = float(self._raw_pix.width()), float(self._raw_pix.height())
  70:         scale = min(w / max(1.0, pw), h / max(1.0, ph))
  71:         dw, dh = pw * scale, ph * scale
  72:         return QRectF((w - dw) / 2.0, (h - dh) / 2.0, dw, dh)
  73: 
  74:     def _block_rect_px(self, blk: batch_create.TextBlock) -> QRectF:
  75:         pr = self._pixmap_rect()
  76:         x0, y0, x1, y1 = blk.rect
  77:         return QRectF(
  78:             pr.x() + x0 * pr.width(),
  79:             pr.y() + y0 * pr.height(),
  80:             max(24.0, (x1 - x0) * pr.width()),
  81:             max(20.0, (y1 - y0) * pr.height()),
  82:         )
  83: 
  84:     def _near_corner(self, pos, rect: QRectF) -> bool:
  85:         for pt in (rect.topLeft(), rect.topRight(), rect.bottomLeft(), rect.bottomRight()):
  86:             if (pos - pt).manhattanLength() <= 16:
  87:                 return True
  88:         return False
  89: 
  90:     def mousePressEvent(self, ev) -> None:
  91:         if ev.button() != Qt.MouseButton.LeftButton:
  92:             return
  93:         pos = ev.position()
  94:         self._last_pos = pos
  95:         blocks = self.blocks_provider()
  96: 
  97:         if self.selected_kind == "text" and 0 <= self.selected_block < len(blocks):
  98:             r = self._block_rect_px(blocks[self.selected_block])
  99:             if self._near_corner(pos, r):
 100:                 self._mode = "resize"
 101:                 return
 102: 
 103:         for idx in range(len(blocks) - 1, -1, -1):
 104:             if self._block_rect_px(blocks[idx]).contains(pos):
 105:                 self.selected_kind = "text"
 106:                 self.selected_block = idx
 107:                 self._mode = "move"
 108:                 self._on_select("text", idx)
 109:                 self.update()
 110:                 return
 111: 
 112:         pr = self._pixmap_rect()
 113:         if self.selected_kind == "photo" and self._near_corner(pos, pr):
 114:             self._mode = "resize"
 115:         else:
 116:             self.selected_kind = "photo"
 117:             self._mode = "move"
 118:             self._on_select("photo", -1)
 119:         self.update()
 120: 
 121:     def mouseMoveEvent(self, ev) -> None:
 122:         if self._last_pos is not None and (ev.buttons() & Qt.MouseButton.LeftButton):
 123:             cur = ev.position()
 124:             pr = self._pixmap_rect()
 125:             dx = (cur.x() - self._last_pos.x()) / max(1.0, pr.width())
 126:             dy = (cur.y() - self._last_pos.y()) / max(1.0, pr.height())
 127:             self._last_pos = cur
 128:             self._on_transform(self.selected_kind, self.selected_block, self._mode or "move", dx, dy)
 129: 
 130:     def mouseReleaseEvent(self, ev) -> None:
 131:         self._last_pos = None
 132:         self._mode = None
 133: 
 134:     def paintEvent(self, ev) -> None:
 135:         p = QPainter(self)
 136:         p.setRenderHint(QPainter.RenderHint.Antialiasing)
 137:         p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
 138: 
 139:         if self._raw_pix is None or self._raw_pix.isNull():
 140:             p.setPen(QColor("#8E94A5"))
 141:             p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Monte a fila para visualizar")
 142:             return
 143: 
 144:         pr = self._pixmap_rect()
 145:         from PySide6.QtGui import QPainterPath
 146:         path = QPainterPath()
 147:         path.addRoundedRect(pr, 12, 12)
 148:         p.save()
 149:         p.setClipPath(path)
 150:         p.drawPixmap(pr.toRect(), self._raw_pix)
 151:         p.restore()
 152: 
 153:         p.setPen(QPen(QColor("#2A2F3D"), 1))
 154:         p.drawRoundedRect(pr, 12, 12)
 155: 
 156:         blocks = self.blocks_provider()
 157:         if self.selected_kind == "text":
 158:             if not (0 <= self.selected_block < len(blocks)):
 159:                 return
 160:             rect = self._block_rect_px(blocks[self.selected_block])
 161:         else:
 162:             rect = pr.adjusted(4, 4, -4, -4)
 163: 
 164:         p.setPen(QPen(QColor("#3B82F6"), 2, Qt.PenStyle.DashLine))
 165:         p.drawRoundedRect(rect, 4, 4)
 166:         p.setBrush(QColor("#FFFFFF"))
 167:         p.setPen(QPen(QColor("#3B82F6"), 2))
 168:         for pt in (rect.topLeft(), rect.topRight(), rect.bottomLeft(), rect.bottomRight()):
 169:             p.drawEllipse(pt, 5, 5)
 170: 
 171: 
 172: class BatchCreatePage(QWidget):
 173:     def __init__(self, parent: QWidget | None = None) -> None:
 174:         super().__init__(parent)
 175:         self.profile: profiles.ModelProfile | None = None
 176:         self.audios: list[str] = batch_create.list_builtin_audios() or batch_create.list_reels_audio_sources()
 177:         self.images: list[str] = []
 178:         self.captions: list[str] = []
 179:         self.items: list[batch_create.BatchItem] = []
 180:         self.current_idx: int = -1
 181:         self.pool = QThreadPool.globalInstance()
 182:         self._thumb_cache: dict[tuple[str, int, int], QIcon] = {}
 183:         self._active_workers: list[ui_common.Worker] = []
 184:         self._preview_timer = QTimer(self)
 185:         self._preview_timer.setSingleShot(True)
 186:         self._preview_timer.setInterval(16)
 187:         self._preview_timer.timeout.connect(self._render_preview_now)
 188: 
 189:         self._playing: bool = False
 190:         self._play_elapsed: float = 0.0
 191:         self._play_total: float = 5.0
 192:         self._play_timer = QTimer(self)
 193:         self._play_timer.setInterval(100)
 194:         self._play_timer.timeout.connect(self._on_player_tick)
 195: 
 196:         self._media_player = None
 197:         self._audio_output = None
 198:         try:
 199:             from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
 200: 
 201:             self._audio_output = QAudioOutput(self)
 202:             self._audio_output.setVolume(1.0)
 203:             self._media_player = QMediaPlayer(self)
 204:             self._media_player.setAudioOutput(self._audio_output)
 205:         except Exception:
 206:             self._media_player = None
 207:             self._audio_output = None
 208: 
 209:         outer = QVBoxLayout(self)
 210:         outer.setContentsMargins(0, 0, 0, 0)
 211:         outer.setSpacing(0)
 212: 
 213:         # ---- Top bar principal do Lote ----
 214:         hdr_bar = QFrame()
 215:         hdr_bar.setFixedHeight(44)
 216:         hdr_bar.setStyleSheet("QFrame { background: #161922; border-bottom: 1px solid #2A2F3D; }")
 217:         hb = QHBoxLayout(hdr_bar)
 218:         hb.setContentsMargins(16, 6, 16, 6)
 219:         hb.setSpacing(10)
 220:         self.top_title_lbl = QLabel("Campanha Reels — Lote")
 221:         self.top_title_lbl.setStyleSheet("font-size: 11pt; font-weight: 700; color: #F1F3F9;")
 222:         self.top_pct_lbl = QLabel("0%")
 223:         self.top_pct_lbl.setStyleSheet(
 224:             "background: #0B0D12; border: 1px solid #2A2F3D; border-radius: 6px; "
 225:             "color: #93C5FD; font-size: 8.8pt; font-weight: 700; padding: 3px 9px;"
 226:         )
 227:         hb.addWidget(self.top_title_lbl)
 228:         hb.addStretch(1)
 229:         hb.addWidget(self.top_pct_lbl)
 230:         outer.addWidget(hdr_bar)
 231: 
 232:         split = QSplitter(Qt.Orientation.Horizontal)
 233:         split.setHandleWidth(1)
 234:         split.setChildrenCollapsible(False)
 235:         outer.addWidget(split, 1)
 236: 
 237:         # ==========================================================
 238:         # COLUNA ESQUERDA: Painel de Mídia (#161922)
 239:         # ==========================================================
 240:         left = QFrame()
 241:         left.setMinimumWidth(240)
 242:         left.setStyleSheet("QFrame { background: #161922; border: none; }")
 243:         ll = QVBoxLayout(left)
 244:         ll.setContentsMargins(10, 10, 10, 10)
 245:         ll.setSpacing(8)
 246: 
 247:         media_tabs = QTabWidget()
 248:         media_tabs.setObjectName("underline")
 249: 
 250:         # Tab Imagens (grade 2 colunas)
 251:         tab_img = QWidget()
 252:         ti_l = QVBoxLayout(tab_img)
 253:         ti_l.setContentsMargins(0, 8, 0, 0)
 254:         ti_l.setSpacing(8)
 255:         b_gem_top = QPushButton("✨  Criar legendas com Gemini AI")
 256:         b_gem_top.setObjectName("gemini")
 257:         b_gem_top.clicked.connect(self._generate_captions_gemini)
 258:         ti_l.addWidget(b_gem_top)
 259: 
 260:         self.img_list = QListWidget()
 261:         self.img_list.setViewMode(QListView.ViewMode.IconMode)
 262:         self.img_list.setResizeMode(QListView.ResizeMode.Adjust)
 263:         self.img_list.setMovement(QListView.Movement.Static)
 264:         self.img_list.setIconSize(QSize(96, 128))
 265:         self.img_list.setGridSize(QSize(112, 152))
 266:         self.img_list.setSpacing(6)
 267:         self.img_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
 268:         self.img_list.itemDoubleClicked.connect(self._assign_image_from_grid)
 269:         self.img_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
 270:         ib = QHBoxLayout()
 271:         b_add_i = QPushButton("+ Imagens")
 272:         b_add_i.clicked.connect(self._add_images)
 273:         b_clr_i = QPushButton("Limpar")
 274:         b_clr_i.clicked.connect(self._clear_images)
 275:         ib.addWidget(b_add_i)
 276:         ib.addWidget(b_clr_i)
 277:         ti_l.addWidget(self.img_list, 1)
 278:         ti_l.addLayout(ib)
 279:         media_tabs.addTab(tab_img, "Imagens")
 280: 
 281:         # Tab Áudios
 282:         tab_aud = QWidget()
 283:         ta_l = QVBoxLayout(tab_aud)
 284:         ta_l.setContentsMargins(0, 8, 0, 0)
 285:         ta_l.setSpacing(8)
 286:         self.aud_list = QListWidget()
 287:         ab = QHBoxLayout()
 288:         b_add_a = QPushButton("+ Áudios")
 289:         b_add_a.clicked.connect(self._add_audios)
 290:         b_reels_a = QPushButton("📂 De Reels")
 291:         b_reels_a.setToolTip("Carregar áudios de reels-a-serem-utilizados / reels-a-serem-usados")
 292:         b_reels_a.clicked.connect(self._load_audios_from_reels_dir)
 293:         b_clr_a = QPushButton("Limpar")
 294:         b_clr_a.clicked.connect(self._clear_audios)
 295:         ab.addWidget(b_add_a)
 296:         ab.addWidget(b_reels_a)
 297:         ab.addWidget(b_clr_a)
 298:         ta_l.addWidget(self.aud_list, 1)
 299:         ta_l.addLayout(ab)
 300:         media_tabs.addTab(tab_aud, "Áudios")
 301: 
 302:         # Tab Legendas
 303:         tab_cap = QWidget()
 304:         tc_l = QVBoxLayout(tab_cap)
 305:         tc_l.setContentsMargins(0, 8, 0, 0)
 306:         tc_l.setSpacing(8)
 307:         b_gem_c = QPushButton("✨  Criar com Gemini AI")
 308:         b_gem_c.setObjectName("gemini")
 309:         b_gem_c.clicked.connect(self._generate_captions_gemini)
 310:         self.cap_list = QListWidget()
 311:         cb1 = QHBoxLayout()
 312:         b_imp_c = QPushButton("Importar")
 313:         b_imp_c.setToolTip("Importar legendas de .txt, .csv, .json ou .reelsproj")
 314:         b_imp_c.clicked.connect(self._import_captions)
 315:         b_exp_c = QPushButton("Exportar")
 316:         b_exp_c.setToolTip("Exportar legendas para .txt, .csv ou .json (com sanitização)")
 317:         b_exp_c.clicked.connect(self._export_captions)
 318:         b_clr_c = QPushButton("Limpar")
 319:         b_clr_c.clicked.connect(self._clear_captions)
 320:         cb1.addWidget(b_imp_c)
 321:         cb1.addWidget(b_exp_c)
 322:         cb1.addWidget(b_clr_c)
 323:         b_proj_c = QPushButton("📥 Aplicar legendas em .reelsproj")
 324:         b_proj_c.setToolTip("Importar legendas em lote para um .reelsproj preservando boxes, layouts e mídias")
 325:         b_proj_c.clicked.connect(self._apply_captions_to_reelsproj)
 326:         tc_l.addWidget(b_gem_c)
 327:         tc_l.addWidget(self.cap_list, 1)
 328:         tc_l.addLayout(cb1)
 329:         tc_l.addWidget(b_proj_c)
 330:         media_tabs.addTab(tab_cap, "Legendas")
 331: 
 332:         ll.addWidget(media_tabs, 3)
 333: 
 334:         # Pareamento
 335:         pair_row = QHBoxLayout()
 336:         pair_row.setSpacing(6)
 337:         self.pair_mode = QComboBox()
 338:         self.pair_mode.addItem("Em ordem", "ordem")
 339:         self.pair_mode.addItem("Aleatório", "aleatorio")
 340:         self.pair_mode.addItem("Todas combinações", "combinacoes")
 341:         b_build = QPushButton("Montar fila")
 342:         b_build.clicked.connect(self._rebuild_queue)
 343:         b_ai_match = QPushButton("🧠 Combinar")
 344:         b_ai_match.clicked.connect(self._ai_match_batch)
 345:         pair_row.addWidget(self.pair_mode, 1)
 346:         pair_row.addWidget(b_build)
 347:         pair_row.addWidget(b_ai_match)
 348:         ll.addLayout(pair_row)
 349: 
 350:         # Fila de Lote
 351:         q_hdr = QLabel("Fila de Lote")
 352:         q_hdr.setObjectName("section")
 353:         ll.addWidget(q_hdr)
 354:         self.queue_list = QListWidget()
 355:         self.queue_list.setIconSize(QSize(34, 46))
 356:         self.queue_list.currentRowChanged.connect(self._select_item)
 357:         ll.addWidget(self.queue_list, 2)
 358:         split.addWidget(left)
 359: 
 360:         # ==========================================================
 361:         # CENTRO: Palco Escuro (#0B0D12) + Pill Toolbar + Canvas 9:16
 362:         # ==========================================================
 363:         center = QFrame()
 364:         center.setStyleSheet("QFrame { background: #0B0D12; border: none; }")
 365:         cl_mid = QVBoxLayout(center)
 366:         cl_mid.setContentsMargins(20, 14, 20, 14)
 367:         cl_mid.setSpacing(12)
 368: 
 369:         # Barra flutuante estilo pill do mockup
 370:         top_bar = QHBoxLayout()
 371:         top_bar.addStretch(1)
 372: 
 373:         pill_frame = QFrame()
 374:         pill_frame.setStyleSheet(
 375:             "QFrame { background: #161922; border: 1px solid #2A2F3D; border-radius: 10px; }"
 376:             "QPushButton { background: transparent; border: none; padding: 5px 10px; color: #E2E8F0; font-weight: 600; font-size: 8.8pt; }"
 377:             "QPushButton:hover { background: #232836; border-radius: 7px; }"
 378:         )
 379:         pl_in = QHBoxLayout(pill_frame)
 380:         pl_in.setContentsMargins(4, 3, 4, 3)
 381:         pl_in.setSpacing(2)
 382:         b_center = QPushButton("Centralizar")
 383:         b_center.clicked.connect(self._center_selected)
 384:         self.btn_sel_img = QPushButton("🖼 Imagem")
 385:         self.btn_sel_img.setCheckable(True)
 386:         self.btn_sel_img.setToolTip("Selecionar o campo de imagem para mover, redimensionar ou ajustar HSL")
 387:         self.btn_sel_img.clicked.connect(self._select_photo_field)
 388:         b_add_txt = QPushButton("+ Texto")
 389:         b_add_txt.setToolTip("Adicionar e selecionar um bloco de texto")
 390:         b_add_txt.clicked.connect(self._add_text_block)
 391:         pl_in.addWidget(b_center)
 392:         pl_in.addWidget(self.btn_sel_img)
 393:         pl_in.addWidget(b_add_txt)
 394:         top_bar.addWidget(pill_frame)
 395: 
 396:         top_bar.addSpacing(6)
 397: 
 398:         self.hook_lbl = QLabel("Hook —")
 399:         self.hook_lbl.setStyleSheet(
 400:             "background: #14261E; border: 1px solid #1E4D38; border-radius: 10px; "
 401:             "color: #34D399; font-weight: 700; font-size: 8.8pt; padding: 5px 10px;"
 402:         )
 403:         top_bar.addWidget(self.hook_lbl)
 404: 
 405:         top_bar.addSpacing(6)
 406: 
 407:         self.risk_lbl = QLabel("Risco —")
 408:         self.risk_lbl.setStyleSheet(
 409:             "background: #14261E; border: 1px solid #1E4D38; border-radius: 10px; "
 410:             "color: #34D399; font-weight: 700; font-size: 8.8pt; padding: 5px 10px;"
 411:         )
 412:         top_bar.addWidget(self.risk_lbl)
 413:         top_bar.addStretch(1)
 414:         cl_mid.addLayout(top_bar)
 415: 
 416:         # Canvas central
 417:         self.preview_lbl = DragPreviewLabel(self._on_preview_transform, self._on_preview_select)
 418:         self.preview_lbl.blocks_provider = self._current_blocks
 419:         cl_mid.addWidget(self.preview_lbl, 1)
 420: 
 421:         # Barra de player inferior (play/pause, tempo, 9:16) + status discreto
 422:         foot = QFrame()
 423:         foot.setStyleSheet("QFrame { background: #161922; border: 1px solid #2A2F3D; border-radius: 10px; }")
 424:         fl = QHBoxLayout(foot)
 425:         fl.setContentsMargins(10, 5, 12, 5)
 426:         fl.setSpacing(8)
 427: 
 428:         self.btn_play = QPushButton("▶")
 429:         self.btn_play.setFixedSize(28, 28)
 430:         self.btn_play.setStyleSheet("padding: 0; border-radius: 14px; font-weight: 700;")
 431:         self.btn_play.clicked.connect(self._toggle_play)
 432: 
 433:         self.player_time_lbl = QLabel("00:00.0 / 00:05.0")
 434:         self.player_time_lbl.setStyleSheet("color: #E2E8F0; font-family: monospace; font-size: 8.8pt; font-weight: 600;")
 435: 
 436:         self.fold_lbl = QLabel("Selecione um item na fila")
 437:         self.fold_lbl.setStyleSheet("color: #8E94A5; font-size: 8.5pt;")
 438:         self.fold_lbl.setWordWrap(False)
 439: 
 440:         ratio_lbl = QLabel("9:16")
 441:         ratio_lbl.setStyleSheet(
 442:             "background: #0B0D12; border: 1px solid #2A2F3D; border-radius: 5px; "
 443:             "color: #93C5FD; font-size: 8.2pt; font-weight: 700; padding: 2px 7px;"
 444:         )
 445: 
 446:         fl.addWidget(self.btn_play)
 447:         fl.addWidget(self.player_time_lbl)
 448:         fl.addWidget(self.fold_lbl, 1)
 449:         fl.addWidget(ratio_lbl)
 450:         cl_mid.addWidget(foot)
 451:         split.addWidget(center)
 452: 
 453:         # ==========================================================
 454:         # DIREITA: Inspetor (#161922) com Abas Segmented Pill
 455:         # ==========================================================
 456:         right = QFrame()
 457:         right.setMinimumWidth(260)
 458:         right.setStyleSheet("QFrame { background: #161922; border: none; }")
 459:         rl = QVBoxLayout(right)
 460:         rl.setContentsMargins(12, 10, 12, 12)
 461:         rl.setSpacing(10)
 462: 
 463:         self.insp_tabs = QTabWidget()
 464:         self.insp_tabs.setObjectName("segmented")
 465:         self.insp_tabs.tabBar().setExpanding(True)
 466:         insp_tabs = self.insp_tabs
 467: 
 468:         # Tab Texto
 469:         t_tab = QWidget()
 470:         tl = QVBoxLayout(t_tab)
 471:         tl.setContentsMargins(0, 12, 0, 0)
 472:         tl.setSpacing(10)
 473:         tl.addWidget(QLabel("Texto do bloco selecionado"))
 474:         self.txt_edit = QTextEdit()
 475:         self.txt_edit.setMaximumHeight(96)
 476:         self.txt_edit.textChanged.connect(self._on_text_edited)
 477:         tl.addWidget(self.txt_edit)
 478:         b_rew = QPushButton("✨  Melhorar com Gemini")
 479:         b_rew.setObjectName("gemini")
 480:         b_rew.clicked.connect(self._rewrite_current_caption)
 481:         tl.addWidget(b_rew)
 482:         self.sl_font = ui_common.SliderRow("Tamanho", 50, 200, 100, fmt="{:.0f}%")
 483:         self.sl_font.s.valueChanged.connect(self._on_text_edited)
 484:         tl.addWidget(self.sl_font)
 485:         row_tb = QHBoxLayout()
 486:         b_emoji = QPushButton("😀 Emojis")
 487:         b_emoji.clicked.connect(self._open_emoji_picker)
 488:         b_color = QPushButton("Cor")
 489:         b_color.clicked.connect(self._pick_text_color)
 490:         b_del_blk = QPushButton("Remover")
 491:         b_del_blk.clicked.connect(self._remove_text_block)
 492:         row_tb.addWidget(b_emoji)
 493:         row_tb.addWidget(b_color)
 494:         row_tb.addWidget(b_del_blk)
 495:         tl.addLayout(row_tb)
 496:         tl.addStretch(1)
 497:         insp_tabs.addTab(t_tab, "Texto")
 498: 
 499:         # Tab Foto HSL
 500:         p_tab = QWidget()
 501:         pl = QVBoxLayout(p_tab)
 502:         pl.setContentsMargins(0, 12, 0, 0)
 503:         pl.setSpacing(12)
 504:         self.sl_scale = ui_common.SliderRow("Escala", 20, 250, 100, fmt="{:.0f}%")
 505:         self.sl_rot = ui_common.SliderRow("Rotação", -180, 180, 0, fmt="{:.0f}°")
 506:         self.sl_hue = ui_common.SliderRow("Matiz", -180, 180, 0, fmt="{:.0f}°")
 507:         self.sl_sat = ui_common.SliderRow("Saturação", 0, 200, 100, fmt="{:.0f}%")
 508:         self.sl_lig = ui_common.SliderRow("Luminosidade", -100, 100, 0, fmt="{:+.0f}%")
 509:         self.sl_bri = ui_common.SliderRow("Brilho", -100, 100, 0, fmt="{:+.0f}%")
 510:         self.sl_con = ui_common.SliderRow("Contraste", 50, 200, 100, fmt="{:.0f}%")
 511:         for s in (self.sl_scale, self.sl_rot, self.sl_hue, self.sl_sat, self.sl_lig, self.sl_bri, self.sl_con):
 512:             s.s.valueChanged.connect(self._on_photo_edited)
 513:             pl.addWidget(s)
 514:         flip_row = QHBoxLayout()
 515:         self.cb_flip_h = QCheckBox("Espelhar H")
 516:         self.cb_flip_v = QCheckBox("Espelhar V")
 517:         self.cb_flip_h.toggled.connect(self._on_photo_edited)
 518:         self.cb_flip_v.toggled.connect(self._on_photo_edited)
 519:         flip_row.addWidget(self.cb_flip_h)
 520:         flip_row.addWidget(self.cb_flip_v)
 521:         pl.addLayout(flip_row)
 522:         b_rst_p = QPushButton("Resetar ajustes da foto")
 523:         b_rst_p.clicked.connect(self._reset_photo_adj)
 524:         pl.addWidget(b_rst_p)
 525:         pl.addStretch(1)
 526:         insp_tabs.addTab(p_tab, "Foto HSL")
 527: 
 528:         # Tab Exportar
 529:         e_tab = QWidget()
 530:         el = QVBoxLayout(e_tab)
 531:         el.setContentsMargins(0, 12, 0, 0)
 532:         el.setSpacing(10)
 533:         el.addWidget(QLabel("Duração deste vídeo"))
 534:         self.dur_mode = QComboBox()
 535:         self.dur_mode.addItem("Igual ao áudio", "audio")
 536:         self.dur_mode.addItem("Duração fixa (s)", "fixed")
 537:         self.dur_mode.currentIndexChanged.connect(self._on_export_opts_edited)
 538:         self.dur_spin = QDoubleSpinBox()
 539:         self.dur_spin.setRange(0.5, 180.0)
 540:         self.dur_spin.setValue(5.0)
 541:         self.dur_spin.setSuffix(" s")
 542:         self.dur_spin.valueChanged.connect(self._on_export_opts_edited)
 543:         self.kenburns_cb = QCheckBox("Zoom suave (Ken Burns)")
 544:         self.kenburns_cb.toggled.connect(self._on_export_opts_edited)
 545:         self.clean_cb = QCheckBox("Limpar metadados")
 546:         self.clean_cb.setChecked(True)
 547:         self.clean_cb.toggled.connect(self._update_preview)
 548:         b_apply_all = QPushButton("Aplicar estilo/ajustes a todos")
 549:         b_apply_all.clicked.connect(self._apply_to_all)
 550:         el.addWidget(self.dur_mode)
 551:         el.addWidget(self.dur_spin)
 552:         el.addWidget(self.kenburns_cb)
 553:         el.addWidget(self.clean_cb)
 554:         el.addSpacing(6)
 555:         el.addWidget(b_apply_all)
 556:         el.addStretch(1)
 557:         insp_tabs.addTab(e_tab, "Exportar")
 558: 
 559:         rl.addWidget(insp_tabs, 1)
 560: 
 561:         self.anti_copy_ctrl = anti_copy_ui.AntiCopyControl()
 562:         self.prog = QProgressBar()
 563:         self.prog.setTextVisible(False)
 564:         self.btn_export = QPushButton("⬆  Exportar Lote")
 565:         self.btn_export.setObjectName("primary")
 566:         self.btn_export.setMinimumHeight(40)
 567:         self.btn_export.clicked.connect(self._export_all)
 568:         rl.addWidget(self.anti_copy_ctrl)
 569:         rl.addWidget(self.prog)
 570:         rl.addWidget(self.btn_export)
 571: 
 572:         split.addWidget(right)
 573:         split.setSizes([270, 450, 290])
 574: 
 575:         for lw in (self.aud_list, self.cap_list, self.queue_list):
 576:             lw.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
 577:             lw.setWordWrap(True)
 578:         self._refresh_lists()
 579: 
 580:     def _current_blocks(self) -> list[batch_create.TextBlock]:
 581:         if 0 <= self.current_idx < len(self.items):
 582:             return self.items[self.current_idx].ensure_blocks()
 583:         return []
 584: 
 585:     def set_profile(self, prof: profiles.ModelProfile | None) -> None:
 586:         self.profile = prof
 587:         if prof:
 588:             for p in prof.photos:
 589:                 if p not in self.images:
 590:                     self.images.append(p)
 591:             for a in prof.audios:
 592:                 if a not in self.audios:
 593:                     self.audios.append(a)
 594:         self._refresh_lists()
 595: 
 596:     def _thumb_icon_cached(self, path: str, w: int, h: int) -> QIcon | None:
 597:         if not path:
 598:             return None
 599:         key = (path, w, h)
 600:         hit = self._thumb_cache.get(key)
 601:         if hit is not None:
 602:             return hit
 603:         try:
 604:             bgr = batch_create._load_photo_cached(path)
 605:             if bgr is None:
 606:                 return None
 607:             icon = ui_common.thumb_icon(bgr, w, h)
 608:             self._thumb_cache[key] = icon
 609:             return icon
 610:         except Exception:
 611:             return None
 612: 
 613:     def _run_async(self, fn, on_done, on_error=None) -> None:
 614:         w = ui_common.Worker(fn)
 615:         self._active_workers.append(w)
 616: 
 617:         def _cleanup() -> None:
 618:             if w in self._active_workers:
 619:                 self._active_workers.remove(w)
 620: 
 621:         def _ok(res) -> None:
 622:             _cleanup()
 623:             on_done(res)
 624: 
 625:         def _fail(err: str) -> None:
 626:             _cleanup()
 627:             if on_error:
 628:                 on_error(err)
 629:             else:
 630:                 QMessageBox.warning(self, "Erro", err)
 631: 
 632:         w.signals.done.connect(_ok)
 633:         w.signals.failed.connect(_fail)
 634:         self.pool.start(w)
 635: 
 636:     def _refresh_lists(self) -> None:
 637:         self.aud_list.clear()
 638:         for a in self.audios:
 639:             self.aud_list.addItem(Path(a).name)
 640:         self.img_list.clear()
 641:         for i in self.images:
 642:             it = QListWidgetItem(Path(i).name[:16])
 643:             ic = self._thumb_icon_cached(i, 112, 148)
 644:             if ic is not None:
 645:                 it.setIcon(ic)
 646:             self.img_list.addItem(it)
 647:         self.cap_list.clear()
 648:         for c in self.captions:
 649:             self.cap_list.addItem(c)
 650: 
 651:     def _add_audios(self) -> None:
 652:         files, _ = QFileDialog.getOpenFileNames(
 653:             self,
 654:             "Selecionar áudios ou vídeos",
 655:             "",
 656:             "Áudios/Vídeos (*.mp3 *.wav *.m4a *.aac *.ogg *.flac *.mp4 *.mov *.m4v)",
 657:         )
 658:         if files:
 659:             self.audios.extend([f for f in files if f not in self.audios])
 660:             self._refresh_lists()
 661: 
 662:     def _load_audios_from_reels_dir(self) -> None:
 663:         found = batch_create.list_reels_audio_sources()
 664:         if not found:
 665:             QMessageBox.information(
 666:                 self,
 667:                 "Sem áudios encontrados",
 668:                 "Nenhum áudio ou vídeo encontrado em reels-a-serem-utilizados / reels-a-serem-usados.",
 669:             )
 670:             return
 671:         added = 0
 672:         for f in found:
 673:             if f not in self.audios:
 674:                 self.audios.append(f)
 675:                 added += 1
 676:         linked = batch_create.link_reels_audios(self.items, audios=self.audios, only_missing=True) if self.items else 0
 677:         self._refresh_lists()
 678:         if linked:
 679:             self._refresh_queue()
 680:         self.fold_lbl.setText(f"✓ {added} áudios carregados de Reels ({linked} vinculados na fila).")
 681: 
 682:     def _clear_audios(self) -> None:
 683:         self.audios.clear()
 684:         self._refresh_lists()
 685: 
 686:     def _add_images(self) -> None:
 687:         files, _ = QFileDialog.getOpenFileNames(self, "Selecionar imagens", "", "Imagens (*.jpg *.jpeg *.png *.webp *.bmp)")
 688:         if files:
 689:             self.images.extend([f for f in files if f not in self.images])
 690:             self._refresh_lists()
 691: 
 692:     def _clear_images(self) -> None:
 693:         self.images.clear()
 694:         self._refresh_lists()
 695: 
 696:     def _import_captions(self) -> None:
 697:         f, _ = QFileDialog.getOpenFileName(
 698:             self,
 699:             "Importar legendas",
 700:             "",
 701:             "Legendas (*.txt *.csv *.json *.reelsproj)",
 702:         )
 703:         if f:
 704:             caps = batch_create.load_captions_file(f, sanitize=True)
 705:             self.captions.extend(caps)
 706:             self._refresh_lists()
 707:             self.fold_lbl.setText(f"✓ {len(caps)} legendas importadas de {Path(f).name}.")
 708: 
 709:     def _export_captions(self) -> None:
 710:         caps = list(self.captions)
 711:         if not caps and self.items:
 712:             caps = [
 713:                 "\n".join(b.text for b in it.ensure_blocks() if b.text.strip()) or it.caption
 714:                 for it in self.items
 715:             ]
 716:         caps = [c for c in caps if c and c.strip()]
 717:         if not caps:
 718:             QMessageBox.information(self, "Sem legendas", "Não há legendas na lista nem na fila para exportar.")
 719:             return
 720:         f, _ = QFileDialog.getSaveFileName(
 721:             self,
 722:             "Exportar legendas em lote",
 723:             str(batch_create.RAIZ / "edicoes" / "legendas_lote.csv"),
 724:             "CSV (*.csv);;Texto (*.txt);;JSON (*.json)",
 725:         )
 726:         if f:
 727:             out = batch_create.export_captions_file(f, caps, sanitize=True)
 728:             self.fold_lbl.setText(f"✓ {len(caps)} legendas exportadas para {out.name}.")
 729: 
 730:     def _apply_captions_to_reelsproj(self) -> None:
 731:         cap_file, _ = QFileDialog.getOpenFileName(
 732:             self,
 733:             "Selecionar arquivo de legendas",
 734:             str(batch_create.RAIZ / "edicoes"),
 735:             "Legendas (*.txt *.csv *.json *.reelsproj)",
 736:         )
 737:         if not cap_file:
 738:             return
 739:         proj_file, _ = QFileDialog.getOpenFileName(
 740:             self,
 741:             "Selecionar .reelsproj de destino",
 742:             str(batch_create.RAIZ / "edicoes"),
 743:             "Projeto (*.reelsproj)",
 744:         )
 745:         if not proj_file:
 746:             return
 747:         try:
 748:             res = batch_create.import_captions_into_reelsproj(cap_file, proj_file, sanitize=True)
 749:             self.fold_lbl.setText(
 750:                 f"✓ .reelsproj atualizado: {res['frases_atualizadas']} frases, "
 751:                 f"{res['kenburns_ativados']} Ken Burns ativados."
 752:             )
 753:         except Exception as exc:
 754:             QMessageBox.warning(self, "Erro ao aplicar legendas", str(exc))
 755: 
 756:     def _clear_captions(self) -> None:
 757:         self.captions.clear()
 758:         self._refresh_lists()
 759: 
 760:     def _generate_captions_gemini(self) -> None:
 761:         if not self.profile:
 762:             QMessageBox.warning(self, "Perfil", "Selecione um perfil de modelo primeiro.")
 763:             return
 764:         prof = self.profile
 765:         self.fold_lbl.setText("⏳ Gerando legendas com Gemini…")
 766: 
 767:         def _done(caps: list[str]) -> None:
 768:             self.captions.extend(caps)
 769:             self._refresh_lists()
 770:             self.fold_lbl.setText(f"✓ {len(caps)} legendas geradas pelo Gemini.")
 771: 
 772:         self._run_async(
 773:             lambda: gemini_helper.generate_captions(prof, count=10),
 774:             _done,
 775:             lambda err: (self.fold_lbl.setText("Erro no Gemini."), QMessageBox.warning(self, "Gemini", err)),
 776:         )
 777: 
 778:     def _ai_match_batch(self) -> None:
 779:         if not self.profile or not self.images:
 780:             QMessageBox.warning(self, "Dados insuficientes", "Tenha um perfil e ao menos uma imagem.")
 781:             return
 782:         prof = self.profile
 783:         imgs, auds, caps = list(self.images), list(self.audios), list(self.captions)
 784:         self.fold_lbl.setText("⏳ Combinando lote com Gemini…")
 785: 
 786:         def _done(res: dict) -> None:
 787:             combos = res.get("combos") or []
 788:             if combos:
 789:                 def _safe_idx(val, size: int) -> int:
 790:                     if val is None or size <= 0:
 791:                         return 0
 792:                     try:
 793:                         return int(val) % size
 794:                     except (TypeError, ValueError):
 795:                         return 0
 796: 
 797:                 self.items = []
 798:                 for c in combos:
 799:                     if not isinstance(c, dict):
 800:                         continue
 801:                     ii = _safe_idx(c.get("image_idx"), len(imgs))
 802:                     ai = _safe_idx(c.get("audio_idx"), len(auds))
 803:                     ci = _safe_idx(c.get("caption_idx"), len(caps))
 804:                     cap = caps[ci] if caps else ""
 805:                     aud = auds[ai] if auds else ""
 806:                     self.items.append(batch_create.BatchItem(audio=aud, image=imgs[ii], caption=cap))
 807:                 self._refresh_queue()
 808:             dicas = "\n• ".join(res.get("dicas") or [])
 809:             if dicas:
 810:                 QMessageBox.information(self, "Dicas de Performance (Gemini)", f"• {dicas}")
 811: 
 812:         self._run_async(
 813:             lambda: gemini_helper.recommend_batch_matches(prof, imgs, auds, caps),
 814:             _done,
 815:             lambda err: (self.fold_lbl.setText("Erro no Gemini."), QMessageBox.warning(self, "Gemini", err)),
 816:         )
 817: 
 818:     def _rebuild_queue(self) -> None:
 819:         self.items = batch_create.pair_batch_items(
 820:             self.audios, self.images, self.captions, mode=self.pair_mode.currentData()
 821:         )
 822:         self._refresh_queue()
 823: 
 824:     def _assign_image_from_grid(self, item: QListWidgetItem) -> None:
 825:         row = self.img_list.row(item)
 826:         if 0 <= row < len(self.images) and 0 <= self.current_idx < len(self.items):
 827:             self.items[self.current_idx].image = self.images[row]
 828:             self._refresh_queue()
 829:             self.queue_list.setCurrentRow(self.current_idx)
 830:             self._update_preview()
 831: 
 832:     def _refresh_queue(self) -> None:
 833:         cur = self.queue_list.currentRow()
 834:         self.queue_list.clear()
 835:         for idx, it in enumerate(self.items, 1):
 836:             an = Path(it.audio).name if it.audio else "sem áudio"
 837:             st = getattr(it, "status", "Pronto") or "Pronto"
 838:             li = QListWidgetItem(f"{idx}. {it.caption[:22] or Path(it.image).name} [{st}]\n{an}")
 839:             ic = self._thumb_icon_cached(it.image, 34, 46)
 840:             if ic is not None:
 841:                 li.setIcon(ic)
 842:             self.queue_list.addItem(li)
 843:         if 0 <= cur < len(self.items):
 844:             self.queue_list.setCurrentRow(cur)
 845:         elif self.items:
 846:             self.queue_list.setCurrentRow(0)
 847: 
 848:     def _select_item(self, row: int) -> None:
 849:         if self._playing:
 850:             self._stop_audio_preview()
 851:         self.current_idx = row
 852:         if not (0 <= row < len(self.items)):
 853:             return
 854:         it = self.items[row]
 855:         blocks = it.ensure_blocks()
 856:         self.preview_lbl.selected_kind = "text" if blocks else "photo"
 857:         self.preview_lbl.selected_block = 0
 858:         self._sync_inspector()
 859:         self._update_preview()
 860: 
 861:     def _sync_inspector(self) -> None:
 862:         if not (0 <= self.current_idx < len(self.items)):
 863:             return
 864:         it = self.items[self.current_idx]
 865:         blocks = it.ensure_blocks()
 866:         blk = blocks[self.preview_lbl.selected_block] if 0 <= self.preview_lbl.selected_block < len(blocks) else None
 867:         ctrls = (
 868:             self.txt_edit, self.dur_mode, self.dur_spin, self.kenburns_cb,
 869:             self.sl_font.s, self.sl_scale.s, self.sl_rot.s,
 870:             self.sl_hue.s, self.sl_sat.s, self.sl_lig.s, self.sl_bri.s, self.sl_con.s,
 871:             self.cb_flip_h, self.cb_flip_v,
 872:         )
 873:         for w in ctrls:
 874:             w.blockSignals(True)
 875:         self.txt_edit.setPlainText(blk.text if blk else "")
 876:         self.sl_font.setValue(int(round((blk.font_scale if blk else 1.0) * 100)))
 877:         self.dur_mode.setCurrentIndex(0 if it.duration_mode == "audio" else 1)
 878:         self.dur_spin.setValue(it.fixed_duration)
 879:         self.kenburns_cb.setChecked(it.kenburns)
 880:         self.sl_scale.setValue(int(round(it.photo_adj.scale * 100)))
 881:         self.sl_rot.setValue(int(round(it.photo_adj.rotation)))
 882:         self.sl_hue.setValue(int(round(it.photo_adj.hue)))
 883:         self.sl_sat.setValue(int(round(it.photo_adj.saturation * 100)))
 884:         self.sl_lig.setValue(int(round(it.photo_adj.lightness)))
 885:         self.sl_bri.setValue(int(round(it.photo_adj.brightness)))
 886:         self.sl_con.setValue(int(round(it.photo_adj.contrast * 100)))
 887:         self.cb_flip_h.setChecked(it.photo_adj.flip_h)
 888:         self.cb_flip_v.setChecked(it.photo_adj.flip_v)
 889:         for w in ctrls:
 890:             w.blockSignals(False)
 891: 
 892:     def _on_text_edited(self) -> None:
 893:         blocks = self._current_blocks()
 894:         if not (0 <= self.preview_lbl.selected_block < len(blocks)):
 895:             return
 896:         blk = blocks[self.preview_lbl.selected_block]
 897:         blk.text = self.txt_edit.toPlainText()
 898:         blk.font_scale = self.sl_font.s.value() / 100.0
 899:         self._update_preview()
 900: 
 901:     def _on_photo_edited(self) -> None:
 902:         if not (0 <= self.current_idx < len(self.items)):
 903:             return
 904:         it = self.items[self.current_idx]
 905:         it.photo_adj.scale = self.sl_scale.s.value() / 100.0
 906:         it.photo_adj.rotation = float(self.sl_rot.s.value())
 907:         it.photo_adj.hue = float(self.sl_hue.s.value())
 908:         it.photo_adj.saturation = self.sl_sat.s.value() / 100.0
 909:         it.photo_adj.lightness = float(self.sl_lig.s.value())
 910:         it.photo_adj.brightness = float(self.sl_bri.s.value())
 911:         it.photo_adj.contrast = self.sl_con.s.value() / 100.0
 912:         it.photo_adj.flip_h = self.cb_flip_h.isChecked()
 913:         it.photo_adj.flip_v = self.cb_flip_v.isChecked()
 914:         self._update_preview()
 915: 
 916:     def _on_export_opts_edited(self) -> None:
 917:         if not (0 <= self.current_idx < len(self.items)):
 918:             return
 919:         it = self.items[self.current_idx]
 920:         it.duration_mode = self.dur_mode.currentData()
 921:         it.fixed_duration = self.dur_spin.value()
 922:         it.kenburns = self.kenburns_cb.isChecked()
 923:         self._update_preview()
 924: 
 925:     def _select_photo_field(self) -> None:
 926:         if not (0 <= self.current_idx < len(self.items)):
 927:             self.btn_sel_img.setChecked(False)
 928:             return
 929:         self.preview_lbl.selected_kind = "photo"
 930:         self.btn_sel_img.setChecked(True)
 931:         self.insp_tabs.setCurrentIndex(1)
 932:         self.preview_lbl.update()
 933:         self._sync_inspector()
 934:         self.fold_lbl.setText("Campo selecionado: Imagem (arraste no canvas ou ajuste ao lado)")
 935: 
 936:     def _add_text_block(self) -> None:
 937:         if not (0 <= self.current_idx < len(self.items)):
 938:             return
 939:         it = self.items[self.current_idx]
 940:         blocks = it.ensure_blocks()
 941:         blocks.append(batch_create.TextBlock(text="Novo texto", offset_x=0.0, offset_y=0.18))
 942:         self.preview_lbl.selected_kind = "text"
 943:         self.preview_lbl.selected_block = len(blocks) - 1
 944:         self.btn_sel_img.setChecked(False)
 945:         self.insp_tabs.setCurrentIndex(0)
 946:         self._sync_inspector()
 947:         self._update_preview()
 948: 
 949:     def _remove_text_block(self) -> None:
 950:         blocks = self._current_blocks()
 951:         if 0 <= self.preview_lbl.selected_block < len(blocks):
 952:             blocks.pop(self.preview_lbl.selected_block)
 953:             self.preview_lbl.selected_block = max(0, len(blocks) - 1)
 954:             self._sync_inspector()
 955:             self._update_preview()
 956: 
 957:     def _pick_text_color(self) -> None:
 958:         blocks = self._current_blocks()
 959:         if not (0 <= self.preview_lbl.selected_block < len(blocks)):
 960:             return
 961:         blk = blocks[self.preview_lbl.selected_block]
 962:         col = QColorDialog.getColor(QColor(*blk.color), self, "Cor do texto")
 963:         if col.isValid():
 964:             blk.color = (col.red(), col.green(), col.blue())
 965:             self._update_preview()
 966: 
 967:     def _on_preview_select(self, kind: str, idx: int) -> None:
 968:         self.btn_sel_img.setChecked(kind == "photo")
 969:         if kind == "photo":
 970:             self.insp_tabs.setCurrentIndex(1)
 971:         else:
 972:             self.insp_tabs.setCurrentIndex(0)
 973:         self._sync_inspector()
 974: 
 975:     def _on_preview_transform(self, kind: str, blk_idx: int, mode: str, dx: float, dy: float) -> None:
 976:         if not (0 <= self.current_idx < len(self.items)):
 977:             return
 978:         it = self.items[self.current_idx]
 979:         if kind == "photo":
 980:             if mode == "resize":
 981:                 it.photo_adj.scale = max(0.2, min(2.5, it.photo_adj.scale + (dx + dy) * 1.5))
 982:             else:
 983:                 it.photo_adj.offset_x = max(-1.0, min(1.0, it.photo_adj.offset_x + dx))
 984:                 it.photo_adj.offset_y = max(-1.0, min(1.0, it.photo_adj.offset_y + dy))
 985:         else:
 986:             blocks = it.ensure_blocks()
 987:             if 0 <= blk_idx < len(blocks):
 988:                 blk = blocks[blk_idx]
 989:                 if mode == "resize":
 990:                     blk.font_scale = max(0.5, min(2.0, blk.font_scale + (dx + dy) * 1.5))
 991:                 else:
 992:                     blk.offset_x = max(-0.45, min(0.45, blk.offset_x + dx))
 993:                     blk.offset_y = max(-0.45, min(0.45, blk.offset_y + dy))
 994:         self._sync_inspector()
 995:         self._update_preview()
 996: 
 997:     def _center_selected(self) -> None:
 998:         if not (0 <= self.current_idx < len(self.items)):
 999:             return
1000:         it = self.items[self.current_idx]
1001:         if self.preview_lbl.selected_kind == "photo":
1002:             it.photo_adj.offset_x = 0.0
1003:             it.photo_adj.offset_y = 0.0
1004:         else:
1005:             blocks = it.ensure_blocks()
1006:             if 0 <= self.preview_lbl.selected_block < len(blocks):
1007:                 blocks[self.preview_lbl.selected_block].offset_x = 0.0
1008:         self._update_preview()
1009: 
1010:     def _apply_to_all(self) -> None:
1011:         if not (0 <= self.current_idx < len(self.items)):
1012:             return
1013:         src = self.items[self.current_idx]
1014:         for it in self.items:
1015:             if it is src:
1016:                 continue
1017:             it.duration_mode = src.duration_mode
1018:             it.fixed_duration = src.fixed_duration
1019:             it.kenburns = src.kenburns
1020:             it.photo_adj = replace(src.photo_adj)
1021:             if src.text_blocks:
1022:                 for idx, blk in enumerate(it.ensure_blocks()):
1023:                     if idx < len(src.text_blocks):
1024:                         blk.font_scale = src.text_blocks[idx].font_scale
1025:                         blk.offset_x = src.text_blocks[idx].offset_x
1026:                         blk.offset_y = src.text_blocks[idx].offset_y
1027:                         blk.color = src.text_blocks[idx].color
1028:         QMessageBox.information(self, "Aplicado", f"Ajustes aplicados a todos os {len(self.items)} vídeos da fila.")
1029: 
1030:     def _reset_photo_adj(self) -> None:
1031:         if 0 <= self.current_idx < len(self.items):
1032:             self.items[self.current_idx].photo_adj = photo_editor.PhotoAdjustments()
1033:             self._sync_inspector()
1034:             self._update_preview()
1035: 
1036:     def _rewrite_current_caption(self) -> None:
1037:         if not self.profile or not (0 <= self.current_idx < len(self.items)):
1038:             return
1039:         prof = self.profile
1040:         txt = self.txt_edit.toPlainText()
1041:         self.fold_lbl.setText("⏳ Melhorando legenda com Gemini…")
1042:         self._run_async(
1043:             lambda: gemini_helper.rewrite_caption(txt, prof),
1044:             lambda nova: self.txt_edit.setPlainText(nova),
1045:             lambda err: (self.fold_lbl.setText("Erro no Gemini."), QMessageBox.warning(self, "Gemini", err)),
1046:         )
1047: 
1048:     def _update_preview(self) -> None:
1049:         if not self._preview_timer.isActive():
1050:             self._preview_timer.start()
1051: 
1052:     def _stop_audio_preview(self) -> None:
1053:         self._playing = False
1054:         self.btn_play.setText("▶")
1055:         self._play_timer.stop()
1056:         if self._media_player is not None:
1057:             try:
1058:                 self._media_player.stop()
1059:             except Exception:
1060:                 pass
1061: 
1062:     def _toggle_play(self) -> None:
1063:         if self._playing:
1064:             self._stop_audio_preview()
1065:             return
1066:         self._playing = True
1067:         self.btn_play.setText("⏸")
1068:         self._play_elapsed = 0.0
1069:         self._play_timer.start()
1070: 
1071:         if 0 <= self.current_idx < len(self.items):
1072:             it = self.items[self.current_idx]
1073:             resolved = batch_create.resolve_audio_source(it.audio) if it.audio else ""
1074:             if resolved and Path(resolved).exists() and self._media_player is not None:
1075:                 try:
1076:                     from PySide6.QtCore import QUrl
1077: 
1078:                     self._media_player.setSource(QUrl.fromLocalFile(resolved))
1079:                     self._media_player.play()
1080:                     self.fold_lbl.setText(f"🔊 Tocando: {Path(resolved).name}")
1081:                 except Exception as exc:
1082:                     self.fold_lbl.setText(f"Aviso: falha ao tocar áudio ({exc})")
1083:             elif not resolved or not Path(resolved).exists():
1084:                 self.fold_lbl.setText("Item sem áudio vinculado — clique em '📂 De Reels' ou '+ Áudios'.")
1085: 
1086:     def _on_player_tick(self) -> None:
1087:         self._play_elapsed += 0.1
1088:         if self._play_elapsed >= self._play_total:
1089:             self._play_elapsed = 0.0
1090:             if self._media_player is not None:
1091:                 try:
1092:                     self._media_player.setPosition(0)
1093:                     self._media_player.play()
1094:                 except Exception:
1095:                     pass
1096:         self._update_player_time_label()
1097: 
1098:     def _update_player_time_label(self) -> None:
1099:         m1, s1 = divmod(self._play_elapsed, 60)
1100:         m2, s2 = divmod(self._play_total, 60)
1101:         self.player_time_lbl.setText(f"{int(m1):02d}:{s1:04.1f} / {int(m2):02d}:{s2:04.1f}")
1102: 
1103:     def _render_preview_now(self) -> None:
1104:         if not (0 <= self.current_idx < len(self.items)):
1105:             return
1106:         it = self.items[self.current_idx]
1107:         bgr = batch_create.preview_batch_item(it, width=540, height=960)
1108:         qimg = ui_common.to_qimage(bgr)
1109:         self.preview_lbl.set_frame_pixmap(QPixmap.fromImage(qimg))
1110:         full_txt = " ".join(b.text for b in it.ensure_blocks())
1111:         sc, h_tips = ig_skills.score_hook(full_txt)
1112:         self.hook_lbl.setText(f"Hook {sc}")
1113:         self.hook_lbl.setToolTip("\n• ".join(h_tips) if h_tips else "Ótimo gancho!")
1114: 
1115:         has_aud = bool(it.audio and Path(it.audio).exists())
1116:         dur_val = it.fixed_duration if (it.duration_mode == "fixed" or not has_aud) else 5.0
1117:         self._play_total = max(0.5, float(dur_val))
1118:         self._update_player_time_label()
1119: 
1120:         r_score, r_level, r_reasons = ig_skills.score_risk(
1121:             full_txt,
1122:             has_audio=has_aud,
1123:             duration=dur_val,
1124:             clean_metadata=self.clean_cb.isChecked(),
1125:         )
1126:         self.risk_lbl.setText(f"Risco {r_level} {r_score}")
1127:         self.risk_lbl.setToolTip("• " + "\n• ".join(r_reasons))
1128:         if r_score >= 60:
1129:             r_style = "background: #2C1519; border: 1px solid #7F1D1D; border-radius: 10px; color: #F87171; font-weight: 700; font-size: 8.8pt; padding: 5px 10px;"
1130:         elif r_score >= 30:
1131:             r_style = "background: #2A2210; border: 1px solid #785A14; border-radius: 10px; color: #F2B33D; font-weight: 700; font-size: 8.8pt; padding: 5px 10px;"
1132:         else:
1133:             r_style = "background: #14261E; border: 1px solid #1E4D38; border-radius: 10px; color: #34D399; font-weight: 700; font-size: 8.8pt; padding: 5px 10px;"
1134:         self.risk_lbl.setStyleSheet(r_style)
1135: 
1136:         vis, rest = ig_skills.feed_fold_preview(full_txt)
1137:         self.fold_lbl.setText(f"Feed: {vis[:60]}" + ("…" if len(vis) > 60 or rest else ""))
1138:         if self.profile:
1139:             self.top_title_lbl.setText(f"Campanha Reels — {self.profile.name}")
1140:         if self.items:
1141:             pct = int(round(((self.current_idx + 1) / len(self.items)) * 100))
1142:             self.top_pct_lbl.setText(f"{self.current_idx + 1}/{len(self.items)} ({pct}%)")
1143: 
1144:     def _open_emoji_picker(self) -> None:
1145:         from PySide6.QtGui import QCursor
1146:         from PySide6.QtWidgets import QGridLayout, QMenu, QWidgetAction
1147:         import emojis as _emojis
1148: 
1149:         menu = QMenu(self)
1150:         box = QWidget()
1151:         grid = QGridLayout(box)
1152:         grid.setSpacing(4)
1153:         grid.setContentsMargins(8, 8, 8, 8)
1154:         quick = ["🔗", "🔥", "🙈", "🤭", "😈", "👀", "👄", "🥺", "🖤", "❤️‍🔥", "🗣️", "🐸", "🐍", "💦", "🍑", "👇", "😏", "🥵", "🤫", "🤣"]
1155:         all_e = quick + [e for e in _emojis.all_emojis() if e not in quick][:40]
1156:         for idx, em in enumerate(all_e):
1157:             b = QPushButton(em)
1158:             b.setFixedSize(34, 34)
1159:             b.setStyleSheet("QPushButton { font-size: 14pt; padding: 0; }")
1160:             b.clicked.connect(lambda _=False, ch=em: (self.txt_edit.insertPlainText(ch), menu.close()))
1161:             grid.addWidget(b, idx // 10, idx % 10)
1162:         act = QWidgetAction(menu)
1163:         act.setDefaultWidget(box)
1164:         menu.addAction(act)
1165:         menu.exec(QCursor.pos())
1166: 
1167:     def _export_all(self) -> None:
1168:         if not self.items:
1169:             QMessageBox.warning(self, "Fila vazia", "Monte a fila antes de exportar.")
1170:             return
1171:         out_dir = QFileDialog.getExistingDirectory(self, "Pasta de saída")
1172:         if not out_dir:
1173:             return
1174:         items_snapshot = list(self.items)
1175:         # Pré-aquece cache de emojis coloridos via Qt6 na thread principal antes de rodar o Worker
1176:         all_text = " ".join(b.text for it in items_snapshot for b in it.ensure_blocks())
1177:         core.prewarm_emojis(all_text)
1178:         total = len(items_snapshot)
1179:         clean = self.clean_cb.isChecked()
1180:         ac_cfg = self.anti_copy_ctrl.get_config()
1181:         self.btn_export.setEnabled(False)
1182:         self.prog.setMaximum(total)
1183:         self.prog.setValue(0)
1184:         self.fold_lbl.setText(f"⏳ Exportando 0/{total}…")
1185: 
1186:         for it in items_snapshot:
1187:             it.status = "Processando..."
1188:         self._refresh_queue()
1189: 
1190:         w: ui_common.Worker | None = None
1191: 
1192:         def run_all() -> int:
1193:             for idx, it in enumerate(items_snapshot, 1):
1194:                 dst = Path(out_dir) / f"reel_lote_{idx:03d}.mp4"
1195:                 batch_create.render_batch_item(it, dst, clean=clean)
1196:                 if ac_cfg.enabled:
1197:                     anti_copy.apply_anti_copy(dst, cfg=ac_cfg)
1198:                 it.status = "Pronto"
1199:                 if w is not None:
1200:                     w.signals.progress.emit(float(idx))
1201:             return total
1202: 
1203:         w = ui_common.Worker(run_all)
1204:         self._active_workers.append(w)
1205: 
1206:         def _cleanup() -> None:
1207:             if w in self._active_workers:
1208:                 self._active_workers.remove(w)
1209:             self.btn_export.setEnabled(True)
1210: 
1211:         def _prog(val: float) -> None:
1212:             done = int(val)
1213:             self.prog.setValue(done)
1214:             pct = int(round((done / max(1, total)) * 100))
1215:             self.top_pct_lbl.setText(f"{done}/{total} ({pct}%)")
1216:             self.fold_lbl.setText(f"⏳ Exportando {done}/{total}…")
1217:             self._refresh_queue()
1218: 
1219:         def _done(n: int) -> None:
1220:             _cleanup()
1221:             self.prog.setValue(n)
1222:             self.top_pct_lbl.setText(f"{n}/{n} (100%)")
1223:             self._refresh_queue()
1224:             self.fold_lbl.setText(f"✓ {n} vídeos exportados em {out_dir}")
1225:             QMessageBox.information(self, "Concluído", f"{n} vídeos gerados em:\n{out_dir}")
1226: 
1227:         def _fail(err: str) -> None:
1228:             _cleanup()
1229:             self.fold_lbl.setText("Erro ao exportar.")
1230:             QMessageBox.warning(self, "Erro na exportação", err)
1231: 
1232:         w.signals.progress.connect(_prog)
1233:         w.signals.done.connect(_done)
1234:         w.signals.failed.connect(_fail)
1235:         self.pool.start(w)
1236: 
1237:     def export_state(self, base: Path) -> dict:
1238:         """Serializa áudios, imagens, legendas e fila completa do Criar em Lote com caminhos relativos."""
1239:         import projeto as _proj
1240: 
1241:         serialized_items = []
1242:         for it in self.items:
1243:             blocks = [
1244:                 {
1245:                     "text": b.text,
1246:                     "offset_x": float(b.offset_x),
1247:                     "offset_y": float(b.offset_y),
1248:                     "font_scale": float(b.font_scale),
1249:                     "color": list(b.color),
1250:                 }
1251:                 for b in it.ensure_blocks()
1252:             ]
1253:             serialized_items.append({
1254:                 "audio": _proj._rel(it.audio, base),
1255:                 "image": _proj._rel(it.image, base),
1256:                 "caption": it.caption,
1257:                 "duration_mode": it.duration_mode,
1258:                 "fixed_duration": float(it.fixed_duration),
1259:                 "fit": it.fit,
1260:                 "kenburns": bool(it.kenburns),
1261:                 "photo_adj": asdict(it.photo_adj),
1262:                 "text_blocks": blocks,
1263:             })
1264:         return {
1265:             "profile_id": self.profile.id if self.profile else "",
1266:             "audios": [_proj._rel(a, base) for a in self.audios],
1267:             "images": [_proj._rel(i, base) for i in self.images],
1268:             "captions": list(self.captions),
1269:             "pair_mode": self.pair_mode.currentData(),
1270:             "items": serialized_items,
1271:         }
1272: 
1273:     def import_state(self, state: dict, base: Path) -> None:
1274:         """Restaura áudios, imagens, legendas e fila completa do Criar em Lote."""
1275:         import projeto as _proj
1276: 
1277:         if not isinstance(state, dict):
1278:             return
1279:         self.audios = [_proj._abs(a, base) for a in state.get("audios", []) if a]
1280:         self.images = [_proj._abs(i, base) for i in state.get("images", []) if i]
1281:         self.captions = [str(c) for c in state.get("captions", [])]
1282:         pm = state.get("pair_mode")
1283:         if pm:
1284:             idx = self.pair_mode.findData(pm)
1285:             if idx >= 0:
1286:                 self.pair_mode.setCurrentIndex(idx)
1287: 
1288:         loaded_items: list[batch_create.BatchItem] = []
1289:         adj_fields = set(photo_editor.PhotoAdjustments.__dataclass_fields__.keys())
1290:         for raw in state.get("items", []):
1291:             if not isinstance(raw, dict):
1292:                 continue
1293:             adj_raw = {k: v for k, v in (raw.get("photo_adj") or {}).items() if k in adj_fields}
1294:             adj = photo_editor.PhotoAdjustments(**adj_raw)
1295:             blocks = []
1296:             for b in raw.get("text_blocks", []):
1297:                 if not isinstance(b, dict):
1298:                     continue
1299:                 col = b.get("color", [255, 255, 255])
1300:                 blocks.append(batch_create.TextBlock(
1301:                     text=str(b.get("text", "")),
1302:                     offset_x=float(b.get("offset_x", 0.0)),
1303:                     offset_y=float(b.get("offset_y", -0.08)),
1304:                     font_scale=float(b.get("font_scale", 1.0)),
1305:                     color=(int(col[0]), int(col[1]), int(col[2])) if len(col) >= 3 else (255, 255, 255),
1306:                 ))
1307:             loaded_items.append(batch_create.BatchItem(
1308:                 audio=_proj._abs(raw.get("audio", ""), base),
1309:                 image=_proj._abs(raw.get("image", ""), base),
1310:                 caption=str(raw.get("caption", "")),
1311:                 duration_mode=str(raw.get("duration_mode", "audio")),
1312:                 fixed_duration=float(raw.get("fixed_duration", 5.0)),
1313:                 fit=str(raw.get("fit", "cover")),
1314:                 kenburns=bool(raw.get("kenburns", False)),
1315:                 photo_adj=adj,
1316:                 text_blocks=blocks,
1317:             ))
1318:         self.items = loaded_items
1319:         self._refresh_lists()
1320:         self._refresh_queue()
```

### Hotspot: Motor completo Anti-Cópia (`anti_copy.py`)
#### `anti_copy.py` (`L1–L653`)
```python
   1: """Motor Anti-Cópia (Uniquify) reutilizável para todas as ferramentas do Editor de Reels.
   2: 
   3: Aplica em um único passe FFmpeg + limpeza de metadados:
   4: 1. Variação sutil aleatória de HSL (matiz, saturação, luminosidade e contraste)
   5: 2. Espelhamento horizontal base (`hflip`)
   6: 3. Micro-cortes em silêncios aleatórios detectados via `silencedetect` (ou micro-cortes seguros se não houver silêncio)
   7: 4. Alternância aleatória de espelhamento (volta à posição original em janelas curtas e espelha novamente)
   8: 5. Sobreposição de marca leve translúcida na tela (PNG RGBA sem depender de `drawtext`/fontes)
   9: 6. Limpeza total de metadados (`-map_metadata -1`, `-map_chapters -1`, `+bitexact`, zeramento de header MP4 e ExifTool)
  10: """
  11: from __future__ import annotations
  12: 
  13: import os
  14: import random
  15: import re
  16: import shutil
  17: import struct
  18: import subprocess
  19: import tempfile
  20: import zlib
  21: from dataclasses import dataclass, field
  22: from pathlib import Path
  23: from typing import Callable
  24: 
  25: NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
  26: _SILENCE_START_RE = re.compile(r"silence_start:\s*([0-9]+(?:\.[0-9]+)?)")
  27: _SILENCE_END_RE = re.compile(r"silence_end:\s*([0-9]+(?:\.[0-9]+)?)")
  28: 
  29: 
  30: @dataclass
  31: class AntiCopyConfig:
  32:     enabled: bool = False
  33:     hsl_shift: bool = True
  34:     mirror_base: bool = True
  35:     random_unmirror_flips: bool = True
  36:     micro_cuts_silences: bool = True
  37:     light_overlay: bool = True
  38:     overlay_text: str = ""
  39:     overlay_opacity: float = 0.11  # 0.05..0.25 (marca bem leve na tela)
  40:     clean_metadata: bool = True
  41:     seed: int | None = None
  42: 
  43:     def to_dict(self) -> dict:
  44:         return {
  45:             "enabled": bool(self.enabled),
  46:             "hsl_shift": bool(self.hsl_shift),
  47:             "mirror_base": bool(self.mirror_base),
  48:             "random_unmirror_flips": bool(self.random_unmirror_flips),
  49:             "micro_cuts_silences": bool(self.micro_cuts_silences),
  50:             "light_overlay": bool(self.light_overlay),
  51:             "overlay_text": str(self.overlay_text or ""),
  52:             "overlay_opacity": float(self.overlay_opacity),
  53:             "clean_metadata": bool(self.clean_metadata),
  54:         }
  55: 
  56:     @classmethod
  57:     def from_dict(cls, data: dict | None) -> "AntiCopyConfig":
  58:         d = data or {}
  59:         try:
  60:             op = float(d.get("overlay_opacity", 0.11))
  61:         except Exception:
  62:             op = 0.11
  63:         return cls(
  64:             enabled=bool(d.get("enabled", False)),
  65:             hsl_shift=bool(d.get("hsl_shift", True)),
  66:             mirror_base=bool(d.get("mirror_base", True)),
  67:             random_unmirror_flips=bool(d.get("random_unmirror_flips", True)),
  68:             micro_cuts_silences=bool(d.get("micro_cuts_silences", True)),
  69:             light_overlay=bool(d.get("light_overlay", True)),
  70:             overlay_text=str(d.get("overlay_text", "") or ""),
  71:             overlay_opacity=max(0.04, min(0.28, op)),
  72:             clean_metadata=bool(d.get("clean_metadata", True)),
  73:         )
  74: 
  75: 
  76: @dataclass
  77: class AntiCopySegment:
  78:     start: float
  79:     end: float
  80:     flipped: bool
  81: 
  82: 
  83: @dataclass
  84: class AntiCopyPlan:
  85:     duration: float
  86:     has_audio: bool
  87:     hue_deg: float = 0.0
  88:     saturation: float = 1.0
  89:     brightness: float = 0.0
  90:     contrast: float = 1.0
  91:     segments: list[AntiCopySegment] = field(default_factory=list)
  92:     silences_found: int = 0
  93:     cuts_removed: list[tuple[float, float]] = field(default_factory=list)
  94:     flip_windows: list[tuple[float, float]] = field(default_factory=list)
  95:     overlay_seed: int = 0
  96: 
  97: 
  98: def parse_silencedetect_output(stderr_text: str, duration: float | None = None) -> list[tuple[float, float]]:
  99:     """Extrai intervalos `(inicio, fim)` de silêncio da saída do filtro FFmpeg `silencedetect`."""
 100:     intervals: list[tuple[float, float]] = []
 101:     cur_start: float | None = None
 102:     for line in (stderr_text or "").splitlines():
 103:         ms = _SILENCE_START_RE.search(line)
 104:         if ms:
 105:             cur_start = float(ms.group(1))
 106:             continue
 107:         me = _SILENCE_END_RE.search(line)
 108:         if me:
 109:             end_t = float(me.group(1))
 110:             start_t = cur_start if cur_start is not None else max(0.0, end_t - 0.2)
 111:             if end_t > start_t + 0.02:
 112:                 intervals.append((start_t, end_t))
 113:             cur_start = None
 114:     if cur_start is not None and duration and duration > cur_start + 0.05:
 115:         intervals.append((cur_start, float(duration)))
 116:     return intervals
 117: 
 118: 
 119: def detect_silences(
 120:     video_path: str | Path,
 121:     *,
 122:     duration: float | None = None,
 123:     ffmpeg_bin: str = "ffmpeg",
 124:     noise_db: float = -32.0,
 125:     min_duration: float = 0.16,
 126: ) -> list[tuple[float, float]]:
 127:     """Executa `ffmpeg silencedetect` rápido para localizar pausas/silêncios no áudio."""
 128:     cmd = [
 129:         ffmpeg_bin,
 130:         "-v", "info",
 131:         "-i", str(video_path),
 132:         "-vn",
 133:         "-af", f"silencedetect=noise={noise_db:.1f}dB:d={min_duration:.2f}",
 134:         "-f", "null",
 135:         "-",
 136:     ]
 137:     try:
 138:         res = subprocess.run(
 139:             cmd,
 140:             capture_output=True,
 141:             text=True,
 142:             encoding="utf-8",
 143:             errors="ignore",
 144:             creationflags=NO_WINDOW,
 145:             timeout=30,
 146:         )
 147:         return parse_silencedetect_output(res.stderr or "", duration=duration)
 148:     except Exception:
 149:         return []
 150: 
 151: 
 152: def _choose_signed(rng: random.Random, lo: float, hi: float) -> float:
 153:     val = rng.uniform(lo, hi)
 154:     return val if rng.random() >= 0.5 else -val
 155: 
 156: 
 157: def _subtract_cuts(duration: float, cuts: list[tuple[float, float]]) -> list[tuple[float, float]]:
 158:     """Retorna os intervalos mantidos após remover `cuts` de `[0, duration]`."""
 159:     clean_cuts = sorted(
 160:         (max(0.0, s), min(duration, e))
 161:         for s, e in cuts
 162:         if e > s + 0.02
 163:     )
 164:     merged: list[tuple[float, float]] = []
 165:     for s, e in clean_cuts:
 166:         if merged and s <= merged[-1][1] + 0.02:
 167:             merged[-1] = (merged[-1][0], max(merged[-1][1], e))
 168:         else:
 169:             merged.append((s, e))
 170: 
 171:     kept: list[tuple[float, float]] = []
 172:     cursor = 0.0
 173:     for cs, ce in merged:
 174:         if cs - cursor >= 0.05:
 175:             kept.append((cursor, cs))
 176:         cursor = max(cursor, ce)
 177:     if duration - cursor >= 0.05:
 178:         kept.append((cursor, duration))
 179:     if not kept and duration > 0.05:
 180:         kept.append((0.0, duration))
 181:     return kept
 182: 
 183: 
 184: def _apply_flip_windows(
 185:     kept: list[tuple[float, float]],
 186:     base_flipped: bool,
 187:     windows: list[tuple[float, float]],
 188: ) -> list[AntiCopySegment]:
 189:     """Subdivide `kept` nas fronteiras de `windows`, invertendo `flipped` dentro de cada janela."""
 190:     segs: list[AntiCopySegment] = []
 191:     for s, e in kept:
 192:         pts = [s, e]
 193:         for ws, we in windows:
 194:             if s < ws < e:
 195:                 pts.append(ws)
 196:             if s < we < e:
 197:                 pts.append(we)
 198:         pts = sorted(set(round(p, 4) for p in pts))
 199:         for a, b in zip(pts, pts[1:]):
 200:             if b - a < 0.04:
 201:                 continue
 202:             mid = (a + b) * 0.5
 203:             in_win = any(ws <= mid <= we for ws, we in windows)
 204:             flipped = (not base_flipped) if in_win else base_flipped
 205:             if segs and segs[-1].flipped == flipped and abs(segs[-1].end - a) < 0.002:
 206:                 segs[-1].end = b
 207:             else:
 208:                 segs.append(AntiCopySegment(start=a, end=b, flipped=flipped))
 209:     if not segs and kept:
 210:         segs.append(AntiCopySegment(start=kept[0][0], end=kept[-1][1], flipped=base_flipped))
 211:     return segs
 212: 
 213: 
 214: def build_anti_copy_plan(
 215:     duration: float,
 216:     *,
 217:     has_audio: bool = True,
 218:     silences: list[tuple[float, float]] | None = None,
 219:     cfg: AntiCopyConfig | None = None,
 220:     rng: random.Random | None = None,
 221: ) -> AntiCopyPlan:
 222:     """Planeja todas as variações Anti-Cópia para um vídeo específico."""
 223:     c = cfg or AntiCopyConfig(enabled=True)
 224:     r = rng or (random.Random(c.seed) if c.seed is not None else random.Random())
 225:     dur = max(0.2, float(duration or 0.2))
 226: 
 227:     # 1) HSL sutil (sempre diferente de neutro quando ativado)
 228:     if c.hsl_shift:
 229:         hue_deg = round(_choose_signed(r, 2.0, 6.5), 2)
 230:         saturation = round(1.0 + _choose_signed(r, 0.03, 0.08), 3)
 231:         brightness = round(_choose_signed(r, 0.01, 0.03), 3)
 232:         contrast = round(1.0 + _choose_signed(r, 0.015, 0.045), 3)
 233:     else:
 234:         hue_deg, saturation, brightness, contrast = 0.0, 1.0, 0.0, 1.0
 235: 
 236:     # 2) Micro-cortes em silêncios aleatórios (preserva primeiros 0.45s e últimos 0.45s)
 237:     sil_list = list(silences or [])
 238:     cuts_removed: list[tuple[float, float]] = []
 239:     if c.micro_cuts_silences and dur >= 2.2:
 240:         safe_lo = min(0.45, dur * 0.15)
 241:         safe_hi = max(safe_lo + 0.5, dur - 0.45)
 242: 
 243:         usable_silences = [
 244:             (max(safe_lo, s), min(safe_hi, e))
 245:             for s, e in sil_list
 246:             if min(safe_hi, e) - max(safe_lo, s) >= 0.14
 247:         ]
 248:         max_total_cut = min(1.2, dur * 0.12)
 249:         total_cut = 0.0
 250: 
 251:         if usable_silences:
 252:             r.shuffle(usable_silences)
 253:             target_n = min(len(usable_silences), r.randint(1, min(4, len(usable_silences))))
 254:             for s, e in sorted(usable_silences[:target_n]):
 255:                 span = e - s
 256:                 cut_len = min(span * r.uniform(0.42, 0.68), 0.28, max_total_cut - total_cut)
 257:                 if cut_len < 0.07:
 258:                     continue
 259:                 margin = max(0.0, (span - cut_len) * 0.5)
 260:                 cs = round(s + margin, 4)
 261:                 ce = round(cs + cut_len, 4)
 262:                 cuts_removed.append((cs, ce))
 263:                 total_cut += cut_len
 264:         else:
 265:             # Fallback quando não há silêncio (ex.: música contínua ou vídeo mudo):
 266:             # 1 a 3 micro-cortes imperceptíveis de 0.07s a 0.13s em pontos aleatórios seguros
 267:             n_cuts = 1 if dur < 5.0 else r.randint(2, 3)
 268:             slot = (safe_hi - safe_lo) / (n_cuts + 1)
 269:             for idx in range(1, n_cuts + 1):
 270:                 center = safe_lo + slot * idx + r.uniform(-slot * 0.22, slot * 0.22)
 271:                 cut_len = round(r.uniform(0.07, 0.13), 4)
 272:                 if total_cut + cut_len > max_total_cut:
 273:                     break
 274:                 cs = round(max(safe_lo, center - cut_len * 0.5), 4)
 275:                 ce = round(min(safe_hi, cs + cut_len), 4)
 276:                 if ce - cs >= 0.06:
 277:                     cuts_removed.append((cs, ce))
 278:                     total_cut += ce - cs
 279: 
 280:     kept = _subtract_cuts(dur, cuts_removed)
 281: 
 282:     # 3) Espelhamento base + janelas aleatórias de retorno à posição original e espelhamento novamente
 283:     flip_windows: list[tuple[float, float]] = []
 284:     if c.random_unmirror_flips and dur >= 2.0:
 285:         n_wins = 1 if dur < 6.0 else (2 if dur < 14.0 else r.randint(2, 3))
 286:         win_lo = min(0.55, dur * 0.18)
 287:         win_hi = max(win_lo + 0.6, dur - 0.55)
 288:         span_total = max(0.6, win_hi - win_lo)
 289:         step = span_total / n_wins
 290:         for i in range(n_wins):
 291:             zone_start = win_lo + i * step
 292:             zone_end = min(win_hi, zone_start + step)
 293:             zone_span = zone_end - zone_start
 294:             if zone_span < 0.45:
 295:                 continue
 296:             w_dur = min(zone_span * 0.55, r.uniform(0.45, 1.25))
 297:             w_dur = max(0.35, w_dur)
 298:             ws = round(r.uniform(zone_start + 0.05, max(zone_start + 0.06, zone_end - w_dur - 0.05)), 4)
 299:             we = round(min(zone_end, ws + w_dur), 4)
 300:             if we - ws >= 0.30:
 301:                 flip_windows.append((ws, we))
 302: 
 303:     segments = _apply_flip_windows(kept, base_flipped=bool(c.mirror_base), windows=flip_windows)
 304: 
 305:     return AntiCopyPlan(
 306:         duration=dur,
 307:         has_audio=bool(has_audio),
 308:         hue_deg=hue_deg,
 309:         saturation=saturation,
 310:         brightness=brightness,
 311:         contrast=contrast,
 312:         segments=segments,
 313:         silences_found=len(sil_list),
 314:         cuts_removed=cuts_removed,
 315:         flip_windows=flip_windows,
 316:         overlay_seed=r.randint(1, 999_999),
 317:     )
 318: 
 319: 
 320: def _write_pure_png_rgba(path: Path, width: int, height: int, rgba_rows: list[bytes]) -> None:
 321:     """Escreve um PNG RGBA válido em Python puro (fallback quando Pillow não está disponível)."""
 322:     def _chunk(tag: bytes, data: bytes) -> bytes:
 323:         crc = zlib.crc32(tag + data) & 0xFFFFFFFF
 324:         return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)
 325: 
 326:     raw = b"".join(b"\x00" + row for row in rgba_rows)
 327:     ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
 328:     png_bytes = (
 329:         b"\x89PNG\r\n\x1a\n"
 330:         + _chunk(b"IHDR", ihdr)
 331:         + _chunk(b"IDAT", zlib.compress(raw, level=6))
 332:         + _chunk(b"IEND", b"")
 333:     )
 334:     tmp = path.with_suffix(path.suffix + ".tmp")
 335:     tmp.write_bytes(png_bytes)
 336:     os.replace(tmp, path)
 337: 
 338: 
 339: def build_overlay_png(
 340:     out_path: str | Path,
 341:     width: int,
 342:     height: int,
 343:     *,
 344:     text: str = "",
 345:     opacity: float = 0.11,
 346:     seed: int | None = None,
 347: ) -> Path:
 348:     """Gera PNG RGBA translúcido com marca leve + micro-textura para sobreposição Anti-Cópia."""
 349:     dst = Path(out_path)
 350:     dst.parent.mkdir(parents=True, exist_ok=True)
 351:     w = max(64, int(width))
 352:     h = max(64, int(height))
 353:     op = max(0.04, min(0.28, float(opacity)))
 354:     alpha_main = max(10, min(72, int(round(255 * op))))
 355:     alpha_soft = max(6, int(round(alpha_main * 0.55)))
 356:     r = random.Random(seed) if seed is not None else random.Random()
 357: 
 358:     try:
 359:         from PIL import Image, ImageDraw, ImageFont
 360: 
 361:         img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
 362:         draw = ImageDraw.Draw(img)
 363: 
 364:         # 1) Moldura/vinheta geométrica ultraleve + traços diagonais translúcidos (altera pHash sem poluir)
 365:         pad = max(14, int(min(w, h) * 0.025))
 366:         corner = max(24, int(min(w, h) * 0.055))
 367:         line_col = (255, 255, 255, alpha_soft)
 368:         # Cantos sutis de enquadramento
 369:         draw.line([(pad, pad + corner), (pad, pad), (pad + corner, pad)], fill=line_col, width=2)
 370:         draw.line([(w - pad - corner, pad), (w - pad, pad), (w - pad, pad + corner)], fill=line_col, width=2)
 371:         draw.line([(pad, h - pad - corner), (pad, h - pad), (pad + corner, h - pad)], fill=line_col, width=2)
 372:         draw.line([(w - pad - corner, h - pad), (w - pad, h - pad), (w - pad, h - pad - corner)], fill=line_col, width=2)
 373: 
 374:         # Micro-partículas / pontos de grão translúcidos únicos por vídeo
 375:         n_dots = 28
 376:         for _ in range(n_dots):
 377:             dx = r.randint(pad, max(pad + 1, w - pad))
 378:             dy = r.randint(pad, max(pad + 1, h - pad))
 379:             rad = r.randint(1, 3)
 380:             tone = 255 if r.random() >= 0.4 else 0
 381:             draw.ellipse((dx - rad, dy - rad, dx + rad, dy + rad), fill=(tone, tone, tone, alpha_soft))
 382: 
 383:         # 2) Marca textual leve opcional (ou selo minimalista) em área segura longe dos botões do Reels
 384:         label = (text or "").strip()
 385:         if label:
 386:             font_sz = max(18, int(w * 0.032))
 387:             font = None
 388:             for cand in (
 389:                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
 390:                 "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
 391:                 "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
 392:                 "C:/Windows/Fonts/arialbd.ttf",
 393:             ):
 394:                 if Path(cand).exists():
 395:                     try:
 396:                         font = ImageFont.truetype(cand, font_sz)
 397:                         break
 398:                     except Exception:
 399:                         pass
 400:             if font is None:
 401:                 font = ImageFont.load_default()
 402: 
 403:             bbox = draw.textbbox((0, 0), label, font=font)
 404:             tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
 405:             # Posição aleatória em zona segura (superior ou inferior-esquerda, nunca nos botões direitos do IG)
 406:             tx = r.randint(int(w * 0.07), max(int(w * 0.08), int(w * 0.58 - tw)))
 407:             ty = r.choice([
 408:                 r.randint(int(h * 0.06), int(h * 0.14)),
 409:                 r.randint(int(h * 0.72), max(int(h * 0.73), int(h * 0.80 - th))),
 410:             ])
 411:             draw.text((tx + 1, ty + 1), label, font=font, fill=(0, 0, 0, alpha_soft))
 412:             draw.text((tx, ty), label, font=font, fill=(255, 255, 255, alpha_main))
 413: 
 414:         tmp = dst.with_suffix(dst.suffix + ".tmp")
 415:         img.save(str(tmp), format="PNG")
 416:         os.replace(tmp, dst)
 417:         return dst
 418:     except Exception:
 419:         # Fallback puro em Python (sem Pillow): PNG RGBA com cantos/grade sutil translúcida
 420:         empty_row = b"\x00\x00\x00\x00" * w
 421:         rows = [bytearray(empty_row) for _ in range(h)]
 422:         pad = max(8, min(w, h) // 32)
 423:         dot_px = bytes((255, 255, 255, alpha_soft))
 424:         # Linha horizontal leve no topo e base (1px translúcido)
 425:         for x in range(pad, max(pad + 1, w - pad), 4):
 426:             off = x * 4
 427:             rows[pad][off : off + 4] = dot_px
 428:             rows[h - pad - 1][off : off + 4] = dot_px
 429:         # Pontos aleatórios sutis
 430:         for _ in range(24):
 431:             dx = r.randint(0, w - 1)
 432:             dy = r.randint(0, h - 1)
 433:             off = dx * 4
 434:             rows[dy][off : off + 4] = bytes((255, 255, 255, alpha_main))
 435:         _write_pure_png_rgba(dst, w, h, [bytes(row) for row in rows])
 436:         return dst
 437: 
 438: 
 439: def build_anti_copy_ffmpeg_cmd(
 440:     in_path: str | Path,
 441:     out_path: str | Path,
 442:     plan: AntiCopyPlan,
 443:     *,
 444:     width: int,
 445:     height: int,
 446:     fps: float = 30.0,
 447:     overlay_png: str | Path | None = None,
 448:     cfg: AntiCopyConfig | None = None,
 449:     ffmpeg_bin: str = "ffmpeg",
 450:     encode_args: list[str] | None = None,
 451: ) -> list[str]:
 452:     """Monta comando FFmpeg completo de 1 passe para aplicar o `AntiCopyPlan`."""
 453:     c = cfg or AntiCopyConfig(enabled=True)
 454:     fps_val = max(1.0, float(fps or 30.0))
 455:     segs = plan.segments or [AntiCopySegment(start=0.0, end=max(0.2, plan.duration), flipped=bool(c.mirror_base))]
 456: 
 457:     inputs = ["-i", str(in_path)]
 458:     if overlay_png is not None:
 459:         inputs += ["-loop", "1", "-i", str(overlay_png)]
 460: 
 461:     fc_parts: list[str] = []
 462:     concat_inputs: list[str] = []
 463: 
 464:     for idx, seg in enumerate(segs):
 465:         v_chain = [
 466:             f"trim=start={seg.start:.4f}:end={seg.end:.4f}",
 467:             "setpts=PTS-STARTPTS",
 468:             f"fps={fps_val:.3f}",
 469:         ]
 470:         if seg.flipped:
 471:             v_chain.append("hflip")
 472:         fc_parts.append(f"[0:v]{','.join(v_chain)}[v{idx}]")
 473:         concat_inputs.append(f"[v{idx}]")
 474:         if plan.has_audio:
 475:             fc_parts.append(
 476:                 f"[0:a]atrim=start={seg.start:.4f}:end={seg.end:.4f},asetpts=PTS-STARTPTS[a{idx}]"
 477:             )
 478:             concat_inputs.append(f"[a{idx}]")
 479: 
 480:     if len(segs) == 1:
 481:         v_cur = "[v0]"
 482:         a_out = "[a0]" if plan.has_audio else None
 483:     else:
 484:         if plan.has_audio:
 485:             fc_parts.append(f"{''.join(concat_inputs)}concat=n={len(segs)}:v=1:a=1[vcat][aout]")
 486:             a_out = "[aout]"
 487:         else:
 488:             fc_parts.append(f"{''.join(concat_inputs)}concat=n={len(segs)}:v=1:a=0[vcat]")
 489:             a_out = None
 490:         v_cur = "[vcat]"
 491: 
 492:     # Aplica variação sutil de HSL (hue + saturation + brightness + contrast)
 493:     if c.hsl_shift and (
 494:         abs(plan.hue_deg) > 0.01
 495:         or abs(plan.saturation - 1.0) > 0.001
 496:         or abs(plan.brightness) > 0.001
 497:         or abs(plan.contrast - 1.0) > 0.001
 498:     ):
 499:         fc_parts.append(
 500:             f"{v_cur}hue=h={plan.hue_deg:.2f}:s={plan.saturation:.3f},"
 501:             f"eq=brightness={plan.brightness:.3f}:contrast={plan.contrast:.3f}[vhsl]"
 502:         )
 503:         v_cur = "[vhsl]"
 504: 
 505:     # Sobreposição de marca leve na tela + garante CFR limpo pós-concat (evita erro no h264_qsv)
 506:     fps_clean = round(max(15.0, min(60.0, fps_val)), 3)
 507:     if overlay_png is not None:
 508:         fc_parts.append(f"[1:v]scale={int(width)}:{int(height)},format=rgba[ov]")
 509:         fc_parts.append(f"{v_cur}[ov]overlay=0:0:shortest=1:format=auto,fps={fps_clean:.3f},setsar=1,format=yuv420p[vout]")
 510:     else:
 511:         fc_parts.append(f"{v_cur}fps={fps_clean:.3f},setsar=1,format=yuv420p[vout]")
 512: 
 513:     enc = list(encode_args) if encode_args is not None else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
 514: 
 515:     cmd = [
 516:         ffmpeg_bin,
 517:         "-y",
 518:         "-v", "error",
 519:         *inputs,
 520:         "-filter_complex", ";".join(fc_parts),
 521:         "-map", "[vout]",
 522:         "-r", f"{fps_clean:.3f}",
 523:     ]
 524:     if a_out is not None:
 525:         cmd += ["-map", a_out, "-c:a", "aac", "-b:a", "192k"]
 526:     cmd += enc
 527:     if c.clean_metadata:
 528:         if "-map_metadata" not in cmd:
 529:             cmd += ["-map_metadata", "-1"]
 530:         if "-map_chapters" not in cmd:
 531:             cmd += ["-map_chapters", "-1"]
 532:         cmd += ["-fflags", "+bitexact"]
 533:     cmd.append(str(out_path))
 534:     return cmd
 535: 
 536: 
 537: def apply_anti_copy(
 538:     in_path: str | Path,
 539:     out_path: str | Path | None = None,
 540:     *,
 541:     cfg: AntiCopyConfig | None = None,
 542:     progress_cb: Callable[[str], None] | None = None,
 543:     cancel_cb: Callable[[], bool] | None = None,
 544: ) -> tuple[Path, AntiCopyPlan]:
 545:     """Aplica o pipeline Anti-Cópia completo em `in_path`, salvando atomicamente em `out_path` (ou in-place)."""
 546:     import core
 547: 
 548:     c = cfg or AntiCopyConfig(enabled=True)
 549:     src = Path(in_path)
 550:     if not src.exists():
 551:         raise FileNotFoundError(f"Vídeo não encontrado para Anti-Cópia: {src}")
 552: 
 553:     dst = Path(out_path) if out_path is not None else src
 554:     dst.parent.mkdir(parents=True, exist_ok=True)
 555: 
 556:     info = core.probe(src)
 557:     ffmpeg_bin = core.FFMPEG
 558:     enc_args = core.encode_args(clean=bool(c.clean_metadata))
 559:     fps_safe = core.sanitize_fps(info.fps) if hasattr(core, "sanitize_fps") else max(15.0, min(60.0, float(info.fps or 30.0)))
 560: 
 561:     if cancel_cb and cancel_cb():
 562:         raise core.Cancelled()
 563: 
 564:     silences: list[tuple[float, float]] = []
 565:     if c.micro_cuts_silences and info.has_audio and info.duration >= 2.2:
 566:         if progress_cb:
 567:             progress_cb("Anti-Cópia: detectando silêncios…")
 568:         silences = detect_silences(src, duration=info.duration, ffmpeg_bin=ffmpeg_bin)
 569: 
 570:     plan = build_anti_copy_plan(
 571:         info.duration,
 572:         has_audio=info.has_audio,
 573:         silences=silences,
 574:         cfg=c,
 575:     )
 576: 
 577:     if cancel_cb and cancel_cb():
 578:         raise core.Cancelled()
 579: 
 580:     tmp_dir = Path(tempfile.mkdtemp(prefix="anticopy_"))
 581:     tmp_out = dst.parent / f"{dst.stem}.anticopy_tmp{dst.suffix or '.mp4'}"
 582:     try:
 583:         overlay_png: Path | None = None
 584:         if c.light_overlay:
 585:             overlay_png = build_overlay_png(
 586:                 tmp_dir / "overlay.png",
 587:                 info.width,
 588:                 info.height,
 589:                 text=c.overlay_text,
 590:                 opacity=c.overlay_opacity,
 591:                 seed=plan.overlay_seed,
 592:             )
 593: 
 594:         if progress_cb:
 595:             progress_cb(
 596:                 f"Anti-Cópia: HSL ({plan.hue_deg:+.1f}°) • "
 597:                 f"{len(plan.cuts_removed)} micro-corte(s) • "
 598:                 f"{len(plan.flip_windows)} troca(s) de espelho…"
 599:             )
 600: 
 601:         def _run_enc(cur_enc_args: list[str]) -> tuple[int, str]:
 602:             cmd = build_anti_copy_ffmpeg_cmd(
 603:                 src,
 604:                 tmp_out,
 605:                 plan,
 606:                 width=info.width,
 607:                 height=info.height,
 608:                 fps=fps_safe,
 609:                 overlay_png=overlay_png,
 610:                 cfg=c,
 611:                 ffmpeg_bin=ffmpeg_bin,
 612:                 encode_args=cur_enc_args,
 613:             )
 614:             proc = subprocess.Popen(
 615:                 cmd,
 616:                 stdout=subprocess.PIPE,
 617:                 stderr=subprocess.PIPE,
 618:                 text=True,
 619:                 encoding="utf-8",
 620:                 errors="ignore",
 621:                 creationflags=NO_WINDOW,
 622:             )
 623:             while proc.poll() is None:
 624:                 if cancel_cb and cancel_cb():
 625:                     proc.kill()
 626:                     proc.wait()
 627:                     raise core.Cancelled()
 628:                 try:
 629:                     proc.wait(timeout=0.2)
 630:                 except subprocess.TimeoutExpired:
 631:                     continue
 632:             return int(proc.returncode or 0), (proc.stderr.read() if proc.stderr else "")
 633: 
 634:         rc, stderr_txt = _run_enc(enc_args)
 635:         if (rc != 0 or not tmp_out.exists()) and hasattr(core, "is_hw_encoder") and core.is_hw_encoder(enc_args):
 636:             # Fallback automático de hardware (ex.: h264_qsv) para software (libx264/libopenh264/mpeg4)
 637:             rc, stderr_txt = _run_enc(core.sw_encode_args(clean=bool(c.clean_metadata)))
 638: 
 639:         if rc != 0 or not tmp_out.exists():
 640:             raise RuntimeError(stderr_txt.strip() or "Falha ao aplicar filtro Anti-Cópia no FFmpeg.")
 641: 
 642:         if c.clean_metadata:
 643:             core.exiftool_clean(tmp_out)
 644: 
 645:         os.replace(tmp_out, dst)
 646:         return dst, plan
 647:     finally:
 648:         if tmp_out.exists():
 649:             try:
 650:                 tmp_out.unlink()
 651:             except OSError:
 652:                 pass
 653:         shutil.rmtree(tmp_dir, ignore_errors=True)
```

### Hotspot: Componente UI compartilhado Anti-Cópia (`anti_copy_ui.py`)
#### `anti_copy_ui.py` (`L1–L379`)
```python
   1: """Componente PySide6 reutilizável para o botão 🛡 Anti-Cópia em todas as ferramentas.
   2: 
   3: Mantém configuração compartilhada e sincronizada entre:
   4: - Trocar Foto (`app.py`)
   5: - Criar em Lote (`batch_ui.py`)
   6: - Separador de Cena (`scene_splitter_ui.py`)
   7: - Trocar Vídeo (`swap_video_ui.py`)
   8: 
   9: Também oferece execução avulsa em lote sobre vídeos `.mp4` já prontos via diálogo `⚙`.
  10: """
  11: from __future__ import annotations
  12: 
  13: import json
  14: import os
  15: from pathlib import Path
  16: 
  17: from PySide6.QtCore import QObject, Qt, QThreadPool, Signal
  18: from PySide6.QtWidgets import (
  19:     QCheckBox,
  20:     QDialog,
  21:     QFileDialog,
  22:     QHBoxLayout,
  23:     QLabel,
  24:     QLineEdit,
  25:     QMessageBox,
  26:     QProgressBar,
  27:     QPushButton,
  28:     QSlider,
  29:     QVBoxLayout,
  30:     QWidget,
  31: )
  32: 
  33: import anti_copy
  34: import ui_common
  35: 
  36: RAIZ = Path(__file__).resolve().parent
  37: CONFIG_FILE = RAIZ / "anti_copy_config.json"
  38: 
  39: 
  40: class _AntiCopyStore(QObject):
  41:     changed = Signal()
  42: 
  43:     def __init__(self) -> None:
  44:         super().__init__()
  45:         self._cfg = self._load()
  46: 
  47:     def _load(self) -> anti_copy.AntiCopyConfig:
  48:         if not CONFIG_FILE.exists():
  49:             return anti_copy.AntiCopyConfig(enabled=False)
  50:         try:
  51:             data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
  52:             if isinstance(data, dict):
  53:                 return anti_copy.AntiCopyConfig.from_dict(data)
  54:         except Exception:
  55:             pass
  56:         return anti_copy.AntiCopyConfig(enabled=False)
  57: 
  58:     def _save(self) -> None:
  59:         try:
  60:             tmp = CONFIG_FILE.with_suffix(".json.tmp")
  61:             tmp.write_text(
  62:                 json.dumps(self._cfg.to_dict(), ensure_ascii=False, indent=2),
  63:                 encoding="utf-8",
  64:             )
  65:             os.replace(tmp, CONFIG_FILE)
  66:         except OSError:
  67:             pass
  68: 
  69:     def get(self) -> anti_copy.AntiCopyConfig:
  70:         return anti_copy.AntiCopyConfig.from_dict(self._cfg.to_dict())
  71: 
  72:     def update(self, cfg: anti_copy.AntiCopyConfig) -> None:
  73:         self._cfg = anti_copy.AntiCopyConfig.from_dict(cfg.to_dict())
  74:         self._save()
  75:         self.changed.emit()
  76: 
  77:     def set_enabled(self, enabled: bool) -> None:
  78:         self._cfg.enabled = bool(enabled)
  79:         self._save()
  80:         self.changed.emit()
  81: 
  82: 
  83: _STORE: _AntiCopyStore | None = None
  84: 
  85: 
  86: def get_store() -> _AntiCopyStore:
  87:     global _STORE
  88:     if _STORE is None:
  89:         _STORE = _AntiCopyStore()
  90:     return _STORE
  91: 
  92: 
  93: class AntiCopyDialog(QDialog):
  94:     """Diálogo de configuração detalhada do Anti-Cópia + execução avulsa em vídeos prontos."""
  95: 
  96:     def __init__(self, parent: QWidget | None = None) -> None:
  97:         super().__init__(parent)
  98:         self.setWindowTitle("🛡 Modo Anti-Cópia (Uniquify)")
  99:         self.setMinimumWidth(440)
 100:         self.setStyleSheet(
 101:             "QDialog { background: #0B0E14; color: #E2E8F0; }"
 102:             "QLabel { color: #CBD5E1; }"
 103:             "QCheckBox { color: #E2E8F0; spacing: 8px; padding: 3px 0; }"
 104:         )
 105:         self.pool = QThreadPool.globalInstance()
 106:         self._active_workers: list[ui_common.Worker] = []
 107:         self._cancelled = False
 108:         self._build_ui()
 109:         self._load_from_store()
 110: 
 111:     def _build_ui(self) -> None:
 112:         lay = QVBoxLayout(self)
 113:         lay.setContentsMargins(16, 16, 16, 16)
 114:         lay.setSpacing(10)
 115: 
 116:         hdr = QLabel("Proteção Anti-Cópia aplicada na exportação de todas as ferramentas:")
 117:         hdr.setStyleSheet("font-weight: 700; font-size: 10pt; color: #F8FAFC;")
 118:         hdr.setWordWrap(True)
 119:         lay.addWidget(hdr)
 120: 
 121:         self.cb_enabled = QCheckBox("Ativar Anti-Cópia automaticamente ao exportar")
 122:         self.cb_enabled.setStyleSheet("font-weight: 700; color: #34D399;")
 123:         lay.addWidget(self.cb_enabled)
 124: 
 125:         self.cb_hsl = QCheckBox("Alterar HSL aleatoriamente (matiz, saturação, brilho e contraste)")
 126:         self.cb_mirror = QCheckBox("Espelhar vídeo horizontalmente")
 127:         self.cb_flips = QCheckBox("Em momentos aleatórios voltar à posição original e espelhar novamente")
 128:         self.cb_cuts = QCheckBox("Fazer micro-cortes em silêncios aleatórios do vídeo")
 129:         self.cb_overlay = QCheckBox("Colocar sobreposição de marca leve translúcida na tela")
 130:         self.cb_meta = QCheckBox("Limpar metadados (FFmpeg + header MP4 + ExifTool)")
 131: 
 132:         for cb in (
 133:             self.cb_hsl,
 134:             self.cb_mirror,
 135:             self.cb_flips,
 136:             self.cb_cuts,
 137:             self.cb_overlay,
 138:             self.cb_meta,
 139:         ):
 140:             lay.addWidget(cb)
 141: 
 142:         ov_row = QHBoxLayout()
 143:         ov_row.addWidget(QLabel("Texto da marca leve (opcional):"))
 144:         self.overlay_edit = QLineEdit()
 145:         self.overlay_edit.setPlaceholderText("Ex.: @modelo (vazio = marca geométrica sutil)")
 146:         ov_row.addWidget(self.overlay_edit, 1)
 147:         lay.addLayout(ov_row)
 148: 
 149:         op_row = QHBoxLayout()
 150:         op_row.addWidget(QLabel("Opacidade da marca:"))
 151:         self.op_slider = QSlider(Qt.Orientation.Horizontal)
 152:         self.op_slider.setRange(5, 25)
 153:         self.op_slider.setValue(11)
 154:         self.op_lbl = QLabel("11%")
 155:         self.op_lbl.setFixedWidth(38)
 156:         self.op_slider.valueChanged.connect(lambda v: self.op_lbl.setText(f"{v}%"))
 157:         op_row.addWidget(self.op_slider, 1)
 158:         op_row.addWidget(self.op_lbl)
 159:         lay.addLayout(op_row)
 160: 
 161:         # Ação direta para processar vídeos já exportados
 162:         sep = QLabel("Ou aplique o Anti-Cópia diretamente em vídeos prontos (.mp4):")
 163:         sep.setStyleSheet("color: #94A3B8; font-size: 8.6pt; padding-top: 6px;")
 164:         lay.addWidget(sep)
 165: 
 166:         run_row = QHBoxLayout()
 167:         self.btn_run_now = QPushButton("⚡ Aplicar em vídeos prontos agora…")
 168:         self.btn_run_now.clicked.connect(self._run_standalone_batch)
 169:         self.btn_cancel_now = QPushButton("Cancelar")
 170:         self.btn_cancel_now.setEnabled(False)
 171:         self.btn_cancel_now.clicked.connect(self._cancel_standalone)
 172:         run_row.addWidget(self.btn_run_now, 1)
 173:         run_row.addWidget(self.btn_cancel_now)
 174:         lay.addLayout(run_row)
 175: 
 176:         self.prog = QProgressBar()
 177:         self.prog.setVisible(False)
 178:         lay.addWidget(self.prog)
 179: 
 180:         self.status_lbl = QLabel("")
 181:         self.status_lbl.setStyleSheet("color: #93C5FD; font-size: 8.5pt;")
 182:         self.status_lbl.setWordWrap(True)
 183:         lay.addWidget(self.status_lbl)
 184: 
 185:         btns = QHBoxLayout()
 186:         btns.addStretch(1)
 187:         b_close = QPushButton("Fechar")
 188:         b_close.clicked.connect(self.reject)
 189:         b_save = QPushButton("Salvar")
 190:         b_save.setObjectName("primary")
 191:         b_save.clicked.connect(self._save_and_close)
 192:         btns.addWidget(b_close)
 193:         btns.addWidget(b_save)
 194:         lay.addLayout(btns)
 195: 
 196:     def _load_from_store(self) -> None:
 197:         cfg = get_store().get()
 198:         self.cb_enabled.setChecked(cfg.enabled)
 199:         self.cb_hsl.setChecked(cfg.hsl_shift)
 200:         self.cb_mirror.setChecked(cfg.mirror_base)
 201:         self.cb_flips.setChecked(cfg.random_unmirror_flips)
 202:         self.cb_cuts.setChecked(cfg.micro_cuts_silences)
 203:         self.cb_overlay.setChecked(cfg.light_overlay)
 204:         self.cb_meta.setChecked(cfg.clean_metadata)
 205:         self.overlay_edit.setText(cfg.overlay_text)
 206:         pct = max(5, min(25, int(round(cfg.overlay_opacity * 100))))
 207:         self.op_slider.setValue(pct)
 208:         self.op_lbl.setText(f"{pct}%")
 209: 
 210:     def _collect_cfg(self, force_enabled: bool | None = None) -> anti_copy.AntiCopyConfig:
 211:         return anti_copy.AntiCopyConfig(
 212:             enabled=self.cb_enabled.isChecked() if force_enabled is None else force_enabled,
 213:             hsl_shift=self.cb_hsl.isChecked(),
 214:             mirror_base=self.cb_mirror.isChecked(),
 215:             random_unmirror_flips=self.cb_flips.isChecked(),
 216:             micro_cuts_silences=self.cb_cuts.isChecked(),
 217:             light_overlay=self.cb_overlay.isChecked(),
 218:             overlay_text=self.overlay_edit.text().strip(),
 219:             overlay_opacity=round(self.op_slider.value() / 100.0, 2),
 220:             clean_metadata=self.cb_meta.isChecked(),
 221:         )
 222: 
 223:     def _save_and_close(self) -> None:
 224:         get_store().update(self._collect_cfg())
 225:         self.accept()
 226: 
 227:     def _cancel_standalone(self) -> None:
 228:         self._cancelled = True
 229:         self.status_lbl.setText("Cancelando…")
 230: 
 231:     def _run_standalone_batch(self) -> None:
 232:         files, _ = QFileDialog.getOpenFileNames(
 233:             self,
 234:             "Selecionar vídeos para Anti-Cópia",
 235:             str(RAIZ / "edicoes"),
 236:             "Vídeos (*.mp4 *.mov *.m4v *.mkv *.webm)",
 237:         )
 238:         if not files:
 239:             return
 240:         out_dir = QFileDialog.getExistingDirectory(
 241:             self,
 242:             "Pasta de saída dos vídeos Anti-Cópia",
 243:             str(Path(files[0]).parent),
 244:         )
 245:         if not out_dir:
 246:             return
 247: 
 248:         cfg = self._collect_cfg(force_enabled=True)
 249:         get_store().update(self._collect_cfg())
 250:         self._cancelled = False
 251:         self.btn_run_now.setEnabled(False)
 252:         self.btn_cancel_now.setEnabled(True)
 253:         self.prog.setVisible(True)
 254:         self.prog.setRange(0, len(files))
 255:         self.prog.setValue(0)
 256:         self.status_lbl.setText(f"Processando 0/{len(files)}…")
 257: 
 258:         w: ui_common.Worker | None = None
 259: 
 260:         def _work() -> tuple[int, int]:
 261:             ok = 0
 262:             failed = 0
 263:             for idx, fp in enumerate(files, 1):
 264:                 if self._cancelled:
 265:                     break
 266:                 src = Path(fp)
 267:                 dst = Path(out_dir) / f"{src.stem}_anticopia.mp4"
 268:                 try:
 269:                     anti_copy.apply_anti_copy(
 270:                         src,
 271:                         dst,
 272:                         cfg=cfg,
 273:                         cancel_cb=lambda: self._cancelled,
 274:                     )
 275:                     ok += 1
 276:                 except Exception:
 277:                     failed += 1
 278:                 if w is not None:
 279:                     w.signals.progress.emit(float(idx))
 280:             return ok, failed
 281: 
 282:         w = ui_common.Worker(_work)
 283:         self._active_workers.append(w)
 284: 
 285:         def _cleanup() -> None:
 286:             if w in self._active_workers:
 287:                 self._active_workers.remove(w)
 288:             self.btn_run_now.setEnabled(True)
 289:             self.btn_cancel_now.setEnabled(False)
 290: 
 291:         def _prog(val: float) -> None:
 292:             done = int(val)
 293:             self.prog.setValue(done)
 294:             self.status_lbl.setText(f"Processando {done}/{len(files)}…")
 295: 
 296:         def _done(res: tuple[int, int]) -> None:
 297:             _cleanup()
 298:             ok, failed = res
 299:             self.status_lbl.setText(f"✓ Concluído: {ok} vídeo(s) protegidos, {failed} falha(s) em {out_dir}")
 300: 
 301:         def _fail(err: str) -> None:
 302:             _cleanup()
 303:             self.status_lbl.setText(f"✗ Erro: {err}")
 304:             QMessageBox.warning(self, "Anti-Cópia", err)
 305: 
 306:         w.signals.progress.connect(_prog)
 307:         w.signals.done.connect(_done)
 308:         w.signals.failed.connect(_fail)
 309:         self.pool.start(w)
 310: 
 311: 
 312: class AntiCopyControl(QWidget):
 313:     """Botão compacto `🛡 Anti-Cópia` + `⚙` pronto para encaixar em qualquer ferramenta."""
 314: 
 315:     def __init__(self, parent: QWidget | None = None, *, compact: bool = False) -> None:
 316:         super().__init__(parent)
 317:         self._syncing = False
 318:         lay = QHBoxLayout(self)
 319:         lay.setContentsMargins(0, 0, 0, 0)
 320:         lay.setSpacing(4)
 321: 
 322:         self.btn_toggle = QPushButton()
 323:         self.btn_toggle.setCheckable(True)
 324:         self.btn_toggle.setMinimumHeight(32 if compact else 34)
 325:         self.btn_toggle.setToolTip(
 326:             "Modo Anti-Cópia (Uniquify) — aplica automaticamente ao exportar:\n"
 327:             "• Alteração sutil de HSL\n"
 328:             "• Espelhamento horizontal + voltas aleatórias à posição original\n"
 329:             "• Micro-cortes em silêncios aleatórios\n"
 330:             "• Sobreposição de marca leve na tela\n"
 331:             "• Limpeza completa de metadados"
 332:         )
 333:         self.btn_toggle.toggled.connect(self._on_toggled)
 334: 
 335:         self.btn_cfg = QPushButton("⚙")
 336:         self.btn_cfg.setFixedWidth(32)
 337:         self.btn_cfg.setMinimumHeight(32 if compact else 34)
 338:         self.btn_cfg.setToolTip("Configurar Anti-Cópia ou aplicar diretamente em vídeos prontos")
 339:         self.btn_cfg.clicked.connect(self._open_dialog)
 340: 
 341:         lay.addWidget(self.btn_toggle, 1)
 342:         lay.addWidget(self.btn_cfg)
 343: 
 344:         get_store().changed.connect(self._sync_from_store)
 345:         self._sync_from_store()
 346: 
 347:     def _sync_from_store(self) -> None:
 348:         self._syncing = True
 349:         try:
 350:             cfg = get_store().get()
 351:             self.btn_toggle.setChecked(cfg.enabled)
 352:             if cfg.enabled:
 353:                 self.btn_toggle.setText("🛡 Anti-Cópia: ON")
 354:                 self.btn_toggle.setStyleSheet(
 355:                     "QPushButton { background: #065F46; color: #ECFDF5; "
 356:                     "border: 1px solid #10B981; border-radius: 6px; font-weight: 700; padding: 4px 10px; }"
 357:                     "QPushButton:hover { background: #047857; }"
 358:                 )
 359:             else:
 360:                 self.btn_toggle.setText("🛡 Anti-Cópia: OFF")
 361:                 self.btn_toggle.setStyleSheet(
 362:                     "QPushButton { background: #1E2433; color: #CBD5E1; "
 363:                     "border: 1px solid #334155; border-radius: 6px; font-weight: 600; padding: 4px 10px; }"
 364:                     "QPushButton:hover { background: #262E40; }"
 365:                 )
 366:         finally:
 367:             self._syncing = False
 368: 
 369:     def _on_toggled(self, checked: bool) -> None:
 370:         if self._syncing:
 371:             return
 372:         get_store().set_enabled(checked)
 373: 
 374:     def _open_dialog(self) -> None:
 375:         dlg = AntiCopyDialog(self)
 376:         dlg.exec()
 377: 
 378:     def get_config(self) -> anti_copy.AntiCopyConfig:
 379:         return get_store().get()
```

### Hotspot: Motor Separador de Cena e Trocar Vídeo (`video_tools.py`)
#### `video_tools.py` (`L1–L481`)
```python
   1: """Motor de Separador de Cena (vídeos de 2 tempos) e Trocar Vídeo em lote.
   2: 
   3: - Separador de Cena: detecta o corte automático via `core.detect_cut` e exporta
   4:   a 2ª cena (e opcionalmente a 1ª cena) com precisão de frame e limpeza de metadados.
   5: - Trocar Vídeo: substitui a 1ª cena (antes do corte) ou a 2ª cena (depois do corte)
   6:   de um Reel de referência por um vídeo da modelo, ajustando proporção 9:16,
   7:   preservando o áudio do Reel original e aplicando legenda opcional.
   8: """
   9: from __future__ import annotations
  10: 
  11: import os
  12: import shutil
  13: import subprocess
  14: import tempfile
  15: from dataclasses import dataclass
  16: from pathlib import Path
  17: from typing import Callable
  18: 
  19: NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
  20: VIDEO_EXTS = (".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi")
  21: 
  22: 
  23: @dataclass
  24: class SceneSplitItem:
  25:     video_path: str
  26:     cut: float = 0.0
  27:     duration: float = 0.0
  28:     status: str = "Pendente"  # Pendente | Pronto | Erro
  29:     out_second_path: str = ""
  30:     out_first_path: str = ""
  31:     error: str = ""
  32: 
  33: 
  34: @dataclass
  35: class SwapVideoItem:
  36:     ref_reel: str
  37:     model_video: str
  38:     cut: float = 0.0
  39:     replace_part: str = "first"       # "first" (1ª cena) | "second" (2ª cena)
  40:     fit: str = "cover"                # "cover" | "contain"
  41:     keep_ref_audio: bool = True
  42:     duration_mode: str = "match_ref"  # "match_ref" | "model_full"
  43:     caption: str = ""
  44:     status: str = "Pendente"
  45:     out_path: str = ""
  46:     error: str = ""
  47: 
  48: 
  49: def list_videos_in_dir(folder: str | Path) -> list[str]:
  50:     p = Path(folder)
  51:     if not p.exists() or not p.is_dir():
  52:         return []
  53:     return sorted(
  54:         str(f) for f in p.rglob("*")
  55:         if f.is_file() and f.suffix.lower() in VIDEO_EXTS
  56:     )
  57: 
  58: 
  59: def _ensure_ffmpeg() -> tuple[str, list[str]]:
  60:     import core
  61: 
  62:     if not (shutil.which(core.FFMPEG) or Path(core.FFMPEG).is_file()):
  63:         raise RuntimeError("ffmpeg não encontrado no PATH. Instale o ffmpeg.")
  64:     return core.FFMPEG, core.encode_args(clean=True)
  65: 
  66: 
  67: def detect_scene_cut(video_path: str | Path) -> tuple[float, object]:
  68:     """Retorna (cut_seconds, VideoInfo) para um vídeo de 2 tempos."""
  69:     import core
  70: 
  71:     p = Path(video_path)
  72:     if not p.exists():
  73:         raise FileNotFoundError(f"Vídeo não encontrado: {p}")
  74:     info = core.probe(p)
  75:     cut = core.detect_cut(p, info=info)
  76:     return float(cut), info
  77: 
  78: 
  79: def build_fit_filter(width: int, height: int, fps: float, fit: str = "cover") -> str:
  80:     """Filtro ffmpeg para ajustar qualquer vídeo de entrada ao quadro destino (ex.: 1080x1920)."""
  81:     w = max(16, int(width) - (int(width) % 2))
  82:     h = max(16, int(height) - (int(height) % 2))
  83:     fps_val = max(1.0, float(fps or 30.0))
  84:     if fit == "contain":
  85:         scale_part = (
  86:             f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
  87:             f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black"
  88:         )
  89:     else:
  90:         scale_part = (
  91:             f"scale={w}:{h}:force_original_aspect_ratio=increase,"
  92:             f"crop={w}:{h}"
  93:         )
  94:     return f"{scale_part},fps={fps_val:.3f},setsar=1,format=yuv420p"
  95: 
  96: 
  97: def build_extract_scene_cmd(
  98:     video_path: str | Path,
  99:     start: float,
 100:     end: float | None,
 101:     out_path: str | Path,
 102:     *,
 103:     keep_audio: bool = True,
 104:     clean: bool = True,
 105:     ffmpeg_bin: str | None = None,
 106:     encode_args: list[str] | None = None,
 107: ) -> list[str]:
 108:     """Monta comando ffmpeg com corte preciso de frame (re-encode limpo)."""
 109:     if ffmpeg_bin is None or encode_args is None:
 110:         import core
 111: 
 112:         ffmpeg_bin = ffmpeg_bin or core.FFMPEG
 113:         encode_args = encode_args if encode_args is not None else core.encode_args(clean=clean)
 114: 
 115:     st = max(0.0, float(start))
 116:     cmd = [ffmpeg_bin, "-y", "-v", "error", "-ss", f"{st:.4f}", "-i", str(video_path)]
 117:     if end is not None and float(end) > st + 0.05:
 118:         cmd += ["-t", f"{float(end) - st:.4f}"]
 119:     cmd += ["-map", "0:v:0"]
 120:     if keep_audio:
 121:         cmd += ["-map", "0:a:0?", "-c:a", "aac", "-b:a", "192k"]
 122:     else:
 123:         cmd += ["-an"]
 124:     cmd += [*encode_args, str(out_path)]
 125:     return cmd
 126: 
 127: 
 128: def split_second_scene(
 129:     video_path: str | Path,
 130:     out_dir: str | Path,
 131:     *,
 132:     cut: float | None = None,
 133:     export_first: bool = False,
 134:     keep_audio: bool = True,
 135:     clean: bool = True,
 136:     anti_copy_cfg=None,
 137:     cancel_cb: Callable[[], bool] | None = None,
 138: ) -> tuple[Path, Path | None, float]:
 139:     """Separa e exporta a 2ª cena (e opcionalmente a 1ª cena) de um vídeo de 2 tempos.
 140: 
 141:     Retorna `(caminho_cena2, caminho_cena1_ou_None, cut_usado)`.
 142:     """
 143:     import core
 144: 
 145:     src = Path(video_path)
 146:     if not src.exists():
 147:         raise FileNotFoundError(f"Vídeo não encontrado: {src}")
 148: 
 149:     if cancel_cb and cancel_cb():
 150:         raise core.Cancelled()
 151: 
 152:     info = core.probe(src)
 153:     dur = float(info.duration or 0.0)
 154:     cut_val = float(cut) if (cut is not None and cut > 0.0) else float(core.detect_cut(src, info=info))
 155: 
 156:     if dur <= 0.2:
 157:         raise RuntimeError(f"Duração inválida para {src.name}.")
 158:     if cut_val >= dur - 0.15:
 159:         raise RuntimeError(
 160:             f"Vídeo {src.name} não possui 2ª cena detectável (corte em {cut_val:.2f}s / duração {dur:.2f}s)."
 161:         )
 162:     cut_val = max(0.1, min(cut_val, dur - 0.15))
 163: 
 164:     out_root = Path(out_dir)
 165:     out_root.mkdir(parents=True, exist_ok=True)
 166:     out_second = out_root / f"{src.stem}_cena2.mp4"
 167:     out_first: Path | None = (out_root / f"{src.stem}_cena1.mp4") if export_first else None
 168: 
 169:     enc_args = core.encode_args(clean=clean)
 170:     cmd2 = build_extract_scene_cmd(
 171:         src,
 172:         start=cut_val,
 173:         end=None,
 174:         out_path=out_second,
 175:         keep_audio=keep_audio,
 176:         clean=clean,
 177:         ffmpeg_bin=core.FFMPEG,
 178:         encode_args=enc_args,
 179:     )
 180:     res2 = subprocess.run(cmd2, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
 181:     if res2.returncode != 0 and hasattr(core, "is_hw_encoder") and core.is_hw_encoder(enc_args):
 182:         cmd2_sw = build_extract_scene_cmd(
 183:             src,
 184:             start=cut_val,
 185:             end=None,
 186:             out_path=out_second,
 187:             keep_audio=keep_audio,
 188:             clean=clean,
 189:             ffmpeg_bin=core.FFMPEG,
 190:             encode_args=core.sw_encode_args(clean=clean),
 191:         )
 192:         res2 = subprocess.run(cmd2_sw, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
 193:     if res2.returncode != 0:
 194:         raise RuntimeError(res2.stderr.strip() or f"Erro ao extrair 2ª cena de {src.name}")
 195:     if clean:
 196:         core.exiftool_clean(out_second)
 197:     if anti_copy_cfg is not None and anti_copy_cfg.enabled:
 198:         import anti_copy
 199: 
 200:         anti_copy.apply_anti_copy(out_second, cfg=anti_copy_cfg, cancel_cb=cancel_cb)
 201: 
 202:     if out_first is not None:
 203:         if cancel_cb and cancel_cb():
 204:             raise core.Cancelled()
 205:         cmd1 = build_extract_scene_cmd(
 206:             src,
 207:             start=0.0,
 208:             end=cut_val,
 209:             out_path=out_first,
 210:             keep_audio=keep_audio,
 211:             clean=clean,
 212:             ffmpeg_bin=core.FFMPEG,
 213:             encode_args=enc_args,
 214:         )
 215:         res1 = subprocess.run(cmd1, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
 216:         if res1.returncode != 0 and hasattr(core, "is_hw_encoder") and core.is_hw_encoder(enc_args):
 217:             cmd1_sw = build_extract_scene_cmd(
 218:                 src,
 219:                 start=0.0,
 220:                 end=cut_val,
 221:                 out_path=out_first,
 222:                 keep_audio=keep_audio,
 223:                 clean=clean,
 224:                 ffmpeg_bin=core.FFMPEG,
 225:                 encode_args=core.sw_encode_args(clean=clean),
 226:             )
 227:             res1 = subprocess.run(cmd1_sw, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
 228:         if res1.returncode != 0:
 229:             raise RuntimeError(res1.stderr.strip() or f"Erro ao extrair 1ª cena de {src.name}")
 230:         if clean:
 231:             core.exiftool_clean(out_first)
 232:         if anti_copy_cfg is not None and anti_copy_cfg.enabled:
 233:             import anti_copy
 234: 
 235:             anti_copy.apply_anti_copy(out_first, cfg=anti_copy_cfg, cancel_cb=cancel_cb)
 236: 
 237:     return out_second, out_first, cut_val
 238: 
 239: 
 240: def split_scenes_batch(
 241:     items: list[SceneSplitItem],
 242:     out_dir: str | Path,
 243:     *,
 244:     export_first: bool = False,
 245:     keep_audio: bool = True,
 246:     clean: bool = True,
 247:     anti_copy_cfg=None,
 248:     progress_cb: Callable[[float], None] | None = None,
 249:     cancel_cb: Callable[[], bool] | None = None,
 250: ) -> dict:
 251:     """Processa uma lista de vídeos separando a 2ª cena de cada um em lote."""
 252:     total = len(items)
 253:     ok = 0
 254:     failed = 0
 255:     outputs: list[str] = []
 256: 
 257:     for idx, item in enumerate(items):
 258:         if cancel_cb and cancel_cb():
 259:             break
 260:         try:
 261:             p2, p1, used_cut = split_second_scene(
 262:                 item.video_path,
 263:                 out_dir,
 264:                 cut=item.cut if item.cut > 0 else None,
 265:                 export_first=export_first,
 266:                 keep_audio=keep_audio,
 267:                 clean=clean,
 268:                 anti_copy_cfg=anti_copy_cfg,
 269:                 cancel_cb=cancel_cb,
 270:             )
 271:             item.cut = used_cut
 272:             item.out_second_path = str(p2)
 273:             item.out_first_path = str(p1) if p1 else ""
 274:             item.status = "Pronto"
 275:             item.error = ""
 276:             outputs.append(str(p2))
 277:             if p1:
 278:                 outputs.append(str(p1))
 279:             ok += 1
 280:         except Exception as exc:
 281:             item.status = "Erro"
 282:             item.error = str(exc)
 283:             failed += 1
 284:         if progress_cb and total > 0:
 285:             progress_cb((idx + 1) / total)
 286: 
 287:     return {"total": total, "ok": ok, "failed": failed, "outputs": outputs}
 288: 
 289: 
 290: def build_swap_video_cmd(
 291:     ref_reel: str | Path,
 292:     model_video: str | Path,
 293:     out_path: str | Path,
 294:     *,
 295:     width: int,
 296:     height: int,
 297:     fps: float,
 298:     ref_duration: float,
 299:     model_duration: float,
 300:     cut: float,
 301:     replace_part: str = "first",
 302:     fit: str = "cover",
 303:     keep_ref_audio: bool = True,
 304:     ref_has_audio: bool = True,
 305:     duration_mode: str = "match_ref",
 306:     overlay_png: str | Path | None = None,
 307:     clean: bool = True,
 308:     ffmpeg_bin: str | None = None,
 309:     encode_args: list[str] | None = None,
 310: ) -> list[str]:
 311:     """Constrói o comando `ffmpeg` completo para o modo Trocar Vídeo (1ª ou 2ª cena)."""
 312:     if ffmpeg_bin is None or encode_args is None:
 313:         import core
 314: 
 315:         ffmpeg_bin = ffmpeg_bin or core.FFMPEG
 316:         encode_args = encode_args if encode_args is not None else core.encode_args(clean=clean)
 317: 
 318:     part = replace_part if replace_part in ("first", "second") else "first"
 319:     dur_ref = max(0.5, float(ref_duration or 5.0))
 320:     cut_val = max(0.2, min(float(cut), max(0.25, dur_ref - 0.15)))
 321:     full_ref = cut_val >= dur_ref - 0.16
 322: 
 323:     fit_f = build_fit_filter(width, height, fps, fit=fit)
 324:     ref_norm = f"scale={width}:{height},fps={fps:.3f},setsar=1,format=yuv420p"
 325: 
 326:     # Decide se precisa fazer loop no vídeo da modelo para cobrir o trecho substituído
 327:     if part == "first":
 328:         target_model_dur = dur_ref if full_ref else cut_val
 329:     else:
 330:         rem = max(0.2, dur_ref - cut_val)
 331:         target_model_dur = rem if duration_mode == "match_ref" else max(0.2, float(model_duration or rem))
 332: 
 333:     needs_loop = bool(model_duration > 0 and model_duration < target_model_dur - 0.05)
 334: 
 335:     inputs: list[str] = ["-i", str(ref_reel)]
 336:     if needs_loop:
 337:         inputs += ["-stream_loop", "-1"]
 338:     inputs += ["-i", str(model_video)]
 339: 
 340:     if part == "first":
 341:         if full_ref:
 342:             fc = f"[1:v]trim=duration={target_model_dur:.4f},setpts=PTS-STARTPTS,{fit_f}[base]"
 343:         else:
 344:             fc = (
 345:                 f"[1:v]trim=duration={target_model_dur:.4f},setpts=PTS-STARTPTS,{fit_f}[v_new];"
 346:                 f"[0:v]trim=start={cut_val:.4f},setpts=PTS-STARTPTS,{ref_norm}[v_keep];"
 347:                 f"[v_new][v_keep]concat=n=2:v=1:a=0[base]"
 348:             )
 349:         final_dur = dur_ref
 350:     else:
 351:         fc = (
 352:             f"[0:v]trim=start=0:end={cut_val:.4f},setpts=PTS-STARTPTS,{ref_norm}[v_keep];"
 353:             f"[1:v]trim=duration={target_model_dur:.4f},setpts=PTS-STARTPTS,{fit_f}[v_new];"
 354:             f"[v_keep][v_new]concat=n=2:v=1:a=0[base]"
 355:         )
 356:         final_dur = cut_val + target_model_dur
 357: 
 358:     if overlay_png is not None:
 359:         inputs += ["-loop", "1", "-i", str(overlay_png)]
 360:         fc += f";[base][2:v]overlay=0:0:shortest=1:format=auto,fps={fps:.3f},setsar=1,format=yuv420p[v]"
 361:     else:
 362:         fc += f";[base]fps={fps:.3f},setsar=1,format=yuv420p[v]"
 363: 
 364:     cmd = [ffmpeg_bin, "-y", "-v", "error", *inputs, "-filter_complex", fc, "-map", "[v]", "-r", f"{fps:.3f}"]
 365:     if keep_ref_audio and ref_has_audio:
 366:         cmd += ["-map", "0:a:0?", "-c:a", "aac", "-b:a", "192k", "-t", f"{final_dur:.4f}"]
 367:     elif not keep_ref_audio:
 368:         cmd += ["-map", "1:a:0?", "-c:a", "aac", "-b:a", "192k", "-t", f"{final_dur:.4f}"]
 369:     else:
 370:         cmd += ["-an", "-t", f"{final_dur:.4f}"]
 371:     cmd += [*encode_args, str(out_path)]
 372:     return cmd
 373: 
 374: 
 375: def render_swap_video(
 376:     item: SwapVideoItem,
 377:     out_path: str | Path,
 378:     *,
 379:     clean: bool = True,
 380:     anti_copy_cfg=None,
 381:     progress_cb: Callable[[float], None] | None = None,
 382:     cancel_cb: Callable[[], bool] | None = None,
 383: ) -> Path:
 384:     """Renderiza um item do modo Trocar Vídeo (substituindo 1ª ou 2ª cena)."""
 385:     import core
 386: 
 387:     ref_p = Path(item.ref_reel)
 388:     mod_p = Path(item.model_video)
 389:     if not ref_p.exists():
 390:         raise FileNotFoundError(f"Reel de referência não encontrado: {ref_p}")
 391:     if not mod_p.exists():
 392:         raise FileNotFoundError(f"Vídeo da modelo não encontrado: {mod_p}")
 393: 
 394:     if cancel_cb and cancel_cb():
 395:         raise core.Cancelled()
 396: 
 397:     ref_info = core.probe(ref_p)
 398:     mod_info = core.probe(mod_p)
 399:     cut_val = float(item.cut) if item.cut > 0 else float(core.detect_cut(ref_p, info=ref_info))
 400:     fps_safe = core.sanitize_fps(ref_info.fps) if hasattr(core, "sanitize_fps") else float(ref_info.fps or 30.0)
 401: 
 402:     out_p = Path(out_path)
 403:     out_p.parent.mkdir(parents=True, exist_ok=True)
 404:     tmp_dir = Path(tempfile.mkdtemp(prefix="swap_vid_"))
 405:     try:
 406:         overlay_png: Path | None = None
 407:         if (item.caption or "").strip():
 408:             import cv2
 409: 
 410:             ts = core.TextSettings(mode="write", text=item.caption.strip())
 411:             layer = core.render_text_layer(ref_info.width, ref_info.height, ts)
 412:             if layer is not None:
 413:                 overlay_png = tmp_dir / "caption.png"
 414:                 cv2.imwrite(str(overlay_png), layer)
 415: 
 416:         if progress_cb:
 417:             progress_cb(0.25)
 418: 
 419:         enc_args = core.encode_args(clean=clean)
 420:         cmd = build_swap_video_cmd(
 421:             ref_p,
 422:             mod_p,
 423:             out_p,
 424:             width=ref_info.width,
 425:             height=ref_info.height,
 426:             fps=fps_safe,
 427:             ref_duration=ref_info.duration,
 428:             model_duration=mod_info.duration,
 429:             cut=cut_val,
 430:             replace_part=item.replace_part,
 431:             fit=item.fit,
 432:             keep_ref_audio=item.keep_ref_audio,
 433:             ref_has_audio=ref_info.has_audio,
 434:             duration_mode=item.duration_mode,
 435:             overlay_png=overlay_png,
 436:             clean=clean,
 437:             ffmpeg_bin=core.FFMPEG,
 438:             encode_args=enc_args,
 439:         )
 440:         if cancel_cb and cancel_cb():
 441:             raise core.Cancelled()
 442:         res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
 443:         if res.returncode != 0 and hasattr(core, "is_hw_encoder") and core.is_hw_encoder(enc_args):
 444:             cmd_sw = build_swap_video_cmd(
 445:                 ref_p,
 446:                 mod_p,
 447:                 out_p,
 448:                 width=ref_info.width,
 449:                 height=ref_info.height,
 450:                 fps=fps_safe,
 451:                 ref_duration=ref_info.duration,
 452:                 model_duration=mod_info.duration,
 453:                 cut=cut_val,
 454:                 replace_part=item.replace_part,
 455:                 fit=item.fit,
 456:                 keep_ref_audio=item.keep_ref_audio,
 457:                 ref_has_audio=ref_info.has_audio,
 458:                 duration_mode=item.duration_mode,
 459:                 overlay_png=overlay_png,
 460:                 clean=clean,
 461:                 ffmpeg_bin=core.FFMPEG,
 462:                 encode_args=core.sw_encode_args(clean=clean),
 463:             )
 464:             res = subprocess.run(cmd_sw, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
 465:         if res.returncode != 0:
 466:             raise RuntimeError(res.stderr.strip() or f"Erro ao renderizar Trocar Vídeo ({ref_p.name})")
 467:         if clean:
 468:             core.exiftool_clean(out_p)
 469:         if anti_copy_cfg is not None and anti_copy_cfg.enabled:
 470:             import anti_copy
 471: 
 472:             anti_copy.apply_anti_copy(out_p, cfg=anti_copy_cfg, cancel_cb=cancel_cb)
 473:         if progress_cb:
 474:             progress_cb(1.0)
 475:         item.cut = cut_val
 476:         item.out_path = str(out_p)
 477:         item.status = "Pronto"
 478:         item.error = ""
 479:         return out_p
 480:     finally:
 481:         shutil.rmtree(tmp_dir, ignore_errors=True)
```

### Hotspot: Cliente Gemini, few-shot e fallback 429/503 (`gemini_helper.py`)
#### `gemini_helper.py` (`L1–L440`)
```python
   1: """Integração com a API do Gemini para geração de legendas, reescrita e combinação em massa."""
   2: from __future__ import annotations
   3: 
   4: import json
   5: import os
   6: import re
   7: import urllib.error
   8: import urllib.request
   9: from pathlib import Path
  10: 
  11: import emojis
  12: import ig_skills
  13: import profiles
  14: import ui_common
  15: 
  16: AVAILABLE_MODELS = [
  17:     ("Gemini 3.8 Flash", "gemini-3.8-flash"),
  18:     ("Gemini 3.6 Flash", "gemini-3.6-flash"),
  19:     ("Gemini 3.5 Flash Lite", "gemini-3.5-flash-lite"),
  20:     ("Gemini 3.1 Flash Lite", "gemini-3.1-flash-lite"),
  21: ]
  22: GEMINI_MODEL = "gemini-3.6-flash"
  23: 
  24: 
  25: def get_model() -> str:
  26:     cfg = ui_common.load_config()
  27:     return (cfg.get("gemini_model") or GEMINI_MODEL).strip()
  28: 
  29: 
  30: def set_model(model_id: str) -> None:
  31:     cfg = ui_common.load_config()
  32:     cfg["gemini_model"] = model_id.strip()
  33:     ui_common.save_config(cfg)
  34: 
  35: 
  36: def get_api_key() -> str:
  37:     cfg = ui_common.load_config()
  38:     return (cfg.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY") or "").strip()
  39: 
  40: 
  41: def set_api_key(key: str) -> None:
  42:     cfg = ui_common.load_config()
  43:     cfg["gemini_api_key"] = key.strip()
  44:     ui_common.save_config(cfg)
  45: 
  46: 
  47: def _call_gemini(prompt: str, api_key: str | None = None) -> str:
  48:     import time
  49: 
  50:     key = (api_key or get_api_key()).strip()
  51:     if not key:
  52:         raise RuntimeError("Chave da API do Gemini não configurada. Adicione em ⚙ Config AI.")
  53: 
  54:     primary = get_model()
  55:     candidates = [primary] + [mid for _, mid in AVAILABLE_MODELS if mid != primary]
  56:     payload_bytes = json.dumps({
  57:         "contents": [{"parts": [{"text": prompt}]}],
  58:         "generationConfig": {"temperature": 0.9},
  59:     }).encode("utf-8")
  60: 
  61:     last_err: Exception | None = None
  62:     for idx, model in enumerate(candidates):
  63:         url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
  64:         for attempt in range(2):
  65:             req = urllib.request.Request(
  66:                 url,
  67:                 data=payload_bytes,
  68:                 headers={"Content-Type": "application/json"},
  69:                 method="POST",
  70:             )
  71:             try:
  72:                 with urllib.request.urlopen(req, timeout=45) as resp:
  73:                     data = json.loads(resp.read().decode("utf-8"))
  74:                 cands = data.get("candidates") or []
  75:                 if not cands:
  76:                     raise RuntimeError("Gemini não retornou resposta.")
  77:                 parts = (cands[0].get("content") or {}).get("parts") or []
  78:                 return "".join(p.get("text", "") for p in parts).strip()
  79:             except urllib.error.HTTPError as e:
  80:                 body = e.read().decode("utf-8", errors="ignore")
  81:                 last_err = RuntimeError(f"Erro Gemini ({e.code} em {model}): {body[:200]}")
  82:                 if e.code in (429, 500, 502, 503, 504):
  83:                     if attempt == 0:
  84:                         time.sleep(1.0 + idx * 0.3)
  85:                         continue
  86:                     break  # tenta próximo modelo de fallback
  87:                 raise last_err from e
  88:             except urllib.error.URLError as e:
  89:                 last_err = RuntimeError(f"Erro de conexão Gemini ({model}): {e.reason}")
  90:                 if attempt == 0:
  91:                     time.sleep(1.0)
  92:                     continue
  93:                 break
  94: 
  95:     if last_err is not None:
  96:         raise last_err
  97:     raise RuntimeError("Gemini indisponível no momento.")
  98: 
  99: 
 100: def _profile_context(profile: profiles.ModelProfile) -> str:
 101:     ai = profile.ai_config
 102:     lines = [
 103:         f"Modelo: {profile.name}",
 104:         f"Estilo/Nicho principal: {profile.niche_style or 'não informado'}",
 105:     ]
 106:     if ai.archetypes:
 107:         lines.append(f"Arquétipos: {', '.join(ai.archetypes)}")
 108:     if ai.tones:
 109:         lines.append(f"Tom de voz: {', '.join(ai.tones)}")
 110:     if ai.cta_styles:
 111:         lines.append(f"Estilo de CTA: {', '.join(ai.cta_styles)}")
 112:     if ai.caption_lengths:
 113:         lines.append(f"Tamanho preferido: {', '.join(ai.caption_lengths)}")
 114:     if ai.persona_notes:
 115:         lines.append(f"Persona: {ai.persona_notes}")
 116:     if ai.target_audience:
 117:         lines.append(f"Público-alvo: {ai.target_audience}")
 118:     if ai.must_include:
 119:         lines.append(f"Incluir / Gatilhos: {ai.must_include}")
 120:     if ai.avoid_words:
 121:         lines.append(f"EVITAR: {ai.avoid_words}")
 122:     if ai.extra_instructions:
 123:         lines.append(f"Instruções extras: {ai.extra_instructions}")
 124:     return "\n".join(lines)
 125: 
 126: 
 127: _REF_PHRASES_CACHE: list[str] | None = None
 128: 
 129: 
 130: def _load_reference_phrases() -> list[str]:
 131:     global _REF_PHRASES_CACHE
 132:     if _REF_PHRASES_CACHE is not None:
 133:         return _REF_PHRASES_CACHE
 134:     proj = Path(__file__).resolve().parent / "edicoes" / "projeto.reelsproj"
 135:     out: list[str] = []
 136:     if proj.exists():
 137:         try:
 138:             data = json.loads(proj.read_text(encoding="utf-8"))
 139:             seen: set[str] = set()
 140:             for r in data.get("reels", []):
 141:                 p = ((r.get("text") or {}).get("phrase") or "").strip()
 142:                 if p and p not in seen:
 143:                     seen.add(p)
 144:                     out.append(p)
 145:         except Exception:
 146:             pass
 147:     _REF_PHRASES_CACHE = out
 148:     return out
 149: 
 150: 
 151: def _sample_reference_phrases(k: int = 16) -> str:
 152:     import random
 153:     refs = _load_reference_phrases()
 154:     if not refs:
 155:         return ""
 156:     sample = random.sample(refs, min(k, len(refs)))
 157:     return "\n".join(f"- {p.replace(chr(10), ' / ')}" for p in sample)
 158: 
 159: 
 160: _LEET_CLEAN_MAP = {
 161:     "b10": "bio",
 162:     "l1nk": "link",
 163:     "su4": "sua",
 164:     "va1": "vai",
 165:     "b0c@": "boca",
 166:     "tam@nh": "tamanho",
 167:     "cmsinh@": "camisinha",
 168:     "p4l_": "isso",
 169:     "p_4l": "isso",
 170:     "g0z0l": "gozou",
 171:     "trnz": "transa",
 172:     "gzd": "gostosa",
 173:     "gstz": "gostosa",
 174:     "menin0": "menino",
 175:     "minh4": "minha",
 176:     "tom4ndo": "tomando",
 177: }
 178: 
 179: 
 180: def _sanitize_clean_hook(text: str) -> str:
 181:     """Remove leetspeak e emojis restritos preservando emojis compostos válidos e quebras de linha."""
 182:     if not text:
 183:         return ""
 184:     out = text
 185:     for bad_em in emojis.RESTRICTED_EMOJI_MEANINGS:
 186:         out = out.replace(bad_em, "")
 187:         # Remove também se vier com tom de pele / VS16 (ex.: 👌🏻)
 188:         for cl in emojis.extract_emoji_clusters(out):
 189:             if emojis.strip_emoji_modifiers(cl) == bad_em:
 190:                 out = out.replace(cl, "")
 191:     for bad, clean in _LEET_CLEAN_MAP.items():
 192:         out = re.sub(re.escape(bad), clean, out, flags=re.IGNORECASE)
 193:     lines = [re.sub(r"[ \t]{2,}", " ", ln).strip() for ln in out.splitlines()]
 194:     return "\n".join(ln for ln in lines if ln).strip()
 195: 
 196: 
 197: def _enforce_user_emoji_rules(text: str, profile: profiles.ModelProfile) -> str:
 198:     """Garante copy limpa (sem leetspeak/emojis restritos) e respeita emoji de link (🔗) quando pedido."""
 199:     s = ig_skills.humanize_text(text)
 200:     if not s:
 201:         return s
 202:     s = _sanitize_clean_hook(s)
 203:     ai = profile.ai_config
 204:     rules_blob = f"{ai.must_include} {ai.extra_instructions}".lower()
 205:     wants_link_emoji = ("🔗" in rules_blob) or ("emoji" in rules_blob and ("link" in rules_blob or "l1nk" in rules_blob))
 206:     if wants_link_emoji and "🔗" not in s:
 207:         m = re.search(r"\b(link\s+na\s+bio|bio)\b", s, flags=re.I)
 208:         if m:
 209:             s = s[: m.start()] + "🔗 " + s[m.start() :]
 210:     return s
 211: 
 212: 
 213: def _mandatory_rules_block(profile: profiles.ModelProfile) -> str:
 214:     ai = profile.ai_config
 215:     rules = [
 216:         "- USE EMOJIS UNICODE REAIS diretamente no texto (ex.: 🔗, 🔥, 🙈, 🤭, 😈, 👀, 👄, 🥺, 🗣️) combinando com o tom da frase.",
 217:         "- NUNCA use leetspeak ou números/símbolos substituindo letras (proibido p4l_, g0z0l, b0c@, tam@nh, su4, b10, l1nk, cmsinh@).",
 218:         "- NUNCA use emojis restritos de filtro (proibido 🐍, 🐸, 👌🏻, 👌, 🐣); substitua por tensão/curiosidade limpa.",
 219:         "- Escreva em português coloquial real do Instagram brasileiro (vc, tá, pq, pra, frases curtas e diretas), sem cara de texto de IA.",
 220:         "- NUNCA use travessão (—).",
 221:     ]
 222:     if ai.must_include:
 223:         rules.append(f"- OBRIGATÓRIO INCLUIR (siga exatamente): {ai.must_include}")
 224:     if ai.extra_instructions:
 225:         rules.append(f"- INSTRUÇÕES OBRIGATÓRIAS DO USUÁRIO (prioridade máxima — siga literalmente, inclusive emojis pedidos como 🔗 para link na bio): {ai.extra_instructions}")
 226:     if ai.avoid_words:
 227:         rules.append(f"- PROIBIDO USAR: {ai.avoid_words}")
 228:     return "\n".join(rules)
 229: 
 230: 
 231: def test_connection(api_key: str) -> str:
 232:     return _call_gemini("Responda apenas: OK", api_key=api_key)
 233: 
 234: 
 235: def generate_captions(profile: profiles.ModelProfile, count: int = 10, topic: str = "") -> list[str]:
 236:     formulas = "\n".join(f"- {f}" for f in ig_skills.HOOK_FORMULAS)
 237:     refs = _sample_reference_phrases(16)
 238:     ref_block = f"EXEMPLOS REAIS QUE PERFORMAM BEM (imite esse ritmo, naturalidade e uso de emojis, adaptando ao estilo da modelo):\n{refs}\n\n" if refs else ""
 239:     prompt = (
 240:         "Você é um estrategista de Reels/TikTok/Kwai focado em retenção e conversão.\n"
 241:         f"Gere exatamente {count} frases/legendas curtas em português do Brasil.\n\n"
 242:         f"PERFIL DA MODELO:\n{_profile_context(profile)}\n\n"
 243:         f"REGRAS OBRIGATÓRIAS:\n{_mandatory_rules_block(profile)}\n\n"
 244:         f"{ref_block}"
 245:         f"FÓRMULAS DE HOOK:\n{formulas}\n\n"
 246:         f"Tema/contexto extra: {topic or 'livre dentro do estilo da modelo'}\n\n"
 247:         "Retorne APENAS um JSON válido UTF-8 com os emojis preservados, no formato: [\"frase 1\", \"frase 2\", ...]"
 248:     )
 249:     raw = _call_gemini(prompt)
 250:     m = raw[raw.find("[") : raw.rfind("]") + 1] if "[" in raw and "]" in raw else ""
 251:     if m:
 252:         try:
 253:             items = json.loads(m)
 254:             return [_enforce_user_emoji_rules(str(x), profile) for x in items if str(x).strip()]
 255:         except Exception:
 256:             pass
 257:     return [_enforce_user_emoji_rules(ln.lstrip("-•0123456789. "), profile) for ln in raw.splitlines() if ln.strip()][:count]
 258: 
 259: 
 260: def rewrite_caption(caption: str, profile: profiles.ModelProfile, instruction: str = "") -> str:
 261:     refs = _sample_reference_phrases(10)
 262:     ref_block = f"EXEMPLOS REAIS DE REFERÊNCIA:\n{refs}\n\n" if refs else ""
 263:     emoji_info = emojis.describe_emojis_for_ai(caption)
 264:     if emoji_info:
 265:         emoji_lines = "\n".join(
 266:             f"- {e['emoji']} -> {e['meaning']}" + (" [RESTRITO: REMOVER/SUBSTITUIR]" if e["restricted"] else "")
 267:             for e in emoji_info
 268:         )
 269:         emoji_block = f"EMOJIS DETECTADOS NO TEXTO ORIGINAL (interprete o sentido de cada um):\n{emoji_lines}\n\n"
 270:     else:
 271:         emoji_block = ""
 272: 
 273:     prompt = (
 274:         "REGRA CRÍTICA DE ESCOPO: Trabalhe EXCLUSIVAMENTE sobre o TEXTO/GANCHO fornecido abaixo. "
 275:         "NUNCA leia, transcreva, infira ou invente texto vindo de imagem ou vídeo de fundo.\n\n"
 276:         "Reescreva o gancho/legenda abaixo para Reels mantendo a voz da modelo, "
 277:         "mais natural, humana, sem leetspeak, sem emojis restritos, com gancho forte de tensão/curiosidade.\n\n"
 278:         f"PERFIL:\n{_profile_context(profile)}\n\n"
 279:         f"REGRAS OBRIGATÓRIAS:\n{_mandatory_rules_block(profile)}\n\n"
 280:         f"{emoji_block}"
 281:         f"{ref_block}"
 282:         f"TEXTO/GANCHO ORIGINAL:\n{caption}\n\n"
 283:         f"INSTRUÇÃO: {instruction or 'interpretar emojis, limpar termos restritos e melhorar retenção/conversão'}\n\n"
 284:         "Retorne APENAS a nova legenda (com emojis Unicode reais permitidos), sem aspas extras."
 285:     )
 286:     return _enforce_user_emoji_rules(_call_gemini(prompt), profile)
 287: 
 288: 
 289: def rewrite_reelsproj_hooks(
 290:     src_path: str | Path,
 291:     dst_path: str | Path | None = None,
 292:     profile: profiles.ModelProfile | None = None,
 293:     only_indices: set[int] | None = None,
 294:     use_ai: bool = True,
 295:     instruction: str = "",
 296:     min_cut_kenburns: float = 3.5,
 297: ) -> dict:
 298:     """Reescreve ganchos (`text.phrase`) de um `.reelsproj` operando EXCLUSIVAMENTE sobre o texto fornecido.
 299: 
 300:     Nunca lê nem analisa mídia de fundo (`reel`/`photo`), preserva `boxes`, `layouts`, `font_size` e `color`,
 301:     mantém `text.rewrite = True`, ativa `kenburns = True` para `cut >= 3.5s` e grava atomicamente.
 302:     """
 303:     src = Path(src_path)
 304:     dst = Path(dst_path) if dst_path else src
 305:     data = json.loads(src.read_text(encoding="utf-8"))
 306:     if data.get("formato") != "editor-de-reels/projeto":
 307:         raise ValueError("Este arquivo não é um projeto do Editor de Reels.")
 308: 
 309:     prof = profile or profiles.ModelProfile(id="padrao", name="Modelo")
 310:     can_ai = bool(use_ai and get_api_key())
 311:     reels = data.get("reels") or []
 312:     rewritten = 0
 313:     kenburns_enabled = 0
 314: 
 315:     for idx, item in enumerate(reels):
 316:         if not isinstance(item, dict):
 317:             continue
 318:         cut_val = float(item.get("cut", 0.0) or 0.0)
 319:         if cut_val >= min_cut_kenburns and not bool(item.get("kenburns", False)):
 320:             item["kenburns"] = True
 321:             kenburns_enabled += 1
 322: 
 323:         if only_indices is not None and idx not in only_indices:
 324:             continue
 325: 
 326:         text_cfg = dict(item.get("text") or {})
 327:         raw_phrase = str(text_cfg.get("phrase", "")).strip()
 328:         if raw_phrase:
 329:             if can_ai:
 330:                 new_phrase = rewrite_caption(raw_phrase, prof, instruction=instruction)
 331:             else:
 332:                 new_phrase = _enforce_user_emoji_rules(raw_phrase, prof)
 333:             if new_phrase and new_phrase != raw_phrase:
 334:                 text_cfg["phrase"] = new_phrase
 335:                 rewritten += 1
 336:         text_cfg["rewrite"] = True
 337:         item["text"] = text_cfg
 338: 
 339:     data["reels"] = reels
 340:     dst.parent.mkdir(parents=True, exist_ok=True)
 341:     tmp = dst.with_suffix(dst.suffix + ".tmp")
 342:     tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
 343:     os.replace(tmp, dst)
 344:     return {
 345:         "total": len(reels),
 346:         "rewritten": rewritten,
 347:         "kenburns_enabled": kenburns_enabled,
 348:         "used_ai": can_ai,
 349:         "output_path": str(dst),
 350:     }
 351: 
 352: 
 353: def recommend_batch_matches(
 354:     profile: profiles.ModelProfile,
 355:     images: list[str],
 356:     audios: list[str],
 357:     captions: list[str],
 358: ) -> dict:
 359:     """Indica combinações ideais de foto + áudio + legenda e dicas de performance."""
 360:     img_names = [Path(p).name for p in images]
 361:     aud_names = [Path(p).name for p in audios]
 362:     prompt = (
 363:         "Analise os arquivos disponíveis e recomende as melhores combinações de (imagem, áudio, legenda) "
 364:         "para maximizar retenção e conversão no Instagram/TikTok/Kwai.\n\n"
 365:         f"PERFIL:\n{_profile_context(profile)}\n\n"
 366:         f"IMAGENS ({len(img_names)}): {img_names}\n"
 367:         f"ÁUDIOS ({len(aud_names)}): {aud_names}\n"
 368:         f"LEGENDAS ({len(captions)}): {captions}\n\n"
 369:         "Retorne APENAS um JSON válido com:\n"
 370:         "{\n"
 371:         '  "combos": [{"image_idx": 0, "audio_idx": 0, "caption_idx": 0, "motivo": "..."}],\n'
 372:         '  "dicas": ["dica prática 1", "dica prática 2", "dica prática 3"]\n'
 373:         "}"
 374:     )
 375:     raw = _call_gemini(prompt)
 376:     m = raw[raw.find("{") : raw.rfind("}") + 1] if "{" in raw and "}" in raw else ""
 377:     if m:
 378:         try:
 379:             return json.loads(m)
 380:         except Exception:
 381:             pass
 382:     return {"combos": [], "dicas": [ig_skills.humanize_text(raw)]}
 383: 
 384: 
 385: def optimize_poster_queue(
 386:     profile: profiles.ModelProfile | None,
 387:     items: list[dict],
 388: ) -> dict:
 389:     """Otimiza legendas e 1º comentário dos itens da fila do Postador com foco em alcance, conversão e baixo risco."""
 390:     prof_ctx = _profile_context(profile) if profile else "Modelo: padrão (sem perfil selecionado)"
 391:     rules_blk = _mandatory_rules_block(profile) if profile else (
 392:         "- USE EMOJIS UNICODE REAIS (ex.: 🔗, 🔥, 🙈, 🤭).\n"
 393:         "- Evite termos banidos/shadowban; prefira linguagem natural do Instagram BR."
 394:     )
 395:     refs = _sample_reference_phrases(10)
 396:     ref_block = f"EXEMPLOS REAIS DE REFERÊNCIA:\n{refs}\n\n" if refs else ""
 397: 
 398:     payload_items = [
 399:         {"idx": i, "video": Path(str(it.get("video_path", ""))).name, "caption": it.get("caption", ""), "first_comment": it.get("first_comment", "")}
 400:         for i, it in enumerate(items)
 401:     ]
 402:     prompt = (
 403:         "Você é um estrategista de crescimento e conversão para Instagram Reels.\n"
 404:         "Otimize a legenda (caption) e o 1º comentário (first_comment) de cada vídeo abaixo para:\n"
 405:         "1) Aumentar retenção e comentários nos primeiros 125 caracteres da legenda;\n"
 406:         "2) Reduzir risco de shadowban (evite termos explícitos e 'link na bio' direto; prefira '🔗 l1nk na b1o' ou CTA sutil no 1º comentário);\n"
 407:         "3) Manter a voz e o nicho da modelo.\n\n"
 408:         f"PERFIL:\n{prof_ctx}\n\n"
 409:         f"REGRAS OBRIGATÓRIAS:\n{rules_blk}\n\n"
 410:         f"{ref_block}"
 411:         f"ITENS DA FILA:\n{json.dumps(payload_items, ensure_ascii=False)}\n\n"
 412:         "Retorne APENAS um JSON válido no formato:\n"
 413:         "{\n"
 414:         '  "items": [{"idx": 0, "caption": "...", "first_comment": "..."}],\n'
 415:         '  "dicas": ["dica 1", "dica 2"]\n'
 416:         "}"
 417:     )
 418:     raw = _call_gemini(prompt)
 419:     m = raw[raw.find("{") : raw.rfind("}") + 1] if "{" in raw and "}" in raw else ""
 420:     if not m:
 421:         return {"items": [], "dicas": [ig_skills.humanize_text(raw)]}
 422:     try:
 423:         parsed = json.loads(m)
 424:         out_items = []
 425:         for entry in parsed.get("items") or []:
 426:             if not isinstance(entry, dict):
 427:                 continue
 428:             cap = str(entry.get("caption", ""))
 429:             com = str(entry.get("first_comment", ""))
 430:             if profile is not None:
 431:                 cap = _enforce_user_emoji_rules(cap, profile)
 432:                 com = _enforce_user_emoji_rules(com, profile)
 433:             else:
 434:                 cap = ig_skills.humanize_text(cap)
 435:                 com = ig_skills.humanize_text(com)
 436:             out_items.append({"idx": entry.get("idx"), "caption": cap, "first_comment": com})
 437:         return {"items": out_items, "dicas": [ig_skills.humanize_text(str(d)) for d in (parsed.get("dicas") or [])]}
 438:     except Exception:
 439:         return {"items": [], "dicas": [ig_skills.humanize_text(raw)]}
 440: 
```

### Hotspot: Componentes comuns e Worker (`ui_common.py`)
#### `ui_common.py` (`L1–L467`)
```python
   1: """Componentes, tema e utilitários compartilhados pelas telas do Editor de Reels."""
   2: from __future__ import annotations
   3: 
   4: import json
   5: import os
   6: import traceback
   7: from pathlib import Path
   8: from typing import Any, Callable
   9: 
  10: import cv2
  11: import numpy as np
  12: from PySide6.QtCore import QObject, QRunnable, Qt, Signal
  13: from PySide6.QtGui import QIcon, QImage, QPixmap
  14: from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSlider, QVBoxLayout, QWidget
  15: 
  16: import core
  17: 
  18: APP_NAME = "Editor de Reels"
  19: PROJECT_DIR = Path(__file__).resolve().parent
  20: CONFIG_PATH = Path(os.environ.get("APPDATA", str(Path.home()))) / "EditorReels" / "config.json"
  21: 
  22: DEFAULTS: dict[str, Any] = {
  23:     "output": str(PROJECT_DIR / "Reels Editados"),
  24:     "pairing": "ordem",
  25:     "clean": True,
  26:     "watermark": {
  27:         "enabled": False,
  28:         "text": "",
  29:         "opacity": 45,
  30:         "size": 28,
  31:         "pos_y": 0.85,
  32:     },
  33: }
  34: 
  35: BG = "#0F1117"
  36: SURF = "#161922"
  37: SURF2 = "#1F2330"
  38: BORDER = "#2A2F3D"
  39: VIEWER = "#0B0D12"
  40: TEXT = "#F1F3F9"
  41: MUTED = "#8E94A5"
  42: FAINT = "#5B6070"
  43: ACCENT = "#3B82F6"
  44: ACCENT_HOVER = "#60A5FA"
  45: ACCENT_PRESSED = "#2563EB"
  46: YELLOW = "#F2B33D"
  47: LIME = "#34D399"
  48: RED = "#F87171"
  49: PINK = "#FF5DA2"
  50: 
  51: STYLESHEET = f"""
  52: * {{
  53:     font-family: 'Inter', 'Segoe UI Variable Text', 'Segoe UI', 'Cantarell', sans-serif;
  54:     font-size: 9.5pt;
  55:     color: {TEXT};
  56: }}
  57: QMainWindow, QWidget#central, QWidget#page {{
  58:     background: {BG};
  59: }}
  60: QFrame#sidebar {{
  61:     background: {SURF};
  62:     border-right: 1px solid {BORDER};
  63: }}
  64: QFrame#panel, QFrame#card {{
  65:     background: {SURF};
  66:     border: 1px solid {BORDER};
  67:     border-radius: 10px;
  68: }}
  69: QFrame#viewer {{
  70:     background: {VIEWER};
  71:     border: 1px solid {BORDER};
  72:     border-radius: 12px;
  73: }}
  74: QLabel {{
  75:     background: transparent;
  76: }}
  77: QLabel#h1 {{
  78:     font-size: 14pt;
  79:     font-weight: 700;
  80: }}
  81: QLabel#brand {{
  82:     font-size: 12.5pt;
  83:     font-weight: 700;
  84: }}
  85: QLabel#section {{
  86:     font-size: 9pt;
  87:     font-weight: 700;
  88:     color: {TEXT};
  89: }}
  90: QLabel#muted {{
  91:     color: {MUTED};
  92: }}
  93: QLabel#cap {{
  94:     font-size: 8.8pt;
  95:     color: {MUTED};
  96: }}
  97: QLabel#valpill {{
  98:     background: {VIEWER};
  99:     border: 1px solid {BORDER};
 100:     border-radius: 5px;
 101:     padding: 2px 7px;
 102:     font-size: 8.5pt;
 103:     color: {TEXT};
 104: }}
 105: QListWidget {{
 106:     background: {VIEWER};
 107:     border: 1px solid {BORDER};
 108:     outline: none;
 109:     border-radius: 8px;
 110:     padding: 4px;
 111: }}
 112: QListWidget::item {{
 113:     padding: 6px 8px;
 114:     border-radius: 6px;
 115:     margin: 2px 0;
 116: }}
 117: QListWidget::item:selected {{
 118:     background: rgba(59, 130, 246, 0.22);
 119:     border: 1px solid rgba(59, 130, 246, 0.55);
 120:     color: #FFFFFF;
 121: }}
 122: QListWidget::item:hover:!selected {{
 123:     background: {SURF2};
 124: }}
 125: QPushButton {{
 126:     background: {SURF2};
 127:     border: 1px solid {BORDER};
 128:     border-radius: 7px;
 129:     padding: 6px 9px;
 130:     font-weight: 600;
 131: }}
 132: QPushButton:hover {{
 133:     background: #272C3B;
 134:     border-color: #3A4154;
 135: }}
 136: QPushButton:disabled {{
 137:     color: {FAINT};
 138:     background: #1A1D26;
 139:     border-color: #242834;
 140: }}
 141: QPushButton:checked {{
 142:     background: {ACCENT};
 143:     border-color: {ACCENT};
 144:     color: #FFFFFF;
 145: }}
 146: QPushButton#primary {{
 147:     background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563EB, stop:1 #3B82F6);
 148:     border: 1px solid #3B82F6;
 149:     border-radius: 8px;
 150:     color: #FFFFFF;
 151:     font-weight: 700;
 152: }}
 153: QPushButton#primary:hover {{
 154:     background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3B82F6, stop:1 #60A5FA);
 155: }}
 156: QPushButton#primary:pressed {{
 157:     background: {ACCENT_PRESSED};
 158: }}
 159: QPushButton#gemini {{
 160:     background: #1A1F2E;
 161:     border: 1px solid #3B82F6;
 162:     border-radius: 8px;
 163:     padding: 8px 14px;
 164:     color: #DCE8FF;
 165:     font-weight: 600;
 166: }}
 167: QPushButton#gemini:hover {{
 168:     background: #222940;
 169:     border-color: #60A5FA;
 170: }}
 171: QPushButton#nav {{
 172:     text-align: left;
 173:     padding: 9px 11px;
 174:     background: transparent;
 175:     border: none;
 176:     border-radius: 8px;
 177:     color: {MUTED};
 178:     font-weight: 600;
 179: }}
 180: QPushButton#nav:hover {{
 181:     background: {SURF2};
 182:     color: {TEXT};
 183: }}
 184: QPushButton#nav:checked {{
 185:     background: rgba(59, 130, 246, 0.18);
 186:     border: 1px solid rgba(59, 130, 246, 0.45);
 187:     color: #93C5FD;
 188: }}
 189: QLineEdit, QTextEdit, QComboBox, QDoubleSpinBox {{
 190:     background: {VIEWER};
 191:     border: 1px solid {BORDER};
 192:     border-radius: 7px;
 193:     padding: 6px 9px;
 194: }}
 195: QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QDoubleSpinBox:focus {{
 196:     border-color: {ACCENT};
 197: }}
 198: QSlider::groove:horizontal {{
 199:     height: 4px;
 200:     background: #262B38;
 201:     border-radius: 2px;
 202: }}
 203: QSlider::sub-page:horizontal {{
 204:     background: {ACCENT};
 205:     border-radius: 2px;
 206: }}
 207: QSlider::handle:horizontal {{
 208:     background: #FFFFFF;
 209:     border: 2px solid {ACCENT};
 210:     width: 12px;
 211:     height: 12px;
 212:     margin: -5px 0;
 213:     border-radius: 7px;
 214: }}
 215: QSlider::handle:horizontal:hover {{
 216:     background: #E0ECFF;
 217: }}
 218: QTabWidget::pane {{
 219:     border: none;
 220:     background: transparent;
 221: }}
 222: QTabWidget#underline QTabBar::tab {{
 223:     background: transparent;
 224:     color: {MUTED};
 225:     padding: 8px 14px;
 226:     border: none;
 227:     border-bottom: 2px solid transparent;
 228:     font-weight: 600;
 229: }}
 230: QTabWidget#underline QTabBar::tab:selected {{
 231:     color: {TEXT};
 232:     border-bottom: 2px solid {ACCENT};
 233: }}
 234: QTabWidget#underline QTabBar::tab:hover:!selected {{
 235:     color: #CBD5E1;
 236: }}
 237: QTabWidget#segmented QTabBar {{
 238:     background: {VIEWER};
 239:     border: 1px solid {BORDER};
 240:     border-radius: 8px;
 241: }}
 242: QTabWidget#segmented QTabBar::tab {{
 243:     background: transparent;
 244:     color: {MUTED};
 245:     padding: 7px 16px;
 246:     margin: 3px;
 247:     border-radius: 6px;
 248:     font-weight: 600;
 249: }}
 250: QTabWidget#segmented QTabBar::tab:selected {{
 251:     background: {SURF2};
 252:     color: {TEXT};
 253:     border: 1px solid #3A4154;
 254: }}
 255: QScrollArea, QScrollArea > QWidget > QWidget {{
 256:     background: transparent;
 257:     border: none;
 258: }}
 259: QScrollBar:vertical {{
 260:     background: transparent;
 261:     width: 7px;
 262:     margin: 2px 0;
 263: }}
 264: QScrollBar::handle:vertical {{
 265:     background: {BORDER};
 266:     border-radius: 3px;
 267:     min-height: 24px;
 268: }}
 269: QScrollBar::handle:vertical:hover {{
 270:     background: {FAINT};
 271: }}
 272: QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
 273: QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
 274:     background: transparent;
 275:     height: 0px;
 276: }}
 277: QSplitter::handle {{
 278:     background: {BORDER};
 279:     width: 1px;
 280: }}
 281: QProgressBar {{
 282:     background: {VIEWER};
 283:     border: 1px solid {BORDER};
 284:     border-radius: 5px;
 285:     text-align: center;
 286:     height: 10px;
 287:     font-size: 8pt;
 288: }}
 289: QProgressBar::chunk {{
 290:     background: {ACCENT};
 291:     border-radius: 4px;
 292: }}
 293: QLabel#badge_ok {{
 294:     background: rgba(63, 191, 127, 0.18);
 295:     color: {LIME};
 296:     border-radius: 9px;
 297:     padding: 2px 10px;
 298:     font-weight: 700;
 299:     font-size: 8.5pt;
 300: }}
 301: QLabel#badge_warn {{
 302:     background: rgba(242, 179, 61, 0.18);
 303:     color: {YELLOW};
 304:     border-radius: 9px;
 305:     padding: 2px 10px;
 306:     font-weight: 700;
 307:     font-size: 8.5pt;
 308: }}
 309: QLabel#badge_bad {{
 310:     background: rgba(239, 91, 91, 0.18);
 311:     color: {RED};
 312:     border-radius: 9px;
 313:     padding: 2px 10px;
 314:     font-weight: 700;
 315:     font-size: 8.5pt;
 316: }}
 317: QLabel#badge_neutral {{
 318:     background: {SURF2};
 319:     color: {MUTED};
 320:     border-radius: 9px;
 321:     padding: 2px 10px;
 322:     font-weight: 700;
 323:     font-size: 8.5pt;
 324: }}
 325: """
 326: 
 327: 
 328: def load_config() -> dict[str, Any]:
 329:     cfg = json.loads(json.dumps(DEFAULTS))
 330:     try:
 331:         if CONFIG_PATH.exists():
 332:             loaded = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
 333:             if isinstance(loaded, dict):
 334:                 wm = loaded.get("watermark")
 335:                 cfg.update({k: v for k, v in loaded.items() if k != "watermark"})
 336:                 if isinstance(wm, dict):
 337:                     cfg["watermark"].update(wm)
 338:     except Exception:
 339:         pass
 340:     return cfg
 341: 
 342: 
 343: def save_config(cfg: dict[str, Any]) -> None:
 344:     try:
 345:         CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
 346:         CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
 347:     except Exception:
 348:         pass
 349: 
 350: 
 351: def to_qimage(bgr: np.ndarray) -> QImage:
 352:     rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
 353:     h, w, ch = rgb.shape
 354:     return QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()
 355: 
 356: 
 357: def thumb_icon(bgr: np.ndarray, w: int = 44, h: int = 62) -> QIcon:
 358:     fitted = core.fit_photo(bgr, w, h, mode="cover")
 359:     return QIcon(QPixmap.fromImage(to_qimage(fitted)))
 360: 
 361: 
 362: class Signals(QObject):
 363:     done = Signal(object)
 364:     failed = Signal(str)
 365:     progress = Signal(float)
 366: 
 367: 
 368: class Worker(QRunnable):
 369:     def __init__(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
 370:         super().__init__()
 371:         self.fn = fn
 372:         self.args = args
 373:         self.kwargs = kwargs
 374:         self.signals = Signals()
 375: 
 376:     def run(self) -> None:
 377:         try:
 378:             res = self.fn(*self.args, **self.kwargs)
 379:             self.signals.done.emit(res)
 380:         except Exception as exc:
 381:             traceback.print_exc()
 382:             self.signals.failed.emit(str(exc))
 383: 
 384: 
 385: def badge(text: str, kind: str = "neutral") -> QLabel:
 386:     """Selo arredondado colorido (ex.: 'Pronto', 'Processando...', '92/100').
 387: 
 388:     kind: "ok" (verde), "warn" (amarelo), "bad" (vermelho) ou "neutral" (cinza).
 389:     """
 390:     lbl = QLabel(text)
 391:     lbl.setObjectName(f"badge_{kind}" if kind in ("ok", "warn", "bad") else "badge_neutral")
 392:     return lbl
 393: 
 394: 
 395: def score_badge_kind(score: int, good: int = 70, ok: int = 40) -> str:
 396:     """Decide a cor do selo a partir de uma pontuação 0-100 (mais alto = melhor)."""
 397:     if score >= good:
 398:         return "ok"
 399:     if score >= ok:
 400:         return "warn"
 401:     return "bad"
 402: 
 403: 
 404: def card(title: str) -> tuple[QFrame, QVBoxLayout]:
 405:     frame = QFrame()
 406:     frame.setObjectName("card")
 407:     lay = QVBoxLayout(frame)
 408:     lay.setContentsMargins(12, 10, 12, 12)
 409:     lay.setSpacing(8)
 410:     lbl = QLabel(title)
 411:     lbl.setObjectName("section")
 412:     lay.addWidget(lbl)
 413:     return frame, lay
 414: 
 415: 
 416: class SliderRow(QWidget):
 417:     """Rótulo + valor ao vivo + slider com escala configurável."""
 418: 
 419:     def __init__(
 420:         self,
 421:         label: str,
 422:         minimum: float,
 423:         maximum: float,
 424:         value: float,
 425:         step: float = 1.0,
 426:         fmt: str = "{:.0f}",
 427:         tooltip: str = "",
 428:         parent: QWidget | None = None,
 429:     ) -> None:
 430:         super().__init__(parent)
 431:         self.step = step
 432:         self.fmt = fmt
 433: 
 434:         lay = QVBoxLayout(self)
 435:         lay.setContentsMargins(0, 0, 0, 0)
 436:         lay.setSpacing(2)
 437: 
 438:         top = QHBoxLayout()
 439:         lbl = QLabel(label)
 440:         lbl.setObjectName("cap")
 441:         self.val = QLabel()
 442:         self.val.setObjectName("valpill")
 443:         self.val.setMinimumWidth(44)
 444:         self.val.setAlignment(Qt.AlignmentFlag.AlignCenter)
 445:         top.addWidget(lbl)
 446:         top.addStretch()
 447:         top.addWidget(self.val)
 448:         lay.addLayout(top)
 449: 
 450:         self.s = QSlider(Qt.Orientation.Horizontal)
 451:         self.s.setRange(int(round(minimum / step)), int(round(maximum / step)))
 452:         self.s.setValue(int(round(value / step)))
 453:         self.s.valueChanged.connect(self._upd)
 454:         if tooltip:
 455:             self.setToolTip(tooltip)
 456:         lay.addWidget(self.s)
 457:         self._upd()
 458: 
 459:     def _upd(self) -> None:
 460:         self.val.setText(self.fmt.format(self.value()))
 461: 
 462:     def value(self) -> float:
 463:         return round(self.s.value() * self.step, 4)
 464: 
 465:     def setValue(self, v: float) -> None:
 466:         self.s.setValue(int(round(v / self.step)))
 467:         self._upd()
```

### Hotspot: Persistência atômica `.reelsproj` (`projeto.py`)
#### `projeto.py` (`L1–L223`)
```python
   1: """Projeto de edição do Editor de Reels (.reelsproj).
   2: 
   3: Um projeto guarda, para cada Reels, tudo o que foi decidido na edição: qual foto nova
   4: entra, até onde vai a foto (corte), as caixas da frase, a frase revisada, os emojis
   5: originais recortados (desenho do iPhone) e o estilo. Ao abrir o projeto no app, os vídeos
   6: e as fotos voltam exatamente como foram editados.
   7: 
   8: Formato: JSON (UTF-8) com caminhos RELATIVOS à pasta do arquivo .reelsproj, para que o
   9: mesmo projeto funcione em qualquer computador depois de um `git pull`.
  10: """
  11: from __future__ import annotations
  12: 
  13: import json
  14: import os
  15: import re
  16: from dataclasses import asdict, fields
  17: from pathlib import Path
  18: from typing import Callable
  19: 
  20: import core
  21: 
  22: FORMATO = "editor-de-reels/projeto"
  23: VERSAO = 1
  24: EXTENSAO = ".reelsproj"
  25: 
  26: _TEXT_FIELDS = {f.name for f in fields(core.TextSettings)}
  27: 
  28: _BLOCKED_EMOJIS = ("🐍", "🐸", "👌🏻", "🐣")
  29: _LEET_WORD_MAP = {
  30:     "b10": "bio",
  31:     "su4": "sua",
  32:     "va1": "vai",
  33:     "b0c@": "boca",
  34:     "tam@nh": "tamanho",
  35:     "cmsinh@": "camisinha",
  36:     "p4l_": "isso",
  37:     "p_4l": "isso",
  38:     "g0z0l": "gozou",
  39:     "trnz": "transa",
  40:     "gzd": "gostosa",
  41:     "gstz": "gostosa",
  42:     "menin0": "menino",
  43:     "minh4": "minha",
  44:     "tom4ndo": "tomando",
  45: }
  46: _LEET_INLINE_RE = re.compile(r"\b[a-zA-ZçÇãõáéíóúâêô]+[0-9@_][a-zA-Z0-9@_çÇãõáéíóúâêô]*\b")
  47: 
  48: 
  49: def has_leetspeak_or_spam(text: str) -> bool:
  50:     if not text:
  51:         return False
  52:     if any(em in text for em in _BLOCKED_EMOJIS):
  53:         return True
  54:     low = text.lower()
  55:     if any(k in low for k in _LEET_WORD_MAP):
  56:         return True
  57:     return bool(_LEET_INLINE_RE.search(text))
  58: 
  59: 
  60: def sanitize_hook_phrase(text: str) -> str:
  61:     """Remove leetspeak e emojis de gatilho preservando quebras de linha e pontuação."""
  62:     if not text:
  63:         return ""
  64:     out = text
  65:     for em in _BLOCKED_EMOJIS:
  66:         out = out.replace(em, "")
  67:     for bad, clean in _LEET_WORD_MAP.items():
  68:         out = re.sub(re.escape(bad), clean, out, flags=re.IGNORECASE)
  69:     lines = [re.sub(r"[ \t]{2,}", " ", ln).strip() for ln in out.splitlines()]
  70:     return "\n".join(ln for ln in lines if ln).strip()
  71: 
  72: 
  73: def _rel(path: str, base: Path) -> str:
  74:     if not path:
  75:         return ""
  76:     try:
  77:         return Path(os.path.relpath(Path(path).resolve(), base.resolve())).as_posix()
  78:     except ValueError:  # outro disco no Windows
  79:         return Path(path).as_posix()
  80: 
  81: 
  82: def _abs(path: str, base: Path) -> str:
  83:     if not path:
  84:         return ""
  85:     p = Path(path)
  86:     return str(p if p.is_absolute() else (base / p).resolve())
  87: 
  88: 
  89: def job_to_dict(job: core.Job, base: Path, extra: dict | None = None) -> dict:
  90:     t = asdict(job.text)
  91:     t["boxes"] = [list(map(int, b)) for b in job.text.boxes]
  92:     t["layouts"] = [{k: v for k, v in lay.items() if not k.startswith("_")} for lay in job.text.layouts]
  93:     d = {
  94:         "reel": _rel(job.reel, base),
  95:         "photo": _rel(job.photo, base),
  96:         "cut": round(float(job.cut), 3),
  97:         "fit": job.fit,
  98:         "pos_y": job.pos_y,
  99:         "kenburns": job.kenburns,
 100:         "text": t,
 101:     }
 102:     if extra:
 103:         d.update(extra)
 104:     return d
 105: 
 106: 
 107: def job_from_dict(d: dict, base: Path) -> core.Job:
 108:     t = {k: v for k, v in (d.get("text") or {}).items() if k in _TEXT_FIELDS}
 109:     for k in ("key_color", "color"):
 110:         if k in t and t[k] is not None:
 111:             t[k] = tuple(t[k])
 112:     t["boxes"] = [tuple(int(v) for v in b) for b in t.get("boxes", [])]
 113:     return core.Job(
 114:         reel=_abs(str(d.get("reel", "")), base),
 115:         photo=_abs(str(d.get("photo", "")), base),
 116:         cut=float(d.get("cut", 2.0)),
 117:         fit=d.get("fit", "cover"),
 118:         pos_y=float(d.get("pos_y", 0.5)),
 119:         kenburns=bool(d.get("kenburns", False)),
 120:         text=core.TextSettings(**t),
 121:     )
 122: 
 123: 
 124: def salvar(path: str | Path, jobs: list[core.Job], extras: list[dict] | None = None, info: dict | None = None) -> None:
 125:     """Grava o projeto. `extras[i]` vai junto do Reels i (ex.: notas da revisão)."""
 126:     path = Path(path)
 127:     path.parent.mkdir(parents=True, exist_ok=True)
 128:     base = path.parent
 129:     data = {
 130:         "formato": FORMATO,
 131:         "versao": VERSAO,
 132:         "info": info or {},
 133:         "reels": [job_to_dict(j, base, (extras[i] if extras and i < len(extras) else None)) for i, j in enumerate(jobs)],
 134:     }
 135:     tmp = path.with_suffix(path.suffix + ".tmp")
 136:     tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
 137:     os.replace(tmp, path)
 138: 
 139: 
 140: def carregar(path: str | Path) -> tuple[list[core.Job], list[dict], dict]:
 141:     """Lê o projeto. Devolve (jobs, dados crus de cada Reels, info do projeto)."""
 142:     path = Path(path)
 143:     data = json.loads(path.read_text(encoding="utf-8"))
 144:     if data.get("formato") != FORMATO:
 145:         raise ValueError("Este arquivo não é um projeto do Editor de Reels.")
 146:     if int(data.get("versao", 0)) > VERSAO:
 147:         raise ValueError("Projeto feito numa versão mais nova do app. Dê git pull.")
 148:     base = path.parent
 149:     raw = data.get("reels", [])
 150:     return [job_from_dict(d, base) for d in raw], raw, data.get("info", {})
 151: 
 152: 
 153: def processar_ganchos_reelsproj(
 154:     src_path: str | Path,
 155:     dst_path: str | Path | None = None,
 156:     phrases_by_index: dict[int, str] | None = None,
 157:     phrase_updater: Callable[[int, dict], str | None] | None = None,
 158:     min_cut_kenburns: float = 3.5,
 159:     sanitize: bool = True,
 160: ) -> dict:
 161:     """Atualiza ganchos (`text.phrase`) e `kenburns` em lote mantendo boxes, layouts, fontes, cores e mídias intactos.
 162: 
 163:     Garante `text.rewrite = True`, `kenburns = True` quando `cut >= min_cut_kenburns`,
 164:     limpeza anti-leetspeak opcional e escrita atômica (`.tmp` + `os.replace()`).
 165:     """
 166:     src = Path(src_path)
 167:     dst = Path(dst_path) if dst_path else src
 168:     data = json.loads(src.read_text(encoding="utf-8"))
 169:     if data.get("formato") != FORMATO:
 170:         raise ValueError("Este arquivo não é um projeto do Editor de Reels.")
 171: 
 172:     reels = data.get("reels") or []
 173:     kenburns_ativados = 0
 174:     frases_atualizadas = 0
 175:     leetspeak_removidos = 0
 176: 
 177:     for idx, item in enumerate(reels):
 178:         if not isinstance(item, dict):
 179:             continue
 180: 
 181:         cut_val = float(item.get("cut", 0.0) or 0.0)
 182:         if cut_val >= min_cut_kenburns and not bool(item.get("kenburns", False)):
 183:             item["kenburns"] = True
 184:             kenburns_ativados += 1
 185: 
 186:         text_cfg = dict(item.get("text") or {})
 187:         old_phrase = str(text_cfg.get("phrase", ""))
 188:         new_phrase: str | None = None
 189: 
 190:         if phrases_by_index is not None and idx in phrases_by_index:
 191:             new_phrase = str(phrases_by_index[idx])
 192:         elif phrase_updater is not None:
 193:             cand = phrase_updater(idx, item)
 194:             if cand is not None:
 195:                 new_phrase = str(cand)
 196: 
 197:         target_phrase = old_phrase if new_phrase is None else new_phrase
 198:         if sanitize and has_leetspeak_or_spam(target_phrase):
 199:             cleaned = sanitize_hook_phrase(target_phrase)
 200:             if cleaned != target_phrase:
 201:                 leetspeak_removidos += 1
 202:             target_phrase = cleaned
 203: 
 204:         if target_phrase != old_phrase or new_phrase is not None:
 205:             text_cfg["phrase"] = target_phrase
 206:             frases_atualizadas += 1
 207: 
 208:         text_cfg["rewrite"] = True
 209:         item["text"] = text_cfg
 210: 
 211:     data["reels"] = reels
 212:     dst.parent.mkdir(parents=True, exist_ok=True)
 213:     tmp = dst.with_suffix(dst.suffix + ".tmp")
 214:     tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
 215:     os.replace(tmp, dst)
 216: 
 217:     return {
 218:         "total": len(reels),
 219:         "kenburns_ativados": kenburns_ativados,
 220:         "frases_atualizadas": frases_atualizadas,
 221:         "leetspeak_removidos": leetspeak_removidos,
 222:         "output_path": str(dst),
 223:     }
```

### Hotspot: Renderização `preview`, encoders, CFR `sanitize_fps`, `exiftool_clean` e `render` (`core.py`)
#### `core.py` (`L1850–L2235`)
```python
1850: 
1851: def preview(job: Job, t: float, wm: Watermark | None = None, photo_cache: dict[str, np.ndarray] | None = None) -> tuple[np.ndarray | None, np.ndarray | None]:
1852:     """Retorna (quadro original, quadro resultado) no instante t."""
1853:     info = job.info or probe(job.reel)
1854:     orig = read_frame(job.reel, t)
1855:     if orig is None:
1856:         return None, None
1857:     if t > job.cut or not job.photo:
1858:         res = orig.copy()
1859:     else:
1860:         cache = photo_cache if photo_cache is not None else _PHOTO_CACHE
1861:         if job.photo not in cache:
1862:             cache[job.photo] = load_photo(job.photo)
1863:         zoom = 1.0 + (0.06 * (t / max(0.01, job.cut))) if job.kenburns else 1.0
1864:         bg = fit_photo(cache[job.photo], info.width, info.height, job.fit, job.pos_y, zoom=zoom)
1865:         layer = _job_layer(info, job.text)
1866:         with_out = resolve_outline(orig, job.text) if job.text.mode == "copy" else False
1867:         res = compose(bg, orig, job.text, layer, with_out)
1868: 
1869:     if wm and wm.enabled:
1870:         res = apply_layer(res, render_watermark(info.width, info.height, wm))
1871:     return orig, res
1872: 
1873: 
1874: def video_encoder() -> list[str]:
1875:     """Escolhe o codificador de vídeo mais rápido disponível nesta máquina (incluindo fallback p/ Fedora ffmpeg-free)."""
1876:     global _ENCODER_CACHE
1877:     if _ENCODER_CACHE is not None:
1878:         return list(_ENCODER_CACHE)
1879: 
1880:     sw_fallbacks = ("libx264", "libopenh264", "mpeg4")
1881:     candidates = sw_fallbacks if os.environ.get("EDITOR_REELS_CPU") == "1" else (*_HW_ENCODERS, *sw_fallbacks)
1882: 
1883:     for enc in candidates:
1884:         opts = _encoder_opts(enc)
1885:         cmd = [FFMPEG, "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=320x240:d=0.3", *opts, "-f", "null", "-"]
1886:         try:
1887:             r = subprocess.run(cmd, capture_output=True, creationflags=NO_WINDOW, timeout=8)
1888:             if r.returncode == 0:
1889:                 _ENCODER_CACHE = opts
1890:                 return list(opts)
1891:         except Exception:
1892:             pass
1893:     _ENCODER_CACHE = _encoder_opts("libx264")
1894:     return list(_ENCODER_CACHE)
1895: 
1896: 
1897: def _encoder_opts(enc: str, crf: int = 19) -> list[str]:
1898:     if enc == "h264_nvenc":
1899:         return ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", str(crf), "-b:v", "0", "-profile:v", "high", "-pix_fmt", "yuv420p"]
1900:     if enc == "h264_qsv":
1901:         return ["-c:v", "h264_qsv", "-preset", "faster", "-global_quality", str(crf), "-pix_fmt", "nv12"]
1902:     if enc == "h264_amf":
1903:         return ["-c:v", "h264_amf", "-quality", "speed", "-rc", "cqp", "-qp_i", str(crf), "-qp_p", str(crf), "-pix_fmt", "yuv420p"]
1904:     if enc == "libopenh264":
1905:         return ["-c:v", "libopenh264", "-b:v", "6M", "-pix_fmt", "yuv420p"]
1906:     if enc == "mpeg4":
1907:         return ["-c:v", "mpeg4", "-q:v", "3", "-pix_fmt", "yuv420p"]
1908:     return ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p"]
1909: 
1910: 
1911: _SW_ENCODER_CACHE: list[str] | None = None
1912: _STD_FPS_VALUES = (23.976, 24.0, 25.0, 29.97, 30.0, 50.0, 59.94, 60.0)
1913: 
1914: 
1915: def sanitize_fps(fps: float | None, default: float = 30.0) -> float:
1916:     """Normaliza FPS para um valor CFR limpo e suportado por encoders HW (ex.: h264_qsv)."""
1917:     try:
1918:         val = float(fps or default)
1919:     except Exception:
1920:         val = default
1921:     if not (val > 0.0) or val != val:
1922:         return default
1923:     val = max(15.0, min(60.0, val))
1924:     nearest = min(_STD_FPS_VALUES, key=lambda std: abs(val - std))
1925:     if abs(val - nearest) <= 0.15:
1926:         return nearest
1927:     return round(val, 2)
1928: 
1929: 
1930: def sw_video_encoder() -> list[str]:
1931:     """Escolhe o melhor codificador por software (CPU) disponível para fallback seguro."""
1932:     global _SW_ENCODER_CACHE
1933:     if _SW_ENCODER_CACHE is not None:
1934:         return list(_SW_ENCODER_CACHE)
1935:     for enc in ("libx264", "libopenh264", "mpeg4"):
1936:         opts = _encoder_opts(enc)
1937:         cmd = [FFMPEG, "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=320x240:d=0.3", *opts, "-f", "null", "-"]
1938:         try:
1939:             r = subprocess.run(cmd, capture_output=True, creationflags=NO_WINDOW, timeout=8)
1940:             if r.returncode == 0:
1941:                 _SW_ENCODER_CACHE = opts
1942:                 return list(opts)
1943:         except Exception:
1944:             pass
1945:     _SW_ENCODER_CACHE = _encoder_opts("libx264")
1946:     return list(_SW_ENCODER_CACHE)
1947: 
1948: 
1949: def is_hw_encoder(args: list[str]) -> bool:
1950:     return any(enc in args for enc in _HW_ENCODERS)
1951: 
1952: 
1953: def encode_args(clean: bool = True) -> list[str]:
1954:     args = [*video_encoder(), "-movflags", "+faststart"]
1955:     if clean:
1956:         args += ["-map_metadata", "-1", "-map_chapters", "-1"]
1957:     return args
1958: 
1959: 
1960: def sw_encode_args(clean: bool = True) -> list[str]:
1961:     args = [*sw_video_encoder(), "-movflags", "+faststart"]
1962:     if clean:
1963:         args += ["-map_metadata", "-1", "-map_chapters", "-1"]
1964:     return args
1965: 
1966: 
1967: def _blank_compressor_name(path: str | Path) -> None:
1968:     """Zera o nome do codificador (ex.: 'Lavc libx264') no cabeçalho MP4/MOV."""
1969:     try:
1970:         with open(path, "r+b") as f:
1971:             data = f.read()
1972:             for marker in (b"Lavc", b"Lavf", b"x264"):
1973:                 idx = 0
1974:                 while True:
1975:                     pos = data.find(marker, idx)
1976:                     if pos == -1:
1977:                         break
1978:                     end = pos
1979:                     while end < len(data) and 32 <= data[end] < 127 and (end - pos) < 48:
1980:                         end += 1
1981:                     f.seek(pos)
1982:                     f.write(b" " * (end - pos))
1983:                     idx = end
1984:     except OSError:
1985:         pass
1986: 
1987: 
1988: def exiftool_clean(path: str | Path) -> None:
1989:     """Segunda passada de limpeza com ExifTool para remover tags remanescentes."""
1990:     _blank_compressor_name(path)
1991:     if not EXIFTOOL:
1992:         return
1993:     subprocess.run(
1994:         [EXIFTOOL, "-all=", "-overwrite_original", "-q", str(path)],
1995:         capture_output=True,
1996:         creationflags=NO_WINDOW,
1997:     )
1998: 
1999: 
2000: def read_metadata(path: str | Path) -> dict[str, str]:
2001:     """Lê tags visíveis pelo ExifTool (útil para inspeção antes/depois)."""
2002:     if not EXIFTOOL:
2003:         return {}
2004:     res = subprocess.run(
2005:         [EXIFTOOL, "-j", "-G1", "-a", str(path)],
2006:         capture_output=True, text=True, encoding="utf-8", errors="ignore",
2007:         creationflags=NO_WINDOW,
2008:     )
2009:     try:
2010:         arr = json.loads(res.stdout or "[]")
2011:         if not arr:
2012:             return {}
2013:         return {k: str(v) for k, v in arr[0].items() if not k.startswith("SourceFile")}
2014:     except Exception:
2015:         return {}
2016: 
2017: 
2018: def probe_codec(path: str | Path) -> str:
2019:     res = subprocess.run(
2020:         [FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_name", "-of", "csv=p=0", str(path)],
2021:         capture_output=True, text=True, encoding="utf-8", errors="ignore",
2022:         creationflags=NO_WINDOW,
2023:     )
2024:     return (res.stdout or "").strip().lower()
2025: 
2026: 
2027: def clean_video(src: str | Path, dst: str | Path) -> None:
2028:     """Limpeza completa de vídeo sem recodificar (cópia de fluxos + remoção de metadados)."""
2029:     dst_p = Path(dst)
2030:     dst_p.parent.mkdir(parents=True, exist_ok=True)
2031:     codec = probe_codec(src)
2032:     base_cmd = [
2033:         FFMPEG, "-y", "-v", "error", "-i", str(src),
2034:         "-map", "0:v:0", "-map", "0:a?",
2035:         "-c", "copy",
2036:         "-map_metadata", "-1", "-map_chapters", "-1",
2037:         "-fflags", "+bitexact",
2038:         "-metadata:s:v", "handler_name=",
2039:         "-metadata:s:a", "handler_name=",
2040:         "-movflags", "+faststart",
2041:     ]
2042:     cmd = [*base_cmd, "-bsf:v", "filter_units=remove_types=6", str(dst_p)] if codec == "h264" else [*base_cmd, str(dst_p)]
2043:     res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
2044:     if res.returncode != 0 and codec == "h264":
2045:         res = subprocess.run([*base_cmd, str(dst_p)], capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
2046:     if res.returncode != 0:
2047:         raise RuntimeError(res.stderr or "ffmpeg falhou")
2048:     exiftool_clean(dst_p)
2049: 
2050: 
2051: def clean_image(src: str | Path, dst: str | Path) -> None:
2052:     """Regrava pixels da imagem sem EXIF/GPS/software e limpa via ExifTool."""
2053:     dst_p = Path(dst)
2054:     dst_p.parent.mkdir(parents=True, exist_ok=True)
2055:     with Image.open(src) as im:
2056:         im = ImageOps.exif_transpose(im)
2057:         fmt = "PNG" if dst_p.suffix.lower() == ".png" else "JPEG"
2058:         if fmt == "JPEG" and "A" in im.getbands():
2059:             im = im.convert("RGB")
2060:         clean_im = Image.frombytes(im.mode, im.size, im.tobytes())
2061:         clean_im.save(dst_p, format=fmt, quality=95)
2062:     exiftool_clean(dst_p)
2063: 
2064: 
2065: def clean_name(out_dir: str | Path, src: str | Path) -> Path:
2066:     src_p = Path(src)
2067:     ext = ".mp4" if src_p.suffix.lower() in VIDEO_EXT else (".png" if src_p.suffix.lower() == ".png" else ".jpg")
2068:     cand = Path(out_dir) / f"{src_p.stem}_limpo{ext}"
2069:     n = 2
2070:     while cand.exists():
2071:         cand = Path(out_dir) / f"{src_p.stem}_limpo_{n}{ext}"
2072:         n += 1
2073:     return cand
2074: 
2075: 
2076: def pair_photos(reels: list, photos: list[str], mode: str = "ordem") -> list[tuple[object, str]]:
2077:     """Distribui fotos entre os Reels: 'ordem', 'aleatoria' ou 'todas'."""
2078:     if not reels or not photos:
2079:         return []
2080:     if mode == "todas":
2081:         return [(r, p) for r in reels for p in photos]
2082:     if mode == "aleatoria":
2083:         pool = list(photos)
2084:         out = []
2085:         for r in reels:
2086:             if not pool:
2087:                 pool = list(photos)
2088:             choice = random.choice(pool)
2089:             pool.remove(choice)
2090:             out.append((r, choice))
2091:         return out
2092:     return [(r, photos[i % len(photos)]) for i, r in enumerate(reels)]
2093: 
2094: 
2095: def output_name(out_dir: str | Path, reel_path: str | Path, photo_path: str | Path) -> Path:
2096:     r_stem = Path(reel_path).stem
2097:     p_stem = Path(photo_path).stem
2098:     cand = Path(out_dir) / f"{r_stem}__{p_stem}.mp4"
2099:     n = 2
2100:     while cand.exists():
2101:         cand = Path(out_dir) / f"{r_stem}__{p_stem}_{n}.mp4"
2102:         n += 1
2103:     return cand
2104: 
2105: 
2106: def render(
2107:     job: Job,
2108:     out_path: str | Path,
2109:     wm: Watermark | None = None,
2110:     clean: bool = True,
2111:     progress_cb: Callable[[float], None] | None = None,
2112:     cancel_cb: Callable[[], bool] | None = None,
2113: ) -> Path:
2114:     """Gera o Reels final: intro com foto nova + restante do vídeo original + áudio original."""
2115:     info = job.info or probe(job.reel)
2116:     # Foto até o fim (Reels todo parado): o vídeo inteiro vira a foto nova, sem emenda.
2117:     fps = sanitize_fps(info.fps or 30.0)
2118:     fps_s = f"{fps:.3f}"
2119:     full = bool(info.duration) and job.cut >= info.duration - 0.15
2120:     max_cut = max(0.01, info.duration - 0.05) if info.duration else max(0.01, job.cut)
2121:     cut = info.duration if full else max(0.01, min(job.cut, max_cut))
2122:     photo_bgr = load_photo(job.photo)
2123:     text_layer = _job_layer(info, job.text)
2124: 
2125:     out_p = Path(out_path)
2126:     out_p.parent.mkdir(parents=True, exist_ok=True)
2127:     tmp_dir = Path(tempfile.mkdtemp(prefix="reels_"))
2128:     intro_path = tmp_dir / "intro.mkv"
2129: 
2130:     try:
2131:         total_intro = max(1, int(round(cut * fps)))
2132:         enc_cmd = [
2133:             FFMPEG, "-y", "-v", "error",
2134:             "-f", "rawvideo", "-pix_fmt", "bgr24",
2135:             "-s", f"{info.width}x{info.height}", "-r", fps_s,
2136:             "-i", "-",
2137:             "-c:v", "libx264", "-preset", "ultrafast", "-crf", "10", "-pix_fmt", "yuv420p",
2138:             str(intro_path),
2139:         ]
2140:         enc_proc = subprocess.Popen(enc_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NO_WINDOW)
2141:         assert enc_proc.stdin is not None
2142: 
2143:         cache = ComposeCache()
2144:         with_out: bool | None = None
2145:         vf = f"fps={fps_s},scale={info.width}:{info.height}"
2146:         # Para durações ultracurtas (ex.: 0.01s = 1 frame para capa), garante leitura de pelo menos 1 frame
2147:         read_dur = max(cut, 2.0 / fps)
2148:         frames_gen = _ffmpeg_frames(job.reel, info.width, info.height, vf, extra_args=["-t", f"{read_dur:.4f}"])
2149:         written = 0
2150:         for idx, orig in enumerate(frames_gen):
2151:             if written >= total_intro:
2152:                 break
2153:             if cancel_cb and cancel_cb():
2154:                 enc_proc.kill()
2155:                 raise Cancelled()
2156:             if with_out is None:
2157:                 with_out = resolve_outline(orig, job.text) if job.text.mode == "copy" else False
2158:             zoom = 1.0 + (0.06 * (idx / max(1, total_intro - 1))) if (job.kenburns and total_intro > 1) else 1.0
2159:             bg = fit_photo(photo_bgr, info.width, info.height, job.fit, job.pos_y, zoom=zoom)
2160:             frame = cache.compose(bg, orig, job.text, text_layer, with_out)
2161:             enc_proc.stdin.write(frame.tobytes())
2162:             written += 1
2163:             if progress_cb:
2164:                 progress_cb(min(0.6, 0.6 * (written / total_intro)))
2165: 
2166:         # Fallback defensivo caso _ffmpeg_frames não retorne frame em cut ultracurto
2167:         if written == 0:
2168:             orig0 = read_frame(job.reel, 0.0)
2169:             if orig0 is None:
2170:                 orig0 = np.zeros((info.height, info.width, 3), dtype=np.uint8)
2171:             elif orig0.shape[1] != info.width or orig0.shape[0] != info.height:
2172:                 orig0 = cv2.resize(orig0, (info.width, info.height))
2173:             with_out = resolve_outline(orig0, job.text) if job.text.mode == "copy" else False
2174:             bg = fit_photo(photo_bgr, info.width, info.height, job.fit, job.pos_y, zoom=1.0)
2175:             frame = cache.compose(bg, orig0, job.text, text_layer, with_out)
2176:             enc_proc.stdin.write(frame.tobytes())
2177:             written = 1
2178: 
2179:         while written < total_intro and cache.last_out is not None:
2180:             enc_proc.stdin.write(cache.last_out.tobytes())
2181:             written += 1
2182: 
2183:         enc_proc.stdin.close()
2184:         stderr_bytes = enc_proc.stderr.read() if enc_proc.stderr else b""
2185:         if enc_proc.wait() != 0:
2186:             raise RuntimeError(f"Falha ao montar a parte da foto: {stderr_bytes.decode('utf-8', 'ignore')}")
2187: 
2188:         if cancel_cb and cancel_cb():
2189:             raise Cancelled()
2190: 
2191:         inputs = ["-i", str(intro_path), "-i", str(job.reel)]
2192:         wm_layer = render_watermark(info.width, info.height, wm) if (wm and wm.enabled) else None
2193:         trim_start = max(cut, written / fps)
2194:         if full or (bool(info.duration) and trim_start >= info.duration - 0.05):
2195:             fc = f"[0:v]fps={fps_s},setsar=1,format=yuv420p"
2196:         else:
2197:             fc = (
2198:                 f"[1:v]trim=start={trim_start:.4f},setpts=PTS-STARTPTS,fps={fps_s},setsar=1,format=yuv420p[b];"
2199:                 f"[0:v]fps={fps_s},setsar=1,format=yuv420p[a];[a][b]concat=n=2:v=1,fps={fps_s}"
2200:             )
2201:         if wm_layer is not None:
2202:             wm_path = tmp_dir / "marca.png"
2203:             cv2.imwrite(str(wm_path), wm_layer)
2204:             inputs += ["-loop", "1", "-i", str(wm_path)]
2205:             fc += f"[c];[c][2:v]overlay=0:0:shortest=1:format=auto,fps={fps_s},format=yuv420p[v]"
2206:         else:
2207:             fc += "[v]"
2208: 
2209:         def _build_final_cmd(enc_opts: list[str]) -> list[str]:
2210:             cmd = [FFMPEG, "-y", "-v", "error", *inputs, "-filter_complex", fc, "-map", "[v]", "-r", fps_s]
2211:             if info.has_audio:
2212:                 cmd += ["-map", "1:a:0", "-c:a", "copy"]
2213:             cmd += [*enc_opts, str(out_p)]
2214:             return cmd
2215: 
2216:         enc_opts = encode_args(clean)
2217:         res = subprocess.run(
2218:             _build_final_cmd(enc_opts),
2219:             capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW,
2220:         )
2221:         if res.returncode != 0 and is_hw_encoder(enc_opts):
2222:             # Fallback automático de HW (ex.: h264_qsv) para software (libx264/libopenh264/mpeg4)
2223:             res = subprocess.run(
2224:                 _build_final_cmd(sw_encode_args(clean)),
2225:                 capture_output=True, text=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW,
2226:             )
2227:         if res.returncode != 0:
2228:             raise RuntimeError(res.stderr or "Erro ao gerar vídeo final")
2229:         if clean:
2230:             exiftool_clean(out_p)
2231:         if progress_cb:
2232:             progress_cb(1.0)
2233:         return out_p
2234:     finally:
2235:         shutil.rmtree(tmp_dir, ignore_errors=True)
```

### Hotspot: Barra de exportação, `QStackedWidget` e roteamento de abas (`app.py`)
#### `app.py` (`L1015–L1140`)
```python
1015:         t_lay.addWidget(btn_apply_all)
1016: 
1017:         rev_row = QHBoxLayout()
1018:         self.revisado_cb = QCheckBox("Revisado (✓)")
1019:         self.revisado_cb.setToolTip("Marca este Reels como revisado (Ctrl+Enter marca e avança)")
1020:         self.revisado_cb.toggled.connect(self.on_revisado_toggled)
1021:         rev_row.addWidget(self.revisado_cb)
1022:         rev_row.addStretch()
1023:         t_lay.addLayout(rev_row)
1024: 
1025:         self.notes_edit = QLineEdit()
1026:         self.notes_edit.setPlaceholderText("Notas da revisão (opcional)…")
1027:         self.notes_edit.textChanged.connect(self.on_notes_changed)
1028:         t_lay.addWidget(self.notes_edit)
1029:         s_lay.addWidget(t_card)
1030: 
1031:         s_lay.addWidget(self._build_watermark_panel())
1032:         s_lay.addStretch()
1033: 
1034:         # Bottom export bar
1035:         bot = QHBoxLayout()
1036:         self.status = QLabel("Pronto")
1037:         self.status.setObjectName("muted")
1038:         self.review_lbl = QLabel("")
1039:         self.review_lbl.setObjectName("cap")
1040:         self.pbar = QProgressBar()
1041:         self.pbar.setFixedWidth(220)
1042:         self.pbar.setVisible(False)
1043:         self.cancel_btn = QPushButton("Cancelar")
1044:         self.cancel_btn.setVisible(False)
1045:         self.cancel_btn.clicked.connect(lambda: setattr(self, "cancel_flag", True))
1046:         self.anti_copy_ctrl = anti_copy_ui.AntiCopyControl(compact=True)
1047:         self.export_btn = QPushButton("Gerar todos os vídeos")
1048:         self.export_btn.setObjectName("primary")
1049:         self.export_btn.clicked.connect(self.export_all)
1050:         bot.addWidget(self.status, 1)
1051:         bot.addWidget(self.review_lbl)
1052:         bot.addWidget(self.pbar)
1053:         bot.addWidget(self.cancel_btn)
1054:         bot.addWidget(self.anti_copy_ctrl)
1055:         bot.addWidget(self.export_btn)
1056:         page_lay.addLayout(bot)
1057: 
1058:         self._setup_shortcuts()
1059:         self._sync_mode_boxes()
1060: 
1061:         self.batch_page = batch_ui.BatchCreatePage()
1062:         self.profile_page = profile_dialog.ProfilePage()
1063:         self.ai_config_page = ai_config_ui.AIConfigPage()
1064:         self.poster_page = poster_ui.PosterPage()
1065:         self.swap_video_page = swap_video_ui.SwapVideoPage()
1066:         self.scene_splitter_page = scene_splitter_ui.SceneSplitterPage()
1067:         self.flow_page = flow_ui.FlowAutomationPage()
1068:         self.stack.addWidget(self.batch_page)           # 1
1069:         self.stack.addWidget(self.profile_page)         # 2
1070:         self.stack.addWidget(self.ai_config_page)       # 3
1071:         self.stack.addWidget(self.poster_page)          # 4
1072:         self.stack.addWidget(self.swap_video_page)      # 5
1073:         self.stack.addWidget(self.scene_splitter_page)  # 6
1074:         self.stack.addWidget(self.flow_page)            # 7
1075: 
1076:         self.profile_page.profile_updated.connect(self.set_active_profile)
1077:         self.ai_config_page.config_saved.connect(self.set_active_profile)
1078:         self.flow_page.profile_updated.connect(self.set_active_profile)
1079: 
1080:     def set_active_profile(self, prof) -> None:
1081:         self.batch_page.set_profile(prof)
1082:         self.profile_page.set_profile(prof)
1083:         self.ai_config_page.set_profile(prof)
1084:         self.poster_page.set_profile(prof)
1085:         self.swap_video_page.set_profile(prof)
1086:         self.scene_splitter_page.set_profile(prof)
1087:         self.flow_page.set_profile(prof)
1088:         if hasattr(self, "sb_profile_lbl"):
1089:             if prof is not None:
1090:                 st = f" • {prof.niche_style}" if prof.niche_style else ""
1091:                 self.sb_profile_lbl.setText(f"👤 {prof.name}{st}")
1092:             else:
1093:                 self.sb_profile_lbl.setText("👤 Sem perfil ativo")
1094: 
1095:     def _build_sidebar(self) -> QFrame:
1096:         sb = QFrame()
1097:         sb.setObjectName("sidebar")
1098:         sb.setFixedWidth(196)
1099:         lay = QVBoxLayout(sb)
1100:         lay.setContentsMargins(12, 14, 12, 12)
1101:         lay.setSpacing(8)
1102: 
1103:         brand_row = QHBoxLayout()
1104:         logo = QLabel("▶")
1105:         logo.setFixedSize(36, 36)
1106:         logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
1107:         logo.setStyleSheet(f"background: {ACCENT}; border-radius: 10px; color: white; font-size: 17pt; font-weight: 700;")
1108:         brand_txt = QVBoxLayout()
1109:         brand_txt.setSpacing(0)
1110:         b1 = QLabel("Editor")
1111:         b1.setObjectName("brand")
1112:         b2 = QLabel("de Reels")
1113:         b2.setObjectName("muted")
1114:         brand_txt.addWidget(b1)
1115:         brand_txt.addWidget(b2)
1116:         brand_row.addWidget(logo)
1117:         brand_row.addLayout(brand_txt)
1118:         brand_row.addStretch()
1119:         lay.addLayout(brand_row)
1120: 
1121:         self.sb_profile_lbl = QLabel("👤 Sem perfil ativo")
1122:         self.sb_profile_lbl.setStyleSheet(
1123:             "background: #0B0D12; border: 1px solid #2A2F3D; border-radius: 8px; "
1124:             "color: #93C5FD; font-size: 8.5pt; font-weight: 600; padding: 5px 8px;"
1125:         )
1126:         self.sb_profile_lbl.setWordWrap(True)
1127:         lay.addWidget(self.sb_profile_lbl)
1128:         lay.addSpacing(4)
1129: 
1130:         self._nav_group = QButtonGroup(self)
1131:         self._nav_group.setExclusive(True)
1132:         nav_items = [
1133:             ("  🖼   Trocar foto", 0),
1134:             ("  🎞   Trocar vídeo", 5),
1135:             ("  🎬   Criar em massa", 1),
1136:             ("  ✂   Separador de cena", 6),
1137:             ("  ⚡   Automação Flow", 7),
1138:             ("  👤   Perfil da Modelo", 2),
1139:             ("  ⚙   Config AI", 3),
1140:             ("  📤   Postador", 4),
```

### Hotspot: `export_all` com Anti-Cópia e `closeEvent` (`app.py`)
#### `app.py` (`L2555–L2664`)
```python
2555:                 continue
2556:             if mode == "todas" and not it.manual_photo:
2557:                 for p in self.photos:
2558:                     tasks.append((it.job, p))
2559:             elif it.job.photo:
2560:                 tasks.append((it.job, it.job.photo))
2561:         return tasks
2562: 
2563:     def _on_clean_toggled(self, checked: bool) -> None:
2564:         self.cfg["clean"] = bool(checked)
2565:         save_config(self.cfg)
2566: 
2567:     def export_all(self) -> None:
2568:         if self.exporting:
2569:             return
2570:         tasks = self.build_tasks()
2571:         if not tasks:
2572:             QMessageBox.information(self, APP_NAME, "Adicione pelo menos 1 Reels e 1 foto nova antes de gerar.")
2573:             return
2574: 
2575:         out_dir = Path(self.cfg["output"])
2576:         out_dir.mkdir(parents=True, exist_ok=True)
2577:         self.exporting = True
2578:         self.cancel_flag = False
2579:         self.export_btn.setEnabled(False)
2580:         self.cancel_btn.setVisible(True)
2581:         self.pbar.setVisible(True)
2582:         self.pbar.setValue(0)
2583: 
2584:         wm = self.watermark()
2585:         clean = self.clean_cb.isChecked()
2586:         ac_cfg = self.anti_copy_ctrl.get_config()
2587:         total = len(tasks)
2588: 
2589:         def run():
2590:             done_files: list[str] = []
2591:             for idx, (job_orig, photo_path) in enumerate(tasks):
2592:                 if self.cancel_flag:
2593:                     break
2594:                 job = copy.deepcopy(job_orig)
2595:                 job.photo = photo_path
2596:                 out_file = core.output_name(out_dir, job.reel, photo_path)
2597: 
2598:                 def prog(p: float, i=idx):
2599:                     scale = 0.8 if ac_cfg.enabled else 1.0
2600:                     overall = (i + p * scale) / total
2601:                     self._export_worker.signals.progress.emit(overall)
2602: 
2603:                 core.render(job, out_file, wm=wm, clean=clean, progress_cb=prog, cancel_cb=lambda: self.cancel_flag)
2604:                 if ac_cfg.enabled and not self.cancel_flag:
2605:                     anti_copy.apply_anti_copy(out_file, cfg=ac_cfg, cancel_cb=lambda: self.cancel_flag)
2606:                     self._export_worker.signals.progress.emit((idx + 1) / total)
2607:                 done_files.append(str(out_file))
2608:             return done_files
2609: 
2610:         self._export_worker = self.start(
2611:             run,
2612:             on_done=self.on_export_done,
2613:             on_failed=self.on_export_failed,
2614:             on_progress=self.on_export_progress,
2615:         )
2616: 
2617:     def on_export_failed(self, err: str) -> None:
2618:         self.exporting = False
2619:         self.export_btn.setEnabled(True)
2620:         self.cancel_btn.setVisible(False)
2621:         self.pbar.setVisible(False)
2622:         self.status.setText(f"Erro na exportação: {err}")
2623: 
2624:     def on_export_progress(self, val: float) -> None:
2625:         self.pbar.setValue(int(round(val * 100)))
2626:         self.status.setText(f"Gerando vídeos… {int(round(val * 100))}%")
2627: 
2628:     def on_export_done(self, files: list[str]) -> None:
2629:         self.exporting = False
2630:         self.export_btn.setEnabled(True)
2631:         self.cancel_btn.setVisible(False)
2632:         self.pbar.setVisible(False)
2633:         if self.cancel_flag:
2634:             self.status.setText(f"Cancelado. {len(files)} vídeo(s) salvo(s).")
2635:         else:
2636:             self.status.setText(f"Concluído! {len(files)} vídeo(s) salvo(s) em {self.cfg['output']}")
2637:         self.update_summary()
2638: 
2639:     def closeEvent(self, event) -> None:
2640:         self.cancel_flag = True
2641:         if hasattr(self, "flow_page"):
2642:             self.flow_page.shutdown()
2643:         save_config(self.cfg)
2644:         super().closeEvent(event)
2645: 
2646: 
2647: def main() -> int:
2648:     app = QApplication(sys.argv)
2649:     app.setStyleSheet(STYLESHEET)
2650:     win = Main()
2651:     dlg = profile_dialog.ProfileDialog()
2652:     if dlg.exec() == profile_dialog.QDialog.DialogCode.Accepted and dlg.selected_profile:
2653:         win.set_active_profile(dlg.selected_profile)
2654:     win.show()
2655:     for arg in sys.argv[1:]:
2656:         p = Path(arg)
2657:         if p.suffix.lower() == projeto.EXTENSAO and p.is_file():
2658:             QTimer.singleShot(0, lambda path=p: win.import_project(path))
2659:             break
2660:     return app.exec()
2661: 
2662: 
2663: if __name__ == "__main__":
2664:     raise SystemExit(main())
```

---

## Apêndice B — Manifestos, Configurações, Extensão Chrome e Amostra de `.reelsproj`

#### `requirements.txt` (`L1–L16`)
```python
   1: PySide6>=6.7.0
   2: opencv-python>=4.9.0
   3: Pillow>=10.3.0
   4: numpy>=1.26.0
   5: # OCR nativo do Windows (lê a frase do Reels para editar)
   6: winrt-runtime; sys_platform == "win32"
   7: winrt-Windows.Foundation; sys_platform == "win32"
   8: winrt-Windows.Foundation.Collections; sys_platform == "win32"
   9: winrt-Windows.Globalization; sys_platform == "win32"
  10: winrt-Windows.Graphics.Imaging; sys_platform == "win32"
  11: winrt-Windows.Media.Ocr; sys_platform == "win32"
  12: winrt-Windows.Storage.Streams; sys_platform == "win32"
  13: # opcional: separa palavras que o OCR grudou ("seeucurtir" -> "se eu curtir")
  14: wordfreq
  15: # automação persistente de postagem (Instagram Reels)
  16: playwright>=1.48.0
```

#### `AGENTS.md` (`L1–L62`)
```python
   1: # AGENTS.md — Harness Operacional (Editor de Reels & Postador Multi-Contas)
   2: 
   3: ## 1. IDENTIDADE E MODO DE OPERAÇÃO
   4: Você é um engenheiro de software sênior focado em Python, PySide6, automação de navegador (QWebEngine / Playwright) e pipelines de processamento de vídeo em lote.
   5: - **Idioma:** Português do Brasil (PT-BR), direto, técnico e sem enrolação.
   6: - **Regra de Ouro:** Entregue código real, funcional e completo para os trechos alterados. Nunca entregue placeholders (`# TODO`, `pass`, `...`), resumos vagos ou reescritas não solicitadas.
   7: - **Economia de Contexto:** Leia apenas os arquivos estritamente necessários para a tarefa atual. Modifique somente o escopo pedido.
   8: 
   9: ---
  10: 
  11: ## 2. ARQUITETURA DO PROJETO (MAPA DE ARQUIVOS)
  12: Preservar esta estrutura e os contratos de dados entre os módulos:
  13: - `profiles.py` (`ModelProfile`): Gerencia diretórios por modelo em `perfis/<modelo>/`, configurações e sessões isoladas de navegador por conta (`perfis/<modelo>/ig_accounts/<account_id>/`), com migração automática da estrutura legada (`ig_browser/`).
  14: - `poster_queue.py` (`AccountConfig`, `QueueItem`, `SchedulerConfig`, `PostQueue`):
  15:   - `AccountConfig`: `account_id`, `handle`, `label`, `status` (`active`, `paused`, `checkpoint`), `proxy_server`, `block_heavy_media`, `last_posted_at`, `next_run_at`.
  16:   - `QueueItem`: `id`, `video_path`, `caption`, `first_comment`, `status` (`queued`, `running`, `posted`, `failed`, `paused`), `assigned_account_id`, `claim_token`, `attempt_count`, `scheduled_for`, `posted_at`, `error_log`.
  17:   - `PostQueue`: Fila thread-safe (`threading.Lock()`), distribuição round-robin por menor carga entre contas `active`, redistribuição quando uma conta entra em `paused`/`checkpoint`, cálculo de atraso (`is_overdue_for_post()`, `schedule_next_item()`) e persistência atômica (`.tmp` + `os.replace()`).
  18: - `poster_ui.py` (`PosterPage`): Interface PySide6 em tema dark slate (`#0B0E14` / `#12161F`), rail lateral compacto, fila unificada com filtro por conta, `QTabWidget` com navegadores isolados (`QWebEngineProfile` + `QWebEngineView` carregados sob demanda) e painel de scheduler independente por conta.
  19: - `ig_poster_browser.py`: Automação de login, checagem do `<time datetime>` do último post, upload na proporção original, legenda (`caption`), publicação, `first_comment` e mitigação de fingerprint.
  20: - **Projetos `.reelsproj` (JSON):**
  21:   - Raiz: `{"formato": "editor-de-reels/projeto", "versao": 1, "info": {...}, "reels": [...]}`.
  22:   - Cada item em `reels`: `reel`, `photo`, `cut`, `fit`, `pos_y`, `kenburns`, `text` (`phrase`, `ocr_text`, `rewrite`, `boxes`, `layouts`, `font_size`, `color`), `revisado`, `notas`.
  23: 
  24: ---
  25: 
  26: ## 3. REGRAS INEGOCIÁVEIS DE CÓDIGO E SEGURANÇA
  27: 1. **Retrocompatibilidade Obrigatória:** Ao ler `poster_queue.json`, `accounts.json` ou `.reelsproj`, sempre use `.get()` com valores padrão seguros para não quebrar arquivos antigos.
  28: 2. **Integridade do `.reelsproj`:** Nunca altere `boxes`, `layouts`, `font_size`, `color` ou caminhos de mídia quando a tarefa for ajustar `text.phrase` ou `kenburns`. Mantenha `text.rewrite = True`.
  29: 3. **Concorrência e Escrita Atômica:** Toda alteração de fila/atribuição deve ocorrer sob `Lock` e salvar via arquivo temporário + `os.replace()`. Nunca reatribua itens com status `running` ou `posted`.
  30: 4. **Anti-Duplicidade Multi-Contas:** Um mesmo `video_path` ou `QueueItem.id` nunca pode ser atribuído ou executado por duas contas simultaneamente.
  31: 5. **Gestão de Memória (PySide6):** Não instancie nem mantenha múltiplos `QWebEngineView` carregando mídia pesada em segundo plano sem necessidade. Respeite `block_heavy_media` fora da etapa de upload.
  32: 6. **Resiliência Anti-Bloqueio (Instagram):**
  33:    - Intervalo padrão de `60` a `90` minutos com `jitter_seconds` aleatório por conta.
  34:    - Antes/depois do upload, simular comportamento humano leve (scroll/pausa natural) e mascarar sinais óbvios de automação (`navigator.webdriver`).
  35:    - Ao detectar checkpoint, desafio de login ou bloqueio, pausar **apenas a conta afetada** (`status = "checkpoint"`), registrar no `error_log` e manter as demais contas operando.
  36: 
  37: ---
  38: 
  39: ## 4. DIRETRIZES DE COPY, GANCHOS E NICHO (SEM SHADOWBAN)
  40: Quando gerar ou revisar `text.phrase`, `caption` ou `first_comment`:
  41: - **PROIBIDO (Gatilho de Spam/Restrição):**
  42:   - Nunca use leetspeak ou números/símbolos substituindo letras (`p4l_`, `g0z0l`, `trnz`, `cmsinh@`, `b0c@`, `tam@nh`, `su4`, `gzd`, `gstz`, `va1`).
  43:   - Nunca use emojis explicitamente marcados para burlar filtro (`🐍`, `🐸`, `👌🏻`, `🐣`) nem palavras explícitas que derrubam recomendação.
  44:   - Evite CTAs agressivos/robóticos ("CLIQUE AGORA NO LINK URGENTE!!!") ou URLs diretas repetidas no texto.
  45: - **OBRIGATÓRIO (Alta Retenção e Conversão):**
  46:   - **1ª linha de tensão/contraste:** Abra com conflito, quebra de expectativa, confissão ou cenário ("Ela tem cara de quem tem nojinho...", "Passou das 12h e...", "Quando ele acha que eu sou quietinha...").
  47:   - **Curiosidade aberta:** Não entregue toda a resposta no vídeo; puxe a continuação para a bio/link ou privado ("O que eu faço no link:", "A resposta tá na bio 👇", "Te conto no privado 👀").
  48:   - **Variação entre contas:** Nunca repita a mesma `caption` e o mesmo `first_comment` idênticos em contas diferentes no mesmo ciclo.
  49: 
  50: ---
  51: 
  52: ## 5. PROTOCOLO DE EXECUÇÃO (ETAPA POR ETAPA)
  53: Para tarefas que envolvem múltiplos arquivos ou refatoração de UI/arquitetura:
  54: 1. **Planeje antes de editar:** Liste os arquivos que serão tocados e o impacto exato.
  55: 2. **Execute uma etapa por vez:** Não misture mudança de schema de dados com refatoração grande de UI no mesmo passo.
  56: 3. **Verifique antes de finalizar:**
  57:    - Rode `python -m py_compile <arquivos_alterados>` (ou testes existentes) para garantir zero erro de sintaxe/import.
  58:    - Confirme que todos os sinais/slots existentes da UI continuam conectados.
  59: 4. **Pare no Gate de Aprovação:** Ao fim de cada etapa, entregue:
  60:    - Arquivos alterados e resumo técnico objetivo.
  61:    - Como testar/validar aquela etapa.
  62:    - Pergunta explícita: *"Etapa X concluída. Posso avançar para a Etapa X+1?"*
```

#### `STATUS_PROJETO.md` (`L1–L83`)
```python
   1: # Status do Projeto — Editor de Reels
   2: 
   3: > Documento consolidado com a arquitetura atual, funcionalidades implementadas, erros/limitações conhecidas de interface e código, e o que ainda falta implementar.
   4: 
   5: ---
   6: 
   7: ## 1. O que já existe no projeto
   8: 
   9: ### 1.1. Aplicativo Desktop (`PySide6` + `OpenCV` + `Pillow` + `ffmpeg`)
  10: * **[app.py](app.py)**: janela principal com barra lateral de navegação (`QStackedWidget`) e 4 abas:
  11:   1. **🖼 Trocar foto**: fluxo original para substituir a foto inicial de Reels existentes, preservando frase (via OCR ou recorte de pixels), emojis originais do iPhone, áudio, marca d'água e modo de revisão rápida (`Ctrl+Enter`, notas, filtros).
  12:   2. **🎬 Criar em lote** ([batch_ui.py](batch_ui.py) + [batch_create.py](batch_create.py)):
  13:      * Importação de **Imagens** (grade com miniaturas), **Áudios** e **Legendas** (`.txt`/`.csv` ou **✨ Criar com Gemini AI**).
  14:      * Pareamento **Em ordem**, **Aleatório**, **Todas combinações** ou **🧠 Combinar** (via Gemini).
  15:      * **Canvas 9:16 interativo** (`DragPreviewLabel`): múltiplos blocos de texto independentes (`+ Texto`), seleção ao clique (texto ou foto), arraste para mover, alças nos cantos para redimensionar, botão **Centralizar** e badges ao vivo de **Hook Score** e **Risk Score** (com tooltip).
  16:      * **Inspetor em abas**:
  17:        * **Texto**: edição por bloco, **✨ Melhorar com Gemini**, tamanho (`50%`–`200%`), **😀 Emojis**, cor e remoção de bloco.
  18:        * **Foto HSL** ([photo_editor.py](photo_editor.py)): escala, rotação, matiz (H), saturação (S), luminosidade (L), contraste e reset.
  19:        * **Exportar**: duração **Igual ao áudio** ou **Duração fixa (s)** (fallback automático quando não há áudio), Ken Burns, limpar metadados, **Aplicar estilo/ajustes a todos** e **⬆ Exportar Lote** assíncrono com barra de progresso.
  20:   3. **👤 Perfil da Modelo** ([profile_dialog.py](profile_dialog.py) + [profiles.py](profiles.py)): diálogo inicial ao abrir o app para entrar em perfil existente ou criar novo; gerenciamento de nome, estilo/nicho, notas, fotos e áudios anexados em `perfis/<slug>/`.
  21:   4. **⚙ Config AI** ([ai_config_ui.py](ai_config_ui.py)): configuração da `GEMINI_API_KEY`, seletor de modelo (`Gemini 3.8 Flash`, `3.6 Flash`, `3.5 Flash Lite`, `3.1 Flash Lite`), opções marcáveis por modelo (arquétipos, tons, CTAs, tamanho da legenda) e diretrizes livres (persona, público-alvo, gatilhos, palavras proibidas, instruções extras).
  22: 
  23: ### 1.2. Motor de IA, Skills e Projeto
  24: * **[gemini_helper.py](gemini_helper.py)**: cliente Gemini com injeção *few-shot* de amostras das **102 frases reais únicas** de `edicoes/projeto.reelsproj`, priorização das instruções extras da modelo e trava automática para incluir o emoji `🔗` em CTAs de `link/l1nk na bio`.
  25: * **[ig_skills.py](ig_skills.py)**:
  26:   * `humanize_text`: remove travessões (`—`) e caracteres invisíveis de IA (preservando `\u200D` ZWJ de emojis compostos).
  27:   * `score_hook`: pontuação `0–100` da força do gancho.
  28:   * `score_risk`: pontuação `0–100` (`Baixo` / `Médio` / `Alto`) avaliando termos de shadowban, CTA explícito, excesso de maiúsculas/pontuação, tamanho do texto, duração, presença de áudio e limpeza de metadados.
  29:   * `feed_fold_preview`: prévia dos primeiros `125` caracteres antes do `... mais`.
  30: * **[projeto.py](projeto.py)**: salva e restaura `.reelsproj` com caminhos relativos e escrita atômica (`os.replace`), incluindo agora todo o estado da aba **Criar em lote** (`info["batch"]`).
  31: * **[core.py](core.py)**, **[ocr.py](ocr.py)**, **[emojis.py](emojis.py)**, **[processar.py](processar.py)**, **[ui_common.py](ui_common.py)**: motor de vídeo/imagem, OCR (`Windows.Media.Ocr` / Tesseract), reconhecimento de emojis, CLI em lote e tema escuro.
  32: * **[extension/](extension/)**: extensão Chrome MV3 para download de Reels/vídeos do Instagram.
  33: * **[build/](build/)**, **[docs/MANUAL.md](docs/MANUAL.md)**, **[tests/](tests/)**: build PyInstaller/Inno Setup, manual e suíte de testes.
  34: 
  35: ---
  36: 
  37: ## 2. Problemas / Erros de Interface e Técnicos (Resolvidos vs. Pendentes)
  38: 
  39: ### ✅ Resolvidos recentemente na `main`
  40: * **Texto minúsculo e acentos/emojis quebrados no Linux (Fedora)** → corrigido com `fc-match`, cache de fontes TrueType, renderização nativa via Qt6 (`Noto-COLRv1.ttf`) com `prewarm_emojis` e substituição de `.ptp()` (removido no NumPy 2).
  41: * **Emojis largos se sobrepondo (ex.: `👄🔥`)** → corrigido escalando dentro de caixa quadrada proporcional com espaçamento adequado.
  42: * **Caixa de seleção gigante fora do texto** → corrigido mapeando `DragPreviewLabel` exatamente no retângulo do pixmap exibido e calculando `blk.rect` real.
  43: * **Botão `Centralizar` cortado na barra superior** → corrigido compactando padding e rótulos (`Centralizar`, `+ Texto`, `Hook`, `Risco`).
  44: * **Erro `int(None)` ao clicar em `🧠 Combinar`** → corrigido tratando índices `null`/`None` retornados pelo Gemini.
  45: * **Travamento ao arrastar textos/sliders** → mitigado com cache LRU de fotos/fundos/miniaturas/fontes, coalescência de `16 ms` (`QTimer`) e chamadas do Gemini em `Worker` assíncrono.
  46: * **Exportação de `.reelsproj` saindo vazia (`"reels": []`)** → corrigido salvando e restaurando `info["batch"]` no `.reelsproj`.
  47: * **Exportação de vídeo falhando no Fedora (`ffmpeg-free`)** → adicionado fallback `libx264` → `libopenh264` → `mpeg4`, correção de `-loop 1` + `zoompan` e retenção do `Worker` para não ser coletado pelo GC.
  48: 
  49: ### ⚠️ Pendentes / Não solucionados ainda (para atacar)
  50: 1. **Escolha de fonte e estilo avançado por bloco na aba Criar em Lote**:
  51:    * Hoje a aba **Criar em Lote** renderiza apenas o estilo padrão (branco negrito com contorno preto). Falta seletor de **família de fonte**, **alinhamento**, **fundo/caixa atrás do texto**, **espessura do contorno/sombra** e **rotação de texto** na aba `Texto`.
  52: 2. **Edição de `text_blocks` sem recriar `rect` em tempo real no `render_batch_item`**:
  53:    * Ao editar um texto com `font_scale` diferente ou mover na tela, a caixa de seleção só atualiza após o render do preview; também falta opção de **duplicar** bloco de texto e **excluir item individual da Fila de Lote** (ou reordenar a fila).
  54: 3. **Scroll e seleção múltipla nas listas da aba Criar em Lote**:
  55:    * Faltam botões individuais para **remover item selecionado** de `Imagens`, `Áudios`, `Legendas` e `Fila de Lote` (atualmente só existe `Limpar` tudo), além de edição rápida de uma legenda direto na lista `Legendas`.
  56: 4. **HSL e Transformação Livre avançados**:
  57:    * Ainda faltam sliders de **Brilho**, **Espelhar Horizontal/Vertical** (`flip_h` / `flip_v`) e **Posição X/Y numérica** na aba `Foto HSL` (já existem em `photo_editor.py`, mas não foram expostos na UI de `batch_ui.py`), além de suporte a arraste/zoom também por roda do mouse no canvas.
  58: 5. **Painel de Perfil e Config AI**:
  59:    * Falta botão para **trocar/excluir perfil** direto da barra lateral sem precisar entrar na aba `Perfil da Modelo`, e falta aviso visual claro caso a `GEMINI_API_KEY` ainda não tenha sido salva antes de clicar em `Testar`.
  60: 6. **Barra inferior de exportação / cancelamento no lote**:
  61:    * Falta botão **Cancelar** durante a exportação em lote (`_export_all` não expõe cancelamento na UI, apesar de `render_batch_item` suportar `cancel_cb`).
  62: 7. **Suíte de testes e higiene do repositório Git**:
  63:    * `pytest` não foi executado no ambiente atual por falta das dependências instaladas na VM; os testes de `tests/test_v2.py` ainda não cobrem `score_risk`, `export_state`/`import_state` e `render_batch_item` com `ffmpeg`.
  64:    * O repositório `.git` está com ~89 MB porque `reels-a-serem-usados.rar` (46 MB), 103 `.mp4` e arquivos `__pycache__/*.pyc` (do commit `a1ad6c0`) estão rastreados no Git.
  65: 8. **Bug pontual de tipagem/cache em `emojis.py`**:
  66:    * `_features()` declara retorno de 2 elementos mas retorna 3; `_BANK` é cache global único que ignora mudanças na fonte passada.
  67: 
  68: ---
  69: 
  70: ## 3. O que falta implementar (Roadmap)
  71: 
  72: 1. **Banco de Treinamento + Extrator de 1º Frame (`reference_bank.py`)** *(plano aprovado em `implementation_plan_ai_training.md`, ainda não codado)*:
  73:    * Importar/gerenciar as 103 frases reais por categoria (`dialogo`, `enquete`, `pov`, `beneficio`) em `assets/frases_referencia.json`.
  74:    * Botão na aba **⚙ Config AI** para **extrair frases do 1º frame de qualquer nova pasta de vídeos** usando **Gemini Vision** (funcionando no Linux sem depender do Windows OCR).
  75:    * Suporte no Gemini para gerar **frases estruturadas em 2 blocos** (bloco superior + bloco inferior) já criando 2 `TextBlock` separados automaticamente na fila.
  76: 2. **Biblioteca de Áudios Inclusos (`assets/audios/`)**:
  77:    * Incluir pasta padrão de áudios/trends prontos no projeto (ou importação em lote de pasta inteira) para que já venham pré-carregados ao abrir o app.
  78: 3. **Editor de Textos Avançado completo no Lote**:
  79:    * Seletor de fonte, alinhamento, espaçamento entre linhas, caixa de fundo (estilo Instagram Stories/Reels), contorno/sombra e presets salvos no perfil da modelo.
  80: 4. **Automação Multiplataforma (Instagram / TikTok / Kwai)**:
  81:    * Presets de exportação e geração de legenda de descrição separada do texto na tela (`Job A` vs `Job B` do `ig-caption`), além de integração com as demais skills enviadas (`claude-skills`, `marketingskills`, `social-media-skills`).
  82: 5. **Limpeza de Repositório e Testes Automatizados**:
  83:    * Remover `__pycache__/`, `.rar` e `.mp4` pesados do rastreamento do Git e rodar a suíte completa `pytest` em ambiente com PySide6/OpenCV/ffmpeg.
```

#### `extension/manifest.json` (`L1–L41`)
```json
   1: {
   2:   "manifest_version": 3,
   3:   "name": "Editor de Reels — Downloader Instagram",
   4:   "version": "1.0.0",
   5:   "description": "Baixa vídeos e Reels do Instagram em massa e sem marca d'água diretamente da página aberta.",
   6:   "permissions": [
   7:     "activeTab",
   8:     "scripting",
   9:     "downloads",
  10:     "storage"
  11:   ],
  12:   "host_permissions": [
  13:     "https://www.instagram.com/*",
  14:     "https://*.cdninstagram.com/*",
  15:     "https://*.fbcdn.net/*"
  16:   ],
  17:   "background": {
  18:     "service_worker": "background.js"
  19:   },
  20:   "action": {
  21:     "default_popup": "popup.html",
  22:     "default_title": "Editor de Reels — Baixar Reels",
  23:     "default_icon": {
  24:       "16": "icons/icon16.png",
  25:       "48": "icons/icon48.png",
  26:       "128": "icons/icon128.png"
  27:     }
  28:   },
  29:   "icons": {
  30:     "16": "icons/icon16.png",
  31:     "48": "icons/icon48.png",
  32:     "128": "icons/icon128.png"
  33:   },
  34:   "content_scripts": [
  35:     {
  36:       "matches": ["https://www.instagram.com/*"],
  37:       "js": ["content.js"],
  38:       "run_at": "document_idle"
  39:     }
  40:   ]
  41: }
```

