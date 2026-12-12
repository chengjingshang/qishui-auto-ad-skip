# -*- coding: utf-8 -*-
"""
汽水音乐自动看广告（纯 UI 自动化）

参考：https://github.com/cvabm/qishui

通道：
  主通道 —— adb exec-out screencap + RapidOCR
  可选   —— adb shell uiautomator dump
  附加   —— input keyevent 164 静音（退出恢复）

声明：只点击界面上真实存在的按钮，不修改 App、不伪造广告观看进度、不加速播放。
"""
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime

# Windows 控制台默认 GBK，强制 UTF-8 避免中文 print 报错
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# ================== 路径：缓存全部落在项目目录 ==================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(SCRIPT_DIR, "cache")
DEBUG_DIR = os.path.join(SCRIPT_DIR, "debug_clicks")
PLATFORM_TOOLS = os.path.join(SCRIPT_DIR, "platform-tools")
LOCAL_ADB = os.path.join(PLATFORM_TOOLS, "adb.exe" if os.name == "nt" else "adb")

# 强制第三方库缓存到本目录（pip / onnx / rapidocr / tempfile）
os.environ.setdefault("PIP_CACHE_DIR", os.path.join(CACHE_DIR, "pip"))
os.environ.setdefault("TEMP", os.path.join(CACHE_DIR, "tmp"))
os.environ.setdefault("TMP", os.path.join(CACHE_DIR, "tmp"))
os.environ.setdefault("TMPDIR", os.path.join(CACHE_DIR, "tmp"))
os.environ.setdefault("HOME", CACHE_DIR)
os.environ.setdefault("XDG_CACHE_HOME", os.path.join(CACHE_DIR, "xdg"))
os.environ.setdefault("RAPIDOCR_MODEL_DIR", os.path.join(CACHE_DIR, "rapidocr_models"))

for d in (
    CACHE_DIR,
    os.path.join(CACHE_DIR, "pip"),
    os.path.join(CACHE_DIR, "tmp"),
    os.path.join(CACHE_DIR, "xdg"),
    os.path.join(CACHE_DIR, "rapidocr_models"),
    DEBUG_DIR,
):
    os.makedirs(d, exist_ok=True)

# ================== 配置区 ==================
# 优先点「继续观看/领取奖励」，避免点到「坚持退出」
REWARD_TARGETS = ["继续观看", "领取奖励", "继续领取"]
CLOSE_TARGETS = ["领取成功", "退出不看了"]
SKIP_TARGETS = ["跳过广告", "跳过", "关闭广告"]
# 提前点跳过容易触发「继续观看」挽留弹窗，默认关掉
ENABLE_SKIP = False
# 广告结束后的商店/下载引导文案（需同时看到「领取成功」才关，防播中误点）
END_PAGE_HINTS = ["前往手机应用商店", "立即下载", "打开看看", "去看看"]

USE_UIAUTOMATOR = False
OCR_SCORE = 0.5
FUZZY = True
POLL_INTERVAL = 0.05
CLICK_COOLDOWN = 0.25
# 「继续观看」点击后缩短冷却，尽快回到广告识别
NO_COOLDOWN_TARGETS = {"继续观看", "取消", "领取成功"}
MUTE_ON_START = False
OCR_MAX_WIDTH = 720
# 分区 OCR：只扫顶栏+中部按钮带，比全屏快很多
# 单带比多带更快（少一次模型推理），裁掉最底系统区即可
OCR_BANDS = [(0.00, 0.92)]
# 片内点「领取奖励」后立刻关结束页；弹窗上的「领取奖励」不走快关
CLAIM_FAST_CLOSE = True
CLAIM_FAST_CLOSE_DELAY = 0.55
# 关广告后短时间内禁止再点关闭，避免误关下一支广告
CLOSE_GUARD_SEC = 3.5
# 点完「领取成功」后马上扫一遍中部，接「再看N个 / 领取奖励」弹窗
AFTER_CLOSE_QUICK_SCAN = True
AFTER_CLOSE_DELAY = 0.3
SAVE_CLICK_DEBUG = True
DUMP_PATH = "/sdcard/qishui_dump.xml"
UIA_TIMEOUT = 4
UIA_MAX_FAIL = 3
# 「领取成功」点错位置时连续失败，略微右移再试
CLOSE_STUCK_LIMIT = 2
# 仍在倒计时（秒后可领）时禁止点关闭
COUNTDOWN_RE = re.compile(r"\d+\s*秒\s*后|\d+\s*[sSｓＳ]\s*后|后可领取")
# 「再看N个视频 / 新人奖励」弹窗特征（此时的领取奖励不是片内领奖，禁止快关）
OFFER_MARKERS = ["再看", "坚持退出", "提前得", "日免费", "免费听", "新人"]
# 按钮文案本身像弹窗领奖（即使 OCR 没扫到周围「再看」）
OFFER_BUTTON_MARKERS = ["新人奖励", "领取新人", "提前领取"]

