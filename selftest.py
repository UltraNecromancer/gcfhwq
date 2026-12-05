# -*- coding: utf-8 -*-
"""青山数股 v2 - 命令行自测：数据层 / 分析引擎 / 自选持久化"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app.config as config
from app import datafeed, watchlist
from app.analyzer import analyze, key_levels, predict

PASS, FAIL = [], []


def check(title, fn):
    try:
        detail = fn()
        PASS.append(title)
        print(f"[通过] {title}  {detail or ''}")
    except Exception as e:
        FAIL.append((title, str(e)))
        print(f"[失败] {title}  ->  {e}")


def test_kline():
    df, name, src = datafeed.get_kline_real("600519")
    assert len(df) > 100, f"K线过少: {len(df)}"
    return f"{name} {len(df)}根日K 源={src} 最新={df.iloc[-1]['date']} 收盘={df.iloc[-1]['close']:.2f}"


def test_trends():
    df, name, pre = datafeed.fetch_trends("600519")
    assert len(df) > 30, f"分时过少: {len(df)}"
    return f"{name} {len(df)}根1分钟 分时 昨收={pre} 最后={df.iloc[-1]['time']} 价={df.iloc[-1]['close']}"


def test_batch():
    rows = datafeed.fetch_realtime_batch(["600519", "000001"])
    assert len(rows) == 2 and rows[0]["price"], "批量行情异常"
    return " | ".join(f"{r['name']}{r['price']}({r['pct']:+.2f}%)量比{r['liangbi']}" for r in rows)


def test_index():
    idx = datafeed.fetch_index_quotes()
    ok = [(n, r) for n, r in idx if r]
    assert ok, "指数行情为空"
    return " | ".join(f"{n} {r['price']:.2f}({r['pct']:+.2f}%)" for n, r in ok[:3])


def test_analyzer():
    daily, name, _ = datafeed.get_kline_real("600519")
    trends, _, pre = datafeed.fetch_trends("600519")
    rt = datafeed.fetch_realtime("600519")
    res = analyze(daily, trends, rt)
    assert 0 <= res["score"] <= 100, "评分越界"
    assert res["reasons"], "无指标解读"
    print(f"      {name} 评分 {res['score']}（{res['verdict']}）")
    for kpi, val, d, desc in res["reasons"][:6]:
        print(f"      · {kpi}: {val} [{d}] {desc}")
    yi = (rt.get("mv_total") or 0) / 1e8
    print(f"      基本面: 行业={rt.get('industry')} PE(TTM)={rt.get('pe_ttm')} "
          f"PB={rt.get('pb')} 市值={yi:.0f}亿 换手={rt.get('turnover')}")
    assert rt.get("industry"), "行业字段缺失"
    assert rt.get("pe_ttm") is not None and 0 < rt["pe_ttm"] < 100, \
        f"PE(TTM)异常: {rt.get('pe_ttm')}"
    if res["signals"]:
        print("      信号: " + "；".join(f"{t} {x}" for t, x, _ in res["signals"][:3]))
    return (f"评分 {res['score']}（{res['verdict']}）解读{len(res['reasons'])}条 "
            f"信号{len(res['signals'])}条")


def test_predict():
    daily, name, _ = datafeed.get_kline_real("600519")
    pr = predict(daily)
    assert pr and pr["samples"] > 0 and pr["stats"].get(1), "推演统计为空"
    st1, st5 = pr["stats"][1], pr["stats"][5]
    lv = key_levels(daily)
    assert lv, "关键点位为空"
    print(f"      形态分 {pr['cur_score']} 区间 {pr['bucket']} 样本 {pr['samples']} 次")
    print(f"      1日后 涨{st1['up']:.0f}% 均{st1['avg']:+.2f}%  5日后 涨{st5['up']:.0f}% "
          f"最差{st5['worst']:+.2f}%")
    return " ".join(f"{t} {v:.2f}({d:+.1f}%)" for t, v, d in lv[:2])


def test_watchlist():
    codes = watchlist.load()
    assert isinstance(codes, list) and codes, "自选列表为空"
    watchlist.save(codes)
    return f"自选 {len(codes)} 只: {','.join(codes[:5])}..."


if __name__ == "__main__":
    print("=" * 72)
    print(f"青山数股 v{config.VERSION} 自测开始 (数据源: 东方财富公开接口)")
    print("=" * 72)
    check("数据层-日K获取", test_kline)
    check("数据层-分时数据", test_trends)
    check("数据层-批量行情", test_batch)
    check("数据层-指数行情", test_index)
    check("分析引擎-多空评分+信号", test_analyzer)
    check("分析引擎-走势推演+关键点位", test_predict)
    check("自选列表-持久化", test_watchlist)
    print("=" * 72)
    print(f"结果: 通过 {len(PASS)} 项, 失败 {len(FAIL)} 项")
    for t, e in FAIL:
        print(f"  - {t}: {e}")
    sys.exit(1 if FAIL else 0)
