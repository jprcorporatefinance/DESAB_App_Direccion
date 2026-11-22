@echo off
rem Instancia de desarrollo del Tablero de la Dirección (puerto 8796, sin ingreso, sólo esta PC). No publicar.
cd /d %~dp0..
set DESAB_DB_USER=business.intelligence
set DESAB_SIN_LOGIN=1
set DESAB_USUARIO_LOCAL=jpr
set DESAB_APP_PUERTO=8796
set DESAB_APP_HOST=127.0.0.1
set DESAB_CONSULTORIA=%~dp0..\entregables
python servidor.py