TARGET_ROI = {
    "领取奖励": {"x": (0.15, 0.85), "y": (0.28, 0.82)},
    "继续观看": {"x": (0.10, 0.90), "y": (0.35, 0.90)},
    "继续领取": {"x": (0.15, 0.85), "y": (0.28, 0.82)},
    "领取成功": {"x": (0.55, 1.00), "y": (0.00, 0.22)},
    "退出不看了": {"x": (0.00, 1.00), "y": (0.75, 1.00)},
    "跳过广告": {"x": (0.55, 1.00), "y": (0.00, 0.20)},
    "跳过": {"x": (0.55, 1.00), "y": (0.00, 0.20)},
    "关闭广告": {"x": (0.55, 1.00), "y": (0.00, 0.20)},
}
CENTER_TARGETS = {"领取奖励", "继续观看", "继续领取"}
# 绝不能点的文案（挽留弹窗左侧 / 应用商店引导）
AVOID_TARGETS = ["坚持退出", "放弃奖励", "放弃", "前往手机应用商店"]
# ===========================================

click_seq = 0
ocr_engine = None
screen_cache = None
muted = False
uia_ok = None
uia_fails = 0
close_stuck = 0
close_guard_until = 0.0
last_click = {"target": None, "x": -1, "y": -1, "ts": 0.0}
ADB_BIN = None
# 统计：以「领取奖励」次数近似本轮成功领奖次数
stats = {
    "领取奖励": 0,
    "领取成功": 0,
    "继续观看": 0,
    "继续领取": 0,
    "跳过": 0,
    "取消": 0,
    "其他": 0,
}
STATS_LOG = os.path.join(CACHE_DIR, "stats.log")


def resolve_adb():
    """优先使用项目内 platform-tools/adb.exe"""
    global ADB_BIN
    if ADB_BIN:
        return ADB_BIN
    if os.path.isfile(LOCAL_ADB):
        ADB_BIN = LOCAL_ADB
    else:
        ADB_BIN = "adb"
    return ADB_BIN


def adb(args, binary=False, timeout=20):
    try:
        r = subprocess.run(
            [resolve_adb()] + args,
            capture_output=True,
            timeout=timeout,
        )
        if r.returncode != 0:
            return None
        return r.stdout if binary else r.stdout.decode("utf-8", "ignore")
    except Exception:
        return None


def screen_size():
    global screen_cache
    if screen_cache:
        return screen_cache
    out = adb(["shell", "wm", "size"]) or ""
    ms = re.findall(r"(\d+)x(\d+)", out)
    screen_cache = (int(ms[-1][0]), int(ms[-1][1])) if ms else (1080, 2400)
    return screen_cache


def set_screen_size(w, h):
    global screen_cache
    if w and h:
        screen_cache = (int(w), int(h))


