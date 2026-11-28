import json
from importlib.resources import files
from pathlib import Path
from tempfile import NamedTemporaryFile

from .layout import Layout


def write_html(layout: Layout, output: Path) -> None:
    resources = files("gdsview")
    template = resources.joinpath("viewer.html").read_text(encoding="utf-8")
    styles = resources.joinpath("viewer.css").read_text(encoding="utf-8")
    script = resources.joinpath("viewer.js").read_text(encoding="utf-8")
    # A literal '<' in source metadata could terminate the HTML script element.
    data = json.dumps(layout, separators=(",", ":"), allow_nan=False).replace("<", r"\u003c")
    html = (
        template.replace("/* VIEWER_STYLE */", styles)
        .replace("/* VIEWER_SCRIPT */", script)
        .replace("<!-- LAYOUT_DATA -->", data)
    )

    temporary_path = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent, delete=False) as stream:
            temporary_path = Path(stream.name)
            stream.write(html)
        temporary_path.replace(output)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
