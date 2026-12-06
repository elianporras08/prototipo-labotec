@echo off
REM Inicia el sistema en Windows con doble clic.
cd /d "%~dp0"

REM 1. La primera vez crea el entorno de Python e instala las librerias
if not exist venv (
    echo Instalando librerias, espere un momento...
    py -m venv venv
    venv\Scripts\python -m pip install -r requirements.txt
)

REM 2. Lee la direccion de la base de datos (Neon) desde base_de_datos.txt
if exist base_de_datos.txt (
    set /p DATABASE_URL=<base_de_datos.txt
) else (
    echo Falta el archivo base_de_datos.txt con la direccion de la base de datos.
    pause
    exit /b
)

REM 3. Abre el navegador y arranca el servidor
start "" http://localhost:5000
venv\Scripts\python app.py
pause