def normalize_text(s):
    if not s:
        return ""
    s = s.strip().replace(" ", "").replace("\u3000", "")
    s = re.sub(r"[×xX✕✖·•\|丨\[\]【】()（）\d:：，,。.>》＞]+$", "", s)
    s = re.sub(r"^[×xX✕✖·•\|丨]+", "", s)
    s = s.replace("领収", "领取").replace("领职", "领取").replace("领敢", "领取")
    s = s.replace("奨", "奖").replace("奬", "奖").replace("勵", "励")
    return s


def is_offer_button_label(label):
    """「领取新人奖励>>」这类弹窗按钮，不能当片内领奖。"""
    t = normalize_text(label)
    return any(m in t for m in OFFER_BUTTON_MARKERS)


def text_match(recognized, target):
    a = normalize_text(recognized)
    b = normalize_text(target)
    if not a:
        return False
    # 「领取成功」必须够像结束态，避免和「可领取奖励」等模糊串台
    if b == "领取成功":
        if "奖励" in a and "成功" not in a:
            return False
        if "领取成功" in a or a == "领取成功":
            return True
        return "领取" in a and "成功" in a
    # 「领取奖励」：排除倒计时、新人奖励；不做模糊匹配
    if b == "领取奖励":
        if is_offer_button_label(a):
            return True  # 仍可点，但主循环按弹窗处理
        if "秒后" in a or "后可领取" in a or COUNTDOWN_RE.search(recognized or ""):
            return False
        if a == "领取奖励" or a.startswith("领取奖励"):
            return True
        if "领取奖励" in a and "新人" not in a:
            return True
        return False
    if a == b or b in a:
        return True
    if len(a) >= 3 and a in b:
        return True
    if not FUZZY:
        return False
    hit = sum(1 for ch in b if ch in a)
    return hit >= max(2, len(b) - 1)


def in_roi(cx, cy, sw, sh, target):
    roi = TARGET_ROI.get(target, {"x": (0.0, 1.0), "y": (0.0, 1.0)})
    (x0, x1), (y0, y1) = roi["x"], roi["y"]
    return x0 * sw <= cx <= x1 * sw and y0 * sh <= cy <= y1 * sh


def ocr_available():
    try:
        import cv2  # noqa: F401
        import numpy  # noqa: F401
        from rapidocr_onnxruntime import RapidOCR  # noqa: F401
        return True
    except Exception:
        return False


def get_ocr():
    global ocr_engine
    if ocr_engine is None:
        from rapidocr_onnxruntime import RapidOCR
        ocr_engine = RapidOCR()
    return ocr_engine


def screenshot():
    import cv2
    import numpy as np

    data = adb(["exec-out", "screencap", "-p"], binary=True, timeout=10)
    if not data:
        return None
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is not None:
        h, w = img.shape[:2]
        set_screen_size(w, h)
    return img


def _ocr_image(img, y_offset=0, x_scale=1.0, y_scale=1.0):
    """对单张图跑 OCR，坐标还原到原图像素。"""
    import numpy as np

    result, _ = get_ocr()(img, use_cls=False)
    if not result:
        return []
    items = []
    for row in result:
        if not row or len(row) < 3:
            continue
        box, text, score = row[0], row[1], float(row[2])
        if score < OCR_SCORE:
            continue
        pts = np.array(box, dtype=np.float32)
        cx = float(pts[:, 0].mean()) * x_scale
        cy = float(pts[:, 1].mean()) * y_scale + y_offset
        x1 = int(round(float(pts[:, 0].min()) * x_scale))
        x2 = int(round(float(pts[:, 0].max()) * x_scale))
        y1 = int(round(float(pts[:, 1].min()) * y_scale + y_offset))
        y2 = int(round(float(pts[:, 1].max()) * y_scale + y_offset))
        items.append((str(text), int(round(cx)), int(round(cy)), x1, y1, x2, y2))
    return items


