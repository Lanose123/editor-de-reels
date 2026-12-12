# Tarefas para o Antigravity

Cada arquivo `ANTIGRAVITY-*.md` é uma tarefa independente. Elas **não mexem** nos
arquivos em que o Claude está trabalhando ao mesmo tempo:

- Arquivos do Claude, **não editar**: `core.py`, `ocr.py`, `emojis.py`, `projeto.py`,
  `processar.py`, `edicoes/`.
- O **`app.py` agora é do Antigravity** (Tarefas 0 e 4). Comece pela **Tarefa 0**.

Ordem sugerida: 0 → 4 → 1 → 2 → 3.
- Cada tarefa diz exatamente quais arquivos ela pode criar ou mudar.

Fluxo: `git pull`, fazer a tarefa, rodar o que a tarefa pede para testar, commitar direto
na `main` com mensagem em português e `git push`. Se der conflito, `git pull --rebase`.
