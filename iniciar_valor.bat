@echo off
chcp 65001 >nul
rem DESAB - Enlace para compartir «Como DESAB agrega valor» (puerto 8812, con clave).
rem Link: https://desab-valor.netlify.app  (Netlify -> tunel https://jpr.tail54cdbc.ts.net/valor -> 127.0.0.1:8812)
rem La clave esta en %USERPROFILE%\.desab\valor_clave.txt. El boton «Actualizar» corre «Actualizar todo» de la plataforma (necesita la VPN).
rem No cierres esta ventana mientras alguien la use.
cd /d %~dp0
set DESAB_DB_USER=business.intelligence
set DESAB_CONSULTORIA=%~dp0entregables
python -X utf8 -m plan_valor.servidor_valor
pause