def ocr_nodes(screen, bands=None):
    """
    OCR 识别。默认只扫 OCR_BANDS（顶栏+中部），显著缩短等待。
    bands=None 用配置；bands=[] 或 'full' 扫全屏。
    """
    import cv2

    h, w = screen.shape[:2]
    use_bands = OCR_BANDS if bands is None else bands
    if use_bands == "full" or use_bands == []:
        use_bands = None

    if not use_bands:
        scale = 1.0
        img = screen
        if w > OCR_MAX_WIDTH:
            scale = OCR_MAX_WIDTH / float(w)
            img = cv2.resize(
                screen,
                (int(w * scale), int(h * scale)),
                interpolation=cv2.INTER_AREA,
            )
        inv = 1.0 / scale
        return _ocr_image(img, y_offset=0, x_scale=inv, y_scale=inv)

    items = []
    for y0r, y1r in use_bands:
        y0 = max(0, int(h * y0r))
        y1 = min(h, int(h * y1r))
        if y1 - y0 < 8:
            continue
        crop = screen[y0:y1, :]
        ch, cw = crop.shape[:2]
        scale = 1.0
        img = crop
        if cw > OCR_MAX_WIDTH:
            scale = OCR_MAX_WIDTH / float(cw)
            img = cv2.resize(
                crop,
                (int(cw * scale), int(ch * scale)),
                interpolation=cv2.INTER_AREA,
            )
        inv = 1.0 / scale
        items.extend(_ocr_image(img, y_offset=y0, x_scale=inv, y_scale=inv))
    return items


