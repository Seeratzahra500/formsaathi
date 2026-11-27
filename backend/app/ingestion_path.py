"""Makes ingestion/*.py (search.py, explain.py, ingest.py) importable as top-level
modules, same as they import each other, without duplicating that code here or
turning ingestion/ into a package (it deliberately isn't one). Import this before
importing search/explain anywhere in the backend.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
INGESTION_DIR = REPO_ROOT / "ingestion"

if str(INGESTION_DIR) not in sys.path:
    sys.path.insert(0, str(INGESTION_DIR))
