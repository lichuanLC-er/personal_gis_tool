# -*- coding: utf-8 -*-
"""兼容入口（旧路径）：`python shp_join_tool.py` 仍然可用。

实现已经迁到 shp_tool 包：
  shp_tool/io          表格读取、shapefile 读写
  shp_tool/geometry    几何取 2D 顶点 + 坐标变换
  shp_tool/models      配置 / 字段规格 / 报告
  shp_tool/pipeline    挂接 -> 投影 -> 拆分
  shp_tool/api         FastAPI 外壳
  shp_tool/cli         命令行外壳

换自己的数据有两种方式：
  1. 改 shp_tool/config.py 里的 DEMO_CONFIG；
  2. 写一个 JSON 配置，跑 `python -m shp_tool run my_config.json`。
"""
from shp_tool import *  # noqa: F401,F403
from shp_tool.config import DEMO_CONFIG as CONFIG  # noqa: F401
from shp_tool.geometry import transform_shape  # noqa: F401
from shp_tool.io import read_table, write_shp  # noqa: F401
from shp_tool.pipeline import (  # noqa: F401
    join_boundary,
    reproject_shp,
    run_job,
    split_shp_by_field,
)

if __name__ == "__main__":
    print(join_boundary(CONFIG))
