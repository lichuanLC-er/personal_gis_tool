# -*- coding: utf-8 -*-
"""核心流程层：挂接 / 投影 / 拆分。

这一层不碰 HTTP、不读命令行参数，只认 JobConfig，返回 JoinReport；
CLI 和 Web 都只是它的外壳。
"""
import collections
import os

import shapefile
from pyproj import CRS, Transformer

from .errors import ConfigError, DataError, InvalidInput
from .geometry import base_shape_type, transform_shape
from .io import (
    ensure_parent_dir,
    prj_path,
    read_table,
    read_text,
    safe_filename,
    source_field_specs,
    write_shp,
)
from .models import JobConfig, JoinReport


def _as_job(cfg) -> JobConfig:
    return cfg if isinstance(cfg, JobConfig) else JobConfig.from_dict(cfg)


def _build_transformer(src_shp, source_epsg, target_epsg, prj_template):
    """返回 (transformer, prj_text)；不投影时 transformer 为 None。"""
    src_prj = prj_path(src_shp)
    if not target_epsg:
        return None, (read_text(src_prj) if src_prj else None)

    if source_epsg:
        src_crs = CRS.from_epsg(source_epsg)
    else:
        if not src_prj:
            raise InvalidInput(
                "源 shp 缺少 .prj，无法推断源坐标系，请显式提供 source_epsg: %s" % src_shp)
        try:
            src_crs = CRS.from_wkt(read_text(src_prj))
        except Exception as exc:                      # pyproj 的异常类型不固定
            raise InvalidInput("无法解析 .prj（%s）: %s" % (src_prj, exc))
    try:
        target_crs = CRS.from_epsg(target_epsg)
    except Exception as exc:
        raise InvalidInput("target_epsg 非法: %r (%s)" % (target_epsg, exc))

    transformer = Transformer.from_crs(src_crs, target_crs, always_xy=True)
    # 优先复用现成 ESRI 格式 prj 模板（ArcMap 10.8 兼容性最好），否则写 WKT
    if prj_template and os.path.exists(prj_template):
        prj_text = read_text(prj_template)
    else:
        prj_text = target_crs.to_wkt()
    return transformer, prj_text


def _plan_fields(job, src_fields, src_specs):
    """决定输出字段：保留哪些原字段 + 挂接哪些新字段。"""
    keep_names = [n for n in job.keep_src_fields if n in src_specs]
    if not keep_names and not job.add_fields:
        keep_names = list(src_fields)
    specs = [src_specs[n] for n in keep_names] + list(job.add_fields)
    if not specs:
        raise ConfigError("输出没有任何字段：请至少保留一个原字段，或在 add_fields 里指定新字段")
    names = [s.name for s in specs]
    dupes = [n for n, c in collections.Counter(names).items() if c > 1]
    if dupes:
        raise ConfigError("输出字段重名：%s（保留的原字段和新增字段撞名了）" % dupes)
    return keep_names, specs


def _split_records(shape_records, field_specs, split_field, split_dir,
                   prj_text, encoding, geom_type):
    """按某个输出字段把记录分组，各写一套 shp；返回 {分组名: 要素数}。"""
    names = [s.name for s in field_specs]
    if split_field not in names:
        raise DataError("拆分字段 %r 不在输出字段里，现有字段：%s" % (split_field, names))
    idx = names.index(split_field)

    groups = collections.defaultdict(list)
    for geom, values in shape_records:
        groups[str(values[idx])].append((geom, values))

    os.makedirs(split_dir, exist_ok=True)
    counts = {}
    for label, items in groups.items():
        safe = safe_filename(label)
        write_shp(os.path.join(split_dir, safe), field_specs, items, prj_text,
                  encoding=encoding, shape_type=geom_type)
        counts[safe] = len(items)
        print("  拆分 %s: %d 个" % (safe, len(items)))
    return counts


