"""
S7 网关仪表盘后端 v2
====================

核心功能:
  1. 自动/手动扫描网络中的 S7 PLC(102 端口 + S7 握手)
  2. 持续监控已配置 PLC 的连接状态(在线/离线)
  3. WebSocket 实时推送状态变化
  4. 设备管理(添加/删除/立即探测)

不依赖物理网线:WiFi/有线均可,只要 PC 和 PLC 在同一网段。
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from plc_monitor import (
    PlcMonitor,
    get_local_networks,
    scan_network,
    s7_handshake,
)

LOG = logging.getLogger("dashboard")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

BASE = os.path.dirname(os.path.abspath(__file__))
GATEWAY_CFG = os.environ.get("GATEWAY_CONFIG",
    os.path.normpath(os.path.join(BASE, "..", "..", "config.yaml")))
POINTS_CFG = os.path.join(BASE, "points.yaml")

monitor = PlcMonitor(GATEWAY_CFG, POINTS_CFG)


@asynccontextmanager
async def lifespan(app: FastAPI):
    monitor.start()
    LOG.info("PLC 监控器已启动")
    yield
    monitor.stop()
    LOG.info("PLC 监控器已停止")


app = FastAPI(title="S7 网关仪表盘", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])


# =====================================================================
# PLC 扫描 API
# =====================================================================
class ScanRequest(BaseModel):
    cidr: Optional[str] = None   # 不填则扫描本机所有网段


@app.post("/api/scan")
async def api_scan(req: ScanRequest):
    """扫描网络中的 S7 PLC。"""
    import time as _t
    t0 = _t.time()

    # 决定扫描范围
    if req.cidr:
        ranges = [req.cidr]
    else:
        ranges = get_local_networks()
        LOG.info("自动扫描网段: %s", ranges)

    # 并发扫描所有网段
    found_ips = []
    for cidr in ranges:
        ips = await scan_network(cidr, port=102, concurrency=150, timeout=0.4)
        found_ips.extend(ips)

    # 对找到的 IP 做 S7 握手识别
    devices = []
    for ip in found_ips:
        info = await s7_handshake(ip, port=102, rack=0, slot=1, timeout=1.5)
        devices.append({
            "ip": ip,
            "port": 102,
            "reachable": info.get("reachable", False),
            "s7": info.get("s7", False),
            "rack": 0,
            "slot": 1,
            "error": info.get("error", ""),
        })

    return {
        "scan_ranges": ranges,
        "duration_sec": round(_t.time() - t0, 2),
        "found_count": len(devices),
        "devices": devices,
    }


@app.get("/api/networks")
def api_networks():
    """获取本机所有网段。"""
    return {"networks": get_local_networks()}


# =====================================================================
# PLC 状态 API
# =====================================================================
@app.get("/api/status")
def api_status():
    """所有 PLC 的当前连接状态。"""
    return monitor.get_status()


class ProbeRequest(BaseModel):
    device_id: str


@app.post("/api/probe")
def api_probe(req: ProbeRequest):
    """立即探测一台 PLC 的连接状态。"""
    r = monitor.probe_now(req.device_id)
    return r


# =====================================================================
# 设备管理 API
# =====================================================================
class AddDeviceRequest(BaseModel):
    id: str
    name: str
    ip: str
    port: int = 102
    rack: int = 0
    slot: int = 1


@app.post("/api/devices")
def api_add_device(req: AddDeviceRequest):
    """添加一台 PLC。"""
    return monitor.add_device(req.id, req.name, req.ip, req.port, req.rack, req.slot)


class RemoveRequest(BaseModel):
    device_id: str


@app.delete("/api/devices/{device_id}")
def api_remove_device(device_id: str):
    """删除一台 PLC。"""
    ok = monitor.remove_device(device_id)
    if not ok:
        raise HTTPException(404, "设备不存在")
    return {"ok": True}


# =====================================================================
# PLC 读写 API(控制台用)
# =====================================================================
@app.get("/api/plc/{device_id}/read")
def api_plc_read(device_id: str, db: int = 1, offset: int = 0, size: int = 32):
    """读取 PLC 的 DB 块数据。"""
    dev = monitor.devices.get(device_id)
    if dev is None:
        raise HTTPException(404, "设备不存在")
    if not dev.connected:
        return {"ok": False, "error": "PLC 未连接"}
    try:
        import snap7
        client = snap7.client.Client()
        client.connect(dev.ip, dev.rack, dev.slot, dev.port)
        data = client.db_read(db, offset, size)
        client.disconnect()
        return {"ok": True, "db": db, "offset": offset, "size": size,
                "hex": data.hex(), "length": len(data)}
    except Exception as e:
        return {"ok": False, "error": str(e)}


class WriteRequest(BaseModel):
    db: int = 1
    offset: int = 0
    hex: str = ""


@app.post("/api/plc/{device_id}/write")
def api_plc_write(device_id: str, req: WriteRequest):
    """写入 PLC 的 DB 块数据。"""
    dev = monitor.devices.get(device_id)
    if dev is None:
        raise HTTPException(404, "设备不存在")
    if not dev.connected:
        return {"ok": False, "error": "PLC 未连接"}
    try:
        import snap7
        data = bytes.fromhex(req.hex)
        client = snap7.client.Client()
        client.connect(dev.ip, dev.rack, dev.slot, dev.port)
        client.db_write(req.db, req.offset, data)
        client.disconnect()
        return {"ok": True, "db": req.db, "offset": req.offset, "written": len(data)}
    except Exception as e:
        return {"ok": False, "error": str(e)}


# =====================================================================
# WebSocket:实时推送连接状态变化
# =====================================================================
@app.websocket("/ws/realtime")
async def ws_realtime(ws: WebSocket):
    await ws.accept()
    LOG.info("WebSocket 客户端已连接")

    loop = asyncio.get_event_loop()
    queue: asyncio.Queue = asyncio.Queue()

    def _push(msg: dict):
        loop.call_soon_threadsafe(queue.put_nowait, msg)

    monitor.subscribe(_push)
    try:
        # 先推一次当前状态
        await ws.send_text(json.dumps({
            "type": "initial",
            "data": monitor.get_status(),
        }, ensure_ascii=False, default=str))
        while True:
            msg = await queue.get()
            await ws.send_text(json.dumps(msg, ensure_ascii=False, default=str))
    except WebSocketDisconnect:
        LOG.info("WebSocket 客户端断开")
    except Exception as e:
        LOG.warning("WebSocket 异常: %s", e)
    finally:
        monitor.unsubscribe(_push)


# =====================================================================
# 静态文件:挂载前端
# =====================================================================
DIST = os.path.normpath(os.path.join(BASE, "..", "frontend", "dist"))
if os.path.isdir(DIST):
    app.mount("/", StaticFiles(directory=DIST, html=True), name="frontend")
    LOG.info("已挂载前端: %s", DIST)
