# -*- coding: utf-8 -*-
"""FastAPI 外壳：表单 -> JobConfig -> pipeline -> 结果 zip。

三种用法由表单里传什么决定：
  1. 传 table_file：挂接（+ 可选投影 + 可选拆分）
  2. 不传 table_file + 传 target_epsg：只重投影
  3. 不传 table_file + 传 split_field：只按字段拆分
"""
import json
import os
import shutil
import tempfile

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from .. import __version__
from ..errors import ShpToolError
from ..models import JobConfig
from ..pipeline import run_job
from .storage import safe_extract, zip_dir


def create_app() -> FastAPI:
    app = FastAPI(title="Shp 挂接投影小工具", version=__version__)

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.post("/api/process")
    async def process(
        background: BackgroundTasks,
        shp_zip: UploadFile = File(..., description="shapefile 压缩包"),
        table_file: UploadFile | None = File(None, description="可选：xlsx / csv 结果表"),
        shp_key: str = Form("", description="边界 shp 连接键字段（挂接时必填）"),
        table_key: str = Form("", description="表格连接键列（挂接时必填）"),
        sheet: str = Form("", description="xlsx 工作表名（可选）"),
        keep_fields: str = Form("[]", description="JSON 数组：保留的原边界字段；空则保留全部"),
        field_map: str = Form("[]", description="JSON 数组：[输出名, 表格列, 类型, 宽度, 小数位]"),
        source_epsg: int | None = Form(None),
        target_epsg: int | None = Form(None),
        split_field: str = Form("", description="拆分字段；空 = 不拆分"),
        encoding: str = Form("utf-8", description="源 dbf 编码：utf-8 / gbk"),
        keep_unmatched: bool = Form(True, description="未匹配要素是否保留（挂接字段留空）"),
    ):
        tmp = tempfile.mkdtemp(prefix="shptool_")
        try:
            report = _process(
                tmp,
                shp_zip=shp_zip, table_file=table_file,
                shp_key=shp_key, table_key=table_key, sheet=sheet,
                keep_fields=keep_fields, field_map=field_map,
                source_epsg=source_epsg, target_epsg=target_epsg,
                split_field=split_field, encoding=encoding,
                keep_unmatched=keep_unmatched,
            )
            result_zip = zip_dir(os.path.join(tmp, "out"),
                                 os.path.join(tmp, "result.zip"))
            # 响应发完后再删临时目录（starlette 1.x 里是 add_task）
            background.add_task(shutil.rmtree, tmp, ignore_errors=True)
            return FileResponse(
                result_zip,
                media_type="application/zip",
                filename="shp_result.zip",
                headers={
                    "X-Matched": str(report.matched),
                    "X-Unmatched": str(report.unmatched),
                    "X-Records": str(report.records),
                },
            )
        except HTTPException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
        except ShpToolError as exc:          # 输入 / 数据问题 -> 400
            shutil.rmtree(tmp, ignore_errors=True)
            raise HTTPException(status_code=400, detail=str(exc))
        except Exception as exc:             # 兜底 -> 500
            shutil.rmtree(tmp, ignore_errors=True)
            raise HTTPException(status_code=500, detail="处理失败: %s" % exc)

    return app


def _process(tmp, *, shp_zip, table_file, shp_key, table_key, sheet,
             keep_fields, field_map, source_epsg, target_epsg,
             split_field, encoding, keep_unmatched):
    """把表单参数落盘、组装配置并跑核心流程，返回 JoinReport。"""
    try:
        keep_fields = json.loads(keep_fields or "[]")
        field_map = json.loads(field_map or "[]")
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="JSON 参数解析失败: %s" % exc)
    if not isinstance(keep_fields, list) or not isinstance(field_map, list):
        raise HTTPException(status_code=400, detail="keep_fields / field_map 必须是 JSON 数组")

    zip_path = os.path.join(tmp, "upload.zip")
    with open(zip_path, "wb") as f:
        shutil.copyfileobj(shp_zip.file, f)
    src_shp = safe_extract(zip_path, os.path.join(tmp, "shp"))

    out_dir = os.path.join(tmp, "out")
    cfg = {
        "src_shp": src_shp,
        "out_path": os.path.join(out_dir, "result"),
        "keep_src_fields": keep_fields,
        "add_fields": field_map,
        "encoding": encoding,
        "keep_unmatched": keep_unmatched,
    }

    has_table = bool(table_file and table_file.filename)
    if has_table:
        suffix = os.path.splitext(table_file.filename)[1]
        table_path = os.path.join(tmp, "table" + suffix)
        with open(table_path, "wb") as f:
            shutil.copyfileobj(table_file.file, f)
        cfg["table_path"] = table_path
        cfg["table_key"] = table_key
        cfg["shp_key"] = shp_key
        if sheet:
            cfg["sheet"] = sheet
    elif field_map:
        raise HTTPException(
            status_code=400,
            detail="没有上传结果表，field_map 应为空（不挂表时只做投影 / 拆分）")

    if source_epsg:
        cfg["source_epsg"] = source_epsg
    if target_epsg:
        cfg["target_epsg"] = target_epsg
    if split_field:
        cfg["split_field"] = split_field
        cfg["split_dir"] = os.path.join(out_dir, "split")

    return run_job(JobConfig.from_dict(cfg))


app = create_app()
