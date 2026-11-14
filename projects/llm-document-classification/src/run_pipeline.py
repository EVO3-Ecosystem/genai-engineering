"""Run fetch -> train -> figures.  Any failing step aborts the pipeline."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STEPS = [
    [sys.executable, str(ROOT / "src" / "fetch_documents.py")],
    [sys.executable, str(ROOT / "src" / "train_classifier.py")],
    [sys.executable, str(ROOT / "generate_figures.py")],
]

if __name__ == "__main__":
    for cmd in STEPS:
        print("->", " ".join(Path(c).name for c in cmd), flush=True)
        subprocess.run(cmd, check=True, cwd=ROOT)
