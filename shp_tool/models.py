# -*- coding: utf-8 -*-
"""领域模型：配置、字段规格、运行报告。

数据流：外部传入 dict -> JobConfig（校验+归一化）-> pipeline -> JoinReport。
上层（CLI / Web）只和这三个类型打交道，不再各自拼字典。
"""
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from .errors import ConfigError, InvalidInput

# 支持的 dbf 编码
SUPPORTED_ENCODINGS = ("utf-8", "gbk")
# 字段类型白名单（C 文本 / N 数值 / F 浮点）
SUPPORTED_FIELD_TYPES = ("C", "N", "F")


@dataclass(frozen=True)
class FieldSpec:
    """一个输出字段的规格。

    source_column 只在「挂接」时有意义：指向结果表里取值的列名；
    保留原字段时为空串。
    """

    name: str
    source_column: str = ""
    ftype: str = "C"      # C 文本 / N 数值 / F 浮点
    size: int = 80        # 宽度（字节，中文按 3 字节算）
    decimal: int = 0

    @classmethod
    def from_tuple(cls, value: Sequence) -> "FieldSpec":
        """旧写法：(输出字段名, 表格列名, 类型, 宽度, 小数位)。"""
        if isinstance(value, FieldSpec):
            return value
        if not isinstance(value, (tuple, list)) or len(value) < 5:
            raise ConfigError(
                "add_fields 的每一项应是 5 元组 "
                "(输出字段名, 表格列名, 类型, 宽度, 小数位)，实际: %r" % (value,))
        name, column, ftype, size, dec = value[:5]
        if not str(column).strip():
            raise ConfigError("add_fields 里字段 %r 的表格列名不能为空" % (name,))
        return cls(name=str(name), source_column=str(column).strip(),
                   ftype=_type_code(ftype), size=int(size), decimal=int(dec))

    @classmethod
    def from_reader(cls, field_tuple) -> "FieldSpec":
        """由读取到的字段规格（name, type, size, decimal）构造。"""
        name, ftype, size, decimal = field_tuple[0], field_tuple[1], field_tuple[2], field_tuple[3]
        return cls(name=str(name), ftype=_type_code(ftype),
                   size=int(size), decimal=int(decimal))

    def as_dbf_tuple(self):
        """写 dbf 时用：(字段名, 类型, 宽度, 小数位)。"""
        return (self.name, self.ftype, self.size, self.decimal)

    def as_config_tuple(self):
        """回写配置时用：(字段名, 来源列, 类型, 宽度, 小数位)。"""
        return (self.name, self.source_column, self.ftype, self.size, self.decimal)

    def validate(self) -> None:
        if not self.name:
            raise ConfigError("字段名不能为空")
        if self.ftype not in SUPPORTED_FIELD_TYPES:
            raise ConfigError(
                "字段 %s 的类型 %r 不支持，只能是 %s"
                % (self.name, self.ftype, "/".join(SUPPORTED_FIELD_TYPES)))
        if self.size <= 0:
            raise ConfigError("字段 %s 的宽度必须为正数" % self.name)
        if self.decimal < 0 or self.decimal > self.size:
            raise ConfigError("字段 %s 的小数位不合法: %s" % (self.name, self.decimal))


