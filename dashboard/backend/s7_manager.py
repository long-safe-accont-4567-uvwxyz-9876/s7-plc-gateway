"""
S7 连接管理器:复用 gateway.py 的 S7Endpoint,管理多台 PLC 连接,
按数据点配置周期采集,提供读写接口和实时推送。
"""
from __future__ import annotations

import asyncio
import logging
import struct
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

import yaml

import sys
import os
# 让 backend 能 import 网关目录下的 gateway 模块(在 dashboard/ 的上两级)
_GATEWAY_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _GATEWAY_DIR not in sys.path:
    sys.path.insert(0, _GATEWAY_DIR)

LOG = logging.getLogger("s7_manager")


# =====================================================================
# 数据点定义与解析
# =====================================================================
@dataclass
class DataPoint:
    name: str
    plc: str
    db: int
    offset: int
    type: str            # bool/byte/int16/uint16/int32/uint32/real32/real64
    unit: str
    writable: bool

    # 运行时
    value: Any = None
    last_update: float = 0.0
    last_error: str = ""

    # 该类型需要的字节数
    @property
    def size(self) -> int:
        return {
            "bool": 1, "byte": 1,
            "int16": 2, "uint16": 2,
            "int32": 4, "uint32": 4,
            "real32": 4, "real64": 8,
        }.get(self.type, 1)

    def parse(self, data: bytes):
        """从字节数据解析出值(大端,西门子标准)。"""
        try:
            if self.type == "bool":
                # offset 是字节偏移,布尔取该字节最高位
                self.value = bool(data[0] & 0x01)
            elif self.type == "byte":
                self.value = data[0]
            elif self.type == "int16":
                self.value = struct.unpack(">h", data[:2])[0]
            elif self.type == "uint16":
                self.value = struct.unpack(">H", data[:2])[0]
            elif self.type == "int32":
                self.value = struct.unpack(">i", data[:4])[0]
            elif self.type == "uint32":
                self.value = struct.unpack(">I", data[:4])[0]
            elif self.type == "real32":
                self.value = round(struct.unpack(">f", data[:4])[0], 4)
            elif self.type == "real64":
                self.value = round(struct.unpack(">d", data[:8])[0], 6)
            self.last_update = time.time()
            self.last_error = ""
        except Exception as e:
            self.last_error = str(e)

    def encode(self, value: Any) -> bytes:
        """把写入值编码成字节数据(大端)。"""
        if self.type == "bool":
            return bytes([0x01 if value else 0x00])
        elif self.type == "byte":
            return bytes([int(value) & 0xFF])
        elif self.type == "int16":
            return struct.pack(">h", int(value))
        elif self.type == "uint16":
            return struct.pack(">H", int(value))
        elif self.type == "int32":
            return struct.pack(">i", int(value))
        elif self.type == "uint32":
            return struct.pack(">I", int(value))
        elif self.type == "real32":
            return struct.pack(">f", float(value))
        elif self.type == "real64":
            return struct.pack(">d", float(value))
        raise ValueError(f"未知类型: {self.type}")


