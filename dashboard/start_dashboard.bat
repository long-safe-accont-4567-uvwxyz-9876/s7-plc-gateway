@echo off
REM S7 网关仪表盘一键启动(连真实 PLC)
powershell -ExecutionPolicy Bypass -File "%~dp0start_dashboard.ps1"
