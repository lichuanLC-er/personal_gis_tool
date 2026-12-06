# -*- coding: utf-8 -*-
"""
示例 1：纯属性挂接
场景：只有一张边界 shp 和一张结果表（xlsx / csv），保持原坐标系、不拆分。
把表格里的指标列追加到边界属性表，输出一份新的 shp。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from shp_tool import join_boundary

CONFIG = {
    # 边界 shp（改成你自己的路径）
    "src_shp": r"D:\挑战杯\四象限\四象限\济南市161乡镇级边界_2024.shp",
    # 结果表：支持 .xlsx / .csv
    "table_path": r"D:\挑战杯\供需数据汇总_修正版\05_供需四象限分析\161乡镇_供需四象限_新模型.xlsx",
    "sheet": "四象限分类",
    # 连接键：两边取值必须一致（推荐行政代码，不要用名称）
    "shp_key": "镇级码",
    "table_key": "边界行政代码",
    # 保留原边界字段
    "keep_src_fields": ["地名", "镇级码"],
    # 挂接进来的新字段：(输出字段名, 表格列名, 类型 C/N, 宽度, 小数位)
    "add_fields": [
        ("S_NOM",  "名义供给S",  "N", 12, 4),
        ("DEMAND", "需求本底D",  "N", 12, 4),
        ("Q_FIX",  "修正后象限",  "C", 16, 0),
    ],
    # 输出（不含扩展名）
    "out_path": r"D:\挑战杯\个人GIS工具\输出示例\例1_纯挂接",
    # 注意：不填 target_epsg = 保持原坐标系；不填 split_field = 不拆分
    "encoding": "utf-8",
}

if __name__ == "__main__":
    result = join_boundary(CONFIG)
    print(result)
