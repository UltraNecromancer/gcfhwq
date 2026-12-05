# 📡 Signals → https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""模拟盘引擎：后台线程定时生成行情 → 策略决策 → 模拟撮合 → 快照推送界面。"""
import queue
import threading
import time

import pandas as pd

from .broker_sim import SimBroker
from .strategy_base import Context


class PaperEngine:
    """模拟盘运行引擎（一个实例交易一只股票的一个策略）

    用法：
        engine = PaperEngine(code, name, hist_df, market_sim, StrategyCls, params, ...)
        engine.start()
        每 250ms 从 engine.snapq 取快照刷新界面
    """

    def __init__(self, code, name, hist_df, market, strategy_cls, params=None,
                 initial_cash=1_000_000.0, t_plus_one=True, slippage=0.001,
                 interval=1.0):
        self.code = code
        self.name = name
        self.market = market
        self.interval = max(float(interval), 0.05)
        self.broker = SimBroker(initial_cash=initial_cash, slippage=slippage,
                                t_plus_one=t_plus_one)
        self.strategy = strategy_cls(params)
        self.history = hist_df.reset_index(drop=True).copy()
        self.snapq = queue.Queue(maxsize=4)
        self.status = "ready"          # ready/running/paused/finished/stopped/error
        self.error = ""
        self.equity_curve = []         # [(date, 总资产)]
        self._stop = threading.Event()
        self._pause = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    # ---- 控制接口 ----
    def start(self):
        self.status = "running"
        self._thread.start()

    def pause(self, on: bool):
        if on:
            self._pause.set()
            self.status = "paused"
        else:
            self._pause.clear()
            self.status = "running"

    def stop(self):
        self._stop.set()
        self._pause.clear()
        if self.status in ("running", "paused"):
            self.status = "stopped"

    # ---- 主循环 ----
    def _push(self, snap):
        try:
            if self.snapq.full():
                self.snapq.get_nowait()
            self.snapq.put_nowait(snap)
        except Exception:
            pass

    def _snapshot(self, bar, extra=None):
        acc = self.broker.query_account({self.code: bar.close})
        tail = self.history.tail(90)
        snap = {
            "status": self.status,
            "bar": bar.to_dict(),
            "progress": (self.market.i - self.market.start_i if hasattr(self.market, "i")
                         else self.market.step),
            "total": getattr(self.market, "total", -1),
            "account": acc,
            "positions": [p.to_dict() for p in self.broker.query_positions()],
            "trades": [t.to_dict() for t in self.broker.trades[-80:]],
            "rejected": list(self.broker.rejected[-10:]),
            "equity": self.equity_curve[-500:],
            "chart": {
                "date": tail["date"].tolist(),
                "open": tail["open"].tolist(),
                "high": tail["high"].tolist(),
                "low": tail["low"].tolist(),
                "close": tail["close"].tolist(),
                "volume": tail["volume"].tolist(),
            },
            "marks": [(t.time, t.side) for t in self.broker.trades[-200:]],
        }
        if extra:
            snap.update(extra)
        return snap

    def _run(self):
        prev_date = None
        try:
            # 先推一帧初始快照
            init_bar = self.market.next_bar() if len(self.history) == 0 else None
            if init_bar is not None:
                self._append(init_bar)
            last = self.history.iloc[-1]
            from .market_sim import Bar
            cur = Bar(str(last["date"]), float(last["open"]), float(last["high"]),
                      float(last["low"]), float(last["close"]), float(last["volume"]))
            self._push(self._snapshot(cur))

            while not self._stop.is_set():
                if self._pause.is_set():
                    time.sleep(0.15)
                    continue
                t0 = time.time()
                bar = self.market.next_bar()
                if bar is None:                       # 历史回放结束
                    self.status = "finished"
                    self._push(self._snapshot(cur, {"progress_text": "回放已结束"}))
                    break
                if prev_date is not None and bar.date != prev_date:
                    self.broker.settle_day()          # 跨日 T+1 解冻
                prev_date = bar.date
                self._append(bar)
                cur = bar
                ctx = Context(self.broker, self.history, self.code, self.name,
                              self.strategy.state, time_str=bar.date)
                try:
                    self.strategy.on_bar(ctx)
                except Exception as e:                # 策略异常不中断模拟
                    self.error = f"策略异常: {e}"
                self.equity_curve.append((bar.date, self.broker.equity({self.code: bar.close})))
                self._push(self._snapshot(cur))
                wait = self.interval - (time.time() - t0)
                if wait > 0:
                    time.sleep(wait)
        except Exception as e:
            self.status = "error"
            self.error = str(e)
            try:
                self._push({"status": "error", "error": str(e)})
            except Exception:
                pass

    def _append(self, bar):
        row = pd.DataFrame([bar.to_dict()])
        self.history = pd.concat([self.history, row], ignore_index=True)
