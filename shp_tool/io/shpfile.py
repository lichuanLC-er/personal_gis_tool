# -*- coding: utf-8 -*-
"""Shapefile 读写：prj / cpg 定位与写出、字段规格提取、成套文件写出。"""
import os

import shapefile

from ..geometry import LINE_TYPES, POINT_TYPES, base_shape_type
from ..models import FieldSpec


def read_text(path):
    # utf-8-sig：兼容带 BOM 的 prj / 模板文件
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


def prj_path(src_shp):
    """找源 shp 的 .prj。

    优先标准命名 base.prj；同时兼容旧版本本工具写出的 base.shp.prj，
    这样拿旧输出当输入时坐标系不会丢。
    """
    base = os.path.splitext(str(src_shp))[0]
    for cand in (base + ".prj", base + ".shp.prj"):
        if os.path.exists(cand):
            return cand
    return None


def source_field_specs(reader):
    """把 reader.fields 转成 [FieldSpec]，跳过开头的 DeletionFlag。"""
    return [FieldSpec.from_reader(f) for f in reader.fields[1:]]


def open_writer(path_noext, field_specs, prj_text=None, encoding="utf-8",
                shape_type=shapefile.POLYGON):
    """打开一个"写出中"的 Writer，并立刻落盘 .prj / .cpg。

    用法：open_writer -> 逐条 write_one -> close。
    这是流式写出的核心：调用方不需要把要素攒在内存里。
    """
    specs = [s if isinstance(s, FieldSpec) else FieldSpec.from_reader(s) for s in field_specs]
    shape_type = base_shape_type(shape_type)

    ensure_parent_dir(path_noext)
    writer = shapefile.Writer(path_noext, encoding=encoding, shapeType=shape_type)
    for spec in specs:
        writer.field(spec.name, spec.ftype, size=spec.size, decimal=spec.decimal)

    # 按 shapefile 约定，.prj / .cpg 与 .shp 同前缀（base.prj、base.cpg）。
    # 写成 base.shp.prj 时 ArcMap / QGIS 找不到坐标系定义。
    if prj_text:
        with open(path_noext + ".prj", "w", encoding="utf-8") as f:
            f.write(prj_text)
    with open(path_noext + ".cpg", "wb") as f:
        f.write(b"UTF-8")
    return writer


def write_one(writer, geom, values):
    """往已打开的 Writer 写一条要素（几何 + 属性）。

    geom 来自 geometry.transform_shape：点 -> [(x, y)...]，线/面 -> [[(x, y)...]...]。
    """
    shape_type = writer.shapeType
    if shape_type in POINT_TYPES:
        for x, y in geom:
            writer.point(x, y)
    elif isinstance(geom, list):          # 已取成环 / 段列表的几何
        if shape_type in LINE_TYPES:
            writer.line(geom)
        else:
            writer.poly(geom)
    elif geom is not None:                # 原始 Shape，直接复制
        writer.shape(geom)
    writer.record(*values)


def write_shp(path_noext, field_specs, shape_records, prj_text=None,
              encoding="utf-8", shape_type=shapefile.POLYGON):
    """一次性写一套 shapefile（.shp/.shx/.dbf/.prj/.cpg）。

    小批量或测试用；大数据请直接用 open_writer + write_one 流式写。
    """
    writer = open_writer(path_noext, field_specs, prj_text, encoding, shape_type)
    try:
        for geom, values in shape_records:
            write_one(writer, geom, values)
    finally:
        writer.close()


def ensure_parent_dir(path_noext):
    parent = os.path.dirname(os.path.abspath(path_noext))
    if parent:
        os.makedirs(parent, exist_ok=True)
    return parent


def safe_filename(label, fallback="NA"):
    """把字段值变成可用作文件名的字符串（去掉 Windows 非法字符）。"""
    cleaned = "".join(c for c in str(label) if c not in '\\/:*?"<>|')
    return cleaned or fallback
