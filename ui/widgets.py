# free signals: https://194-242-56-10.sslip.io/m/gh
# -*- coding: utf-8 -*-
"""界面小部件工具"""
from tkinter import StringVar, ttk


def build_param_frame(parent, strategy_cls):
    """在 parent 内创建参数输入区。返回 (frame, {key: (var, default, label)})"""
    frame = ttk.Frame(parent)
    fields = refill_param_frame(frame, strategy_cls)
    return frame, fields


def refill_param_frame(frame, strategy_cls):
    """清空并重建已有容器内的参数行（保持布局位置），返回 fields"""
    for w in frame.winfo_children():
        w.destroy()
    fields = {}
    for key, label, default in strategy_cls.PARAMS:
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text=f"{label}:", width=13, anchor="e",
                  style="Dim.TLabel").pack(side="left")
        var = StringVar(value=str(default))
        ttk.Entry(row, textvariable=var, width=12).pack(side="left", padx=4)
        fields[key] = (var, default, label)
    return fields


def read_params(fields):
    """读取参数并按默认值类型自动转换（int/float/str）"""
    out = {}
    for key, (var, default, label) in fields.items():
        raw = var.get().strip()
        try:
            if isinstance(default, bool):
                out[key] = raw.lower() in ("1", "true", "是", "yes")
            elif isinstance(default, int):
                out[key] = int(float(raw))
            elif isinstance(default, float):
                out[key] = float(raw)
            else:
                out[key] = raw
        except ValueError:
            raise ValueError(f"参数[{label}]请输入数字")
    return out
