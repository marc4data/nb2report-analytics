# CLAUDE.md — nb2report

> Context for Claude Code. Read this before touching any file in this repo.

---

## What this project is

`nb2report` is a CLI tool that converts a Jupyter notebook (`.ipynb`) into a single, self-contained HTML report — no code visible, just the data story. The audience is external stakeholders, not notebook reviewers.

**Install (dev mode):**
```bash
# From the ai_orchestrator_claude project root — uses its shared venv
source .venv/bin/activate
pip install -e nb2report/
nb2report --version   # nb2report 0.1.0
```

**Run:**
```bash
nb2report path/to/notebook.ipynb
# Writes: path/to/notebook_YYYY-MM-DD.html  (next to the notebook)
```

---

## Core design decisions — do not reverse these

| Decision | Rule |
|---|---|
| Code cell source | **Always hidden.** Never expose notebook code in the output. |
| Markdown cells | **Always rendered** as narrative prose. |
| Figures (PNG/SVG) | **Included by default.** Embed as base64 data URIs — no external image files. |
| DataFrame tables | **Included by default.** Rendered as sortable HTML tables. |
| stdout / `print()` | **Excluded by default.** Enable per-run with `--include-stdout`. |
| Errors | **Always excluded.** |
| Output format | **Single self-contained `.html` file** — no external CSS, JS, or image files. The Inter font is the only external dependency (loaded from Google Fonts). |
| Figure suppression | A `<!-- no-chart -->` directive in a markdown cell suppresses the next figure. |
| Figure captions | A `<!-- caption: ... -->` directive in a markdown cell captions the next figure. |

---

## Architecture — one module, one job

```
nb2report/
├── __init__.py       Version string only (__version__ = "0.1.0")
├── cli.py            argparse entry point → calls render_report()
├── parser.py         Reads .ipynb → list[SectionData]  (no HTML, no I/O side effects)
├── renderer.py       SectionData → rendered dict        (mistune, callouts, figures)
├── builder.py        Rendered dicts → Jinja2 context dict  (pure function, no I/O)
├── template.py       context dict → writes HTML file    (Jinja2, only I/O is the write)
├── highlight.py      Pygments syntax highlighting helper
└── templates/
    └── report.html.j2   Full HTML layout, CSS, JS in one file
```

### Data flow
```
.ipynb file
  └─▶ parser.parse_notebook()          → list[SectionData]
        └─▶ renderer.render_section()  → list[dict]  (one per section)
              └─▶ builder._build_report_context()  → context dict
                    └─▶ template.render_report()   → writes .html file
```

### Key types (parser.py)

**`SectionData`** — one per `##` or `###` heading in the notebook, plus an auto-created `Introduction` section for markdown before the first heading.

