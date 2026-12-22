#!/usr/bin/env bash
# Demo: builds a throwaway kingdom in /tmp and runs it in --simulado mode.
# No `claude` calls, no tokens, nothing outside /tmp. Usage: bash demo.sh [es|en]
set -euo pipefail

LANG_DEMO="${1:-es}"
SRC="$(cd "$(dirname "$0")" && pwd)"
DEMO="$(mktemp -d /tmp/kingdom-demo.XXXXXX)"
PORT="${KINGDOM_DEMO_PORT:-8778}"
export KINGDOM_NO_NOTIFY=1 KINGDOM_SIM_DELAY="${KINGDOM_SIM_DELAY:-1.2}"

mkdir -p "$DEMO/kingdom" "$DEMO/app"
for f in kingdom.py roles.py lessons.py guards.py health.py wizard.py proposals.py learning.py night.py doctor.py modules.py assess.py; do cp "$SRC/$f" "$DEMO/kingdom/"; done
for d in brakes templates web assets; do cp -R "$SRC/$d" "$DEMO/kingdom/$d"; done
git -C "$DEMO/app" init -q

if [ "$LANG_DEMO" = "en" ]; then
  DEV=developer; TESTER=tester; NAME="Demo Kingdom"; KING="Arthur"
  B1="Add a README with how to run the app"; B2="Fix the login bug [fail]"; B3="Try the signup flow like a new user"
else
  DEV=programador; TESTER=tester; NAME="Reino Demo"; KING="Arturo"
  B1="Añade un README con cómo arrancar la app"; B2="Arregla el fallo del login [falla]"
  B3="Prueba el alta como un usuario nuevo"
fi
cat > "$DEMO/answers.json" <<EOF
{"language": "$LANG_DEMO", "name": "$NAME", "king": "$KING", "purpose": "software",
 "buildings": [{"name": "app", "path": "$DEMO/app"}],
 "weekly_usd": 5, "task_usd": 1, "workers": 2}
EOF

cd "$DEMO/kingdom"
python3 kingdom.py init --respuestas "$DEMO/answers.json"
python3 kingdom.py tarea app "$DEV" "$B1" --rutas README.md
python3 kingdom.py tarea app "$DEV" "$B2" --rutas src/login.py docs/login.md
python3 kingdom.py tarea app "$TESTER" "$B3"

echo
echo "  City: http://127.0.0.1:$PORT   (simulated: the guard fails the task marked [fail]/[falla])"
echo
python3 kingdom.py servir --simulado --salir-al-vaciar --puerto "$PORT"

echo; python3 kingdom.py tareas --todas
echo; python3 kingdom.py faltas
echo; python3 kingdom.py lecciones
echo; python3 kingdom.py gasto
echo; PID=$(python3 kingdom.py proponer --nueva '{"kind": "set_workers", "workers": 3}' --motivo "demo")
python3 kingdom.py proponer --si "$PID"
echo; python3 kingdom.py noche --simulado --sin-web --salir-al-vaciar --tope 0.5
echo
echo "  Demo kingdom: $DEMO  (delete it when done)"
