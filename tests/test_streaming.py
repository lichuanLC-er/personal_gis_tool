# -*- coding: utf-8 -*-
"""流式写出的行为测试：进度回调、大批量拆分、分类上限、按列裁剪读取。"""
import os

import pytest
import shapefile
from pyproj import CRS

from shp_tool import DataError, join_boundary, split_shp_by_field
from shp_tool.io import read_table


def build_labeled_shp(path, labels):
    """造 len(labels) 个面，每个面一个 编号 字段值。"""
    writer = shapefile.Writer(path, shapeType=shapefile.POLYGON, encoding="utf-8")
    writer.field("编号", "C", 20)
    for i, label in enumerate(labels):
        x = 117.0 + i * 0.01
        writer.poly([[(x, 36.0), (x + 0.005, 36.0), (x + 0.005, 36.005),
                      (x, 36.005), (x, 36.0)]])
        writer.record(label)
    writer.close()
    with open(path + ".prj", "w", encoding="utf-8") as f:
        f.write(CRS.from_epsg(4326).to_wkt())
    return path


def test_progress_callback(boundary_shp, tmp_path, monkeypatch):
    from shp_tool import pipeline

    monkeypatch.setattr(pipeline, "PROGRESS_EVERY", 1)
    seen = []
    join_boundary({
        "src_shp": boundary_shp,
        "out_path": str(tmp_path / "out" / "result"),
    }, on_progress=seen.append)

    assert seen == [0.0, 0.5]                 # 2 个要素，index 0 和 1 各回调一次
    assert all(0.0 <= p <= 1.0 for p in seen)


def test_split_many_groups(tmp_path):
    labels = ["类别%03d" % i for i in range(150)]
    src = build_labeled_shp(str(tmp_path / "many.shp"), labels)
    out_dir = str(tmp_path / "split")

    counts = split_shp_by_field(src, "编号", out_dir)

    assert len(counts) == 150
    assert sum(counts.values()) == 150
    assert os.path.exists(os.path.join(out_dir, "类别000.shp"))
    assert os.path.exists(os.path.join(out_dir, "类别149.shp"))


def test_split_too_many_groups_raises(tmp_path):
    labels = ["组%03d" % i for i in range(201)]      # 超过 MAX_OPEN_SPLIT_WRITERS
    src = build_labeled_shp(str(tmp_path / "too_many.shp"), labels)

    with pytest.raises(DataError):
        split_shp_by_field(src, "编号", str(tmp_path / "split"))


def test_read_table_only_keeps_needed_columns(tmp_path):
    path = tmp_path / "table.csv"
    path.write_text(
        "边界行政代码,名义供给S,备注\n370100001,1.5,这个列不该读进来\n",
        encoding="utf-8",
    )

    trimmed = read_table(str(path), "边界行政代码", columns=["名义供给S"])
    row = trimmed["370100001"]
    assert set(row) == {"边界行政代码", "名义供给S"}      # 连接键列始终保留
    assert "备注" not in row


def test_join_with_no_added_fields_still_reads_table(boundary_shp, tmp_path):
    """add_fields 为空时也要能挂接（只用于判断匹配，不产生新字段）。"""
    table = tmp_path / "t.csv"
    table.write_text("边界行政代码\n370100001\n", encoding="utf-8")
    report = join_boundary({
        "src_shp": boundary_shp,
        "table_path": str(table),
        "shp_key": "镇级码",
        "table_key": "边界行政代码",
        "keep_src_fields": ["地名"],
        "out_path": str(tmp_path / "out" / "no_add"),
    })
    assert report.matched == 1
    assert report.records == 2                 # 未匹配的默认保留
