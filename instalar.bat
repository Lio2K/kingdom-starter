@echo off
rem One-step installer for Windows / Instalador de un paso para Windows: double click it.
rem Checks Python 3.10+, git and Claude Code, explains how to get what is missing, sets up the kingdom (first
rem question: from scratch, or integrate what you already have module by module) and opens the web.
chcp 65001 >nul
setlocal
cd /d "%~dp0"
echo.
echo  Instalando tu reino... / Installing your kingdom...
echo.

set "PY="
where py >nul 2>nul && py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul && set "PY=python"
if not defined PY (
  echo  X Falta Python 3.10 o mas nuevo / Python 3.10 or newer is missing.
  echo    - Descargalo de / Download it from: https://www.python.org/downloads/
  echo    - Al instalar, marca "Add python.exe to PATH" / When installing, tick "Add python.exe to PATH".
  echo    - O en una ventana de PowerShell / Or in PowerShell: winget install Python.Python.3.12
  goto again
)
echo  OK Python

where git >nul 2>nul
if errorlevel 1 (
  echo  X Falta git / git is missing: https://git-scm.com/download/win
  echo    - O / Or: winget install Git.Git
  goto again
)
echo  OK git

where claude >nul 2>nul
if errorlevel 1 (
  echo  X Falta Claude Code, el programa que hace el trabajo de los agentes.
  echo    Claude Code is missing: it is the program that does the agents' work.
  echo    - Abre PowerShell y pega / Open PowerShell and paste:  irm https://claude.ai/install.ps1 ^| iex
  echo    - Guia / Guide: https://docs.anthropic.com/en/docs/claude-code/setup
  echo    - Luego escribe claude una vez para iniciar sesion / Then type claude once to log in.
  echo    - Para probar sin el / To try without it: %PY% kingdom.py init  y  %PY% kingdom.py servir --simulado
  goto again
)
echo  OK Claude Code
echo.

if not exist kingdom.json (
  %PY% kingdom.py init
  if errorlevel 1 goto again
)
if not exist kingdom.json (
  echo  Listo: no he instalado nada. / Done: nothing installed.
  goto end
)
echo.
echo  Abriendo la web del reino. Para pararlo, cierra esta ventana.
echo  Opening the kingdom's web. To stop it, close this window.
%PY% kingdom.py servir --abrir
goto end

:again
echo.
echo  Cuando lo tengas, vuelve a hacer doble clic en instalar.bat
echo  When you have it, double click instalar.bat again.
:end
echo.
pause
