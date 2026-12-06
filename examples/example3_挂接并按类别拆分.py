# -*- coding: utf-8 -*-
"""
示例 3：挂接 + 按类别字段拆分
场景：挂接后按“象限”字段把面要素拆成 4 个独立 shp，方便分别设色出图。
拆分字段必须是 add_fields / keep_src_fields 里已经存在的输出字段名。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from shp_tool import join_boundary

CONFIG = {
    "src_shp": r"D:\挑战杯\四象限\四象限\济南市161乡镇级边界_2024.shp",
    "table_path": r"D:\挑战杯\供需数据汇总_修正版\05_供需四象限分析\161乡镇_供需四象限_新模型.xlsx",
    "sheet": "四象限分类",
    "shp_key": "镇级码",
    "table_key": "边界行政代码",
    "keep_src_fields": ["地名", "镇级码"],
    "add_fields": [
        ("Q_NOM", "名义象限",     "C", 16, 0),
        ("Q_FIX", "修正后象限",   "C", 16, 0),
    ],
    "out_path": r"D:\挑战杯\个人GIS工具\输出示例\例3_挂接_全量",
    # 按修正后象限拆分
    "split_field": "Q_FIX",
    "split_dir": r"D:\挑战杯\个人GIS工具\输出示例\例3_按修正象限拆分",
    "encoding": "utf-8",
}

if __name__ == "__main__":
    result = join_boundary(CONFIG)
    print(result)
