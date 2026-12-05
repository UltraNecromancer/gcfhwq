# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""模拟盘页：虚拟资金实时模拟交易（历史回放 / 随机行情），账户·持仓·成交·资金曲线"""
import csv
import datetime as dt
import os
import queue
import time
import tkinter as tk
from tkinter import ttk

from app import config, datafeed
from app.market_sim import GBMMarket, ReplayMarket, daily_volatility
from app.paper import PaperEngine
from app.strategies import STRATEGIES

from .chart import CandleChart, LineChart
from .theme import C, tree_tags
from .widgets import build_param_frame, read_params, refill_param_frame

SPEEDS = [("0.1 秒/根", 0.1), ("0.2 秒/根", 0.2), ("0.5 秒/根", 0.5),
          ("1 秒/根", 1.0), ("2 秒/根", 2.0)]


class PaperPage(ttk.Frame):
    def __init__(self, parent, runner):
        super().__init__(parent)
        self.runner = runner
        self.engine = None
        self.last_engine = None      # 结束后保留引用供导出
        self._poll_job = None
        self._last_eq_draw = 0.0
        self._build()
        self._on_strategy_change()

    # ---------------------------------------------------------------- 布局
    def _build(self):
        left = ttk.Frame(self)
        left.pack(side="left", fill="y", padx=(12, 4), pady=10)
        right = ttk.Frame(self)
        right.pack(side="left", fill="both", expand=True, padx=(4, 12), pady=10)

        # ---- 左侧控制面板 ----
        box = ttk.Frame(left)
        box.pack(fill="y", expand=True)

        def row(label):
            r = ttk.Frame(box)
            r.pack(fill="x", pady=3)
            ttk.Label(r, text=label, width=10, anchor="e",
                      style="Dim.TLabel").pack(side="left")
            return r

        r = row("股票代码:")
        self.var_code = tk.StringVar(value="600519")
        ttk.Entry(r, textvariable=self.var_code, width=14).pack(side="left", padx=4)

        r = row("行情模式:")
        self.var_mode = tk.StringVar(value="历史回放")
        ttk.Combobox(r, textvariable=self.var_mode, width=12, state="readonly",
                     values=["历史回放", "随机行情"]).pack(side="left", padx=4)

        r = row("起始日期:")
        self.var_beg = tk.StringVar(value=(dt.date.today() - dt.timedelta(days=150)).isoformat())
        ttk.Entry(r, textvariable=self.var_beg, width=14).pack(side="left", padx=4)
        ttk.Label(box, text="历史回放：从起始日起逐日播放真实历史K线；\n"
                            "随机行情：按该股历史波动率生成无限模拟走势。\n"
                            "起始日之前60根K线用于指标预热。",
                  style="Dim.TLabel", wraplength=230, justify="left").pack(anchor="w", pady=(0, 6))

        r = row("播放速度:")
        self.var_speed = tk.StringVar(value=SPEEDS[3][0])
        ttk.Combobox(r, textvariable=self.var_speed, width=12, state="readonly",
                     values=[s[0] for s in SPEEDS]).pack(side="left", padx=4)

        r = row("交易策略:")
        self.var_strategy = tk.StringVar(value=STRATEGIES[0].name)
        cb = ttk.Combobox(r, textvariable=self.var_strategy, width=12, state="readonly",
                          values=[s.name for s in STRATEGIES])
        cb.pack(side="left", padx=4)
        cb.bind("<<ComboboxSelected>>", lambda e: self._on_strategy_change())

        self.param_box = ttk.Frame(box)
        self.param_box.pack(fill="x", pady=(6, 2))
        self.param_fields = {}

        r = row("初始资金:")
        self.var_cash = tk.StringVar(value="1000000")
        ttk.Entry(r, textvariable=self.var_cash, width=14).pack(side="left", padx=4)

        r = row("滑点比例:")
        self.var_slip = tk.StringVar(value="0.001")
        ttk.Entry(r, textvariable=self.var_slip, width=14).pack(side="left", padx=4)

        self.var_t1 = tk.BooleanVar(value=True)
        ttk.Checkbutton(box, text="启用 T+1 规则（当日买次日卖）",
                        variable=self.var_t1).pack(anchor="e", pady=2)

        self.btn_start = ttk.Button(box, text="启动模拟盘", style="Accent.TButton",
                                    command=self._start)
        self.btn_start.pack(fill="x", pady=(10, 4))
        btns = ttk.Frame(box)
        btns.pack(fill="x")
        self.btn_pause = ttk.Button(btns, text="暂停", command=self._toggle_pause, state="disabled")
        self.btn_pause.pack(side="left", fill="x", expand=True, padx=(0, 3))
        self.btn_stop = ttk.Button(btns, text="停止", command=self._stop, state="disabled")
        self.btn_stop.pack(side="left", fill="x", expand=True, padx=(3, 0))
        ttk.Button(box, text="导出成交记录CSV", command=self._export).pack(fill="x", pady=6)

        self.lbl_status = tk.Label(box, text="模拟盘为虚拟交易，不会连接真实券商账户",
                                   font=("Microsoft YaHei", 9), bg=C["panel"], fg=C["dim"],
                                   wraplength=230, justify="left")
        self.lbl_status.pack(fill="x", pady=4)

        # ---- 右侧：账户总览 / 实时K线 / 明细表 ----
        acc = ttk.Frame(right)
        acc.pack(fill="x")
        self.acc_labels = {}
        for i, name in enumerate(("总资产", "可用资金", "持仓市值", "持仓盈亏", "总收益率", "进度")):
            cell = ttk.Frame(acc)
            cell.grid(row=0, column=i, padx=(0, 22), sticky="w")
            ttk.Label(cell, text=name, style="Dim.TLabel").pack(anchor="w")
            v = tk.Label(cell, text="--", font=("Microsoft YaHei", 13, "bold"),
                         bg=C["panel"], fg=C["fg"], anchor="w")
            v.pack(anchor="w")
            self.acc_labels[name] = v
        acc.columnconfigure(5, weight=1)

        self.chart = CandleChart(right, height=4.1)

        bottom = ttk.Notebook(right)
        bottom.pack(fill="both", expand=True, pady=(4, 0))

        pos_frame = ttk.Frame(bottom)
        bottom.add(pos_frame, text=" 持仓 ")
        cols = ("code", "name", "qty", "avail", "cost", "price", "mv", "pnl", "pct")
        heads = {"code": ("代码", 80), "name": ("名称", 90), "qty": ("数量", 70),
                 "avail": ("可卖", 70), "cost": ("成本价", 80), "price": ("现价", 80),
                 "mv": ("市值", 95), "pnl": ("浮动盈亏", 95), "pct": ("盈亏比例", 80)}
        self.pos_tree = ttk.Treeview(pos_frame, columns=cols, show="headings", height=4)
        for c, (t, w) in heads.items():
            self.pos_tree.heading(c, text=t)
            self.pos_tree.column(c, width=w, anchor="center")
        self.pos_tree.pack(fill="both", expand=True)
        tree_tags(self.pos_tree)

        trade_frame = ttk.Frame(bottom)
        bottom.add(trade_frame, text=" 成交记录 ")
        cols2 = ("time", "side", "price", "qty", "amount", "fee", "pnl")
        heads2 = {"time": ("时间", 120), "side": ("方向", 60), "price": ("成交价", 90),
                  "qty": ("数量", 75), "amount": ("金额", 105), "fee": ("费用", 80),
                  "pnl": ("已实现盈亏", 100)}
        self.trade_tree = ttk.Treeview(trade_frame, columns=cols2, show="headings", height=4)
        for c, (t, w) in heads2.items():
            self.trade_tree.heading(c, text=t)
            self.trade_tree.column(c, width=w, anchor="center")
        self.trade_tree.pack(fill="both", expand=True)
        tree_tags(self.trade_tree)

        eq_frame = ttk.Frame(bottom)
        bottom.add(eq_frame, text=" 资金曲线 ")
        self.eq_chart = LineChart(eq_frame, height=3.2)

    # ---------------------------------------------------------------- 策略切换
    def _strategy_cls(self):
        return next((s for s in STRATEGIES if s.name == self.var_strategy.get()), STRATEGIES[0])

    def _on_strategy_change(self):
        cls = self._strategy_cls()
        self.param_fields = refill_param_frame(self.param_box, cls)

    # ---------------------------------------------------------------- 启动
    def _start(self):
        if self.engine:
            self._status("模拟盘已在运行，请先停止", C["down"])
            return
        try:
            code = self.var_code.get().strip()
            if not code:
                raise ValueError("请输入股票代码")
            cash = float(self.var_cash.get())
            slip = float(self.var_slip.get())
            if cash <= 0:
                raise ValueError("初始资金必须大于0")
            if slip < 0 or slip > 0.05:
                raise ValueError("滑点比例应在 0 ~ 0.05 之间")
            cls = self._strategy_cls()
            params = read_params(self.param_fields)
            speed = dict(SPEEDS)[self.var_speed.get()]
            beg = datafeed._norm_date(self.var_beg.get().strip())
            mode = self.var_mode.get()
        except ValueError as e:
            self._status(f"参数错误: {e}", C["down"])
            return

        self.btn_start.config(state="disabled")
        self._status("正在准备行情数据...", C["accent"])

        def worker():
            df, name, src = datafeed.get_kline_real(code)
            df.attrs["code"], df.attrs["name"] = code, name
            if mode == "历史回放":
                dates = df["date"].tolist()
                idx = len(dates)
                for i, d in enumerate(dates):
                    if d >= beg:
                        idx = i
                        break
                if idx >= len(df) - 3:
                    raise ValueError("起始日期太晚，该日期之后几乎没有行情数据")
                warm = min(config.WARMUP_BARS, idx)
                hist = df.iloc[max(0, idx - warm):idx].reset_index(drop=True)
                market = ReplayMarket(df, idx)
                info = f"回放 {dates[idx]} 起共 {len(df) - idx} 根真实日K"
            else:
                hist = df.tail(config.WARMUP_BARS).reset_index(drop=True)
                market = GBMMarket(float(hist["close"].iloc[-1]),
                                   daily_volatility(hist),
                                   volume_mean=float(hist["volume"].tail(60).mean()))
                info = "随机行情(几何布朗运动, 无限)"
            engine = PaperEngine(code, name, hist, market, cls, params,
                                 initial_cash=cash, t_plus_one=self.var_t1.get(),
                                 slippage=slip, interval=speed)
            return engine, name, info

        self.runner.run(worker, self._on_ready, self._on_err)

    def _on_ready(self, payload):
        engine, name, info = payload
        self.engine = self.last_engine = engine
        engine.start()
        self.btn_pause.config(state="normal", text="暂停")
        self.btn_stop.config(state="normal")
        self._status(f"模拟盘运行中：{name} · {info}", C["accent"])
        self._poll()

    def _on_err(self, e):
        self.btn_start.config(state="normal")
        self._status(f"启动失败: {e}", C["down"])

    # ---------------------------------------------------------------- 轮询刷新
    def _poll(self):
        eng = self.engine
        if not eng:
            return
        snaps = []
        try:
            while True:
                snaps.append(eng.snapq.get_nowait())
        except queue.Empty:
            pass
        latest = snaps[-1] if snaps else None
        if latest:
            if latest.get("status") == "error":
                self._on_err(latest.get("error", "未知错误"))
                self._teardown(eng)
                return
            self._apply(latest)

        if eng.status in ("finished", "stopped", "error"):
            text = {"finished": "回放已结束，可导出成交记录",
                    "stopped": "模拟盘已停止",
                    "error": f"出错: {eng.error}"}[eng.status]
            self._status(text, C["accent"] if eng.status == "finished" else C["down"])
            self._teardown(eng)
            return
        self._poll_job = self.after(250, self._poll)

    def _teardown(self, eng):
        self.btn_start.config(state="normal")
        self.btn_pause.config(state="disabled", text="暂停")
        self.btn_stop.config(state="disabled")
        self.engine = None

    def _apply(self, s):
        acc = s["account"]
        bar = s["bar"]
        self.acc_labels["总资产"].config(text=f"{acc['total']:,.0f}")
        self.acc_labels["可用资金"].config(text=f"{acc['cash']:,.0f}")
        self.acc_labels["持仓市值"].config(text=f"{acc['market_value']:,.0f}")
        pnl = acc["position_pnl"]
        self.acc_labels["持仓盈亏"].config(
            text=f"{pnl:+,.0f}",
            fg=C["up"] if pnl > 0 else (C["down"] if pnl < 0 else C["fg"]))
        ret = acc["total_return"]
        self.acc_labels["总收益率"].config(
            text=f"{ret * 100:+.2f}%",
            fg=C["up"] if ret > 0 else (C["down"] if ret < 0 else C["fg"]))
        prog, total = s["progress"], s["total"]
        self.acc_labels["进度"].config(
            text=f"{prog}/{total}" if total and total > 0 else f"第 {prog} 根",
            fg=C["fg"])

        ch = s["chart"]
        self.chart.draw_kline(ch["date"], ch["open"], ch["high"], ch["low"],
                              ch["close"], ch["volume"],
                              title=f"{bar['date']}  收盘 {bar['close']:,.2f}",
                              marks=s["marks"])

        # 持仓表
        self.pos_tree.delete(*self.pos_tree.get_children())
        price = bar["close"]
        for p in s["positions"]:
            mv = price * p["qty"]
            pnl_p = mv - p["avg_cost"] * p["qty"]
            pct = (price / p["avg_cost"] - 1) * 100 if p["avg_cost"] else 0.0
            tag = "up" if pnl_p > 0 else ("down" if pnl_p < 0 else "dim")
            self.pos_tree.insert("", "end", values=(
                p["code"], p["name"], f"{p['qty']:,}", f"{p['available']:,}",
                f"{p['avg_cost']:.2f}", f"{price:,.2f}", f"{mv:,.0f}",
                f"{pnl_p:+,.0f}", f"{pct:+.2f}%"), tags=(tag,))

        # 成交表
        self.trade_tree.delete(*self.trade_tree.get_children())
        for t in s["trades"]:
            tag = "up" if t["side"] == "BUY" else "down"
            self.trade_tree.insert("", "end", values=(
                t["time"], "买入" if t["side"] == "BUY" else "卖出",
                f"{t['price']:,.2f}", f"{t['qty']:,}", f"{t['amount']:,.0f}",
                f"{t['fee']:.2f}",
                f"{t['pnl']:+,.2f}" if t["side"] == "SELL" else "--"), tags=(tag,))

        # 资金曲线（节流：约1秒刷新一次）
        now = time.time()
        eq = s["equity"]
        if eq and now - self._last_eq_draw > 1.0:
            self._last_eq_draw = now
            self.eq_chart.draw([d for d, _ in eq], [[v for _, v in eq]],
                               ["总资产"], title="模拟盘资金曲线")

    # ---------------------------------------------------------------- 控制
    def _toggle_pause(self):
        eng = self.engine
        if not eng:
            return
        if eng.status == "paused":
            eng.pause(False)
            self.btn_pause.config(text="暂停")
            self._status("模拟盘继续运行", C["accent"])
        else:
            eng.pause(True)
            self.btn_pause.config(text="继续")
            self._status("已暂停", C["dim"])

    def _stop(self):
        if self.engine:
            self.engine.stop()

    # ---------------------------------------------------------------- 导出
    def _export(self):
        eng = self.last_engine
        if not eng or not eng.broker.trades:
            self._status("暂无成交记录可导出", C["dim"])
            return
        path = os.path.join(config.RECORD_DIR,
                            f"paper_trades_{dt.datetime.now():%Y%m%d_%H%M%S}.csv")
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(["时间", "代码", "名称", "方向", "成交价", "数量",
                            "金额", "费用", "已实现盈亏"])
                for t in eng.broker.trades:
                    w.writerow([t.time, t.code, t.name,
                                "买入" if t.side == "BUY" else "卖出",
                                t.price, t.qty, t.amount, t.fee, t.pnl])
            self._status(f"已导出: {path}", C["accent"])
        except OSError as e:
            self._status(f"导出失败: {e}", C["down"])

    def _status(self, msg, color=None):
        self.lbl_status.config(text=msg, fg=color or C["dim"])
