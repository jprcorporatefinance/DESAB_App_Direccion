# DESAB · Gestión integral — pasa a la versión nueva (Windows). Respalda antes la carpeta trabajo.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force respaldos | Out-Null
Compress-Archive -Path trabajo -DestinationPath ("respaldos\trabajo_{0:yyyyMMdd_HHmm}.zip" -f (Get-Date)) -Force
$envs = @{}; Get-Content .env | Where-Object { $_ -match '^\s*[^#].*=' } | ForEach-Object { $k, $v = $_ -split '=', 2; $envs[$k.Trim()] = $v.Trim() }
if ($envs['DESAB_IMAGEN']) { docker compose pull desab-gestion; docker compose up -d desab-gestion } else { docker compose up -d --build desab-gestion }
if ($envs['DESAB_HTTPS'] -eq '1') { docker compose --profile https up -d https }
docker image prune -f | Out-Null
docker compose exec -T desab-gestion cat /app/VERSION
