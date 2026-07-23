"""
S7/Modbus 网关仪表盘后端 v3
============================

支持协议:S7(snap7) + Modbus TCP(pymodbus)
示例设备模拟已连接,可直接进控制台操作。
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

from plc_monitor import PlcMonitor, get_local_networks, scan_network, s7_handshake

LOG = logging.getLogger("dashboard")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

BASE = os.path.dirname(os.path.abspath(__file__))
GATEWAY_CFG = os.environ.get("GATEWAY_CONFIG",
    os.path.normpath(os.path.join(BASE, "..", "..", "config.yaml")))

monitor = PlcMonitor(GATEWAY_CFG)


@asynccontextmanager
async def lifespan(app: FastAPI):
    monitor.start()
    LOG.info("PLC 监控器已启动")
    yield
    monitor.stop()


app = FastAPI(title="PLC 控制台", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# =====================================================================
# 扫描 API
# =====================================================================
class ScanRequest(BaseModel):
    cidr: Optional[str] = None


@app.post("/api/scan")
async def api_scan(req: ScanRequest):
    import time as _t
    t0 = _t.time()
    ranges = [req.cidr] if req.cidr else get_local_networks()
    found_ips = []
    for cidr in ranges:
        ips = await scan_network(cidr, port=102, concurrency=150, timeout=0.4)
        found_ips.extend(ips)
        # 同时扫 502 端口(Modbus)
        ips2 = await scan_network(cidr, port=502, concurrency=150, timeout=0.4)
        found_ips.extend(ips2)

    devices = []
    for ip in found_ips:
        info = await s7_handshake(ip, port=102, timeout=1.0)
        devices.append({
            "ip": ip, "port": 102 if info.get("s7") else 502,
            "protocol": "s7" if info.get("s7") else "modbus",
            "s7": info.get("s7", False), "error": info.get("error", ""),
        })
    return {"scan_ranges": ranges, "duration_sec": round(_t.time() - t0, 2),
            "found_count": len(devices), "devices": devices}


@app.get("/api/networks")
def api_networks():
    return {"networks": get_local_networks()}


# =====================================================================
# 状态 API
# =====================================================================
@app.get("/api/status")
def api_status():
    return monitor.get_status()


class ProbeRequest(BaseModel):
    device_id: str


@app.post("/api/probe")
def api_probe(req: ProbeRequest):
    return monitor.probe_now(req.device_id)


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
    protocol: str = "s7"   # s7 / modbus
    is_sample: bool = False


@app.post("/api/devices")
def api_add_device(req: AddDeviceRequest):
    return monitor.add_device(req.id, req.name, req.ip, req.port, req.rack, req.slot,
                             req.protocol, req.is_sample)


@app.delete("/api/devices/{device_id}")
def api_remove_device(device_id: str):
    ok = monitor.remove_device(device_id)
    if not ok:
        raise HTTPException(404, "设备不存在")
    return {"ok": True}


# =====================================================================
# 控制台 API:读/写/批量读/批量写/位操作
# =====================================================================
class ReadRequest(BaseModel):
    address: int = 0
    data_type: str = "uint16"   # bool/uint16/int16/uint32/float32/string/hex
    count: int = 1


@app.post("/api/plc/{device_id}/read")
def api_plc_read(device_id: str, req: ReadRequest):
    return monitor.read_data(device_id, req.address, req.data_type, req.count)


class WriteRequest(BaseModel):
    address: int = 0
    value: object = 0
    data_type: str = "uint16"


@app.post("/api/plc/{device_id}/write")
def api_plc_write(device_id: str, req: WriteRequest):
    return monitor.write_data(device_id, req.address, req.value, req.data_type)


class BatchReadRequest(BaseModel):
    items: list   # [{address, data_type}, ...]


@app.post("/api/plc/{device_id}/batch_read")
def api_plc_batch_read(device_id: str, req: BatchReadRequest):
    return monitor.read_batch(device_id, req.items)


class BatchWriteRequest(BaseModel):
    items: list   # [{address, value, data_type}, ...]


@app.post("/api/plc/{device_id}/batch_write")
def api_plc_batch_write(device_id: str, req: BatchWriteRequest):
    return monitor.write_batch(device_id, req.items)


class BitOpRequest(BaseModel):
    address: int = 0
    bit: int = 0
    value: Optional[bool] = None   # None=读, true/false=写


@app.post("/api/plc/{device_id}/bit")
def api_plc_bit(device_id: str, req: BitOpRequest):
    if req.value is None:
        return monitor.read_bit(device_id, req.address, req.bit)
    return monitor.write_bit(device_id, req.address, req.bit, req.value)


class MemoryMapRequest(BaseModel):
    start: int = 0
    length: int = 64


@app.post("/api/plc/{device_id}/memory_map")
def api_plc_memory_map(device_id: str, req: MemoryMapRequest):
    return monitor.read_memory_map(device_id, req.start, req.length)


@app.get("/api/plc/{device_id}/memory_map")
def api_plc_memory_map_get(device_id: str, start: int = 0, length: int = 64):
    return monitor.read_memory_map(device_id, start, length)


# =====================================================================
# WebSocket
# =====================================================================
@app.websocket("/ws/realtime")
async def ws_realtime(ws: WebSocket):
    await ws.accept()
    loop = asyncio.get_event_loop()
    queue: asyncio.Queue = asyncio.Queue()

    def _push(msg):
        loop.call_soon_threadsafe(queue.put_nowait, msg)

    monitor.subscribe(_push)
    try:
        await ws.send_text(json.dumps({"type": "initial", "data": monitor.get_status()},
                                      ensure_ascii=False, default=str))
        while True:
            msg = await queue.get()
            await ws.send_text(json.dumps(msg, ensure_ascii=False, default=str))
    except WebSocketDisconnect:
        pass
    except Exception as e:
        LOG.warning("WebSocket 异常: %s", e)
    finally:
        monitor.unsubscribe(_push)


# =====================================================================
# 静态文件
# =====================================================================
DIST = os.path.normpath(os.path.join(BASE, "..", "frontend", "dist"))
if os.path.isdir(DIST):
    app.mount("/", StaticFiles(directory=DIST, html=True), name="frontend")
    LOG.info("已挂载前端: %s", DIST)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")
