# Guarda la clave de la API de Anthropic (mellizo digital por API) en %USERPROFILE%\.desab\anthropic_api_key.txt,
# fuera del repositorio. La clave se pide sin mostrarla y no queda en el historial de la consola.
$dest = Join-Path $env:USERPROFILE '.desab\anthropic_api_key.txt'
New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null
$s = Read-Host 'Pega la clave nueva de Anthropic (empieza con sk-ant-) y Enter' -AsSecureString
$b = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
try { $k = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b).Trim() } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b) }
if (-not $k.StartsWith('sk-ant-')) { Write-Host 'Eso no parece una clave de Anthropic (no empieza con sk-ant-). No se guardó nada.' -ForegroundColor Red; return }
[IO.File]::WriteAllText($dest, $k)
$k = $null
Write-Host ('Clave guardada en ' + $dest + ' a las ' + (Get-Item $dest).LastWriteTime + ' (' + (Get-Item $dest).Length + ' caracteres).') -ForegroundColor Green
