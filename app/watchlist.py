# 📡 Signals → https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""自选股列表持久化（data/watchlist.json）"""
import json
import os

from . import config

_PATH = os.path.join(config.DATA_DIR, "watchlist.json")
DEFAULT = ["600519", "000001", "300750", "601318", "600036"]


def load():
    try:
        with open(_PATH, "r", encoding="utf-8") as f:
            codes = json.load(f)
        if isinstance(codes, list) and codes:
            return [str(c) for c in codes]
    except Exception:
        pass
    return list(DEFAULT)


def save(codes):
    try:
        with open(_PATH, "w", encoding="utf-8") as f:
            json.dump([str(c) for c in codes], f, ensure_ascii=False)
    except Exception:
        pass
