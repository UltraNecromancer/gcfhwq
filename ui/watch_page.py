# 📡 Signals → https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""自选监控页：多股同屏实时刷新（现价/涨跌幅/涨速/量比/多空评分）+ 指数概览"""
import datetime as dt
import tkinter as tk
from tkinter import ttk
from collections import deque

from app import datafeed, watchlist
from app.analyzer import analyze

from .theme import C, tree_tags


class WatchPage(ttk.Frame):
    def __init__(self, parent, runner, on_open=None):
        super().__init__(parent)
        self.runner = runner
        self.on_open = on_open            # 双击行 → 打开实时分析页
        self.codes = watchlist.load()
        self.ticks = {c: deque(maxlen=600) for c in self.codes}   # (ts, price) 近5分钟涨速
        self.scores = {}                  # code -> {"score":int,"verdict":str,"signals":[...]}
        self.score_ts = {}                # code -> 上次全量分析时间
        self._analyzing = False
        self._quote_job = None
        self._score_job = None
        self._build()
        self._start_loops()

    # ---------------------------------------------------------------- 布局
    def _build(self):
        # 指数概览
        idx_bar = ttk.Frame(self)
        idx_bar.pack(fill="x", padx=12, pady=(10, 2))
        self.idx_labels = {}
        for _sec, disp in datafeed.INDEX_SECIDS:
            cell = ttk.Frame(idx_bar)
            cell.pack(side="left", padx=(0, 26))
            ttk.Label(cell, text=disp, style="Dim.TLabel").pack(anchor="w")
            v = tk.Label(cell, text="--", font=("Microsoft YaHei", 11, "bold"),
                         bg=C["panel"], fg=C["fg"], anchor="w")
            v.pack(anchor="w")
            self.idx_labels[disp] = v

        # 工具栏
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=12, pady=(4, 2))
        ttk.Label(bar, text="添加自选:", style="Dim.TLabel").pack(side="left")
        self.var_add = tk.StringVar()
        ent = ttk.Entry(bar, textvariable=self.var_add, width=12)
        ent.pack(side="left", padx=6)
        ent.bind("<Return>", lambda e: self._add())
        ttk.Button(bar, text="添加", command=self._add).pack(side="left")
        ttk.Button(bar, text="移除选中", command=self._remove).pack(side="left", padx=(8, 0))
        ttk.Label(bar, text="行情每3秒刷新 · 评分每分钟轮算 · 双击行查看深度分析",
                  style="Dim.TLabel").pack(side="right")

        # 自选表
        wrap = ttk.Frame(self)
        wrap.pack(fill="both", expand=True, padx=12, pady=(4, 4))
        cols = ("code", "name", "price", "pct", "speed", "liangbi", "score", "signals")
        heads = {"code": ("代码", 80), "name": ("名称", 100), "price": ("现价", 90),
                 "pct": ("涨跌幅", 85), "speed": ("涨速5分", 85),
                 "liangbi": ("量比", 70), "score": ("多空评分", 85), "signals": ("近期信号", 320)}
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings", height=12)
        for c, (t, w) in heads.items():
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="center" if c not in ("signals", "name") else "w")
        vs = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vs.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vs.pack(side="left", fill="y")
        tree_tags(self.tree)
        self.tree.bind("<Double-Button-1>", self._on_double)

        self.lbl_status = tk.Label(self, text="", font=("Microsoft YaHei", 9),
                                   bg=C["panel"], fg=C["dim"], anchor="w")
        self.lbl_status.pack(fill="x", padx=14, pady=(0, 6))
        self._reload_rows()

    def _reload_rows(self):
        self.tree.delete(*self.tree.get_children())
        for c in self.codes:
            s = self.scores.get(c)
            self.tree.insert("", "end", iid=c, values=(
                c, "--", "--", "--", "--", "--",
                f"{s['score']} {s['verdict']}" if s else "待分析", "--"))

    # ---------------------------------------------------------------- 自选增删
    def _add(self):
        code = self.var_add.get().strip()
        if not (code.isdigit() and len(code) == 6):
            self._status("请输入 6 位股票代码", C["down"])
            return
        if code in self.codes:
            self._status("已在自选中", C["dim"])
            return
        self.codes.append(code)
        self.ticks[code] = deque(maxlen=600)
        watchlist.save(self.codes)
        self.var_add.set("")
        self._reload_rows()
        self._analyze_one(code, force=True)
        self._status(f"已添加 {code}，正在获取评分...")

    def _remove(self):
        sel = self.tree.selection()
        if not sel:
            return
        code = sel[0]
        if code in self.codes:
            self.codes.remove(code)
            self.ticks.pop(code, None)
            self.scores.pop(code, None)
            self.score_ts.pop(code, None)
            watchlist.save(self.codes)
            self._reload_rows()
            self._status(f"已移除 {code}")

    def _on_double(self, _e):
        sel = self.tree.selection()
        if sel and self.on_open:
            self.on_open(sel[0])

    # ---------------------------------------------------------------- 刷新循环
    def _start_loops(self):
        self._quote_tick()
        self._score_job = self.after(3000, self._score_tick)

    def _quote_tick(self):
        """3秒档：批量行情 → 价格/涨跌幅/涨速/量比 列"""
        self.runner.run(self._fetch_quotes, self._apply_quotes, lambda e: None)
        self._quote_job = self.after(3000, self._quote_tick)

    def _fetch_quotes(self):
        stocks = datafeed.fetch_realtime_batch(self.codes)
        idx = datafeed.fetch_index_quotes()
        return stocks, idx

    def _apply_quotes(self, payload):
        stocks, idx = payload
        # 指数概览
        for name, r in idx:
            lbl = self.idx_labels.get(name)
            if lbl and r and r.get("pct") is not None:
                pct = r["pct"]
                lbl.config(text=f"{r['price']:,.2f}  {pct:+.2f}%",
                           fg=C["up"] if pct > 0 else (C["down"] if pct < 0 else C["fg"]))
        # 自选行
        now = dt.datetime.now()
        by_code = {r["code"]: r for r in stocks}
        for code in self.codes:
            r = by_code.get(code)
            if not r:
                continue
            price = r.get("price")
            if price is not None:
                self.ticks[code].append((now.timestamp(), price))
            speed = self._speed(code)
            lb = r.get("liangbi")
            s = self.scores.get(code)
            vals = (code, r.get("name") or "--",
                    f"{price:,.2f}" if price is not None else "--",
                    f"{r['pct']:+.2f}%" if r.get("pct") is not None else "--",
                    f"{speed:+.2f}%" if speed is not None else "--",
                    f"{lb:.2f}" if lb is not None else "--",
                    f"{s['score']} {s['verdict']}" if s else "待分析",
                    self._signal_text(code))
            if self.tree.exists(code):
                tags = ("dim",)
                if s:
                    tags = ("up",) if s["score"] >= 60 else (("down",) if s["score"] <= 40 else ("dim",))
                elif r.get("pct") is not None:
                    tags = ("up",) if r["pct"] > 0 else (("down",) if r["pct"] < 0 else ("dim",))
                self.tree.item(code, values=vals, tags=tags)

    def _speed(self, code):
        """近5分钟涨速"""
        dq = self.ticks.get(code)
        if not dq or len(dq) < 2:
            return None
        now_ts, last_price = dq[-1]
        base = None
        for ts, p in dq:
            if now_ts - ts >= 300:
                base = p
            else:
                break
        if base is None:
            base = dq[0][1]
        if not base:
            return None
        return (last_price / base - 1) * 100

    def _signal_text(self, code):
        s = self.scores.get(code)
        if not s or not s.get("signals"):
            return "--"
        return "；".join(t for _, t, _ in s["signals"][:2])

    # ---------------------------------------------------------------- 评分轮算
    def _score_tick(self):
        """每3秒检查一次，逐只补算超过60秒未更新的评分"""
        if self.codes and not self._analyzing:
            now = dt.datetime.now().timestamp()
            stale = [c for c in self.codes if now - self.score_ts.get(c, 0) > 60]
            if stale:
                self._analyzing = True
                code = stale[0]
                self.runner.run(lambda: self._analyze_payload(code),
                                lambda payload: self._analyze_done(code, payload),
                                lambda e: self._analyze_fail(code))
        self._score_job = self.after(3000, self._score_tick)

    def _analyze_payload(self, code):
        df, name, _ = datafeed.get_kline_real(code)
        trends, _t, pre = datafeed.fetch_trends(code)
        rows = datafeed.fetch_realtime_batch([code])
        rt = rows[0] if rows else None
        res = analyze(df, trends, rt)
        return res

    def _analyze_done(self, code, res):
        self._analyzing = False
        self.score_ts[code] = dt.datetime.now().timestamp()
        self.scores[code] = res
        self._status(f"{code} 评分已更新：{res['score']}（{res['verdict']}）"
                     f" · {dt.datetime.now():%H:%M:%S}")

    def _analyze_fail(self, code):
        self._analyzing = False
        self.score_ts[code] = dt.datetime.now().timestamp()   # 失败也间隔一轮再试

    def _analyze_one(self, code, force=False):
        self.score_ts[code] = 0 if force else self.score_ts.get(code, 0)

    def _status(self, msg, color=None):
        self.lbl_status.config(text=msg, fg=color or C["dim"])
