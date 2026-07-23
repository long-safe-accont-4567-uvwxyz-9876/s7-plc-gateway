"""
模拟 PLC:启动 snap7 Server,预填测试数据并周期变化,
让仪表盘能看到实时数据流动。

运行:python mock_plc.py
"""
import struct
import time
import math
import threading

import snap7


def main():
    print("启动模拟 PLC (端口 1102)...")
    srv = snap7.Server()

    # DB1: 64 字节,存放测试数据
    db1 = bytearray(64)

    def fill_data(t):
        """模拟实时数据:温度正弦波、压力、状态、速度。"""
        # 1#线数据 (offset 0~11)
        struct.pack_into(">f", db1, 0, 25.0 + 5.0 * math.sin(t * 0.5))    # 1#温度
        struct.pack_into(">f", db1, 4, 0.5 + 0.1 * math.sin(t * 0.3))     # 1#压力
        struct.pack_into(">H", db1, 8, 1)                                  # 1#运行状态=运行
        struct.pack_into(">f", db1, 10, 1450.0 + 50.0 * math.sin(t * 0.2)) # 1#设定速度
        # 2#线数据 (offset 32~43,模拟另一台 PLC 但连同一个 server)
        # 注意:两台 PLC 连同一个 snap7 server,共享 DB1,
        # 这里把 2#数据放在 offset 32 起,但 points.yaml 里 2# 的 offset 也是 0~11,
        # 所以实际上 2# 读到的和 1# 一样。为了让仪表盘显示不同值,
        # 我们改用两个不同的 DB:DB1 给 1#,DB2 给 2#。
        # 但 snap7 server 注册 DB 后,客户端按 DB 号访问。
        # 简化:两台 PLC 显示相同数据(都连同一个 server),验证数据流即可。

    srv.register_area(snap7.SrvArea.DB, 1, db1)
    srv.start(1102)
    print("模拟 PLC 已启动,端口 1102")
    print("DB1 数据布局:")
    print("  offset 0:  1#温度 (real32, °C)")
    print("  offset 4:  1#压力 (real32, MPa)")
    print("  offset 8:  1#运行状态 (uint16)")
    print("  offset 10: 1#设定速度 (real32, rpm)")
    print("按 Ctrl+C 退出")

    # 周期更新数据模拟实时变化
    stop = threading.Event()
    def updater():
        t0 = time.time()
        while not stop.is_set():
            t = time.time() - t0
            fill_data(t)
            time.sleep(0.2)
    th = threading.Thread(target=updater, daemon=True)
    th.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n停止模拟 PLC...")
        stop.set()
        srv.stop()
        print("已停止")


if __name__ == "__main__":
    main()
