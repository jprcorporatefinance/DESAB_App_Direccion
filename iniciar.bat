@echo off
rem DESAB · Gestión integral en la PC de JPR (requiere VPN para «Actualizar»). Toma usuario y clave del conector desab-clarion.
cd /d %~dp0
set DESAB_DB_USER=business.intelligence
start "" http://localhost:8790
python servidor.py
pause
