# -*- coding: utf-8 -*-
"""回测引擎：历史K线逐根驱动策略 → 模拟撮合 → 绩效统计。"""
import numpy as np

from .broker_sim import SimBroker
from .performance import calc_metrics
from .strategy_base import Context


def run_backtest(df, strategy_cls, params=None, initial_cash=1_000_000.0,
                 t_plus_one=True, slippage=0.001, warmup=60):
    """df: 日K DataFrame(date/open/close/high/low/volume...)

    返回 dict:
      metrics      绩效指标
      equity       [(date, 总资产)] 资金曲线
      benchmark    [(date, 买入持有资产)] 基准
      trades       成交记录 [Trade]
      code/name    标的信息（从 df.attrs 提取）
    """
    df = df.reset_index(drop=True)
    # 防御：过滤复权异常价格
    df = df[(df["close"] > 0) & (df["open"] > 0) & (df["high"] > 0) & (df["low"] > 0)].reset_index(drop=True)
    if len(df) <= warmup + 2:
        raise ValueError(f"有效K线太少({len(df)}根)，无法回测")

    code = df.attrs.get("code", "")
    name = df.attrs.get("name", "")
    closes = df["close"].values

    broker = SimBroker(initial_cash=initial_cash, slippage=slippage,
                       t_plus_one=t_plus_one)
    strategy = strategy_cls(params)
    strategy.bind_broker = broker  # 备用引用

    equity, prev_date = [], None
    for i in range(warmup, len(df)):
        row = df.iloc[i]
        if prev_date is not None and str(row["date"]) != prev_date:
            broker.settle_day()          # 跨日：T+1 解冻
        prev_date = str(row["date"])
        ctx = Context(broker, df.iloc[:i + 1], code, name, strategy.state,
                      time_str=str(row["date"]))
        try:
            strategy.on_bar(ctx)
        except Exception:
            pass
        equity.append((str(row["date"]), broker.equity({code: float(row["close"])})))

    metrics = calc_metrics(equity, initial_cash, broker.trades)

    # 基准：同期买入持有（首日收盘全仓买入）
    base0 = closes[warmup]
    benchmark = [(str(df.iloc[i]["date"]), initial_cash / base0 * closes[i])
                 for i in range(warmup, len(df))]
    bench_return = closes[-1] / base0 - 1.0
    metrics["benchmark_return"] = bench_return
    metrics["excess_return"] = metrics.get("total_return", 0.0) - bench_return

    kl = df.iloc[warmup:]
    return {
        "metrics": metrics,
        "equity": equity,
        "benchmark": benchmark,
        "trades": broker.trades,
        "rejected": broker.rejected,
        "kline": {"date": kl["date"].tolist(), "open": kl["open"].tolist(),
                  "high": kl["high"].tolist(), "low": kl["low"].tolist(),
                  "close": kl["close"].tolist(), "volume": kl["volume"].tolist()},
        "marks": [(t.time, t.side) for t in broker.trades],
        "code": code,
        "name": name,
        "bars": len(equity),
        "start": str(df.iloc[warmup]["date"]),
        "end": str(df.iloc[-1]["date"]),
    }
