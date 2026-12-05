# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""模拟券商：虚拟资金、A 股费率撮合、T+1 持仓管理。"""
from . import config
from .broker_base import BrokerBase, Position, Trade


def calc_fees(amount, side, commission_rate=config.COMMISSION_RATE,
              min_commission=config.MIN_COMMISSION,
              stamp_tax_rate=config.STAMP_TAX_RATE,
              transfer_rate=config.TRANSFER_FEE_RATE):
    """按 A 股费率计算费用：佣金双向（最低5元），印花税仅卖出，过户费双向"""
    fee = max(amount * commission_rate, min_commission) + amount * transfer_rate
    if side == "SELL":
        fee += amount * stamp_tax_rate
    return fee


class SimBroker(BrokerBase):
    """模拟券商实现。策略通过 buy/sell 下市价单，立即按当前价±滑点撮合。"""

    def __init__(self, initial_cash=config.INITIAL_CASH,
                 commission_rate=config.COMMISSION_RATE,
                 min_commission=config.MIN_COMMISSION,
                 stamp_tax_rate=config.STAMP_TAX_RATE,
                 transfer_rate=config.TRANSFER_FEE_RATE,
                 slippage=config.DEFAULT_SLIPPAGE,
                 t_plus_one=config.T_PLUS_ONE):
        self.initial_cash = float(initial_cash)
        self.cash = float(initial_cash)
        self.commission_rate = commission_rate
        self.min_commission = min_commission
        self.stamp_tax_rate = stamp_tax_rate
        self.transfer_rate = transfer_rate
        self.slippage = slippage
        self.t_plus_one = t_plus_one
        self.positions = {}      # code -> Position
        self.trades = []         # 成交记录 [Trade]
        self.rejected = []       # 废单记录 [(time, code, side, reason)]
        self.fee_total = 0.0

    # ---- 内部工具 ----
    def _fee(self, amount, side):
        return calc_fees(amount, side, self.commission_rate, self.min_commission,
                         self.stamp_tax_rate, self.transfer_rate)

    def _max_buy_qty(self, price):
        """按可用资金计算可买最大整手数量（含费用）"""
        if price <= 0:
            return 0
        per_share = price * (1 + self.commission_rate + self.transfer_rate)
        qty = int(self.cash // (per_share * config.LOT_SIZE)) * config.LOT_SIZE
        while qty >= config.LOT_SIZE:
            amount = price * qty
            if amount + self._fee(amount, "BUY") <= self.cash:
                return qty
            qty -= config.LOT_SIZE
        return 0

    # ---- 交易接口 ----
    def buy(self, code, price, qty=0, name="", time=""):
        fill = price * (1 + self.slippage) if self.slippage else price
        if qty == 0:                       # 全仓买入
            qty = self._max_buy_qty(fill)
        else:                              # 按手取整
            qty = int(qty // config.LOT_SIZE) * config.LOT_SIZE
        if qty < config.LOT_SIZE:
            self.rejected.append((time, code, "BUY", "资金不足或数量不足一手"))
            return None
        amount = fill * qty
        fee = self._fee(amount, "BUY")
        if amount + fee > self.cash + 1e-6:
            self.rejected.append((time, code, "BUY", "资金不足"))
            return None
        self.cash -= (amount + fee)
        self.fee_total += fee
        pos = self.positions.setdefault(code, Position(code=code, name=name))
        total_cost = pos.avg_cost * pos.qty + amount + fee
        pos.qty += qty
        pos.avg_cost = total_cost / pos.qty
        if not self.t_plus_one:
            pos.available += qty
        trade = Trade(time, code, name or pos.name, "BUY", round(fill, 4),
                      qty, round(amount, 2), round(fee, 2), 0.0)
        self.trades.append(trade)
        return trade

    def sell(self, code, price, qty=0, name="", time=""):
        pos = self.positions.get(code)
        if pos is None or pos.qty <= 0:
            self.rejected.append((time, code, "SELL", "无持仓"))
            return None
        fill = price * (1 - self.slippage) if self.slippage else price
        if qty == 0:
            qty = pos.available if self.t_plus_one else pos.qty
        else:
            qty = int(qty // config.LOT_SIZE) * config.LOT_SIZE
            if self.t_plus_one:
                qty = min(qty, pos.available)
        if qty < config.LOT_SIZE:
            self.rejected.append((time, code, "SELL",
                                  "可卖数量不足（T+1）" if self.t_plus_one else "数量不足一手"))
            return None
        amount = fill * qty
        fee = self._fee(amount, "SELL")
        pnl = (fill * qty - fee) - pos.avg_cost * qty   # 已实现盈亏
        self.cash += (amount - fee)
        self.fee_total += fee
        pos.qty -= qty
        pos.available = min(pos.available, pos.qty)
        if pos.qty == 0:
            del self.positions[code]
        trade = Trade(time, code, name or pos.name, "SELL", round(fill, 4),
                      qty, round(amount, 2), round(fee, 2), round(pnl, 2))
        self.trades.append(trade)
        return trade

    def settle_day(self):
        """新交易日：昨日买入解冻（T+1）"""
        for pos in self.positions.values():
            pos.available = pos.qty

    # ---- 查询接口 ----
    def query_positions(self):
        return [Position(**p.to_dict()) for p in self.positions.values()]

    def query_account(self, price_map):
        mv, cost = 0.0, 0.0
        for code, pos in self.positions.items():
            px = price_map.get(code, pos.avg_cost)
            mv += px * pos.qty
            cost += pos.avg_cost * pos.qty
        total = self.cash + mv
        return {"cash": self.cash, "market_value": mv, "total": total,
                "position_pnl": mv - cost,
                "total_return": (total / self.initial_cash - 1) if self.initial_cash else 0.0,
                "fee_total": self.fee_total}

    def equity(self, price_map):
        mv = 0.0
        for code, pos in self.positions.items():
            mv += price_map.get(code, pos.avg_cost) * pos.qty
        return self.cash + mv


if __name__ == "__main__":
    b = SimBroker(initial_cash=100000)
    t1 = b.buy("600519", 100.0, name="测试", time="2026-01-05")
    print("买入:", t1.to_dict() if t1 else None)
    print("T+1 当日卖出:", b.sell("600519", 101.0, time="2026-01-05"))
    b.settle_day()
    t2 = b.sell("600519", 102.0, time="2026-01-06")
    print("次日卖出:", t2.to_dict() if t2 else None)
    print("账户:", b.query_account({"600519": 102.0}))
