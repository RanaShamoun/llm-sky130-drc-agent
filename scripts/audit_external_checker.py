"""Screen pinned external SKY130 cells with the configured full-deck checker."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import klayout.db as db

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from drc_explain.common import sha256, write_json  # noqa: E402
from drc_explain.runner import Checker, CheckerError  # noqa: E402


SOURCE = "https://github.com/google/skywater-pdk-libs-sky130_fd_sc_hd"
REVISION = "ac7fb61f06e6470b94e8afdf7c25268f62fbd7b1"
CELLS = {
    "inv_1": ("inv", "18a9cfa399957c7c7b5fc75175e03fc921d56ecc6b8de8fae34ba301bb7914c4"),
    "nand2_2": ("nand2", "ffd92048dda55ee84e4f9e401e1c4ca539233587d74a2ce665e4e9d86c550682"),
    "buf_4": ("buf", "50d31323ec85291e1631f826576c7add7482994f711756a5f4c4c90eb81153f0"),
    "dfxtp_2": ("dfxtp", "ef7ab0bd10e1ca4f05c6f303d17649b1fdf9ba31e8fe244393f741017ee128a1"),
    "conb_1": ("conb", "10101c0ecbdaa9ade3e7b46840d5135bc129b87afa086f73e8c3f37f0a290e95"),
}


def audit(input_dir, output_dir, checker=None):
    input_dir = Path(input_dir).resolve()
    output_dir = Path(output_dir).resolve()
    sources = {}
    for cell, (_, expected_hash) in CELLS.items():
        name = f"sky130_fd_sc_hd__{cell}"
        path = input_dir / f"{name}.gds"
        if not path.is_file() or sha256(path) != expected_hash:
            raise ValueError(f"Missing or modified external layout: {path}")
        sources[cell] = path
    output_dir.mkdir(parents=True, exist_ok=False)
    checker = checker or Checker()
    results = []

    def run(name, path, top_cell, source_url=None):
        evidence = output_dir / name
        try:
            result = checker.run_full(path, top_cell=top_cell, evidence_dir=evidence)
        except CheckerError as exc:
            entry = {"case": name, "status": "ERROR", "error": str(exc)}
        else:
            if result["gds_sha256"] != sha256(path):
                raise ValueError(f"Layout changed during checking: {path}")
            entry = {
                "case": name,
                "status": "COMPLETED",
                "gds_sha256": result["gds_sha256"],
                "violated_categories": dict(Counter(item["rule_id"] for item in result["violations"])),
                "checked_category_count": result["checked_category_count"],
                "provenance": result["provenance"],
            }
        if source_url is not None:
            entry["source_url"] = source_url
        write_json(output_dir / f"{name}.json", entry)
        results.append(entry)
        print(f"{name}: {entry['status']}", flush=True)
        return entry

    for cell, (directory, _) in CELLS.items():
        name = f"sky130_fd_sc_hd__{cell}"
        url = f"{SOURCE}/blob/{REVISION}/cells/{directory}/{name}.gds"
        run(name, sources[cell], name, source_url=url)

    original = sources["inv_1"]
    drawing = db.Layout()
    drawing.read(str(original))
    if drawing.dbu != 0.001:
        raise ValueError("The control requires a 1 nm GDS database unit.")
    cell = drawing.cell("sky130_fd_sc_hd__inv_1")
    if cell is None:
        raise ValueError("Control source top cell is missing.")
    bounds = cell.bbox()
    x, y = bounds.right + 2000, bounds.top + 2000
    rectangle = [x, y, x + 100, y + 500]
    cell.shapes(drawing.layer(68, 20)).insert(db.Box(*rectangle))
    control = output_dir / "inv-width-defect-control.gds"
    options = db.SaveLayoutOptions()
    options.gds2_write_timestamps = False
    drawing.write(str(control), options)
    control_result = run("inv-width-defect-control", control, "sky130_fd_sc_hd__inv_1")
    for cell_name, (_, expected_hash) in CELLS.items():
        if sha256(sources[cell_name]) != expected_hash:
            raise ValueError(f"Source layout changed during audit: {cell_name}")
    control_detected = (
        control_result["status"] == "COMPLETED"
        and control_result["violated_categories"].get("m1.1", 0) > 0
    )
    summary = {
        "scope": (
            "Exploratory configured full-deck checks, not agent runs, foundry "
            "signoff, or an independent DRC oracle. The five cells are outside "
            "the agent's supported layout scope."
        ),
        "source_repository": SOURCE,
        "source_revision": REVISION,
        "source_license": f"{SOURCE}/blob/{REVISION}/LICENSE",
        "script_sha256": sha256(Path(__file__)),
        "checker_sha256": sha256(ROOT / "src/drc_explain/runner.py"),
        "control": {
            "source_cell": "inv_1",
            "added_metal1_rectangle_nm": rectangle,
            "expected_rule": "m1.1",
            "detected": control_detected,
        },
        "results": results,
    }
    write_json(output_dir / "summary.json", summary)
    if any(entry["status"] == "ERROR" for entry in results) or not control_detected:
        raise RuntimeError(f"External checker screen failed; inspect {output_dir}")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    summary = audit(args.input_dir, args.output_dir)
    print(json.dumps({"control": summary["control"], "cases": len(summary["results"])}, indent=2))


if __name__ == "__main__":
    main()
