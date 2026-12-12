@echo off
setlocal EnableDelayedExpansion
set "BUILD_DIR=%~dp0"
set "ROOT_DIR=%BUILD_DIR%.."
cd /d "%ROOT_DIR%"

set "PY=python"
if exist "%ROOT_DIR%\.venv\Scripts\python.exe" set "PY=%ROOT_DIR%\.venv\Scripts\python.exe"

echo [1/3] Verificando PyInstaller...
"%PY%" -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    echo Instalando PyInstaller...
    "%PY%" -m pip install pyinstaller
    if errorlevel 1 (
        echo Falha ao instalar PyInstaller.
        exit /b 1
    )
)

echo [2/3] Gerando build\dist\EditorReels\EditorReels.exe...
"%PY%" -m PyInstaller --noconfirm --clean --distpath "%BUILD_DIR%dist" --workpath "%BUILD_DIR%work" "%BUILD_DIR%EditorReels.spec"
if errorlevel 1 (
    echo Falha ao gerar o executavel com PyInstaller.
    exit /b 1
)

set "OUT_DIR=%BUILD_DIR%dist\EditorReels"

echo [3/3] Copiando ffmpeg.exe e ffprobe.exe...
set "FF_SRC=%~1"
if not "%FF_SRC%"=="" (
    if exist "%FF_SRC%\ffmpeg.exe" copy /y "%FF_SRC%\ffmpeg.exe" "%OUT_DIR%\" >nul
    if exist "%FF_SRC%\ffprobe.exe" copy /y "%FF_SRC%\ffprobe.exe" "%OUT_DIR%\" >nul
)

if not exist "%OUT_DIR%\ffmpeg.exe" (
    for /f "delims=" %%F in ('where ffmpeg 2^>nul') do (
        if not exist "%OUT_DIR%\ffmpeg.exe" copy /y "%%F" "%OUT_DIR%\" >nul
    )
)
if not exist "%OUT_DIR%\ffprobe.exe" (
    for /f "delims=" %%F in ('where ffprobe 2^>nul') do (
        if not exist "%OUT_DIR%\ffprobe.exe" copy /y "%%F" "%OUT_DIR%\" >nul
    )
)

if not exist "%OUT_DIR%\ffmpeg.exe" (
    echo ffmpeg nao encontrado no PATH. Baixando build essentials do gyan.dev...
    set "FF_ZIP=%BUILD_DIR%work\ffmpeg-essentials.zip"
    set "FF_EXT=%BUILD_DIR%work\ffmpeg-essentials"
    powershell -NoProfile -ExecutionPolicy Bypass -Command ^
        "$ProgressPreference='SilentlyContinue'; " ^
        "Invoke-WebRequest -Uri 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip' -OutFile '%FF_ZIP%'; " ^
        "Expand-Archive -Path '%FF_ZIP%' -DestinationPath '%FF_EXT%' -Force; " ^
        "Get-ChildItem -Path '%FF_EXT%' -Recurse -Include ffmpeg.exe,ffprobe.exe | Copy-Item -Destination '%OUT_DIR%' -Force"
)

if exist "%OUT_DIR%\EditorReels.exe" (
    echo.
    echo Build concluido: %OUT_DIR%\EditorReels.exe
) else (
    echo Erro: EditorReels.exe nao foi gerado.
    exit /b 1
)
