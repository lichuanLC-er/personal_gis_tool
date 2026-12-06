# -*- coding: utf-8 -*-
"""命令行入口：python -m shp_tool <run|demo>，或安装后的 shp-tool 命令。"""
import argparse
import sys

from . import __version__
from .config import DEMO_CONFIG, load_config
from .errors import ShpToolError
from .models import JobConfig
from .pipeline import run_job


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shp-tool",
        description="不依赖 ArcGIS 的 Shapefile 挂接 / 投影 / 拆分工具",
    )
    parser.add_argument("--version", action="version", version="shp-tool %s" % __version__)
    sub = parser.add_subparsers(dest="command", metavar="{run,demo}")

    p_run = sub.add_parser("run", help="按 JSON 配置文件跑一次处理")
    p_run.add_argument("config", help="配置文件路径（键名同 JobConfig 字段）")

    sub.add_parser("demo", help="用内置示例配置跑一次（济南 161 乡镇四象限）")
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command not in ("run", "demo"):
        parser.print_help()
        return 2

    try:
        raw = load_config(args.config) if args.command == "run" else DEMO_CONFIG
        report = run_job(JobConfig.from_dict(raw))
    except ShpToolError as exc:
        print("失败: %s" % exc, file=sys.stderr)
        return 1
    print(report.as_dict())
    return 0
