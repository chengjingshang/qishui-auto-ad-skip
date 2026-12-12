# -*- coding: utf-8 -*-
"""无线 ADB：首次用 USB 开通，之后同 Wi‑Fi 自动重连。"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(ROOT, "cache")
CONF = os.path.join(CACHE, "wireless.json")
ADB = os.path.join(ROOT, "platform-tools", "adb.exe" if os.name == "nt" else "adb")
DEFAULT_PORT = 5555


def adb(args, timeout=20):
    bin_path = ADB if os.path.isfile(ADB) else "adb"
    try:
        r = subprocess.run([bin_path] + args, capture_output=True, timeout=timeout)
        out = (r.stdout or b"").decode("utf-8", "ignore")
        err = (r.stderr or b"").decode("utf-8", "ignore")
        return r.returncode, out, err
    except Exception as e:
        return 1, "", str(e)


def load_conf():
    if not os.path.isfile(CONF):
        return {}
    try:
        with open(CONF, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_conf(data):
    os.makedirs(CACHE, exist_ok=True)
    with open(CONF, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def list_devices():
    code, out, _ = adb(["devices"])
    rows = []
    for line in out.splitlines():
        line = line.strip()
        if not line or line.startswith("List of"):
            continue
        parts = line.split()
        if len(parts) >= 2:
            rows.append((parts[0], parts[1]))
    return rows


def usb_serials(devices=None):
    devices = devices if devices is not None else list_devices()
    return [s for s, st in devices if st == "device" and ":" not in s]


def wireless_ready(devices=None):
    devices = devices if devices is not None else list_devices()
    return [s for s, st in devices if st == "device" and ":" in s]


def get_wifi_ip(serial=None):
    prefix = ["-s", serial] if serial else []
    # wlan0 / 部分机型 wifi0
    for iface in ("wlan0", "wlan1", "wifi0"):
        _, out, _ = adb(prefix + ["shell", "ip", "-f", "inet", "addr", "show", iface])
        m = re.search(r"inet\s+(\d+\.\d+\.\d+\.\d+)", out)
        if m and not m.group(1).startswith("127."):
            return m.group(1)
    _, out, _ = adb(prefix + ["shell", "ifconfig", "wlan0"])
    m = re.search(r"inet(?: addr:)?\s*(\d+\.\d+\.\d+\.\d+)", out)
    if m and not m.group(1).startswith("127."):
        return m.group(1)
    return None


def enable_tcpip(serial, port=DEFAULT_PORT):
    code, out, err = adb(["-s", serial, "tcpip", str(port)])
    text = (out + err).strip()
    return code == 0 or "restarting" in text.lower(), text


def connect(host, port=DEFAULT_PORT):
    target = f"{host}:{port}"
    # 先断开旧连接，避免残留 unauthorized
    adb(["disconnect", target])
    time.sleep(0.3)
    code, out, err = adb(["connect", target], timeout=15)
    text = (out + err).strip()
    ok = "connected" in text.lower() and "unable" not in text.lower()
    return ok, target, text


def setup(port=DEFAULT_PORT):
    print("📡 开通无线 ADB（本次需要 USB）")
    devices = list_devices()
    print("当前设备:")
    for s, st in devices or [("(无)", "")]:
        print(f"  {s}  {st}")

    usbs = usb_serials(devices)
    if not usbs:
        # 已有无线也提示
        if wireless_ready(devices):
            print("✅ 已有无线设备在线，可直接运行 启动.bat")
            return 0
        print("❌ 未检测到 USB 设备。请先插数据线并允许 USB 调试，再运行本脚本一次。")
        return 1

    serial = usbs[0]
    ip = get_wifi_ip(serial)
    if not ip:
        print("❌ 读不到手机 Wi‑Fi IP。请确认手机已连同一路由器 Wi‑Fi。")
        return 1

    print(f"手机: {serial}")
    print(f"Wi‑Fi IP: {ip}")
    ok, msg = enable_tcpip(serial, port)
    print(f"tcpip {port}: {msg or ('OK' if ok else 'FAIL')}")
    if not ok:
        return 1

    time.sleep(1.2)
    ok, target, msg = connect(ip, port)
    print(f"connect: {msg}")
    if not ok:
        print("❌ 无线连接失败。请确认电脑与手机同一局域网，并关闭访客 Wi‑Fi 隔离。")
        return 1

    save_conf({"host": ip, "port": port, "serial": serial, "target": target})
    print(f"✅ 已保存到 {CONF}")
    print("现在可以拔掉数据线，之后双击「启动.bat」会自动无线连接。")
    print("注意：手机重启后通常要再插一次线运行「无线连接.bat」重新开通。")
    return 0


def reconnect(port=None):
    conf = load_conf()
    host = conf.get("host")
    port = int(port or conf.get("port") or DEFAULT_PORT)
    if not host:
        print("❌ 还没有无线配置。请先插线运行「无线连接.bat」一次。")
        return 1

    # 已在线则跳过
    if any(s.startswith(f"{host}:") for s in wireless_ready()):
        print(f"✅ 无线已在线: {host}:{port}")
        return 0

    print(f"📡 尝试无线连接 {host}:{port} ...")
    ok, target, msg = connect(host, port)
    print(msg)
    if ok:
        conf["target"] = target
        conf["port"] = port
        save_conf(conf)
        print("✅ 无线连接成功")
        return 0

    # IP 可能变了：若 USB 在线则自动刷新
    usbs = usb_serials()
    if usbs:
        print("· USB 在线，尝试重新读取 IP 并开通…")
        return setup(port=port)

    print("❌ 无线连接失败。请确认：")
    print("  1) 手机与电脑同一 Wi‑Fi")
    print("  2) 手机未重启（重启后需插线再跑一次「无线连接.bat」）")
    print("  3) 路由器未开启 AP/客户端隔离")
    return 1


def status():
    conf = load_conf()
    print(f"配置: {conf or '(空)'}")
    print("设备:")
    for s, st in list_devices() or [("(无)", "")]:
        print(f"  {s}  {st}")
    return 0


def main():
    p = argparse.ArgumentParser(description="无线 ADB")
    p.add_argument("action", nargs="?", default="setup", choices=["setup", "reconnect", "status"])
    p.add_argument("--port", type=int, default=DEFAULT_PORT)
    p.add_argument("--host", default=None, help="手动指定手机 IP")
    args = p.parse_args()

    if args.host:
        save_conf({**load_conf(), "host": args.host, "port": args.port})
        return reconnect(port=args.port)

    if args.action == "setup":
        return setup(port=args.port)
    if args.action == "reconnect":
        return reconnect(port=args.port)
    return status()


if __name__ == "__main__":
    raise SystemExit(main())
