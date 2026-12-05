# free signals: https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""青山数股 - 全局配置"""
import os
import sys

if getattr(sys, "frozen", False):
    # PyInstaller 打包后：可写数据放 exe 旁边，只读资源在解包目录(_MEIPASS)
    APP_DIR = os.path.dirname(os.path.abspath(sys.executable))
    RESOURCE_DIR = getattr(sys, "_MEIPASS", APP_DIR)
else:
    APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    RESOURCE_DIR = APP_DIR

BASE_DIR = APP_DIR  # 兼容旧引用


def _ensure_dir(path, fallback_name="青山数股"):
    """创建目录；无写权限时回退到 用户文档目录（如 exe 放在 Program Files）"""
    try:
        os.makedirs(path, exist_ok=True)
        return path
    except OSError:
        alt = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")),
                           fallback_name, os.path.basename(path) or path[-6:])
        os.makedirs(alt, exist_ok=True)
        return alt


DATA_DIR = _ensure_dir(os.path.join(APP_DIR, "data"))
CACHE_DIR = _ensure_dir(os.path.join(DATA_DIR, "cache"))
RECORD_DIR = _ensure_dir(os.path.join(DATA_DIR, "records"))

APP_NAME = "青山数股"
VERSION = "2.0.0"

# ---- 模拟账户 ----
INITIAL_CASH = 1_000_000.0          # 初始资金 100 万（虚拟）

# ---- 交易费用（模拟，与 A 股实际费率一致） ----
COMMISSION_RATE = 0.00025           # 佣金 万2.5（双向）
MIN_COMMISSION = 5.0                # 单笔最低佣金 5 元
STAMP_TAX_RATE = 0.0005             # 印花税 万5（仅卖出）
TRANSFER_FEE_RATE = 0.00001         # 过户费 万0.1（双向）
DEFAULT_SLIPPAGE = 0.001            # 默认滑点 0.1%（市价单成交偏差）
LOT_SIZE = 100                      # A 股一手 100 股

T_PLUS_ONE = True                   # T+1：当日买入次日才可卖出
WARMUP_BARS = 60                    # 指标预热 K 线数量
NET_TIMEOUT = 10                    # 网络请求超时（秒）
