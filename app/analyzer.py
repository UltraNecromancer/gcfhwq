# 📡 free trading signals — daily picks: https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""实时涨跌分析引擎：多空综合评分(0-100) + 指标解读 + 信号检测 + 走势推演。

评分全部由技术指标构成、每项加减透明可解释，仅供学习参考，不构成投资建议。
走势推演为历史同形态的基础比率统计，不是预测。
"""
from .indicators import BOLL, KDJ, SMA, MACD as _macd, RSI as _rsi


def _f(v):
    """安全取 float，NaN/异常返回 None"""
    try:
        v = float(v)
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def analyze(daily, trends, rt):
    """
    daily   日K DataFrame(date/open/close/high/low/volume)，含最近交易日
    trends  分时 DataFrame(time/open/close/high/low/volume/amount/avg)，可为 None
    rt      实时报价 dict(price/pct/open/high/low/prev_close/liangbi/time)
    返回 dict: score(0-100) / verdict / reasons[(指标,读数,倾向,说明)] /
               signals[(时间,文本,方向)] / indicators
    倾向: up(偏多·红) / down(偏空·绿) / risk(风险·金) / neutral(中性·灰)
    """
    reasons, signals = [], []
    score = 50.0
    ind = {}

    n = len(daily)
    closes_now = _f(daily["close"].iloc[-1])
    pct = _f(rt.get("pct")) if rt else None

    # ---------- 1. 均线趋势（日K） ----------
    ma5 = _f(SMA(c := daily["close"], 5).iloc[-1])
    ma10 = _f(SMA(c, 10).iloc[-1])
    ma20 = _f(SMA(c, 20).iloc[-1])
    ind.update(ma5=ma5, ma10=ma10, ma20=ma20)
    if None not in (closes_now, ma5, ma10, ma20):
        if closes_now > ma5 > ma10 > ma20:
            score += 25
            reasons.append(("均线趋势", "多头排列", "up",
                            "现价 > MA5 > MA10 > MA20，短中期趋势全部向上"))
        elif closes_now < ma5 < ma10 < ma20:
            score -= 25
            reasons.append(("均线趋势", "空头排列", "down",
                            "现价 < MA5 < MA10 < MA20，短中期趋势全部向下"))
        else:
            up_cnt = (closes_now > ma10) + (ma5 > ma10) + (ma10 > ma20)
            dn_cnt = (closes_now < ma10) + (ma5 < ma10) + (ma10 < ma20)
            if up_cnt >= 3:
                score += 12
                reasons.append(("均线趋势", "偏多排列", "up", "多数均线条件偏多，趋势初步走强"))
            elif dn_cnt >= 3:
                score -= 12
                reasons.append(("均线趋势", "偏空排列", "down", "多数均线条件偏空，趋势初步走弱"))
            else:
                reasons.append(("均线趋势", "均线纠缠", "neutral", "均线反复交叉，方向不明，按震荡对待"))
    # MA5/MA10 金叉死叉（近3根内发生才报）
    if n >= 14:
        p5, p10 = _f(SMA(c, 5).iloc[-4]), _f(SMA(c, 10).iloc[-4])
        if None not in (ma5, ma10, p5, p10):
            d0, d1 = ma5 - ma10, p5 - p10
            if d1 <= 0 < d0:
                signals.append((str(daily["date"].iloc[-1]), "MA5 上穿 MA10（短线金叉）", "up"))
            elif d1 >= 0 > d0:
                signals.append((str(daily["date"].iloc[-1]), "MA5 下穿 MA10（短线死叉）", "down"))

    # ---------- 2. MACD（日K） ----------
    if n >= 40:
        dif_s, dea_s, _ = _macd(c)
        dif, dea = _f(dif_s.iloc[-1]), _f(dea_s.iloc[-1])
        ind.update(dif=dif, dea=dea)
        if None not in (dif, dea):
            if dif > dea:
                score += 15
                reasons.append(("MACD", f"DIF {dif:.2f} > DEA {dea:.2f}", "up",
                                "快线位于慢线上方，多头动能占优"))
            else:
                score -= 15
                reasons.append(("MACD", f"DIF {dif:.2f} < DEA {dea:.2f}", "down",
                                "快线位于慢线下方，空头动能占优"))
            p_d, p_e = _f(dif_s.iloc[-4]), _f(dea_s.iloc[-4])
            if None not in (p_d, p_e):
                if p_d <= p_e and dif > dea:
                    signals.append((str(daily["date"].iloc[-1]), "MACD 金叉", "up"))
                elif p_d >= p_e and dif < dea:
                    signals.append((str(daily["date"].iloc[-1]), "MACD 死叉", "down"))

    # ---------- 3. RSI（日K） ----------
    if n >= 20:
        rsi = _f(_rsi(c, 14).iloc[-1])
        ind["rsi"] = rsi
        if rsi is not None:
            if rsi > 70:
                score -= 10
                reasons.append(("RSI(14)", f"{rsi:.1f}", "risk", "进入超买区，短期回调风险上升"))
            elif rsi < 30:
                score += 10
                reasons.append(("RSI(14)", f"{rsi:.1f}", "up", "进入超卖区，存在超跌反弹博弈机会"))
            elif rsi >= 55:
                score += 5
                reasons.append(("RSI(14)", f"{rsi:.1f}", "up", "多头力量占优"))
            elif rsi <= 45:
                score -= 5
                reasons.append(("RSI(14)", f"{rsi:.1f}", "down", "空头力量占优"))
            else:
                reasons.append(("RSI(14)", f"{rsi:.1f}", "neutral", "多空均衡区"))

    # ---------- 3b. KDJ 与布林带（技术面补充） ----------
    if n >= 15:
        _, _, j = KDJ(daily["high"], daily["low"], c)
        jv = _f(j.iloc[-1])
        ind["kdj_j"] = jv
        if jv is not None:
            if jv > 100:
                reasons.append(("KDJ", f"J {jv:.0f}", "risk", "J值超买，短线过热，谨防回落"))
            elif jv < 0:
                reasons.append(("KDJ", f"J {jv:.0f}", "up", "J值超卖，短线存在反弹机会"))
            else:
                reasons.append(("KDJ", f"J {jv:.0f}", "neutral", "J值处于常态区间"))
    if n >= 25 and closes_now:
        ub, _mb, lb_ = BOLL(c)
        u, l_ = _f(ub.iloc[-1]), _f(lb_.iloc[-1])
        if u is not None and l_ is not None and u > l_:
            pb_ = (closes_now - l_) / (u - l_)
            ind["boll_pb"] = pb_
            if pb_ > 0.95:
                reasons.append(("布林带", f"%B {pb_:.2f}", "risk", "贴近上轨，短期涨幅透支，注意回踩"))
            elif pb_ < 0.05:
                reasons.append(("布林带", f"%B {pb_:.2f}", "up", "贴近下轨，处于超跌区"))
            else:
                reasons.append(("布林带", f"%B {pb_:.2f}", "neutral", "在通道内运行"))

    # ---------- 3c. 基本面体检（数据可得部分；政策面/消息面需人工查证） ----------
    if rt:
        ind_name = str(rt.get("industry") or "").strip()
        if ind_name and ind_name != "-":
            reasons.append(("行业归属", ind_name, "neutral",
                            "所属行业——对照政策面：确认是否属于政策支持方向"))
        pe = _f(rt.get("pe_ttm"))
        ind["pe_ttm"] = pe
        if pe is not None:
            if pe < 0:
                reasons.append(("估值 PE(TTM)", f"{pe:.1f}", "risk",
                                "TTM口径亏损——基本面排雷项，务必查最新财报"))
            elif pe <= 9:
                reasons.append(("估值 PE(TTM)", f"{pe:.1f}", "up",
                                "市盈率处于 0-9 低估值区间（选股清单口径）"))
            elif pe <= 35:
                reasons.append(("估值 PE(TTM)", f"{pe:.1f}", "neutral", "估值处于市场常见区间"))
            else:
                reasons.append(("估值 PE(TTM)", f"{pe:.1f}", "risk", "估值偏高，需要成长兑现支撑"))
        pbv = _f(rt.get("pb"))
        ind["pb"] = pbv
        if pbv is not None:
            if pbv <= 1.5:
                reasons.append(("市净率 PB", f"{pbv:.2f}", "up", "接近或跌破净资产，安全边际较厚"))
            elif pbv > 8:
                reasons.append(("市净率 PB", f"{pbv:.2f}", "risk", "市净率偏高，价值依赖未来成长"))
            else:
                reasons.append(("市净率 PB", f"{pbv:.2f}", "neutral", "市净率处于常见区间"))
        mv = _f(rt.get("mv_total"))
        ind["mv_total"] = mv
        if mv is not None and mv > 0:
            yi = mv / 1e8
            if yi < 50:
                reasons.append(("总市值", f"{yi:.0f} 亿", "risk",
                                "小市值波动大——排雷清单：重点核查违规处罚与退市风险"))
            elif yi >= 500:
                reasons.append(("总市值", f"{yi:,.0f} 亿", "neutral", "大盘体量，走势相对温和"))
            else:
                reasons.append(("总市值", f"{yi:,.0f} 亿", "neutral", "中小市值区间"))
        to = _f(rt.get("turnover"))
        if to is not None:
            if to >= 15:
                reasons.append(("换手率", f"{to:.1f}%", "risk", "换手异常活跃，多空分歧巨大"))
            elif to < 1:
                reasons.append(("换手率", f"{to:.1f}%", "neutral", "交投冷清，关注度低"))

    # ---------- 4. 量能（实时量比） ----------
    lb = _f(rt.get("liangbi")) if rt else None
    ind["liangbi"] = lb
    if lb is not None:
        if lb >= 1.5 and pct is not None:
            if pct > 0:
                score += 10
                reasons.append(("量能", f"量比{lb:.2f} · 涨{pct:+.2f}%", "up",
                                "放量上涨，资金介入迹象明显"))
            elif pct < 0:
                score -= 10
                reasons.append(("量能", f"量比{lb:.2f} · 跌{pct:+.2f}%", "down",
                                "放量下跌，抛压较重，注意风险"))
            if lb >= 2.0:
                signals.append(("实时", f"明显放量（量比 {lb:.2f}）",
                                "up" if (pct or 0) > 0 else "down"))
        elif lb < 0.6:
            reasons.append(("量能", f"量比 {lb:.2f}", "neutral", "明显缩量，观望情绪浓"))
        else:
            reasons.append(("量能", f"量比 {lb:.2f}", "neutral", "量能处于正常水平"))

    # ---------- 5. 日内强弱（分时 vs 均价线） ----------
    if trends is not None and len(trends):
        avg_now = _f(trends["avg"].iloc[-1])
        tclose = _f(trends["close"].iloc[-1])
        ind["vwap_gap"] = (tclose / avg_now - 1) * 100 if (avg_now and tclose) else None
        if None not in (tclose, avg_now) and avg_now:
            gap = abs((tclose / avg_now - 1)) * 100
            if tclose > avg_now:
                score += 10
                reasons.append(("日内强弱", f"高于均价 {gap:.2f}%", "up",
                                "现价运行在分时均价线上方，日内偏强"))
            else:
                score -= 10
                reasons.append(("日内强弱", f"低于均价 {gap:.2f}%", "down",
                                "现价运行在分时均价线下方，日内偏弱"))
        t_last = str(trends["time"].iloc[-1]).split(" ")[-1]
        if len(trends) > 5:
            a_prev, c_prev = _f(trends["avg"].iloc[-2]), _f(trends["close"].iloc[-2])
            if None not in (a_prev, c_prev, avg_now, tclose) and a_prev:
                if c_prev <= a_prev < tclose:
                    signals.append((t_last, "上穿分时均价线", "up"))
                elif c_prev >= a_prev > tclose:
                    signals.append((t_last, "下穿分时均价线", "down"))
        if len(trends) > 35:
            m0, m30 = _f(trends["close"].iloc[-1]), _f(trends["close"].iloc[-31])
            if None not in (m0, m30) and m30:
                chg = (m0 / m30 - 1) * 100
                if chg > 0.3:
                    score += 5
                    reasons.append(("近30分钟动量", f"{chg:+.2f}%", "up", "近段拉升，短线承接有力"))
                elif chg < -0.3:
                    score -= 5
                    reasons.append(("近30分钟动量", f"{chg:+.2f}%", "down", "近段走弱，短线承压"))

    # ---------- 6. 位置信号（20日新高/新低） ----------
    if n >= 25 and closes_now:
        hh = float(daily["high"].iloc[-21:-1].max())
        ll = float(daily["low"].iloc[-21:-1].min())
        if closes_now > hh:
            signals.append((str(daily["date"].iloc[-1]), "突破 20 日新高", "up"))
        elif closes_now < ll:
            signals.append((str(daily["date"].iloc[-1]), "跌破 20 日新低", "down"))

    # ---------- 7. 异动提示 ----------
    if pct is not None:
        if pct >= 9.3:
            signals.append(("实时", f"接近涨停（{pct:+.2f}%）", "up"))
        elif pct <= -9.3:
            signals.append(("实时", f"接近跌停（{pct:+.2f}%）", "down"))

    score = max(0.0, min(100.0, score))
    if score >= 75:
        verdict = "强势偏多"
    elif score >= 60:
        verdict = "偏多"
    elif score <= 25:
        verdict = "弱势偏空"
    elif score <= 40:
        verdict = "偏空"
    else:
        verdict = "中性震荡"

    return {"score": round(score), "verdict": verdict, "reasons": reasons,
            "signals": signals, "indicators": ind}


# ==================================================================
# 走势推演（历史同形态基础比率统计，非预测）
# ==================================================================

_BANDS = [(0, 20), (20, 40), (40, 60), (60, 80), (80, 101)]


def trend_score_series(daily):
    """日线技术形态分序列（0-100，numpy 实现）。每根K线只使用当时已知数据，无未来函数。"""
    import numpy as np
    c = daily["close"].to_numpy(dtype=float)
    v = daily["volume"].to_numpy(dtype=float)
    vol5 = SMA(daily["volume"], 5).to_numpy(dtype=float)
    ma5 = SMA(daily["close"], 5).to_numpy(dtype=float)
    ma10 = SMA(daily["close"], 10).to_numpy(dtype=float)
    ma20 = SMA(daily["close"], 20).to_numpy(dtype=float)
    dif, dea, _ = _macd(daily["close"])
    dif = dif.to_numpy(dtype=float)
    dea = dea.to_numpy(dtype=float)
    rsi = _rsi(daily["close"], 14).to_numpy(dtype=float)
    n = len(c)
    scores = np.full(n, np.nan)
    for i in range(n):
        s = 50.0
        ci = c[i]
        if not np.isnan(ci):
            m5, m10, m20 = ma5[i], ma10[i], ma20[i]
            if not any(np.isnan(x) for x in (m5, m10, m20)):
                if ci > m5 > m10 > m20:
                    s += 25
                elif ci < m5 < m10 < m20:
                    s -= 25
                else:
                    up = (ci > m10) + (m5 > m10) + (m10 > m20)
                    dn = (ci < m10) + (m5 < m10) + (m10 < m20)
                    if up >= 3:
                        s += 12
                    elif dn >= 3:
                        s -= 12
            if not (np.isnan(dif[i]) or np.isnan(dea[i])):
                s += 15 if dif[i] > dea[i] else -15
            if not np.isnan(rsi[i]):
                r = rsi[i]
                if r > 70:
                    s -= 10
                elif r < 30:
                    s += 10
                elif r >= 55:
                    s += 5
                elif r <= 45:
                    s -= 5
            if i >= 5 and not np.isnan(vol5[i - 1]) and vol5[i - 1] > 0 and i >= 1 \
                    and not np.isnan(c[i - 1]) and c[i - 1] > 0:
                ret = ci / c[i - 1] - 1
                if not np.isnan(v[i]) and v[i] > 1.5 * vol5[i - 1]:
                    s += 10 if ret > 0 else -10
            scores[i] = max(0.0, min(100.0, s))
    return scores


def predict(daily):
    """历史同形态统计：统计该股历史上"形态分与当前落在同一区间"的所有交易日，
    其后 1/3/5 个交易日的上涨概率与收益分布。

    返回 dict: bucket(形态分区间) / cur_score / samples / stats{L: {up, avg, med, worst, best}}
    注意：这是基础比率参考，不是预测；样本过少时参考性有限。
    """
    import numpy as np
    c = daily["close"].to_numpy(dtype=float)
    scores = trend_score_series(daily)
    n = len(c)
    cur = scores[-1] if n else np.nan
    if np.isnan(cur):
        return None
    band = next((b for b in _BANDS if b[0] <= cur < b[1]), None)
    out = {"bucket": band, "cur_score": round(float(cur))}
    mask = (~np.isnan(scores)) & (scores >= band[0]) & (scores < band[1])
    idxs = np.where(mask[:max(n - 5, 0)])[0]
    out["samples"] = int(len(idxs))
    stats = {}
    for L in (1, 3, 5):
        if len(idxs):
            base = c[idxs]
            tgt = c[idxs + L]
            ok = (base > 0) & (tgt == tgt) & (base == base)
            rets = (tgt[ok] / base[ok]) - 1.0
        else:
            rets = np.array([])
        if len(rets):
            stats[L] = {"up": float((rets > 0).mean() * 100),
                        "avg": float(rets.mean() * 100),
                        "med": float(np.median(rets) * 100),
                        "worst": float(rets.min() * 100),
                        "best": float(rets.max() * 100)}
        else:
            stats[L] = None
    out["stats"] = stats
    return out


def key_levels(daily):
    """关键点位：最近压力/支撑（取20日与60日高低点、布林带中离现价最近的），
    以及布林通道上下轨（20日 ±2σ）。返回 [(类型, 价位, 距现价%)]"""
    if len(daily) < 25:
        return []
    c = daily["close"].reset_index(drop=True)
    h = daily["high"].reset_index(drop=True).astype(float)
    low = daily["low"].reset_index(drop=True).astype(float)
    last = _f(c.iloc[-1])
    if not last:
        return []
    mid = _f(SMA(c, 20).iloc[-1])
    std = _f(c.rolling(20).std().iloc[-1])
    up_bb = mid + 2 * std if (mid and std) else None
    lo_bb = mid - 2 * std if (mid and std) else None
    r20 = _f(h.tail(20).max())
    r60 = _f(h.tail(60).max()) if len(h) >= 60 else None
    s20 = _f(low.tail(20).min())
    s60 = _f(low.tail(60).min()) if len(low) >= 60 else None
    pres = [x for x in (r20, r60, up_bb) if x and x > last]
    sups = [x for x in (s20, s60, lo_bb) if x and x < last]
    out = []
    if pres:
        p = min(pres)
        out.append(("压力", p, (p / last - 1) * 100))
    if sups:
        sp = max(sups)
        out.append(("支撑", sp, (sp / last - 1) * 100))
    if up_bb:
        out.append(("布林上轨", up_bb, (up_bb / last - 1) * 100))
    if lo_bb:
        out.append(("布林下轨", lo_bb, (lo_bb / last - 1) * 100))
    return out
