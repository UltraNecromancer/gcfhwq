# 📡 free trading signals — daily picks: https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""生成"青山数股"应用图标（极简版）：
深色圆角底 + 一座青山（山脊线即上行K线折线：涨-回踩-再涨）+ 峰顶金色箭头。
运行: zcode-python -I assets/make_icon.py
输出: assets/qingshan.ico (多尺寸) + assets/qingshan_512.png
"""
import math
import os

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
S = 2048                       # 绘制分辨率（4x 超采样）
OUT_ICO = os.path.join(HERE, "qingshan.ico")
OUT_PNG = os.path.join(HERE, "qingshan_512.png")

BG = (15, 23, 32, 255)         # 深色底（与软件主题一致）
GREEN_FILL = (24, 148, 100, 255)   # 山体·青绿
GREEN_LINE = (46, 219, 154, 255)   # 山脊·亮青（行情线）
GOLD = (240, 185, 11, 255)     # 峰顶箭头·金

# 山脊 = 行情折线：涨 → 回踩 → 再涨创新高
CREST = [(330, 1550), (790, 870), (1060, 1215), (1500, 545)]
RIGHT_BASE = (1810, 1560)      # 右坡落回基线
BASE = 1560


def main():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # 1. 深色圆角底
    d.rounded_rectangle([0, 0, S - 1, S - 1], radius=460, fill=BG)

    # 2. 山体：山脊折线 + 右坡 + 基线围合，一笔青绿
    body = [(CREST[0][0], BASE)] + CREST + [RIGHT_BASE, (RIGHT_BASE[0], BASE)]
    d.polygon(body, fill=GREEN_FILL)

    # 3. 山脊高亮（即行情线，亮青描出"涨-回踩-再涨"）
    d.line(CREST, fill=GREEN_LINE, width=20, joint="curve")

    # 4. 峰顶金色箭头：行情越过山顶，趋势向上
    sx, sy = CREST[-1]
    ex, ey = 1810, 300
    d.line([(sx, sy), (ex, ey)], fill=GOLD, width=26)
    ang = math.atan2(ey - sy, ex - sx)
    L, W = 130, 90
    tip = (ex + L * math.cos(ang), ey + L * math.sin(ang))
    left = (ex - W * math.sin(ang), ey + W * math.cos(ang))
    right = (ex + W * math.sin(ang), ey - W * math.cos(ang))
    d.polygon([tip, left, right], fill=GOLD)

    # 5. 圆角裁剪 + 输出
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=460, fill=255)
    img.putalpha(mask)

    img512 = img.resize((512, 512), Image.Resampling.LANCZOS)
    img512.save(OUT_PNG)
    img512.save(OUT_ICO, format="ICO",
                sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    print("已生成:", OUT_ICO, "和", OUT_PNG)


if __name__ == "__main__":
    main()
