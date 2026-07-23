# S7 + Modbus 软网关

Windows PC 上的 S7 协议软网关,完全替代之前 S7-200 SMART 做的中间中转 PLC。
不需要西门子硬件、不需要 Step7/MicroWin,纯 Python 开源实现。

## 能力

| 模式 | 说明 | 对应原 PLC 用法 |
|------|------|----------------|
| PLC → Modbus | 采集多台 S7 PLC 的 DB 块,统一通过 Modbus TCP 对外提供 | 替代 MBUS_CLIENT 主站 |
| PLC ↔ PLC | 两台 PLC 数据双向互传,PC 当中转站 | 替代中间中转 PLC |
| S7 服务器 | PC 模拟一台虚拟西门子 PLC(选开) | 替代 MBUS_SERVER 从站 |

## 部署步骤

### 1. 安装依赖

```powershell
cd d:\PLC\s7_gateway
pip install -r requirements.txt
```

> 依赖会自动安装 `python-snap7`(自带 Windows 版 snap7.dll)、`pymodbus`、`pyyaml`。
> 已锁定 pymodbus 3.6~3.7 稳定 API,不要升到 3.8+(datastore 重构不兼容)。

### 2. 修改配置

编辑 [config.yaml](config.yaml),按现场 PLC 改:

```yaml
plcs:
  plc_a:
    ip: 192.168.1.11     # ← 改成 1# PLC 实际 IP
    port: 102            # S7 标准端口
    rack: 0
    slot: 1              # S7-200 SMART 填 1,S7-1200/1500 填 0
    enabled: true
  plc_b:
    ip: 192.168.1.12     # ← 改成 2# PLC 实际 IP
    slot: 1
    enabled: true
```

寄存器映射在 `gateway.plc_to_modbus.mappings` 和 `gateway.plc_bridge.pairs` 里调整,
字段含义见 config.yaml 注释。

### 3. 放行防火墙端口

以管理员身份开 PowerShell:

```powershell
New-NetFirewallRule -DisplayName "S7 Gateway Modbus 502" -Direction Inbound -Protocol TCP -LocalPort 502 -Action Allow
New-NetFirewallRule -DisplayName "S7 Gateway S7 102"    -Direction Inbound -Protocol TCP -LocalPort 102 -Action Allow
```

> Modbus 标准端口 502 < 1024,启动网关时需要管理员权限,或改用 5020 等高端口。

### 4. 启动网关

```powershell
python gateway.py --config config.yaml
```

看到下面日志即启动成功:

```
[INFO] gateway: S7 已连接 1#线主站(192.168.1.11:102) rack=0 slot=1
[INFO] gateway: Modbus TCP 服务器启动 0.0.0.0:502
[INFO] gateway: 网关已启动,按 Ctrl+C 退出
```

按 `Ctrl+C` 优雅退出。

## 验证(可选)

### 自测:不带 PLC 验证 Modbus 服务

```powershell
python gateway.py --config config.selftest.yaml
# 另开终端:
python -c "from pymodbus.client import ModbusTcpClient; c=ModbusTcpClient('127.0.0.1',5020,timeout=2); c.connect(); print(c.read_holding_registers(0,4,slave=1).registers); c.close()"
```

### 端到端测试:模拟 PLC 验证完整数据流

```powershell
python e2e_test.py
```

会启动一个 snap7 模拟 PLC(1102 端口),网关采集后写到 Modbus(5020),
再用 Modbus 客户端读回校验。看到 `[PASS]` 即 S7→Modbus 数据流完全正确。

## 文件说明

| 文件 | 作用 |
|------|------|
| [gateway.py](gateway.py) | 网关主程序,单文件实现 S7 客户端/Modbus 服务器/桥接 |
| [config.yaml](config.yaml) | 生产配置(改这里) |
| [config.selftest.yaml](config.selftest.yaml) | 自测配置(Modbus 5020,无 PLC) |
| [config.e2e.yaml](config.e2e.yaml) | 端到端测试配置(连模拟 PLC) |
| [e2e_test.py](e2e_test.py) | 端到端测试脚本 |
| [requirements.txt](requirements.txt) | 依赖清单 |

## 和原 PLC 网关对比

| 维度 | S7-200 SMART 硬件网关 | 本 PC 软网关 |
|------|---------------------|-------------|
| 连接上限 | 主动连接最多 8 个 | 无硬件限制,几十上百台并发 |
| 修改逻辑 | 梯形图编程,需下载程序 | 改 config.yaml,重启即可 |
| 协议拓展 | 仅 S7/Modbus TCP | 可加 MQTT/数据库/Web API |
| 成本 | 需买 PLC 硬件 | 普通电脑即可,零硬件成本 |

## 关键注意点(和 PLC 编程的差异)

1. **同 PLC 顺序读写**:网关对同一台 PLC 的请求用锁串行化(已内置),避免报文拥堵,
   对应 PLC 里 MBUS_CLIENT 的 Done 互锁。
2. **地址映射**:S7 的 DB 块字节偏移、大端序和西门子标准完全一致;
   Modbus 侧 2 字节 = 1 个 Holding Register,`modbus_addr` 是 0-based 寄存器号。
3. **轮询周期**:`poll_interval_ms` 默认 200ms,和 PLC 一个扫描周期语义一致,
   实时性要求高的场景可调到 50~100ms。
4. **断线重连**:S7 连接断开时会自动置为未连接,下一轮采集自动重连(已内置)。
