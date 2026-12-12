# Editor de Reels (Reconstrução Limpa)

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
