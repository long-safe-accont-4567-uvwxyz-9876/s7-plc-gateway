"""
S7-200 SMART PLC 扫描器
========================
并发扫描局域网网段,找出 TCP 102 端口开放的设备(S7 协议),
然后尝试 S7 握手,识别是否为西门子 PLC 并读取设备信息。

对标 S7-200 SMART:rack=0, slot=1
"""
import asyncio
import ipaddress
import socket
import struct
import sys
import time

# ---------- 配置 ----------
SCAN_TIMEOUT = 0.3          # 单个 IP 探测超时(秒)
CONCURRENCY = 200           # 并发数
S7_PORT = 102

# 要扫描的网段(CIDR),自动包含本机所在网段 + 常见工控网段
SCAN_RANGES = [
    "172.26.92.0/22",       # 当前 WLAN 网段
    "192.168.0.0/24",       # 常见工控网段
    "192.168.1.0/24",
    "192.168.2.0/24",       # 西门子默认网段
    "192.168.10.0/24",
    "192.168.100.0/24",
]


async def probe_port(ip: str, port: int, timeout: float) -> bool:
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


async def s7_identify(ip: str, timeout: float = 2.0) -> dict | None:
    """尝试 S7 COTP 连接握手,识别设备类型。"""
    try:
        fut = asyncio.open_connection(ip, S7_PORT)
        reader, writer = await asyncio.wait_for(fut, timeout=timeout)
    except Exception:
        return None

    try:
        # COTP Connect Request (ISO-on-TCP)
        # TPDU size = 1024, 选择 S7 协议
        cotp_request = bytes([
            0x03, 0x00, 0x00, 0x16,   # TPKT header (version=3, length=22)
            0x11, 0xE0,               # COTP Connect Request, DST=0, SRC=0
            0x00, 0x00,               # DST ref
            0x00, 0x01,               # SRC ref
            0x00,                     # Class
            0xC0, 0x01, 0x0A,         # TPDU size = 1024
            0xC1, 0x02, 0x01, 0x00,   # SRC TSAP
            0xC2, 0x02, 0x01, 0x02,   # DST TSAP (rack=0, slot=1)
        ])
        writer.write(cotp_request)
        await asyncio.wait_for(writer.drain(), timeout=timeout)

        # 读 COTP Connect Confirm
        tpkt = await asyncio.wait_for(reader.readexactly(4), timeout=timeout)
        if len(tpkt) < 4 or tpkt[0] != 0x03:
            return None
        length = struct.unpack(">H", tpkt[2:4])[0]
        rest = await asyncio.wait_for(reader.readexactly(length - 4), timeout=timeout)

        # 解析 COTP Connect Confirm
        if len(rest) < 1 or rest[0] != 0xD0:
            return {"ip": ip, "s7": False, "note": "102端口开放但非S7协议"}

        # 尝试读取设备标识(SZL 0x0011 = 自动化系统信息)
        # 简化:只要 COTP 握手成功就认为是 S7 设备
        return {
            "ip": ip,
            "s7": True,
            "rack": 0,
            "slot": 1,
            "note": "S7 设备(COTP 握手成功)",
        }
    except asyncio.TimeoutError:
        return {"ip": ip, "s7": True, "note": "102端口开放(S7,握手超时,可能需要检查PUT/GET权限)"}
    except Exception as e:
        return {"ip": ip, "s7": False, "note": f"识别失败: {e}"}
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass


async def scan_range(cidr: str, sem: asyncio.Semaphore, found: list):
    """扫描一个网段,把 102 端口开放的 IP 放入 found。"""
    net = ipaddress.ip_network(cidr, strict=False)
    tasks = []
    for ip in net.hosts():
        ip_str = str(ip)
        async def _probe(ip_str=ip_str):
            async with sem:
                if await probe_port(ip_str, S7_PORT, SCAN_TIMEOUT):
                    found.append(ip_str)
                    print(f"  [发现] {ip_str}:{S7_PORT} 开放", flush=True)
        tasks.append(_probe())
    await asyncio.gather(*tasks, return_exceptions=True)


async def main():
    print("=" * 60)
    print("S7-200 SMART PLC 扫描器")
    print("=" * 60)
    print(f"扫描网段: {', '.join(SCAN_RANGES)}")
    print(f"端口: {S7_PORT} (S7 协议)")
    print(f"并发: {CONCURRENCY}, 超时: {SCAN_TIMEOUT}s")
    print("-" * 60)

    sem = asyncio.Semaphore(CONCURRENCY)
    found = []

    t0 = time.time()
    for cidr in SCAN_RANGES:
        print(f"\n扫描 {cidr} ...", flush=True)
        await scan_range(cidr, sem, found)

    elapsed = time.time() - t0
    print(f"\n{'=' * 60}")
    print(f"扫描完成,耗时 {elapsed:.1f}s,发现 {len(found)} 个开放 102 端口的设备")
    print("=" * 60)

    if not found:
        print("\n未找到任何 S7 设备。请检查:")
        print("  1. PLC 是否已上电并连接到网络")
        print("  2. PC 与 PLC 是否在同一网段")
        print("  3. PLC 的 IP 地址是否在扫描范围内")
        print("  4. 防火墙是否放行 TCP 102")
        print("\n如果 PLC 在其他网段,请手动指定,例如:")
        print("  python scan_plc.py 10.0.0.0/24")
        sys.exit(0)

    # 对找到的设备做 S7 握手识别
    print(f"\n对 {len(found)} 个设备做 S7 协议识别...\n")
    for ip in found:
        info = await s7_identify(ip)
        if info:
            tag = "[S7 PLC]" if info.get("s7") else "[非S7]"
            print(f"  {tag} {ip} - {info.get('note', '')}")
            if info.get("s7"):
                print(f"         连接参数: IP={ip}, rack=0, slot=1, port=102")

    print("\n扫描结束。")


if __name__ == "__main__":
    # 支持命令行传入手动网段
    if len(sys.argv) > 1:
        SCAN_RANGES = sys.argv[1:]
    asyncio.run(main())
