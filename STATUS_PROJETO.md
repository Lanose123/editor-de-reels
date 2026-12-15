# Status do Projeto — Editor de Reels

> Documento consolidado com a arquitetura atual, funcionalidades implementadas, erros/limitações conhecidas de interface e código, e o que ainda falta implementar.

---

## 1. O que já existe no projeto

### 1.1. Aplicativo Desktop (`PySide6` + `OpenCV` + `Pillow` + `ffmpeg`)
* **[app.py](app.py)**: janela principal com barra lateral de navegação (`QStackedWidget`) e 4 abas:
  1. **🖼 Trocar foto**: fluxo original para substituir a foto inicial de Reels existentes, preservando frase (via OCR ou recorte de pixels), emojis originais do iPhone, áudio, marca d'água e modo de revisão rápida (`Ctrl+Enter`, notas, filtros).
  2. **🎬 Criar em lote** ([batch_ui.py](batch_ui.py) + [batch_create.py](batch_create.py)):
     * Importação de **Imagens** (grade com miniaturas), **Áudios** e **Legendas** (`.txt`/`.csv` ou **✨ Criar com Gemini AI**).
     * Pareamento **Em ordem**, **Aleatório**, **Todas combinações** ou **🧠 Combinar** (via Gemini).
     * **Canvas 9:16 interativo** (`DragPreviewLabel`): múltiplos blocos de texto independentes (`+ Texto`), seleção ao clique (texto ou foto), arraste para mover, alças nos cantos para redimensionar, botão **Centralizar** e badges ao vivo de **Hook Score** e **Risk Score** (com tooltip).
     * **Inspetor em abas**:
       * **Texto**: edição por bloco, **✨ Melhorar com Gemini**, tamanho (`50%`–`200%`), **😀 Emojis**, cor e remoção de bloco.
       * **Foto HSL** ([photo_editor.py](photo_editor.py)): escala, rotação, matiz (H), saturação (S), luminosidade (L), contraste e reset.
       * **Exportar**: duração **Igual ao áudio** ou **Duração fixa (s)** (fallback automático quando não há áudio), Ken Burns, limpar metadados, **Aplicar estilo/ajustes a todos** e **⬆ Exportar Lote** assíncrono com barra de progresso.
  3. **👤 Perfil da Modelo** ([profile_dialog.py](profile_dialog.py) + [profiles.py](profiles.py)): diálogo inicial ao abrir o app para entrar em perfil existente ou criar novo; gerenciamento de nome, estilo/nicho, notas, fotos e áudios anexados em `perfis/<slug>/`.
  4. **⚙ Config AI** ([ai_config_ui.py](ai_config_ui.py)): configuração da `GEMINI_API_KEY`, seletor de modelo (`Gemini 3.8 Flash`, `3.6 Flash`, `3.5 Flash Lite`, `3.1 Flash Lite`), opções marcáveis por modelo (arquétipos, tons, CTAs, tamanho da legenda) e diretrizes livres (persona, público-alvo, gatilhos, palavras proibidas, instruções extras).

### 1.2. Motor de IA, Skills e Projeto
* **[gemini_helper.py](gemini_helper.py)**: cliente Gemini com injeção *few-shot* de amostras das **102 frases reais únicas** de `edicoes/projeto.reelsproj`, priorização das instruções extras da modelo e trava automática para incluir o emoji `🔗` em CTAs de `link/l1nk na bio`.
* **[ig_skills.py](ig_skills.py)**:
  * `humanize_text`: remove travessões (`—`) e caracteres invisíveis de IA (preservando `\u200D` ZWJ de emojis compostos).
  * `score_hook`: pontuação `0–100` da força do gancho.
  * `score_risk`: pontuação `0–100` (`Baixo` / `Médio` / `Alto`) avaliando termos de shadowban, CTA explícito, excesso de maiúsculas/pontuação, tamanho do texto, duração, presença de áudio e limpeza de metadados.
  * `feed_fold_preview`: prévia dos primeiros `125` caracteres antes do `... mais`.
* **[projeto.py](projeto.py)**: salva e restaura `.reelsproj` com caminhos relativos e escrita atômica (`os.replace`), incluindo agora todo o estado da aba **Criar em lote** (`info["batch"]`).
* **[core.py](core.py)**, **[ocr.py](ocr.py)**, **[emojis.py](emojis.py)**, **[processar.py](processar.py)**, **[ui_common.py](ui_common.py)**: motor de vídeo/imagem, OCR (`Windows.Media.Ocr` / Tesseract), reconhecimento de emojis, CLI em lote e tema escuro.
* **[extension/](extension/)**: extensão Chrome MV3 para download de Reels/vídeos do Instagram.
* **[build/](build/)**, **[docs/MANUAL.md](docs/MANUAL.md)**, **[tests/](tests/)**: build PyInstaller/Inno Setup, manual e suíte de testes.

---

## 2. Problemas / Erros de Interface e Técnicos (Resolvidos vs. Pendentes)

