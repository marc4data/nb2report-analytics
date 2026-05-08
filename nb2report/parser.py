"""
parser.py — reads a .ipynb file and groups cells into SectionData objects.

Key design decisions:
- Code cell source is always discarded (reports are for audiences, not reviewers).
- Markdown, figures, and tables within a section are stored as an ordered list
  of typed blocks so notebook cell order is preserved on output.
- Headings H1-H6 all create sections at their natural level. The notebook author
  controls the hierarchy; nb2report does not impose one.
- If the first markdown cell starts with a single-# H1 line, that H1 becomes the
  notebook's auto-detected title and is removed from the body so it isn't
  duplicated. Subsequent H1s elsewhere are normal body sections.
- Markdown that appears before any heading is captured as `preamble` blocks and
  renders inline above the first body section -- no synthetic "Introduction".
- stream outputs (stdout) are excluded unless --include-stdout is set.
- Errors are always excluded.
"""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Union

import nbformat


@dataclass
class FigureOutput:
    data: str          # base64-encoded PNG or raw SVG string
    mime: str          # "image/png" or "image/svg+xml"
    caption: str = ""  # populated from <!-- caption: ... --> directive


@dataclass
class TableOutput:
    html: str          # raw HTML table string from DataFrame display


@dataclass
class MarkdownBlock:
    source: str        # raw markdown text (rendered later by renderer.py)


@dataclass
class FigureBlock:
    figure: FigureOutput


@dataclass
class TableBlock:
    table: TableOutput


@dataclass
class HtmlBlock:
    """Raw HTML from display(HTML(...)) in a code cell. Passed through verbatim.
    Trust boundary: only emitted by code cells, which the notebook author controls."""
    html: str


Block = Union[MarkdownBlock, FigureBlock, TableBlock, HtmlBlock]


@dataclass
class SectionData:
    level: int                         # 1-6, matches H1-H6
    title: str                         # heading text, stripped of markdown
    anchor_id: str                     # slugified id for navigation
    blocks: list = field(default_factory=list)  # ordered MarkdownBlock/FigureBlock/TableBlock
    suppress_next_figure: bool = False # set by <!-- no-chart -->
    next_caption: str = ""             # set by <!-- caption: ... -->
    include_stdout: bool = False       # passed through from CLI flag


@dataclass
class ParsedNotebook:
    title: str = ""                              # auto-detected H1 from cell 0, "" if none
    preamble: list = field(default_factory=list) # MarkdownBlock list shown above the first section
    sections: list = field(default_factory=list) # flat SectionData list (builder nests into a tree)


_HEADING_RE = re.compile(r'^(#{1,6})\s+(.+)', re.MULTILINE)
_TITLE_LINE_RE = re.compile(r'^\s*#\s+(.+?)\s*$', re.MULTILINE)
_NO_CHART_RE = re.compile(r'<!--\s*no-chart\s*-->', re.IGNORECASE)
_CAPTION_RE = re.compile(r'<!--\s*caption:\s*(.+?)\s*-->', re.IGNORECASE)


def _slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r'[^\w\s-]', '', text)
    text = re.sub(r'[\s_]+', '-', text)
    text = re.sub(r'-+', '-', text)
    return text.strip('-')


def _unique_anchor(slug: str, seen: set) -> str:
    candidate = slug or "section"
    n = 1
    while candidate in seen:
        candidate = f"{slug or 'section'}-{n}"
        n += 1
    seen.add(candidate)
    return candidate


def _clean_title(text: str) -> str:
    """Strip backticks (the only unambiguous inline-formatting marker). Leaves
    underscores and asterisks alone so identifier-style names like
    `FCT_DAILY_DEMAND` survive intact."""
    return text.replace('`', '').strip()


def _extract_heading(source: str) -> Optional[tuple]:
    """Return (level, title) for the first H1-H6 heading found, or None."""
    m = _HEADING_RE.search(source)
    if m:
        level = len(m.group(1))
        return level, _clean_title(m.group(2))
    return None


def _consume_title_from_first_cell(source: str) -> tuple:
    """
    If the first non-empty line of `source` is a single-# H1, return
    (title_text, source_with_that_line_removed). Otherwise return ("", source).
    """
    stripped = source.lstrip('\n').lstrip()
    m = re.match(r'#\s+(.+?)\s*(?:\n|$)', stripped)
    if not m:
        return "", source
    title = _clean_title(m.group(1))
    new_source = _TITLE_LINE_RE.sub('', source, count=1).lstrip('\n')
    return title, new_source


