#!/usr/bin/env bash
# Collect the submission files into submission/FormSaathi_submission.zip (see docs/SUBMISSION.md).
#   ./scripts/package_submission.sh
# Needs `zip`. The ZIP holds documents, datasets, results, the pitch and the paper source; the code is submitted as the GitHub link.
set -euo pipefail
cd "$(dirname "$0")/.."
out=submission; rm -rf "$out"; mkdir -p "$out/stage"
s="$out/stage"

echo "Checking inputs..."
missing=0
for f in docs/EVALUATION_REPORT.md docs/PRD.md docs/API.md docs/USER_GUIDE.md docs/ARCHITECTURE.md docs/AI_CARD.md \
         docs/AI_TOOL_DECLARATION.md README.md pitch/FormSaathi_Investor_Pitch.pptx paper/main.tex paper/refs.bib; do
  [ -f "$f" ] || { echo "  MISSING: $f"; missing=1; }
done
[ "$missing" = 0 ] || { echo "Fix the missing files above first." >&2; exit 1; }
[ -f paper/main.pdf ] || echo "  WARNING: paper/main.pdf is missing; compile paper/ in Overleaf and save it there. The ZIP will not include the paper PDF."
grep -q "TEAM TO CONFIRM" docs/AI_TOOL_DECLARATION.md && echo "  WARNING: docs/AI_TOOL_DECLARATION.md still has [TEAM TO CONFIRM] items."
grep -q "Replace this line" README.md && echo "  WARNING: README.md still asks you to add the live link."

mkdir -p "$s/paper" "$s/docs" "$s/pitch" "$s/evaluation" "$s/rules"
cp -r paper/main.tex paper/refs.bib paper/tables_generated.tex paper/figures paper/README.md "$s/paper/"
[ -f paper/main.pdf ] && cp paper/main.pdf "$s/paper/" && cp paper/main.pdf "$s/FormSaathi_paper.pdf"
[ -f paper/FormSaathi_paper_source.zip ] && cp paper/FormSaathi_paper_source.zip "$s/FormSaathi_paper_latex_source.zip" || echo "  WARNING: paper/FormSaathi_paper_source.zip (Overleaf: File, Download as, Source) is missing."
cp docs/*.md docs/openapi.json "$s/docs/"
cp README.md CONTRACT.md "$s/"
cp pitch/FormSaathi_Investor_Pitch.pptx "$s/pitch/"
cp evaluation/*.json evaluation/*.md "$s/evaluation/" 2>/dev/null || true
cp -r evaluation/human_eval "$s/evaluation/" && find "$s/evaluation" -name __pycache__ -prune -exec rm -rf {} +
cp rules/*.json rules/*.md "$s/rules/" 2>/dev/null || true
cat > "$s/LINKS.txt" <<'TXT'
GitHub repository: https://github.com/Seeratzahra500/formsaathi
Deployed product: <paste the current public URL printed by ./scripts/demo.sh>
Instructor access: add the instructor and TA as collaborators on the repository.
TXT
( cd "$s" && zip -qr ../FormSaathi_submission.zip . )
echo "Wrote $out/FormSaathi_submission.zip"; unzip -l "$out/FormSaathi_submission.zip" | tail -1
