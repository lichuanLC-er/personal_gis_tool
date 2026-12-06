# -*- coding: utf-8 -*-
"""配置层：内置示例配置 + JSON 配置文件读取。

配置一律用普通字典承载，由 models.JobConfig 负责校验和归一化，
这样 CLI（JSON 文件）、Web（表单）、脚本（字典）三种入口共用同一套规则。
"""
import json
import os

from .errors import ConfigError, InvalidInput

# 内置示例：济南 161 乡镇四象限（改这里就跑自己的数据）
DEMO_CONFIG = {
    # 边界 shp
    "src_shp": r"D:\挑战杯\四象限\四象限\济南市161乡镇级边界_2024.shp",
    # 结果表（xlsx / csv）
    "table_path": r"D:\挑战杯\供需数据汇总_修正版\05_供需四象限分析\161乡镇_供需四象限_新模型.xlsx",
    "sheet": "四象限分类",
    # 连接键
    "shp_key": "镇级码",
    "table_key": "边界行政代码",
    # 保留原边界字段
    "keep_src_fields": ["地名", "镇级码", "县级"],
    # 挂接进来的新字段：(输出字段名, 表格列名, 类型, 宽度, 小数位)
    "add_fields": [
        ("S_NOM", "名义供给S", "N", 12, 4),
        ("DEMAND", "需求本底D", "N", 12, 4),
        ("FRICTION", "空间摩擦F", "N", 12, 4),
        ("S_FIX", "有效供给S′", "N", 12, 4),
        ("Q_NOM", "名义象限", "C", 16, 0),
        ("Q_FIX", "修正后象限", "C", 16, 0),
        ("CROSS", "是否跨象限", "C", 4, 0),
    ],
    # 输出主表
    "out_path": r"D:\挑战杯\个人GIS工具\输出示例\Township_Quadrant_ALL",
    # 重投影（不给 target_epsg 则保持原坐标系）
    "source_epsg": 4326,
    "target_epsg": 32650,                        # WGS84 UTM Zone 50N
    "prj_template": r"D:\挑战杯\161乡镇.prj",     # 现成 ESRI 格式 prj 模板，可选
    # 按修正后象限拆分（不需要就删掉这两行）
    "split_field": "Q_FIX",
    "split_dir": r"D:\挑战杯\个人GIS工具\输出示例\按修正象限拆分",
    "encoding": "utf-8",
    # 未匹配的边界要素是否保留（默认 True：几何保留、挂接字段留空）
    "keep_unmatched": True,
}


def load_config(path) -> dict:
    """读 JSON 配置文件，返回原始字典（校验交给 JobConfig.from_dict）。

    用 utf-8-sig 读取：Windows 记事本 / PowerShell 5.1 另存的 UTF-8 常带 BOM，
    严格按 utf-8 解析会报 "Unexpected UTF-8 BOM"。
    """
    if not os.path.exists(path):
        raise InvalidInput("配置文件不存在: %s" % path)
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except json.JSONDecodeError as exc:
        raise ConfigError("配置文件不是合法 JSON（%s）: %s" % (path, exc))
    if not isinstance(data, dict):
        raise ConfigError("配置文件顶层必须是 JSON 对象: %s" % path)
    return data


def save_config(cfg, path) -> None:
    """把配置（dict 或 JobConfig）写回 JSON，便于把调试好的参数留存。"""
    data = cfg.to_dict() if hasattr(cfg, "to_dict") else dict(cfg)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
