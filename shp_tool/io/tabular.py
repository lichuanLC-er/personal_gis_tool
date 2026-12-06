# -*- coding: utf-8 -*-
"""属性表读取：xlsx / csv -> {连接键: {列名: 值}}。

流式读取：不把整张表一次性装进内存；可只保留挂接真正用到的列。
"""
import csv

from ..errors import DataError


def read_table(path, key_col, sheet=None, encoding="utf-8", columns=None):
    """读 xlsx / csv，返回 {键: {列名: 值}}。

    key_col  连接键列名（必填）
    columns  只保留这些列；None = 全取。挂接时传用到的列即可，显著省内存。
    """
    key_col = str(key_col).strip()
    wanted = None
    if columns is not None:
        wanted = {str(c).strip() for c in columns}
        wanted.add(key_col)

    if str(path).lower().endswith(".xlsx"):
        return _read_xlsx(path, key_col, sheet, wanted)
    return _read_csv(path, key_col, encoding, wanted)


def _read_xlsx(path, key_col, sheet, wanted):
    import openpyxl

    table = {}
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        worksheet = workbook[sheet] if sheet else workbook.worksheets[0]
        rows = worksheet.iter_rows(values_only=True)      # 生成器：逐行读，不整体 materialize
        try:
            header_row = next(rows)
        except StopIteration:
            return table
        header = [str(h).strip() if h is not None else "" for h in header_row]
        if key_col not in header:
            raise DataError("表格里找不到连接键列 %r，现有列：%s" % (key_col, header))
        key_idx = header.index(key_col)
        keep_idx = [i for i, name in enumerate(header) if wanted is None or name in wanted]
        for row in rows:
            if row is None or key_idx >= len(row) or row[key_idx] is None:
                continue
            key = str(row[key_idx]).strip()
            if key:
                table[key] = {header[i]: row[i] for i in keep_idx if i < len(row)}
    finally:
        workbook.close()
    return table


def _read_csv(path, key_col, encoding, wanted):
    table = {}
    # utf-8 用 utf-8-sig 读：Excel / 记事本导出的 CSV 常带 BOM，
    # 否则第一个列名会多出 \ufeff，连接键对不上
    open_encoding = "utf-8-sig" if str(encoding).lower() in ("utf-8", "utf8") else encoding
    with open(path, encoding=open_encoding, newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        if key_col not in fieldnames:
            raise DataError("表格里找不到连接键列 %r，现有列：%s" % (key_col, fieldnames))
        names = fieldnames if wanted is None else [n for n in fieldnames if n in wanted]
        for row in reader:
            key = (row.get(key_col) or "").strip()
            if key:
                table[key] = {name: row.get(name) for name in names}
    return table
