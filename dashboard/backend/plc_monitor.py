"""
PLC 连接状态管理器 v2
====================

支持协议:
  - S7 (snap7):       西门子 S7-200 SMART / 1200 / 1500
  - Modbus TCP:       通用工业 PLC / 仪表 / 变频器

示例设备默认"模拟已连接",可直接进入控制台操作(用模拟数据响应)。
"""
from __future__ import annotations

import asyncio
import ipaddress
import random
import struct
import threading
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import yaml


# =====================================================================
# 设备模型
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
    protocol: str = "s7"        # "s7" 或 "modbus"
    enabled: bool = True
    is_sample: bool = False     # 示例设备(模拟连接,用假数据响应)
    # 运行时
    connected: bool = False
    last_seen: float = 0.0
    last_error: str = ""
    points: list = field(default_factory=list)
    # 模拟数据内存(示例设备用)
    _mock_memory: bytearray = field(default_factory=lambda: bytearray(1024))


class PlcMonitor:
    """PLC 连接状态监控器。"""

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
            is_sample = p.get("is_sample", False)
            dev = PlcDevice(
                id=key,
                name=p.get("name", key),
                ip=p["ip"],
                port=int(p.get("port", 102)),
                rack=int(p.get("rack", 0)),
                slot=int(p.get("slot", 1)),
                protocol=p.get("protocol", "s7"),
                enabled=p.get("enabled", True),
                is_sample=is_sample,
            )
            # 示例设备:默认已连接
            if is_sample:
                dev.connected = True
                dev.last_seen = time.time()
                # 初始化模拟数据(正弦波 + 随机值)
                self._init_mock_data(dev)
            self.devices[key] = dev

    def _init_mock_data(self, dev: PlcDevice):
        """初始化示例设备的模拟数据。"""
        import math
        t = time.time()
        # DB1.0: 温度 real32 = 25.5 + 正弦
        struct.pack_into(">f", dev._mock_memory, 0, 25.5 + 2.0 * math.sin(t))
        # DB1.4: 压力 real32 = 0.5
        struct.pack_into(">f", dev._mock_memory, 4, 0.5 + 0.1 * math.sin(t * 0.7))
        # DB1.8: 运行状态 uint16 = 1
        struct.pack_into(">H", dev._mock_memory, 8, 1)
        # DB1.10: 设定速度 real32 = 1500
        struct.pack_into(">f", dev._mock_memory, 10, 1500.0)
        # DB1.14: 产量计数 uint32
        struct.pack_into(">I", dev._mock_memory, 14, 12345)
        # DB1.18: 故障代码 uint16 = 0
        struct.pack_into(">H", dev._mock_memory, 18, 0)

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
        """每 3 秒探测一次(示例设备不探测,保持已连接)。"""
        while not self._stop.is_set():
            for dev in self.devices.values():
                if not dev.enabled or dev.is_sample:
                    continue
                old = dev.connected
                ok = self._tcp_probe(dev.ip, dev.port, timeout=1.0)
                dev.connected = ok
                if ok:
                    dev.last_seen = time.time()
                    dev.last_error = ""
                else:
                    dev.last_error = "连接超时"
                if old != ok:
                    self._notify({"type": "status_change", "device": self._device_dict(dev)})
            # 示例设备:更新模拟数据
            for dev in self.devices.values():
                if dev.is_sample and dev.connected:
                    self._update_mock_data(dev)
            self._stop.wait(3.0)

    def _update_mock_data(self, dev: PlcDevice):
        """更新示例设备的模拟数据(让数据看起来在变化)。"""
        import math
        t = time.time()
        # 温度缓慢变化
        struct.pack_into(">f", dev._mock_memory, 0, 25.5 + 2.0 * math.sin(t * 0.3))
        # 压力
        struct.pack_into(">f", dev._mock_memory, 4, 0.5 + 0.1 * math.sin(t * 0.7))
        # 产量计数递增
        count = struct.unpack_from(">I", dev._mock_memory, 14)[0]
        if random.random() < 0.3:
            struct.pack_into(">I", dev._mock_memory, 14, count + 1)
        dev.last_seen = time.time()
        # 推送数据更新
        self._notify({"type": "data_update", "device_id": dev.id})

    def _tcp_probe(self, ip: str, port: int, timeout: float) -> bool:
        import socket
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
            "rack": dev.rack, "slot": dev.slot, "protocol": dev.protocol,
            "connected": dev.connected, "is_sample": dev.is_sample,
            "last_seen": dev.last_seen, "last_error": dev.last_error,
            "points": dev.points,
        }

    # ---------- 对外接口 ----------
    def get_status(self) -> dict:
        return {"devices": [self._device_dict(d) for d in self.devices.values()]}

    def add_device(self, id, name, ip, port=102, rack=0, slot=1, protocol="s7", is_sample=False) -> dict:
        with self._lock:
            dev = PlcDevice(id=id, name=name, ip=ip, port=port, rack=rack, slot=slot,
                           protocol=protocol, is_sample=is_sample)
            if is_sample:
                dev.connected = True
                dev.last_seen = time.time()
                self._init_mock_data(dev)
            self.devices[id] = dev
        return self._device_dict(dev)

    def remove_device(self, id) -> bool:
        with self._lock:
            if id in self.devices:
                del self.devices[id]
                return True
        return False

    def probe_now(self, id) -> dict:
        dev = self.devices.get(id)
        if dev is None:
            return {"ok": False, "error": "设备不存在"}
        if dev.is_sample:
            dev.connected = True
            dev.last_seen = time.time()
            return self._device_dict(dev)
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

    def _notify(self, msg):
        with self._lock:
            subs = list(self._subscribers)
        for cb in subs:
            try:
                cb(msg)
            except Exception:
                pass

    # ---------- 读写操作(控制台用) ----------
    def read_data(self, device_id, address, data_type="uint16", count=1) -> dict:
        """读取数据。支持 S7(DB区) 和 Modbus(保持寄存器)。"""
        dev = self.devices.get(device_id)
        if dev is None:
            return {"ok": False, "error": "设备不存在"}

        # 示例设备:从模拟内存读
        if dev.is_sample:
            return self._mock_read(dev, address, data_type, count)

        # 真实设备
        if dev.protocol == "s7":
            return self._s7_read(dev, address, data_type, count)
        elif dev.protocol == "modbus":
            return self._modbus_read(dev, address, data_type, count)
        return {"ok": False, "error": f"未知协议: {dev.protocol}"}

    def write_data(self, device_id, address, value, data_type="uint16") -> dict:
        """写入数据。"""
        dev = self.devices.get(device_id)
        if dev is None:
            return {"ok": False, "error": "设备不存在"}

        if dev.is_sample:
            return self._mock_write(dev, address, value, data_type)

        if dev.protocol == "s7":
            return self._s7_write(dev, address, value, data_type)
        elif dev.protocol == "modbus":
            return self._modbus_write(dev, address, value, data_type)
        return {"ok": False, "error": f"未知协议: {dev.protocol}"}

    def read_batch(self, device_id, items: list) -> dict:
        """批量读取。items: [{address, data_type}, ...]"""
        results = []
        for item in items:
            r = self.read_data(device_id, item.get("address", 0), item.get("data_type", "uint16"), 1)
            results.append({**item, "result": r})
        return {"ok": True, "results": results}

    # ---------- 示例设备模拟读写 ----------
    def _mock_read(self, dev, address, data_type, count):
        try:
            offset = int(address)
            mem = dev._mock_memory
            if data_type == "bool":
                byte_idx = offset // 8
                bit_idx = offset % 8
                val = bool((mem[byte_idx] >> (7 - bit_idx)) & 1) if byte_idx < len(mem) else False
                return {"ok": True, "value": val, "data_type": data_type, "address": address}
            elif data_type == "uint16":
                val = struct.unpack_from(">H", mem, offset)[0]
                return {"ok": True, "value": val, "data_type": data_type, "address": address}
            elif data_type == "int16":
                val = struct.unpack_from(">h", mem, offset)[0]
                return {"ok": True, "value": val, "data_type": data_type, "address": address}
            elif data_type == "uint32":
                val = struct.unpack_from(">I", mem, offset)[0]
                return {"ok": True, "value": val, "data_type": data_type, "address": address}
            elif data_type == "float32":
                val = struct.unpack_from(">f", mem, offset)[0]
                return {"ok": True, "value": round(val, 4), "data_type": data_type, "address": address}
            elif data_type == "string":
                length = struct.unpack_from(">B", mem, offset)[0]
                val = mem[offset+1:offset+1+length].decode("utf-8", errors="ignore")
                return {"ok": True, "value": val, "data_type": data_type, "address": address}
            elif data_type == "hex":
                size = count if count > 0 else 16
                val = mem[offset:offset+size].hex()
                return {"ok": True, "value": val, "data_type": data_type, "address": address, "size": size}
            return {"ok": False, "error": f"不支持的数据类型: {data_type}"}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def _mock_write(self, dev, address, value, data_type):
        try:
            offset = int(address)
            mem = dev._mock_memory
            if data_type == "bool":
                byte_idx = offset // 8
                bit_idx = offset % 8
                if value:
                    mem[byte_idx] |= (1 << (7 - bit_idx))
                else:
                    mem[byte_idx] &= ~(1 << (7 - bit_idx))
            elif data_type == "uint16":
                struct.pack_into(">H", mem, offset, int(value))
            elif data_type == "int16":
                struct.pack_into(">h", mem, offset, int(value))
            elif data_type == "uint32":
                struct.pack_into(">I", mem, offset, int(value))
            elif data_type == "float32":
                struct.pack_into(">f", mem, offset, float(value))
            elif data_type == "string":
                b = str(value).encode("utf-8")[:31]
                struct.pack_into(">B", mem, offset, len(b))
                mem[offset+1:offset+1+len(b)] = b
            else:
                return {"ok": False, "error": f"不支持的数据类型: {data_type}"}
            return {"ok": True, "address": address, "value": value, "data_type": data_type}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ---------- S7 真实读写 ----------
    def _s7_read(self, dev, address, data_type, count):
        try:
            import snap7
            client = snap7.client.Client()
            client.connect(dev.ip, dev.rack, dev.slot, dev.port)
            db_num = 1  # S7-200 SMART V区=DB1
            if data_type == "hex":
                size = count if count > 0 else 16
                data = client.db_read(db_num, int(address), size)
                client.disconnect()
                return {"ok": True, "value": data.hex(), "data_type": data_type, "address": address}
            # 按数据类型确定字节数
            sizes = {"bool":1, "uint16":2, "int16":2, "uint32":4, "float32":4, "string":32}
            size = sizes.get(data_type, 2)
            data = client.db_read(db_num, int(address), size)
            client.disconnect()
            val = self._parse_bytes(data, data_type, int(address))
            return {"ok": True, "value": val, "data_type": data_type, "address": address}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def _s7_write(self, dev, address, value, data_type):
        try:
            import snap7
            client = snap7.client.Client()
            client.connect(dev.ip, dev.rack, dev.slot, dev.port)
            db_num = 1
            data = self._encode_value(value, data_type, int(address))
            client.db_write(db_num, int(address), data)
            client.disconnect()
            return {"ok": True, "address": address, "value": value, "data_type": data_type}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ---------- Modbus TCP 真实读写 ----------
    def _modbus_read(self, dev, address, data_type, count):
        try:
            from pymodbus.client import ModbusTcpClient
            client = ModbusTcpClient(dev.ip, port=dev.port)
            client.connect()
            if data_type == "bool":
                r = client.read_coils(int(address), count=1)
                val = bool(r.bits[0]) if not r.isError() else None
            elif data_type in ("uint16", "int16"):
                r = client.read_holding_registers(int(address), count=1)
                val = r.registers[0] if not r.isError() else None
            elif data_type in ("uint32", "float32"):
                r = client.read_holding_registers(int(address), count=2)
                if not r.isError():
                    raw = struct.pack(">HH", r.registers[0], r.registers[1])
                    val = struct.unpack(">I" if data_type=="uint32" else ">f", raw)[0]
                else:
                    val = None
            else:
                client.close()
                return {"ok": False, "error": f"Modbus 不支持: {data_type}"}
            client.close()
            if val is None:
                return {"ok": False, "error": "Modbus 读取失败"}
            return {"ok": True, "value": round(val,4) if isinstance(val,float) else val,
                    "data_type": data_type, "address": address}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def _modbus_write(self, dev, address, value, data_type):
        try:
            from pymodbus.client import ModbusTcpClient
            client = ModbusTcpClient(dev.ip, port=dev.port)
            client.connect()
            if data_type == "bool":
                client.write_coil(int(address), bool(value))
            elif data_type in ("uint16", "int16"):
                client.write_register(int(address), int(value))
            elif data_type in ("uint32", "float32"):
                fmt = ">I" if data_type == "uint32" else ">f"
                raw = struct.pack(fmt, float(value) if data_type=="float32" else int(value))
                regs = struct.unpack(">HH", raw)
                client.write_registers(int(address), list(regs))
            else:
                client.close()
                return {"ok": False, "error": f"Modbus 不支持: {data_type}"}
            client.close()
            return {"ok": True, "address": address, "value": value, "data_type": data_type}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ---------- 工具 ----------
    def _parse_bytes(self, data, data_type, address):
        if data_type == "bool":
            byte_idx = address // 8
            bit_idx = address % 8
            return bool((data[0] >> (7 - bit_idx)) & 1) if len(data) > 0 else False
        elif data_type == "uint16":
            return struct.unpack(">H", data[:2])[0]
        elif data_type == "int16":
            return struct.unpack(">h", data[:2])[0]
        elif data_type == "uint32":
            return struct.unpack(">I", data[:4])[0]
        elif data_type == "float32":
            return round(struct.unpack(">f", data[:4])[0], 4)
        elif data_type == "string":
            length = data[0]
            return data[1:1+length].decode("utf-8", errors="ignore")
        return None

    def _encode_value(self, value, data_type, address):
        if data_type == "bool":
            return bytes([1 if value else 0])
        elif data_type == "uint16":
            return struct.pack(">H", int(value))
        elif data_type == "int16":
            return struct.pack(">h", int(value))
        elif data_type == "uint32":
            return struct.pack(">I", int(value))
        elif data_type == "float32":
            return struct.pack(">f", float(value))
        elif data_type == "string":
            b = str(value).encode("utf-8")[:31]
            return bytes([len(b)]) + b
        return bytes(2)

    # ---------- 位操作 ----------
    def read_bit(self, device_id, address, bit) -> dict:
        """读取单个位。address 为字节地址,bit 为位号(0-7)。"""
        dev = self.devices.get(device_id)
        if dev is None:
            return {"ok": False, "error": "设备不存在"}
        if dev.is_sample:
            try:
                byte = dev._mock_memory[int(address)]
                val = bool((byte >> int(bit)) & 1)
                return {"ok": True, "value": val, "address": address, "bit": bit}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        return self.read_data(device_id, address, "bool", 1)

    def write_bit(self, device_id, address, bit, value) -> dict:
        """写入单个位。"""
        dev = self.devices.get(device_id)
        if dev is None:
            return {"ok": False, "error": "设备不存在"}
        if dev.is_sample:
            try:
                offset = int(address)
                b = int(bit)
                if value:
                    dev._mock_memory[offset] |= (1 << b)
                else:
                    dev._mock_memory[offset] &= ~(1 << b)
                return {"ok": True, "address": address, "bit": bit, "value": value}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        # 真实设备:先读字节再写回
        r = self.read_data(device_id, address, "hex", 1)
        if not r.get("ok"):
            return r
        # 这里简化为 hex 写入
        return self.write_data(device_id, address, bool(value), "bool")

    def write_batch(self, device_id, items: list) -> dict:
        """批量写入。items: [{address, value, data_type}, ...]"""
        results = []
        for item in items:
            r = self.write_data(device_id, item.get("address", 0),
                                item.get("value", 0), item.get("data_type", "uint16"))
            results.append({**item, "result": r})
        return {"ok": True, "results": results}

    def read_memory_map(self, device_id, start=0, length=64) -> dict:
        """读取内存地图(连续字节)。"""
        dev = self.devices.get(device_id)
        if dev is None:
            return {"ok": False, "error": "设备不存在"}
        if dev.is_sample:
            try:
                data = bytes(dev._mock_memory[int(start):int(start)+int(length)])
                # 解析为各种数据类型的预览
                preview = []
                for i in range(0, len(data), 2):
                    if i + 2 <= len(data):
                        u16 = struct.unpack_from(">H", data, i)[0]
                        preview.append({"offset": int(start)+i, "uint16": u16, "hex": data[i:i+2].hex()})
                return {"ok": True, "start": start, "length": length,
                        "hex": data.hex(), "preview": preview}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        # 真实设备:用 hex 方式读
        return self.read_data(device_id, start, "hex", length)


