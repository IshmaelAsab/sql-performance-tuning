"""Rewrite every notebook from its source file:  py -3.12 _build/build_all.py [numbers...]"""
import importlib, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
wanted = {int(a) for a in sys.argv[1:]}
for src in sorted(HERE.glob("nb[0-9][0-9].py")):
    n = int(src.stem[2:])
    if wanted and n not in wanted:
        continue
    print("written", importlib.import_module(src.stem).build().write().name)
