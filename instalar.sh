#!/usr/bin/env bash
# DESAB · Gestión integral — instalación en un servidor Linux con Docker.
# Uso: en la carpeta descomprimida,   chmod +x *.sh && ./instalar.sh
set -euo pipefail
cd "$(dirname "$0")"
command -v docker >/dev/null || { echo "Falta Docker. Instalalo con: curl -fsSL https://get.docker.com | sh"; exit 1; }
docker compose version >/dev/null 2>&1 || { echo "Falta el plugin «docker compose» (Docker 24 o más nuevo)."; exit 1; }

if [ ! -f .env ]; then
  cp env.example .env
  echo "Se creó el archivo .env. Completá al menos DESAB_DB_PASSWORD y DESAB_ADMIN_CLAVE y volvé a correr ./instalar.sh"
  ${EDITOR:-nano} .env || true
  exit 0
fi
grep -q '^DESAB_DB_PASSWORD=.\+' .env || { echo "Falta DESAB_DB_PASSWORD en .env"; exit 1; }

if [ "$(grep -E '^DESAB_HTTPS=' .env | cut -d= -f2)" = "1" ]; then
  P=$(grep -E '^DESAB_PUERTO=' .env | cut -d= -f2); case "${P:-80}" in 80|443) echo "Con DESAB_HTTPS=1 poné DESAB_PUERTO=8790 y DESAB_ESCUCHA=127.0.0.1 en .env (el HTTPS interno usa 80 y 443)."; exit 1;; esac
fi
mkdir -p trabajo respaldos entregables certs
chown -R 1001:1001 trabajo 2>/dev/null || sudo chown -R 1001:1001 trabajo

set -a; . ./.env; set +a
if [ -n "${DESAB_IMAGEN:-}" ]; then
  echo "Bajando la imagen ${DESAB_IMAGEN}:${DESAB_VERSION}…"
  docker compose pull desab-gestion
  docker compose up -d desab-gestion
else
  echo "Armando la imagen con el código de esta carpeta (unos minutos la primera vez)…"
  docker compose up -d --build desab-gestion
fi
if [ "${DESAB_HTTPS:-0}" = "1" ]; then docker compose --profile https up -d https; fi

echo "Esperando que arranque…"
for i in $(seq 1 30); do
  curl -fs "http://127.0.0.1:${DESAB_PUERTO:-80}/salud" >/dev/null 2>&1 && break; sleep 2
done
echo "Primera lectura completa del ERP (10 a 20 minutos)…"
docker compose exec -T desab-gestion python -u servidor.py --actualizar-todo || echo "Revisá la conexión a la base: docker compose logs desab-gestion"
docker compose exec -T desab-gestion python servidor.py --preparar || true
echo
if [ "${DESAB_HTTPS:-0}" = "1" ]; then URL="https://${DESAB_DOMINIO:-gestion.desab.local}"; else P="${DESAB_PUERTO:-80}"; URL="http://${DESAB_DOMINIO:-$(hostname -I 2>/dev/null | awk '{print $1}')}$([ "$P" = "80" ] || echo ":$P")"; fi
case "${DESAB_TLS:-internal}" in internal|/*) DONDE="Desde la red de Desab o con la VPN conectada";; *) DONDE="Desde cualquier navegador";; esac
echo "Listo. $DONDE, entrá a $URL  con el usuario ${DESAB_ADMIN_USUARIO:-?} y la clave de DESAB_ADMIN_CLAVE."
echo "Al entrar te pide elegir una clave propia. Después creá los demás usuarios en Configuración → Usuarios y accesos."
