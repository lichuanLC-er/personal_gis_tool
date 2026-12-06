# -*- coding: utf-8 -*-
"""shp_tool：不依赖 ArcGIS 的 Shapefile 挂接 / 投影 / 拆分工具。

分层：
  io/        表格读取与 shapefile 读写（只管文件）
  geometry   几何取 2D 顶点 + 坐标变换
  models     配置 / 字段规格 / 运行报告
  pipeline   核心流程（挂接 -> 投影 -> 拆分），不碰 HTTP
  api/       FastAPI 外壳
  cli        命令行外壳
"""
from .console import enable_utf8_console
from .errors import ConfigError, DataError, InvalidInput, ShpToolError
from .io import read_table, write_shp
from .models import FieldSpec, JobConfig, JoinReport
from .pipeline import join_boundary, reproject_shp, run_job, split_shp_by_field

__version__ = "0.3.0"

# 导入即修好 Windows 控制台的中文输出，命令行和服务端共用
enable_utf8_console()

__all__ = [
    "__version__",
    "ConfigError",
    "DataError",
    "FieldSpec",
    "InvalidInput",
    "JobConfig",
    "JoinReport",
    "ShpToolError",
    "join_boundary",
    "read_table",
    "reproject_shp",
    "run_job",
    "split_shp_by_field",
    "write_shp",
]
