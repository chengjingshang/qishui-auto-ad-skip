# -*- coding: utf-8 -*-
"""下载 Google platform-tools 到项目目录（缓存 zip 也放在 cache/）。"""
import os
import sys
import zipfile
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(ROOT, "cache")
ZIP_PATH = os.path.join(CACHE, "platform-tools-latest-windows.zip")
DEST = os.path.join(ROOT, "platform-tools")
ADB = os.path.join(DEST, "adb.exe")
URL = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"


def main():
    os.makedirs(CACHE, exist_ok=True)
    if os.path.isfile(ADB):
        print(f"✅ 已存在: {ADB}")
        return 0

    print(f"⬇️  下载 platform-tools ...\n   {URL}")
    try:
        urllib.request.urlretrieve(URL, ZIP_PATH)
    except Exception as e:
        print(f"❌ 下载失败: {e}")
        return 1

    print(f"📦 解压到 {DEST}")
    try:
        with zipfile.ZipFile(ZIP_PATH, "r") as zf:
            zf.extractall(ROOT)
    except Exception as e:
        print(f"❌ 解压失败: {e}")
        return 1

    if not os.path.isfile(ADB):
        print("❌ 解压后未找到 adb.exe")
        return 1

    print(f"✅ ADB 就绪: {ADB}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
