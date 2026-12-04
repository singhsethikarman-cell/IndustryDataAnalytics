"""Load the production line CSV and sort the columns into kinds (raw material, controlled, uncontrolled, ...)."""
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

# The line in working order: Machines 1-3 side by side, the combiner, then Machines 4 and 5 in series.
NODES = [
    dict(id="m1", name="Machine 1", stage=1, prefix="Machine1."),
    dict(id="m2", name="Machine 2", stage=1, prefix="Machine2."),
    dict(id="m3", name="Machine 3", stage=1, prefix="Machine3."),
    dict(id="cb", name="Combiner", stage=1, prefix="FirstStage."),
    dict(id="m4", name="Machine 4", stage=2, prefix="Machine4."),
    dict(id="m5", name="Machine 5", stage=2, prefix="Machine5."),
]
NODE_NAME = {n["id"]: n["name"] for n in NODES} | {"amb": "Ambient", "s1": "Stage 1 outputs"}

# Only 6 of the 30 outputs are used: 3 per stage. Picked as share off target x R-squared.
KEEP = {1: [1, 11, 12], 2: [4, 12, 13]}

DEFAULT_CSV = Path(__file__).resolve().parents[2] / "data" / "continuous_factory_process.csv"


@dataclass
class Line:
    """The run: every column as a numpy array, plus which rows are usable."""
    n: int
    names: list
    cols: dict
    valid: np.ndarray      # False where the setpoint is 0 (a dropout)
    dropouts: int
    first: str
    last: str


def load(path=None) -> Line:
    """Read the CSV. Path comes from the argument, then the LINE_DATA environment variable, then data/ in the project."""
    path = Path(path or os.environ.get("LINE_DATA") or DEFAULT_CSV)
    df = pd.read_csv(path)
    names = list(df.columns[1:])               # column 0 is the time stamp text
    cols = {c: df[c].to_numpy(dtype=np.float64) for c in names}
    valid = cols["Stage1.Output.Measurement0.U.Setpoint"] != 0
    t = df.iloc[:, 0].astype(str)
    return Line(n=len(df), names=names, cols=cols, valid=valid, dropouts=int((~valid).sum()),
                first=t.iloc[0][-5:], last=t.iloc[-1][-5:])


def classify(names):
    """One dict per column: its kind and which machine it belongs to."""
    out = []
    for nm in names:
        if nm.startswith(("Stage1.Output", "Stage2.Output")):
            k = int(nm.split("Measurement")[1].split(".")[0])
            out.append(dict(name=nm, kind="setpoint" if nm.endswith("Setpoint") else "output", stage=int(nm[5]), k=k, node="s%s" % nm[5]))
        elif nm.startswith("Ambient"):
            out.append(dict(name=nm, kind="ambient", node="amb"))
        else:
            nd = next(x for x in NODES if nm.startswith(x["prefix"]))
            kind = "raw" if "RawMaterial." in nm else "controlled" if ".C." in nm else "uncontrolled"
            out.append(dict(name=nm, kind=kind, node=nd["id"]))
    return out


def pretty(nm):
    """Short readable name for a column."""
    import re
    s = re.sub(r"^(Machine\d|FirstStage)\.", "", nm)
    s = re.sub(r"\.(C|U)\.Actual$", "", s).replace("CombinerOperation.", "")
    return re.sub(r"\.", " ", re.sub(r"([a-z])([A-Z0-9])", r"\1 \2", s))
