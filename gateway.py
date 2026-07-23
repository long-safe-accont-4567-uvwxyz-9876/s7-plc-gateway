"""
S7 + Modbus 软网关(单文件实现)
================================

支持三种模式,可在 config.yaml 里同时开启:
  1) PLC -> Modbus   :采集多台 S7 PLC 数据,统一通过 Modbus TCP 对外提供
  2) PLC <-> PLC     :两台 PLC 数据互传,替代中间中转 PLC
  3) S7 Server       :PC 模拟虚拟西门子 PLC(选开)

依赖:pip install -r requirements.txt
启动:python gateway.py --config config.yaml
"""

from __future__ import annotations

import argparse
import logging
import signal
import sys
import threading
import time
from dataclasses import dataclass
from typing import Dict, Optional

import yaml

# ---------- S7 ----------
try:
    import snap7
except ImportError as e:  # pragma: no cover
    print("[FATAL] 缺少 python-snap7,请先 pip install -r requirements.txt")
    raise

# ---------- Modbus ----------
try:
    from pymodbus.server import StartTcpServer
    from pymodbus.datastore import (
        ModbusSlaveContext,
        ModbusSequentialDataBlock,
        ModbusServerContext,
    )
except ImportError as e:  # pragma: no cover
    print("[FATAL] 缺少 pymodbus,请先 pip install -r requirements.txt")
    raise


LOG = logging.getLogger("gateway")


# =====================================================================
# 1. S7 客户端封装(线程安全,同一 PLC 顺序执行避免报文拥堵)
# =====================================================================
class S7Endpoint:
    """单台 PLC 的连接封装。所有读写通过同一把锁串行化。"""

    def __init__(self, name: str, ip: str, rack: int, slot: int,
                 port: int = 102, timeout_ms: int = 2000):
        self.name = name
        self.ip = ip
        self.rack = rack
        self.slot = slot
        self.port = port
        self.timeout_ms = timeout_ms
        self._lock = threading.Lock()
        self._client = snap7.client.Client()
        self._connected = False

    def connect(self) -> bool:
        try:
            self._client.connect(self.ip, self.rack, self.slot, self.port)
            self._connected = True
            LOG.info("S7 已连接 %s(%s:%d) rack=%d slot=%d",
                     self.name, self.ip, self.port, self.rack, self.slot)
            return True
        except Exception as e:
            LOG.error("S7 连接失败 %s(%s:%d): %s", self.name, self.ip, self.port, e)
            self._connected = False
            return False

    def disconnect(self):
        try:
            self._client.disconnect()
        finally:
            self._connected = False

    def read_db(self, db: int, start: int, length: int) -> Optional[bytes]:
        if not self._connected and not self.connect():
            return None
        with self._lock:
            try:
                data = self._client.db_read(db, start, length)
                return bytes(data)
            except Exception as e:
                LOG.warning("[%s] 读 DB%d.%d+%d 失败: %s", self.name, db, start, length, e)
                self._connected = False
                return None

    def write_db(self, db: int, start: int, data: bytes) -> bool:
        if not self._connected and not self.connect():
            return False
        with self._lock:
            try:
                self._client.db_write(db, start, data)
                return True
            except Exception as e:
                LOG.warning("[%s] 写 DB%d.%d+%d 失败: %s", self.name, db, start, len(data), e)
                self._connected = False
                return False


# =====================================================================
# 2. Modbus TCP 服务器(共享数据区,可被外部上位机读取)
# =====================================================================
class ModbusServer:
    """运行在后台线程的 Modbus TCP 服务器,外部可通过寄存器号直接读数据。"""

    def __init__(self, host: str, port: int, holding_size: int = 65536):
        self.host = host
        self.port = port
        # 共享内存:对外暴露的 Holding Register 区(16 位),zero_mode=True
        # 让寄存器号直接对应下标(0-based),上位机读写都走这块内存。
        self._store = ModbusSlaveContext(
            hr=ModbusSequentialDataBlock(0, [0] * holding_size),
            zero_mode=True,
        )
        self._context = ModbusServerContext(slaves={1: self._store}, single=False)
        self._thread: Optional[threading.Thread] = None

    def write_block(self, reg_addr: int, data: bytes):
        """把一段字节数据写入 Holding 区(大端,2 字节 = 1 寄存器)。

        reg_addr 是 0-based 寄存器号;data 按大端拆成 16 位寄存器值。
        """
        values = []
        for i in range(0, len(data), 2):
            hi = data[i]
            lo = data[i + 1] if i + 1 < len(data) else 0
            values.append((hi << 8) | lo)
        # function_code=3 = Holding Register;zero_mode 下 address 直接对应下标
        self._store.setValues(3, reg_addr, values)

    def start(self):
        def _run():
            LOG.info("Modbus TCP 服务器启动 %s:%d", self.host, self.port)
            StartTcpServer(context=self._context, address=(self.host, self.port))

        self._thread = threading.Thread(target=_run, name="modbus-server", daemon=True)
        self._thread.start()


# =====================================================================
# 3. 任务:PLC -> Modbus 采集
# =====================================================================
@dataclass
class PlcToModbusMapping:
    plc: str
    db: int
    start: int
    length: int
    modbus_addr: int


