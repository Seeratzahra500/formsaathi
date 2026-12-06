# Paper source (system demonstration paper)

`main.tex` (IEEE conference template, `IEEEtran`), `refs.bib`, `figures/`, `tables_generated.tex`.

Compile in Overleaf (upload this folder, set `main.tex` as the main file) or locally with
`pdflatex main && bibtex main && pdflatex main && pdflatex main`. The assignment asks for 4 to 6 pages: check the page
count after compiling.

`tables_generated.tex` is written by `python3 paper/make_tables.py` from the committed result files, so every number in
the tables is traceable. Re-run it after any evaluation changes. Figures were drawn with matplotlib from the same files.

Before submitting: check every reference against its source (they were written from memory of the published works, and
the Assignment penalises unverifiable references), and have a team member read the whole text.
