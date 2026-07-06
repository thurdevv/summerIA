@echo off
REM Launcher da GUI web (FastAPI + WebSocket + janela Edge --app).
REM %~dp0 = pasta deste .bat (= raiz do projeto Summer IA), com barra final.
cd /d "%~dp0"

python -m src.gui_web

pause