# =====================================================================
# 模块级函数:网络扫描 / S7 握手(供 main.py 导入)
# =====================================================================
def get_local_networks() -> list:
    """获取本机所有网段(CIDR)。"""
    import socket
    import psutil
    cidrs = []
    seen = set()
    try:
        for name, addrs in psutil.net_if_addrs().items():
            for a in addrs:
                if a.family != socket.AF_INET:
                    continue
                ip = a.address
                mask = a.netmask
                if not ip or not mask or ip.startswith("127."):
                    continue
                try:
                    net = ipaddress.ip_network(f"{ip}/{mask}", strict=False)
                    if str(net) not in seen and net.prefixlen <= 30:
                        cidrs.append(str(net))
                        seen.add(str(net))
                except Exception:
                    pass
    except Exception:
        pass
    # 兜底:加常见工控网段
    for fallback in ["192.168.0.0/24", "192.168.1.0/24", "192.168.2.0/24"]:
        if fallback not in seen:
            cidrs.append(fallback)
    return cidrs


async def scan_network(cidr: str, port: int = 102, concurrency: int = 150, timeout: float = 0.4) -> list:
    """并发扫描一个网段,返回 port 端口开放的 IP 列表。"""
    import ipaddress as _ipa
    sem = asyncio.Semaphore(concurrency)
    found = []

    async def _probe(ip_str):
        async with sem:
            try:
                fut = asyncio.open_connection(ip_str, port)
                reader, writer = await asyncio.wait_for(fut, timeout=timeout)
                writer.close()
                try:
                    await writer.wait_closed()
                except Exception:
                    pass
                found.append(ip_str)
            except Exception:
                pass

    net = _ipa.ip_network(cidr, strict=False)
    # /32 单 IP
    if net.prefixlen == 32:
        await _probe(str(net.network_address))
    else:
        tasks = [_probe(str(ip)) for ip in net.hosts()]
        await asyncio.gather(*tasks, return_exceptions=True)
    return found


