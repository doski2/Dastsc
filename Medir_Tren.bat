@echo off
title Nexus V5 - mide un tren nuevo (DA TRACCION)
rem Acelera y frena solo para medir el tren: lo unico de V5 que da traccion (ADR 0011).
rem Antes: plugin de V5 puesto (lab_instalar.ps1 -Modo v5), escenario cargado, tren parado,
rem puertas cerradas, inversor adelante y Nexus V5 cerrado. Tu sigues en la cabina.
rem Opciones: --km 10   --vmax 60   --todo   --ver class143   --simular class143
cd /d "%~dp0V5"
set PYTHONUTF8=1
chcp 65001 >nul
uv run python -m nexus5.herramientas.medir_tren %*
echo.
pause