# =====================================================================
# 连接管理器
# =====================================================================
class S7Manager:
    """管理所有 PLC 连接 + 数据点采集。线程安全的单例。"""

    def __init__(self, gateway_config_path: str, points_config_path: str):
        self.gateway_cfg = yaml.safe_load(open(gateway_config_path, "r", encoding="utf-8"))
        self.points_cfg = yaml.safe_load(open(points_config_path, "r", encoding="utf-8"))

        # 延迟导入 gateway,避免循环依赖
        from gateway import S7Endpoint

        self.endpoints: Dict[str, S7Endpoint] = {}
        timeout_ms = self.gateway_cfg.get("gateway", {}).get("timeout_ms", 2000)
        for key, p in self.gateway_cfg.get("plcs", {}).items():
            if not p.get("enabled", True):
                continue
            self.endpoints[key] = S7Endpoint(
                name=p.get("name", key),
                ip=p["ip"],
                rack=p.get("rack", 0),
                slot=p.get("slot", 1),
                port=int(p.get("port", 102)),
                timeout_ms=timeout_ms,
            )

        self.points: List[DataPoint] = [
            DataPoint(
                name=p["name"], plc=p["plc"], db=p["db"], offset=p["offset"],
                type=p["type"], unit=p.get("unit", ""), writable=p.get("writable", False),
            )
            for p in self.points_cfg.get("points", [])
        ]

        self.poll_interval = self.points_cfg.get("poll_interval_ms", 500) / 1000.0
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        # WebSocket 订阅者回调列表
        self._subscribers: List[Callable[[dict], None]] = []

    # ---------- 生命周期 ----------
    def start(self):
        for ep in self.endpoints.values():
            ep.connect()
        self._thread = threading.Thread(target=self._poll_loop, name="s7-poll", daemon=True)
        self._thread.start()
        LOG.info("S7Manager 已启动,采集 %d 个数据点,周期 %.3fs",
                 len(self.points), self.poll_interval)

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2.0)
        for ep in self.endpoints.values():
            ep.disconnect()

    # ---------- 采集循环 ----------
    def _poll_loop(self):
        while not self._stop.is_set():
            changed = []
            for pt in self.points:
                ep = self.endpoints.get(pt.plc)
                if ep is None:
                    pt.last_error = f"未知 PLC: {pt.plc}"
                    continue
                data = ep.read_db(pt.db, pt.offset, pt.size)
                if data is None:
                    pt.last_error = "读取失败"
                    continue
                old_val = pt.value
                pt.parse(data)
                if pt.value != old_val:
                    changed.append(pt)
            # 推送给所有订阅者
            if changed:
                msg = {
                    "ts": time.time(),
                    "points": [
                        {
                            "name": p.name, "plc": p.plc, "value": p.value,
                            "unit": p.unit, "type": p.type,
                            "ts": p.last_update, "error": p.last_error,
                        }
                        for p in changed
                    ],
                }
                with self._lock:
                    subs = list(self._subscribers)
                for cb in subs:
                    try:
                        cb(msg)
                    except Exception:
                        pass
            self._stop.wait(self.poll_interval)

    # ---------- 对外接口 ----------
    def get_status(self) -> dict:
        return {
            "plcs": [
                {
                    "id": pid,
                    "name": ep.name,
                    "ip": ep.ip,
                    "port": ep.port,
                    "connected": ep._connected,
                }
                for pid, ep in self.endpoints.items()
            ],
            "points": [
                {
                    "name": p.name, "plc": p.plc, "db": p.db, "offset": p.offset,
                    "type": p.type, "unit": p.unit, "writable": p.writable,
                    "value": p.value, "ts": p.last_update, "error": p.last_error,
                }
                for p in self.points
            ],
        }

    def read_point(self, name: str) -> Optional[dict]:
        pt = self._find_point(name)
        if pt is None:
            return None
        return {
            "name": pt.name, "plc": pt.plc, "value": pt.value,
            "unit": pt.unit, "type": pt.type, "ts": pt.last_update,
            "error": pt.last_error,
        }

    def write_point(self, name: str, value: Any) -> dict:
        pt = self._find_point(name)
        if pt is None:
            return {"ok": False, "error": f"未知数据点: {name}"}
        if not pt.writable:
            return {"ok": False, "error": f"数据点 {name} 不可写"}
        ep = self.endpoints.get(pt.plc)
        if ep is None:
            return {"ok": False, "error": f"PLC {pt.plc} 不存在"}
        try:
            data = pt.encode(value)
            ok = ep.write_db(pt.db, pt.offset, data)
            if ok:
                # 立即读回
                time.sleep(0.05)
                rb = ep.read_db(pt.db, pt.offset, pt.size)
                if rb:
                    pt.parse(rb)
                return {"ok": True, "value": pt.value}
            return {"ok": False, "error": "写入失败"}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def write_raw(self, plc: str, db: int, offset: int, data_hex: str) -> dict:
        """原始字节写入(前端高级用)。"""
        ep = self.endpoints.get(plc)
        if ep is None:
            return {"ok": False, "error": f"PLC {plc} 不存在"}
        try:
            data = bytes.fromhex(data_hex)
            ok = ep.write_db(db, offset, data)
            return {"ok": ok}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def subscribe(self, cb: Callable[[dict], None]):
        with self._lock:
            self._subscribers.append(cb)

    def unsubscribe(self, cb: Callable[[dict], None]):
        with self._lock:
            if cb in self._subscribers:
                self._subscribers.remove(cb)

    def _find_point(self, name: str) -> Optional[DataPoint]:
        for p in self.points:
            if p.name == name:
                return p
        return None
