"""Pygments syntax highlighting for fenced code blocks in markdown cells."""

from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name, guess_lexer, TextLexer
from pygments.util import ClassNotFound


_FORMATTER = HtmlFormatter(nowrap=True, cssclass="highlight")


def highlight_code(code: str, lang: str = "") -> str:
    try:
        lexer = get_lexer_by_name(lang) if lang else guess_lexer(code)
    except ClassNotFound:
        lexer = TextLexer()
    return highlight(code, lexer, _FORMATTER)


def pygments_css() -> str:
    return HtmlFormatter().get_style_defs('.highlight')