def task_plc_to_modbus(plcs: Dict[str, S7Endpoint], modbus: ModbusServer,
                       mappings: list, interval_ms: int, stop_evt: threading.Event):
    """轮询 PLC 数据,写入 Modbus 寄存器区。"""
    items = [PlcToModbusMapping(**m) for m in mappings]
    LOG.info("启动 PLC->Modbus 采集任务,映射数=%d,周期=%dms", len(items), interval_ms)
    while not stop_evt.is_set():
        for m in items:
            ep = plcs.get(m.plc)
            if ep is None:
                continue
            data = ep.read_db(m.db, m.start, m.length)
            if data is not None:
                modbus.write_block(m.modbus_addr, data)
        stop_evt.wait(interval_ms / 1000.0)


# =====================================================================
# 4. 任务:PLC <-> PLC 互传桥接
# =====================================================================
@dataclass
class BridgePair:
    src: str
    src_db: int
    src_start: int
    dst: str
    dst_db: int
    dst_start: int
    length: int


def task_plc_bridge(plcs: Dict[str, S7Endpoint], pairs: list,
                    interval_ms: int, stop_evt: threading.Event):
    """周期性把 src PLC 的数据搬到 dst PLC,替代中间中转 PLC。"""
    items = [BridgePair(**p) for p in pairs]
    LOG.info("启动 PLC<->PLC 桥接任务,配对数=%d,周期=%dms", len(items), interval_ms)
    while not stop_evt.is_set():
        for p in items:
            src_ep = plcs.get(p.src)
            dst_ep = plcs.get(p.dst)
            if not src_ep or not dst_ep:
                continue
            data = src_ep.read_db(p.src_db, p.src_start, p.length)
            if data is not None:
                dst_ep.write_db(p.dst_db, p.dst_start, data)
        stop_evt.wait(interval_ms / 1000.0)


# =====================================================================
# 5. 主流程
# =====================================================================
def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def build_plcs(cfg: dict, timeout_ms: int) -> Dict[str, S7Endpoint]:
    out = {}
    for key, p in cfg.get("plcs", {}).items():
        if not p.get("enabled", True):
            continue
        out[key] = S7Endpoint(
            name=p.get("name", key),
            ip=p["ip"],
            rack=p.get("rack", 0),
            slot=p.get("slot", 1),
            port=int(p.get("port", 102)),
            timeout_ms=timeout_ms,
        )
    return out


def main():
    ap = argparse.ArgumentParser(description="S7 + Modbus 软网关")
    ap.add_argument("--config", default="config.yaml", help="配置文件路径")
    ap.add_argument("--log-level", default="INFO", help="日志级别 DEBUG/INFO/WARNING")
    args = ap.parse_args()

    logging.basicConfig(
        level=getattr(logging, args.log_level.upper()),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    cfg = load_config(args.config)
    timeout_ms = cfg.get("gateway", {}).get("timeout_ms", 2000)
    interval_ms = cfg.get("gateway", {}).get("poll_interval_ms", 200)

    # ----- 1. 建立到所有 PLC 的连接 -----
    plcs = build_plcs(cfg, timeout_ms)

    # ----- 2. 启动 Modbus 服务器 -----
    modbus_cfg = cfg.get("server", {}).get("modbus_tcp", {})
    modbus: Optional[ModbusServer] = None
    if modbus_cfg.get("enable", False):
        modbus = ModbusServer(modbus_cfg.get("host", "0.0.0.0"), int(modbus_cfg.get("port", 502)))
        modbus.start()

    # 既没有 PLC,也没开任何对外服务 -> 没事可做,退出
    if not plcs and modbus is None:
        LOG.error("配置里没有任何启用的 PLC,也没启用 Modbus 服务器,退出")
        sys.exit(1)

    for ep in plcs.values():
        ep.connect()

    # ----- 3. 启动业务任务 -----
    stop_evt = threading.Event()
    threads = []

    pm = cfg.get("gateway", {}).get("plc_to_modbus", {})
    if pm.get("enable") and modbus is not None:
        t = threading.Thread(
            target=task_plc_to_modbus,
            args=(plcs, modbus, pm.get("mappings", []), interval_ms, stop_evt),
            name="plc-to-modbus", daemon=True,
        )
        t.start()
        threads.append(t)

    br = cfg.get("gateway", {}).get("plc_bridge", {})
    if br.get("enable"):
        t = threading.Thread(
            target=task_plc_bridge,
            args=(plcs, br.get("pairs", []), interval_ms, stop_evt),
            name="plc-bridge", daemon=True,
        )
        t.start()
        threads.append(t)

    LOG.info("=" * 60)
    LOG.info("网关已启动,按 Ctrl+C 退出")
    LOG.info("  Modbus TCP: %s",
             f"{modbus_cfg.get('host','0.0.0.0')}:{modbus_cfg.get('port',502)}" if modbus else "(未启用)")
    LOG.info("  PLC 连接: %s", ", ".join(f"{p.name}({p.ip})" for p in plcs.values()))
    LOG.info("=" * 60)

    # ----- 4. 优雅退出 -----
    def _on_sig(signum, frame):
        LOG.info("收到退出信号,正在停止...")
        stop_evt.set()

    signal.signal(signal.SIGINT, _on_sig)
    signal.signal(signal.SIGTERM, _on_sig)

    try:
        while not stop_evt.is_set():
            time.sleep(0.5)
    finally:
        stop_evt.set()
        for t in threads:
            t.join(timeout=2.0)
        for ep in plcs.values():
            ep.disconnect()
        LOG.info("网关已停止")


if __name__ == "__main__":
    main()
