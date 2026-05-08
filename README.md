# nb2report

Convert a Jupyter notebook into a polished, self-contained HTML report — no code visible, just the story.

Strips all code cells, renders markdown as narrative prose, and embeds matplotlib/seaborn figures inline as base64 images. Output is a single `.html` file you can email, host on S3, or open from disk with no dependencies.

---

## Installation

This project uses the virtual environment already configured in the `ai_orchestrator_claude` workspace.

```bash
# From the ai_orchestrator_claude project root
source .venv/bin/activate

# Install nb2report in editable/dev mode (run once)
pip install -e nb2report/
```

To confirm installation worked:

```bash
nb2report --version
# nb2report 0.1.0
```

---

## Basic Usage

```bash
# Activate the venv first (if not already active)
source .venv/bin/activate

# Convert a notebook — output file written next to the notebook
nb2report path/to/notebook.ipynb
nb2report /Users/marcalexander/projects/ai_orchestrator_claude/portfolio_nyc_tlc/notebooks/eda_fct_trips.ipynb
```

The output file is named `{notebook-stem}_{date}.html` and written to the same folder as the notebook.

**Example:**

```bash
nb2report portfolio_nyc_tlc/notebooks/eda_fct_trips.ipynb
# Writes: portfolio_nyc_tlc/notebooks/eda_fct_trips_2026-04-16.html
```

---

## CLI Options

```
nb2report <notebook.ipynb> [OPTIONS]

Arguments:
  notebook.ipynb          Path to the input Jupyter notebook

Options:
  -o, --output PATH       Output HTML file path (default: {stem}_{date}.html next to notebook)
  --title TEXT            Report title shown in header and browser tab
                          (default: notebook filename, prettified)
  --author TEXT           Author name shown in topbar and report header
  --subtitle TEXT         One-line subtitle shown below the report title
  --include-stdout        Include plain text (stdout) outputs from code cells
                          (default: stdout is hidden; figures and tables always included)
  --version               Show version and exit
  -h, --help              Show help
```

---

## Examples

```bash
# Custom title, author, and output path
nb2report eda_trips.ipynb \
  --title "NYC Taxi EDA Report" \
  --author "Marc Alexander" \
  -o reports/trips_eda.html

# Include printed text outputs (print() statements from code cells)
nb2report analysis.ipynb --include-stdout

# Write output to a specific folder
nb2report notebook.ipynb -o ~/Desktop/my_report.html
```

---

## What Gets Included

| Content | Default behavior |
|---|---|
| Markdown cells | Always included — rendered as narrative prose |
| Code cell source | Always hidden — reports are for audiences, not reviewers |
| Matplotlib / Seaborn figures | Included — embedded as base64 PNG (no external files) |
| DataFrame table outputs | Included — rendered as sortable HTML tables |
| stdout / print() output | Excluded by default — enable with `--include-stdout` |
| Errors | Always excluded |

---

## Notebook Authoring Hints

Place these comments anywhere in a **markdown cell** to control the figure that follows it:

```markdown
<!-- no-chart -->
```
Suppresses the next figure output from being included in the report.

```markdown
<!-- caption: Figure 1 — Daily revenue, 2024–2025 -->
```
Adds a caption below the next embedded figure.

---

## Report Features

- **Sidebar TOC** — auto-generated from `##` and `###` headings; highlights active section as you scroll
- **Expand / Collapse** — each section is independently collapsible; topbar button collapses or expands all
- **Issues Only** — topbar toggle hides all sections that contain no warning or critical callouts
- **Sortable tables** — click any column header to sort
- **Callout boxes** — blockquotes using GitHub alert syntax render as styled callout boxes:

```markdown
> [!NOTE]
> Informational message.

> [!WARNING]
> Something needs attention.

> [!CAUTION]
> Critical issue — action required.
```

- **Print-ready** — sidebar hides, all sections expand automatically when printing

---

## Project Structure

```
nb2report/
├── nb2report/
│   ├── __init__.py       # Version string
│   ├── cli.py            # CLI entry point (argparse)
│   ├── parser.py         # Reads .ipynb, groups cells into sections
│   ├── renderer.py       # Markdown → HTML (mistune), callout detection
│   ├── builder.py        # _build_report_context() — pure function, no I/O
│   ├── template.py       # render_report() — calls builder + Jinja2
│   ├── highlight.py      # Pygments syntax highlighting for code blocks
│   └── templates/
│       └── report.html.j2   # Jinja2 template — layout, sidebar, CSS, JS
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

No matplotlib, pandas, or Jupyter runtime required — the tool reads pre-rendered outputs already stored in the notebook JSON.

**Python:** ≥ 3.9

