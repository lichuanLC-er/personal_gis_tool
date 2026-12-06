# -*- coding: utf-8 -*-
"""
示例 4：只重投影（不挂表、不拆分）
场景：已有一份 shp，只想把坐标系从经纬度换成投影坐标系，属性原样保留。
直接调用独立函数 reproject_shp()。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from shp_tool import reproject_shp

if __name__ == "__main__":
    n = reproject_shp(
        src_shp=r"D:\挑战杯\2024年地市级边界\2024年地市级边界\2024年初地级.shp",
        out_noext=r"D:\挑战杯\个人GIS工具\输出示例\例4_地级_UTM50N",
        source_epsg=4326,
        target_epsg=32650,
        prj_template=r"D:\挑战杯\161乡镇.prj",
        encoding="utf-8",
    )
    print("重投影记录数:", n)
