@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Criando ambiente virtual .venv...
    python -m venv .venv
    if errorlevel 1 (
        echo Erro ao criar .venv. Verifique se o Python 3.11+ esta instalado no PATH.
        pause
        exit /b 1
    )
)

echo Instalando/atualizando dependencias...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul 2>&1
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo Erro ao instalar dependencias.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" app.py %*
if errorlevel 1 pause
