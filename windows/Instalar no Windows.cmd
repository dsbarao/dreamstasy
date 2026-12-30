@echo off
rem Pede para ser administrador e abre o instalador.
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile -ExecutionPolicy Bypass -File \"%~dp0dreamstasy.ps1\" %*'"
