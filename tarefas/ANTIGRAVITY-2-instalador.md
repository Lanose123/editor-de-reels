# Tarefa 2: gerar o .exe e o instalador

## Objetivo
Um `EditorReels.exe` (PyInstaller, uma pasta) que roda em Windows sem Python instalado, com ffmpeg junto.

## Pode criar/editar
- `build/` (pasta nova): `build/EditorReels.spec`, `build/build.bat`, `build/instalador.iss` (Inno Setup, opcional)
- `start.bat`
- `.gitignore` (só para ignorar `build/dist/` e `build/work/`)

**Não edite** `core.py`, `app.py` (é das tarefas 0 e 4), `ocr.py`, `emojis.py`, `projeto.py`, `processar.py`.

## Detalhes
- Ponto de entrada: `app.py`.
- Incluir: PySide6, opencv-python, numpy, Pillow, pacotes `winrt-*` do requirements e `wordfreq` (ele tem dados em `wordfreq/data`, use `collect_data_files('wordfreq')`).
- ffmpeg/ffprobe: o `core.py` procura no PATH e ao lado do executável. Baixe o build "essentials" do gyan.dev no `build.bat` (ou peça a pasta ao usuário) e copie `ffmpeg.exe`/`ffprobe.exe` para `dist/EditorReels/`.
- O app abre arquivos `.reelsproj` (projeto de edição). Associe a extensão `.reelsproj` ao exe no instalador Inno (opcional).
- `start.bat`: criar venv `.venv` se não existir, instalar requirements e rodar `python app.py`.

## Pronto quando
`build\build.bat` gera `build\dist\EditorReels\EditorReels.exe`, que abre a janela num Windows sem Python. Anote o tamanho final no fim deste arquivo.

## Resultado
- Pasta `build\dist\EditorReels\`: **798,2 MB** no total (`EditorReels.exe`: 6,38 MB; runtime Python/PySide6/OpenCV/wordfreq/winrt: ~374,5 MB; `ffmpeg.exe` + `ffprobe.exe` full build copiados do PATH: 423,7 MB — menor se usar o build *essentials* do gyan.dev).
- Executável validado abrindo sem erros no Windows.
