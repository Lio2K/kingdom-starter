#!/usr/bin/env bash
# One-step installer for macOS and Linux / Instalador de un paso para macOS y Linux.
# Checks Python 3.10+, git and Claude Code, explains how to get what is missing, sets up the kingdom (first
# question: from scratch, or integrate what you already have module by module) and opens the web. Run it with: bash instalar.sh   (or double click it if your system allows).
set -u
cd "$(dirname "$0")"

if [ "${LANG:-}" != "${LANG#es}" ] || [ "${LANGUAGE:-}" != "${LANGUAGE#es}" ]; then ES=1; else ES=0; fi
say() { if [ "$ES" = 1 ]; then echo "$1"; else echo "$2"; fi; }
stop() { echo; say "Cuando lo tengas, vuelve a ejecutar: bash instalar.sh" "When you have it, run again: bash instalar.sh"; exit 1; }

echo
say "👑  Instalando tu reino…" "👑  Installing your kingdom…"

PY=""
for p in python3 python; do
  if command -v "$p" >/dev/null 2>&1 && "$p" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then PY="$p"; break; fi
done
if [ -z "$PY" ]; then
  say "✗ Falta Python 3.10 o más nuevo (es el lenguaje en el que está hecho el reino)." \
      "✗ Python 3.10 or newer is missing (the kingdom is written in it)."
  if [ "$(uname)" = "Darwin" ]; then
    say "  → Descárgalo de https://www.python.org/downloads/ (botón amarillo) e instálalo con doble clic." \
        "  → Download it from https://www.python.org/downloads/ (yellow button) and install it with a double click."
  else
    say "  → En Ubuntu/Debian: sudo apt install python3   ·   o desde https://www.python.org/downloads/" \
        "  → On Ubuntu/Debian: sudo apt install python3   ·   or from https://www.python.org/downloads/"
  fi
  stop
fi
say "✓ Python: $($PY --version)" "✓ Python: $($PY --version)"

if ! command -v git >/dev/null 2>&1; then
  say "✗ Falta git (guarda cada cambio para poder deshacerlo)." "✗ git is missing (it saves every change so it can be undone)."
  if [ "$(uname)" = "Darwin" ]; then
    say "  → Escribe: xcode-select --install   y acepta." "  → Type: xcode-select --install   and accept."
  else
    say "  → sudo apt install git   ·   o https://git-scm.com/downloads" "  → sudo apt install git   ·   or https://git-scm.com/downloads"
  fi
  stop
fi
say "✓ git" "✓ git"

if ! command -v claude >/dev/null 2>&1; then
  say "✗ Falta Claude Code, el programa que hace el trabajo de los agentes." \
      "✗ Claude Code is missing: it is the program that does the agents' work."
  say "  → Instálalo así:  curl -fsSL https://claude.ai/install.sh | bash" "  → Install it with:  curl -fsSL https://claude.ai/install.sh | bash"
  say "    Guía: https://docs.anthropic.com/en/docs/claude-code/setup  ·  luego escribe claude una vez para iniciar sesión." \
      "    Guide: https://docs.anthropic.com/en/docs/claude-code/setup  ·  then type claude once to log in."
  say "  (Para probar sin él: $PY kingdom.py init  y  $PY kingdom.py servir --simulado)" \
      "  (To try without it: $PY kingdom.py init  and  $PY kingdom.py serve --simulated)"
  stop
fi
say "✓ Claude Code" "✓ Claude Code"

if [ ! -f kingdom.json ]; then
  "$PY" kingdom.py init || exit 1
fi
if [ ! -f kingdom.json ]; then  # path B ("I have something") with nothing chosen: nothing to open
  say "Listo: no he instalado nada. Para volver a empezar: bash instalar.sh" "Done: nothing installed. To start again: bash instalar.sh"
  exit 0
fi
echo
say "Abriendo la web del reino. Para pararlo: Ctrl+C en esta ventana." "Opening the kingdom's web. To stop it: Ctrl+C in this window."
exec "$PY" kingdom.py servir --abrir
