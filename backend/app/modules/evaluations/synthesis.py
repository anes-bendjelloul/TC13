"""Synthèse des scores par critère (ERD §4, CDC p.8 « avis différents ») — fonctions pures.

- Les scores des évaluateurs sont moyennés par critère ; le manager est affiché séparément.
- Un critère est « à vérifier » si deux scores diffèrent de 2 points ou plus, ou si des scores
  tombent de part et d'autre de min_score.
- Les critères à vérifier sont triés : obligatoires d'abord, puis par poids décroissant.
"""

import uuid
from dataclasses import dataclass, field

DISAGREEMENT_GAP = 2


@dataclass
class CriterionInfo:
    id: uuid.UUID
    value: str
    is_mandatory: bool
    weight: float | None
    min_score: int | None


@dataclass
class ScoreInfo:
    criterion_id: uuid.UUID
    author_id: uuid.UUID
    author_name: str
    score: int
    comment: str | None


@dataclass
class CriterionSynthesis:
    criterion_id: uuid.UUID
    value: str
    is_mandatory: bool
    weight: float | None
    min_score: int | None
    evaluator_scores: list[dict] = field(default_factory=list)
    evaluator_average: float | None = None
    manager_score: int | None = None
    manager_comment: str | None = None
    flagged: bool = False
    flag_reasons: list[str] = field(default_factory=list)


def flag_reasons(scores: list[int], min_score: int | None) -> list[str]:
    reasons = []
    if len(scores) >= 2 and max(scores) - min(scores) >= DISAGREEMENT_GAP:
        reasons.append("SCORE_GAP")
    if min_score is not None and scores and min(scores) < min_score <= max(scores):
        reasons.append("THRESHOLD_SPLIT")
    return reasons


def weighted(values: dict[uuid.UUID, float], criteria: list[CriterionInfo]) -> float | None:
    pairs = [(c.weight, values[c.id]) for c in criteria if c.id in values and c.weight is not None]
    total_w = sum(w for w, _ in pairs)
    if not pairs or total_w == 0:
        return None
    return round(sum(w * v for w, v in pairs) / total_w, 3)


def build(criteria: list[CriterionInfo], scores: list[ScoreInfo], manager_id: uuid.UUID) -> dict:
    rows: dict[uuid.UUID, CriterionSynthesis] = {
        c.id: CriterionSynthesis(c.id, c.value, c.is_mandatory, c.weight, c.min_score) for c in criteria
    }
    for s in scores:
        row = rows.get(s.criterion_id)
        if row is None:
            continue
        if s.author_id == manager_id:
            row.manager_score, row.manager_comment = s.score, s.comment
        else:
            row.evaluator_scores.append(
                {"author_id": s.author_id, "author_name": s.author_name, "score": s.score, "comment": s.comment}
            )
    evaluator_avgs, manager_values = {}, {}
    for row in rows.values():
        ev = [e["score"] for e in row.evaluator_scores]
        if ev:
            row.evaluator_average = round(sum(ev) / len(ev), 3)
            evaluator_avgs[row.criterion_id] = row.evaluator_average
        if row.manager_score is not None:
            manager_values[row.criterion_id] = float(row.manager_score)
        everyone = ev + ([row.manager_score] if row.manager_score is not None else [])
        row.flag_reasons = flag_reasons(everyone, row.min_score)
        row.flagged = bool(row.flag_reasons)

    def priority(r: CriterionSynthesis):
        return (not r.is_mandatory, -(r.weight or 0), r.value)

    ordered = sorted(rows.values(), key=priority)
    return {
        "evaluator_weighted_score": weighted(evaluator_avgs, criteria),
        "manager_weighted_score": weighted(manager_values, criteria),
        "criteria": ordered,
        "flagged_criteria": [r for r in ordered if r.flagged],
    }
