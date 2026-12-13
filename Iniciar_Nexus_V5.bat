@echo off
title Nexus V5 - lleva el freno
rem Lanza V5 con el freno a su cargo, abre el panel y graba la sesion en V5\datos\sesiones.
rem Hace falta el plugin de V5 puesto antes de cargar el escenario (lab_instalar.ps1 -Modo v5).
rem Para que solo mire: Iniciar_Nexus_V5.bat mirar
cd /d "%~dp0V5"
set PYTHONUTF8=1
chcp 65001 >nul
set MODO=--mandar
if /i "%~1"=="mirar" set MODO=
uv run python -m nexus5.agente --abrir %MODO%
echo.
pause
