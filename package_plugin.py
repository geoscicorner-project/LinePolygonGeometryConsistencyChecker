#!/usr/bin/env python3
"""Create an installable QGIS plugin ZIP from this repository root."""
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent
PLUGIN_DIR = "LinePolygonGeometryConsistencyChecker"
REQUIRED = ["__init__.py", "metadata.txt", "lpgcc.py", "lpgcc_dialog.py", "lpgcc_engine.py", "icon.svg"]
for name in REQUIRED:
    if not (ROOT / name).is_file():
        raise SystemExit("Missing required plugin file: %s" % name)

out = ROOT / (PLUGIN_DIR + ".zip")
exclude = {".git", "__pycache__", ".github", ".gitignore", ".gitattributes", "package_plugin.py"}
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in exclude for part in path.relative_to(ROOT).parts):
            continue
        rel = path.relative_to(ROOT)
        archive.write(path, str(Path(PLUGIN_DIR) / rel))
print("Created:", out)
