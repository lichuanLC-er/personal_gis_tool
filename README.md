# personal_gis_tool

不依赖 ArcGIS 的 Shapefile 处理小工具：把 Excel / CSV 按“键”挂接到边界 shp，可选重投影、按类别拆分，输出标准 shp 五件套。纯 Python 实现（pyshp + pyproj），另附一个 FastAPI 上传接口。

> 为什么不用 ArcGIS：属性挂接（Add Join）在桌面版里点几下就能做，但批量、可复现、可脚本化很难受。这个工具把“读表 → 挂接 → 投影 → 拆分”固化成一条流水线。

## 能力

- **属性挂接**：按键匹配（不是空间连接），支持 `.xlsx` / `.csv`
- **可选重投影**：pyproj，EPSG → EPSG，可复用现成 ESRI 格式 `.prj` 模板
- **按输出字段拆分**：一次产出多个 shp
- **标准输出**：`.shp/.shx/.dbf/.prj/.cpg` 五件套，`.prj` / `.cpg` 与 `.shp` 同前缀，ArcMap / QGIS 直接识别坐标系
- **未匹配要素默认保留**（几何保留、挂接字段留空），成图不缺块；可改 `keep_unmatched=False` 恢复丢弃
- **流式写出**：读一条 → 挂接 → 变换 → 写一条，峰值内存与要素总数无关（8 万要素实测约 50 MB）
- **保留字段沿用源字段规格**：数值列不会退化成文本，也不会被截断
- **点 / 线 / 面自动识别**，Z / M 值降级为 2D
- **中文友好**：输出 UTF-8 + `.cpg`，控制台强制 UTF-8，JSON / CSV 带 BOM 也能读

## 安装

要求 Python ≥ 3.10。

```powershell
python -m pip install -r requirements.txt        # 命令行工具：pyshp / pyproj / openpyxl
python -m pip install -r requirements-web.txt    # 另加 FastAPI + uvicorn
python -m pip install -r requirements-dev.txt    # 另加 pytest / httpx（跑测试用）
```

## 用法

### 1. 命令行

```powershell
python -m shp_tool demo                  # 跑内置示例（济南 161 乡镇四象限）
python -m shp_tool run my_config.json    # 按 JSON 配置文件跑
python -m shp_tool --help
```

内置示例的数据路径在 `shp_tool/config.py` 的 `DEMO_CONFIG` 里，换成自己的即可。

### 2. Web 服务（在项目根目录执行）

```powershell
python -m uvicorn shp_tool.api.app:app --reload --port 8000
```

打开 <http://127.0.0.1:8000/docs> 上传：shp 打包成 zip（含 `.shp/.shx/.dbf`，`.prj/.cpg` 可选），结果表另传。不传结果表时按“只投影 / 只拆分”处理，返回打包好的 zip。

### 3. 单场景示例

| 脚本 | 场景 | 调用 |
|---|---|---|
| `examples/example1_纯挂接不投影不拆分.py` | 只把表挂到边界 | `join_boundary` |
| `examples/example2_挂接并重投影.py` | 挂接后换坐标系 | `join_boundary` |
| `examples/example3_挂接并按类别拆分.py` | 挂接后拆成多个 shp | `join_boundary` |
| `examples/example4_只重投影不挂表.py` | 已有图层换坐标系 | `reproject_shp` |
| `examples/example5_只按字段拆分不挂表.py` | 已有图层按字段拆开 | `split_shp_by_field` |

## 目录结构

```
shp_tool/                工具本体（分层）
├─ io/tabular.py         读 xlsx / csv
├─ io/shpfile.py         shp 读写、prj/cpg 命名、字段规格
├─ geometry.py           取 2D 顶点 + 坐标变换
├─ models.py             JobConfig / FieldSpec / JoinReport
├─ pipeline.py           挂接 → 投影 → 拆分（不依赖 HTTP）
├─ config.py             DEMO_CONFIG + JSON 配置读写
├─ cli.py                命令行入口（python -m shp_tool）
└─ api/                  FastAPI 外壳（app.py / storage.py）
tests/                   30 项测试，全部用合成数据，不依赖本机路径
examples/                5 个场景示例
shp_join_tool.py         旧入口兼容层
webapp/app.py            旧 Web 入口兼容层
输出示例/                济南 161 乡镇跑出来的样例
```

依赖方向是单向的：`api / cli → pipeline → models / io / geometry → errors`。

## 配置项（`JobConfig`）

| 字段 | 含义 |
|---|---|
| `src_shp` | 边界 shp 路径（必填） |
| `out_path` | 输出主表路径，不含扩展名（必填） |
| `table_path` | 结果表路径；不给就只做投影 / 拆分，不挂接 |
| `table_key` / `shp_key` | 两边的连接键列名 / 字段名（挂接时必填） |
| `sheet` | xlsx 工作表名（可选） |
| `keep_src_fields` | 保留的原边界字段；不填且无新增字段时保留全部 |
| `add_fields` | `[(输出名, 表格列名, 类型, 宽度, 小数位), ...]` |
| `source_epsg` / `target_epsg` | 源 / 目标坐标系列 EPSG；不给 `target_epsg` 则不投影 |
| `prj_template` | 现成 ESRI 格式 prj 模板（可选） |
| `split_field` / `split_dir` | 按哪个输出字段拆分、拆到哪 |
| `encoding` | 源 dbf 编码：`utf-8` / `gbk` |
| `keep_unmatched` | 未匹配要素是否保留，默认 `True` |

返回的 `JoinReport` 含 `records`、`matched`、`unmatched`、`unmatched_keys`、`unused_table_keys`、`split_counts`。

## 测试

```powershell
python -m pytest
```

35 项测试覆盖挂接、未匹配保留、字段规格、prj/cpg 命名、投影、拆分、配置校验、Web 接口、BOM 兼容、进度回调和流式拆分；全部使用临时生成的合成数据，不需要本机任何路径。

## 性能与内存

`pipeline` 是单遍流式：不缓存要素，结果表也只读挂接用到的列。

| 数据量 | 源 shp | 处理耗时 | Python 堆峰值 |
|---|---|---|---|
| 2 万面 × 30 顶点 | 10.5 MB | 6.9 s | 13.6 MB |
| 4 万面 × 30 顶点 | 21.1 MB | 14.7 s | 24.3 MB |
| 8 万面 × 30 顶点 | 42.1 MB | 29.2 s | 50.5 MB |

改造前是「全部读出 → 攒成列表 → 统一写」，2 万面 85 MB、4 万面 168 MB，随要素数线性增长，8 万面预计 330 MB 以上。现在剩余的增长来自结果表索引和"表里没用到的键"统计集合，不是几何缓存。

压测脚本：

```powershell
python tests/bench_memory.py 80000 30     # [要素数] [每个面顶点数]
```

拆分时按分类懒加载 Writer，最多同时 200 个分类（超过会明确报错）；4 个象限、12 个区县这种规模没有额外成本。

## 已知限制

- 只做**属性挂接**，不做空间连接（点落面内、面相交等）
- 跨基准面变换（如 Krasovsky → WGS84）默认不挂基准面格网，精度要求高时请用 ArcGIS / QGIS 的自带变换
- Z / M 值会被丢弃，输出统一为 2D
- DBF 字段名建议 ASCII 且 ≤ 10 字节，中文字段名会占用更多字节
- Web 接口是同步的，几万要素以上建议在命令行跑

## 许可

代码使用 MIT 许可，见 [LICENSE](LICENSE)。

`输出示例/` 与 `examples/` 中的数据仅用于演示。涉及中国行政区划边界的数据在公开传播前，请自行确认地图数据合规要求。
