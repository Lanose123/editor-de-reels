# Editor de Reels (Reconstrução Limpa)

> 📖 **[Manual do Usuário (com prints)](docs/MANUAL.md)**

Aplicativo desktop em Python + PySide6 para editar Reels em massa: substitui a foto estática inicial do vídeo mantendo a frase na tela (ou escrevendo uma nova), o áudio original, a marca d'água opcional e removendo metadados dos arquivos exportados.

## Requisitos
- Python 3.11+
- Dependências Python: `pip install -r requirements.txt`
- `ffmpeg` e `ffprobe` no `PATH`
- `exiftool` no `PATH` (opcional, para limpeza extra de metadados)

## Como executar
```bash
python app.py
```

## Frase copiada (OCR) e edição
No modo **Copiar a frase do Reels original**, o app lê a frase do vídeo e mostra o texto
numa caixa editável. Corrija o que precisar (botão **😀 Emojis** ou `Win + .`) e ela é escrita de novo na
foto nova, no mesmo lugar, tamanho e estilo. Desmarque "Reescrever com este texto" para
recortar as letras do quadro original como antes.

O OCR usa o reconhecimento nativo do Windows 10/11 (pacotes `winrt-*` do requirements).
Para ler acentos, tenha o idioma Português instalado no Windows (Configurações → Hora e
idioma). Se não houver OCR, o app tenta o Tesseract, se estiver instalado; senão é só
digitar a frase.

## Emojis
Os emojis da frase original são reconhecidos e entram no texto, inclusive entre palavras
e no fim da linha. Na reescrita, o emoji que veio do Reels é **recortado do vídeo
original e colado** (fica com o desenho do iPhone, igual ao original). Emoji novo,
digitado ou escolhido no botão **😀 Emojis**, usa a fonte de emojis do sistema.

## Detecção da frase
- Letras claras com contorno ou sombra escura, organizadas em linhas.
- Letras encostadas em fundo claro (roupa branca, parede) são separadas do fundo pelo tom.
- Estampas, folhas e rabiscos do cenário são descartados. Caixas em que o OCR não lê nenhuma
  palavra saem sozinhas.
- Para print ou foto por cima do vídeo, use **Marcar imagem**, que copia a área inteira.
- Para remover um vídeo ou foto, selecione e use **Remover**, a tecla Delete ou o botão
  direito. Ctrl/Shift+clique seleciona vários.
