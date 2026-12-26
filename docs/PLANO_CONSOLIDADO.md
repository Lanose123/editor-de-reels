# Plano Consolidado de Melhorias — Editor de Reels

> **Objetivo:** Servir como documento enxuto de trabalho e especificação de planejamento (sem código) para orientar a evolução do **Editor de Reels**, priorizando resultado real de produto (KPI anti-detecção), confiabilidade operacional, integração entre ferramentas e consistência de UI/UX.  
> **Base de referência:** `AUDITORIA_COMPLETA_PROJETO.md` + revisão crítica + requisitos de UI/UX, IPC, modelos, reescrita/emojis, reuso de músicas e camada de texto.

---

## 1. Princípios e Decisões Arquiteturais

1. **Medir pelo resultado, não por estética de código:** Nenhuma alteração no motor Anti-Cópia ou na camada de texto é considerada concluída sem validação objetiva (pHash, correlação de áudio, regressão com `ffmpeg` real).
2. **Distinção de complexidade:** Não fatiar heurísticas de visão computacional (ex.: `core._box_alpha`, CC=94) apenas por métrica de complexidade ciclomática. Priorizar refatoração onde há regras de negócio e decisão (`build_anti_copy_plan`, orquestração de UI e filas).
3. **Invariante de vídeo (Linux/Fedora + Intel QSV):** Manter `core.sanitize_fps`, normalização CFR (`fps=<CFR>`) pós-`concat` e fallback automático HW→SW (`h264_qsv` → `libx264` / `libopenh264` / `mpeg4`) como regra obrigatória em todo pipeline de renderização.
4. **Convergência para Playwright:** Aposentar o caminho `QtWebEngine` em `poster_ui.py` após garantir paridade no `PlaywrightInstagramDriver` (`ig_poster_browser.py`), eliminando o vazamento de ciclo de vida (`QWebEnginePage` / `QWebEngineProfile`) e o método monolítico `_post_via_qtwebengine` (558 linhas).
5. **Reaproveitamento da stack atual:** Antes de introduzir dependências pesadas (`PaddleOCR`, `pilmoji`), alinhar a camada de texto com os recursos já existentes (`ocr.py`, `emojis.py`, `_qt_render_emoji` com COLRv1/CBDT no Fedora).

---

## 2. O Que NÃO Fazer Neste Ciclo (Fora de Escopo)

* **Refatoração MVVM big-bang** desacoplando toda a UI do domínio de uma só vez.
* **Fatiar `_box_alpha`** apenas por contagem de CC.
* **Reescrita de histórico Git (`BFG`)** — fazer apenas `.gitignore` + commit de limpeza agora.
* **Manter `_write_pure_png_rgba`** como fallback paralelo desnecessário (Pillow já é dependência do projeto).
* **Priorizar `reference_bank.py` / Gemini Vision** antes de estabilizar o motor Anti-Cópia e o harness de validação.

---

## 3. Roadmap Priorizado por Fases

### Fase 0 — Baseline, Higiene e Contenção Rápida
* **Confirmar thresholds reais de `anti_copy.py`:** Validar em leitura pontual os pontos reportados (`detect_silences`, `build_anti_copy_plan`, `_subtract_cuts`, `_apply_flip_windows`, `build_anti_copy_ffmpeg_cmd`, `build_overlay_png`, `apply_anti_copy`).
* **Corrigir contradição de copy (`P0-01`):** Remover a sugestão de leetspeak (`'🔗 l1nk na b1o'`) em `ig_skills.py:110`, alinhando com as diretrizes do `AGENTS.md`.
* **Higiene do repositório e da documentação:**
  * Atualizar `.gitignore` e remover rastreamento de binários/mídias redundantes (`.rar`, MP4s de trabalho, `__pycache__`).
  * Manter `AUDITORIA_COMPLETA_PROJETO.md` apenas como arquivo histórico de consulta.
  * Adotar este `.md` (e uma tabela compacta `arquivo | linhas | max_CC | except_silenciosos`) como contexto de trabalho.

---

### Fase 1 — Mover o KPI do Anti-Cópia (Prioridade Máxima)

