# -*- coding: utf-8 -*-
"""
示例 5：只按字段拆分（不挂表、不投影）
场景：已有一份带分类字段的 shp，想按该字段拆成多个独立 shp。
直接调用独立函数 split_shp_by_field()，返回 {类别: 要素数} 计数字典。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from shp_tool import split_shp_by_field

if __name__ == "__main__":
    counts = split_shp_by_field(
        src_shp=r"D:\挑战杯\个人GIS工具\输出示例\Township_Quadrant_ALL.shp",
        field="Q_FIX",
        out_dir=r"D:\挑战杯\个人GIS工具\输出示例\例5_只拆分",
        encoding="utf-8",
    )
    print("拆分计数:", counts)
