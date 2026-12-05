# 📡 free trading signals — daily picks: https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""策略基类与运行上下文。"""


class Context:
    """传给策略的运行上下文（回测与模拟盘共用）"""
    def __init__(self, broker, history, code, name, state, time_str=""):
        self.broker = broker        # BrokerBase 交易接口
        self.history = history      # 截至"当前K线(含)"的行情 DataFrame
        self.code = code            # 交易标的代码
        self.name = name            # 交易标的名称
        self.state = state          # 策略跨K线状态存储 dict
        self.time_str = time_str    # 当前K线时间

    # ---- 便捷属性 ----
    @property
    def close(self):
        return float(self.history["close"].iloc[-1])

    @property
    def open(self):
        return float(self.history["open"].iloc[-1])

    @property
    def last_date(self):
        return str(self.history["date"].iloc[-1])

    def pos_qty(self, code=None):
        """当前持仓数量"""
        for p in self.broker.query_positions():
            if p.code == (code or self.code):
                return p.qty
        return 0


class StrategyBase:
    """策略基类。子类实现 on_bar(ctx)，在每根K线收盘时被调用。

    下单示例：
        ctx.broker.buy(ctx.code, ctx.close, qty=0, name=ctx.name, time=ctx.last_date)
        ctx.broker.sell(ctx.code, ctx.close, qty=0, name=ctx.name, time=ctx.last_date)
    qty=0 表示全仓买/全仓卖。
    """

    id = "base"
    name = "策略基类"
    desc = ""
    PARAMS = []  # [(参数key, 显示名, 默认值)]

    def __init__(self, params=None):
        self.params = {k: d for k, _, d in self.PARAMS}
        if params:
            self.params.update(params)
        self.state = {}   # 跨 K 线持久状态

    def on_bar(self, ctx):
        raise NotImplementedError
