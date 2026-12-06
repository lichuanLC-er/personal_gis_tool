# -*- coding: utf-8 -*-
"""流式改造对比用的基准脚本（手动运行，pytest 不会收集它）。

用法：
    python tests/bench_memory.py [要素数] [每个面的顶点数]

默认 20000 个面 × 30 个顶点。输出：造数据耗时、处理耗时、Python 堆峰值、进程 RSS 峰值。
"""
import ctypes
import os
import sys
import tempfile
import time
import tracemalloc

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)


class _ProcessMemoryCounters(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_ulong),
        ("PageFaultCount", ctypes.c_ulong),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def rss_peak_mb():
    """Windows 下取进程峰值工作集；其它平台返回 None。"""
    try:
        counters = _ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(_ProcessMemoryCounters)
        handle = ctypes.windll.kernel32.GetCurrentProcess()
        ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb)
        return counters.PeakWorkingSetSize / 1024 / 1024
    except Exception:
        return None


def build_shp(path, n_features, n_points):
    """造 n 个相邻小面，EPSG:4326，一个字段 镇级码。"""
    import shapefile
    from pyproj import CRS

    started = time.time()
    writer = shapefile.Writer(path, shapeType=shapefile.POLYGON, encoding="utf-8")
    writer.field("镇级码", "C", 20)
    side = max(1, int(n_points ** 0.5))
    for i in range(n_features):
        x0 = 117.0 + (i % 500) * 0.001
        y0 = 36.0 + (i // 500) * 0.001
        ring = [(x0 + (k % side) * 0.0001, y0 + (k // side) * 0.0001)
                for k in range(n_points)]
        ring.append(ring[0])
        writer.poly([ring])
        writer.record("%09d" % i)
    writer.close()
    with open(path + ".prj", "w", encoding="utf-8") as f:
        f.write(CRS.from_epsg(4326).to_wkt())
    return time.time() - started


def build_table(path, n_rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("边界行政代码,名义供给S\n")
        for i in range(n_rows):
            f.write("%09d,%.4f\n" % (i, i * 0.5))


def main():
    n_features = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
    n_points = int(sys.argv[2]) if len(sys.argv) > 2 else 30

    from shp_tool import join_boundary

    work = tempfile.mkdtemp(prefix="shpbench_")
    src = os.path.join(work, "big.shp")
    table = os.path.join(work, "table.csv")
    out = os.path.join(work, "out", "result")

    build_sec = build_shp(src, n_features, n_points)
    build_table(table, n_features)
    size_mb = os.path.getsize(src) / 1024 / 1024

    tracemalloc.start()
    started = time.time()
    report = join_boundary({
        "src_shp": src,
        "table_path": table,
        "shp_key": "镇级码",
        "table_key": "边界行政代码",
        "keep_src_fields": ["镇级码"],
        "add_fields": [("S_NOM", "名义供给S", "N", 12, 4)],
        "out_path": out,
        "source_epsg": 4326,
        "target_epsg": 32650,
    })
    elapsed = time.time() - started
    _current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    print("")
    print("要素数           : %d" % n_features)
    print("每面顶点数       : %d" % n_points)
    print("源 shp 体积      : %.1f MB" % size_mb)
    print("造数据耗时       : %.1f s" % build_sec)
    print("处理耗时         : %.1f s" % elapsed)
    print("Python 堆峰值    : %.1f MB" % (peak / 1024 / 1024))
    rss = rss_peak_mb()
    if rss:
        print("进程 RSS 峰值    : %.1f MB" % rss)
    print("输出要素数       : %d（匹配 %d）" % (report.records, report.matched))

    import shutil
    shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
