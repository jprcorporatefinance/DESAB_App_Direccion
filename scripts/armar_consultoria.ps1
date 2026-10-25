<#
  Arma la carpeta «entregables» que muestra el módulo Consultoría JPR, a partir de DESAB_ENTREGA_INTEGRAL.
  Corre en la PC de JPR. Deja:
    .\entregables\                         (para probar en esta PC)
    .\dist\desab-consultoria-AAAAMMDD.zip  (para enviar: en el servidor se descomprime dentro de /opt/desab/entregables)

  Copia sólo entregables (HTML, PDF, Excel, CSV, notas). No copia código, respaldos, el portal web, el kit de Claude,
  extracciones ni nada con claves. Volver a correrlo actualiza la copia (lo que se borró en el origen se borra acá).

    .\scripts\armar_consultoria.ps1
    .\scripts\armar_consultoria.ps1 -Origen "C:\Users\j_p_r\jpr\DESAB_ENTREGA_INTEGRAL" -SinBiblioteca
#>
param(
  [string]$Origen = "$env:USERPROFILE\jpr\DESAB_ENTREGA_INTEGRAL",
  [switch]$SinBiblioteca
)
$ErrorActionPreference = "Stop"
$raiz = Split-Path $PSScriptRoot -Parent
$dest = Join-Path $raiz "entregables"
if (-not (Test-Path $Origen)) { throw "No encuentro $Origen" }
New-Item -ItemType Directory -Force $dest | Out-Null

$carpetas = @("01_Gobierno", "02_Etapa1_Descriptivo", "03_Etapa2_Diagnostico", "04_Etapa3_Predictivo", "05_Etapa4_Prescriptivo",
              "06_Transversales", "07_Expedientes", "10_Capacitacion", "12_Accesos_y_Seguridad")
if (-not $SinBiblioteca) { $carpetas += "11_Biblioteca_y_Normativa" }
$sinArchivos = @("*.py", "*.pyc", "*.bin", "*.zip", "*.tar", "*.gz", "*.log", "*.bat", "*.ps1", "*.sh", "*.example", ".env*", "*.sqlite*", "*.joblib", "*.pkl", "~$*")
$sinCarpetas = @("__pycache__", "_para_borrar", ".git", "node_modules")

foreach ($c in $carpetas) {
  $o = Join-Path $Origen $c
  if (Test-Path $o) {
    robocopy $o (Join-Path $dest $c) /MIR /NFL /NDL /NJH /NJS /NP /XF $sinArchivos /XD $sinCarpetas | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy falló en $c ($LASTEXITCODE)" }
  }
}
$sim = Join-Path $Origen "08_Aplicaciones\D_Simuladores"
if (Test-Path $sim) {
  robocopy $sim (Join-Path $dest "08_Simuladores") /MIR /NFL /NDL /NJH /NJS /NP /XF ($sinArchivos + "*_tpl.html") /XD ($sinCarpetas + "paquete_para_DESAB") | Out-Null
  if ($LASTEXITCODE -ge 8) { throw "robocopy falló en simuladores ($LASTEXITCODE)" }
}
# archivos sueltos de la raíz (memo, una página, memoria razonada, qué cambió)
Get-ChildItem $Origen -File | Where-Object { $_.Extension -in ".html", ".pdf", ".md" } | Copy-Item -Destination $dest -Force

$tam = (Get-ChildItem $dest -Recurse -File | Measure-Object Length -Sum)
Write-Host ("Carpeta entregables: {0} archivos, {1:N0} MB" -f $tam.Count, ($tam.Sum / 1MB))

New-Item -ItemType Directory -Force (Join-Path $raiz "dist") | Out-Null
$zip = Join-Path $raiz ("dist\desab-consultoria-{0:yyyyMMdd}.zip" -f (Get-Date))
if (Test-Path $zip) { Remove-Item $zip }
Start-Sleep 3   # el antivirus o la sincronización suelen tener tomado el último archivo copiado
Push-Location $dest; tar.exe -a -c -f $zip *; $ok = $LASTEXITCODE; Pop-Location
if ($ok -ne 0) { throw "No se pudo armar el zip ($ok): volvé a correr el script" }
(Get-FileHash $zip -Algorithm SHA256).Hash | Out-File -Encoding ascii "$zip.sha256"
Write-Host "Para enviar: $zip  (en el servidor: unzip -o desab-consultoria-*.zip -d /opt/desab/entregables)"
