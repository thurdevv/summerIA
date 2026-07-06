@echo off
REM %~dp0 = pasta deste .bat (= raiz do projeto Summer IA), com barra final.
cd /d "%~dp0"

python -m src.main

pause
