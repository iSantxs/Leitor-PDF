@echo off
chcp 65001 > nul
title Leitor de PDF — Comprovantes
cd /d "%~dp0"
python main.py
if errorlevel 1 (
    echo.
    echo  ERRO ao iniciar. Execute "instalar.bat" primeiro.
    pause
)
