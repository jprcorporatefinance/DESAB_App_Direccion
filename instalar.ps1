# DESAB · Gestión integral — instalación en Windows con Docker Desktop (o Docker Engine con WSL2).
# Uso: en la carpeta descomprimida, abrir PowerShell y correr:   powershell -ExecutionPolicy Bypass -File .\instalar.ps1
$ErrorActionPreference = "Continue"
Set-Location $PSScriptRoot
function Falla($m) { Write-Host ""; Write-Host "ERROR: $m" -ForegroundColor Red; exit 1 }
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { Falla "Falta Docker Desktop: https://www.docker.com/products/docker-desktop/" }
docker info *> $null; if ($LASTEXITCODE -ne 0) { Falla "Docker no está corriendo: abrí Docker Desktop, esperá que diga «Engine running» y volvé a ejecutar." }
if (-not (Test-Path .env)) { Copy-Item env.example .env; notepad .env; Write-Host "Completá .env (DESAB_DB_PASSWORD y DESAB_ADMIN_CLAVE), guardá y volvé a ejecutar."; exit 0 }
$envs = @{}; Get-Content .env -Encoding UTF8 | Where-Object { $_ -match '^\s*[^#].*=' } | ForEach-Object { $k, $v = $_ -split '=', 2; $envs[$k.Trim()] = $v.Trim() }
if (-not $envs['DESAB_DB_PASSWORD']) { Falla "Falta DESAB_DB_PASSWORD en .env" }
$https = $envs['DESAB_HTTPS'] -eq '1'
$puerto = if ($envs['DESAB_PUERTO']) { $envs['DESAB_PUERTO'] } else { '80' }
if ($https -and $puerto -in @('80', '443')) { Falla "Con DESAB_HTTPS=1 el HTTPS interno usa los puertos 80 y 443: poné DESAB_PUERTO=8790 y DESAB_ESCUCHA=127.0.0.1 en .env (o DESAB_HTTPS=0 para entrar por http)." }
New-Item -ItemType Directory -Force trabajo, respaldos, entregables, certs | Out-Null

if ($envs['DESAB_IMAGEN']) { docker compose pull desab-gestion; docker compose up -d desab-gestion } else { docker compose up -d --build desab-gestion }
if ($LASTEXITCODE -ne 0) { Falla "No arrancó el contenedor. Mirá el mensaje de arriba (¿el puerto $puerto está ocupado por otro programa?)." }
if ($https) { docker compose --profile https up -d https; if ($LASTEXITCODE -ne 0) { Falla "No arrancó el HTTPS interno (mirá el mensaje de arriba)." } }

Write-Host "Esperando que arranque..."
$ok = $false
for ($i = 0; $i -lt 40 -and -not $ok; $i++) { Start-Sleep 3; docker compose exec -T desab-gestion python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8790/salud',timeout=3)" *> $null; $ok = $LASTEXITCODE -eq 0 }
if (-not $ok) { docker compose logs --tail 40 desab-gestion; Falla "La plataforma no responde (registro arriba)." }

docker compose exec -T desab-gestion python -c "import db;c=db.conectar();c.close()"
if ($LASTEXITCODE -ne 0) { Falla "La plataforma arrancó pero no llega a la base del sistema: revisá la VPN o la red, DESAB_DB_HOST y DESAB_DB_PASSWORD." }

Write-Host "Primera lectura completa del ERP (10 a 25 minutos, no cierres esta ventana)..."
docker compose exec -T desab-gestion python -u servidor.py --actualizar-todo
$lect = $LASTEXITCODE
docker compose exec -T desab-gestion python servidor.py --preparar
$dom = if ($envs['DESAB_DOMINIO']) { $envs['DESAB_DOMINIO'] } else { $env:COMPUTERNAME }
$url = if ($https) { "https://$dom" } elseif ($puerto -ne '80') { "http://${dom}:$puerto" } else { "http://$dom" }
$loc = if ($https) { "https://localhost" } elseif ($puerto -ne '80') { "http://localhost:$puerto" } else { "http://localhost" }
Write-Host ""
if ($lect -ne 0) { Write-Host "Atención: alguna parte de la primera lectura falló (detalle arriba). Se puede repetir con el botón «Actualizar todo»." -ForegroundColor Yellow }
Write-Host "Listo. En este equipo: $loc   ·   Desde la red de Desab o con la VPN: $url" -ForegroundColor Green
Write-Host "Usuario $($envs['DESAB_ADMIN_USUARIO']) con la clave de DESAB_ADMIN_CLAVE (al entrar pide cambiarla)."
