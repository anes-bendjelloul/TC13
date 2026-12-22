"""Calcul AHP (Analytic Hierarchy Process), sans dépendance externe.

Le manager compare les critères deux à deux sur l'échelle de Saaty (1/9 à 9).
matrix[i][j] = importance du critère i par rapport au critère j.
- Poids = vecteur propre principal normalisé (méthode des puissances).
- CR (ratio de cohérence) = CI / RI ; la DRH ne valide que si CR <= 0,10 (ERD §4).
"""

from dataclasses import dataclass

# Indices aléatoires de Saaty
RANDOM_INDEX = {1: 0.0, 2: 0.0, 3: 0.58, 4: 0.90, 5: 1.12, 6: 1.24, 7: 1.32, 8: 1.41, 9: 1.45,
                10: 1.49, 11: 1.51, 12: 1.48, 13: 1.56, 14: 1.57, 15: 1.59}
MAX_CRITERIA = 15
CR_THRESHOLD = 0.10
_MIN, _MAX = 1 / 9, 9.0


class AHPError(ValueError):
    pass


@dataclass(frozen=True)
class AHPResult:
    weights: list[float]
    lambda_max: float
    consistency_index: float
    consistency_ratio: float

    @property
    def is_consistent(self) -> bool:
        return self.consistency_ratio <= CR_THRESHOLD


def validate_matrix(matrix: list[list[float]]) -> None:
    n = len(matrix)
    if n == 0:
        raise AHPError("La matrice est vide")
    if n > MAX_CRITERIA:
        raise AHPError(f"{MAX_CRITERIA} critères au maximum")
    for i, row in enumerate(matrix):
        if len(row) != n:
            raise AHPError("La matrice doit être carrée")
        for j, value in enumerate(row):
            if i == j:
                if abs(value - 1) > 1e-9:
                    raise AHPError("La diagonale doit valoir 1")
                continue
            if not (_MIN - 1e-9 <= value <= _MAX + 1e-9):
                raise AHPError("Chaque comparaison doit être comprise entre 1/9 et 9")
    for i in range(n):
        for j in range(i + 1, n):
            if abs(matrix[i][j] * matrix[j][i] - 1) > 0.01:
                raise AHPError(f"Matrice non réciproque en ({i},{j}) : a[j][i] doit valoir 1/a[i][j]")


def compute(matrix: list[list[float]]) -> AHPResult:
    validate_matrix(matrix)
    n = len(matrix)
    weights = [1.0 / n] * n
    for _ in range(1000):
        product = [sum(matrix[i][j] * weights[j] for j in range(n)) for i in range(n)]
        total = sum(product)
        new = [p / total for p in product]
        if max(abs(a - b) for a, b in zip(new, weights, strict=True)) < 1e-12:
            weights = new
            break
        weights = new
    aw = [sum(matrix[i][j] * weights[j] for j in range(n)) for i in range(n)]
    lambda_max = sum(aw[i] / weights[i] for i in range(n)) / n
    ci = (lambda_max - n) / (n - 1) if n > 2 else 0.0
    ri = RANDOM_INDEX[n]
    cr = ci / ri if ri > 0 else 0.0
    return AHPResult(
        weights=round_weights(weights),
        lambda_max=round(lambda_max, 6),
        consistency_index=round(max(ci, 0.0), 6),
        consistency_ratio=round(max(cr, 0.0), 6),
    )


def round_weights(weights: list[float], digits: int = 6) -> list[float]:
    """Arrondit en garantissant une somme exactement égale à 1 (ERD : total de 1 par offre)."""
    rounded = [round(w, digits) for w in weights]
    diff = round(1.0 - sum(rounded), digits)
    idx = max(range(len(rounded)), key=lambda k: rounded[k])
    rounded[idx] = round(rounded[idx] + diff, digits)
    return rounded
