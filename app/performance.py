# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""绩效指标计算。"""
import math

import numpy as np


def calc_metrics(equity, initial_cash, trades=None):
    """equity: [(date, value), ...] 资金曲线；trades: [Trade] 成交记录"""
    trades = trades or []
    if not equity:
        return {}
    vals = np.array([v for _, v in equity], dtype=float)
    n = len(vals)
    final = vals[-1]
    total_return = final / initial_cash - 1.0
    annual = (final / initial_cash) ** (252.0 / max(n, 1)) - 1.0 if initial_cash else 0.0

    # 最大回撤
    peak = np.maximum.accumulate(vals)
    dd = vals / peak - 1.0
    max_dd = float(dd.min()) if n else 0.0

    # 夏普比率（日收益年化）
    rets = np.diff(vals) / vals[:-1] if n > 1 else np.array([0.0])
    std = float(rets.std())
    sharpe = float(rets.mean() / std * math.sqrt(252)) if std > 1e-12 else 0.0

    # 胜率（按卖出批次统计已实现盈亏）
    sells = [t for t in trades if t.side == "SELL"]
    wins = [t for t in sells if t.pnl > 0]
    losses = [t for t in sells if t.pnl <= 0]
    win_rate = len(wins) / len(sells) if sells else 0.0
    gross_win = sum(t.pnl for t in wins)
    gross_loss = abs(sum(t.pnl for t in losses))
    profit_factor = gross_win / gross_loss if gross_loss > 1e-9 else (float("inf") if gross_win > 0 else 0.0)

    return {
        "n_bars": n,
        "initial_cash": initial_cash,
        "final_cash": final,
        "total_return": total_return,
        "annual_return": annual,
        "max_drawdown": max_dd,
        "sharpe": sharpe,
        "n_trades": len(sells),
        "n_buy": sum(1 for t in trades if t.side == "BUY"),
        "win_rate": win_rate,
        "profit_factor": profit_factor,
        "gross_win": gross_win,
        "gross_loss": gross_loss,
        "total_fee": sum(t.fee for t in trades),
    }


def fmt_metrics(m):
    """指标转展示字符串"""
    if not m:
        return {}
    pf = m["profit_factor"]
    return {
        "初始资金": f"{m['initial_cash']:,.0f}",
        "期末资产": f"{m['final_cash']:,.2f}",
        "总收益率": f"{m['total_return'] * 100:+.2f}%",
        "年化收益率": f"{m['annual_return'] * 100:+.2f}%",
        "最大回撤": f"{m['max_drawdown'] * 100:.2f}%",
        "夏普比率": f"{m['sharpe']:.2f}",
        "完成交易次数": f"{m['n_trades']}",
        "买入次数": f"{m['n_buy']}",
        "胜率": f"{m['win_rate'] * 100:.1f}%",
        "盈亏比": "∞" if pf == float("inf") else f"{pf:.2f}",
        "累计费用": f"{m['total_fee']:,.2f}",
    }
