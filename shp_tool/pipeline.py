# -*- coding: utf-8 -*-
"""核心流程层：挂接 / 投影 / 拆分。

这一层不碰 HTTP、不读命令行参数，只认 JobConfig，返回 JoinReport；
CLI 和 Web 都只是它的外壳。

内存策略：**单遍流式**。读一条、挂接一条、变换一条、写一条，
最终峰值内存与要素总数无关（只与单个要素大小、结果表、打开的 Writer 数有关）。
"""
import collections
import os

import shapefile
from pyproj import CRS, Transformer

from .errors import ConfigError, DataError, InvalidInput
from .geometry import base_shape_type, transform_shape
from .io import (
    ensure_parent_dir,
    open_writer,
    prj_path,
    read_table,
    read_text,
    safe_filename,
    source_field_specs,
    write_one,
)
from .models import JobConfig, JoinReport

# 拆分时最多同时打开多少个 Writer（Windows 文件句柄有限，分类数通常只有几个到几十个）
MAX_OPEN_SPLIT_WRITERS = 200
# 报告里未匹配键、未用到的表键各保留多少条
REPORT_SAMPLE_SIZE = 50
# 每处理多少条回调一次进度
PROGRESS_EVERY = 500


def _as_job(cfg) -> JobConfig:
    return cfg if isinstance(cfg, JobConfig) else JobConfig.from_dict(cfg)


def _tick(on_progress, index, total):
    """按固定间隔回调进度（0~1），不影响主流程。"""
    if on_progress is not None and total and index % PROGRESS_EVERY == 0:
        on_progress(index / total)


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


def _split_index(job, field_specs):
    """校验拆分字段并返回它在输出字段里的下标；不拆分时返回 None。"""
    if not job.split_field:
        return None
    names = [s.name for s in field_specs]
    if job.split_field not in names:
        raise DataError("拆分字段 %r 不在输出字段里，现有字段：%s"
                        % (job.split_field, names))
    if not job.split_dir:
        raise ConfigError("给了 split_field 就必须给 split_dir")
    os.makedirs(job.split_dir, exist_ok=True)
    return names.index(job.split_field)