#### 1.1. Harness de Validação com Gate
* **Métricas obrigatórias:**
  * **Vídeo:** pHash em 5 frames-chave (alvo sugerido: distância ≥ 14 de 64 bits).
  * **Áudio:** correlação espectral < 0.85.
* **Comportamento de gate:** Se reprovar, re-sortear o plano com bounds alargados (até 3 tentativas) antes de aceitar sucesso.
* **Teste real com `ffmpeg`:** Adicionar teste de fumaça condicional (executado quando `ffmpeg` estiver disponível no ambiente) para detectar `argv` quebrado — evitando depender apenas de mocks/core falso.

#### 1.2. Ajustes no Motor `anti_copy.py`
* **Áudio:**
  * Avaliar pitch sutil (ex.: `1.03–1.07`) compensado com `atempo`.
  * Adicionar `afade` curto (~25 ms) nas emendas de corte para evitar estalos.
  * Revisar `min_duration` do `silencedetect` (ex.: `0.30 s`) e recuo de `0.10 s` ao redor da fala.
  * Parar de engolir erros silenciosamente em `detect_silences`: registrar log/aviso quando o subprocesso falhar.
* **Geometria e Flip:**
  * Avaliar substituição de `_apply_flip_windows` (que fragmenta o vídeo e deixa frames idênticos fora da janela) por **flip global condicional** (aplicar flip apenas quando não houver texto sensível na tela).
  * Adicionar **crop leve (5–10%)** e **ruído temporal sutil** (`noise=alls=4..9:allf=t+u`).
* **Overlay:**
  * Revisar piso de opacidade (ex.: `>= 0.18`) ou textura regerada por render, sempre validando no harness.
* **Encode único (quando aplicável):**
  * Injetar filtros do anti-cópia no `filter_complex` da renderização principal para eliminar o 2º passe de re-encode (`P1-06`).

---

### Fase 2 — Confiabilidade Operacional, IPC e Troca de Modelos

#### 2.1. Logging e Erros Silenciosos
* Substituir `except Exception: pass` silenciosos por logger estruturado de módulo (arquivo rotativo + painel de log na UI), começando por `flow_browser.py` (30 silenciosos), `core.py` (7 silenciosos) e `ig_poster_browser.py` (6 silenciosos).

#### 2.2. Barramento IPC e Integração Entre Ferramentas
* **Objetivo:** Eliminar o isolamento entre `Trocar Foto`, `Criar em Lote`, `Trocar Vídeo`, `Separador de Cena`, `Flow` e `Postador`.
* **Contratos do barramento em processo (sinais Qt + store com escrita atômica):**
  * Eventos canônicos: `perfil_alterado`, `midia_anexada`, `fila_atualizada`, `progresso_tarefa`, `cancelamento_solicitado`, `encerramento_app`.
  * **Referências canônicas:** IDs + caminhos relativos resolvidos contra a raiz do perfil/projeto, evitando cópias duplicadas.
  * **Protocolo de shutdown ordenado (`closeEvent`):** parar timers → sinalizar cancelamento → encerrar drivers Playwright → liberar páginas/perfis sem vazamento de memória.
* **Schema `.reelsproj`:** Documentar e estabilizar `info.batch` (evitar conflito futuro entre `core.Job` e `batch_create.BatchItem`).

#### 2.3. Catálogo Unificado e Troca de Modelos
* **Catálogo declarativo por finalidade:** copy/reescrita, visão/OCR e geração de imagem/Flow.
* **Metadados por modelo:** `id`, `rótulo`, `provedor`, `suporte_a_fallback`, `timeout`, `status`.
* **Seleção por tarefa:** Permitir definir modelo rápido (lote) vs. modelo forte (revisão/gancho), com persistência por perfil e indicador visual do modelo que *efetivamente* respondeu (inclusive quando houve fallback).
* **Pré-flight check:** Validar chave API, endpoint e disponibilidade antes de disparar lote ou botão `Testar`.

