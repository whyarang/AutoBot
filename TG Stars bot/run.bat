@echo off
cd /d "%~dp0"
chcp 65001 >nul
python manager.py
if errorlevel 1 pause
