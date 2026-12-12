# 汽水音乐自动看广告

参考 [cvabm/qishui](https://github.com/cvabm/qishui)：ADB 截图 + RapidOCR 识别按钮，自动点击「领取奖励 / 领取成功 / 跳过」等。

纯 UI 自动化，不改 App、不伪造观看进度。

## 目录说明

| 路径 | 用途 |
|------|------|
| `.venv/` | 本地 Python 虚拟环境 |
| `cache/` | pip / 临时文件 / OCR 相关缓存 |
| `platform-tools/` | 本地 ADB |
| `debug_clicks/` | 命中点击时的标注截图 |
| `qishui_auto.py` | 主脚本 |

## 使用

1. 手机开启 **USB 调试**，用数据线连接电脑；小米/vivo 需允许「模拟点击」
2. 首次双击 `安装环境.bat`（已装好可跳过）
3. 打开汽水音乐 → 进入看广告领时长页面，保持亮屏
4. 双击 `启动.bat`
5. 停止：窗口里 `Ctrl + C`

## 配置

编辑 `qishui_auto.py` 顶部：

- `ENABLE_SKIP`：是否点「跳过」（提前跳过可能拿不到奖励）
- `REWARD_TARGETS` / `CLOSE_TARGETS` / `SKIP_TARGETS`：按钮文案
- `TARGET_ROI`：允许点击的屏幕区域（防误点）

## 注意

仅供个人学习与效率用途，请遵守汽水音乐用户协议；账号风控风险自负。
