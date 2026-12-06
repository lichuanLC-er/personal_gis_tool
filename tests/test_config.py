# -*- coding: utf-8 -*-
"""配置层与 Windows 编码兼容性测试（BOM 是真实踩过的坑）。"""
import json

import pytest

from shp_tool import join_boundary
from shp_tool.cli import main
from shp_tool.config import DEMO_CONFIG, load_config, save_config
from shp_tool.errors import ConfigError, InvalidInput


def test_load_config_tolerates_utf8_bom(tmp_path):
    """记事本 / PowerShell 5.1 存的 UTF-8 常带 BOM。"""
    path = tmp_path / "cfg.json"
    path.write_bytes(b"\xef\xbb\xbf" + json.dumps({"a": 1}).encode("utf-8"))
    assert load_config(str(path)) == {"a": 1}


def test_load_config_rejects_bad_json(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{ not json", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(str(path))


def test_load_config_rejects_non_object(tmp_path):
    path = tmp_path / "list.json"
    path.write_text("[1, 2, 3]", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(str(path))


def test_load_config_missing_file(tmp_path):
    with pytest.raises(InvalidInput):
        load_config(str(tmp_path / "nope.json"))


def test_save_and_load_roundtrip(tmp_path):
    path = tmp_path / "demo.json"
    save_config(DEMO_CONFIG, str(path))
    loaded = load_config(str(path))
    assert loaded["src_shp"] == DEMO_CONFIG["src_shp"]
    assert loaded["add_fields"][0] == list(DEMO_CONFIG["add_fields"][0])


def test_cli_returns_1_on_bad_config(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{ not json", encoding="utf-8")
    assert main(["run", str(bad)]) == 1        # 不抛异常，只返回非 0


def test_cli_help_returns_2(capsys):
    assert main([]) == 2
    assert "usage" in capsys.readouterr().out


def test_csv_with_bom_can_join(boundary_shp, tmp_path):
    """带 BOM 的 CSV，第一列名不能变成 \\ufeff边界行政代码。"""
    path = tmp_path / "bom.csv"
    path.write_bytes(
        b"\xef\xbb\xbf" + "边界行政代码,名义供给S\n370100001,1.5\n".encode("utf-8"))
    report = join_boundary({
        "src_shp": boundary_shp,
        "table_path": str(path),
        "shp_key": "镇级码",
        "table_key": "边界行政代码",
        "keep_src_fields": ["地名"],
        "add_fields": [("S_NOM", "名义供给S", "N", 12, 4)],
        "out_path": str(tmp_path / "out" / "bom"),
    })
    assert report.matched == 1
