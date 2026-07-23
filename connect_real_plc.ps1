<#
.SYNOPSIS
S7-200 SMART 真实 PLC 连接脚本

.DESCRIPTION
完整流程:配置网卡IP → 扫描PLC → 测试S7连接 → 启动仪表盘
对标 S7-200 SMART:rack=0, slot=1, port=102

.PARAMETER PlcIp
已知的 PLC IP 地址(跳过扫描直接连接)

.PARAMETER NicName
以太网网卡名称(默认"以太网")

.EXAMPLE
.\connect_real_plc.ps1                          # 扫描模式
.\connect_real_plc.ps1 -PlcIp 192.168.2.1       # 已知IP直接连
#>
param(
    [string]$PlcIp = "",
    [string]$NicName = "以太网"
)

$ErrorActionPreference = "Stop"
$ROOT = Split-Path -Parent $MyInvocation.MyCommand.Definition

Write-Host ""
Write-Host "======================================================" -ForegroundColor Cyan
Write-Host "  S7-200 SMART 真实 PLC 连接向导" -ForegroundColor Cyan
Write-Host "======================================================" -ForegroundColor Cyan

# ===== Step 1: 检查网卡状态 =====
Write-Host "`n[1/4] 检查网卡状态..." -ForegroundColor Yellow
$nic = Get-NetAdapter -Name $NicName -ErrorAction SilentlyContinue
if (!$nic) {
    Write-Host "  网卡 '$NicName' 不存在。可用网卡:" -ForegroundColor Red
    Get-NetAdapter | Format-Table Name, Status, LinkSpeed -AutoSize
    $NicName = Read-Host "请输入要使用的网卡名称"
    $nic = Get-NetAdapter -Name $NicName -ErrorAction SilentlyContinue
    if (!$nic) { Write-Host "网卡不存在,退出" -ForegroundColor Red; exit 1 }
}

if ($nic.Status -ne "Up") {
    Write-Host "  [警告] 网卡 '$NicName' 状态: $($nic.Status)" -ForegroundColor Red
    Write-Host "  请确认:" -ForegroundColor Red
    Write-Host "    1. 网线已插入电脑网口和 PLC 网口" -ForegroundColor White
    Write-Host "    2. PLC 已上电(网口指示灯亮)" -ForegroundColor White
    Write-Host ""
    $cont = Read-Host "网线插好了吗?继续? (y/n)"
    if ($cont -ne "y") { Write-Host "请插好网线后重新运行此脚本"; exit 0 }
    # 重新检查
    $nic = Get-NetAdapter -Name $NicName
    if ($nic.Status -ne "Up") {
        Write-Host "  网卡仍然未连接,请检查网线和 PLC 电源后重试" -ForegroundColor Red
        exit 1
    }
}
Write-Host "  [OK] 网卡 '$NicName' 已连接 ($($nic.LinkSpeed))" -ForegroundColor Green

# ===== Step 2: 配置网卡 IP =====
Write-Host "`n[2/4] 配置网卡 IP..." -ForegroundColor Yellow
$nicIp = (Get-NetIPAddress -InterfaceAlias $NicName -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.PrefixOrigin -ne "WellKnown" }).IPAddress

if ($PlcIp) {
    # 已知 PLC IP,根据它算网卡 IP(同网段,.250)
    $parts = $PlcIp.Split(".")
    $nicIpTarget = "$($parts[0]).$($parts[1]).$($parts[2]).250"
} else {
    # 扫描模式,用西门子默认网段 192.168.2.x
    $nicIpTarget = "192.168.2.250"
}

Write-Host "  目标网卡 IP: $nicIpTarget (子网掩码: 255.255.255.0)"
if ($nicIp -and $nicIp -ne "192.168.2.250") {
    Write-Host "  当前 IP: $nicIp"
}

