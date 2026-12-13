#!/usr/bin/env bash
# Lance / arrête le serveur Oral Trainer en écoute LOCALE uniquement (127.0.0.1).
# Usage : scripts/serveur.sh {start|stop|restart|status}   (PORT=8765 par défaut)
#
# Détachement : setsid + nohup + stdin fermé → le serveur survit à la fin de la commande
# et du terminal. Il reste en revanche dans le cgroup de l'appelant : si l'appelant est un
# service systemd (ex. worker d'agent), l'arrêt de ce service l'emporte aussi. Pour une
# persistance réelle, faire superviser ce script par systemd (décision d'exploitation).
set -euo pipefail

RACINE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOTE="127.0.0.1"
PORT="${PORT:-8765}"
LOG="$RACINE/data/server.log"
PIDF="$RACINE/data/server.pid"

en_cours() { [[ -f "$PIDF" ]] && kill -0 "$(cat "$PIDF")" 2>/dev/null; }

demarrer() {
  if en_cours; then echo "déjà actif (pid $(cat "$PIDF"))"; return 0; fi
  mkdir -p "$RACINE/data"
  cd "$RACINE"
  setsid nohup python3 -m oral_trainer.server --host "$HOTE" --port "$PORT" \
    >>"$LOG" 2>&1 </dev/null &
  echo $! >"$PIDF"
  for _ in $(seq 1 25); do
    if python3 -c "import urllib.request,sys; urllib.request.urlopen('http://$HOTE:$PORT/api/health', timeout=1)" 2>/dev/null; then
      echo "actif sur http://$HOTE:$PORT/ (pid $(cat "$PIDF"), log $LOG)"; return 0
    fi
    sleep 0.2
  done
  echo "échec du démarrage — voir $LOG" >&2; return 1
}

arreter() {
  if en_cours; then
    local pid; pid="$(cat "$PIDF")"
    kill "$pid"
    for _ in $(seq 1 25); do kill -0 "$pid" 2>/dev/null || break; sleep 0.2; done  # attend la libération du port
    echo "arrêté (pid $pid)"
  else echo "inactif"; fi
  rm -f "$PIDF"
}

case "${1:-status}" in
  start) demarrer ;;
  stop) arreter ;;
  restart) arreter; demarrer ;;
  status) if en_cours; then echo "actif (pid $(cat "$PIDF")) sur $HOTE:$PORT"; else echo "inactif"; exit 3; fi ;;
  *) echo "usage : $0 {start|stop|restart|status}" >&2; exit 2 ;;
esac
