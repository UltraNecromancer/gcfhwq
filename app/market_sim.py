# free signals: https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""模拟行情引擎：历史行情回放 / 几何布朗运动随机行情。"""
import datetime as dt
import math
import random
from dataclasses import dataclass


@dataclass
class Bar:
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float

    def to_dict(self):
        return {"date": self.date, "open": self.open, "high": self.high,
                "low": self.low, "close": self.close, "volume": self.volume}


class ReplayMarket:
    """历史行情回放：从 start_i 开始逐根给出真实历史日 K（1 根 = 1 个模拟交易日）"""
    def __init__(self, df, start_i):
        self.df = df.reset_index(drop=True)
        self.i = int(start_i)
        self.start_i = int(start_i)

    def next_bar(self):
        if self.i >= len(self.df):
            return None
        r = self.df.iloc[self.i]
        self.i += 1
        return Bar(str(r["date"]), float(r["open"]), float(r["high"]),
                   float(r["low"]), float(r["close"]), float(r["volume"]))

    @property
    def total(self):
        return max(len(self.df) - self.start_i, 0)

    @property
    def done(self):
        return self.total - (self.i - self.start_i)


class GBMMarket:
    """随机行情：基于历史日波动率的几何布朗运动，1 根 K 线 = 1 个模拟交易日"""
    def __init__(self, last_price, daily_vol, volume_mean=60000.0,
                 begin_date=None):
        self.price = float(last_price)
        self.daily_vol = max(float(daily_vol), 0.004)
        self.volume_mean = max(float(volume_mean), 1000.0)
        self.date = begin_date or dt.date.today()
        self.step = 0

    def _next_biz_day(self):
        d = self.date + dt.timedelta(days=1)
        while d.weekday() >= 5:
            d += dt.timedelta(days=1)
        return d

    def next_bar(self):
        self.step += 1
        openp = self.price
        ret = random.gauss(0.0, self.daily_vol)
        self.price = max(openp * math.exp(ret), 0.01)
        close = self.price
        hi = max(openp, close) * (1 + abs(random.gauss(0, self.daily_vol / 3)))
        lo = min(openp, close) * (1 - abs(random.gauss(0, self.daily_vol / 3)))
        vol = int(max(100, self.volume_mean * math.exp(random.gauss(0, 0.4))))
        self.date = self._next_biz_day()
        return Bar(self.date.isoformat(), round(openp, 4), round(hi, 4),
                   round(lo, 4), round(close, 4), vol)

    @property
    def total(self):
        return -1  # 无限行情

    @property
    def done(self):
        return -1


def daily_volatility(df):
    """从历史日 K 估计日波动率"""
    s = df["close"].pct_change().dropna().tail(250)
    if len(s) < 10:
        return 0.02
    return float(s.std()) or 0.02


if __name__ == "__main__":
    import pandas as pd
    rows = [(f"2026-01-{d:02d}", 10 + d * 0.1, 10 + d * 0.1, 10.5 + d * 0.1,
             9.5 + d * 0.1, 60000) for d in range(1, 11)]
    df = pd.DataFrame(rows, columns=["date", "open", "close", "high", "low", "volume"])
    m = ReplayMarket(df, 3)
    bars = [m.next_bar() for _ in range(8)]
    print("[自测] 回放:", [b.date for b in bars], "最后None:", m.next_bar() is None)
    g = GBMMarket(100.0, 0.02)
    b = g.next_bar()
    print("[自测] GBM:", b.to_dict())
