#!/usr/bin/env python3
"""VideoTransfer 启动入口。"""
from __future__ import annotations

import argparse
import contextlib
import os
import sys
import traceback
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))


def _write_log(message: str) -> None:
    try:
        from app.log import log
    except Exception:  # noqa: BLE001, S110 - 日志本身失败时退回写文件
        pass
    else:
        log(message)
        return
    try:
        with open(APP_DIR / "startup-error.log", "a", encoding="utf-8") as handle:
            handle.write(message + "\n")
    except OSError:
        pass


def _fatal(message: str) -> None:
    """没有控制台时（pythonw）也能把错误显示出来。"""
    _write_log(message)
    if sys.stderr is not None:
        print(message, file=sys.stderr)
    if os.name == "nt":
        with contextlib.suppress(Exception):
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                None, message, "VideoTransfer 启动失败", 0x10)


try:
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
except Exception as exc:  # noqa: BLE001 - 启动阶段必须兜底
    _fatal(
        "无法加载 PySide6，程序无法启动。\n\n"
        "请双击项目里的 run.bat 自动安装依赖，或手动执行：\n"
        "    .venv\\Scripts\\python.exe -m pip install -r requirements.txt\n\n"
        "如果提示 DLL load failed，请安装 Microsoft Visual C++ 运行库：\n"
        "    https://aka.ms/vs/17/release/vc_redist.x64.exe\n\n"
        f"错误信息：{exc}"
    )
    raise SystemExit(1)

from app import theme
from app.config import Config


def main() -> int:
    parser = argparse.ArgumentParser(description="VideoTransfer · FFmpeg 转码工作台")
    parser.add_argument("--profile", default="", help="启动时选中的输出流程")
    parser.add_argument("--quick", action="store_true",
                        help="快捷模式：只有一个视频时自动开始转码")
    parser.add_argument("--smoke-test", action="store_true", help=argparse.SUPPRESS)
    args, _ = parser.parse_known_args()

    if args.smoke_test:
        # 打包后的自检：离屏启动，1.2 秒后自动关闭
        os.environ["QT_QPA_PLATFORM"] = "offscreen"

    if os.name == "nt":
        with contextlib.suppress(Exception):
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("VideoTransfer.App")

    config = Config()
    theme.set_palette(config.data.get("theme", "light"))

    app = QApplication([sys.argv[0]])
    app.setApplicationName("VideoTransfer")
    app.setApplicationDisplayName("VideoTransfer")
    app.setOrganizationName("VideoTransfer")
    app.setWindowIcon(theme.app_icon())
    theme.apply_theme(app)

    if args.quick and not args.smoke_test:
        if not args.profile:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.critical(None, "VideoTransfer", "快捷模式需要指定流程名称。")
            return 2
        from app.quick import run_quick
        return run_quick(config, args.profile)

    from app.main_window import MainWindow
    window = MainWindow(config, initial_profile=args.profile)
    window.show()
    if args.smoke_test:
        QTimer.singleShot(1200, window.close)
        code = app.exec()
        if sys.stdout is not None:
            print("SMOKE_OK")
        return code
    return app.exec()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except BaseException:  # noqa: BLE001 - 最后一道防线，写日志并弹窗
        _fatal("VideoTransfer 运行时出现异常：\n\n" + traceback.format_exc())
        raise SystemExit(1) from None