#### 2.4. Fechar Gaps Abertos (Flow, Postador e Lote)
* **Google Flow (`flow_ui.py` / `profile_dialog.py`):**
  * Expor `identity_prompt` na UI do perfil.
  * Alinhar `_validate_ready()` com o backend (exigir `sheet_photo`).
  * Passar `identity_anchor`, `model_label` e `failures_json_path` para `generate_with_retries`.
  * Expor `include_3x4`, `prefer_2k_download` e acesso rápido a `prompts_kit.txt` / `flow_falhas.json`.
* **Criar em Lote (`batch_ui.py`):**
  * Adicionar botão **Cancelar** conectado ao `cancel_cb` já suportado por `render_batch_item` e `anti_copy.apply_anti_copy`.
  * Expor controles já prontos em `photo_editor.py` (`flip_h`, `flip_v`, `brightness`, `offset_x`, `offset_y`).
* **Postador (`poster_ui.py`):**
  * Garantir paridade das ações de checagem/upload no `PlaywrightInstagramDriver`.
  * Aposentar `_post_via_qtwebengine` e limpar ciclo de vida do navegador embutido.
  * Conectar a UI ao modelo multi-contas já existente em `poster_queue.py`.

---

### Fase 3 — Design UI/UX e Reutilização de Músicas

#### 3.1. Consistência de UI/UX
* **Contrato visual mínimo:** padronizar espaçamento, hierarquia de painéis, badges (`_set_badge`), logger (`_log`) e gerenciamento de workers (`_run_async`) centralizados em `ui_common.py`.
* **Separação de camadas na tela:** operação primária (fila, preview, ação principal, cancelar) vs. controles avançados (encoder, diagnóstico DOM, parâmetros finos).
* **Seletor global de perfil ativo:** acessível na barra lateral sem obrigar troca de aba.
* **Edição inline e controle granular no Lote:** permitir remover/reordenar item individual da fila e editar legenda diretamente na lista.

#### 3.2. Catálogo e Reutilização de Músicas / Áudios
* **Índice unificado de faixas:** reaproveitar `assets/audios/` e fontes de `reels-a-serem-usados/` com hash, duração e origem.
* **Rotação e anti-repetição:** cooldown de reuso por modelo/conta, marcação de faixa usada no lote/semana e normalização de loudness/duração para evitar cortes secos.

---

### Fase 4 — Especificação Refinada da Camada de Texto (`core/text_layer.py`)

> **Diretriz:** Implementar a camada de reescrita e emojis preservando a compatibilidade com o hardware do usuário (CPU/Fedora) e com os módulos já existentes (`ocr.py`, `emojis.py`, `_qt_render_emoji`).

#### Etapa 1 — Detecção e Tracking (`TextTrack`)
* **Amostragem adaptativa:** Evitar varredura cega em 100% dos frames em vídeos longos; usar `0,25 s` prioritariamente nos trechos de mudança de quadro/entrada de legenda, com teto configurável de frames por vídeo.
* **Motor OCR:** Abstrair interface para permitir `tesseract` / `Windows.Media.Ocr` (já em `ocr.py`) e `PaddleOCR (lang='pt')` apenas como backend opcional.
* **Filtros de ruído:**
  * Descartar detecções com confiança `< 0.55`.
  * Descartar caixas com altura `< 24 px` ou largura `< 60 px`.
  * Descartar caixas nos primeiros `10%` e últimos `18%` da altura (UI do app e legenda nativa).
* **Agrupamento em `TextTrack`:** IoU ≥ `0.4` entre frames consecutivos gerando `{track_id, x, y, w, h, t_start, t_end, texts[], confidence, emoji_hits}`.
* **Descarte e limite:** remover tracks com duração `< 0.6 s` ou `< 3` frames; manter no máximo `6` tracks de maior confiança por vídeo.
* **Deslocamento:** quebrar em subtracks quando o deslocamento for `> 40 px`.

#### Etapa 2 — Transformação de Coordenadas (`core/coords.py`)
* Ordem obrigatória a partir de `(x, y, w, h)` e `TransformPlan`:
  1. Subtrair origem do crop: `x -= W * crop_pct`, `y -= H * crop_pct`.
  2. Aplicar escala: `s = 1080 / (W * (1 - 2 * crop_pct))` em `x, y, w, h`.
  3. Se `hflip` estiver ativo (condicional): `x = 1080 - x - w`.
  4. Grampear (clamp) dentro de `1080 x out_height`.
