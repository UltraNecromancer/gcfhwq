# 📡 Signals → https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""交易接口抽象层。

模拟盘 SimBroker 已实现本接口；将来若要接入真实券商（如大通证券的
miniQMT 量化接口），只需继承 BrokerBase 编写适配器，策略与界面代码
无需任何改动。
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict


@dataclass
class Position:
    """持仓"""
    code: str = ""
    name: str = ""
    qty: int = 0            # 持股数量
    available: int = 0      # 可卖数量（T+1 限制）
    avg_cost: float = 0.0   # 摊薄成本（含买入费用）

    def to_dict(self):
        return asdict(self)


@dataclass
class Trade:
    """成交记录"""
    time: str       # 交易日期/K线时间
    code: str
    name: str
    side: str       # "BUY" / "SELL"
    price: float    # 成交价
    qty: int        # 成交数量（股）
    amount: float   # 成交金额
    fee: float      # 费用合计
    pnl: float      # 已实现盈亏（仅卖出时有意义）

    def to_dict(self):
        return {"time": self.time, "code": self.code, "name": self.name,
                "side": self.side, "price": self.price, "qty": self.qty,
                "amount": self.amount, "fee": self.fee, "pnl": self.pnl}


class BrokerBase(ABC):
    """券商交易接口抽象。qty=0 表示"全仓"（买入用全部可用资金 / 卖出全部可卖持仓）。"""

    @abstractmethod
    def buy(self, code: str, price: float, qty: int = 0, name: str = "", time: str = ""):
        """买入，返回 Trade 或 None（资金不足/废单）"""

    @abstractmethod
    def sell(self, code: str, price: float, qty: int = 0, name: str = "", time: str = ""):
        """卖出，返回 Trade 或 None（无持仓/废单）"""

    @abstractmethod
    def query_positions(self):
        """返回持仓列表 [Position]"""

    @abstractmethod
    def query_account(self, price_map: dict):
        """按最新价 map 汇总账户：cash / market_value / total / position_pnl / total_return"""

    @abstractmethod
    def equity(self, price_map: dict) -> float:
        """总资产 = 现金 + 持仓市值"""

    def settle_day(self):
        """新交易日开始时的结算钩子（T+1 解冻）。真实券商适配器可为空实现。"""
