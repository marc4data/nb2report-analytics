# nb2report

Convert a Jupyter notebook into a polished, self-contained HTML report — no code visible, just the data story.

Strips all code cells, renders markdown as narrative prose, and embeds matplotlib/seaborn figures inline as base64 images. Output is a single `.html` file you can email, host on S3, or open from disk with no dependencies.

Built for analytics engineers who want stakeholder-ready output from their EDA notebooks without rewriting them as separate documents.

---

## Installation

```bash
# From the repo root, in your Python ≥ 3.9 environment
pip install -e .

# Verify
nb2report --version
# nb2report 0.1.0
```

For development:

```bash
git clone https://github.com/marc4data/nb2report-analytics.git
cd nb2report-analytics
pip install -e .
```

---

## Basic Usage

```bash
nb2report path/to/notebook.ipynb
# Writes: path/to/notebook_YYYY-MM-DD.html (lowercase)
```

The output file is named `{notebook-stem-lowercased}_{date}.html` and written next to the source notebook.

---

## CLI Options

```
nb2report <notebook.ipynb> [OPTIONS]

Arguments:
  notebook.ipynb          Path to the input Jupyter notebook

Options:
  -o, --output PATH       Output HTML file path
                          (default: {stem-lowercased}_{date}.html next to notebook)
  --title TEXT            Report title shown in header and browser tab
                          (default: notebook's first H1, or prettified filename)
  --author TEXT           Author name shown in topbar and report header
  --subtitle TEXT         One-line subtitle shown below the report title
  --include-stdout        Include plain text (stdout) outputs from code cells
                          (default: stdout is hidden; figures and tables always included)
  --toc-depth N           Maximum heading level shown in the sidebar TOC
                          (1-6, default 6 = all). Body always shows every level.
  --version               Show version and exit
  -h, --help              Show help
```

---

## Examples

```bash
# Auto-detected title from notebook's first H1, custom author
nb2report eda_trips.ipynb --author "Marc Alexander"

# Override the title and write somewhere specific
nb2report eda_trips.ipynb \
  --title "NYC Taxi EDA Report" \
  -o reports/trips_eda.html

# Include stdout outputs (print() statements from code cells)
nb2report analysis.ipynb --include-stdout

# Limit sidebar TOC to top two heading levels (body still shows all)
nb2report deep_analysis.ipynb --toc-depth 2
```

---

## What Gets Included

| Content | Default behavior |
|---|---|
| Markdown cells | Always rendered as narrative prose |
| Code cell source | Always hidden — reports are for audiences, not reviewers |
| Figures (matplotlib/seaborn PNG, SVG) | Embedded as base64 — no external image files |
| DataFrame outputs | Rendered as sortable HTML tables; wide tables scroll horizontally |
| `display(HTML(...))` from code cells | Captured and rendered verbatim |
| `display(Markdown(...))` from code cells | Captured; headings inside trigger new sections |
| stdout / `print()` | Excluded by default — enable with `--include-stdout` |
| Errors | Always excluded |

---

## Notebook Authoring

### Title and intro
- The notebook's first `# H1` line is auto-detected as the report title (CLI `--title` overrides).
- Markdown that appears before the first heading is rendered as a top-of-document intro block.

### Section hierarchy
- Headings `H1` through `H6` are all captured. The natural notebook hierarchy maps directly to the report.
- `H1`–`H3` render as collapsible sections with chevrons.
- `H4`–`H6` render as inline anchored sub-sections (still navigable in the TOC).
- Sections nest as a tree — collapsing a parent hides the entire subtree.

### Headings from code cells
A code cell that emits a heading via `display(Markdown('### Foo'))` opens a new section, just like a markdown cell would. Useful for helper functions like `profile()` that emit multiple subsection headers from a single call.

### Directives
Place these comments anywhere in a markdown cell to control the figure that follows:

```markdown
<!-- no-chart -->
```
Suppresses the next figure output from being included in the report.

```markdown
<!-- caption: Figure 1 — Daily revenue, 2024–2025 -->
```
Adds a caption below the next embedded figure.

### Callouts
Blockquotes using GitHub alert syntax render as styled callout boxes:

```markdown
> [!NOTE]
> Informational message.

> [!TIP]
> Useful tip.

> [!WARNING]
> Something needs attention.

> [!CAUTION]
> Critical issue — action required.
```

The "Issues Only" topbar toggle hides any section whose subtree contains no warning or critical callouts.

---

## Report Features

- **Auto-title** — pulled from the notebook's first H1, with the rest of the body kept clean.
- **Sidebar TOC** — tree-nested by heading level; collapse / expand at every level.
- **Scroll-spy** — sidebar highlights the section currently in view as you scroll.
- **Cascading collapse** — collapsing a parent hides its entire subtree.
- **Issues Only** — topbar toggle filters to sections containing warning/critical callouts.
- **Sortable DataFrame tables** — click any column header to sort.
- **Wide-table scroll** — tables wider than the content column get a horizontal scrollbar.
- **Print-ready** — sidebar hides, all sections expand for clean printed output.

---

## Project Structure

```
nb2report/
├── nb2report/
│   ├── __init__.py       # Version string
│   ├── cli.py            # CLI entry point (argparse)
│   ├── parser.py         # Reads .ipynb, groups cells into sections
│   ├── renderer.py       # Markdown → HTML (mistune), callout detection
│   ├── builder.py        # Pure function — assembles the Jinja2 context dict
│   ├── template.py       # render_report() — calls builder + Jinja2, writes HTML
│   ├── highlight.py      # Pygments syntax highlighting for fenced code blocks
│   └── templates/
│       └── report.html.j2   # Single Jinja2 template — layout, sidebar, CSS, JS
├── tests/
│   ├── fixtures/            # Sample notebooks for testing
│   └── test_*.py
├── pyproject.toml
└── README.md
```

---

## Dependencies

| Package | Purpose |
|---|---|
| `nbformat` | Read `.ipynb` files |
| `mistune` | Markdown → HTML with callout plugin support |
| `Pygments` | Syntax highlighting for code blocks in markdown |
| `Jinja2` | HTML templating |

No matplotlib, pandas, or Jupyter runtime is required — the tool reads pre-rendered outputs already stored in the notebook JSON.

**Python:** ≥ 3.9

---

## License

MIT — see [LICENSE](LICENSE).
