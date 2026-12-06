# -*- coding: utf-8 -*-
"""让 python -m shp_tool 等价于命令行工具。"""
import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
