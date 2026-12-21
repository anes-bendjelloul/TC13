import uuid

import pytest

from app.modules.evaluations import synthesis as syn

MANAGER = uuid.uuid4()
EV1, EV2 = uuid.uuid4(), uuid.uuid4()


def crit(value, mandatory=False, weight=0.25, min_score=None):
    return syn.CriterionInfo(uuid.uuid4(), value, mandatory, weight, min_score)


def score(c, author, s):
    return syn.ScoreInfo(c.id, author, "x", s, None)


def test_flag_reasons_gap_and_threshold():
    assert syn.flag_reasons([4, 2], None) == ["SCORE_GAP"]
    assert syn.flag_reasons([4, 3], None) == []
    assert syn.flag_reasons([2, 3], 3) == ["THRESHOLD_SPLIT"]  # de part et d'autre du seuil
    assert syn.flag_reasons([1, 4], 3) == ["SCORE_GAP", "THRESHOLD_SPLIT"]
    assert syn.flag_reasons([3, 4], 3) == []  # tous au-dessus du seuil
    assert syn.flag_reasons([5], 3) == []


def test_evaluators_averaged_manager_separate_and_weighted():
    a = crit("Python", mandatory=True, weight=0.5, min_score=3)
    b = crit("Communication", weight=0.5)
    scores = [score(a, EV1, 4), score(a, EV2, 2), score(a, MANAGER, 5), score(b, EV1, 3), score(b, MANAGER, 3)]
    r = syn.build([a, b], scores, MANAGER)
    rows = {row.value: row for row in r["criteria"]}
    assert rows["Python"].evaluator_average == 3.0
    assert rows["Python"].manager_score == 5
    assert len(rows["Python"].evaluator_scores) == 2  # les désaccords restent visibles
    assert rows["Python"].flagged and "SCORE_GAP" in rows["Python"].flag_reasons
    assert not rows["Communication"].flagged
    assert r["evaluator_weighted_score"] == pytest.approx(0.5 * 3 + 0.5 * 3)
    assert r["manager_weighted_score"] == pytest.approx(0.5 * 5 + 0.5 * 3)


def test_flagged_sorted_mandatory_first_then_weight():
    low_mand = crit("Obligatoire léger", mandatory=True, weight=0.1)
    heavy = crit("Optionnel lourd", weight=0.6)
    mid = crit("Optionnel moyen", weight=0.3)
    scores = [score(c, EV1, 1) for c in (low_mand, heavy, mid)] + [score(c, MANAGER, 5) for c in (low_mand, heavy, mid)]
    r = syn.build([mid, heavy, low_mand], scores, MANAGER)
    assert [x.value for x in r["flagged_criteria"]] == ["Obligatoire léger", "Optionnel lourd", "Optionnel moyen"]


def test_no_scores_gives_none():
    r = syn.build([crit("A")], [], MANAGER)
    assert r["evaluator_weighted_score"] is None and r["manager_weighted_score"] is None
    assert r["flagged_criteria"] == []