def _output_to_blocks(output, include_stdout: bool = False) -> list:
    """Convert a single notebook output entry into zero or more blocks.

    Capture rules:
      - image/png, image/svg+xml      -> FigureBlock
      - text/markdown (from display)  -> MarkdownBlock (rendered via mistune)
      - text/html with class=dataframe-> TableBlock (special table wrapper)
      - text/html (anything else)     -> MarkdownBlock containing the raw HTML,
        which mistune passes through unchanged. Lets display(HTML(...)) work.
    """
    blocks: list = []
    output_type = output.get('output_type', '')
    if output_type == 'error':
        return blocks
    if output_type == 'stream' and not include_stdout:
        return blocks

    data = output.get('data', {})

    if 'image/png' in data:
        raw = data['image/png']
        b64 = raw.replace('\n', '') if isinstance(raw, str) else base64.b64encode(raw).decode('ascii')
        blocks.append(FigureBlock(figure=FigureOutput(data=b64, mime='image/png')))
    elif 'image/svg+xml' in data:
        svg = data['image/svg+xml']
        if isinstance(svg, list):
            svg = ''.join(svg)
        blocks.append(FigureBlock(figure=FigureOutput(data=svg, mime='image/svg+xml')))

    md = data.get('text/markdown', '')
    if isinstance(md, list):
        md = ''.join(md)
    if md:
        blocks.append(MarkdownBlock(source=md))

    html = data.get('text/html', '')
    if isinstance(html, list):
        html = ''.join(html)
    if html:
        if 'dataframe' in html:
            blocks.append(TableBlock(table=TableOutput(html=html)))
        else:
            blocks.append(HtmlBlock(html=html))

    return blocks


def _new_section(level: int, title: str, seen_anchors: set, include_stdout: bool) -> SectionData:
    """Build a fresh SectionData with a unique anchor."""
    anchor = _unique_anchor(_slugify(title), seen_anchors)
    return SectionData(
        level=level,
        title=title,
        anchor_id=anchor,
        include_stdout=include_stdout,
    )


def parse_notebook(path: Path, include_stdout: bool = False) -> ParsedNotebook:
    """
    Read a .ipynb file and return a ParsedNotebook.

    - Auto-detects a notebook title from cell 0's leading H1, stripping that line
      so it doesn't appear in the body.
    - Captures markdown that precedes the first heading as `preamble` blocks
      (rendered inline at the top of the body, no wrapper).
    - Creates one SectionData per H1-H6 heading at its natural level. Headings
      can come from either markdown cells OR markdown emitted by code cells via
      display(Markdown('## Foo')) — both open new sections at the heading's level.
    """
    nb = nbformat.read(str(path), as_version=4)
    cells = nb.cells

    parsed = ParsedNotebook()
    seen_anchors: set = set()
    current_section: Optional[SectionData] = None
    pending_suppress = False
    pending_caption = ""

    title_consumed = False

    for cell_index, cell in enumerate(cells):
        cell_type = cell.cell_type

        if cell_type == 'markdown':
            source = ''.join(cell.source) if isinstance(cell.source, list) else cell.source

            if not title_consumed and current_section is None and not parsed.preamble:
                title, source = _consume_title_from_first_cell(source)
                if title:
                    parsed.title = title
                title_consumed = True
                if not source.strip():
                    continue

            heading = _extract_heading(source)

            if heading:
                level, title = heading
                if current_section is not None:
                    parsed.sections.append(current_section)
                current_section = _new_section(level, title, seen_anchors, include_stdout)
                current_section.blocks.append(MarkdownBlock(source=source))
            else:
                target = current_section
                if _NO_CHART_RE.search(source):
                    if target is not None:
                        target.suppress_next_figure = True
                    else:
                        pending_suppress = True
                cap_m = _CAPTION_RE.search(source)
                if cap_m:
                    if target is not None:
                        target.next_caption = cap_m.group(1).strip()
                    else:
                        pending_caption = cap_m.group(1).strip()

                block = MarkdownBlock(source=source)
                if current_section is None:
                    parsed.preamble.append(block)
                else:
                    current_section.blocks.append(block)

        elif cell_type == 'code':
            outputs = cell.get('outputs', [])

            if current_section is None:
                suppress = pending_suppress
                pending = pending_caption
                pending_suppress = False
                pending_caption = ""
            else:
                suppress = current_section.suppress_next_figure
                pending = current_section.next_caption
                current_section.suppress_next_figure = False
                current_section.next_caption = ""
            caption_used = False

            for output in outputs:
                for blk in _output_to_blocks(output, include_stdout):
                    # If a markdown output starts with a heading, open a new section
                    # exactly as a markdown cell heading would.
                    if isinstance(blk, MarkdownBlock):
                        heading = _extract_heading(blk.source)
                        if heading:
                            level, title = heading
                            if current_section is not None:
                                parsed.sections.append(current_section)
                            current_section = _new_section(level, title, seen_anchors, include_stdout)
                            current_section.blocks.append(blk)
                            continue

                    if isinstance(blk, FigureBlock):
                        if suppress:
                            continue
                        if pending and not caption_used:
                            blk.figure.caption = pending
                            caption_used = True

                    if current_section is None:
                        parsed.preamble.append(blk)
                    else:
                        current_section.blocks.append(blk)

    if current_section is not None:
        parsed.sections.append(current_section)

    return parsed
