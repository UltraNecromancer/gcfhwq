# -*- coding: utf-8 -*-
"""matplotlib 图表组件（K线+成交量 / 折线），深色主题、中文字体适配"""
import matplotlib

matplotlib.use("TkAgg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

from .theme import C

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False


def _style_ax(ax):
    ax.set_facecolor(C["chart"])
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["bottom"].set_color(C["border"])
    ax.spines["left"].set_color(C["border"])
    ax.tick_params(colors=C["dim"], labelsize=8)
    ax.grid(True, color=C["grid"], linewidth=0.5, alpha=0.7)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v:,.0f}"))


def _rolling_mean(vals, n):
    out = [None] * len(vals)
    s = 0.0
    for i, v in enumerate(vals):
        s += v
        if i >= n:
            s -= vals[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def _set_xdates(ax, dates, n):
    step = max(1, n // 8)
    ticks = list(range(0, n, step))
    ax.set_xticks(ticks)
    ax.set_xticklabels([dates[i] for i in ticks], fontsize=7)


class CandleChart:
    """K 线 + 成交量图（含 MA5/MA20 与买卖点标记），可实时刷新"""

    def __init__(self, parent, height=5.0):
        self.fig = Figure(figsize=(7.8, height), dpi=96)
        self.fig.patch.set_facecolor(C["chart"])
        self.ax = self.fig.add_axes([0.055, 0.24, 0.90, 0.70])
        self.axv = self.fig.add_axes([0.055, 0.03, 0.90, 0.17])
        self.canvas = FigureCanvasTkAgg(self.fig, master=parent)
        w = self.canvas.get_tk_widget()
        w.configure(highlightthickness=0, borderwidth=0)
        w.pack(fill="both", expand=True)
        self.draw_kline([], [], [], [], [], [])

    def draw_kline(self, dates, open_, high, low, close, volume,
                   title="", marks=None, last_n=160):
        marks = marks or []
        n_all = len(dates)
        if last_n and n_all > last_n:   # 只画最近 last_n 根
            s = n_all - last_n
            dates = dates[s:]
            open_, high, low = open_[s:], high[s:], low[s:]
            close, volume = close[s:], volume[s:]
        self.ax.clear()
        self.axv.clear()
        _style_ax(self.ax)
        _style_ax(self.axv)
        n = len(dates)
        self.axv.yaxis.set_major_formatter(FuncFormatter(lambda v, p: ""))
        if n == 0:
            self.ax.text(0.5, 0.5, "暂无数据", ha="center", va="center",
                         color=C["dim"], fontsize=12, transform=self.ax.transAxes)
            self.ax.set_xticks([])
            self.ax.set_yticks([])
            self.axv.set_xticks([])
            self.axv.set_yticks([])
            self.canvas.draw_idle()
            return

        x = list(range(n))
        colors = [C["up"] if close[i] >= open_[i] else C["down"] for i in range(n)]

        # 影线 + 实体（红涨绿跌）
        self.ax.vlines(x, low, high, color=colors, linewidth=0.8, zorder=2)
        for i in range(n):
            o, c = open_[i], close[i]
            top, bot = max(o, c), min(o, c)
            if top - bot < 1e-9:
                top += max(high[i], o, c) * 0.0004   # 十字星最小可见高度
            self.ax.add_patch(Rectangle((x[i] - 0.34, bot), 0.68, top - bot,
                                        facecolor=colors[i], edgecolor=colors[i],
                                        linewidth=0.6, zorder=3))

        # MA5 / MA20
        for period, col in ((5, "#f0b90b"), (20, "#58a6ff")):
            ma = _rolling_mean(close, period)
            self.ax.plot(x, ma, color=col, linewidth=0.9, alpha=0.85, label=f"MA{period}")
        if n >= 5:
            self.ax.legend(loc="upper left", fontsize=8, frameon=False,
                           labelcolor=C["dim"])

        # 买卖点标记：买入▲红 卖出▼绿
        idx_map = {}
        for i, d in enumerate(dates):
            idx_map[str(d)] = i
        shown = set()
        for t, side in marks:
            i = idx_map.get(str(t))
            if i is None or (i, side) in shown:
                continue
            shown.add((i, side))
            if side == "BUY":
                self.ax.scatter(i, low[i] * 0.992, marker="^", s=48,
                                color=C["up"], edgecolors="none", zorder=5)
            else:
                self.ax.scatter(i, high[i] * 1.008, marker="v", s=48,
                                color=C["down"], edgecolors="none", zorder=5)

        self.ax.set_xlim(-1, n)
        pad = (max(high) - min(low)) * 0.07 + 1e-9
        self.ax.set_ylim(min(low) * 0.99 - pad, max(high) * 1.01 + pad)
        self.ax.set_title(title, color=C["fg"], fontsize=10, loc="left", pad=6)
        _set_xdates(self.ax, dates, n)

        # 成交量副图
        self.axv.bar(x, volume, color=colors, width=0.68, alpha=0.55)
        self.axv.set_xlim(-1, n)
        _set_xdates(self.axv, dates, n)
        self.canvas.draw_idle()


class LineChart:
    """折线图（资金曲线等）"""

    def __init__(self, parent, height=4.2):
        self.fig = Figure(figsize=(7.8, height), dpi=96)
        self.fig.patch.set_facecolor(C["chart"])
        self.ax = self.fig.add_axes([0.075, 0.14, 0.88, 0.78])
        self.canvas = FigureCanvasTkAgg(self.fig, master=parent)
        w = self.canvas.get_tk_widget()
        w.configure(highlightthickness=0, borderwidth=0)
        w.pack(fill="both", expand=True)
        self.draw([], [], [])

    def draw(self, dates, series_list, labels, colors=None, title=""):
        self.ax.clear()
        _style_ax(self.ax)
        colors = colors or [C["accent"], "#58a6ff", C["dim"], C["up"]]
        n = len(dates)
        if n == 0:
            self.ax.text(0.5, 0.5, "暂无数据", ha="center", va="center",
                         color=C["dim"], fontsize=12, transform=self.ax.transAxes)
            self.ax.set_xticks([])
            self.ax.set_yticks([])
            self.canvas.draw_idle()
            return
        x = list(range(n))
        for i, s in enumerate(series_list):
            self.ax.plot(x, s, color=colors[i % len(colors)],
                         linewidth=1.3, label=labels[i])
        self.ax.legend(loc="upper left", fontsize=9, frameon=False, labelcolor=C["dim"])
        self.ax.set_xlim(0, max(n - 1, 1))
        self.ax.set_title(title, color=C["fg"], fontsize=10, loc="left", pad=6)
        _set_xdates(self.ax, dates, n)
        self.canvas.draw_idle()


class TimesChart:
    """分时图：价格线 + 分时均价线 + 昨收虚线 + 成交量副图"""

    def __init__(self, parent, height=3.0):
        self.fig = Figure(figsize=(7.8, height), dpi=96)
        self.fig.patch.set_facecolor(C["chart"])
        self.ax = self.fig.add_axes([0.05, 0.30, 0.90, 0.64])
        self.axv = self.fig.add_axes([0.05, 0.04, 0.90, 0.19])
        self.canvas = FigureCanvasTkAgg(self.fig, master=parent)
        w = self.canvas.get_tk_widget()
        w.configure(highlightthickness=0, borderwidth=0)
        w.pack(fill="both", expand=True)
        self.draw([], [], [], None)

    def draw(self, times, closes, avgs, volumes, pre_close=None, title=""):
        self.ax.clear()
        self.axv.clear()
        _style_ax(self.ax)
        _style_ax(self.axv)
        self.axv.yaxis.set_major_formatter(FuncFormatter(lambda v, p: ""))
        n = len(times)
        if n == 0:
            self.ax.text(0.5, 0.5, "暂无分时数据", ha="center", va="center",
                         color=C["dim"], fontsize=12, transform=self.ax.transAxes)
            self.ax.set_xticks([])
            self.ax.set_yticks([])
            self.axv.set_xticks([])
            self.axv.set_yticks([])
            self.canvas.draw_idle()
            return

        x = list(range(n))
        self.ax.plot(x, closes, color="#58a6ff", linewidth=1.15, label="价格")
        if avgs and any(a is not None for a in avgs):
            self.ax.plot(x, avgs, color=C["accent"], linewidth=1.0, label="均价")
        if pre_close:
            self.ax.axhline(pre_close, color=C["dim"], linewidth=0.8,
                            linestyle="--", alpha=0.8)
            self.ax.text(n - 1, pre_close, f" 昨收 {pre_close:,.2f}",
                         color=C["dim"], fontsize=7, va="bottom", ha="right")
        self.ax.legend(loc="upper left", fontsize=8, frameon=False, labelcolor=C["dim"])

        if pre_close and closes:
            hi = max(max(closes), pre_close)
            lo = min(min(closes), pre_close)
            pad = (hi - lo) * 0.15 + 1e-9
            self.ax.set_ylim(lo - pad, hi + pad)
        self.ax.set_xlim(-1, n)
        self.ax.set_title(title, color=C["fg"], fontsize=10, loc="left", pad=6)
        step = max(1, n // 6)
        ticks = list(range(0, n, step))
        labels = [str(times[i]).split(" ")[-1] for i in ticks]
        self.ax.set_xticks(ticks)
        self.ax.set_xticklabels(labels, fontsize=7)

        if volumes:
            vcols = [C["up"] if i == 0 or closes[i] >= closes[i - 1] else C["down"]
                     for i in range(n)]
            self.axv.bar(x, volumes, color=vcols, width=0.8, alpha=0.6)
        self.axv.set_xlim(-1, n)
        self.axv.set_xticks(ticks)
        self.axv.set_xticklabels(labels, fontsize=7)
        self.canvas.draw_idle()
