"""template.py -- render_report(): calls builder + Jinja2, writes HTML file."""

from __future__ import annotations

import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from .builder import _build_report_context

_TEMPLATE_DIR = Path(__file__).parent / "templates"


def render_report(
    notebook_path: Path,
    output_path: Path,
    title: str = "",
    author: str = "",
    subtitle: str = "",
    include_stdout: bool = False,
    toc_depth: int = 6,
) -> Path:
    """Build context, render template, write HTML. Returns the output path."""
    context = _build_report_context(
        notebook_path=notebook_path,
        title=title,
        author=author,
        subtitle=subtitle,
        include_stdout=include_stdout,
        toc_depth=toc_depth,
    )

    env = Environment(
        loader=FileSystemLoader(str(_TEMPLATE_DIR)),
        autoescape=False,  # notebook HTML outputs are trusted Python-generated markup
    )
    env.filters["tojson"] = lambda v: json.dumps(v, default=str)

    template = env.get_template("report.html.j2")
    html = template.render(**context)

    output_path.write_text(html, encoding="utf-8")
    return output_path
