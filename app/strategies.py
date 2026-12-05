# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""内置策略：双均线 / MACD / 网格交易 / RSI。"""
from .indicators import SMA, MACD as _macd, RSI as _rsi
from .strategy_base import StrategyBase


def _order(ctx, side, price):
    fn = ctx.broker.buy if side == "BUY" else ctx.broker.sell
    fn(ctx.code, price, qty=0, name=ctx.name, time=ctx.last_date)


class MAStrategy(StrategyBase):
    """双均线策略：短期均线上穿长期均线(金叉)全仓买入，下穿(死叉)清仓卖出。"""
    id = "ma_cross"
    name = "双均线"
    desc = "金叉买入、死叉卖出，趋势跟踪"
    PARAMS = [("fast", "短期均线天数", 5), ("slow", "长期均线天数", 20)]

    def on_bar(self, ctx):
        p = self.params
        c = ctx.history["close"]
        if len(c) < int(p["slow"]) + 2:
            return
        fast, slow = SMA(c, p["fast"]), SMA(c, p["slow"])
        f0, f1 = fast.iloc[-1], fast.iloc[-2]
        s0, s1 = slow.iloc[-1], slow.iloc[-2]
        if any(v != v for v in (f0, f1, s0, s1)):   # NaN
            return
        price = ctx.close
        if f0 > s0 and f1 <= s1 and ctx.pos_qty() == 0:
            _order(ctx, "BUY", price)
        elif f0 < s0 and f1 >= s1 and ctx.pos_qty() > 0:
            _order(ctx, "SELL", price)


class MACDStrategy(StrategyBase):
    """MACD策略：DIF 上穿 DEA(金叉)买入，下穿(死叉)卖出。"""
    id = "macd"
    name = "MACD"
    desc = "DIF/DEA 金叉死叉趋势交易"
    PARAMS = [("fast", "快线EMA", 12), ("slow", "慢线EMA", 26), ("signal", "信号线", 9)]

    def on_bar(self, ctx):
        p = self.params
        c = ctx.history["close"]
        if len(c) < int(p["slow"]) + int(p["signal"]) + 2:
            return
        dif, dea, _ = _macd(c, p["fast"], p["slow"], p["signal"])
        d0, d1 = dif.iloc[-1], dif.iloc[-2]
        e0, e1 = dea.iloc[-1], dea.iloc[-2]
        if any(v != v for v in (d0, d1, e0, e1)):
            return
        price = ctx.close
        if d0 > e0 and d1 <= e1 and ctx.pos_qty() == 0:
            _order(ctx, "BUY", price)
        elif d0 < e0 and d1 >= e1 and ctx.pos_qty() > 0:
            _order(ctx, "SELL", price)


class GridStrategy(StrategyBase):
    """网格交易：空仓时以现价重新锚定基准；每下跌 X% 买入一份，
    每份涨幅达 2X% 卖出该份。震荡行情中持续低买高卖，仓位上限 max_grids 份。
    """
    id = "grid"
    name = "网格交易"
    desc = "逢跌分批买、逢涨分批卖，适合震荡市"
    PARAMS = [("grid_pct", "网格间距%", 2.0),
              ("max_grids", "最大网格份数", 5),
              ("qty_per_grid", "每份股数", 200)]

    def on_bar(self, ctx):
        p = self.params
        step_pct = float(p["grid_pct"]) / 100.0
        max_grids = max(1, int(p["max_grids"]))
        qty = int(p["qty_per_grid"])
        price = ctx.close
        st = self.state
        lots = st.setdefault("open_lots", [])
        base = st.setdefault("base", price)   # 首根K线锚定基准价

        # 1) 卖出：某批次涨幅达到 2*step 即卖出该批
        sold = False
        keep = []
        for buy_price in lots:
            if price >= buy_price * (1 + 2 * step_pct):
                ctx.broker.sell(ctx.code, price, qty=qty, name=ctx.name,
                                time=ctx.last_date)
                sold = True
            else:
                keep.append(buy_price)
        st["open_lots"] = lots = keep
        if sold and not lots:
            st["base"] = base = price         # 本根清仓 → 以现价重新锚定

        # 2) 买入：价格跌至基准*(1 - (已有份数+1)*step) 时补一份
        if len(lots) < max_grids and qty >= 100:
            trigger = base * (1 - step_pct * (len(lots) + 1))
            if price <= trigger:
                trade = ctx.broker.buy(ctx.code, price, qty=qty, name=ctx.name,
                                       time=ctx.last_date)
                if trade:
                    lots.append(trade.price)


class RSIStrategy(StrategyBase):
    """RSI策略：RSI 自超卖区上穿阈值买入，自超买区下穿阈值卖出。"""
    id = "rsi"
    name = "RSI 逆势"
    desc = "超卖买入、超买卖出，均值回归"
    PARAMS = [("period", "RSI周期", 14), ("buy_th", "超卖阈值", 30), ("sell_th", "超买阈值", 70)]

    def on_bar(self, ctx):
        p = self.params
        c = ctx.history["close"]
        if len(c) < int(p["period"]) + 2:
            return
        r = _rsi(c, p["period"])
        r0, r1 = r.iloc[-1], r.iloc[-2]
        if any(v != v for v in (r0, r1)):
            return
        price = ctx.close
        buy_th, sell_th = float(p["buy_th"]), float(p["sell_th"])
        if r1 < buy_th <= r0 and ctx.pos_qty() == 0:
            _order(ctx, "BUY", price)
        elif r1 > sell_th >= r0 and ctx.pos_qty() > 0:
            _order(ctx, "SELL", price)


STRATEGIES = [MAStrategy, MACDStrategy, GridStrategy, RSIStrategy]


def find_strategy(sid):
    for cls in STRATEGIES:
        if cls.id == sid:
            return cls
    raise KeyError(f"未知策略: {sid}")


if __name__ == "__main__":
    for cls in STRATEGIES:
        print(f"[自测] {cls.name}({cls.id}) 参数: {[(l, d) for _, l, d in cls.PARAMS]}")
