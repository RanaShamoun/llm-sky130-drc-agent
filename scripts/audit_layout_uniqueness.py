"""Audit rectangular layout duplicates, including rigid transformations."""

import argparse
import hashlib
import json
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from drc_explain.common import sha256  # noqa: E402
from drc_explain.layouts import inspect_layout  # noqa: E402


def canonical_geometry(layout):
    shapes = []
    for layer in layout["layers"]:
        for polygon in layer["polygons"]:
            if not polygon["is_rectangle"]:
                raise ValueError("Geometry audit supports rectangles only.")
            values = [Decimal(str(value)) * 1000 for value in polygon["bbox_um"]]
            if any(not value.is_finite() or value != value.to_integral_value() for value in values):
                raise ValueError("Geometry must use integer nanometer coordinates.")
            x1, y1, x2, y2 = (int(value) for value in values)
            if x1 >= x2 or y1 >= y2:
                raise ValueError("Geometry contains a degenerate rectangle.")
            shapes.append((layer["layer"], layer["datatype"], x1, y1, x2, y2))
    if not shapes:
        raise ValueError("Geometry is empty.")

    variants = []
    for swap in (False, True):
        for sx in (-1, 1):
            for sy in (-1, 1):
                transformed = []
                for layer, datatype, x1, y1, x2, y2 in shapes:
                    corners = [(x1, y1), (x1, y2), (x2, y1), (x2, y2)]
                    points = [
                        (sx * (y if swap else x), sy * (x if swap else y))
                        for x, y in corners
                    ]
                    xs, ys = zip(*points)
                    transformed.append((layer, datatype, min(xs), min(ys), max(xs), max(ys)))
                min_x = min(shape[2] for shape in transformed)
                min_y = min(shape[3] for shape in transformed)
                variants.append(tuple(sorted(
                    (layer, datatype, x1 - min_x, y1 - min_y, x2 - min_x, y2 - min_y)
                    for layer, datatype, x1, y1, x2, y2 in transformed
                )))
    return min(variants)


def audit(manifest_paths, public_root):
    public_root = Path(public_root).resolve()
    manifests = [Path(path).resolve() for path in manifest_paths]
    if len(set(manifests)) != len(manifests) or not manifests:
        raise ValueError("Provide unique case manifests.")
    records = []
    datasets = []
    for manifest in manifests:
        cases = json.loads(manifest.read_text())
        ids = [case["case_id"] for case in cases]
        if not cases or len(ids) != len(set(ids)):
            raise ValueError(f"Empty manifest or duplicate case IDs: {manifest}")
        dataset = str(manifest.relative_to(ROOT)) if manifest.is_relative_to(ROOT) else str(manifest)
        datasets.append({"cases_file": dataset, "sha256": sha256(manifest), "records": len(cases)})
        for case in cases:
            path = (public_root / case["gds_path"]).resolve()
            if not path.is_relative_to(public_root):
                raise ValueError(f"GDS path escapes public root: {case['case_id']}")
            if sha256(path) != case["gds_sha256"]:
                raise ValueError(f"GDS hash mismatch: {case['case_id']}")
            layout = inspect_layout(path, case["layout"]["top_cell"])
            if layout != case["layout"]:
                raise ValueError(f"Stored layout inspection mismatch: {case['case_id']}")
            geometry = canonical_geometry(layout)
            digest = hashlib.sha256(json.dumps(geometry, separators=(",", ":")).encode()).hexdigest()
            records.append({
                "dataset": dataset,
                "case_id": case["case_id"],
                "split": case["split"],
                "gds_sha256": case["gds_sha256"],
                "canonical_geometry_sha256": digest,
            })

    groups = defaultdict(list)
    for record in records:
        groups[record["canonical_geometry_sha256"]].append(record)
    duplicates = [
        {"canonical_geometry_sha256": digest, "records": members}
        for digest, members in sorted(groups.items()) if len(members) > 1
    ]
    return {
        "scope": (
            "Exact rectangle lists and layers after global translation, 90-degree "
            "rotation, or reflection. Does not merge touching shapes, compare "
            "topology, measure statistical independence, or validate labels."
        ),
        "datasets": datasets,
        "script_sha256": sha256(Path(__file__)),
        "layout_reader_sha256": sha256(ROOT / "src/drc_explain/layouts.py"),
        "records": records,
        "duplicate_groups": duplicates,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, action="append", required=True)
    parser.add_argument("--public-root", type=Path, default=ROOT / "eval/public")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.cases, args.public_root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2)
        output.write("\n")
    print(
        f"Audited {len(result['records'])} records; "
        f"{len(result['duplicate_groups'])} geometry-equivalent groups."
    )


if __name__ == "__main__":
    main()
