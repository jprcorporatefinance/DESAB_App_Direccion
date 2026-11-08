@echo off
chcp 65001 >nul
rem DESAB - Recalcula las palancas de valor de punta a punta (doble clic).
rem Necesita la VPN para leer Clarion; sin VPN usa los ultimos datos guardados y avisa.
cd /d %~dp0
set DESAB_DB_USER=business.intelligence
set PYTHONIOENCODING=utf-8
echo.
echo  Recalculando las palancas de valor de DESAB. Tarda entre 5 y 15 minutos.
echo  No cierres esta ventana. El detalle queda en datos\valor\recalculo.log
echo.
python -m valor.calcular
echo.
pause
