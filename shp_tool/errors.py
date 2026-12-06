# -*- coding: utf-8 -*-
"""业务异常：区分「调用方输入错」和「数据内容错」，方便 Web 层映射状态码。"""


class ShpToolError(Exception):
    """本工具所有业务异常的基类。"""


class InvalidInput(ShpToolError):
    """输入不合法：文件缺失、压缩包缺件、EPSG 非法、编码不支持等。"""


class DataError(ShpToolError):
    """数据内容有问题：连接键列不存在、结果表为空、拆分字段不在输出里等。"""


class ConfigError(ShpToolError):
    """配置项缺失或互相矛盾，例如挂了表却没给 table_key。"""
