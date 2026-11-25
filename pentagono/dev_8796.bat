@echo off
rem Instancia de desarrollo del Tablero de la Dirección (puerto 8796, sin ingreso, sólo esta PC). No publicar.
cd /d %~dp0..
set DESAB_DB_USER=business.intelligence
set DESAB_SIN_LOGIN=1
set DESAB_USUARIO_LOCAL=jpr
set DESAB_APP_PUERTO=8796
set DESAB_APP_HOST=127.0.0.1
set DESAB_CONSULTORIA=%~dp0..\entregables
rem clave de la API de Claude (mellizo digital): un archivo fuera del repositorio, igual que iniciar.bat
set ANTHROPIC_API_KEY_FILE=%USERPROFILE%\.desab\anthropic_api_key.txt
rem el mellizo del Tablero usa el abono de JPR (Claude Code, plan Team) en esta PC; en un servidor compartido va por la API
set DESAB_MELLIZO_MODO=abono
python servidor.py
