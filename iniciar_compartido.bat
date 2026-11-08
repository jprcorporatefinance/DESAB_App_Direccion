@echo off
chcp 65001 >nul
rem DESAB - Plataforma COMPARTIDA por la red privada de Tailscale, CON usuario y clave.
rem Usar este en lugar de iniciar.bat cuando otra persona (Andres) tiene que entrar desde su equipo.
rem No correr los dos a la vez: usan el mismo puerto 8790.
cd /d %~dp0
set DESAB_DB_USER=business.intelligence
set DESAB_SIN_LOGIN=
set DESAB_CONSULTORIA=%~dp0entregables
set ANTHROPIC_API_KEY_FILE=%USERPROFILE%\.desab\anthropic_api_key.txt
echo.
echo  DESAB compartida (con usuario y clave)
echo  Enlace para la red privada: https://jpr.tail54cdbc.ts.net:8444
echo  En esta PC tambien: http://localhost:8790
echo  No cierres esta ventana mientras alguien la use.
echo.
python servidor.py
pause
