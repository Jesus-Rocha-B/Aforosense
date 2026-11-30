@echo off
chcp 65001 >nul
title AforoSense
cd /d "%~dp0Dashboard"
where node >nul 2>nul
if errorlevel 1 (
  echo No se encontro Node.js. Instalalo desde https://nodejs.org ^(version LTS^) y vuelve a ejecutar este archivo.
  pause
  exit /b 1
)
start "" http://localhost:3001
node server.js
pause
