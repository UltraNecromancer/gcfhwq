# -*- coding: utf-8 -*-
"""行情页：股票搜索 + 日K图 + 实时报价"""
import tkinter as tk
from tkinter import ttk

from app import datafeed

from .chart import CandleChart
from .theme import C


class MarketPage(ttk.Frame):
    def __init__(self, parent, runner):
        super().__init__(parent)
        self.runner = runner
        self.code = ""
        self._auto = tk.BooleanVar(value=False)
        self._rt_job = None
        self._build()
        self._load("600519")   # 默认展示贵州茅台

    # ---------------------------------------------------------------- 布局
    def _build(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=12, pady=(10, 2))
        ttk.Label(bar, text="股票代码/名称:", style="Dim.TLabel").pack(side="left")
        self.var_kw = tk.StringVar(value="600519")
        ent = ttk.Entry(bar, textvariable=self.var_kw, width=16)
        ent.pack(side="left", padx=6)
        ent.bind("<Return>", lambda e: self._search())
        ttk.Button(bar, text="搜索", command=self._search).pack(side="left")
        self.var_src = tk.StringVar(value="")
        ttk.Label(bar, textvariable=self.var_src, style="Dim.TLabel").pack(side="left", padx=14)
        ttk.Button(bar, text="刷新", command=lambda: self.code and self._load(self.code)).pack(side="right")
        ttk.Checkbutton(bar, text="实时行情自动刷新(5秒)", variable=self._auto,
                        command=self._toggle_auto).pack(side="right", padx=(0, 10))

        # 搜索结果浮层
        self.result_lb = tk.Listbox(self, height=7, bg=C["entry"], fg=C["fg"],
                                    selectbackground=C["select"], relief="flat",
                                    highlightthickness=0, font=("Microsoft YaHei", 9),
                                    activestyle="none")
        self.result_lb.bind("<Double-Button-1>", self._pick_result)
        self.result_lb.bind("<Return>", self._pick_result)

        # 报价头部
        head = ttk.Frame(self)
        head.pack(fill="x", padx=16, pady=(2, 0))
        self.lbl_name = tk.Label(head, text="--", font=("Microsoft YaHei", 16, "bold"),
                                 bg=C["panel"], fg=C["fg"])
        self.lbl_name.pack(side="left")
        self.lbl_price = tk.Label(head, text="--", font=("Microsoft YaHei", 21, "bold"),
                                  bg=C["panel"], fg=C["fg"])
        self.lbl_price.pack(side="left", padx=(18, 8))
        self.lbl_pct = tk.Label(head, text="--", font=("Microsoft YaHei", 12, "bold"),
                                bg=C["panel"], fg=C["dim"])
        self.lbl_pct.pack(side="left")
        self.lbl_detail = tk.Label(head, text="", font=("Microsoft YaHei", 9),
                                   bg=C["panel"], fg=C["dim"])
        self.lbl_detail.pack(side="right")

        self.chart = CandleChart(self, height=5.2)
        self.lbl_status = ttk.Label(self, text="", style="Dim.TLabel")
        self.lbl_status.pack(fill="x", padx=16, pady=(0, 6))

    # ---------------------------------------------------------------- 搜索
    def _search(self):
        kw = self.var_kw.get().strip()
        if not kw:
            return
        if kw.isdigit() and len(kw) == 6:   # 直接输入6位代码
            self.result_lb.pack_forget()
            self._load(kw)
            return
        self.runner.run(lambda: datafeed.search_stock(kw),
                        self._show_results,
                        lambda e: self._status(f"搜索失败: {e}"))

    def _show_results(self, rows):
        self.result_lb.delete(0, "end")
        for c, n in rows:
            self.result_lb.insert("end", f"{c}    {n}")
        if rows:
            self.result_lb.pack(fill="x", padx=44, pady=(0, 4))
        else:
            self.result_lb.pack_forget()
            self._status("无匹配结果")

    def _pick_result(self, _e=None):
        sel = self.result_lb.curselection()
        if not sel:
            return
        code = self.result_lb.get(sel[0]).split()[0]
        self.result_lb.pack_forget()
        self.var_kw.set(code)
        self._load(code)

    # ---------------------------------------------------------------- 加载行情
    def _load(self, code):
        self.code = str(code)
        self._status(f"正在加载 {self.code} 的日K数据...")
        self.var_src.set("")

        def worker():
            df, name, src = datafeed.get_kline_real(self.code)
            rt = None
            try:
                rt = datafeed.fetch_realtime(self.code)
            except Exception:
                pass
            return df, name, src, rt

        self.runner.run(worker, self._on_loaded,
                        lambda e: self._status(f"加载失败: {e}"))

    def _on_loaded(self, payload):
        df, name, src, rt = payload
        src_text = {"eastmoney": "东方财富实时接口", "cache": "本地缓存",
                    "demo": "离线模拟数据"}.get(src, src)
        self.var_src.set(f"数据源: {src_text}  |  价格为后复权并按最新价校准")
        self.chart.draw_kline(df["date"].tolist(), df["open"].tolist(),
                              df["high"].tolist(), df["low"].tolist(),
                              df["close"].tolist(), df["volume"].tolist(),
                              title=f"{name} ({self.code})  日K")
        if rt:
            self._update_rt(rt)
        t = rt.get("time") if rt else ""
        self._status(f"共 {len(df)} 根日K  {'  行情时间 ' + t if t else ''}")

    def _update_rt(self, rt):
        if rt.get("name"):
            self.lbl_name.config(text=f"{rt['name']}  {rt['code']}")
        price, pct = rt.get("price"), rt.get("pct")
        if price is None:
            return
        color = C["fg"] if not pct else (C["up"] if pct > 0 else C["down"])
        self.lbl_price.config(text=f"{price:,.2f}", fg=color)
        self.lbl_pct.config(text=f"{pct:+.2f}%" if pct is not None else "--", fg=color)

        def f(v):
            return f"{v:,.2f}" if v is not None else "--"

        self.lbl_detail.config(text=(f"今开 {f(rt.get('open'))}    最高 {f(rt.get('high'))}    "
                                     f"最低 {f(rt.get('low'))}    昨收 {f(rt.get('prev_close'))}"))

    # ---------------------------------------------------------------- 自动刷新
    def _toggle_auto(self):
        if self._rt_job:
            try:
                self.after_cancel(self._rt_job)
            except Exception:
                pass
            self._rt_job = None
        if self._auto.get():
            self._auto_tick()

    def _auto_tick(self):
        if not self._auto.get():
            return
        if self.code:
            self.runner.run(lambda: datafeed.fetch_realtime(self.code),
                            self._update_rt, lambda e: None)
        self._rt_job = self.after(5000, self._auto_tick)

    def _status(self, msg):
        self.lbl_status.config(text=msg)
