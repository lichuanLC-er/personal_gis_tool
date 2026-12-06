# -*- coding: utf-8 -*-
"""
示例 2：挂接 + 重投影
场景：边界是经纬度（EPSG:4326），出图需要投影坐标系（如 UTM 50N，EPSG:32650，米）。
挂接完成后逐顶点换算坐标系，prj 用现成 ESRI 模板保证 ArcMap 10.8 兼容。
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
        ("S_FIX", "有效供给S′", "N", 12, 4),
        ("Q_FIX", "修正后象限",  "C", 16, 0),
    ],
    "out_path": r"D:\挑战杯\个人GIS工具\输出示例\例2_挂接_UTM50N",
    # 源 / 目标坐标系
    "source_epsg": 4326,
    "target_epsg": 32650,                       # WGS84 UTM Zone 50N
    "prj_template": r"D:\挑战杯\161乡镇.prj",   # 可选：复用 ESRI 格式 prj
    "encoding": "utf-8",
}

if __name__ == "__main__":
    result = join_boundary(CONFIG)
    print(result)
