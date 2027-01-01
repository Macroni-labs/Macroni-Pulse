import sys
from pathlib import Path

# Put backend/ on sys.path so `meko`, `api`, etc. import as top-level packages.
BACKEND = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))
