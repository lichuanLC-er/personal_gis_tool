# -*- coding: utf-8 -*-
"""兼容入口：`uvicorn webapp.app:app` 仍然可用。

实现已经迁到 shp_tool.api，启动方式推荐用：
  python -m uvicorn shp_tool.api.app:app --reload --port 8000
"""
import os
import sys

# 让 uvicorn 从别的目录启动时也能导入 shp_tool 包
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shp_tool.api.app import app, create_app  # noqa: E402,F401

__all__ = ["app", "create_app"]
