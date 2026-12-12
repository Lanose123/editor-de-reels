# Tarefa 4: modo revisão rápida (depois da Tarefa 0, também no app.py)

## Objetivo
Conferir 100 Reels rápido: um por um, com atalhos.

## Pode editar
- `app.py` (só depois da Tarefa 0 estar na main)

## O que fazer
1. Atalhos: **Ctrl+→ / Ctrl+←** próximo/anterior Reels; **Ctrl+Enter** marca como revisado (✓)
   e vai pro próximo; **Ctrl+R** "Ler de novo" a frase.
2. Filtro acima da lista: Todos / Não revisados / Revisados / Sem frase.
3. Contador na barra de baixo: "37 de 103 revisados".
4. O estado "revisado" e um campo de **notas** (QLineEdit embaixo da frase) vão para o
   projeto no **Exportar** (`extras[i] = {"revisado": True, "notas": "..."}`).

## Pronto quando
Dá pra revisar o projeto inteiro só com o teclado, e o ✓ sobrevive a exportar e importar.
