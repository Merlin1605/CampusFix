"""Împachetează un director într-un zip. Merge la fel pe Windows, Linux și în Cloud Shell."""
import sys
import zipfile
from pathlib import Path

SKIP_DIRS = {"__pycache__", "staticfiles", "tests", ".venv"}
SKIP_FILES = {"Dockerfile", ".dockerignore", "local_worker.py"}

source, target = Path(sys.argv[1]), Path(sys.argv[2])
target.parent.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
    for path in sorted(source.rglob("*")):
        relative = path.relative_to(source)
        if path.is_file() and path.name not in SKIP_FILES and not SKIP_DIRS & set(relative.parts):
            archive.write(path, relative.as_posix())
print(f"{target}: {target.stat().st_size // 1024} KB")
