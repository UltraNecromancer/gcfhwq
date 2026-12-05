# 📡 free trading signals — daily picks: https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""技术指标计算（基于 pandas Series）"""
import numpy as np


def SMA(series, n):
    """简单移动平均"""
    return series.rolling(int(n), min_periods=int(n)).mean()


def EMA(series, n):
    """指数移动平均"""
    return series.ewm(span=int(n), adjust=False).mean()


def MACD(close, fast=12, slow=26, signal=9):
    """MACD 指标：返回 (DIF, DEA, 柱状 HIST)"""
    dif = EMA(close, fast) - EMA(close, slow)
    dea = EMA(dif, signal)
    hist = (dif - dea) * 2.0
    return dif, dea, hist


def RSI(close, n=14):
    """RSI 相对强弱指标（Wilder 平滑）"""
    diff = close.diff()
    up = diff.clip(lower=0.0)
    down = (-diff).clip(lower=0.0)
    avg_up = up.ewm(alpha=1.0 / n, adjust=False).mean()
    avg_down = down.ewm(alpha=1.0 / n, adjust=False).mean()
    rs = avg_up / avg_down.replace(0.0, np.nan)
    out = 100.0 - 100.0 / (1.0 + rs)
    return out.fillna(50.0)


def ATR(high, low, close, n=14):
    """真实波幅均值"""
    import pandas as pd
    prev_close = close.shift(1)
    tr = pd.concat([high - low,
                    (high - prev_close).abs(),
                    (low - prev_close).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1.0 / n, adjust=False).mean()


def KDJ(high, low, close, n=9, m1=3, m2=3):
    """KDJ 随机指标，返回 (K, D, J)"""
    import numpy as np
    ln = low.rolling(int(n)).min()
    hn = high.rolling(int(n)).max()
    rsv = ((close - ln) / (hn - ln).replace(0, np.nan) * 100).fillna(50.0)
    k = rsv.ewm(alpha=1.0 / m1, adjust=False).mean()
    d = k.ewm(alpha=1.0 / m2, adjust=False).mean()
    j = 3 * k - 2 * d
    return k, d, j


def BOLL(close, n=20, k=2):
    """布林通道，返回 (上轨, 中轨, 下轨)"""
    mid = SMA(close, n)
    std = close.rolling(int(n)).std()
    return mid + k * std, mid, mid - k * std


def cross_over(a, b):
    """a 上穿 b（本根 a>b 且上一根 a<=b）"""
    return (a > b) & (a.shift(1) <= b.shift(1))


def cross_under(a, b):
    """a 下穿 b"""
    return (a < b) & (a.shift(1) >= b.shift(1))
