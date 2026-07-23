# S7 网关控制仪表盘

Vue 3 + FastAPI 实现的 S7 网关控制前端仪表盘,配合 `s7_gateway` 网关使用。

## 功能

- **PLC 状态监控**:实时显示所有 PLC 连接状态(在线/离线指示灯)
- **数据点监控**:卡片式展示温度/压力/状态/速度等数据,值变化有脉冲动画
- **实时趋势图**:Chart.js 平滑曲线,可选任意数值型数据点
- **写入控制**:可写数据点支持点击写入(弹窗确认),支持 bool/int/float 类型
- **原始字节写入**:高级用途,直接按 Hex 写任意 PLC DB 区
- **WebSocket 实时推送**:数据变化即时更新,3 秒自动重连

## 一键启动

```powershell
# 连真实 PLC(改好 config.yaml 里的 IP 后)
cd d:\PLC\s7_gateway\dashboard
.\start_dashboard.ps1

# 测试模式(无需真实 PLC,用模拟数据演示)
.\start_dashboard.ps1 -Test
```

启动后会自动打开浏览器 `http://localhost:5173`。

## 手动启动

### 后端

```powershell
cd d:\PLC\s7_gateway\dashboard\backend
pip install -r requirements.txt        # 首次运行

# 连真实 PLC
python -m uvicorn main:app --host 127.0.0.1 --port 8000

# 测试模式(模拟 PLC)
python mock_plc.py                     # 先启动模拟 PLC(单独终端)
$env:GATEWAY_CONFIG="d:\PLC\s7_gateway\dashboard\backend\config.test.yaml"
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

### 前端

```powershell
cd d:\PLC\s7_gateway\dashboard\frontend
npm install                            # 首次运行
npm run dev                            # 开发模式 http://localhost:5173
npm run build                          # 生产构建到 dist/
```

## 目录结构

```
dashboard/
├── start_dashboard.ps1     # 一键启动脚本(连真实 PLC)
├── start_dashboard.bat     # bat 包装
├── backend/                # FastAPI 后端
│   ├── main.py             # API 应用(REST + WebSocket)
│   ├── s7_manager.py       # S7 连接管理 + 数据点采集
│   ├── points.yaml         # 数据点配置(名称/地址/类型/单位)
│   ├── config.test.yaml    # 测试用网关配置(指向模拟 PLC)
│   ├── mock_plc.py         # 模拟 PLC(测试用,造正弦波数据)
│   └── requirements.txt
└── frontend/               # Vue 3 前端
    ├── src/
    │   ├── App.vue         # 主布局
    │   ├── api.js          # API + WebSocket 封装
    │   ├── components/
    │   │   ├── PointCard.vue       # 数据点卡片(含写入弹窗)
    │   │   └── RealtimeChart.vue   # 实时趋势图
    │   └── style.css       # 全局样式(深色工业风)
    └── vite.config.js      # 开发代理配置
```

## 配置数据点

编辑 [backend/points.yaml](backend/points.yaml),按你的 PLC DB 块定义数据点:

```yaml
points:
  - name: "1#线温度"        # 显示名称
    plc: plc_a              # 对应 config.yaml 里的 PLC ID
    db: 1                   # DB 块号
    offset: 0               # 字节偏移
    type: real32            # bool/byte/int16/uint16/int32/uint32/real32/real64
    unit: "°C"              # 单位(显示用)
    writable: false         # 是否可写(前端显示写入按钮)
```

支持的数据类型(均为大端,西门子标准):

| 类型 | 字节数 | 说明 |
|------|--------|------|
| bool | 1 | 布尔(字节最低位) |
| byte | 1 | 无符号字节 |
| int16 | 2 | 有符号 16 位 |
| uint16 | 2 | 无符号 16 位 |
| int32 | 4 | 有符号 32 位 |
| uint32 | 4 | 无符号 32 位 |
| real32 | 4 | 32 位浮点(最常用) |
| real64 | 8 | 64 位双精度 |

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/status | 所有 PLC 状态 + 数据点当前值 |
| GET | /api/points | 数据点列表 |
| GET | /api/points/{name} | 读单个数据点 |
| POST | /api/points/{name}/write | 写入数据点 |
| POST | /api/write_raw | 原始字节写入 |
| WS | /ws/realtime | 实时数据推送 |

API 文档(Swagger):`http://localhost:8000/docs`

## 生产部署

前端构建后,后端会自动挂载 `frontend/dist` 为静态文件,只需启动后端即可:

```powershell
cd d:\PLC\s7_gateway\dashboard\frontend
npm run build                          # 构建到 dist/
cd ..\backend
python -m uvicorn main:app --host 0.0.0.0 --port 8000
# 访问 http://你的IP:8000 即是完整仪表盘
```