* **Testes obrigatórios:** 3 casos calculados à mão (sem flip, com flip, com crop alto).

#### Etapa 3 — Remoção do Texto Original
* Inserir `delogo` com margem de `2 px` e `enable='between(t,t_start,t_end)'`.
* Se o `delogo` gerar artefato (desvio padrão de pixel na região `> 40`), fazer fallback daquele track para cobertura (`crop` + `boxblur=8` + overlay opacidade `0.88` com cantos arredondados).
* **Guardrail:** se o texto ocupar `> 35%` da área do frame, marcar o vídeo como `text_heavy` e pular a reescrita.
* **Regressão:** vídeo sem texto não pode conter nenhum `delogo` no `argv` do `ffmpeg`.

#### Etapa 4 — Reescrita via LLM (2 Estágios / JSON Estrito)
* Uma chamada por vídeo com todos os tracks em JSON, usando o **catálogo unificado de modelos** (Gemini já integrado + provedor plugável por env, timeout `25 s`).
* **Contrato de saída estrito:**
  ```json
  {
    "tracks": [
      {
        "track_id": 1,
        "original": "3 truques que ninguém te conta",
        "rewritten": "3 truques que quase ninguém revela 🔥",
        "emoji_count": 1
      }
    ]
  }
  ```
* **Regras (sem contradição):** mesmo significado e gancho; variação de tamanho controlada (±30%); preservar números/nomes/promessas; traduzir para PT-BR se necessário; nunca inventar fatos; nunca inserir emoji no meio de palavra; se não houver emoji no original, permitir 1–3; se houver, manter contagem próxima; devolver apenas JSON.

#### Etapa 5 — Renderização Bonita e Precisa (`core/text_render.py`)
* **Emojis:** Usar clusters completos (`emojis.py`) e renderização colorida via Qt6/COLRv1 (`_qt_render_emoji` já existente no projeto), mantendo `pilmoji` apenas como opção futura caso necessário.
* **Tipografia e estilo:**
  * Pool de fontes em `assets/fonts/` (sorteada de forma consistente por vídeo).
  * Tamanho base para caber em `90%` da largura do box (mínimo `28 px`).
  * Contorno de `3 px` contrastante ou fundo em pílula arredondada (opacidade `0.75`).
  * Quebra de linha automática em até `3` linhas.
  * Posição dentro da mesma faixa vertical do box original (±60 px horizontal).
* **Sincronia:** `overlay` com `enable='between(t,t_start,t_end)'` após color grading, preservando exatamente `t_start`/`t_end` da track original.

#### Etapa 6 — Fallback Determinístico
* Em falha de API ou JSON inválido: mutação local via `assets/sinonimos_pt.json` + inversão leve de ordem + 1 emoji de `assets/emojis.json`.
* Se ainda não couber, renderizar texto original com fonte e cor distintas.

---

### Fase 5 — Estrutura e Modularização (Após KPI Estabilizado)
* Dividir `core.py` por fronteira de dependência (`video/`, `encode/`, `text/`, `clean/`) para remover `cv2`/`numpy`/`PIL` do import de módulo e destravar testes unitários sem stubs.
* Consolidar utilitários de UI em `ui_common.py`.
* Avaliar CI leve (`py_compile`, verificação de sinais/slots, suíte unitária + fumaça `ffmpeg`).

---

## 4. Critérios Globais de Aceite

* **Anti-Cópia:** Amostra de vídeos passando no gate de pHash (≥ 14/64) e correlação espectral de áudio (< 0.85), sem regressão visual severa.
* **Estabilidade:** Zero `except` silencioso em `detect_silences`; redução drástica nos silenciosos de `flow_browser.py`; encerramento limpo sem aviso de `WebEnginePage`.
* **Operação:** Cancelamento funcional em todas as exportações em lote; troca de modelo funcional com pré-flight e indicação de fallback; IPC sincronizando perfil e filas entre abas.
* **Camada de Texto:**
  * `coords.py`: 3 casos validados à mão.
  * Tracking: legenda fixa de 2 s gera exatamente 1 track com `t_start`/`t_end` corretos.
  * Emoji: renderizado em cor, nunca como caixa vazia.
  * Fallback: simulação de erro de API devolve texto mutado e não vazio.
  * Fit: texto longo (120 chars) gera até 3 linhas e cabe em 90% da largura.
  * Regressão: vídeo sem texto não inclui `delogo` no `argv`.

