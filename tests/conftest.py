# -*- coding: utf-8 -*-
"""测试夹具：全部用合成数据，不依赖任何本机绝对路径。"""
import os
import sys
import zipfile

import pytest
import shapefile
from pyproj import CRS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def write_polygon_shp(base, shape_type=shapefile.POLYGON):
    """写两个相邻四边形（EPSG:4326），带 镇级码 / 地名 / 面积 三个字段。"""
    w = shapefile.Writer(base, shapeType=shape_type, encoding="utf-8")
    w.field("镇级码", "C", 20)
    w.field("地名", "C", 40)
    w.field("面积", "N", 12, 4)
    w.poly([[(117.00, 36.60), (117.10, 36.60), (117.10, 36.70), (117.00, 36.70), (117.00, 36.60)]])
    w.record("370100001", "甲镇", 12.5)
    w.poly([[(117.10, 36.60), (117.20, 36.60), (117.20, 36.70), (117.10, 36.70), (117.10, 36.60)]])
    w.record("370100002", "乙镇", 8.25)
    w.close()
    with open(base + ".prj", "w", encoding="utf-8") as f:
        f.write(CRS.from_epsg(4326).to_wkt())
    with open(base + ".cpg", "wb") as f:
        f.write(b"UTF-8")
    return base + ".shp"


@pytest.fixture
def boundary_shp(tmp_path):
    return write_polygon_shp(str(tmp_path / "boundary"))


@pytest.fixture
def boundary_zip(boundary_shp):
    base = os.path.splitext(boundary_shp)[0]
    dst = base + "_upload.zip"
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zf:
        for ext in (".shp", ".shx", ".dbf", ".prj", ".cpg"):
            path = base + ext
            if os.path.exists(path):
                zf.write(path, os.path.basename(path))
    return dst


@pytest.fixture
def table_csv(tmp_path):
    """只匹配到第一个乡镇，用来验证未匹配行为。"""
    path = tmp_path / "table.csv"
    path.write_text(
        "边界行政代码,名义供给S,修正后象限\n"
        "370100001,1.5,高供低需\n",
        encoding="utf-8",
    )
    return str(path)


@pytest.fixture
def full_table_csv(tmp_path):
    """两个乡镇都匹配，象限不同，用来验证拆分。"""
    path = tmp_path / "table_full.csv"
    path.write_text(
        "边界行政代码,名义供给S,修正后象限\n"
        "370100001,1.5,高供低需\n"
        "370100002,2.5,低供高需\n",
        encoding="utf-8",
    )
    return str(path)
