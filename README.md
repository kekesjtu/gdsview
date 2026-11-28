# gdsview

`gdsview` 将 GDSII 版图导出为单个离线 HTML，供版图和封装工程人员查看全层叠加和各层图形。把 HTML 复制到另一台电脑后，可直接用浏览器打开。

## 快速开始

在项目根目录使用 Python 3.13 和 [uv](https://docs.astral.sh/uv/)。将命令里的 `layout.gds` 换成自己的版图路径。

| 操作 | 命令 |
| --- | --- |
| 安装锁定的依赖 | `uv sync --locked` |
| 导出预览 | `uv run gdsview layout.gds` |
| 运行测试 | `uv run pytest` |
| 构建安装包 | `uv build --out-dir release` |

默认在输入文件旁生成 `layout.html`，命令成功时会打印输出文件的绝对路径。双击该文件即可预览。

## 选择 cell 和输出位置

cell 是可复用的版图单元，可以包含自己的图形，也可以引用其他 cell。命令会从选定的 cell 展开它能访问的图形。

- 只有一个顶层 cell 时自动选用。有多个顶层 cell 时，命令会列出候选。用 `--cell NAME` 选择展开起点，也可指定库内的子 cell 来单独查看。
- 用 `-o` 指定输出文件。输出目录须事先存在，已有同名 HTML 会被替换。

```powershell
uv run gdsview "C:\layouts\RDL test.gds" --cell TOP -o preview.html
```

## 查看图层

每行对应一个 `layer / datatype` 组合。页面默认叠加所有组，在同一坐标系中以不同颜色绘制。比例尺单位为 µm。

| 操作 | 结果 |
| --- | --- |
| 图层复选框 | 开关当前组 |
| 单看 | 仅显示当前组 |
| 恢复全层 | 显示所有组 |
| 滚轮或缩放按钮 | 缩放视口 |
| 拖动画布或按方向键 | 平移视口，使用方向键前请先聚焦画布 |
| 适应窗口 | 将整个版图放回视口中央 |

本版本预览二维多边形和路径。物理层序、厚度与 GDSII 文字标签暂不展示。

## 项目结构

`src/gdsview/` 存放命令行、GDSII 几何读取和 HTML 预览器。`tests/` 存放回归测试，`tools/` 留给可复用的维护工具。`release/` 存放本地构建产物。

## 文档

[协作规范](AGENTS.md) · [项目文档索引](docs/README.md)
