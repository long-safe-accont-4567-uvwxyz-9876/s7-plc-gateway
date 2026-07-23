"""
端到端集成测试:验证 S7 客户端 -> Modbus 服务器 的数据流。

流程:
  1. 启动 snap7 Server 模拟一台 S7 PLC(端口 1102),在 DB1 预置测试数据
  2. 启动网关(连 1102,Modbus 5020,plc_to_modbus 模式)
  3. 用 Modbus 客户端读 5020,验证数据 == snap7 server 里预置的值
  4. 自动清理

运行:python e2e_test.py
"""
import struct
import subprocess
import sys
import time

import snap7
from pymodbus.client import ModbusTcpClient


def main():
    print("=" * 60)
    print("S7+Modbus 网关端到端测试")
    print("=" * 60)

    # ----- 1. 启动 snap7 模拟 PLC -----
    print("[1/4] 启动 snap7 模拟 PLC (端口 1102)...")
    srv = snap7.Server()
    db1 = bytearray(64)
    # 在 DB1 预置测试数据(大端)
    struct.pack_into(">H", db1, 0, 0x1234)   # DB1.0 = 0x1234
    struct.pack_into(">H", db1, 2, 0x5678)   # DB1.2 = 0x5678
    struct.pack_into(">I", db1, 4, 0xAABBCCDD)  # DB1.4 = 0xAABBCCDD
    srv.register_area(snap7.SrvArea.DB, 1, db1)
    srv.start(1102)
    time.sleep(0.5)
    print("    模拟 PLC 已启动,DB1.0=0x1234, DB1.2=0x5678, DB1.4=0xAABBCCDD")

    # ----- 2. 启动网关 -----
    print("[2/4] 启动网关(连 1102,Modbus 5020)...")
    proc = subprocess.Popen(
        [sys.executable, "gateway.py", "--config", "config.e2e.yaml", "--log-level", "WARNING"],
        cwd=".",
    )
    try:
        time.sleep(2.5)  # 等网关连接 + 首轮采集

        # ----- 3. Modbus 客户端读 -----
        print("[3/4] Modbus 客户端读 127.0.0.1:5020...")
        c = ModbusTcpClient("127.0.0.1", port=5020, timeout=2)
        if not c.connect():
            print("    [FAIL] Modbus 客户端连不上 5020")
            sys.exit(1)
        r = c.read_holding_registers(address=0, count=4, slave=1)
        c.close()
        if r.isError():
            print("    [FAIL] Modbus 读返回错误:", r)
            sys.exit(1)
        regs = r.registers
        print(f"    读到寄存器: {[hex(x) for x in regs]}")

        # ----- 4. 校验 -----
        print("[4/4] 校验数据一致性...")
        ok = True
        if regs[0] != 0x1234:
            print(f"    [FAIL] 寄存器0 期望 0x1234,实际 {hex(regs[0])}")
            ok = False
        if regs[1] != 0x5678:
            print(f"    [FAIL] 寄存器1 期望 0x5678,实际 {hex(regs[1])}")
            ok = False
        if regs[2] != 0xAABB or regs[3] != 0xCCDD:
            print(f"    [FAIL] 寄存器2/3 期望 0xAABB/0xCCDD,实际 {hex(regs[2])}/{hex(regs[3])}")
            ok = False

        if ok:
            print("=" * 60)
            print("  [PASS] 端到端测试通过!S7 数据已正确转发到 Modbus")
            print("=" * 60)
            sys.exit(0)
        else:
            print("=" * 60)
            print("  [FAIL] 数据不一致,请检查")
            print("=" * 60)
            sys.exit(1)
    finally:
        proc.terminate()
        proc.wait(timeout=5)
        srv.stop()
        print("(已停止网关和模拟 PLC)")


if __name__ == "__main__":
    main()
