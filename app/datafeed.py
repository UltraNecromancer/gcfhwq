# free signals: https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""行情数据层：东方财富公开行情接口（标准库 urllib 直连，无第三方依赖）
+ 本地 CSV 缓存 + 断网自动降级（缓存 / 内置模拟数据）。
"""
import datetime as dt
import json
import math
import os
import random
import time
import urllib.request

import pandas as pd

from . import config

_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
    "Referer": "https://quote.eastmoney.com/",
}

KLINE_COLS = ["date", "open", "close", "high", "low", "volume",
              "amount", "amplitude", "pct_chg", "chg", "turnover"]

_POPULAR = [
    ("600519", "贵州茅台"), ("000001", "平安银行"), ("300750", "宁德时代"),
    ("601318", "中国平安"), ("000858", "五粮液"), ("600036", "招商银行"),
    ("002594", "比亚迪"), ("601127", "赛力斯"), ("688981", "中芯国际"),
    ("601988", "中国银行"),
]


def _get_json(url, timeout=None):
    req = urllib.request.Request(url, headers=_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout or config.NET_TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8", "ignore"))


def secid(code: str) -> str:
    """东方财富市场代码：沪市 1.XXXXXX，深市/北交所 0.XXXXXX"""
    c = str(code).strip()
    return ("1." if c.startswith(("6", "9", "5")) else "0.") + c


def _norm_date(s):
    """兼容 20240101 / 2024-01-01 两种写法"""
    s = str(s).strip().replace("/", "-")
    if "-" in s:
        return s
    return f"{s[:4]}-{s[4:6]}-{s[6:8]}" if len(s) == 8 else s


# ---------------------------------------------------------------- K 线数据

def fetch_kline(code, klt=101, fqt=1, beg="19900101", end="20500101"):
    """拉取全部日 K（klt: 101=日线）。返回 (DataFrame, 股票名称)"""
    url = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?"
           f"secid={secid(code)}&fields1=f1,f2,f3,f4,f5,f6"
           "&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61"
           f"&klt={klt}&fqt={fqt}&beg={beg}&end={end}")
    data = _get_json(url).get("data") or {}
    lines = data.get("klines") or []
    if not lines:
        raise RuntimeError(f"接口未返回 {code} 的K线数据")
    rows = [ln.split(",") for ln in lines]
    df = pd.DataFrame(rows, columns=KLINE_COLS)
    for col in KLINE_COLS[1:]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    name = str(data.get("name") or code)
    return df, name


def _cache_path(code, klt, fqt):
    return os.path.join(config.CACHE_DIR, f"kline_{code}_{klt}_{fqt}.csv")


def _meta_load():
    try:
        with open(os.path.join(config.CACHE_DIR, "meta.json"), "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _meta_save(meta):
    try:
        with open(os.path.join(config.CACHE_DIR, "meta.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False)
    except Exception:
        pass


def demo_kline(code, n=320):
    """断网降级：生成几何布朗运动模拟日 K（保证软件离线可用）"""
    price, last = 10.0 + (int(code) % 90), None
    vol = 0.02
    days = []
    d = dt.date.today()
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d)
        d -= dt.timedelta(days=1)
    days.reverse()
    rows = []
    for i, d in enumerate(days):
        openp = price
        price = max(openp * math.exp(random.gauss(0, vol)), 0.5)
        hi = max(openp, price) * (1 + abs(random.gauss(0, vol / 2)))
        lo = min(openp, price) * (1 - abs(random.gauss(0, vol / 2)))
        v = int(max(100, 60000 * math.exp(random.gauss(0, 0.35))))
        rows.append((d.isoformat(), round(openp, 2), round(price, 2),
                     round(hi, 2), round(lo, 2), v, v * price, 0, 0, 0, 0))
    df = pd.DataFrame(rows, columns=KLINE_COLS)
    return df


def get_kline(code, beg="19900101", end="20500101", klt=101, fqt=2):
    """带缓存的日 K 获取（默认后复权 fqt=2，收益率正确、无负价）。
    返回 (df, name, source)；source: eastmoney/cache/demo"""
    today = dt.date.today().isoformat()
    key = f"{code}_{klt}_{fqt}"
    meta = _meta_load()

    # 1) 今日已抓取过 → 直接用缓存
    if meta.get(key, {}).get("day") == today:
        p = _cache_path(code, klt, fqt)
        if os.path.exists(p):
            try:
                df = pd.read_csv(p, dtype={"date": str})
                if len(df):
                    return _sanitize(_slice(df, beg, end)), meta[key].get("name", code), "cache"
            except Exception:
                pass

    # 2) 联网抓取并写缓存
    try:
        df, name = fetch_kline(code, klt, fqt)
        try:
            df.to_csv(_cache_path(code, klt, fqt), index=False)
            meta[key] = {"day": today, "name": name}
            _meta_save(meta)
        except Exception:
            pass
        return _sanitize(_slice(df, beg, end)), name, "eastmoney"
    except Exception:
        # 3) 断网 → 旧缓存 → 内置模拟数据
        p = _cache_path(code, klt, fqt)
        if os.path.exists(p):
            try:
                df = pd.read_csv(p, dtype={"date": str})
                if len(df):
                    return _sanitize(_slice(df, beg, end)), meta.get(key, {}).get("name", code), "cache"
            except Exception:
                pass
        return demo_kline(code), code, "demo"


def _slice(df, beg, end):
    b, e = _norm_date(beg), _norm_date(end)
    out = df[(df["date"] >= b) & (df["date"] <= e)].reset_index(drop=True)
    return out if len(out) else df.reset_index(drop=True)


def _sanitize(df):
    """过滤复权异常价格(<=0)及 OHLC 缺失的 K 线"""
    cols = ["open", "close", "high", "low"]
    for c in cols:
        df = df[df[c].notna()]
    return df[(df[cols] > 0).all(axis=1)].reset_index(drop=True)


def scale_prices(df, factor):
    """按系数整体缩放价格列（收益率不变，用于把后复权价格映射到真实价附近）"""
    if factor and factor > 0 and abs(factor - 1.0) > 1e-9:
        for c in ("open", "close", "high", "low"):
            df[c] = df[c] * factor
    return df


def get_kline_real(code, beg="19900101", end=None):
    """回测/模拟盘专用：后复权日K + 按最新真实价整体缩放。
    收益率正确，且显示价格贴近真实行情。"""
    df, name, src = get_kline(code, beg=beg, end=end or "20500101", fqt=2)
    try:
        rt = fetch_realtime(code)
        last = float(df["close"].iloc[-1])
        if rt.get("price") and last > 0:
            df = scale_prices(df, float(rt["price"]) / last)
    except Exception:
        pass
    return df, name, src


# ---------------------------------------------------------------- 股票列表 / 搜索

def fetch_stock_list():
    """全部 A 股代码表 [(code, name)]"""
    out, pn = [], 1
    while pn <= 60:
        url = ("https://push2.eastmoney.com/api/qt/clist/get?"
               f"pn={pn}&pz=200&po=1&np=1&fltt=2&invt=2&fid=f12"
               "&fs=m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23,m:0+t:81+s:2048"
               "&fields=f12,f14")
        d = _get_json(url).get("data") or {}
        diff = d.get("diff") or []
        if isinstance(diff, dict):
            diff = list(diff.values())
        if not diff:
            break
        for it in diff:
            out.append((str(it.get("f12")), str(it.get("f14"))))
        total = int(d.get("total") or 0)
        if total and len(out) >= total:
            break
        pn += 1
    return out


def get_stock_list():
    """带缓存的 A 股列表；失败时返回内置常用股"""
    p = os.path.join(config.CACHE_DIR, "stock_list.csv")
    today = dt.date.today().isoformat()
    meta = _meta_load()
    if meta.get("stock_list", {}).get("day") == today and os.path.exists(p):
        try:
            df = pd.read_csv(p, dtype=str)
            return list(zip(df["code"], df["name"]))
        except Exception:
            pass
    try:
        lst = fetch_stock_list()
        if lst:
            pd.DataFrame(lst, columns=["code", "name"]).to_csv(p, index=False)
            meta["stock_list"] = {"day": today}
            _meta_save(meta)
            return lst
    except Exception:
        pass
    if os.path.exists(p):
        try:
            df = pd.read_csv(p, dtype=str)
            return list(zip(df["code"], df["name"]))
        except Exception:
            pass
    return list(_POPULAR)


def search_stock(keyword):
    """按代码/名称模糊搜索，返回 [(code, name)] 最多 50 条"""
    kw = str(keyword).strip()
    if not kw:
        return []
    return [(c, n) for c, n in get_stock_list() if kw in c or kw in n][:50]


# ---------------------------------------------------------------- 实时行情

def fetch_realtime(code):
    """实时快照（盘中返回最新价，收盘后返回当日收盘）"""
    url = ("https://push2.eastmoney.com/api/qt/stock/get?"
           f"secid={secid(code)}&fltt=2&invt=2"
           "&fields=f43,f44,f45,f46,f47,f48,f50,f57,f58,f60,f86,f116,f117,"
           "f127,f162,f163,f164,f167,f168,f169,f170")
    d = _get_json(url).get("data") or {}

    def num(k):
        try:
            return float(d.get(k))
        except (TypeError, ValueError):
            return None

    ts = num("f86")
    qtime = dt.datetime.fromtimestamp(int(ts)).strftime("%Y-%m-%d %H:%M") if ts else ""
    price = num("f43")
    prev = num("f60")
    pct = num("f170")
    if pct is None and price is not None and prev:
        pct = (price / prev - 1) * 100
    industry = str(d.get("f127") or "").strip()
    return {"code": str(d.get("f57") or code), "name": str(d.get("f58") or ""),
            "price": price, "open": num("f46"), "high": num("f44"),
            "low": num("f45"), "volume": num("f47"), "amount": num("f48"),
            "liangbi": num("f50"),
            "mv_total": num("f116"), "mv_float": num("f117"),
            "pe_dyn": num("f162"), "pe_static": num("f163"), "pe_ttm": num("f164"),
            "pb": num("f167"), "turnover": num("f168"),
            "industry": industry,
            "prev_close": prev, "pct": pct, "time": qtime}


# ---------------------------------------------------------------- 分时数据

TREND_COLS = ["time", "open", "close", "high", "low", "volume", "amount", "avg"]

INDEX_SECIDS = [("1.000001", "上证指数"), ("0.399001", "深证成指"),
                ("0.399006", "创业板指"), ("1.000300", "沪深300")]


def fetch_trends(code, ndays=1):
    """当日 1 分钟分时数据。返回 (df[time/open/close/high/low/volume/amount/avg], 名称, 昨收)"""
    url = ("https://push2his.eastmoney.com/api/qt/stock/trends2/get?"
           f"secid={secid(code)}&fields1=f1,f2,f3,f4,f5,f6"
           "&fields2=f51,f52,f53,f54,f55,f56,f57,f58&iscr=0"
           f"&ndays={ndays}")
    data = _get_json(url).get("data") or {}
    lines = data.get("trends") or []
    if not lines:
        raise RuntimeError(f"接口未返回 {code} 的分时数据")
    rows = [ln.split(",") for ln in lines]
    df = pd.DataFrame(rows, columns=TREND_COLS)
    for c in TREND_COLS[1:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    name = str(data.get("name") or code)
    pre = data.get("preClose") or data.get("prePrice")
    try:
        pre = float(pre) if pre else 0.0
    except (TypeError, ValueError):
        pre = 0.0
    return df, name, pre


# ---------------------------------------------------------------- 批量行情

def _batch_by_secids(secid_list):
    """按 secid 列表批量拉实时行情"""
    if not secid_list:
        return []
    url = ("https://push2.eastmoney.com/api/qt/ulist.np/get?"
           "fltt=2&invt=2"
           "&fields=f2,f3,f4,f5,f6,f10,f12,f13,f14,f15,f16,f17,f18"
           f"&secids={','.join(secid_list)}")
    d = _get_json(url).get("data") or {}
    diff = d.get("diff") or []
    if isinstance(diff, dict):
        diff = list(diff.values())
    out = []
    for it in diff:
        def num(k, _it=it):
            try:
                return float(_it.get(k))
            except (TypeError, ValueError):
                return None
        out.append({"code": str(it.get("f12") or ""), "name": str(it.get("f14") or ""),
                    "price": num("f2"), "pct": num("f3"), "chg": num("f4"),
                    "volume": num("f5"), "amount": num("f6"),
                    "high": num("f15"), "low": num("f16"), "open": num("f17"),
                    "prev_close": num("f18"), "liangbi": num("f10")})
    return out


def fetch_realtime_batch(codes):
    """多只股票批量实时行情（自选监控用）"""
    if not codes:
        return []
    return _batch_by_secids([secid(c) for c in codes])


def fetch_index_quotes():
    """主要指数实时行情 [(名称, dict)]"""
    rows = _batch_by_secids([s for s, _ in INDEX_SECIDS])
    out = []
    for sec, name in INDEX_SECIDS:
        code = sec.split(".")[1]
        row = next((r for r in rows if r["code"] == code), None)
        out.append((name, row))
    return out


if __name__ == "__main__":
    df, name, src = get_kline("600519")
    print(f"[自测] {name} 日K: {len(df)} 根, 数据源={src}")
    print(df.tail(3).to_string())
    print("[自测] 搜索'茅台':", search_stock("茅台")[:5])
    try:
        q = fetch_realtime("600519")
        print("[自测] 实时行情:", q)
    except Exception as e:
        print("[自测] 实时行情失败(可离线):", e)