def run_job(job: JobConfig, on_progress=None) -> JoinReport:
    """执行一次完整处理：读表 -> 挂接 -> 可选投影 -> 流式写主表 -> 可选拆分。

    on_progress: 可选回调，参数是 0~1 的进度（每 500 条调用一次）。
    """
    # 1. 读结果表：只取挂接用到的列，别把整张表的所有列搬进内存
    table = None
    if job.table_path:
        columns = {spec.source_column for spec in job.add_fields}
        table = read_table(job.table_path, job.table_key, sheet=job.sheet,
                           encoding=job.encoding, columns=columns)
        if not table:
            raise DataError("结果表为空或没有读到任何数据行: %s" % job.table_path)

    report = JoinReport(output=job.out_path)
    used_keys = set()
    split_counts = {}
    split_writers = {}
    main_writer = None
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
        split_idx = _split_index(job, field_specs)

        # 2. 打开主表 Writer，边算边写；内存不随要素数增长
        ensure_parent_dir(job.out_path)
        main_writer = open_writer(job.out_path, field_specs, prj_text,
                                  job.encoding, geom_type)

        total = len(reader) or 0
        for index, shape_record in enumerate(reader.iterShapeRecords()):
            record = list(shape_record.record)
            values = [record[i] for i in keep_idx]

            if table is not None:
                key = str(record[shp_key_idx]).strip()
                row = table.get(key)
                if row is None:
                    report.unmatched += 1
                    if len(report.unmatched_keys) < REPORT_SAMPLE_SIZE:
                        report.unmatched_keys.append(key)
                    if not job.keep_unmatched:
                        _tick(on_progress, index, total)
                        continue
                    # 未匹配：几何保留、挂接字段留空，成图不会“缺块”
                    values.extend([None] * len(job.add_fields))
                else:
                    report.matched += 1
                    used_keys.add(key)
                    for spec in job.add_fields:
                        value = row.get(spec.source_column)
                        values.append(None if value is None else value)

            geom = transform_shape(shape_record.shape, transformer)
            write_one(main_writer, geom, values)
            report.records += 1

            # 3. 可选拆分：按分类懒加载 Writer，一边读一边分流
            if split_idx is not None:
                label = str(values[split_idx])
                safe = safe_filename(label)
                writer = split_writers.get(label)
                if writer is None:
                    if len(split_writers) >= MAX_OPEN_SPLIT_WRITERS:
                        raise DataError(
                            "拆分字段 %r 的取值超过 %d 个，无法同时写出；请先减少分类数"
                            % (job.split_field, MAX_OPEN_SPLIT_WRITERS))
                    writer = split_writers[label] = open_writer(
                        os.path.join(job.split_dir, safe), field_specs, prj_text,
                        job.encoding, geom_type)
                write_one(writer, geom, values)
                split_counts[safe] = split_counts.get(safe, 0) + 1

            _tick(on_progress, index, total)
    finally:
        if main_writer is not None:
            main_writer.close()
        for writer in split_writers.values():
            writer.close()
        reader.close()

    # 4. 报告
    if table is not None:
        print("匹配 %d / 表中 %d 行；未匹配边界要素 %d 个%s"
              % (report.matched, len(table), report.unmatched,
                 "" if job.keep_unmatched else "（已丢弃）"))
        report.unused_table_keys = [k for k in table if k not in used_keys][:REPORT_SAMPLE_SIZE]
    else:
        print("未挂表，直接输出 %d 个要素" % report.records)
    if report.unmatched_keys:
        print("未匹配示例:", report.unmatched_keys[:10])
    if report.unused_table_keys:
        print("表里有、边界没用到的键 %d 个，示例:" % len(report.unused_table_keys),
              report.unused_table_keys[:10])
    if split_idx is not None:
        report.split_counts = split_counts
        for name, count in split_counts.items():
            print("  拆分 %s: %d 个" % (name, count))

    return report


def join_boundary(cfg, on_progress=None) -> JoinReport:
    """挂接 + 可选投影 + 可选拆分（高层编排）。

    cfg 可以是 JobConfig，也可以是旧版字典（键名不变），
    不给 table_path 时自动退化成“只投影 / 只拆分”。
    """
    return run_job(_as_job(cfg), on_progress=on_progress)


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
    """只按字段拆分（不挂表、不投影），返回 {分组名: 要素数}。

    同样是单遍流式：按分类懒加载 Writer，不缓存要素。
    """
    counts = {}
    writers = {}
    reader = shapefile.Reader(src_shp, encoding=encoding)
    try:
        field_specs = source_field_specs(reader)
        names = [s.name for s in field_specs]
        if field not in names:
            raise DataError("拆分字段 %r 不在字段里，现有字段：%s" % (field, names))
        idx = names.index(field)
        geom_type = base_shape_type(reader.shapeType)
        src_prj = prj_path(src_shp)
        prj_text = read_text(src_prj) if src_prj else None
        os.makedirs(out_dir, exist_ok=True)

        for shape_record in reader.iterShapeRecords():
            values = list(shape_record.record)
            label = str(values[idx])
            safe = safe_filename(label)
            writer = writers.get(label)
            if writer is None:
                if len(writers) >= MAX_OPEN_SPLIT_WRITERS:
                    raise DataError("字段 %r 的取值超过 %d 个，无法同时写出"
                                    % (field, MAX_OPEN_SPLIT_WRITERS))
                writer = writers[label] = open_writer(
                    os.path.join(out_dir, safe), field_specs, prj_text,
                    encoding, geom_type)
            write_one(writer, transform_shape(shape_record.shape), values)
            counts[safe] = counts.get(safe, 0) + 1
    finally:
        for writer in writers.values():
            writer.close()
        reader.close()
    return counts
