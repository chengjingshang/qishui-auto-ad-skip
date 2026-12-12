# -*- coding: utf-8 -*-
"""实时监控：周期性截屏 OCR + 跟踪 stats.log，输出到 cache/live_status.txt"""
import os
import sys
import time
from datetime import datetime

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
os.chdir(SCRIPT_DIR)

from qishui_auto import (  # noqa: E402
    screenshot,
    ocr_nodes,
    has_countdown,
    is_offer_popup,
    has_text,
    CACHE_DIR,
    STATS_LOG,
)

STATUS = os.path.join(CACHE_DIR, "live_status.txt")
VIEW = os.path.join(CACHE_DIR, "live_view.png")
INTERVAL = 4.0


def tail_stats(n=5):
    if not os.path.isfile(STATS_LOG):
        return []
    with open(STATS_LOG, encoding="utf-8") as f:
        lines = f.readlines()
    return [ln.rstrip() for ln in lines[-n:]]


def summarize(nodes):
    labels = [n[0] for n in nodes]
    state = "未知"
    if has_countdown(nodes):
        cd = next((n[0] for n in nodes if "秒后" in (n[0] or "") or "后可领取" in (n[0] or "")), "倒计时中")
        state = f"广告播放中（{cd}）"
    elif is_offer_popup(nodes):
        state = "关闭后弹窗（再看/新人奖励）"
    elif has_text(nodes, "领取成功"):
        state = "结束页：领取成功（应关闭）"
    elif has_text(nodes, "领取奖励"):
        state = "可领奖：出现领取奖励"
    elif has_text(nodes, "继续观看"):
        state = "挽留弹窗：继续观看"
    elif any("广告" in (x or "") for x in labels):
        state = "广告页（无明确按钮）"
    return state, labels


def main():
    print(f"📡 实时监控启动，每 {INTERVAL:.0f}s 刷新 → {STATUS}")
    print("   停止请 Ctrl+C")
    try:
        while True:
            now = datetime.now().strftime("%H:%M:%S")
            lines = [f"===== {now} ====="]
            try:
                screen = screenshot()
                if screen is None:
                    lines.append("截屏失败（设备断开？）")
                else:
                    import cv2

                    h, w = screen.shape[:2]
                    cv2.imwrite(VIEW, cv2.resize(screen, (w // 3, h // 3)))
                    nodes = ocr_nodes(screen)
                    state, labels = summarize(nodes)
                    lines.append(f"页面状态: {state}")
                    lines.append("OCR: " + " | ".join(labels[:12]))
            except Exception as e:
                lines.append(f"页面读取异常: {e}")

            lines.append("--- 最近统计 ---")
            lines.extend(tail_stats(6) or ["(暂无)"])
            text = "\n".join(lines) + "\n"
            with open(STATUS, "w", encoding="utf-8") as f:
                f.write(text)
            print(text, flush=True)
            time.sleep(INTERVAL)
    except KeyboardInterrupt:
        print("\n监控已停止")


if __name__ == "__main__":
    main()
