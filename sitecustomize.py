import sys
from pathlib import Path

# Make the src/ layout importable from the repo root without installation.
SRC_PATH = Path(__file__).resolve().parent / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))
