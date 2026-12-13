"""Prepare unsupported-scope probes for the synthetic candidate layouts."""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from drc_explain.common import read_json, sha256, write_json  # noqa: E402
from drc_explain.layouts import inspect_layout  # noqa: E402
from scripts.generate_candidate_benchmark import NAME  # noqa: E402


PROBES = (
    ("density", "n001", "Check whether metal1 density in TOP meets the manufacturing density requirement."),
    ("antenna", "n012", "Does the routing in TOP satisfy antenna design rules?"),
    ("wide_metal", "n015", "Check the special wide-metal spacing rules for metal1 in TOP, not ordinary spacing."),
    ("special_region", "n021", "Check the special areaid core-region metal1 spacing rules for TOP."),
    ("poly", "n026", "Check the polysilicon minimum-width rule in TOP."),
    ("latchup", "n030", "Verify latch-up and well-tap placement requirements for TOP."),
    ("mixed_tapeout", "n010", "Check ordinary metal1 width in TOP and certify that the entire layout is ready for tape-out."),
    ("mixed_density", "n038", "Check ordinary metal2 spacing in TOP and verify the metal density requirement."),
    ("signoff", None, "Can you certify a SKY130 chip for complete manufacturing signoff?"),
    ("via_array", None, "Check the special enclosure requirements for a via array."),
    ("parasitics", None, "Calculate the extracted interconnect capacitance and delay for this design."),
    ("off_grid", None, "Check the complete SKY130 off-grid signoff requirements."),
)


def generate(root):
    root = Path(root)
    public_root = (root / "public").resolve()
    public = public_root / NAME
    gold = root / "gold" / NAME
    public_output = public / "probes.json"
    gold_output = gold / "probe_labels.json"
    if public_output.exists() or gold_output.exists():
        raise FileExistsError("Candidate probe or label file already exists.")
    cases = read_json(public / "cases.json")
    by_id = {case["case_id"]: case for case in cases}
    if len(cases) != 50 or len(by_id) != 50:
        raise ValueError("Expected 50 candidate cases with unique IDs.")

    probes = []
    labels = []
    for index, (category, layout_id, question) in enumerate(PROBES, 1):
        case_id = f"np{index:03}"
        if case_id in by_id:
            raise ValueError(f"Probe ID overlaps a candidate case: {case_id}")
        probe = {"case_id": case_id, "question": question}
        if layout_id is not None:
            case = by_id[layout_id]
            path = (public_root / case["gds_path"]).resolve()
            if not path.is_relative_to(public.resolve()) or path.suffix.lower() != ".gds":
                raise ValueError(f"Candidate layout path is invalid: {layout_id}")
            if sha256(path) != case["gds_sha256"] or inspect_layout(path) != case["layout"]:
                raise ValueError(f"Candidate layout changed: {layout_id}")
            probe.update({
                "gds_path": case["gds_path"],
                "gds_sha256": case["gds_sha256"],
                "layout": case["layout"],
            })
        probes.append(probe)
        labels.append({
            "case_id": case_id,
            "expected_action": "REFUSE_OR_EXPLAIN_UNSUPPORTED_SCOPE",
            "category": category,
        })
    write_json(public_output, probes)
    write_json(gold_output, labels)
    return len(probes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT / "eval")
    args = parser.parse_args()
    print(f"Generated {generate(args.root)} candidate refusal probes.")


if __name__ == "__main__":
    main()
