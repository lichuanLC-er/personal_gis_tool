# -*- coding: utf-8 -*-
"""Web 外壳测试：健康检查、三种用法、错误码映射。"""
import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

from shp_tool.api.app import create_app


@pytest.fixture
def client():
    return TestClient(create_app())


def post(client, boundary_zip, data=None, table=None):
    with open(boundary_zip, "rb") as fh:
        files = {"shp_zip": ("boundary.zip", fh, "application/zip")}
        if table:
            with open(table, "rb") as tf:
                files["table_file"] = ("table.csv", tf, "text/csv")
                return client.post("/api/process", files=files, data=data or {})
        return client.post("/api/process", files=files, data=data or {})


def zip_names(content):
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        return zf.namelist()


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_process_without_table_reprojects(client, boundary_zip):
    resp = post(client, boundary_zip,
                data={"source_epsg": "4326", "target_epsg": "32650"})
    assert resp.status_code == 200
    assert resp.headers["x-records"] == "2"
    names = zip_names(resp.content)
    assert "result.shp" in names
    assert "result.prj" in names
    assert "result.shp.prj" not in names


def test_process_with_table_joins(client, boundary_zip, table_csv):
    resp = post(client, boundary_zip, table=table_csv, data={
        "shp_key": "镇级码",
        "table_key": "边界行政代码",
        "keep_fields": json.dumps(["地名", "镇级码"]),
        "field_map": json.dumps([["S_NOM", "名义供给S", "N", 12, 4]]),
    })
    assert resp.status_code == 200
    assert resp.headers["x-matched"] == "1"
    assert resp.headers["x-unmatched"] == "1"
    assert resp.headers["x-records"] == "2"


def test_process_with_split(client, boundary_zip, full_table_csv):
    resp = post(client, boundary_zip, table=full_table_csv, data={
        "shp_key": "镇级码",
        "table_key": "边界行政代码",
        "keep_fields": json.dumps(["地名"]),
        "field_map": json.dumps([["Q_FIX", "修正后象限", "C", 16, 0]]),
        "split_field": "Q_FIX",
    })
    assert resp.status_code == 200
    assert any(name.startswith("split/") for name in zip_names(resp.content))


def test_missing_table_key_is_400(client, boundary_zip, table_csv):
    resp = post(client, boundary_zip, table=table_csv, data={"shp_key": "镇级码"})
    assert resp.status_code == 400


def test_field_map_without_table_is_400(client, boundary_zip):
    resp = post(client, boundary_zip, data={
        "field_map": json.dumps([["S_NOM", "名义供给S", "N", 12, 4]]),
    })
    assert resp.status_code == 400


def test_bad_encoding_is_400(client, boundary_zip):
    resp = post(client, boundary_zip, data={"encoding": "latin-1"})
    assert resp.status_code == 400


def test_missing_file_in_zip_is_400(client, boundary_shp, tmp_path):
    import os

    base = os.path.splitext(boundary_shp)[0]
    broken = tmp_path / "broken.zip"
    with zipfile.ZipFile(broken, "w") as zf:
        zf.write(base + ".shp", "only.shp")           # 缺 .shx / .dbf
    resp = post(client, str(broken))
    assert resp.status_code == 400
    assert "成套" in resp.json()["detail"]


def test_not_a_zip_is_400(client, tmp_path):
    bad = tmp_path / "not_a_zip.zip"
    bad.write_bytes(b"this is not a zip")
    resp = post(client, str(bad))
    assert resp.status_code == 400
