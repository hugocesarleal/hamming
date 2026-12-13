@echo off
rem Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
rem Abre o Hamming com dois cliques. Na primeira vez, prepara o Python do programa
rem (pasta desktop\.venv) Toda vez que abre sem o atalho na área de trabalho, oferece criá-lo.
setlocal
chcp 65001 >nul
title Hamming
cd /d "%~dp0desktop"

if not exist ".venv\Scripts\pythonw.exe" (
  echo Primeira vez: preparando o Hamming. Isso leva alguns minutos e precisa de internet.
  echo.
  where py >nul 2>nul && (py -3 -m venv .venv) || (python -m venv .venv)
  if not exist ".venv\Scripts\python.exe" (
    echo Não encontrei o Python neste computador.
    echo Instale o Python 3.11 ou mais novo em https://www.python.org/downloads/
    echo marcando "Add python.exe to PATH", e dê dois cliques aqui de novo.
    pause
    exit /b 1
  )
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -e . || (
    echo.
    echo Não deu para instalar o Hamming. Confira a internet e tente de novo.
    pause
    exit /b 1
  )
  echo Pronto.
  echo.
)

rem Sem o atalho na área de trabalho (nunca criado ou apagado), oferece criar.
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\criar-atalho.ps1" -Perguntar

start "" ".venv\Scripts\pythonw.exe" -m hamming
