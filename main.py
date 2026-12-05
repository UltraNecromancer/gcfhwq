# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""青山数股 启动入口：python main.py"""
import ctypes
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:  # Windows 高分屏适配
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

from ui.main_window import main

if __name__ == "__main__":
    main()
