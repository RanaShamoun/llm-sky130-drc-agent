import json
import shutil

import pytest

from scripts import audit_negation_selection as audit


@pytest.fixture
def eval_copy(tmp_path):
    source = audit.ROOT / "eval"
    target = tmp_path / "eval"
    shutil.copytree(
        source / "public", target / "public", ignore=shutil.ignore_patterns(audit.STRESS_NAME)
    )
    shutil.copytree(source / "gold" / audit.NAME, target / "gold" / audit.NAME)
    (target / "gold/review").mkdir()
    shutil.copyfile(source / "gold/review" / audit.SNAPSHOT, target / "gold/review" / audit.SNAPSHOT)
    return target


def test_pairs_change_only_the_question_and_reuse_original_labels(eval_copy):
    original, revised, labels = audit.paired_cases(eval_copy)
    assert audit.generate(eval_copy) == len(original) == len(revised) == 40
    for before, after in zip(original, revised):
        assert {k: v for k, v in after.items() if k != "question"} == {
            k: v for k, v in before.items() if k != "question"
        }
        assert len(labels[before["case_id"]]["relevant_rule_ids"]) == 1
        assert "do not check" in after["question"]
    with pytest.raises(FileExistsError):
        audit.generate(eval_copy)


def test_selection_audit_scores_pairs_and_rejects_modified_questions(eval_copy, monkeypatch):
    audit.generate(eval_copy)
    monkeypatch.setattr(audit, "select_rules", lambda question: [{"rule_id": "m1.1"}])
    results = audit.evaluate(eval_copy)
    assert results["case_count"] == 40
    assert results["original_exact"] == results["revised_exact"] == 10
    assert results["unique_question_pairs"] == 4
    assert results["unique_pairs_original_exact"] == results["unique_pairs_revised_exact"] == 1
    path = eval_copy / "public" / audit.STRESS_NAME / "cases.json"
    rows = json.loads(path.read_text())
    rows[0]["question"] = "A different question."
    path.write_text(json.dumps(rows))
    with pytest.raises(ValueError, match="differ from the defined paired inputs"):
        audit.evaluate(eval_copy)