async def s7_handshake(ip: str, port: int = 102, timeout: float = 1.0) -> dict:
    """尝试 S7 COTP 握手,识别是否为 S7 设备。"""
    try:
        fut = asyncio.open_connection(ip, port)
        reader, writer = await asyncio.wait_for(fut, timeout=timeout)
    except Exception as e:
        return {"s7": False, "error": str(e)}

    try:
        cotp_request = bytes([
            0x03, 0x00, 0x00, 0x16,
            0x11, 0xE0,
            0x00, 0x00,
            0x00, 0x01,
            0x00,
            0xC0, 0x01, 0x0A,
            0xC1, 0x02, 0x01, 0x00,
            0xC2, 0x02, 0x01, 0x02,
        ])
        writer.write(cotp_request)
        await asyncio.wait_for(writer.drain(), timeout=timeout)

        tpkt = await asyncio.wait_for(reader.readexactly(4), timeout=timeout)
        if len(tpkt) < 4 or tpkt[0] != 0x03:
            return {"s7": False, "error": "非 TPKT"}
        length = struct.unpack(">H", tpkt[2:4])[0]
        rest = await asyncio.wait_for(reader.readexactly(length - 4), timeout=timeout)
        if len(rest) < 1 or rest[0] != 0xD0:
            return {"s7": False, "error": "非 S7 COTP"}
        return {"s7": True, "error": ""}
    except asyncio.TimeoutError:
        return {"s7": True, "error": "握手超时(可能需启用 PUT/GET)"}
    except Exception as e:
        return {"s7": False, "error": str(e)}
    finally:
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass
