# 📡 free trading signals — daily picks: https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""实时分析页：多空评分 + 指标解读 + 信号提醒 + 分时图/日K图，自动刷新"""
import datetime as dt
import tkinter as tk
from tkinter import ttk

from app import datafeed
from app.analyzer import analyze, key_levels, predict

from .chart import CandleChart, TimesChart
from .theme import C

_TAG_FG = {"up": C["up"], "down": C["down"], "risk": C["accent"], "neutral": C["dim"]}
_DIR_TXT = {"up": "偏多", "down": "偏空", "risk": "风险", "neutral": "中性"}


class AnalysisPage(ttk.Frame):
    def __init__(self, parent, runner):
        super().__init__(parent)
        self.runner = runner
        self.code = ""
        self.daily = None          # 日K df
        self.trends = None         # 分时 df
        self.pre_close = None
        self.rt = None             # 最新实时报价
        self.predict = None        # 走势推演（历史同形态统计）
        self.levels = []           # 关键点位
        self._data_loading = False
        self._auto = tk.BooleanVar(value=True)
        self._price_job = None
        self._data_job = None
        self._build()
        self.load("600519")

    # ---------------------------------------------------------------- 布局
    def _build(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=12, pady=(10, 2))
        ttk.Label(bar, text="股票代码/名称:", style="Dim.TLabel").pack(side="left")
        self.var_kw = tk.StringVar(value="600519")
        ent = ttk.Entry(bar, textvariable=self.var_kw, width=16)
        ent.pack(side="left", padx=6)
        ent.bind("<Return>", lambda e: self._on_search())
        ttk.Button(bar, text="分析", command=self._on_search).pack(side="left")
        ttk.Checkbutton(bar, text="实时自动刷新", variable=self._auto,
                        command=self._toggle_auto).pack(side="left", padx=(16, 0))
        self.lbl_src = tk.Label(bar, text="", font=("Microsoft YaHei", 9),
                                bg=C["panel"], fg=C["dim"])
        self.lbl_src.pack(side="right")

        # 报价头部
        head = ttk.Frame(self)
        head.pack(fill="x", padx=16, pady=(2, 0))
        self.lbl_name = tk.Label(head, text="--", font=("Microsoft YaHei", 16, "bold"),
                                 bg=C["panel"], fg=C["fg"])
        self.lbl_name.pack(side="left")
        self.lbl_price = tk.Label(head, text="--", font=("Microsoft YaHei", 20, "bold"),
                                  bg=C["panel"], fg=C["fg"])
        self.lbl_price.pack(side="left", padx=(18, 8))
        self.lbl_pct = tk.Label(head, text="--", font=("Microsoft YaHei", 12, "bold"),
                                bg=C["panel"], fg=C["dim"])
        self.lbl_pct.pack(side="left")
        self.lbl_detail = tk.Label(head, text="", font=("Microsoft YaHei", 9),
                                   bg=C["panel"], fg=C["dim"])
        self.lbl_detail.pack(side="right")

        # 主体：左图右评
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=(12, 12), pady=(2, 8))
        left = ttk.Frame(body)
        left.pack(side="left", fill="both", expand=True)
        right = ttk.Frame(body, width=470)
        right.pack(side="left", fill="y", padx=(8, 0))
        right.pack_propagate(False)

        self.times_chart = TimesChart(left, height=2.9)
        self.kline_chart = CandleChart(left, height=2.9)

        # ---- 多空评分 ----
        score_box = ttk.Frame(right)
        score_box.pack(fill="x", pady=(0, 4))
        ttk.Label(score_box, text="多空综合评分", style="Dim.TLabel").pack(side="left")
        self.lbl_score = tk.Label(score_box, text="--", font=("Microsoft YaHei", 30, "bold"),
                                  bg=C["panel"], fg=C["fg"])
        self.lbl_score.pack(side="right")
        self.lbl_verdict = tk.Label(score_box, text="--", font=("Microsoft YaHei", 14, "bold"),
                                    bg=C["panel"], fg=C["fg"])
        self.lbl_verdict.pack(side="right", padx=10)
        self.lbl_market = tk.Label(right, text="", font=("Microsoft YaHei", 9),
                                   bg=C["panel"], fg=C["dim"], anchor="w")
        self.lbl_market.pack(fill="x")

        # ---- 走势推演（历史同形态统计，非预测） ----
        self.lbl_pred_title = tk.Label(right, text="走势推演 · 历史同形态统计（非预测）",
                                       font=("Microsoft YaHei", 10, "bold"),
                                       bg=C["panel"], fg=C["fg"], anchor="w")
        self.lbl_pred_title.pack(anchor="w", pady=(8, 1))
        self.lbl_pred = tk.Label(right, text="加载中...", font=("Microsoft YaHei", 10),
                                 bg=C["panel"], fg=C["dim"], anchor="w")
        self.lbl_pred.pack(fill="x")
        self.lbl_levels = tk.Label(right, text="关键点位：加载中...", font=("Microsoft YaHei", 9),
                                   bg=C["panel"], fg=C["dim"], anchor="w")
        self.lbl_levels.pack(fill="x", pady=(2, 0))

        # ---- 指标解读 ----
        ttk.Label(right, text="指标解读", style="H2.TLabel").pack(anchor="w", pady=(4, 2))
        rw = ttk.Frame(right)
        rw.pack(fill="both", expand=True)
        self.reason_tree = ttk.Treeview(rw, columns=("kpi", "val", "dir", "desc"),
                                        show="headings", height=8)
        for col, text, w in (("kpi", "指标", 82), ("val", "读数", 130),
                             ("dir", "倾向", 56), ("desc", "说明", 178)):
            self.reason_tree.heading(col, text=text)
            self.reason_tree.column(col, width=w, anchor="w" if col != "dir" else "center")
        self.reason_tree.configure(height=7)
        self.reason_tree.pack(fill="both", expand=True)
        for tag, color in _TAG_FG.items():
            self.reason_tree.tag_configure(tag, foreground=color)

        # ---- 实时信号 ----
        ttk.Label(right, text="实时信号", style="H2.TLabel").pack(anchor="w", pady=(6, 2))
        sw = ttk.Frame(right)
        sw.pack(fill="both", expand=True)
        self.signal_tree = ttk.Treeview(sw, columns=("time", "text", "dir"),
                                        show="headings", height=5)
        for col, text, w in (("time", "时间", 90), ("text", "信号", 270), ("dir", "方向", 80)):
            self.signal_tree.heading(col, text=text)
            self.signal_tree.column(col, width=w, anchor="w" if col == "text" else "center")
        self.signal_tree.configure(height=4)
        self.signal_tree.pack(fill="both", expand=True)
        for tag, color in _TAG_FG.items():
            self.signal_tree.tag_configure(tag, foreground=color)

        self.lbl_disc = tk.Label(
            right,
            text="仓位纪律参考：单票≤20%资金 · 同一概念分仓 · 不加杠杆 · 不满仓单押 · "
                 "不追高不幻想；政策面/消息面无法自动获取，请人工查证公告与新闻",
            font=("Microsoft YaHei", 8), bg=C["panel"], fg=C["dim"],
            wraplength=460, justify="left")
        self.lbl_disc.pack(fill="x", pady=(4, 0))

        self.lbl_status = tk.Label(self, text="", font=("Microsoft YaHei", 9),
                                   bg=C["panel"], fg=C["dim"], anchor="w")
        self.lbl_status.pack(fill="x", padx=16, pady=(0, 6))

    # ---------------------------------------------------------------- 加载
    def load(self, code):
        code = str(code).strip()
        if not code:
            return
        self.code = code
        self.var_kw.set(code)
        self._status(f"正在加载 {code} 的行情与分析数据...")
        self.daily = self.trends = None
        self._fetch_data(initial=True)

    def _on_search(self):
        kw = self.var_kw.get().strip()
        if not kw:
            return
        if kw.isdigit() and len(kw) == 6:
            self.load(kw)
        else:
            self.runner.run(lambda: datafeed.search_stock(kw),
                            self._on_search_result,
                            lambda e: self._status(f"搜索失败: {e}"))

    def _on_search_result(self, rows):
        if not rows:
            self._status("无匹配结果")
            return
        self.load(rows[0][0])    # 取第一条直接分析

    def _fetch_data(self, initial=False):
        """拉取 分时+日K 并全量分析（60s 轮询 / 手动加载）"""
        if self._data_loading or not self.code:
            return
        self._data_loading = True

        def worker():
            df, name, _ = datafeed.get_kline_real(self.code)
            df.attrs["code"], df.attrs["name"] = self.code, name
            trends, _tname, pre = datafeed.fetch_trends(self.code)
            rt = None
            try:
                rt = datafeed.fetch_realtime(self.code)
            except Exception:
                pass
            pr = predict(df)          # 历史同形态统计（后台线程算，不卡界面）
            lv = key_levels(df)
            return df, name, trends, pre, rt, pr, lv

        def done(payload):
            self._data_loading = False
            df, name, trends, pre, rt, pr, lv = payload
            if not pre and rt and rt.get("prev_close"):
                pre = rt["prev_close"]     # 接口缺昨收时用实时报价兜底
            self.daily, self.trends, self.pre_close = df, trends, pre
            self.predict, self.levels = pr, lv
            if rt:
                self.rt = rt
                self._update_header(rt)
            self._refresh_charts(name)
            self._recompute(full=True)
            if initial:
                self._toggle_auto()

        def err(e):
            self._data_loading = False
            self._status(f"数据加载失败: {e}（休市或网络问题，稍后自动重试）", C["down"])

        self.runner.run(worker, done, err)

    # ---------------------------------------------------------------- 刷新循环
    def _toggle_auto(self):
        for job in (self._price_job, self._data_job):
            if job:
                try:
                    self.after_cancel(job)
                except Exception:
                    pass
        self._price_job = self._data_job = None
        if self._auto.get():
            self._price_tick()
            self._data_job = self.after(30000, self._data_tick)

    def _price_tick(self):
        if not self._auto.get():
            return
        if self.code:
            self.runner.run(lambda: datafeed.fetch_realtime(self.code),
                            self._on_rt, lambda e: None)
        self._price_job = self.after(3000, self._price_tick)

    def _data_tick(self):
        if not self._auto.get():
            return
        self._fetch_data()
        self._data_job = self.after(30000, self._data_tick)

    def _on_rt(self, rt):
        """3秒档：更新报价头 + 用缓存数据轻量重算评分"""
        if not rt:
            return
        self.rt = rt
        self._update_header(rt)
        if self.daily is not None:
            self._recompute(full=False)

    # ---------------------------------------------------------------- 分析
    def _refresh_charts(self, name):
        t = self.trends
        self.times_chart.draw(t["time"].tolist(), t["close"].tolist(), t["avg"].tolist(),
                              t["volume"].tolist(), pre_close=self.pre_close,
                              title=f"{name} ({self.code}) 分时")
        d = self.daily
        self.kline_chart.draw_kline(d["date"].tolist(), d["open"].tolist(),
                                    d["high"].tolist(), d["low"].tolist(),
                                    d["close"].tolist(), d["volume"].tolist(),
                                    title=f"{name} ({self.code}) 日K · 自动更新",
                                    last_n=120)

    def _recompute(self, full=False):
        if self.daily is None:
            return
        res = analyze(self.daily, self.trends, self.rt)
        score, verdict = res["score"], res["verdict"]
        color = C["up"] if score >= 60 else (C["down"] if score <= 40 else C["fg"])
        self.lbl_score.config(text=str(score), fg=color)
        self.lbl_verdict.config(text=verdict, fg=color)

        if full:
            self.runner.run(datafeed.fetch_index_quotes, self._on_index, lambda e: None)
            self._render_predict()

        self.reason_tree.delete(*self.reason_tree.get_children())
        for kpi, val, d, desc in res["reasons"]:
            self.reason_tree.insert("", "end", values=(kpi, val, _DIR_TXT[d], desc),
                                    tags=(d,))

        self.signal_tree.delete(*self.signal_tree.get_children())
        arrow = {"up": "▲", "down": "▼", "risk": "⚠", "neutral": "•"}
        for t, text, d in res["signals"]:
            self.signal_tree.insert("", "end", values=(t, f"{arrow.get(d, '•')} {text}",
                                                       _DIR_TXT[d]), tags=(d,))
        if not res["signals"]:
            self.signal_tree.insert("", "end", values=("—", "暂无触发信号", "中性"),
                                    tags=("neutral",))

        if full:
            self._status(f"分析完成 · {dt.datetime.now():%H:%M:%S} 更新 · "
                         f"评分 {score}（{verdict}）")

    def _render_predict(self):
        """走势推演面板：历史同形态上涨概率 + 关键点位（只作统计参考）"""
        pr = self.predict
        st5 = None
        if pr and pr.get("stats") and pr["stats"].get(1):
            b = pr["bucket"]
            samp = pr["samples"]
            title = f"走势推演 · 历史同形态 {b[0]}~{b[1]} 分 · 样本 {samp} 次"
            if samp < 15:
                title += "（样本较少，参考性有限）"
            self.lbl_pred_title.config(text=title)

            def seg(st):
                return f"涨{st['up']:.0f}% 均{st['avg']:+.2f}%" if st else "无样本"

            self.lbl_pred.config(
                text=f"1日后 {seg(pr['stats'][1])}   3日后 {seg(pr['stats'][3])}   "
                     f"5日后 {seg(pr['stats'][5])}")
            up1 = pr["stats"][1]["up"] if pr["stats"][1] else 50
            color = C["up"] if up1 > 50 else (C["down"] if up1 < 50 else C["dim"])
            self.lbl_pred.config(fg=color)
            st5 = pr["stats"][5]
        else:
            self.lbl_pred_title.config(text="走势推演 · 历史同形态统计（非预测）")
            self.lbl_pred.config(text="数据不足，无法统计", fg=C["dim"])
        if self.levels:
            lv_txt = "   ".join(f"{t} {v:,.2f} ({d:+.1f}%)"
                                for t, v, d in self.levels if t in ("压力", "支撑"))
            worst = ""
            if st5 and pr and pr.get("samples", 0) >= 15:
                worst = f"   同形态5日最差 {st5['worst']:+.1f}%"
            self.lbl_levels.config(text=f"关键点位：{lv_txt}{worst}", fg=C["fg"])
        else:
            self.lbl_levels.config(text="关键点位：数据不足", fg=C["dim"])

    def _on_index(self, rows):
        parts = []
        for name, r in rows:
            if not r or r.get("pct") is None:
                continue
            parts.append(f"{name} {r['price']:,.2f} ({r['pct']:+.2f}%)")
        if parts:
            self.lbl_market.config(text="  ·  ".join(parts))

    def _update_header(self, rt):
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

        lb = rt.get("liangbi")
        tail = f"   量比 {lb:.2f}" if lb else ""
        self.lbl_detail.config(text=(f"今开 {f(rt.get('open'))}   最高 {f(rt.get('high'))}   "
                                     f"最低 {f(rt.get('low'))}   昨收 {f(rt.get('prev_close'))}"
                                     f"{tail}"))

    def _status(self, msg, color=None):
        self.lbl_status.config(text=msg, fg=color or C["dim"])
