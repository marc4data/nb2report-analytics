"""
renderer.py -- converts SectionData into rendered HTML content.

Responsibilities:
- Markdown -> HTML via mistune 3.x with a custom callout plugin
- Fenced code blocks -> syntax-highlighted HTML via Pygments
- Detects callout severity (info / tip / warning / critical)
- Figures are passed through as base64 data URIs; no rendering here
"""

from __future__ import annotations

import re
import mistune
from mistune import HTMLRenderer, create_markdown
from mistune.plugins.table import table as table_plugin

from .highlight import highlight_code
from .parser import SectionData, FigureOutput, MarkdownBlock, FigureBlock, TableBlock, HtmlBlock


_SEVERITY_MAP = {
    'CAUTION': 'critical',
    'CRITICAL': 'critical',
    'WARNING': 'warning',
    'TIP': 'tip',
    'NOTE': 'info',
    'INFO': 'info',
}

# GitHub alert syntax: > [!NOTE], > [!WARNING], etc.
_GITHUB_ALERT_RE = re.compile(r'^\[!(NOTE|TIP|WARNING|CAUTION|CRITICAL)\]\s*\n?', re.IGNORECASE)
# Simple prefix: > **Warning:** or > **Note:**
_SIMPLE_PREFIX_RE = re.compile(r'^\*\*(NOTE|TIP|WARNING|CAUTION|CRITICAL|INFO)\*\*:?\s*', re.IGNORECASE)


def callout_severity(text: str) -> str:
    first = text.strip()
    m = _GITHUB_ALERT_RE.match(first) or _SIMPLE_PREFIX_RE.match(first)
    if m:
        keyword = m.group(1).upper()
        return _SEVERITY_MAP.get(keyword, 'info')
    return 'info'


class _CalloutAwareRenderer(HTMLRenderer):
    """Renders blockquotes as styled callout boxes with severity classes."""

    def block_quote(self, text: str) -> str:
        sev = callout_severity(text)
        # Strip the GitHub alert marker from displayed text
        clean = _GITHUB_ALERT_RE.sub('', text.strip())
        clean = _SIMPLE_PREFIX_RE.sub('', clean.strip())
        label = sev.upper()
        return (
            f'<div class="callout callout-{sev}">'
            f'<span class="callout-label">{label}</span>'
            f'{clean}'
            f'</div>\n'
        )

    def codespan(self, code: str) -> str:
        return f'<code class="inline-code">{mistune.escape(code)}</code>'

    def block_code(self, code: str, **attrs) -> str:
        lang = (attrs or {}).get('info', '') or ''
        lang = lang.strip().split()[0] if lang else ''
        highlighted = highlight_code(code, lang)
        return f'<div class="code-block"><pre><code>{highlighted}</code></pre></div>\n'

    def image(self, alt: str, url: str, title=None) -> str:
        # Per spec: markdown image syntax is silently dropped.
        return ''

    def inline_html(self, html: str) -> str:
        # Per spec: raw inline HTML in markdown cells is stripped for safety.
        return ''

    def html(self, html: str) -> str:
        return ''


def _make_markdown_renderer() -> mistune.Markdown:
    renderer = _CalloutAwareRenderer(escape=False)
    md = create_markdown(renderer=renderer, plugins=[table_plugin])
    return md


_md = _make_markdown_renderer()


def render_markdown(source: str) -> str:
    """Convert raw markdown source to HTML string."""
    return _md(source)


def figure_img_tag(fig: FigureOutput) -> str:
    if fig.mime == 'image/svg+xml':
        return fig.data  # SVG is already markup
    return f'<img src="data:{fig.mime};base64,{fig.data}" alt="Figure" class="report-figure">'


def section_has_callouts(rendered_html: str) -> bool:
    return 'callout-warning' in rendered_html or 'callout-critical' in rendered_html


def render_preamble(blocks: list) -> list:
    """Render pre-heading blocks the same way a section's blocks are rendered."""
    out = []
    for blk in blocks:
        if isinstance(blk, MarkdownBlock):
            out.append({'kind': 'markdown', 'html': render_markdown(blk.source)})
        elif isinstance(blk, FigureBlock):
            out.append({
                'kind': 'figure',
                'img_tag': figure_img_tag(blk.figure),
                'caption': blk.figure.caption,
            })
        elif isinstance(blk, TableBlock):
            out.append({'kind': 'table', 'html': blk.table.html})
        elif isinstance(blk, HtmlBlock):
            out.append({'kind': 'html', 'html': blk.html})
    return out


def render_section(section: SectionData) -> dict:
    """
    Render a SectionData into a dict suitable for the Jinja2 template context.
    Returns keys: title, anchor_id, level, blocks, has_callouts.
    `blocks` is an ordered list of {kind, ...} dicts where kind is one of
    'markdown', 'figure', 'table'.
    """
    rendered_blocks = []
    has_callouts = False

    for blk in section.blocks:
        if isinstance(blk, MarkdownBlock):
            html = render_markdown(blk.source)
            if not has_callouts and section_has_callouts(html):
                has_callouts = True
            rendered_blocks.append({'kind': 'markdown', 'html': html})
        elif isinstance(blk, FigureBlock):
            rendered_blocks.append({
                'kind': 'figure',
                'img_tag': figure_img_tag(blk.figure),
                'caption': blk.figure.caption,
            })
        elif isinstance(blk, TableBlock):
            rendered_blocks.append({'kind': 'table', 'html': blk.table.html})
        elif isinstance(blk, HtmlBlock):
            rendered_blocks.append({'kind': 'html', 'html': blk.html})

    return {
        'title': section.title,
        'anchor_id': section.anchor_id,
        'level': section.level,
        'blocks': rendered_blocks,
        'has_callouts': has_callouts,
    }
