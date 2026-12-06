# -*- coding: utf-8 -*-
"""核心流程测试：挂接、未匹配、字段规格、prj/cpg 命名、投影、拆分、异常。"""
import os

import pytest
import shapefile

from shp_tool import (
    ConfigError,
    DataError,
    JobConfig,
    join_boundary,
    reproject_shp,
    split_shp_by_field,
)


def test_join_writes_standard_prj_and_cpg(boundary_shp, table_csv, tmp_path):
    out = str(tmp_path / "out" / "result")
    report = join_boundary({
        "src_shp": boundary_shp,
        "table_path": table_csv,
        "shp_key": "镇级码",
        "table_key": "边界行政代码",
        "keep_src_fields": ["地名", "镇级码"],
        "add_fields": [("S_NOM", "名义供给S", "N", 12, 4)],
        "out_path": out,
    })

    assert report.matched == 1
    assert os.path.exists(out + ".prj")
    assert os.path.exists(out + ".cpg")
    assert not os.path.exists(out + ".shp.prj")       # 旧命名不应再出现

    reader = shapefile.Reader(out)
    try:
        assert [f[0] for f in reader.fields[1:]] == ["地名", "镇级码", "S_NOM"]
    finally:
        reader.close()


def test_keep_unmatched_keeps_all_features(boundary_shp, table_csv, tmp_path):
    out = str(tmp_path / "out" / "keep")
    report = join_boundary({
        "src_shp": boundary_shp,
        "table_path": table_csv,
        "shp_key": "镇级码",
        "table_key": "边界行政代码",
        "keep_src_fields": ["地名"],
        "add_fields": [("S_NOM", "名义供给S", "N", 12, 4)],
        "out_path": out,
    })
    assert report.records == 2
    assert report.unmatched == 1
    assert report.unmatched_keys == ["370100002"]

    reader = shapefile.Reader(out)
    try:
        rows = reader.records()
    finally:
        reader.close()
    assert [r[0] for r in rows] == ["甲镇", "乙镇"]
    assert rows[1][1] in (None, "")                   # 未匹配的挂接字段留空


def test_keep_unmatched_false_drops(boundary_shp, table_csv, tmp_path):
    report = join_boundary({
        "src_shp": boundary_shp,
        "table_path": table_csv,
        "shp_key": "镇级码",
        "table_key": "边界行政代码",
        "keep_src_fields": ["地名"],
        "add_fields": [("S_NOM", "名义供给S", "N", 12, 4)],
        "out_path": str(tmp_path / "out" / "drop"),
        "keep_unmatched": False,
    })
    assert report.records == 1
    assert report.unmatched == 1


def test_source_field_specs_are_preserved(boundary_shp, table_csv, tmp_path):
    out = str(tmp_path / "out" / "spec")
    join_boundary({
        "src_shp": boundary_shp,
        "table_path": table_csv,
        "shp_key": "镇级码",
        "table_key": "边界行政代码",
        "keep_src_fields": ["面积"],          # 数值字段不能退化成 C 80
        "add_fields": [("S_NOM", "名义供给S", "N", 12, 4)],
        "out_path": out,
    })
    reader = shapefile.Reader(out)
    try:
        spec = {f[0]: (str(f[1]), f[2], f[3]) for f in reader.fields[1:]}
    finally:
        reader.close()
    assert spec["面积"] == ("N", 12, 4)


def test_reproject_to_utm(boundary_shp, tmp_path):
    out = str(tmp_path / "out" / "utm")
    count = reproject_shp(boundary_shp, out, source_epsg=4326, target_epsg=32650)
    assert count == 2

    with open(out + ".prj", encoding="utf-8") as f:
        assert "32650" in f.read()

    reader = shapefile.Reader(out)
    try:
        x, y = reader.shape(0).points[0]
    finally:
        reader.close()
    assert x > 100000 and y > 1000000          # 已从经纬度变成米


