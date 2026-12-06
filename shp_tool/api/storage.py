# -*- coding: utf-8 -*-
"""Web 层用的临时文件工具：安全解压、目录打包。"""
import os
import shutil
import zipfile

from ..errors import InvalidInput

# 允许从上传包中解出的扩展名
SHP_EXTS = (".shp", ".shx", ".dbf", ".prj", ".cpg")
# 一套 shapefile 至少要有这三件
REQUIRED_EXTS = (".shx", ".dbf")


def safe_extract(zip_path, dest):
    """解压 shapefile 压缩包（防路径穿越），返回主 .shp 的路径。"""
    os.makedirs(dest, exist_ok=True)
    try:
        archive = zipfile.ZipFile(zip_path)
    except zipfile.BadZipFile:
        raise InvalidInput("上传的不是有效的 zip 压缩包")

    main_shp = None
    shp_count = 0
    with archive:
        for member in archive.namelist():
            parts = member.replace("\\", "/").split("/")
            if member.startswith(("/", "\\")) or ".." in parts:
                continue                                   # 拒绝绝对路径与穿越
            ext = os.path.splitext(member)[1].lower()
            if ext not in SHP_EXTS:
                continue
            target = os.path.join(dest, os.path.basename(member))
            with archive.open(member) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)
            if ext == ".shp":
                main_shp = target
                shp_count += 1

    if not main_shp:
        raise InvalidInput("压缩包内未找到 .shp 文件")
    if shp_count > 1:
        raise InvalidInput("压缩包内有 %d 个 .shp，请一次只上传一套" % shp_count)

    base = os.path.splitext(main_shp)[0]
    missing = [e for e in REQUIRED_EXTS if not os.path.exists(base + e)]
    if missing:
        raise InvalidInput("shapefile 必须成套，缺少 %s" % "、".join(missing))
    return main_shp


def collect_files(root):
    """收集目录下所有文件（含子目录）。"""
    files = []
    for dirpath, _dirs, names in os.walk(root):
        for name in names:
            files.append(os.path.join(dirpath, name))
    return files


def zip_dir(root, zip_path):
    """把一个目录打成 zip（保留相对路径）。"""
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in collect_files(root):
            zf.write(path, os.path.relpath(path, root))
    return zip_path