### ✅ Resolvidos recentemente na `main`
* **Texto minúsculo e acentos/emojis quebrados no Linux (Fedora)** → corrigido com `fc-match`, cache de fontes TrueType, renderização nativa via Qt6 (`Noto-COLRv1.ttf`) com `prewarm_emojis` e substituição de `.ptp()` (removido no NumPy 2).
* **Emojis largos se sobrepondo (ex.: `👄🔥`)** → corrigido escalando dentro de caixa quadrada proporcional com espaçamento adequado.
* **Caixa de seleção gigante fora do texto** → corrigido mapeando `DragPreviewLabel` exatamente no retângulo do pixmap exibido e calculando `blk.rect` real.
* **Botão `Centralizar` cortado na barra superior** → corrigido compactando padding e rótulos (`Centralizar`, `+ Texto`, `Hook`, `Risco`).
* **Erro `int(None)` ao clicar em `🧠 Combinar`** → corrigido tratando índices `null`/`None` retornados pelo Gemini.
* **Travamento ao arrastar textos/sliders** → mitigado com cache LRU de fotos/fundos/miniaturas/fontes, coalescência de `16 ms` (`QTimer`) e chamadas do Gemini em `Worker` assíncrono.
* **Exportação de `.reelsproj` saindo vazia (`"reels": []`)** → corrigido salvando e restaurando `info["batch"]` no `.reelsproj`.
* **Exportação de vídeo falhando no Fedora (`ffmpeg-free`)** → adicionado fallback `libx264` → `libopenh264` → `mpeg4`, correção de `-loop 1` + `zoompan` e retenção do `Worker` para não ser coletado pelo GC.

### ⚠️ Pendentes / Não solucionados ainda (para atacar)
1. **Escolha de fonte e estilo avançado por bloco na aba Criar em Lote**:
   * Hoje a aba **Criar em Lote** renderiza apenas o estilo padrão (branco negrito com contorno preto). Falta seletor de **família de fonte**, **alinhamento**, **fundo/caixa atrás do texto**, **espessura do contorno/sombra** e **rotação de texto** na aba `Texto`.
2. **Edição de `text_blocks` sem recriar `rect` em tempo real no `render_batch_item`**:
   * Ao editar um texto com `font_scale` diferente ou mover na tela, a caixa de seleção só atualiza após o render do preview; também falta opção de **duplicar** bloco de texto e **excluir item individual da Fila de Lote** (ou reordenar a fila).
3. **Scroll e seleção múltipla nas listas da aba Criar em Lote**:
   * Faltam botões individuais para **remover item selecionado** de `Imagens`, `Áudios`, `Legendas` e `Fila de Lote` (atualmente só existe `Limpar` tudo), além de edição rápida de uma legenda direto na lista `Legendas`.
4. **HSL e Transformação Livre avançados**:
   * Ainda faltam sliders de **Brilho**, **Espelhar Horizontal/Vertical** (`flip_h` / `flip_v`) e **Posição X/Y numérica** na aba `Foto HSL` (já existem em `photo_editor.py`, mas não foram expostos na UI de `batch_ui.py`), além de suporte a arraste/zoom também por roda do mouse no canvas.
5. **Painel de Perfil e Config AI**:
   * Falta botão para **trocar/excluir perfil** direto da barra lateral sem precisar entrar na aba `Perfil da Modelo`, e falta aviso visual claro caso a `GEMINI_API_KEY` ainda não tenha sido salva antes de clicar em `Testar`.
6. **Barra inferior de exportação / cancelamento no lote**:
   * Falta botão **Cancelar** durante a exportação em lote (`_export_all` não expõe cancelamento na UI, apesar de `render_batch_item` suportar `cancel_cb`).
7. **Suíte de testes e higiene do repositório Git**:
   * `pytest` não foi executado no ambiente atual por falta das dependências instaladas na VM; os testes de `tests/test_v2.py` ainda não cobrem `score_risk`, `export_state`/`import_state` e `render_batch_item` com `ffmpeg`.
   * O repositório `.git` está com ~89 MB porque `reels-a-serem-usados.rar` (46 MB), 103 `.mp4` e arquivos `__pycache__/*.pyc` (do commit `a1ad6c0`) estão rastreados no Git.
8. **Bug pontual de tipagem/cache em `emojis.py`**:
   * `_features()` declara retorno de 2 elementos mas retorna 3; `_BANK` é cache global único que ignora mudanças na fonte passada.

---

## 3. O que falta implementar (Roadmap)

1. **Banco de Treinamento + Extrator de 1º Frame (`reference_bank.py`)** *(plano aprovado em `implementation_plan_ai_training.md`, ainda não codado)*:
   * Importar/gerenciar as 103 frases reais por categoria (`dialogo`, `enquete`, `pov`, `beneficio`) em `assets/frases_referencia.json`.
   * Botão na aba **⚙ Config AI** para **extrair frases do 1º frame de qualquer nova pasta de vídeos** usando **Gemini Vision** (funcionando no Linux sem depender do Windows OCR).
   * Suporte no Gemini para gerar **frases estruturadas em 2 blocos** (bloco superior + bloco inferior) já criando 2 `TextBlock` separados automaticamente na fila.
2. **Biblioteca de Áudios Inclusos (`assets/audios/`)**:
   * Incluir pasta padrão de áudios/trends prontos no projeto (ou importação em lote de pasta inteira) para que já venham pré-carregados ao abrir o app.
3. **Editor de Textos Avançado completo no Lote**:
   * Seletor de fonte, alinhamento, espaçamento entre linhas, caixa de fundo (estilo Instagram Stories/Reels), contorno/sombra e presets salvos no perfil da modelo.
4. **Automação Multiplataforma (Instagram / TikTok / Kwai)**:
   * Presets de exportação e geração de legenda de descrição separada do texto na tela (`Job A` vs `Job B` do `ig-caption`), além de integração com as demais skills enviadas (`claude-skills`, `marketingskills`, `social-media-skills`).
5. **Limpeza de Repositório e Testes Automatizados**:
   * Remover `__pycache__/`, `.rar` e `.mp4` pesados do rastreamento do Git e rodar a suíte completa `pytest` em ambiente com PySide6/OpenCV/ffmpeg.
