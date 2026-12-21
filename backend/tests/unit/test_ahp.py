import pytest

from app.modules.job_postings import ahp


def test_identity_matrix_gives_equal_weights_and_zero_cr():
    r = ahp.compute([[1, 1, 1], [1, 1, 1], [1, 1, 1]])
    assert r.weights == pytest.approx([1 / 3] * 3, abs=1e-6)
    assert sum(r.weights) == pytest.approx(1.0, abs=1e-9)
    assert r.consistency_ratio == 0
    assert r.is_consistent


def test_known_consistent_matrix():
    # A deux fois plus important que B, quatre fois plus que C : parfaitement cohérent
    r = ahp.compute([[1, 2, 4], [0.5, 1, 2], [0.25, 0.5, 1]])
    assert r.weights == pytest.approx([4 / 7, 2 / 7, 1 / 7], abs=1e-5)
    assert r.consistency_ratio == pytest.approx(0, abs=1e-6)


def test_inconsistent_matrix_has_high_cr():
    # A > B, B > C mais C >> A : incohérent
    r = ahp.compute([[1, 9, 1 / 9], [1 / 9, 1, 9], [9, 1 / 9, 1]])
    assert r.consistency_ratio > ahp.CR_THRESHOLD
    assert not r.is_consistent


def test_saaty_reference_example_cr_below_threshold():
    m = [[1, 3, 5], [1 / 3, 1, 3], [1 / 5, 1 / 3, 1]]
    r = ahp.compute(m)
    assert r.weights[0] > r.weights[1] > r.weights[2]
    assert 0 < r.consistency_ratio < 0.10


def test_single_and_two_criteria():
    assert ahp.compute([[1]]).weights == [1.0]
    r = ahp.compute([[1, 3], [1 / 3, 1]])
    assert r.weights == pytest.approx([0.75, 0.25], abs=1e-6)
    assert r.consistency_ratio == 0


@pytest.mark.parametrize("matrix, message", [
    ([], "vide"),
    ([[1, 2], [0.5]], "carrée"),
    ([[2, 1], [1, 1]], "diagonale"),
    ([[1, 10], [0.1, 1]], "1/9"),
    ([[1, 3], [3, 1]], "réciproque"),
])
def test_invalid_matrices(matrix, message):
    with pytest.raises(ahp.AHPError, match=message):
        ahp.compute(matrix)


def test_round_weights_sums_exactly_to_one():
    w = ahp.round_weights([1 / 3, 1 / 3, 1 / 3])
    assert sum(w) == pytest.approx(1.0, abs=1e-12)