def dump_nodes(timeout=20):
    adb(["shell", "rm", "-f", DUMP_PATH], timeout=timeout)
    adb(["shell", "uiautomator", "dump", "--compressed", DUMP_PATH], timeout=timeout)
    xml = adb(["shell", "cat", DUMP_PATH], timeout=timeout)
    if not xml or "<hierarchy" not in xml:
        return None
    xml = xml[xml.find("<hierarchy") :]
    end = xml.rfind(">")
    if end > 0:
        xml = xml[: end + 1]
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return None

    nodes = []
    for n in root.iter("node"):
        label = (n.get("text") or "").strip() or (n.get("content-desc") or "").strip()
        if not label:
            continue
        m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", n.get("bounds") or "")
        if not m:
            continue
        x1, y1, x2, y2 = map(int, m.groups())
        nodes.append((label, (x1 + x2) // 2, (y1 + y2) // 2, x1, y1, x2, y2))
    return nodes


def uia_available():
    global uia_ok
    if uia_ok is not None:
        return uia_ok
    if USE_UIAUTOMATOR is False:
        uia_ok = False
    elif USE_UIAUTOMATOR is True:
        uia_ok = True
    else:
        print("· 探测 uiautomator …")
        t = time.time()
        uia_ok = dump_nodes(timeout=UIA_TIMEOUT) is not None
        print(
            f"  {'✅ 可用' if uia_ok else '❌ 不可用，改用 OCR'}"
            f"（{time.time() - t:.1f}s）"
        )
    return uia_ok


def save_debug(screen, x, y, target, label):
    if not SAVE_CLICK_DEBUG or screen is None:
        return
    try:
        import cv2

        os.makedirs(DEBUG_DIR, exist_ok=True)
        vis = screen.copy()
        cv2.drawMarker(vis, (x, y), (0, 0, 255), cv2.MARKER_CROSS, 60, 3)
        cv2.circle(vis, (x, y), 28, (0, 0, 255), 3)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe = re.sub(r"[^\w\u4e00-\u9fff]+", "_", target)
        cv2.imwrite(
            os.path.join(DEBUG_DIR, f"{ts}_{click_seq:04d}_{safe}_{x}_{y}.png"),
            vis,
        )
    except Exception:
        pass


def record_stat(target):
    if target in stats:
        stats[target] += 1
    elif target in SKIP_TARGETS:
        stats["跳过"] += 1
    else:
        stats["其他"] += 1


def format_stats():
    return (
        f"领奖 {stats['领取奖励']} 次 | "
        f"关广告(领取成功) {stats['领取成功']} 次 | "
        f"继续观看 {stats['继续观看']} | "
        f"跳过 {stats['跳过']} | "
        f"总点击 {click_seq}"
    )


def print_stats(prefix="📊"):
    line = f"{prefix} {format_stats()}"
    print(line)
    try:
        with open(STATS_LOG, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {format_stats()}\n")
    except Exception:
        pass


def do_click(x, y, target, label, source, screen=None):
    global click_seq
    now = time.time()
    if (
        target == last_click["target"]
        and abs(x - last_click["x"]) < 20
        and abs(y - last_click["y"]) < 20
        and now - last_click["ts"] < 3.0
    ):
        return False

    click_seq += 1
    last_click.update(target=target, x=x, y=y, ts=now)
    record_stat(target)
    print(
        f"  >>> 点击 #{click_seq} [{datetime.now():%H:%M:%S}] "
        f"{target} <- 「{label}」 @({x},{y}) via {source}"
    )
    if target == "领取奖励":
        print(f"  ✅ 本轮已领取奖励：第 {stats['领取奖励']} 次")
    print_stats()
    adb(["shell", "input", "tap", str(x), str(y)])
    save_debug(screen, x, y, target, label)
    return True


LIVE_ENTER_RE = re.compile(r"\d+\s*[秒sSｓＳ]\s*后")


def try_cancel_live_enter(nodes, source):
    if not nodes:
        return False

    def is_countdown(lbl):
        return bool(LIVE_ENTER_RE.search(lbl)) and ("进入直播间" in lbl)

    if not any(is_countdown(n[0]) for n in nodes):
        return False

    for n in nodes:
        if normalize_text(n[0]) == "取消":
            print(f"  >>> 拦截「进入直播间」，点取消 <- 「{n[0]}」 @({n[1]},{n[2]})")
            do_click(n[1], n[2], "取消", n[0], source)
            return True

    for n in nodes:
        lbl = normalize_text(n[0])
        if "取消" in lbl and len(lbl) <= 12:
            x1, x2 = n[3], n[5]
            tx = int(x2 - (x2 - x1) * 0.12)
            print(f"  >>> 拦截「进入直播间」，点取消(合并段右侧) <- 「{n[0]}」 @({tx},{n[2]})")
            do_click(tx, n[2], "取消", n[0], source)
            return True

    return False


def is_avoid_label(label):
    """避免点到「坚持退出」等放弃按钮。"""
    t = normalize_text(label)
    return any(a in t for a in AVOID_TARGETS)


def has_text(nodes, target):
    return any(text_match(n[0], target) for n in nodes)


def has_countdown(nodes):
    """顶栏仍在「xx秒后可领取」时，说明广告未结束，不能点 ×。"""
    for n in nodes:
        if COUNTDOWN_RE.search(n[0] or ""):
            return True
        # OCR 常把整段拆成「25秒后可领取奖励」
        t = normalize_text(n[0])
        if "秒后" in t or "后可领取" in t:
            return True
    return False


def is_offer_popup(nodes):
    """关闭后的「再看N个视频 / 领取新人奖励」弹窗。"""
    for n in nodes:
        t = normalize_text(n[0])
        if any(m in t for m in OFFER_MARKERS):
            return True
        if is_offer_button_label(n[0]):
            return True
    return False


def close_xy_from_claim(node, sw, sh, stuck=0):
    """
    「领取成功」与 × 常在同一胶囊内：点文字偏右，不要飞出胶囊外。
    stuck 时再略向右探，最后才打右上角。
    """
    _label, _cx, cy, x1, y1, x2, y2 = node
    mid_y = (y1 + y2) // 2 if y2 > y1 else cy
    # 胶囊内偏右（靠近 ×），避免点到文字无响应区
    tx = int(x1 + (x2 - x1) * 0.88)
    if stuck >= 1:
        tx = min(x2 + max(18, int((x2 - x1) * 0.2)), int(sw * 0.97))
    if stuck >= CLOSE_STUCK_LIMIT:
        tx = int(sw * 0.96)
        mid_y = max(int(sh * 0.035), mid_y)
    tx = min(max(tx, int(sw * 0.70)), int(sw * 0.98))
    ty = min(max(mid_y, int(sh * 0.02)), int(sh * 0.12))
    return tx, ty


def top_right_close_xy(sw, sh):
    return int(sw * 0.96), int(sh * 0.04)


def arm_close_guard(sec=None):
    """关广告后进入冷却，防止误关下一支。"""
    global close_guard_until, close_stuck
    close_guard_until = time.time() + (CLOSE_GUARD_SEC if sec is None else sec)
    close_stuck = 0


def in_close_guard():
    return time.time() < close_guard_until


def click_close_button(x, y, label, source, screen=None):
    """点击关闭并加上 close guard。"""
    if in_close_guard():
        return False
    if do_click(x, y, "领取成功", label, source, screen):
        arm_close_guard()
        return True
    return False


def fast_close_after_claim(screen=None):
    """
    领取奖励后尽快关结束页。
    必须先 OCR 确认已出现「领取成功」且无倒计时，禁止盲点右上角
    （否则会误关下一支广告，弹出「继续观看」）。
    """
    if not CLAIM_FAST_CLOSE or in_close_guard():
        return False
    time.sleep(CLAIM_FAST_CLOSE_DELAY)
    for attempt in range(3):
        shot = screenshot()
        if shot is None:
            time.sleep(0.35)
            continue
        nodes = ocr_nodes(shot)
        if not nodes:
            time.sleep(0.35)
            continue
        # 弹窗已出：交给 followup，不算快关失败
        if is_offer_popup(nodes) and (
            has_text(nodes, "领取奖励") or has_text(nodes, "继续观看")
        ):
            print("  >>> 领奖后已是弹窗，跳过盲关")
            return True
        if has_countdown(nodes):
            print("  >>> 领奖后仍在倒计时，暂不快关")
            time.sleep(0.4)
            continue
        if not has_text(nodes, "领取成功"):
            time.sleep(0.35)
            continue
        sw, sh = screen_size()
        for node in nodes:
            if text_match(node[0], "领取成功") and in_roi(
                node[1], node[2], sw, sh, "领取成功"
            ):
                x, y = close_xy_from_claim(node, sw, sh, 0)
                print(f"  >>> 领奖后快关（确认领取成功）@({x},{y})")
                return click_close_button(x, y, "领奖后快关", "fast", shot)
        x, y = top_right_close_xy(sw, sh)
        print(f"  >>> 领奖后快关（右上角）@({x},{y})")
        return click_close_button(x, y, "领奖后快关", "fast", shot)
    print("  >>> 领奖后未确认到领取成功，放弃快关")
    return False


def try_close_end_page(nodes, source, screen=None):
    """
    广告已结束但仍停在下载/商店引导页：必须已有「领取成功」，
    再配合「前往手机应用商店」等，点胶囊内关闭（绝不点商店按钮）。
    """
    global close_stuck
    if not nodes or in_close_guard() or has_countdown(nodes):
        return None
    if not has_text(nodes, "领取成功"):
        return None
    has_store = has_text(nodes, "前往手机应用商店")
    has_hint = has_store or any(has_text(nodes, hint) for hint in END_PAGE_HINTS)
    if not has_hint and close_stuck == 0:
        return None
    if any(has_text(nodes, t) for t in REWARD_TARGETS):
        return None

    sw, sh = screen_size()
    for node in nodes:
        if text_match(node[0], "领取成功") and in_roi(
            node[1], node[2], sw, sh, "领取成功"
        ):
            x, y = close_xy_from_claim(node, sw, sh, close_stuck)
            print(
                f"  >>> 结束页关广告（胶囊偏右）"
                f" stuck={close_stuck} @({x},{y})"
            )
            if click_close_button(x, y, node[0], source, screen):
                return "领取成功"
            close_stuck += 1
            return None

    x, y = top_right_close_xy(sw, sh)
    print(f"  >>> 结束页关广告（右上角兜底） stuck={close_stuck} @({x},{y})")
    if click_close_button(x, y, "右上角×", source, screen):
        return "领取成功"
    close_stuck += 1
    return None


def resolve_click_xy(target, node, sw, sh):
    """部分目标不能点文字中心，需偏移到真实可点区域。"""
    if target == "领取成功":
        return close_xy_from_claim(node, sw, sh, close_stuck)
    return node[1], node[2]


def match_and_click(nodes, source, screen=None):
    global close_stuck
    if not nodes:
        return None
    if try_cancel_live_enter(nodes, source):
        return "取消"
    hit = try_close_end_page(nodes, source, screen)
    if hit:
        return hit

    sw, sh = screen_size()
    counting = has_countdown(nodes)
    offer = is_offer_popup(nodes)
    # 倒计时未结束 / 关闭冷却期：禁止点关闭
    close_ok = (not in_close_guard()) and (not counting)
    close_targets = CLOSE_TARGETS if close_ok else []
    targets = REWARD_TARGETS + close_targets + (SKIP_TARGETS if ENABLE_SKIP else [])

    for target in targets:
        cands = []
        for node in nodes:
            label, cx, cy = node[0], node[1], node[2]
            if is_avoid_label(label):
                continue
            if not text_match(label, target):
                continue
            if not in_roi(cx, cy, sw, sh, target):
                continue
            cands.append(node)
        if not cands:
            continue

        if target in CENTER_TARGETS:
            midx, midy = sw * 0.5, sh * 0.5
            cands.sort(key=lambda c: (c[1] - midx) ** 2 + (c[2] - midy) ** 2)
        else:
            cands.sort(key=lambda c: (-c[1], c[2]))

        node = cands[0]
        label = node[0]
        cx, cy = resolve_click_xy(target, node, sw, sh)
        if target == "领取成功":
            if click_close_button(cx, cy, label, source, screen):
                return target
            close_stuck += 1
            return None
        if do_click(cx, cy, target, label, source, screen):
            if target in REWARD_TARGETS:
                close_stuck = 0
                # 弹窗/新人奖励：禁止领奖后快关（否则会误关下一支广告）
                if target == "领取奖励" and (
                    offer or is_offer_button_label(label)
                ):
                    return "领取奖励:弹窗"
            return target
        return None

    # 仍停在领取成功（无倒计时）且冷却已过
    if (
        close_ok
        and has_text(nodes, "领取成功")
        and not any(has_text(nodes, t) for t in REWARD_TARGETS)
    ):
        close_stuck += 1
        for node in nodes:
            if text_match(node[0], "领取成功") and in_roi(
                node[1], node[2], sw, sh, "领取成功"
            ):
                x, y = close_xy_from_claim(node, sw, sh, close_stuck)
                print(
                    f"  >>> 领取成功残留，再关一次 stuck={close_stuck} @({x},{y})"
                )
                if click_close_button(x, y, node[0], source, screen):
                    return "领取成功"
                break

    return None


def quick_followup_after_close(screen=None):
    """关广告后立刻点「再看N个 / 领取奖励」弹窗，少等一轮 OCR。"""
    if not AFTER_CLOSE_QUICK_SCAN:
        return False
    for attempt in range(2):
        time.sleep(AFTER_CLOSE_DELAY if attempt == 0 else 0.45)
        shot = screenshot()
        if shot is None:
            continue
        nodes = ocr_nodes(shot)
        if not nodes:
            continue
        if not (
            is_offer_popup(nodes)
            or has_text(nodes, "领取奖励")
            or has_text(nodes, "继续观看")
        ):
            continue
        print(f"  >>> 关闭后快扫弹窗 (#{attempt + 1})")
        hit = match_and_click(nodes, "quick", shot)
        if hit:
            return True
    return False


def get_music_volume():
    out = adb(["shell", "cmd", "media_session", "volume", "--stream", "3", "--get"]) or ""
    m = re.search(r"volume is (\d+)", out)
    return int(m.group(1)) if m else None


def toggle_mute():
    adb(["shell", "input", "keyevent", "164"])


def mute_on_start():
    global muted
    if not MUTE_ON_START:
        return
    v = get_music_volume()
    if v is None:
        print("⚠️  读不到媒体音量，跳过自动静音")
        return
    if v == 0:
        print("🔇 当前已是静音，跳过")
        return
    toggle_mute()
    time.sleep(0.3)
    if get_music_volume() == 0:
        muted = True
        print(f"🔇 已静音（原音量 {v}，退出时恢复）")
    else:
        print("⚠️  静音未生效，继续运行")


def unmute():
    global muted
    if not muted:
        return
    if get_music_volume() == 0:
        toggle_mute()
    muted = False
    print("🔊 已恢复音量")


def main():
    global uia_fails

    use_ocr = ocr_available()
    use_uia = uia_available()
    sw, sh = screen_size()
    adb_path = resolve_adb()

    print("🚀 汽水音乐自动看广告脚本启动")
    print(f"   ADB: {adb_path}")
    print(f"   缓存目录: {CACHE_DIR}")
    print(f"   逻辑分辨率: {sw}x{sh}")
    print(
        f"   主通道: {'OCR' if use_ocr else '（OCR 不可用）'}   "
        f"uiautomator: {'开' if use_uia else '关'}"
    )
    print(f"   领奖目标: {REWARD_TARGETS}")
    print(f"   跳过目标: {SKIP_TARGETS if ENABLE_SKIP else '已禁用'}")
    print("   统计说明: 以「领取奖励」点击次数判断领了几次")
    print(f"   统计日志: {STATS_LOG}")
    print("   停止请按 Ctrl + C")
    print("-" * 50)

    if not use_ocr and not use_uia:
        print("❌ 没有可用通道：请先运行 安装环境.bat")
        return

    devices = adb(["devices"]) or ""
    if "device" not in devices.replace("List of devices attached", ""):
        print("❌ 未检测到已授权的 Android 设备，请开启 USB 调试后重试")
        print(devices)
        return

    mute_on_start()
    idle = 0
    try:
        while True:
            hit = None
            screen = None
            nodes = None

            if use_ocr:
                screen = screenshot()
                if screen is not None:
                    nodes = ocr_nodes(screen)
                    hit = match_and_click(nodes, "ocr", screen)

            if not hit and use_uia:
                nodes = dump_nodes(timeout=UIA_TIMEOUT)
                if nodes is None:
                    uia_fails += 1
                    if uia_fails >= UIA_MAX_FAIL:
                        print(f"⚠️  uiautomator 连续失败 {uia_fails} 次，本次会话关闭")
                        use_uia = False
                else:
                    uia_fails = 0
                    hit = match_and_click(nodes, "uia")

            if hit:
                idle = 0
                # 片内领奖 → 快关结束页 → 再接下一个「领取奖励」弹窗
                if hit == "领取奖励":
                    if fast_close_after_claim(screen):
                        quick_followup_after_close(screen)
                elif hit == "领取成功":
                    quick_followup_after_close(screen)
                elif hit not in NO_COOLDOWN_TARGETS and hit != "领取奖励:弹窗":
                    time.sleep(CLICK_COOLDOWN)
                continue

            idle += 1
            if idle % 5 == 0:
                tip = ""
                if nodes:
                    for n in nodes:
                        if "秒后" in (n[0] or "") or COUNTDOWN_RE.search(n[0] or ""):
                            tip = f" | 广告播放中：{n[0]}"
                            break
                print(
                    f"· 等待中…（{idle} 轮，未发现可点按钮）{tip} | {format_stats()}"
                )
            time.sleep(POLL_INTERVAL)

    except KeyboardInterrupt:
        print("\n已停止")
    finally:
        print("-" * 50)
        print_stats(prefix="📈 本次汇总")
        unmute()


if __name__ == "__main__":
    main()
