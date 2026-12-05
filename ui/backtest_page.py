# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""回测页：参数表单 + 绩效指标 + 资金曲线/K线买卖点 + 交易明细"""
import datetime as dt
import tkinter as tk
from tkinter import ttk

from app import config, datafeed
from app.backtest import run_backtest
from app.performance import fmt_metrics
from app.strategies import STRATEGIES

from .chart import CandleChart, LineChart
from .theme import C, tree_tags
from .widgets import build_param_frame, read_params, refill_param_frame


class BacktestPage(ttk.Frame):
    def __init__(self, parent, runner):
        super().__init__(parent)
        self.runner = runner
        self._build()
        self._on_strategy_change()

    # ---------------------------------------------------------------- 布局
    def _build(self):
        left = ttk.Frame(self)
        left.pack(side="left", fill="y", padx=(12, 4), pady=10)
        right = ttk.Frame(self)
        right.pack(side="left", fill="both", expand=True, padx=(4, 12), pady=10)

        # ---- 左侧参数表单 ----
        box = ttk.Frame(left)
        box.pack(fill="y", expand=True)

        def row(label):
            r = ttk.Frame(box)
            r.pack(fill="x", pady=3)
            ttk.Label(r, text=label, width=9, anchor="e",
                      style="Dim.TLabel").pack(side="left")
            return r

        r = row("股票代码:")
        self.var_code = tk.StringVar(value="600519")
        ttk.Entry(r, textvariable=self.var_code, width=14).pack(side="left", padx=4)

        r = row("开始日期:")
        self.var_beg = tk.StringVar(value="2024-01-01")
        ttk.Entry(r, textvariable=self.var_beg, width=14).pack(side="left", padx=4)

        r = row("结束日期:")
        self.var_end = tk.StringVar(value=dt.date.today().isoformat())
        ttk.Entry(r, textvariable=self.var_end, width=14).pack(side="left", padx=4)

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
                        variable=self.var_t1).pack(anchor="e", pady=4)

        self.lbl_desc = ttk.Label(box, text="", style="Dim.TLabel",
                                  wraplength=215, justify="left")
        self.lbl_desc.pack(fill="x", pady=6)

        ttk.Button(box, text="开始回测", style="Accent.TButton",
                   command=self._run).pack(fill="x", pady=(8, 4))
        self.lbl_status = tk.Label(box, text="输入参数后点击「开始回测」",
                                   font=("Microsoft YaHei", 9), bg=C["panel"],
                                   fg=C["dim"], wraplength=215, justify="left")
        self.lbl_status.pack(fill="x")

        # ---- 右侧结果 ----
        self.metrics_panel = ttk.Frame(right)
        self.metrics_panel.pack(fill="x")

        nb = ttk.Notebook(right)
        p1 = ttk.Frame(nb)
        p2 = ttk.Frame(nb)
        nb.add(p1, text=" 资金曲线 ")
        nb.add(p2, text=" K线与买卖点 ")
        nb.pack(fill="both", expand=True, pady=(6, 2))
        self.eq_chart = LineChart(p1, height=4.4)
        self.kline_chart = CandleChart(p2, height=4.4)

        tbl_wrap = ttk.Frame(right)
        tbl_wrap.pack(fill="both", expand=True, pady=(2, 0))
        cols = ("time", "side", "price", "qty", "amount", "fee", "pnl")
        headers = {"time": ("时间", 120), "side": ("方向", 60), "price": ("成交价", 95),
                   "qty": ("数量", 80), "amount": ("金额", 115), "fee": ("费用", 85),
                   "pnl": ("已实现盈亏", 110)}
        self.tree = ttk.Treeview(tbl_wrap, columns=cols, show="headings", height=6)
        for c, (t, w) in headers.items():
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="center")
        vs = ttk.Scrollbar(tbl_wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vs.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vs.pack(side="left", fill="y")
        tree_tags(self.tree)

    # ---------------------------------------------------------------- 策略切换
    def _strategy_cls(self):
        return next((s for s in STRATEGIES if s.name == self.var_strategy.get()), STRATEGIES[0])

    def _on_strategy_change(self):
        cls = self._strategy_cls()
        self.param_fields = refill_param_frame(self.param_box, cls)
        self.lbl_desc.config(text=f"策略说明：{cls.desc}")

    # ---------------------------------------------------------------- 回测
    def _run(self):
        try:
            code = self.var_code.get().strip()
            if not code:
                raise ValueError("请输入股票代码")
            beg = self.var_beg.get().strip()
            end = self.var_end.get().strip()
            cash = float(self.var_cash.get())
            slip = float(self.var_slip.get())
            if cash <= 0:
                raise ValueError("初始资金必须大于0")
            if slip < 0 or slip > 0.05:
                raise ValueError("滑点比例应在 0 ~ 0.05 之间")
            cls = self._strategy_cls()
            params = read_params(self.param_fields)
        except ValueError as e:
            self._status(f"参数错误: {e}", C["down"])
            return

        self._status("正在获取行情数据并回测，请稍候...", C["accent"])

        def worker():
            df, name, src = datafeed.get_kline_real(code, beg=beg, end=end)
            df = df[(df["date"] >= datafeed._norm_date(beg)) &
                    (df["date"] <= datafeed._norm_date(end))].reset_index(drop=True)
            df.attrs["code"], df.attrs["name"] = code, name
            return run_backtest(df, cls, params, initial_cash=cash,
                                t_plus_one=self.var_t1.get(), slippage=slip,
                                warmup=config.WARMUP_BARS)

        self.runner.run(worker, self._on_done,
                        lambda e: self._status(f"回测失败: {e}", C["down"]))

    # ---------------------------------------------------------------- 结果填充
    def _on_done(self, r):
        m = r["metrics"]
        # 指标面板
        for w in self.metrics_panel.winfo_children():
            w.destroy()
        fmt = fmt_metrics(m)
        items = list(fmt.items()) + [
            ("基准收益(买入持有)", f"{m['benchmark_return'] * 100:+.2f}%"),
            ("超额收益", f"{m['excess_return'] * 100:+.2f}%"),
            ("回测区间", f"{r['start']} ~ {r['end']}  共{m['n_bars']}根K线"),
        ]
        per_row = 4
        for i, (name, val) in enumerate(items):
            cell = ttk.Frame(self.metrics_panel)
            cell.grid(row=i // per_row, column=i % per_row, padx=(0, 18),
                      pady=3, sticky="w")
            ttk.Label(cell, text=name, style="Dim.TLabel").pack(anchor="w")
            color = C["fg"]
            if any(k in name for k in ("收益", "盈亏")) and "%" in val:
                color = C["up"] if val.startswith("+") else C["down"]
            tk.Label(cell, text=val, font=("Microsoft YaHei", 12, "bold"),
                     bg=C["panel"], fg=color).pack(anchor="w")
        for col in range(per_row):
            self.metrics_panel.columnconfigure(col, weight=1)

        # 资金曲线
        eq = r["equity"]
        bm = r["benchmark"]
        self.eq_chart.draw([d for d, _ in eq],
                           [[v for _, v in eq], [v for _, v in bm]],
                           ["策略总资产", "买入持有基准"], title="策略资金曲线 vs 买入持有")

        # K线 + 买卖点
        kl = r["kline"]
        self.kline_chart.draw_kline(kl["date"], kl["open"], kl["high"], kl["low"],
                                    kl["close"], kl["volume"],
                                    title=f"{r['name']} ({r['code']})  ▲买入 ▼卖出",
                                    marks=r["marks"])

        # 交易明细
        self.tree.delete(*self.tree.get_children())
        for t in r["trades"]:
            tag = "up" if t.side == "BUY" else "down"
            pnl_text = f"{t.pnl:+,.2f}" if t.side == "SELL" else "--"
            self.tree.insert("", "end", values=(
                t.time, "买入" if t.side == "BUY" else "卖出", f"{t.price:,.2f}",
                f"{t.qty:,}", f"{t.amount:,.0f}", f"{t.fee:,.2f}", pnl_text),
                tags=(tag,))

        self._status(f"回测完成：{m['n_trades']}次完整交易，"
                     f"总收益 {m['total_return'] * 100:+.2f}%，"
                     f"同期基准 {m['benchmark_return'] * 100:+.2f}%", C["accent"])

    def _status(self, msg, color=None):
        self.lbl_status.config(text=msg, fg=color or C["dim"])