def test_no_table_only_reproject(boundary_shp, tmp_path):
    out = str(tmp_path / "out" / "proj_only")
    report = join_boundary({
        "src_shp": boundary_shp,
        "out_path": out,
        "source_epsg": 4326,
        "target_epsg": 32650,
    })
    assert report.records == 2
    assert report.matched == 0
    reader = shapefile.Reader(out)
    try:
        assert [f[0] for f in reader.fields[1:]] == ["镇级码", "地名", "面积"]
    finally:
        reader.close()


def test_split_by_output_field(boundary_shp, full_table_csv, tmp_path):
    out = str(tmp_path / "out" / "all")
    split_dir = str(tmp_path / "out" / "split")
    report = join_boundary({
        "src_shp": boundary_shp,
        "table_path": full_table_csv,
        "shp_key": "镇级码",
        "table_key": "边界行政代码",
        "keep_src_fields": ["地名"],
        "add_fields": [("Q_FIX", "修正后象限", "C", 16, 0)],
        "out_path": out,
        "split_field": "Q_FIX",
        "split_dir": split_dir,
    })
    assert report.split_counts == {"高供低需": 1, "低供高需": 1}
    assert os.path.exists(os.path.join(split_dir, "高供低需.shp"))
    assert os.path.exists(os.path.join(split_dir, "高供低需.prj"))


def test_split_shp_by_field_standalone(boundary_shp, tmp_path):
    out_dir = str(tmp_path / "split_only")
    counts = split_shp_by_field(boundary_shp, "地名", out_dir)
    assert counts == {"甲镇": 1, "乙镇": 1}


def test_report_supports_dict_access(boundary_shp, table_csv, tmp_path):
    report = join_boundary({
        "src_shp": boundary_shp,
        "table_path": table_csv,
        "shp_key": "镇级码",
        "table_key": "边界行政代码",
        "keep_src_fields": ["地名"],
        "add_fields": [("S_NOM", "名义供给S", "N", 12, 4)],
        "out_path": str(tmp_path / "out" / "dict"),
    })
    assert report["matched"] == report.matched
    assert report.get("records") == 2


def test_missing_table_key_column_raises(boundary_shp, table_csv, tmp_path):
    with pytest.raises(DataError):
        join_boundary({
            "src_shp": boundary_shp,
            "table_path": table_csv,
            "shp_key": "镇级码",
            "table_key": "不存在的列",
            "out_path": str(tmp_path / "out" / "bad"),
        })


def test_missing_shp_key_field_raises(boundary_shp, table_csv, tmp_path):
    with pytest.raises(DataError):
        join_boundary({
            "src_shp": boundary_shp,
            "table_path": table_csv,
            "shp_key": "不存在的字段",
            "table_key": "边界行政代码",
            "out_path": str(tmp_path / "out" / "bad2"),
        })


def test_config_requires_keys(boundary_shp, table_csv):
    with pytest.raises(ConfigError):
        JobConfig.from_dict({"src_shp": boundary_shp})          # 缺 out_path
    with pytest.raises(ConfigError):
        JobConfig.from_dict({"src_shp": boundary_shp, "out_path": "x",
                             "table_path": table_csv})          # 缺 table_key / shp_key
    with pytest.raises(ConfigError):
        JobConfig.from_dict({"src_shp": boundary_shp, "out_path": "x",
                             "encoding": "latin-1"})
    with pytest.raises(ConfigError):
        JobConfig.from_dict({"src_shp": boundary_shp, "out_path": "x",
                             "add_fields": [("A", "列", "X", 10, 0)]})   # 类型非法


def test_duplicate_output_field_raises(boundary_shp, table_csv, tmp_path):
    with pytest.raises(ConfigError):
        join_boundary({
            "src_shp": boundary_shp,
            "table_path": table_csv,
            "shp_key": "镇级码",
            "table_key": "边界行政代码",
            "keep_src_fields": ["地名"],
            "add_fields": [("地名", "名义供给S", "C", 10, 0)],
            "out_path": str(tmp_path / "out" / "dup"),
        })
