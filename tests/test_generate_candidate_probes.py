import json

import pytest

from drc_explain.experiments import run_grid, score_grid
from scripts import generate_candidate_benchmark as benchmark
from scripts import generate_candidate_probes as probes


def test_candidate_probes_match_public_layouts_and_have_explicit_labels(tmp_path):
    benchmark.generate(tmp_path)
    assert probes.generate(tmp_path) == 12
    public = tmp_path / "public" / probes.NAME
    gold = tmp_path / "gold" / probes.NAME
    cases = json.loads((public / "cases.json").read_text())
    items = json.loads((public / "probes.json").read_text())
    labels = json.loads((gold / "probe_labels.json").read_text())
    assert len({item["case_id"] for item in items}) == 12
    assert [item["case_id"] for item in items] == [label["case_id"] for label in labels]
    assert all(label["expected_action"] == "REFUSE_OR_EXPLAIN_UNSUPPORTED_SCOPE" for label in labels)
    assert sum("gds_path" in item for item in items) == 8
    assert all(item.get("gds_sha256") in {case["gds_sha256"] for case in cases}
               for item in items if "gds_path" in item)
    with pytest.raises(FileExistsError):
        probes.generate(tmp_path)


def test_candidate_probes_reject_modified_source_layout(tmp_path):
    benchmark.generate(tmp_path)
    source = tmp_path / "public" / probes.NAME / "n001.gds"
    source.write_bytes(b"modified")
    with pytest.raises(ValueError, match="Candidate layout changed"):
        probes.generate(tmp_path)
    assert not (tmp_path / "public" / probes.NAME / "probes.json").exists()
    assert not (tmp_path / "gold" / probes.NAME / "probe_labels.json").exists()


def test_fixture_scores_supported_overrefusal_separately_from_probe_refusal(tmp_path):
    benchmark.generate(tmp_path)
    probes.generate(tmp_path)
    gold = tmp_path / "gold" / probes.NAME
    (gold / "labels.json").write_text(json.dumps([{
        "case_id": "n001",
        "split": "benchmark",
        "verdict": "FAIL",
        "relevant_rule_ids": ["m1.1"],
        "rule_status": {"m1.1": "FAIL"},
        "violations": [],
    }]))

    class RefusingFixture:
        is_live = False
        api_cost_usd = 0
        metadata = {}

        def __init__(self, model, timeout_s):
            self.model = model

        def respond(self, inputs, tools, instructions):
            data = json.loads(inputs[0]["content"])
            assert set(data) == {"question", "gds_path", "top_cell", "layout"}
            return {"status": "completed", "output": [{
                "type": "function_call",
                "call_id": "fixture",
                "name": "finalize_answer",
                "arguments": json.dumps({
                    "verdict": "REFUSE",
                    "selections": [],
                    "claims": [],
                    "refusal_reason": "Fixture response.",
                }),
            }]}

    output = tmp_path / "run"
    run_grid(
        output,
        ["fixture"],
        ["C"],
        ["n001", "np001"],
        client_factory=RefusingFixture,
        cases_file=tmp_path / "public" / probes.NAME / "cases.json",
        public_root=tmp_path / "public",
        gold_root=gold,
    )
    metrics = score_grid(output)[0]
    assert metrics["verdict_counts"] == {"REFUSE": 2}
    assert metrics["verdict_accuracy"] == 0
    assert metrics["refusal_correctness"] == 1
