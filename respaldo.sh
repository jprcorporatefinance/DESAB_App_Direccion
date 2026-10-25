#!/usr/bin/env bash
# Copia comprimida de la carpeta trabajo (usuarios, presupuestos, tesorería, bancos, granos, fotos, historial).
# Guarda las últimas 30. Programarlo todos los días:  0 2 * * * cd /opt/desab && ./respaldo.sh
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p respaldos
f="respaldos/trabajo_$(date +%Y%m%d_%H%M).tar.gz"
tar -czf "$f" trabajo
ls -1t respaldos/trabajo_*.tar.gz | tail -n +31 | xargs -r rm -f
echo "Respaldo: $f"