def run_job(job: JobConfig) -> JoinReport:
    """执行一次完整处理：读表 -> 挂接 -> 可选投影 -> 写主表 -> 可选拆分。"""
    # 1. 读结果表（可选，不给就跳过挂接）
    table = None
    if job.table_path:
        table = read_table(job.table_path, job.table_key,
                           sheet=job.sheet, encoding=job.encoding)
        if not table:
            raise DataError("结果表为空或没有读到任何数据行: %s" % job.table_path)

    reader = shapefile.Reader(job.src_shp, encoding=job.encoding)
    try:
        src_fields = [f[0] for f in reader.fields[1:]]
        src_specs = {spec.name: spec for spec in source_field_specs(reader)}
        geom_type = base_shape_type(reader.shapeType)

        keep_names, field_specs = _plan_fields(job, src_fields, src_specs)
        keep_idx = [src_fields.index(n) for n in keep_names]

        shp_key_idx = None
        if table is not None:
            if job.shp_key not in src_specs:
                raise DataError("边界 shp 里找不到连接键字段 %r，现有字段：%s"
                                % (job.shp_key, src_fields))
            shp_key_idx = src_fields.index(job.shp_key)

        transformer, prj_text = _build_transformer(
            job.src_shp, job.source_epsg, job.target_epsg, job.prj_template)

        shape_records = []
        unmatched = []
        used_keys = set()
        n_match = 0

        for sr in reader.iterShapeRecords():
            rec = list(sr.record)
            values = [rec[i] for i in keep_idx]
            if table is not None:
                key = str(rec[shp_key_idx]).strip()
                row = table.get(key)
                if row is None:
                    unmatched.append(key)
                    if not job.keep_unmatched:
                        continue
                    # 未匹配：几何保留、挂接字段留空，成图不会“缺块”
                    values.extend([None] * len(job.add_fields))
                else:
                    n_match += 1
                    used_keys.add(key)
                    for spec in job.add_fields:
                        value = row.get(spec.source_column)
                        values.append(None if value is None else value)

            shape_records.append((transform_shape(sr.shape, transformer), values))
    finally:
        reader.close()

    # 2. 写主表
    ensure_parent_dir(job.out_path)
    write_shp(job.out_path, field_specs, shape_records, prj_text,
              encoding=job.encoding, shape_type=geom_type)

    report = JoinReport(
        records=len(shape_records),
        matched=n_match,
        unmatched=len(unmatched),
        unmatched_keys=unmatched[:50],
        unused_table_keys=([k for k in table if k not in used_keys][:50] if table else []),
        output=job.out_path,
    )

    if table is not None:
        print("匹配 %d / 表中 %d 行；未匹配边界要素 %d 个%s"
              % (n_match, len(table), len(unmatched),
                 "" if job.keep_unmatched else "（已丢弃）"))
    else:
        print("未挂表，直接输出 %d 个要素" % len(shape_records))
    if unmatched:
        print("未匹配示例:", unmatched[:10])
    if report.unused_table_keys:
        print("表里有、边界没用到的键 %d 个，示例:" % len(report.unused_table_keys),
              report.unused_table_keys[:10])

    # 3. 按类别字段拆分
    if job.split_field and job.split_dir:
        report.split_counts = _split_records(
            shape_records, field_specs, job.split_field, job.split_dir,
            prj_text, job.encoding, geom_type)

    return report


def join_boundary(cfg) -> JoinReport:
    """挂接 + 可选投影 + 可选拆分（高层编排）。

    cfg 可以是 JobConfig，也可以是旧版字典（键名不变），
    不给 table_path 时自动退化成“只投影 / 只拆分”。
    """
    return run_job(_as_job(cfg))


def reproject_shp(src_shp, out_noext, source_epsg=None, target_epsg=None,
                  prj_template=None, encoding="utf-8"):
    """只重投影（不挂表、不拆分），返回写出的要素数。"""
    report = run_job(JobConfig(
        src_shp=src_shp,
        out_path=out_noext,
        source_epsg=source_epsg,
        target_epsg=target_epsg,
        prj_template=prj_template,
        encoding=encoding,
    ))
    return report.records


def split_shp_by_field(src_shp, field, out_dir, encoding="utf-8"):
    """只按字段拆分（不挂表、不投影），返回 {分组名: 要素数}。"""
    reader = shapefile.Reader(src_shp, encoding=encoding)
    try:
        field_specs = source_field_specs(reader)
        geom_type = base_shape_type(reader.shapeType)
        src_prj = prj_path(src_shp)
        prj_text = read_text(src_prj) if src_prj else None
        records = [(transform_shape(sr.shape), list(sr.record))
                   for sr in reader.iterShapeRecords()]
    finally:
        reader.close()
    return _split_records(records, field_specs, field, out_dir,
                          prj_text, encoding, geom_type)
