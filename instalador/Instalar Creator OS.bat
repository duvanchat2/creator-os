@echo off
rem Doble clic: abre el instalador de Creator OS (Windows). No necesita permisos de administrador.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0instalar.ps1" %*
