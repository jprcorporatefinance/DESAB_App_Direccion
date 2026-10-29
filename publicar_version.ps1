<#
  Publica una versión nueva de DESAB · Gestión integral (se corre en la PC de JPR, con Docker Desktop abierto).

  Ejemplos:
    .\publicar_version.ps1 -Version 1.2.0                       # arma la imagen, la sube a GitHub y deja el zip en dist\
    .\publicar_version.ps1 -Version 1.2.0 -SoloZip              # sólo el zip (para enviarlo por correo o Drive)

  Antes, una sola vez:
    docker login ghcr.io -u <tu_usuario_github>     (la clave es un token con permiso write:packages)
    y poner tu cuenta en $Imagen (abajo) o en la variable de entorno DESAB_IMAGEN.
#>
param(
  [Parameter(Mandatory = $true)][ValidatePattern('^\d+\.\d+\.\d+$')][string]$Version,
  [string]$Imagen = $(if ($env:DESAB_IMAGEN) { $env:DESAB_IMAGEN } else { "ghcr.io/CUENTA_GITHUB/desab-gestion" }),
  [switch]$SoloZip
)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (git status --porcelain) { Write-Host "Hay cambios sin guardar en git: se guardan como parte de la versión $Version." }
Set-Content -Path VERSION -Value $Version -NoNewline
git add -A
git commit -m "Versión $Version" | Out-Null
git tag -f "v$Version" | Out-Null

if (-not $SoloZip) {
  if ($Imagen -like "*CUENTA_GITHUB*") { throw "Poné tu cuenta de GitHub en el parámetro -Imagen o en la variable DESAB_IMAGEN." }
  docker build --platform linux/amd64 --build-arg DESAB_VERSION=$Version -t "${Imagen}:$Version" -t "${Imagen}:estable" .
  docker push "${Imagen}:$Version"
  docker push "${Imagen}:estable"
  Write-Host "Imagen publicada: ${Imagen}:$Version (y :estable)"
}

New-Item -ItemType Directory -Force dist | Out-Null
$zip = "dist\desab-gestion-$Version.zip"
git -c core.autocrlf=false archive --format=zip --prefix=desab-gestion/ -o $zip HEAD     # sólo lo versionado: nunca viaja el .env ni los datos
$h = (Get-FileHash $zip -Algorithm SHA256).Hash
Set-Content "$zip.sha256" "$h  desab-gestion-$Version.zip"
Write-Host "Zip para Desab: $zip"
Write-Host "SHA-256: $h"
