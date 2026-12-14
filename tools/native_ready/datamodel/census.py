"""Run the inherited state census with reports and probe inputs in worker scratch."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from porting import state_model as model


def main():
    model.WORK = ROOT / "build/workers/nr-state"
    model.PROBES = model.WORK / "typeprobes"
    model.REPORTS = model.WORK / "typeprobe-reports.json"
    model.emit_model(model.build_model(), model.WORK)


if __name__ == "__main__":
    main()