try {
    # 移除旧 IP 配置,设置新静态 IP
    Remove-NetIPAddress -InterfaceAlias $NicName -Confirm:$false -ErrorAction SilentlyContinue
    New-NetIPAddress -InterfaceAlias $NicName -IPAddress $nicIpTarget -PrefixLength 24 -ErrorAction Stop | Out-Null
    Write-Host "  [OK] 网卡 IP 已设置为 $nicIpTarget" -ForegroundColor Green
} catch {
    Write-Host "  [警告] 设置 IP 失败(可能已设置): $_" -ForegroundColor DarkYellow
    # 如果已设置同网段IP,继续
}

# ===== Step 3: 扫描或直连 PLC =====
Write-Host "`n[3/4] 搜索 S7-200 SMART PLC..." -ForegroundColor Yellow

if ($PlcIp) {
    # 已知 IP,直接测试 102 端口
    Write-Host "  测试 $PlcIp`:102 ..."
    $tcp = New-Object System.Net.Sockets.TcpClient
    try {
        $tcp.Connect($PlcIp, 102)
        Write-Host "  [OK] $PlcIp`:102 可连接!" -ForegroundColor Green
        $tcp.Close()
    } catch {
        Write-Host "  [失败] 无法连接 $PlcIp`:102" -ForegroundColor Red
        Write-Host "  请检查 PLC 是否上电、IP 是否正确、PUT/GET 是否启用" -ForegroundColor Red
        exit 1
    }
} else {
    # 扫描模式
    $scanRanges = "$nicIpTarget/24"
    Write-Host "  扫描网段: $scanRanges"
    Push-Location $ROOT
    python scan_plc.py $scanRanges
    Pop-Location

    $found = Read-Host "`n扫描完成。输入发现的 PLC IP(留空退出)"
    if (!$found) {
        Write-Host "未输入 IP。如果扫描没找到 PLC,请检查:" -ForegroundColor Yellow
        Write-Host "  1. PLC 侧是否启用 PUT/GET 通信" -ForegroundColor White
        Write-Host "     (Micro/WIN SMART → 系统块 → 安全 → 允许 PUT/GET 通信)" -ForegroundColor White
        Write-Host "  2. PLC 的 IP 是否在 192.168.2.x 网段" -ForegroundColor White
        Write-Host "  3. 手动指定 PLC IP: .\connect_real_plc.ps1 -PlcIp <IP>" -ForegroundColor White
        exit 0
    }
    $PlcIp = $found
}

# ===== Step 4: 更新配置并启动仪表盘 =====
Write-Host "`n[4/4] 更新配置并启动仪表盘..." -ForegroundColor Yellow

# 更新 config.yaml 里的 PLC IP
$configPath = Join-Path $ROOT "config.yaml"
$content = Get-Content $configPath -Raw -Encoding UTF8
# 替换 plc_a 的 IP
$content = $content -replace '(plc_a:[\s\S]*?ip:\s*)[^\s]+', "`$1$PlcIp"
Set-Content $configPath -Value $content -Encoding UTF8
Write-Host "  [OK] config.yaml 中 plc_a IP 已更新为 $PlcIp" -ForegroundColor Green

# 同步更新 points.yaml 引用的 plc
Write-Host "  PLC 连接参数: IP=$PlcIp, rack=0, slot=1, port=102"

# 启动后端
Write-Host "`n启动仪表盘后端..." -ForegroundColor Yellow
$backendDir = Join-Path $ROOT "dashboard\backend"
Start-Process python -ArgumentList "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000" `
    -WorkingDirectory $backendDir

Start-Sleep -Seconds 3
Write-Host "`n======================================================" -ForegroundColor Cyan
Write-Host "  仪表盘已启动!" -ForegroundColor Green
Write-Host "======================================================" -ForegroundColor Cyan
Write-Host "  访问: http://localhost:8000" -ForegroundColor White
Write-Host "  API:  http://localhost:8000/api/status" -ForegroundColor White
Write-Host "  文档: http://localhost:8000/docs" -ForegroundColor White
Write-Host ""
Write-Host "  PLC: $PlcIp (S7-200 SMART, rack=0, slot=1)" -ForegroundColor Green
Write-Host "======================================================" -ForegroundColor Cyan

Start-Process "http://localhost:8000"