@dataclass(frozen=True)
class JobConfig:
    """一次处理的完整配置（已校验、已归一化）。

    凡是 Optional 的项都表示「不做这一步」：没有 table_path 就不挂接，
    没有 target_epsg 就不投影，没有 split_field 就不拆分。
    """

    src_shp: str
    out_path: str
    table_path: str | None = None
    table_key: str = ""
    shp_key: str = ""
    sheet: str | None = None
    encoding: str = "utf-8"
    keep_unmatched: bool = True
    keep_src_fields: tuple[str, ...] = ()
    add_fields: tuple[FieldSpec, ...] = ()
    source_epsg: int | None = None
    target_epsg: int | None = None
    prj_template: str | None = None
    split_field: str | None = None
    split_dir: str | None = None

    # ---------------------------------------------------------------- 构造
    @classmethod
    def from_dict(cls, cfg: Mapping[str, Any]) -> "JobConfig":
        """校验外部字典并转成 JobConfig；缺省值在这里补齐。"""
        if not isinstance(cfg, Mapping):
            raise ConfigError("配置必须是字典，实际: %r" % (type(cfg).__name__,))
        cfg = dict(cfg)

        for key in ("src_shp", "out_path"):
            if not cfg.get(key):
                raise ConfigError("配置缺少必填项: %s" % key)

        encoding = str(cfg.get("encoding") or "utf-8").lower()
        if encoding not in SUPPORTED_ENCODINGS:
            raise ConfigError("encoding 只能是 %s，实际: %s"
                              % ("/".join(SUPPORTED_ENCODINGS), encoding))

        add_fields = tuple(FieldSpec.from_tuple(f) for f in (cfg.get("add_fields") or ()))
        for spec in add_fields:
            spec.validate()

        keep_fields = cfg.get("keep_src_fields") or ()
        if isinstance(keep_fields, str):
            raise ConfigError("keep_src_fields 应该是列表，不是字符串")

        table_path = cfg.get("table_path") or None
        if table_path and not cfg.get("table_key"):
            raise ConfigError("挂了结果表就必须给 table_key（表格连接键列名）")
        if table_path and not cfg.get("shp_key"):
            raise ConfigError("挂了结果表就必须给 shp_key（边界 shp 连接键字段名）")

        split_field = cfg.get("split_field") or None
        split_dir = cfg.get("split_dir") or None
        if split_field and not split_dir:
            raise ConfigError("给了 split_field 就必须给 split_dir")

        return cls(
            src_shp=str(cfg["src_shp"]),
            out_path=str(cfg["out_path"]),
            table_path=str(table_path) if table_path else None,
            table_key=str(cfg.get("table_key") or ""),
            shp_key=str(cfg.get("shp_key") or ""),
            sheet=str(cfg["sheet"]) if cfg.get("sheet") else None,
            encoding=encoding,
            keep_unmatched=bool(cfg.get("keep_unmatched", True)),
            keep_src_fields=tuple(str(f) for f in keep_fields),
            add_fields=add_fields,
            source_epsg=_optional_int(cfg.get("source_epsg"), "source_epsg"),
            target_epsg=_optional_int(cfg.get("target_epsg"), "target_epsg"),
            prj_template=str(cfg["prj_template"]) if cfg.get("prj_template") else None,
            split_field=str(split_field) if split_field else None,
            split_dir=str(split_dir) if split_dir else None,
        )

    def to_dict(self) -> dict:
        return {
            "src_shp": self.src_shp,
            "out_path": self.out_path,
            "table_path": self.table_path,
            "table_key": self.table_key,
            "shp_key": self.shp_key,
            "sheet": self.sheet,
            "encoding": self.encoding,
            "keep_unmatched": self.keep_unmatched,
            "keep_src_fields": list(self.keep_src_fields),
            "add_fields": [list(f.as_config_tuple()) for f in self.add_fields],
            "source_epsg": self.source_epsg,
            "target_epsg": self.target_epsg,
            "prj_template": self.prj_template,
            "split_field": self.split_field,
            "split_dir": self.split_dir,
        }


def _type_code(value) -> str:
    """把 pyshp 的 FieldType 枚举 / 字符串统一成 'C' / 'N' / 'F'。"""
    return str(getattr(value, "value", value)).upper()


def _optional_int(value, name) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        raise InvalidInput("%s 必须是整数 EPSG 代码，实际: %r" % (name, value))


@dataclass
class JoinReport:
    """一次处理的统计报告。

    保留 __getitem__，让历史代码里 report["matched"] 这种写法继续可用。
    """

    records: int = 0
    matched: int = 0
    unmatched: int = 0
    unmatched_keys: list = field(default_factory=list)
    unused_table_keys: list = field(default_factory=list)
    output: str = ""
    split_counts: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "records": self.records,
            "matched": self.matched,
            "unmatched": self.unmatched,
            "unmatched_keys": list(self.unmatched_keys),
            "unused_table_keys": list(self.unused_table_keys),
            "output": self.output,
            "split_counts": dict(self.split_counts),
        }

    # 兼容旧的字典式访问
    def __getitem__(self, key):
        return self.as_dict()[key]

    def get(self, key, default=None):
        return self.as_dict().get(key, default)

    def __contains__(self, key):
        return key in self.as_dict()
