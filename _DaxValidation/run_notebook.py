"""Execute 00_dax_validation.ipynb top to bottom in a fresh kernel and save it with outputs.

    py -3.12 run_notebook.py

The kernel is the interpreter that runs this script (a temporary kernelspec is created for it), so the
notebook does not depend on whichever Jupyter kernels happen to be registered on the machine.
"""
import asyncio, json, os, sys, tempfile
from pathlib import Path
import nbformat
from nbclient import NotebookClient

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
HERE = Path(__file__).resolve().parent
NB = HERE / "00_dax_validation.ipynb"

with tempfile.TemporaryDirectory() as tmp:
    kdir = Path(tmp) / "kernels" / "daxval"
    kdir.mkdir(parents=True)
    (kdir / "kernel.json").write_text(json.dumps({
        "argv": [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"],
        "display_name": "Python (DAX validation)", "language": "python"}))
    os.environ["JUPYTER_PATH"] = tmp + os.pathsep + os.environ.get("JUPYTER_PATH", "")
    nb = nbformat.read(NB, as_version=4)
    NotebookClient(nb, timeout=3600, kernel_name="daxval", resources={"metadata": {"path": str(HERE)}}).execute()
    nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
    nbformat.write(nb, NB)
errors = [o for c in nb.cells if c.cell_type == "code" for o in c.get("outputs", []) if o.get("output_type") == "error"]
print(f"executed {sum(c.cell_type == 'code' for c in nb.cells)} code cells, {len(errors)} errors")
sys.exit(1 if errors else 0)