---

## 5. Baseline Confirmado na Fase 0

### 5.1. Thresholds Reais de `anti_copy.py` (Pré-Fase 1)

| Função | Intervalo | Parâmetros / Thresholds Reais | Observação |
| :--- | :--- | :--- | :--- |
| `detect_silences` | `L119–L149` | `noise_db=-32.0`, `min_duration=0.16`, `timeout=30` | `except Exception: return []` silencioso (`L148–L149`) |
| `_subtract_cuts` | `L157–L181` | ignora cortes `<= 0.02s`, mescla gap `<= 0.02s`, segmento mantido `>= 0.05s` | — |
| `_apply_flip_windows` | `L184–L211` | descarta subsegmento `< 0.04s`, funde adjacentes `< 0.002s` | Fragmenta vídeo em janelas alternadas |
| `build_anti_copy_plan` (HSL) | `L228–L234` | `hue ±[2.0, 6.5]°`, `sat 1±[0.03, 0.08]`, `bright ±[0.01, 0.03]`, `contrast 1±[0.015, 0.045]` | Sempre diferente de neutro quando ativo |
| `build_anti_copy_plan` (cortes) | `L237–L279` | `dur >= 2.2s`, margem `0.45s`, silêncio `>= 0.14s`, corte `42%–68%` (teto `0.28s`, mín `0.07s`, total `<= min(1.2s, 12%)`); fallback `1–3` cortes de `0.07–0.13s` | Sem recuo explícito ao redor da fala |
| `build_anti_copy_plan` (flips) | `L283–L303` | `dur >= 2.0s`, `1–3` janelas de `0.35–1.25s` (mín `0.30s`) entre `[0.55, dur-0.55]` | Inverte `base_flipped` dentro da janela |
| `build_overlay_png` | `L339–L436` | `opacity=0.11` (clamp `0.04–0.28`, `alpha_main` `10–72`), 4 cantos 2px + 28 pontos + texto opcional | Ainda contém fallback `_write_pure_png_rgba` (`L320–L336`) |
| `build_anti_copy_ffmpeg_cmd` | `L439–L534` | `trim`/`atrim`/`concat`, `hue`, `eq`, `overlay`, CFR `fps=<fps_clean>,setsar=1,format=yuv420p`, `-map_metadata -1`, `-fflags +bitexact` | Sem `afade`, sem pitch/`atempo`, sem crop e sem `noise` |
| `apply_anti_copy` | `L537–L654` | `core.sanitize_fps`, `cancel_cb`, fallback HW→SW (`is_hw_encoder` → `sw_encode_args`), `exiftool_clean`, `os.replace` | 2º passe separado quando invocado pós-render |

### 5.2. Tabela Compacta de Métricas do Repositório (AST)

> Total: **38 arquivos Python** | **19,433 linhas** | **97 `except` silenciosos**.