Fields: `level` (1=intro, 2=##, 3=###), `title`, `anchor_id` (slugified), `markdown_source` (raw markdown text), `figures` (list of `FigureOutput`), `tables` (list of `TableOutput`), `suppress_next_figure`, `next_caption`, `include_stdout`.

**`FigureOutput`** — `data` (base64 PNG or raw SVG string), `mime`, `caption`.

**`TableOutput`** — `html` (raw HTML table string; detected by presence of `class="dataframe"`).

### Section grouping rules (parser.py)
- Markdown cells with a `##` or `###` heading open a new section.
- Figures and tables from **all code cells** accumulate into the **most recently opened section** — not just the immediately preceding cell. This is intentional: it handles the common `markdown → data-loading code → plotting code` pattern.
- Markdown cells before the first heading feed an auto-created `Introduction` section (only emitted if it has content).
- Duplicate anchor IDs are made unique by appending `-1`, `-2`, etc.

### Callout boxes (renderer.py)
Blockquotes are rendered as styled callout divs, not plain `<blockquote>`. Two syntaxes are supported:

```markdown
> [!NOTE]          → class="callout callout-info"
> [!TIP]           → class="callout callout-tip"
> [!WARNING]       → class="callout callout-warning"
> [!CAUTION]       → class="callout callout-critical"

> **Warning:** ... → same severity mapping, alternate syntax
```

`section_has_callouts()` returns `True` if a rendered section contains any `callout-warning` or `callout-critical` divs. This drives the "Issues Only" topbar toggle.

### Jinja2 template (templates/report.html.j2)
All CSS, JS, and HTML layout live here. The template receives these context keys from `builder._build_report_context()`:

| Key | Type | Notes |
|---|---|---|
| `title` | str | Browser tab + report header |
| `author` | str | Topbar + header |
| `subtitle` | str | Below title |
| `notebook_filename` | str | Shown in footer/header |
| `generated_date` | str | ISO date string |
| `sections` | list[dict] | Rendered section dicts |
| `toc` | list[dict] | `{title, anchor_id, level}` for sidebar |
| `pygments_css` | str | Injected `<style>` block for code highlighting |

### renderer.py safety rules
- Markdown `![image]()` syntax is **silently dropped** (`image()` returns `''`). Figures come from code cell outputs only.
- Raw inline HTML in markdown cells is **stripped** (`inline_html()` and `html()` return `''`). Jinja2's `autoescape=False` is intentional — notebook HTML table outputs are trusted Python-generated markup.

---

## Brand / visual tokens

These are canonical — match them everywhere in the template CSS:

| Token | Value | Use |
|---|---|---|
| Navy | `#1E2F4D` | Sidebar background |
| Teal | `#2B7A6F` | Accent, links, active TOC items |
| Light | `#F7F8FA` | Page background |
| Slate | `#4A5568` | Body text |
| White | `#FFFFFF` | Content area background |
| Border | `#E2E8F0` | Dividers |
| Sidebar text | `#CBD5E0` | TOC inactive items |
| Sidebar active | `#81C7BD` | TOC active/hover items |
| Warn border/bg | `#B45309` / `#FEF3C7` | Warning callouts |
| Critical border/bg | `#D62728` / `#FEE2E2` | Critical callouts |
| Info border/bg | `#2B7A6F` / `#E8F3F1` | Info/note callouts |
| Font | Inter (Google Fonts) | All text |

---

## Report UI features (implemented in report.html.j2)

- **Fixed sidebar TOC** — auto-generated from `##` (chapter) and `###` (section) headings; scroll-spy highlights active section.
- **Sticky topbar** — title, author, global Collapse/Expand button, Issues Only toggle.
- **Collapse/Expand** — each section is independently collapsible; the topbar button toggles all.
- **Issues Only toggle** — hides sections with no warning/critical callouts.
- **Sortable tables** — click any column header to sort ascending/descending.
- **Home / Up buttons** — per-section navigation.
- **Print-ready** — sidebar hides, all sections expand on `@media print`.

---

## CLI interface

```
nb2report <notebook.ipynb> [OPTIONS]

Arguments:
  notebook.ipynb        Input notebook (must exist, must end in .ipynb)

Options:
  -o, --output PATH     Output HTML path (default: {stem}_{YYYY-MM-DD}.html next to notebook)
  --title TEXT          Report title (default: notebook filename, prettified)
  --author TEXT         Author name
  --subtitle TEXT       One-line subtitle
  --include-stdout      Include stdout/print() outputs (default: excluded)
  --version             Show version
  -h, --help            Show help
```

---

## Dependencies

| Package | Version | Purpose |
|---|---|---|
| `nbformat` | ≥5.0 | Read `.ipynb` files |
| `mistune` | ≥3.0 | Markdown → HTML with plugin support |
| `Pygments` | ≥2.0 | Syntax highlighting for fenced code blocks |
| `Jinja2` | ≥3.0 | HTML templating |

**Python ≥ 3.9 required.**

No matplotlib, pandas, or Jupyter runtime is needed — `nb2report` reads pre-rendered outputs already stored in the notebook JSON.

Build backend: `hatchling`.

---

## Current state (as of 2026-04-16)

- All source modules are written and functional: `parser.py`, `renderer.py`, `builder.py`, `cli.py`, `template.py`, `highlight.py`, `report.html.j2`.
- `tests/` directory exists with the correct structure but **all test files are empty** (`test_parser.py`, `test_builder.py`, `test_renderer.py`, `test_cli.py` — all 0 bytes). `tests/fixtures/expected/` exists but has no fixture notebooks yet.
- The tool runs end-to-end: `nb2report notebook.ipynb` produces a `.html` file.
- Version is `0.1.0`, status is Alpha.

### What needs work
- Test coverage is zero — writing tests is the highest priority improvement.
- Fixture notebooks should be added to `tests/fixtures/` for parser and renderer tests.
- The `tests/fixtures/expected/` directory suggests snapshot/golden-file testing is the intended approach.

---

## Common workflows

```bash
# Run against a real notebook (from ai_orchestrator_claude root)
source .venv/bin/activate
nb2report portfolio_nyc_tlc/notebooks/eda_fct_trips.ipynb \
  --title "NYC Taxi EDA" \
  --author "Marc Alexander"

# Run tests (once written)
cd nb2report
pytest tests/ -v

# Rebuild after code changes (editable install — no reinstall needed)
# Just edit source files; changes take effect immediately
```

---

## What NOT to do

- Do not expose code cell source in any output path.
- Do not create separate CSS/JS files — everything stays in `report.html.j2`.
- Do not add runtime dependencies on matplotlib, pandas, or Jupyter.
- Do not change the brand color tokens without checking the full CSS in `report.html.j2`.
- Do not introduce `autoescape=True` in Jinja2 without auditing every place raw HTML is passed to the template (figure `img_tag`, DataFrame `html`, `body_html`, `pygments_css` — all would break).
