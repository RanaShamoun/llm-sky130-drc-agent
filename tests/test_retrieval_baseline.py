import pytest

from scripts import evaluate_retrieval_baseline as baseline


def test_ties_are_selected_and_any_violation_fails(monkeypatch):
    rules = [
        {"rule_id": "m1.1", "limit_um": 0.14, "retrieval_score": 2},
        {"rule_id": "m1.2", "limit_um": 0.14, "retrieval_score": 2},
        {"rule_id": "m2.1", "limit_um": 0.14, "retrieval_score": 1},
    ]
    monkeypatch.setattr(
        baseline, "retrieve_rules", lambda query, limit: {"rules": rules}
    )
    report = {
        "categories": {"m1.1": "", "m1.2": ""},
        "violations": [{"rule_id": "m1.2", "markers": [{"measured_um": 0.135}]}],
    }
    result = baseline.predict("width and spacing", report)
    assert [entry["rule_id"] for entry in result["selections"]] == ["m1.1", "m1.2"]
    assert result["verdict"] == "FAIL"
    assert result["checks"][1]["measured_values_um"] == [0.135]


def test_no_retrieval_refuses_and_missing_category_is_error(monkeypatch):
    monkeypatch.setattr(baseline, "retrieve_rules", lambda query, limit: {"rules": []})
    assert (
        baseline.predict("unsupported", {"categories": {}, "violations": []})["verdict"]
        == "REFUSE"
    )
    rules = [{"rule_id": "m1.1", "limit_um": 0.14, "retrieval_score": 1}]
    monkeypatch.setattr(
        baseline, "retrieve_rules", lambda query, limit: {"rules": rules}
    )
    with pytest.raises(ValueError, match="missing from archived report"):
        baseline.predict("width", {"categories": {}, "violations": []})
