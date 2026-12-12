# Tarefas para o Antigravity

Cada arquivo `ANTIGRAVITY-*.md` é uma tarefa independente. Elas **não mexem** nos
arquivos em que o Claude está trabalhando ao mesmo tempo:

- Arquivos do Claude, **não editar**: `core.py`, `app.py`, `ocr.py`, `emojis.py`,
  `projeto.py`, `processar.py`, `edicoes/`.
- Cada tarefa diz exatamente quais arquivos ela pode criar ou mudar.

Fluxo: `git pull`, fazer a tarefa, rodar o que a tarefa pede para testar, commitar direto
na `main` com mensagem em português e `git push`. Se der conflito, `git pull --rebase`.
