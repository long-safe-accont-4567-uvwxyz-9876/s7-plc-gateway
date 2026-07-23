<#
.SYNOPSIS
S7 网关仪表盘一键启动脚本

.DESCRIPTION
同时启动后端(FastAPI 8000)和前端(Vue 5173)。
- 默认连真实 PLC(用 config.yaml)
- 加 -Test 参数连模拟 PLC(用 config.test.yaml),无需真实 PLC 即可看效果

.PARAMETER Test
使用测试配置,启动模拟 PLC,无需真实硬件

.EXAMPLE
.\start_dashboard.ps1            # 连真实 PLC
.\start_dashboard.ps1 -Test      # 模拟模式(演示用)
#>
param([switch]$Test)

$ErrorActionPreference = "Stop"
$ROOT = Split-Path -Parent $MyInvocation.MyCommand.Definition
$BACKEND = Join-Path $ROOT "backend"
$FRONTEND = Join-Path $ROOT "frontend"

Write-Host "`n===== S7 网关仪表盘启动 =====" -ForegroundColor Cyan

# 启动后端
Write-Host "`n[1/2] 启动后端 (FastAPI :8000)..." -ForegroundColor Yellow
$backendCmd = "cd '$BACKEND'; python -m uvicorn main:app --host 127.0.0.1 --port 8000"
if ($Test) {
    Write-Host "  (测试模式:启动模拟 PLC + 测试配置)" -ForegroundColor Green
    # 先启动模拟 PLC
    Start-Process python -ArgumentList "$BACKEND\mock_plc.py" -WorkingDirectory $BACKEND
    Start-Sleep -Seconds 2
    $backendCmd = "cd '$BACKEND'; `$env:GATEWAY_CONFIG='$BACKEND\config.test.yaml'; python -m uvicorn main:app --host 127.0.0.1 --port 8000"
}
Start-Process powershell -ArgumentList "-NoExit", "-Command", $backendCmd

# 启动前端
Write-Host "`n[2/2] 启动前端 (Vite :5173)..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$FRONTEND'; npm run dev"

# 等待服务就绪
Write-Host "`n等待服务启动..." -ForegroundColor Gray
Start-Sleep -Seconds 5

# 打开浏览器
Write-Host "`n打开浏览器..." -ForegroundColor Yellow
Start-Process "http://localhost:5173"

Write-Host "`n===== 启动完成 =====" -ForegroundColor Cyan
Write-Host "前端仪表盘: http://localhost:5173" -ForegroundColor White
Write-Host "后端 API:   http://localhost:8000/api/status" -ForegroundColor White
Write-Host "API 文档:    http://localhost:8000/docs" -ForegroundColor White
if ($Test) {
    Write-Host "`n当前为测试模式,数据来自模拟 PLC。" -ForegroundColor Green
    Write-Host "连真实 PLC 请不加 -Test 参数重新运行。" -ForegroundColor Green
}
Write-Host "`n按回车键退出此窗口(后端和前端窗口会保持运行)`n" -ForegroundColor Gray
Read-Host
