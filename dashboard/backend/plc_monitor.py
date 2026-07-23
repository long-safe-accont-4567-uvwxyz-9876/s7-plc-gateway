"""
PLC 扫描器 + 连接状态探测器
============================

功能:
1. 扫描网络中所有开放 102 端口的设备(S7 PLC)
2. 持续探测已配置的 PLC,实时判断 在线/离线
3. 支持 WiFi/有线网络,不依赖物理网线(只要 PLC 和 PC 在同一网段)
"""
from __future__ import annotations

import asyncio
import ipaddress
import socket
import struct
import threading
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import yaml


# =====================================================================
# 网络扫描器
# =====================================================================
async def probe_port(ip: str, port: int = 102, timeout: float = 0.3) -> bool:
    """探测 IP:Port 是否可连接。"""
    try:
        fut = asyncio.open_connection(ip, port)
        reader, writer = await asyncio.wait_for(fut, timeout=timeout)
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass
        return True
    except (asyncio.TimeoutError, ConnectionRefusedError, OSError):
        return False


async def s7_handshake(ip: str, port: int = 102, rack: int = 0, slot: int = 1,
                      timeout: float = 1.5) -> dict:
    """尝试 S7 COTP 握手,返回设备信息。"""
    try:
        fut = asyncio.open_connection(ip, port)
        reader, writer = await asyncio.wait_for(fut, timeout=timeout)
    except Exception as e:
        return {"ip": ip, "reachable": False, "s7": False, "error": str(e)}

    try:
        # COTP Connect Request(对标 S7-200 SMART: rack=0, slot=1)
        cotp_request = bytes([
            0x03, 0x00, 0x00, 0x16,
            0x11, 0xE0,
            0x00, 0x00,
            0x00, 0x01,
            0x00,
            0xC0, 0x01, 0x0A,
            0xC1, 0x02, 0x01, 0x00,
            0xC2, 0x02, 0x01, slot & 0xFF,
        ])
        writer.write(cotp_request)
        await asyncio.wait_for(writer.drain(), timeout=timeout)

        tpkt = await asyncio.wait_for(reader.readexactly(4), timeout=timeout)
        if tpkt[0] != 0x03:
            return {"ip": ip, "reachable": True, "s7": False, "error": "非 TPKT"}
        length = struct.unpack(">H", tpkt[2:4])[0]
        rest = await asyncio.wait_for(reader.readexactly(length - 4), timeout=timeout)

        if rest and rest[0] == 0xD0:
            return {"ip": ip, "reachable": True, "s7": True,
                    "rack": rack, "slot": slot, "error": ""}
        return {"ip": ip, "reachable": True, "s7": False, "error": "非 S7 协议"}
    except asyncio.TimeoutError:
        return {"ip": ip, "reachable": True, "s7": True,
                "error": "端口开放,握手超时(可能 PUT/GET 未启用)"}
    except Exception as e:
        return {"ip": ip, "reachable": True, "s7": False, "error": str(e)}
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass


def get_local_networks() -> List[str]:
    """获取本机所有网段(CIDR)。"""
    ranges = set()
    try:
        hostname = socket.gethostname()
        local_ip = socket.gethostbyname(hostname)
        # 通过 socket 拿所有网卡 IP
        for info in socket.getaddrinfo(hostname, None):
            ip = info[4][0]
            if ":" in ip:
                continue
            try:
                iface = ipaddress.ip_interface(f"{ip}/24")
                ranges.add(str(iface.network))
            except Exception:
                pass
    except Exception:
        pass
    # 加上常见工控网段
    for cidr in ["192.168.0.0/24", "192.168.1.0/24", "192.168.2.0/24"]:
        ranges.add(cidr)
    return sorted(ranges)


async def scan_network(cidr: str, port: int = 102, concurrency: int = 100,
                      timeout: float = 0.3) -> List[dict]:
    """扫描一个网段,返回开放 port 的设备列表。"""
    net = ipaddress.ip_network(cidr, strict=False)
    sem = asyncio.Semaphore(concurrency)
    found = []

    async def probe(ip_str):
        async with sem:
            if await probe_port(ip_str, port, timeout):
                found.append(ip_str)

    tasks = [probe(str(ip)) for ip in net.hosts()]
    await asyncio.gather(*tasks, return_exceptions=True)
    return found


# =====================================================================
# PLC 连接状态管理器
# =====================================================================
@dataclass
class PlcDevice:
    """单台 PLC 的状态。"""
    id: str
    name: str
    ip: str
    port: int = 102
    rack: int = 0
    slot: int = 1
    enabled: bool = True
    # 运行时
    connected: bool = False
    last_seen: float = 0.0
    last_error: str = ""
    # 数据采集
    points: list = field(default_factory=list)


