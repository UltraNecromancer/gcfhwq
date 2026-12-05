# free signals: https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""深色主题配色与 ttk 样式（行情软件风格，红涨绿跌）"""
import tkinter as tk
from tkinter import ttk

C = {
    "bg":     "#0f1319",   # 窗口背景
    "panel":  "#161c24",   # 面板背景
    "card":   "#1d242f",   # 卡片/表头
    "entry":  "#0c1016",   # 输入框/表格
    "fg":     "#d9e1ec",   # 主文字
    "dim":    "#7f8ca0",   # 次要文字
    "accent": "#f0b90b",   # 强调金色
    "up":     "#ff5252",   # 涨·红
    "down":   "#2edb9a",   # 跌·绿
    "grid":   "#28303d",   # 图表网格
    "select": "#31405a",   # 选中背景
    "border": "#2a3542",   # 边框
    "chart":  "#11161d",   # 图表背景
}

FONT = ("Microsoft YaHei", 10)
FONT_S = ("Microsoft YaHei", 9)
FONT_B = ("Microsoft YaHei", 11, "bold")
FONT_T = ("Microsoft YaHei", 15, "bold")


def setup_style(root):
    root.configure(bg=C["bg"])
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(".", background=C["panel"], foreground=C["fg"],
                    fieldbackground=C["entry"], bordercolor=C["border"],
                    lightcolor=C["panel"], darkcolor=C["panel"], font=FONT,
                    troughcolor=C["entry"], focuscolor=C["accent"])
    style.configure("TFrame", background=C["panel"])
    style.configure("Card.TFrame", background=C["card"])
    style.configure("TLabel", background=C["panel"], foreground=C["fg"])
    style.configure("Card.TLabel", background=C["card"], foreground=C["fg"])
    style.configure("Dim.TLabel", background=C["panel"], foreground=C["dim"], font=FONT_S)
    style.configure("Title.TLabel", background=C["panel"], foreground=C["accent"], font=FONT_T)
    style.configure("H2.TLabel", background=C["panel"], foreground=C["fg"], font=FONT_B)

    # 按钮
    style.configure("TButton", background=C["card"], foreground=C["fg"],
                    padding=(12, 5), bordercolor=C["border"])
    style.map("TButton",
              background=[("pressed", C["select"]), ("active", C["select"])],
              foreground=[("disabled", C["dim"])])
    style.configure("Accent.TButton", background=C["accent"], foreground="#10131a", font=FONT_B)
    style.map("Accent.TButton",
              background=[("pressed", "#d9a406"), ("active", "#ffd34d"), ("disabled", C["card"])],
              foreground=[("disabled", C["dim"])])

    # 输入框 / 下拉框
    style.configure("TEntry", fieldbackground=C["entry"], foreground=C["fg"],
                    insertcolor=C["fg"], bordercolor=C["border"],
                    lightcolor=C["entry"], darkcolor=C["entry"])
    style.configure("TCombobox", fieldbackground=C["entry"], background=C["card"],
                    foreground=C["fg"], arrowcolor=C["fg"], bordercolor=C["border"],
                    lightcolor=C["entry"], darkcolor=C["entry"])
    style.map("TCombobox", fieldbackground=[("readonly", C["entry"])],
              foreground=[("readonly", C["fg"])])
    root.option_add("*TCombobox*Listbox.background", C["entry"])
    root.option_add("*TCombobox*Listbox.foreground", C["fg"])
    root.option_add("*TCombobox*Listbox.selectBackground", C["select"])
    root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
    root.option_add("*TCombobox*Listbox.font", FONT)

    # 复选框
    style.configure("TCheckbutton", background=C["panel"], foreground=C["fg"],
                    focuscolor=C["panel"])
    style.map("TCheckbutton", background=[("active", C["panel"])])

    # 标签页
    style.configure("TNotebook", background=C["bg"], borderwidth=0, tabmargins=(6, 4, 6, 0))
    style.configure("TNotebook.Tab", background=C["panel"], foreground=C["dim"],
                    padding=(28, 9), font=FONT_B, bordercolor=C["bg"])
    style.map("TNotebook.Tab", background=[("selected", C["card"])],
              foreground=[("selected", C["accent"])])

    # 表格
    style.configure("Treeview", background=C["entry"], fieldbackground=C["entry"],
                    foreground=C["fg"], rowheight=26, font=FONT_S, bordercolor=C["border"])
    style.configure("Treeview.Heading", background=C["card"], foreground=C["dim"],
                    font=FONT_S, bordercolor=C["border"], relief="flat")
    style.map("Treeview", background=[("selected", C["select"])],
              foreground=[("selected", C["fg"])])

    # 滚动条
    for orient in ("Vertical", "Horizontal"):
        style.configure(f"{orient}.TScrollbar", background=C["card"], troughcolor=C["bg"],
                        bordercolor=C["bg"], arrowcolor=C["dim"])
        style.map(f"{orient}.TScrollbar", background=[("active", C["select"])])


def tree_tags(tree):
    """表格涨跌配色 tag：红涨绿跌"""
    tree.tag_configure("up", foreground=C["up"])
    tree.tag_configure("down", foreground=C["down"])
    tree.tag_configure("dim", foreground=C["dim"])
