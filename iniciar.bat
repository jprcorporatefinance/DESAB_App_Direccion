@echo off
rem DESAB · Gestión integral en la PC de JPR (desarrollo). Requiere la VPN para «Actualizar».
rem Sin ingreso con usuario: sólo para esta PC. NUNCA publicar este modo con un enlace.
cd /d %~dp0
set DESAB_DB_USER=business.intelligence
set DESAB_SIN_LOGIN=1
set DESAB_USUARIO_LOCAL=jpr
set DESAB_CONSULTORIA=%~dp0entregables
rem clave de la API de Claude (agentes): un archivo fuera del repositorio, nunca en este .bat
set ANTHROPIC_API_KEY_FILE=%USERPROFILE%\.desab\anthropic_api_key.txt
rem para probar el cotizador como un vendedor: set DESAB_VENDEDOR_LOCAL=89
start "" http://localhost:8790
python servidor.py
pause
