from collections import defaultdict
from math import inf, isfinite
from pathlib import Path
from typing import TypedDict

import gdstk


class LayoutError(ValueError):
    """The source layout cannot be previewed."""


class Layer(TypedDict):
    layer: int
    datatype: int
    polygons: list[list[float]]


class Layout(TypedDict):
    source: str
    cell: str
    bounds: tuple[float, float, float, float]
    layers: list[Layer]


def _select_cell(library: gdstk.Library, name: str | None) -> gdstk.Cell:
    if name is not None:
        for cell in library.cells:
            if cell.name == name:
                return cell
        raise LayoutError(f"找不到 cell {name!r}。")

    top = library.top_level()
    if len(top) == 1:
        return top[0]
    if not top:
        raise LayoutError("GDSII 中没有顶层 cell。")
    candidates = "、".join(repr(name) for name in sorted(cell.name for cell in top))
    raise LayoutError(f"有多个顶层 cell。请用 --cell 指定一个：{candidates}。")


def _check_references(root: gdstk.Cell) -> None:
    # Check before asking the native library to recursively expand the layout.
    visiting = {root.name}
    visited = set()
    stack = [(root.name, iter(root.references))]
    while stack:
        name, references = stack[-1]
        reference = next(references, None)
        if reference is None:
            visiting.remove(name)
            visited.add(name)
            stack.pop()
            continue

        child = reference.cell
        if isinstance(child, str):
            raise LayoutError(f"cell {name!r} 引用了缺失的 cell {child!r}。")
        if child.name in visiting:
            raise LayoutError(f"cell {name!r} 和 {child.name!r} 之间存在循环引用。")
        if child.name not in visited:
            visiting.add(child.name)
            stack.append((child.name, iter(child.references)))


def load_layout(source: Path, cell_name: str | None = None) -> Layout:
    try:
        library = gdstk.read_gds(source)
    except (OSError, RuntimeError, ValueError) as error:
        raise LayoutError(f"无法读取 GDSII 文件 {source}。") from error

    cell = _select_cell(library, cell_name)
    _check_references(cell)
    scale_um = library.unit * 1_000_000
    if not isfinite(scale_um) or scale_um <= 0:
        raise LayoutError("GDSII 文件的坐标单位无效。")

    polygons_by_layer: dict[tuple[int, int], list[list[float]]] = defaultdict(list)
    xmin = ymin = inf
    xmax = ymax = -inf
    for polygon in cell.get_polygons():
        if polygon.size < 3:
            continue
        points = polygon.points * scale_um
        left, bottom = points.min(axis=0).tolist()
        right, top = points.max(axis=0).tolist()
        if not all(isfinite(value) for value in (left, bottom, right, top)):
            raise LayoutError(f"cell {cell.name!r} 包含无效坐标。")
        if left == right or bottom == top:
            continue
        xmin, ymin = min(xmin, left), min(ymin, bottom)
        xmax, ymax = max(xmax, right), max(ymax, top)
        polygons_by_layer[polygon.layer, polygon.datatype].append(points.ravel().tolist())

    if not polygons_by_layer:
        raise LayoutError(f"cell {cell.name!r} 中没有可绘制的图形。")

    return {
        "source": source.name,
        "cell": cell.name,
        "bounds": (xmin, ymin, xmax, ymax),
        "layers": [
            {"layer": layer, "datatype": datatype, "polygons": polygons}
            for (layer, datatype), polygons in sorted(polygons_by_layer.items())
        ],
    }
