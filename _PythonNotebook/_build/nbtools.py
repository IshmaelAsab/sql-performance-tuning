"""Helpers used by the notebook source files (nb01.py ... nb14.py) to write the .ipynb files.

Each nbNN.py holds the notebook as a list of cells in plain text, which keeps the notebooks reviewable in
version control. `py -3.12 _build/build_all.py` rewrites every notebook (without outputs);
`py -3.12 run_notebooks.py` then executes them.
"""
from pathlib import Path
import textwrap
import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]

SETUP = '''import sys, time, warnings
sys.path.insert(0, ".")
_warnings = []                                       # every warning raised by the analysis is collected and must be zero at the end
def _collect(message, category, filename, lineno, file=None, line=None):
    f = str(filename).replace("\\\\", "/").lower()
    machinery = any(k in f for k in ("site-packages/ipykernel", "site-packages/zmq", "site-packages/tornado", "site-packages/jupyter", "site-packages/traitlets", "/asyncio/"))
    if not machinery:
        _warnings.append(f"{category.__name__}: {message} ({filename}:{lineno})")
warnings.showwarning = _collect
warnings.simplefilter("always")
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
from sqlperf import config as C, engines as E, bench, stats as S, viz, io
pd.set_option("display.max_rows", 200, "display.max_colwidth", 110, "display.width", 220, "display.float_format", lambda v: f"{v:,.4g}")
B = bench.Bench(%d)
B.clear()                                            # remove this notebook's outputs from any earlier run
t_start = time.time()'''

CLOSE = '''saved = B.save()
assert not _warnings, _warnings
print("saved:", saved, "| notebook runtime: %.0f s" % (time.time() - t_start))'''


class NB:
    def __init__(self, number: int, name: str):
        self.number, self.name, self.cells = number, name, []

    def md(self, text):
        self.cells.append(nbf.v4.new_markdown_cell(textwrap.dedent(text).strip()))
        return self

    def code(self, text):
        self.cells.append(nbf.v4.new_code_cell(textwrap.dedent(text).strip()))
        return self

    def setup(self):
        return self.code(SETUP % self.number)

    def close(self):
        return self.code(CLOSE)

    def write(self):
        nb = nbf.v4.new_notebook(cells=self.cells, metadata={"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}})
        path = ROOT / f"{self.number:02d}_{self.name}.ipynb"
        nbf.write(nb, path)
        return path
