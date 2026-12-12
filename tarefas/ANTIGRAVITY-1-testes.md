# Tarefa 1: suíte de testes automáticos (pytest)

## Objetivo
Criar testes que garantam que a detecção de frase e emojis não piore quando alguém mexer no código.

## Pode criar/editar
- `tests/` (pasta nova), `tests/conftest.py`, `tests/test_*.py`
- `pytest.ini`
- `requirements-dev.txt` (com `pytest`)

**Não edite** `core.py`, `app.py` (é das tarefas 0 e 4), `ocr.py`, `emojis.py`, `projeto.py`, `processar.py`. Só importe e chame as funções.

## O que testar (gere as imagens nos próprios testes com Pillow, sem depender de vídeos)
1. `core.auto_text_boxes(frame)`:
   - frase branca com contorno preto (fonte DejaVuSans-Bold ou Arial Bold, `stroke_width=3`) sobre uma foto/fundo colorido gera 1 caixa que contém o texto;
   - fundo sem texto gera lista vazia;
   - camiseta branca (retângulo branco grande sem contorno) não vira caixa.
2. `core._box_alpha(...)`: a máscara cobre ≥ 90% dos pixels das letras desenhadas e < 2% fora delas.
3. `core.detect_cut(path, info)`: vídeo sintético gerado com OpenCV `VideoWriter` (1,5 s de foto + 2 s de outra cena) devolve corte entre 1,4 e 1,6 s; vídeo todo parado devolve a duração inteira.
4. `emojis.match`: renderize 10 emojis com `core._emoji_font(64)` e confira que `match` devolve o mesmo emoji (pule o teste se a fonte não existir: `pytest.skip`).
5. `ocr._tidy`: `"seeucurtir"` vira `"se eu curtir"` (pule se `wordfreq` não estiver instalado), `"voce"` vira `"você"`, `"olha Isso aqui"` vira `"olha isso aqui"`.
6. `projeto.py` (pode não existir ainda quando você começar; pule com `pytest.importorskip("projeto")`): salvar e carregar um projeto devolve os mesmos dados.

## Pronto quando
`python -m pytest -q` passa no Windows. Escreva no fim deste arquivo quantos testes passaram.

## Resultado
20 testes passaram (`python -m pytest -q` → `20 passed in 1.35s`).
