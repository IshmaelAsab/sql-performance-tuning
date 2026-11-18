"""Execute the notebooks top to bottom, each in a fresh kernel, and save them with outputs.

    py -3.12 run_notebooks.py            # all notebooks in order
    py -3.12 run_notebooks.py 6 7        # only the listed numbers
    py -3.12 run_notebooks.py --clean    # delete generated layers, outputs and images first, then run all
    py -3.12 run_notebooks.py --clean --replay   # same, but take every timing from outputs\timings_NN.json (identical numbers)

The kernel is the interpreter running this script, so the result does not depend on the Jupyter kernels
registered on the machine. Exit code 1 if any notebook raises an error.
"""
import asyncio, json, os, sys, tempfile, time
from pathlib import Path
import nbformat
from nbclient import NotebookClient

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
HERE = Path(__file__).resolve().parent
args = [a for a in sys.argv[1:] if not a.startswith("--")]
wanted = {int(a) for a in args}

REPLAY = "--replay" in sys.argv
if REPLAY:
    os.environ["SQLPERF_REPLAY"] = "1"          # kernels inherit it: timings come from outputs\timings_NN.json
if "--clean" in sys.argv and wanted:
    raise SystemExit("--clean runs every notebook; use it without notebook numbers")
if "--clean" in sys.argv:
    for folder, pats in ((HERE / "_Data", ["*.parquet", "*.sqlite", "*.duckdb", "*.csv", "*.wal"]), (HERE / "outputs", ["*.csv"] + ([] if REPLAY else ["*.json"])), (HERE / "images", ["*.png"])):
        for pat in pats:
            for f in folder.glob(pat):
                f.unlink()
    print("cleaned generated files")

failed, log = [], []
with tempfile.TemporaryDirectory() as tmp:
    kdir = Path(tmp) / "kernels" / "sqlperf"
    kdir.mkdir(parents=True)
    (kdir / "kernel.json").write_text(json.dumps({"argv": [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"],
                                                  "display_name": "Python (sqlperf)", "language": "python"}))
    os.environ["JUPYTER_PATH"] = tmp + os.pathsep + os.environ.get("JUPYTER_PATH", "")
    for path in sorted(HERE.glob("[0-9][0-9]_*.ipynb")):
        n = int(path.name[:2])
        if wanted and n not in wanted:
            continue
        nb = nbformat.read(path, as_version=4)
        t = time.time()
        try:
            NotebookClient(nb, timeout=1800, kernel_name="sqlperf", resources={"metadata": {"path": str(HERE)}}).execute()
            status = "ok"
        except Exception as ex:                      # cell error or a cell exceeding 30 minutes: record it and continue
            status = "ERROR"; failed.append(path.name)
            print(f"{type(ex).__name__}: {str(ex)[-1800:]}")
        nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
        nbformat.write(nb, path)
        stderr = sum(1 for c in nb.cells if c.cell_type == "code" for o in c.get("outputs", []) if o.get("name") == "stderr")
        log.append((path.name, status, round(time.time() - t), stderr))
        print(f"{path.name:44s} {status:6s} {time.time() - t:6.0f}s  stderr outputs: {stderr}", flush=True)
print(f"\n{len(log) - len(failed)} of {len(log)} notebooks ran without error; notebooks with stderr output: {sum(1 for l in log if l[3])}")
sys.exit(1 if failed else 0)
