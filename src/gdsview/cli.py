import argparse
import sys
from pathlib import Path

from .export import write_html
from .layout import LayoutError, load_layout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="将 GDSII 版图导出为离线 HTML 预览。")
    parser.add_argument("input", type=Path, help="GDSII 文件")
    parser.add_argument("-o", "--output", type=Path, help="输出 HTML 文件，默认与输入文件同名")
    parser.add_argument("--cell", help="版图展开的起始 cell，默认使用唯一的顶层 cell")
    args = parser.parse_args(argv)
    output = args.output if args.output is not None else args.input.with_suffix(".html")

    try:
        if output.resolve() == args.input.resolve() or (
            output.exists() and args.input.exists() and output.samefile(args.input)
        ):
            raise LayoutError("输出文件不能与输入文件相同。")
        layout = load_layout(args.input, args.cell)
        write_html(layout, output)
    except (OSError, LayoutError) as error:
        print(f"gdsview: {error}", file=sys.stderr)
        return 1

    print(output.resolve())
    return 0
