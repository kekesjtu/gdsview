import json
import re
from math import pi
from pathlib import Path

import gdstk
import pytest

from gdsview.cli import main
from gdsview.export import write_html
from gdsview.layout import load_layout


@pytest.fixture
def layout_file(tmp_path: Path) -> Path:
    library = gdstk.Library(unit=2e-6, precision=1e-9)
    leaf = library.new_cell("LEAF")
    leaf.add(gdstk.rectangle((0, 0), (2, 1), layer=7, datatype=2))
    row = library.new_cell("ROW")
    row.add(gdstk.Reference(leaf, columns=2, rows=1, spacing=(5, 3)))
    top = library.new_cell("TOP")
    top.add(gdstk.Reference(row, origin=(10, -3), rotation=pi / 2))
    top.add(gdstk.FlexPath([(-1, 4), (1, 4)], 0.5, simple_path=True, layer=7))
    path = tmp_path / "版图.gds"
    library.write_gds(path)
    return path


def test_expands_hierarchy_array_and_path_in_micrometres(layout_file: Path):
    layout = load_layout(layout_file)
    assert layout["cell"] == "TOP"
    assert layout["bounds"] == pytest.approx((-2, -6, 20, 8.5))
    assert [(layer["layer"], layer["datatype"]) for layer in layout["layers"]] == [(7, 0), (7, 2)]
    path, rectangles = [layer["polygons"] for layer in layout["layers"]]
    assert len(path) == 1
    assert sorted(set(path[0][1::2])) == pytest.approx([7.5, 8.5])
    assert len(rectangles) == 2
    for points in rectangles:
        assert min(points[::2]) == pytest.approx(18)
        assert max(points[::2]) == pytest.approx(20)
    assert sorted(min(poly[1::2]) for poly in rectangles) == pytest.approx([-6, 4])


def test_default_output_embeds_layout_and_viewer(layout_file: Path, capsys):
    assert main([str(layout_file)]) == 0
    output = layout_file.with_suffix(".html")
    assert capsys.readouterr().out.strip() == str(output)
    html = output.read_text(encoding="utf-8")
    data = re.search(r'<script id="layout-data" type="application/json">(.*?)</script>', html)
    assert data is not None
    assert json.loads(data[1]) == json.loads(json.dumps(load_layout(layout_file)))
    assert "<canvas" in html
    assert "function draw()" in html
    assert "<script src=" not in html


def test_multiple_top_cells_and_explicit_child(layout_file: Path, tmp_path: Path, capsys):
    library = gdstk.read_gds(layout_file)
    library.new_cell("OTHER").add(gdstk.rectangle((0, 0), (1, 1)))
    library.write_gds(layout_file)
    assert main([str(layout_file)]) == 1
    message = capsys.readouterr().err
    assert "--cell" in message and "OTHER" in message and "TOP" in message
    assert not layout_file.with_suffix(".html").exists()

    output = tmp_path / "child.html"
    assert main([str(layout_file), "-o", str(output), "--cell", "LEAF"]) == 0
    assert '"cell":"LEAF"' in output.read_text(encoding="utf-8")
    assert load_layout(layout_file, "LEAF")["bounds"] == pytest.approx((0, 0, 4, 2))


def test_missing_cell(layout_file: Path, capsys):
    assert main([str(layout_file), "--cell", "missing"]) == 1
    assert "找不到 cell 'missing'" in capsys.readouterr().err
    assert not layout_file.with_suffix(".html").exists()


@pytest.mark.parametrize("exists", [False, True])
def test_invalid_input(tmp_path: Path, capsys, exists: bool):
    path = tmp_path / "invalid.gds"
    if exists:
        path.write_bytes(b"not a GDSII file")
    assert main([str(path)]) == 1
    assert "无法读取 GDSII" in capsys.readouterr().err
    assert not path.with_suffix(".html").exists()


def test_cell_without_drawable_geometry(tmp_path: Path, capsys):
    library = gdstk.Library()
    library.new_cell("LABEL").add(gdstk.Label("marker", (0, 0)))
    path = tmp_path / "label.gds"
    library.write_gds(path)
    assert main([str(path)]) == 1
    assert "没有可绘制的图形" in capsys.readouterr().err


def test_same_output_path_preserves_input(layout_file: Path, capsys):
    assert main([str(layout_file), "-o", str(layout_file)]) == 1
    assert "输出文件不能与输入文件相同" in capsys.readouterr().err
    assert gdstk.read_gds(layout_file).top_level()[0].name == "TOP"


def test_export_escapes_script_terminator(layout_file: Path):
    layout = load_layout(layout_file)
    layout["source"] = "example </script>.gds"
    output = layout_file.with_suffix(".html")
    write_html(layout, output)
    html = output.read_text(encoding="utf-8")
    assert r"example \u003c/script>.gds" in html