class PlcMonitor:
    """PLC 连接状态监控器:后台持续探测每台 PLC 的连接状态。"""

    def __init__(self, config_path: str, points_path: Optional[str] = None):
        self.config_path = config_path
        self.points_path = points_path
        self.devices: Dict[str, PlcDevice] = {}
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._subscribers: List[callable] = []
        self._lock = threading.Lock()

        self._load_config()

    def _load_config(self):
        cfg = yaml.safe_load(open(self.config_path, "r", encoding="utf-8"))
        for key, p in cfg.get("plcs", {}).items():
            if not p.get("enabled", True):
                continue
            self.devices[key] = PlcDevice(
                id=key,
                name=p.get("name", key),
                ip=p["ip"],
                port=int(p.get("port", 102)),
                rack=int(p.get("rack", 0)),
                slot=int(p.get("slot", 1)),
                enabled=p.get("enabled", True),
            )
        # 加载数据点(如果有)
        if self.points_path:
            try:
                pcfg = yaml.safe_load(open(self.points_path, "r", encoding="utf-8"))
                for pt in pcfg.get("points", []):
                    dev = self.devices.get(pt.get("plc"))
                    if dev:
                        dev.points.append({
                            "name": pt["name"], "db": pt.get("db", 1),
                            "offset": pt["offset"], "type": pt["type"],
                            "unit": pt.get("unit", ""), "writable": pt.get("writable", False),
                            "value": None, "error": "",
                        })
            except Exception:
                pass

    # ---------- 生命周期 ----------
    def start(self):
        self._thread = threading.Thread(target=self._probe_loop, name="plc-monitor", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2.0)

    # ---------- 探测循环 ----------
    def _probe_loop(self):
        """每 2 秒探测一次所有 PLC 的 102 端口,状态变化时推送。"""
        while not self._stop.is_set():
            for dev in self.devices.values():
                if not dev.enabled:
                    continue
                old = dev.connected
                # 用 socket 探测 102 端口(快,不需要 snap7)
                ok = self._tcp_probe(dev.ip, dev.port, timeout=1.0)
                dev.connected = ok
                if ok:
                    dev.last_seen = time.time()
                    dev.last_error = ""
                else:
                    dev.last_error = "连接超时"
                # 状态变化时推送
                if old != ok:
                    self._notify({
                        "type": "status_change",
                        "device": self._device_dict(dev),
                    })
            self._stop.wait(2.0)

    def _tcp_probe(self, ip: str, port: int, timeout: float) -> bool:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(timeout)
            s.connect((ip, port))
            s.close()
            return True
        except Exception:
            return False

    def _device_dict(self, dev: PlcDevice) -> dict:
        return {
            "id": dev.id, "name": dev.name, "ip": dev.ip, "port": dev.port,
            "rack": dev.rack, "slot": dev.slot,
            "connected": dev.connected,
            "last_seen": dev.last_seen,
            "last_error": dev.last_error,
            "points": dev.points,
        }

    # ---------- 对外接口 ----------
    def get_status(self) -> dict:
        return {"devices": [self._device_dict(d) for d in self.devices.values()]}

    def add_device(self, id: str, name: str, ip: str, port: int = 102,
                   rack: int = 0, slot: int = 1) -> dict:
        """添加一台 PLC 到监控列表。"""
        with self._lock:
            self.devices[id] = PlcDevice(
                id=id, name=name, ip=ip, port=port, rack=rack, slot=slot,
            )
        return self._device_dict(self.devices[id])

    def remove_device(self, id: str) -> bool:
        with self._lock:
            if id in self.devices:
                del self.devices[id]
                return True
        return False

    def probe_now(self, id: str) -> dict:
        """立即探测一台 PLC。"""
        dev = self.devices.get(id)
        if dev is None:
            return {"ok": False, "error": "设备不存在"}
        ok = self._tcp_probe(dev.ip, dev.port, 1.0)
        dev.connected = ok
        if ok:
            dev.last_seen = time.time()
            dev.last_error = ""
        else:
            dev.last_error = "连接超时"
        return self._device_dict(dev)

    def subscribe(self, cb):
        with self._lock:
            self._subscribers.append(cb)

    def unsubscribe(self, cb):
        with self._lock:
            if cb in self._subscribers:
                self._subscribers.remove(cb)

    def _notify(self, msg: dict):
        with self._lock:
            subs = list(self._subscribers)
        for cb in subs:
            try:
                cb(msg)
            except Exception:
                pass
