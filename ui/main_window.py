# 📡 free trading signals — daily picks: https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""青山数股 主窗口（v2: 实时涨跌分析）"""
import os
import tkinter as tk
from tkinter import ttk

import app
from app.config import APP_NAME, RESOURCE_DIR
from .analysis_page import AnalysisPage
from .market_page import MarketPage
from .tasks import TaskRunner
from .theme import C, setup_style
from .watch_page import WatchPage


def main():
    root = tk.Tk()
    root.title(f"{APP_NAME} v{app.VERSION} · 股票实时涨跌分析系统")
    root.geometry("1400x900")
    root.minsize(1200, 780)
    setup_style(root)

    icon = os.path.join(RESOURCE_DIR, "assets", "qingshan.ico")
    if os.path.exists(icon):
        try:
            root.iconbitmap(icon)   # 标题栏 + 任务栏图标
        except tk.TclError:
            pass

    # 顶栏
    top = tk.Frame(root, bg=C["bg"])
    top.pack(fill="x")
    tk.Label(top, text="青山数股", font=("Microsoft YaHei", 18, "bold"),
             bg=C["bg"], fg=C["accent"]).pack(side="left", padx=(16, 6), pady=9)
    tk.Label(top, text=f"v{app.VERSION}  ·  实时行情 · 涨跌分析 · 多空评分",
             font=("Microsoft YaHei", 10), bg=C["bg"], fg=C["dim"]).pack(side="left", pady=9)
    tk.Label(top, text="分析结果由技术指标自动生成 · 仅供学习参考 · 不构成投资建议",
             font=("Microsoft YaHei", 9), bg=C["bg"], fg=C["dim"]).pack(side="right", padx=16)

    runner = TaskRunner(root)
    nb = ttk.Notebook(root)
    nb.pack(fill="both", expand=True, padx=8, pady=(2, 4))

    analysis_page = AnalysisPage(nb, runner)
    watch_page = WatchPage(nb, runner, on_open=lambda code: _open_analysis(nb, analysis_page, code))
    market_page = MarketPage(nb, runner)
    nb.add(analysis_page, text=" 实时分析 ")
    nb.add(watch_page, text=" 自选监控 ")
    nb.add(market_page, text=" 行情 ")

    bar = tk.Label(root, text="数据源: 东方财富公开行情接口  |  "
                             "本软件不提供交易功能，分析结果仅供学习研究，不构成任何投资建议",
                   font=("Microsoft YaHei", 9), bg=C["bg"], fg=C["dim"], anchor="w")
    bar.pack(fill="x", side="bottom")

    # 启动时置于前台
    root.update_idletasks()
    root.lift()
    root.focus_force()
    root.attributes("-topmost", True)
    root.after(300, lambda: root.attributes("-topmost", False))

    root.mainloop()


def _open_analysis(nb, analysis_page, code):
    analysis_page.load(code)
    nb.select(analysis_page)


if __name__ == "__main__":
    main()
