import json
import shutil

import pytest

from scripts import snapshot_candidate_dataset as dataset


@pytest.fixture
def eval_copy(tmp_path):
    source = dataset.ROOT / "eval"
    target = tmp_path / "eval"
    shutil.copytree(source / "public", target / "public")
    shutil.copytree(source / "gold" / dataset.NAME, target / "gold" / dataset.NAME)
    return target


def test_snapshot_verifies_and_detects_changed_probe_question(eval_copy, tmp_path):
    lock = tmp_path / "snapshot.json"
    value = dataset.snapshot(eval_copy)
    lock.write_text(json.dumps(value))
    dataset.verify(eval_copy, lock)
    assert value["case_count"] == 50
    assert value["probe_count"] == 12
    assert len(value["gds_sha256_by_case"]) == 58

    probes_file = eval_copy / "public" / dataset.NAME / "probes.json"
    probes = json.loads(probes_file.read_text())
    probes[0]["question"] += " Changed."
    probes_file.write_text(json.dumps(probes))
    with pytest.raises(ValueError, match="differs from the saved snapshot"):
        dataset.verify(eval_copy, lock)


def test_snapshot_rejects_modified_gold_and_layout(eval_copy):
    labels_file = eval_copy / "gold" / dataset.NAME / "labels.json"
    labels = json.loads(labels_file.read_text())
    labels[0]["rule_status"]["m1.1"] = "PASS"
    labels_file.write_text(json.dumps(labels))
    with pytest.raises(ValueError, match="label or construction mismatch"):
        dataset.snapshot(eval_copy)

    source = dataset.ROOT / "eval" / "gold" / dataset.NAME / "labels.json"
    shutil.copyfile(source, labels_file)
    gds = eval_copy / "public" / dataset.NAME / "n001.gds"
    gds.write_bytes(b"modified")
    with pytest.raises(ValueError, match="Layout hash or inspection mismatch"):
        dataset.snapshot(eval_copy)
