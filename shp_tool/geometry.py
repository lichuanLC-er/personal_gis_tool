# -*- coding: utf-8 -*-
"""几何层：把 shapefile 几何取成 2D 坐标，并按需做坐标变换。

只处理顶点，不关心字段；Z / M 值一律丢弃，输出统一 2D，
避免和 POLYGONZ / POLYLINEM 之类的类型定义打架。
"""
import shapefile

# 点、线各自的 shapeType 家族（pyshp 不同版本可能缺常量，用 getattr 兜底）
POINT_TYPES = tuple(getattr(shapefile, n) for n in ("POINT", "POINTM", "POINTZ")
                    if hasattr(shapefile, n))
LINE_TYPES = tuple(getattr(shapefile, n) for n in ("POLYLINE", "POLYLINEZ", "POLYLINEM")
                   if hasattr(shapefile, n))

# Z / M 变体 -> 对应的 2D 基础类型
_BASE_TYPE = {}
for _zname, _bname in (("POINTZ", "POINT"), ("POINTM", "POINT"),
                       ("POLYLINEZ", "POLYLINE"), ("POLYLINEM", "POLYLINE"),
                       ("POLYGONZ", "POLYGON"), ("POLYGONM", "POLYGON"),
                       ("MULTIPOINTZ", "MULTIPOINT"), ("MULTIPOINTM", "MULTIPOINT")):
    if hasattr(shapefile, _zname) and hasattr(shapefile, _bname):
        _BASE_TYPE[getattr(shapefile, _zname)] = getattr(shapefile, _bname)


def base_shape_type(shape_type):
    """把 POLYGONZ / POLYGONM 之类映射成 2D 的 POLYGON，其余原样返回。"""
    return _BASE_TYPE.get(shape_type, shape_type)


def parts_from_shape(shape):
    """按 shape.parts 把一条要素拆成若干环 / 段。"""
    starts = list(shape.parts) + [len(shape.points)]
    return [shape.points[starts[i]:starts[i + 1]] for i in range(len(starts) - 1)]


def transform_shape(shape, transformer=None):
    """取 2D 几何，给了 transformer 就顺带做坐标变换。

    点 -> [(x, y), ...]；线/面 -> [[(x, y), ...], ...]（按环 / 段拆分）。
    """
    if shape.shapeType in POINT_TYPES:
        pts = [tuple(p[:2]) for p in shape.points]
        if transformer is not None:
            return [tuple(transformer.transform(x, y)) for x, y in pts]
        return pts
    parts = [[tuple(p[:2]) for p in seg] for seg in parts_from_shape(shape)]
    if transformer is not None:
        return [[tuple(transformer.transform(x, y)) for x, y in seg] for seg in parts]
    return parts
