# Paper (system demonstration paper)

Everything Overleaf needs is in **`overleaf/`**: `main.tex` (IEEE conference template, `IEEEtran`), `refs.bib`,
`tables_generated.tex` and `figures/`. Nothing else in this folder is uploaded.

## Build in Overleaf (no zip)
1. overleaf.com, New Project, Blank Project.
2. Delete the starter `main.tex`.
3. Drag the contents of `paper/overleaf/` (the three files and the `figures` folder) into the project's file tree.
4. Recompile twice. Check the page count is 4 to 6.
5. File, Download as, PDF -> save as `paper/main.pdf`. File, Download as, Source (.zip) -> save as `paper/main.zip`.

## Tables and references
- `tables_generated.tex` is written by `python3 paper/make_tables.py` from the committed result files, so every number in
  the tables is traceable. Re-run after any evaluation changes.
- `refs.bib`: every entry was checked against its publisher, proceedings or arXiv page (December 2026). A url is
  given wherever one was confirmed. Do not add a reference unless you have opened its source.