| Arquivo | Linhas | Max CC (Símbolo) | `except` Silenciosos |
| :--- | ---: | :--- | ---: |
| `app.py` | 2664 | `32` (`import_project`) | 3 |
| `core.py` | 2235 | `94` (`_box_alpha`) | 13 |
| `flow_browser.py` | 1818 | `54` (`_upload_ingredients`) | 34 |
| `poster_ui.py` | 1525 | `65` (`_post_via_qtwebengine`) | 3 |
| `batch_ui.py` | 1320 | `17` (`import_state`) | 4 |
| `flow_ui.py` | 985 | `21` (`_dispatch_next`) | 5 |
| `anti_copy.py` | 653 | `33` (`apply_anti_copy`) | 4 |
| `swap_video_ui.py` | 639 | `10` (`_build_queue`) | 0 |
| `batch_create.py` | 561 | `51` (`load_captions_file`) | 1 |
| `scene_splitter_ui.py` | 535 | `6` (`_refresh_list`) | 0 |
| `poster_queue.py` | 527 | `33` (`distribute_pending`) | 5 |
| `video_tools.py` | 481 | `29` (`split_second_scene`) | 0 |
| `ui_common.py` | 467 | `7` (`load_config`) | 2 |
| `tests/test_video_and_flow.py` | 461 | `9` (`test_flow_sop_resilience_identity_policy_fallback_and_kit`) | 1 |
| `gemini_helper.py` | 441 | `19` (`_call_gemini`) | 4 |
| `ig_poster_browser.py` | 435 | `39` (`_upload_reel_impl`) | 8 |
| `flow_queue.py` | 410 | `27` (`load`) | 0 |
| `anti_copy_ui.py` | 379 | `8` (`_run_standalone_batch`) | 2 |
| `profile_dialog.py` | 313 | `6` (`set_profile`) | 0 |
| `emojis.py` | 310 | `17` (`_consume_cluster`) | 1 |
| `ocr.py` | 251 | `16` (`_split_glued`) | 5 |
| `profiles.py` | 227 | `7` (`set_identity_photo`) | 1 |
| `projeto.py` | 223 | `20` (`processar_ganchos_reelsproj`) | 0 |
| `tests/test_anti_copy.py` | 181 | `9` (`test_plan_hsl_mirror_flips_and_silence_micro_cuts`) | 0 |
| `ai_config_ui.py` | 179 | `10` (`_save_profile_ai`) | 0 |
| `tests/test_poster.py` | 176 | `9` (`test_multi_account_distribution_and_migration`) | 0 |
| `tests/test_projeto.py` | 165 | `2` (`test_projeto_invalid_format_raises`) | 0 |
| `ig_skills.py` | 162 | `22` (`score_risk`) | 0 |
| `processar.py` | 156 | `21` (`main`) | 0 |
| `tests/test_emoji_rewrite.py` | 121 | `2` (`test_describe_emojis_for_ai_detects_restricted_and_compound`) | 0 |
| `photo_editor.py` | 80 | `17` (`apply_photo_adjustments`) | 0 |
| `tests/conftest.py` | 78 | `3` (`load_bold_font`) | 1 |
| `tests/test_text_detection.py` | 74 | `3` (`test_auto_text_boxes_detects_stroked_phrase`) | 0 |
| `tests/test_ig_skills.py` | 61 | `2` (`test_gemini_optimize_queue_prompt_and_sanitization_no_leetspeak`) | 0 |
| `tests/test_v2.py` | 54 | `2` (`test_profiles_crud`) | 0 |
| `tests/test_cut_detection.py` | 46 | `2` (`test_detect_cut_finds_transition`) | 0 |
| `tests/test_emojis.py` | 24 | `3` (`test_emoji_match_roundtrip`) | 0 |
| `tests/test_ocr.py` | 16 | `1` (`-`) | 0 |

---

## 6. Status de Conclusão das Fases (0 a 5)

