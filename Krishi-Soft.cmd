@echo off
rem Krishi-Soft: double-click to start. On a new PC or in a new folder it first installs what is needed
rem (Python if missing, the .venv environment, the packages) - see tools\launch.ps1.
title Krishi-Soft
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\launch.ps1" %*
