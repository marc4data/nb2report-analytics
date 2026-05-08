"""
builder.py -- _build_report_context(): pure function, no I/O.

Takes parsed + rendered section data, nests sections into a tree (so collapsing
a parent in the UI cascades to its descendants), and assembles the full Jinja2
context dict.
"""

from __future__ import annotations

import datetime
from pathlib import Path


def _nest_sections(rendered_sections: list) -> list:
    """
    Convert a flat list of rendered section dicts into a nested tree where each
    section gains a `children` list. A section becomes a child of the most recent
    earlier section with a strictly shallower level.
    """
    roots: list = []
    stack: list = []  # sections currently open as potential parents
    for sec in rendered_sections:
        sec['children'] = []
        # Pop until top of stack is shallower than current
        while stack and stack[-1]['level'] >= sec['level']:
            stack.pop()
        if stack:
            stack[-1]['children'].append(sec)
        else:
            roots.append(sec)
        stack.append(sec)
    return roots


def _propagate_callouts(tree: list) -> bool:
    """
    Set `has_callouts_recursive` on every node in the tree. A node is true if
    it has callouts itself OR any descendant does. Returns True if the subtree
    has any callouts.
    """
    any_in_tree = False
    for node in tree:
        own = node.get('has_callouts', False)
        descendant = _propagate_callouts(node.get('children', []))
        node['has_callouts_recursive'] = own or descendant
        any_in_tree = any_in_tree or node['has_callouts_recursive']
    return any_in_tree


def _build_toc(tree: list, max_depth: int) -> list:
    """
    Build a sidebar TOC tree from the section tree, dropping anything deeper
    than `max_depth` (a node's level must be <= max_depth).
    """
    out: list = []
    for sec in tree:
        if sec['level'] > max_depth:
            continue
        out.append({
            'title': sec['title'],
            'anchor_id': sec['anchor_id'],
            'level': sec['level'],
            'children': _build_toc(sec.get('children', []), max_depth),
        })
    return out


def _build_report_context(
    notebook_path: Path,
    title: str = "",
    author: str = "",
    subtitle: str = "",
    include_stdout: bool = False,
    toc_depth: int = 6,
) -> dict:
    """Pure function: parse notebook + render sections -> context dict for Jinja2."""
    from .parser import parse_notebook
    from .renderer import render_section, render_preamble
    from .highlight import pygments_css

    parsed = parse_notebook(notebook_path, include_stdout=include_stdout)

    rendered_sections = [render_section(s) for s in parsed.sections]
    section_tree = _nest_sections(rendered_sections)
    _propagate_callouts(section_tree)

    preamble_blocks = render_preamble(parsed.preamble)

    # Title resolution: explicit CLI > notebook H1 > prettified filename
    if not title:
        if parsed.title:
            title = parsed.title
        else:
            stem = notebook_path.stem.replace('_', ' ').replace('-', ' ')
            title = stem.title()

    generated_date = datetime.date.today().isoformat()

    return {
        'title': title,
        'author': author,
        'subtitle': subtitle,
        'notebook_filename': notebook_path.name,
        'generated_date': generated_date,
        'preamble': preamble_blocks,
        'sections': section_tree,
        'toc': _build_toc(section_tree, toc_depth),
        'pygments_css': pygments_css(),
    }