| Fase | Status | Commits / Entregas Principais | Validação |
| :--- | :--- | :--- | :--- |
| **Fase 0** — Baseline, Higiene e P0-01 | ✅ Concluída | `ad20308`: remoção de leetspeak em `ig_skills.py`, limpeza de `.gitignore` / rastreamento, baseline AST registrado. | `tests/test_ig_skills.py` |
| **Fase 1** — Motor Anti-Cópia & KPI Gate | ✅ Concluída | `2bd978d`: gate pHash (≥14/64) + correlação espectral (<0.85) com até 3 tentativas, `afade`, pitch+`atempo`, crop 5–10%, ruído temporal, flip global condicional, encode em passe único e fumaça `ffmpeg` real. | `tests/test_anti_copy.py` (incl. `ffmpeg` real) |
| **Fase 2.1** — Logging Estruturado | ✅ Concluída | `611e85d`: `app_logging.py` (arquivo rotativo + ring buffer + `LogViewerDialog`), 0 `except` silenciosos em `flow_browser.py`, `core/**` e `ig_poster_browser.py`. | `tests/test_logging_phase21.py` |
| **Fase 2.2 / 2.3** — IPC, Shutdown & Catálogo de Modelos | ✅ Concluída | `28c1753`: `ipc_bus.py` (eventos canônicos, referências relativas, shutdown ordenado), schema `.reelsproj` (`info.batch`), `model_catalog.py` (catálogo unificado + fallback + pré-flight) e preview em tempo real (`f0d47f3`). | `tests/test_ipc_and_catalog.py` |
| **Fase 2.4** — Gaps Flow, Lote e Postador Playwright | ✅ Concluída | `624ada5`: `identity_prompt` em `profile_dialog.py`, `flow_ui.py` alinhado ao backend (`sheet_photo`, `include_3x4`, `prefer_2k`, atalhos de kit/falhas), botão **Cancelar** e controles `photo_editor` completos no Lote, aposentadoria total de `_post_via_qtwebengine` / `QtWebEngine` em `poster_ui.py` convergido para `PlaywrightInstagramDriver` multi-contas. | `tests/test_phase24_and_phase3.py`, `tests/test_poster.py`, `tests/test_video_and_flow.py` |
| **Fase 3** — Consistência UI/UX & `AudioCatalog` | ✅ Concluída | `624ada5` + delegação completa em `ui_common.py` (`set_status_badge`, `append_timestamped_log`, `run_async_worker`), seletor global de perfil na barra lateral (`app.py`), controle granular + edição inline na fila do Lote, `audio_catalog.py` (índice com hash/duração/origem, rotação com cooldown anti-repetição e normalização `loudnorm` + `afade`). | `tests/test_phase24_and_phase3.py` (incl. `ffmpeg` real) |
| **Fase 4** — Camada de Texto (`core/text_layer.py`) | ✅ Concluída | `core/coords.py` (transformação em 4 etapas), `core/text_layer.py` (amostragem adaptativa, OCR abstrato + PaddleOCR opcional, tracking `TextTrack` IoU≥0.4 / >40px split / teto 6, `delogo` +2px / fallback `boxblur=8` / guardrail `>35%` `text_heavy`, reescrita JSON estrito via catálogo LLM + fallback determinístico), `core/text_render.py` (emojis coloridos Qt6/COLRv1/RGBA, fit 90% ≤3 linhas ≥28px, contorno 3px ou pílula 0.75, sincronia `overlay`), `assets/sinonimos_pt.json` e `assets/emojis.json`. | `tests/test_text_layer_and_phase5.py` (incl. `ffmpeg` real) |
| **Fase 5** — Modularização `core/` & CI Leve | ✅ Concluída | Pacote `core/` (`core/encode/`, `core/clean/`, `core/video/`, `core/text/`, `core/_cv_pipeline.py` preservando `_box_alpha`), `import core` em pure-stdlib sem `cv2`/`numpy`/`PIL`, `scripts/ci_check.py` (`py_compile`, auditoria AST de slots Qt, 9 suítes headless) e `.github/workflows/ci.yml`. | `python3 scripts/ci_check.py` (56/56 arquivos compilados, 0 erros de slots Qt, 56/56 testes passando) |

### 6.1. Comparativo de Métricas AST (Baseline Fase 0 vs. Pós-Fase 5)

| Métrica / Módulo | Baseline (Fase 0) | Pós-Fase 5 |
| :--- | ---: | ---: |
| Arquivos Python verificados | 38 | **56** |
| `except` silenciosos (repositório inteiro) | 97 | **57** |
| `flow_browser.py` (`except` silenciosos) | 34 | **0** |
| `core.py` → pacote `core/**` (`except` silenciosos) | 13 | **0** |
| `ig_poster_browser.py` (`except` silenciosos) | 8 | **0** |
| `poster_ui.py` (linhas, após remover `_post_via_qtwebengine`) | 1525 | **1106** |
| `import core` carrega `cv2`/`numpy`/`PIL` | Sim (bloqueava testes sem stubs) | **Não (0 módulos pesados no import)** |

