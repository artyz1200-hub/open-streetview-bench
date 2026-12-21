"""Run all notebooks from top to bottom and save them with their outputs."""
import sys
import time
from pathlib import Path

import nbformat
from nbclient import NotebookClient

root = Path(__file__).resolve().parents[1]
for p in sorted((root / "notebooks").glob(f"{sys.argv[1] if len(sys.argv) > 1 else ''}*.ipynb")):
    t, nb = time.time(), nbformat.read(p, as_version=4)
    NotebookClient(nb, timeout=1800, kernel_name="python3", resources={"metadata": {"path": str(p.parent)}}).execute()
    for c in nb.cells:
        c.metadata.pop("execution", None)
        if c.cell_type == "code":        # progress bars and warnings are noise for the reader
            c.outputs = [o for o in c.outputs if not (o.output_type == "stream" and o.name == "stderr")]
    nbformat.write(nb, p)
    print(f"{p.name} ok, {time.time() - t:.0f}s", flush=True)
