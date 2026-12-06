# -*- coding: utf-8 -*-
"""属性表读取：xlsx / csv -> {连接键: {列名: 值}}。"""
import csv

from ..errors import DataError


def read_table(path, key_col, sheet=None, encoding="utf-8"):
    """读 xlsx / csv，返回 {键: {列名: 值}}。

    key_col 是连接键列名；列名按 strip 后比较，找不到就抛 DataError。
    """
    key_col = str(key_col).strip()
    table = {}

    if str(path).lower().endswith(".xlsx"):
        import openpyxl

        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            ws = wb[sheet] if sheet else wb.worksheets[0]
            rows = list(ws.iter_rows(values_only=True))
            if not rows:
                return table
            header = [str(h).strip() if h is not None else "" for h in rows[0]]
            if key_col not in header:
                raise DataError("表格里找不到连接键列 %r，现有列：%s" % (key_col, header))
            ki = header.index(key_col)
            for r in rows[1:]:
                if r is None or r[ki] is None:
                    continue
                table[str(r[ki]).strip()] = {header[i]: r[i] for i in range(len(header))}
        finally:
            wb.close()
        return table

    # utf-8 用 utf-8-sig 读：Excel / 记事本导出的 CSV 常带 BOM，否则第一个列名会多出 \ufeff
    open_encoding = "utf-8-sig" if str(encoding).lower() in ("utf-8", "utf8") else encoding
    with open(path, encoding=open_encoding, newline="") as f:
        reader = csv.DictReader(f)
        if key_col not in (reader.fieldnames or []):
            raise DataError("表格里找不到连接键列 %r，现有列：%s"
                            % (key_col, reader.fieldnames))
        for row in reader:
            key = (row.get(key_col) or "").strip()
            if key:
                table[key] = row
    return table
