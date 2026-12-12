# Tarefa 0 (PRIORIDADE MÁXIMA): abrir/salvar projeto no app + recarregar sozinho

Faça esta antes das outras. Ela é **dona do `app.py`**: o Claude não vai mexer no `app.py`
enquanto ela não estiver na main (o Claude trabalha em `core.py`, `projeto.py`,
`processar.py` e `edicoes/`).

## Objetivo
O usuário abre `edicoes/projeto.reelsproj` no app e vê os 103 Reels já editados (foto nova,
corte, frase revisada, emojis de iPhone), confere, ajusta e exporta. Depois de um `git pull`
que muda o projeto, o app recarrega sozinho.

## API pronta (não edite, só use) — `projeto.py`
```python
import projeto
jobs, raw, info = projeto.carregar(caminho)   # jobs: list[core.Job] com caminhos absolutos
projeto.salvar(caminho, jobs, extras, info)   # extras[i]: dict extra por Reels (ex.: {"notas": "...", "revisado": True})
projeto.EXTENSAO == ".reelsproj"
```
`raw[i]` tem os campos crus do Reels i, incluindo `"notas"` e `"revisado"` quando existem.

## O que fazer em `app.py`
1. **Menu Arquivo** (QMenuBar) com:
   - **Importar projeto…** (Ctrl+O): `QFileDialog` filtrando `*.reelsproj`. Limpa as listas e, para
     cada `job`, cria um `ReelItem` com `item.job = job`, `item.manual_photo = True`,
     `item.ready = True`, status vindo do projeto. Não rode `auto_text_boxes`/OCR de novo
     (o projeto já traz tudo). Gere a miniatura com `core.read_frame` em `job.cut * 0.5`.
     Também coloque as fotos usadas (`job.photo`, sem repetir) na lista de fotos.
   - **Exportar projeto…** (Ctrl+S): salva o estado atual (todos os `item.job`, com as
     edições feitas na tela) com `projeto.salvar`. Se o projeto foi importado, sugere o mesmo caminho.
   - **Exportar projeto como…**.
2. **Recarregar sozinho**: `QFileSystemWatcher` no arquivo importado. Quando mudar (git pull),
   espere 500 ms (QTimer single shot; o Git troca o arquivo inteiro, então re-adicione o
   caminho ao watcher depois), recarregue e mostre na barra de status
   "Projeto atualizado (git pull)". Mantenha selecionado o mesmo Reels (pelo nome do arquivo).
   Se o usuário tiver edições não salvas, pergunte antes de recarregar.
3. **Arrastar e soltar** um `.reelsproj` na janela também importa.
4. **Abrir pela linha de comando**: `python app.py edicoes/projeto.reelsproj` abre direto.
5. **Na lista de Reels**, mostre um ✓ antes do nome quando `raw[i].get("revisado")`, e as
   `notas` no tooltip.
6. Ao **importar**, o `job.text.layouts` traz `emoji_imgs` (recortes dos emojis originais).
   Não apague esse campo ao editar a frase: o `core.render_rewrite_layer` usa ele pra colar
   o emoji de iPhone.

## Testar
- `python processar.py --sem-previas` (gera `edicoes/projeto.reelsproj`) e depois
  `python app.py edicoes/projeto.reelsproj`: os Reels aparecem com foto e frase.
- Edite o `.reelsproj` num editor de texto (mude uma frase) e salve: o app recarrega sozinho.
- Exportar, fechar, importar de novo: tudo igual.

## Pronto quando
Os 4 testes acima funcionam no Windows. Commit direto na `main`.
