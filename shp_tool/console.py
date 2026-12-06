# -*- coding: utf-8 -*-
"""控制台编码：Windows 下把标准输出/错误流切成 UTF-8，避免 print 中文抛异常。"""
import sys


def enable_utf8_console():
    """把 stdout / stderr 切到 UTF-8（errors="replace"）。

    Windows 控制台或输出被重定向到文件时默认按 GBK 编码，打印中文可能抛
    UnicodeEncodeError；导入本包时统一改一次，命令行和服务端都不会再炸。
    对真实控制台无副作用（Windows 控制台走 WriteConsoleW，不走编码）。
    """
    for name in ("stdout", "stderr"):
        stream = getattr(sys, name, None)
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (ValueError, OSError):
            pass
