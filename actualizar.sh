#!/usr/bin/env bash
# DESAB · Gestión integral — pasa a la última versión publicada (o a la que diga DESAB_VERSION en .env).
# Respalda antes la carpeta trabajo. Se puede programar todas las noches con cron:
#   15 3 * * * cd /opt/desab && ./actualizar.sh >> respaldos/actualizar.log 2>&1
set -euo pipefail
cd "$(dirname "$0")"
./respaldo.sh
set -a; . ./.env; set +a
if [ -n "${DESAB_IMAGEN:-}" ]; then
  docker compose pull desab-gestion
  docker compose up -d desab-gestion          # sólo reinicia si la imagen cambió
else
  docker compose up -d --build desab-gestion  # con el código nuevo que se copió en esta carpeta
fi
if [ "${DESAB_HTTPS:-0}" = "1" ]; then docker compose --profile https up -d https; fi
docker image prune -f >/dev/null
echo "Versión en uso: $(docker compose exec -T desab-gestion cat /app/VERSION 2>/dev/null || echo '?')"
